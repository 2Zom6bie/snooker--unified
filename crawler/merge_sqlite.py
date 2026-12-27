"""合并脚本：把用户本地 SQLite(snooker.db) 的丰富历史数据并入现有 MySQL(snooker)。

来源（只读，绝不修改）： E:\\develop\\db-wst-snooker\\backend\\snooker.db
  - historical_matches (83 万场，含逐局比分) -> matches(edition_id, round, player1/2_id, winner_id, score, frame_scores, best_of)
  - historical_rankings (7285 条)            -> ranking_record(player_id, season, rank_pos)
  - player_info (13640 人)                    -> 补全库内缺失球员的国籍

映射复用现有体系：
  - 届次：edition_src(src='csv') 的 src_id -> edition_id（与 matches_r.csv 同一套 tourn_id 空间）
  - 球员：player_alias + player.name_en + player.name_cn -> pid；缺失者从 player_info 补全

必须在 WSL 内运行（Windows 连不上 WSL 的 MySQL）：
  ~/venv_snooker/bin/python merge_sqlite.py --dry
  ~/venv_snooker/bin/python merge_sqlite.py --load
"""
import argparse
import os
import re
import sqlite3
import sys
import time
from collections import Counter

import pymysql

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from db_conf import DB
except Exception:
    DB = dict(host="127.0.0.1", port=3306, user="snooker",
              password="YourDbPassword", database="snooker", charset="utf8mb4")

# WSL 下访问 Windows 磁盘
SQLITE_PATH = "/mnt/e/develop/db-wst-snooker/backend/snooker.db"
BATCH = 2000

ROUND_MAP = {
    "final": "Final",
    "semi-final": "SF", "semi final": "SF", "semifinal": "SF",
    "semi-finals": "SF", "sf": "SF",
    "quarter-final": "QF", "quarter final": "QF", "quarterfinal": "QF",
    "quarter-finals": "QF", "qf": "QF",
    "last 16": "R16", "last 32": "R32", "last 64": "R64",
    "last 128": "R128", "last 96": "R96", "last 112": "R112",
    "last 144": "R144", "last 80": "R80", "last 48": "R48",
    "last 160": "R160", "last 24": "R24", "last 8": "QF",
    "last 4": "SF", "last 2": "Final",
    "round of 16": "R16", "round of 32": "R32", "round of 64": "R64",
    "round of 128": "R128",
}


def norm_round(stage):
    """Last N = 剩余 N 人(越大越早)-> R{N}；Round N = 第 N 轮-> Round{N}。"""
    s = (stage or "").strip()
    if not s or s == "?":
        return "Unknown"
    key = re.sub(r"\s+", " ", s).lower()
    if key in ROUND_MAP:
        return ROUND_MAP[key]
    m = re.match(r"^round\s*(\d+)$", key)
    if m:
        return f"Round{int(m.group(1))}"
    m = re.match(r"^last\s*(\d+)$", key)
    if m:
        n = int(m.group(1))
        return {2: "Final", 4: "SF", 8: "QF"}.get(n, f"R{n}")
    m = re.match(r"^pre-?qualifying\s*(\d+)$", key)
    if m:
        return f"PreQ{int(m.group(1))}"
    if key.startswith("group"):
        return "Group"
    if "qualif" in key:
        return "Qualifying"
    return s[:32]


def build_player_map(cur, conn, sqlite_conn, do_insert=True, verbose=True):
    """返回 alias(小写)->player_id，并补全库内缺失球员（来自 player_info）。

    do_insert=False 时（--dry）只统计缺失、不写库。
    """
    alias2pid = {}
    cur.execute("SELECT alias, player_id FROM player_alias")
    for a, p in cur.fetchall():
        if a:
            alias2pid[str(a).strip().lower()] = p
    cur.execute("SELECT player_id, name_en FROM player")
    for p, n in cur.fetchall():
        if n:
            alias2pid[str(n).strip().lower()] = p
    cur.execute("SELECT player_id, name_cn FROM player WHERE name_cn IS NOT NULL")
    for p, n in cur.fetchall():
        if n:
            alias2pid[str(n).strip().lower()] = p

    # 统计 historical_matches 里出现的名字
    sc = sqlite_conn.cursor()
    sc.execute("SELECT DISTINCT player_1, player_2 FROM historical_matches")
    used = set()
    for a, b in sc.fetchall():
        for x in (a, b):
            if x and x.strip():
                used.add(x.strip())
    missing = {n for n in used if n.lower() not in alias2pid}
    if not missing:
        if verbose:
            print(f"  球员无缺失（{len(used)} 个名字全部命中）")
        return alias2pid
    if not do_insert:
        print(f"  (dry) 库内缺失球员 {len(missing)} 名，--load 时会从 player_info 补全")
        # dry 模式仍返回已能命中的映射，便于统计 matches 缺失情况
        return alias2pid

    # 从 player_info 取国籍
    info = {}
    sc.execute("SELECT full_name, country FROM player_info")
    for fn, c in sc.fetchall():
        if fn:
            info[str(fn).strip().lower()] = (fn.strip(), (c or "").strip() or None)

    cur.execute("SELECT COALESCE(MAX(player_id),0) FROM player")
    next_pid = cur.fetchone()[0] + 1
    cur.execute("SELECT player_id, name_en FROM player")
    name2pid = {str(n).strip().lower(): p for p, n in cur.fetchall() if n}

    added = 0
    todo = sorted(missing)
    for nm in todo:
        if not nm:
            continue
        key = nm.strip().lower()
        pid = name2pid.get(key)
        nat = (info.get(key) or (None, None))[1]
        if pid is None:
            try:
                cur.execute("INSERT INTO player (player_id, name_en, nationality) "
                            "VALUES (%s,%s,%s)", (next_pid, nm[:128], nat))
                name2pid[key] = next_pid
                alias2pid[key] = next_pid
                next_pid += 1
                added += 1
            except Exception:
                cur.execute("SELECT player_id FROM player WHERE name_en=%s", (nm[:128],))
                row = cur.fetchone()
                if not row:
                    continue
                pid = row[0]
                alias2pid[key] = pid
        else:
            alias2pid[key] = pid
    conn.commit()
    print(f"  + 从 player_info 补全球员 {added} 名（historical_matches 中出现但库内没有）")
    return alias2pid


def parse_winner(scores, p1, p2):
    """从 scores 文本推导胜者与聚合比分。

    单对如 '10-8' -> 比赛比分；多对如 '57-20; 54-47' -> 逐局比分，按局数计胜者。
    """
    if not scores:
        return None, None
    pairs = re.findall(r"(\d+)\s*-\s*(\d+)", scores)
    if not pairs:
        return None, None
    if len(pairs) == 1:
        a, b = int(pairs[0][0]), int(pairs[0][1])
        return (p1 if a > b else (p2 if b > a else None)), f"{a}-{b}"
    w1 = sum(1 for a, b in pairs if int(a) > int(b))
    w2 = sum(1 for a, b in pairs if int(b) > int(a))
    return (p1 if w1 > w2 else (p2 if w2 > w1 else None)), f"{w1}-{w2}"


def ensure_matches_schema(cur):
    cur.execute("SHOW COLUMNS FROM matches")
    cols = {r[0] for r in cur.fetchall()}
    for col, ddl in (("best_of", "INT"), ("frame_scores", "TEXT")):
        if col not in cols:
            cur.execute(f"ALTER TABLE matches ADD COLUMN {col} {ddl}")
            print(f"  + matches.{col} 已添加")
    cur.execute("SHOW INDEX FROM matches")
    idx = {r[2] for r in cur.fetchall()}
    if "edition_id" not in idx:
        try:
            cur.execute("ALTER TABLE matches ADD INDEX idx_edition (edition_id)")
        except Exception as e:
            print(f"  ! 索引: {e}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--load", action="store_true")
    args = ap.parse_args()
    if not (args.dry or args.load):
        ap.print_help()
        return
    L = args.load

    if not os.path.exists(SQLITE_PATH):
        print(f"! 找不到 SQLite: {SQLITE_PATH}")
        return
    sconn = sqlite3.connect(SQLITE_PATH)
    sc = sconn.cursor()
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    try:
        if L:
            ensure_matches_schema(cur)
            conn.commit()

        # 届次映射
        cur.execute("SELECT src_id, edition_id FROM edition_src WHERE src='csv'")
        t2ed = {str(a): b for a, b in cur.fetchall()}
        print(f"  届次映射 {len(t2ed)} 条")

        # 球员映射 + 补全
        alias2pid = build_player_map(cur, conn, sconn, do_insert=L, verbose=True)
        print(f"  球员别名 {len(alias2pid)} 条")

        # 已有对阵（去重）
        cur.execute("SELECT edition_id, round, player1_id, player2_id FROM matches")
        seen = set()
        for e, r, p1, p2 in cur.fetchall():
            seen.add((e, r, p1, p2))
        print(f"  库内已有对阵 {len(seen)} 条")

        # ---- matches ----
        rows = []
        would = 0
        miss_p = miss_e = dup = bad = 0
        miss_names = Counter()
        t0 = time.time()
        sc.execute("SELECT tour_id, stage, best_of, player_1, player_2, scores, season "
                   "FROM historical_matches")
        for tour_id, stage, best_of, n1, n2, scores, season in sc.fetchall():
            eid = t2ed.get(str(tour_id).strip()) if tour_id is not None else None
            if not eid:
                miss_e += 1
                continue
            n1, n2 = (n1 or "").strip(), (n2 or "").strip()
            p1 = alias2pid.get(n1.lower()) if n1 else None
            p2 = alias2pid.get(n2.lower()) if n2 else None
            if not p1 or not p2 or p1 == p2:
                miss_p += 1
                for nm, pp in ((n1, p1), (n2, p2)):
                    if not pp and nm:
                        miss_names[nm] += 1
                continue
            rd = norm_round(stage)
            if (eid, rd, p1, p2) in seen:
                dup += 1
                continue
            seen.add((eid, rd, p1, p2))
            winner, score = parse_winner(scores, p1, p2)
            if winner is None:
                bad += 1
            try:
                bo = int(float(best_of)) if best_of not in (None, "") else None
            except (ValueError, TypeError):
                bo = None
            fs = (scores or "").strip() or None
            if fs and len(fs) > 6000:
                fs = fs[:6000]
            rows.append((eid, rd, p1, p2, winner, score, bo, fs))
            would += 1
            if L and len(rows) >= BATCH:
                cur.executemany("""INSERT INTO matches
                    (edition_id, round, player1_id, player2_id, winner_id,
                     score, best_of, frame_scores)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""", rows)
                conn.commit()
                rows.clear()
        if L and rows:
            cur.executemany("""INSERT INTO matches
                (edition_id, round, player1_id, player2_id, winner_id,
                 score, best_of, frame_scores)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""", rows)
            conn.commit()

        print(f"  [matches] 读取 {time.time()-t0:.1f}s ｜ 待写入(去重后) {would} ｜ "
              f"缺届次 {miss_e} ｜ 缺球员 {miss_p} ｜ 重复 {dup} ｜ 无胜者 {bad}")
        if miss_names:
            print(f"  缺失球员名 top15（共 {len(miss_names)} 个）：")
            for nm, c in miss_names.most_common(15):
                print(f"     {c:6d}  {nm}")
        cur.execute("SELECT COUNT(*) FROM matches")
        print(f"  matches 表现有 {cur.fetchone()[0]} 条")
        cur.execute("SELECT COUNT(DISTINCT edition_id) FROM matches")
        print(f"  有对阵的届次 {cur.fetchone()[0]} 个")

        # ---- ranking_record ----
        rrows = []
        rseen = set()
        cur.execute("SELECT player_id, season FROM ranking_record")
        for pid, s in cur.fetchall():
            rseen.add((pid, s))
        cur.execute("SELECT COALESCE(MAX(record_id),0) FROM ranking_record")
        next_rid = cur.fetchone()[0] + 1
        sc.execute("SELECT player_name, season, rank FROM historical_rankings")
        rmiss = 0
        for pname, season, rank in sc.fetchall():
            nm = (pname or "").strip()
            pid = alias2pid.get(nm.lower()) if nm else None
            if not pid or not season:
                rmiss += 1
                continue
            if (pid, season) in rseen:
                continue
            rseen.add((pid, season))
            rrows.append((next_rid, pid, str(season), int(rank)))
            next_rid += 1
            if L and len(rrows) >= BATCH:
                cur.executemany("""INSERT INTO ranking_record
                    (record_id, player_id, season, rank_pos, points)
                    VALUES (%s,%s,%s,%s,%s)""", [(i, p, s, r, None) for i, p, s, r in rrows])
                conn.commit()
                rrows.clear()
        if L and rrows:
            cur.executemany("""INSERT INTO ranking_record
                (record_id, player_id, season, rank_pos, points)
                VALUES (%s,%s,%s,%s,%s)""", [(i, p, s, r, None) for i, p, s, r in rrows])
            conn.commit()
        print(f"  [ranking] 待写入(去重后) {len(rrows)} ｜ 跳过缺失球员/赛季 {rmiss}")
        cur.execute("SELECT COUNT(*) FROM ranking_record")
        print(f"  ranking_record 表现有 {cur.fetchone()[0]} 条")
        cur.execute("SELECT COUNT(DISTINCT season) FROM ranking_record")
        print(f"  排名史覆盖赛季 {cur.fetchone()[0]} 个")
        cur.execute("SELECT COUNT(*) FROM ranking_record WHERE rank_pos=1")
        print(f"  世界第一记录(每季#1) {cur.fetchone()[0]} 条 -> /dashboard/world-no1 可用")
    finally:
        conn.close()
        sconn.close()


if __name__ == "__main__":
    main()
