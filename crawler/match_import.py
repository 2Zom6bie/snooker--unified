"""导入 CSV 全量对阵明细（matches_r.csv，193530 场）到 matches 表。

CSV 字段：tournament_id, match_id, date, stage, best_of,
          player1_name, player1_url, player2_name, player2_url,
          score1, score2, frames_scores, is_walkover

处理要点：
  1. tournament_id（CSV 届次）通过 edition_src 映射成 DB 的 edition_id
  2. 球员名 / cuetracker slug 通过 player_alias + player.name_en 解析成 player_id
  3. stage 归一化成统一轮次名（Semi-final -> SF，Last 16 -> R16 …）
  4. 按 (edition_id, round, p1, p2) 去重，已存在的跳过，可重复执行
  5. match_id 改为自增，新增 best_of / frame_scores 列（幂等）

必须在 WSL 内运行：
  ~/venv_snooker/bin/python match_import.py --dry
  ~/venv_snooker/bin/python match_import.py --load
"""
import argparse
import csv
import os
import re
import sys
import time
from collections import Counter

import pymysql

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_conf import DB, WSL_CSV_SRC, CSV_SRC  # noqa: E402

csv.field_size_limit(10 ** 9)

SRC_FILE = "matches_r.csv"
BATCH = 2000

# stage -> 归一化轮次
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
    """注意语义差异：
    Last N  = 剩余 N 人（数字越大越早）→ R{N}
    Round N = 第 N 轮（序号越小越早，资格赛阶段）→ Round{N}
    两者不能混为一谈，否则排序会完全颠倒。
    """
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


def pick_src():
    for p in (WSL_CSV_SRC, CSV_SRC):
        if os.path.isdir(p):
            f = os.path.join(p, SRC_FILE)
            if os.path.exists(f):
                return f
    return None


def slug_of(url):
    m = re.search(r"/players/([^/?#]+)", url or "")
    return m.group(1).lower() if m else None


def fill_players(cur, conn, csv_dir, alias2pid, verbose=True):
    """把 matches_r.csv 里出现、但库中没有的球员补进 player 表。

    CSV 的 players_r.csv 有 13640 人（含大量业余/低级别球员），
    早期 csv_import 只导入了一部分，导致 7 万场对阵因缺球员被丢弃。
    """
    pf = os.path.join(csv_dir, "players_r.csv")
    if not os.path.exists(pf):
        print(f"  ! 缺少 {pf}，跳过补全")
        return alias2pid

    # 1) 收集 matches 里出现的名字与 slug
    mp = os.path.join(csv_dir, SRC_FILE)
    used = {}          # slug -> full_name
    used_name = set()  # 无 slug 时的兜底名字
    with open(mp, encoding="utf-8", errors="replace", newline="") as fh:
        for r in csv.DictReader(fh):
            for nk, uk in (("player1_name", "player1_url"),
                           ("player2_name", "player2_url")):
                nm = (r.get(nk) or "").strip()
                sl = slug_of(r.get(uk))
                if sl:
                    used.setdefault(sl, nm)
                elif nm:
                    used_name.add(nm)

    # 2) 找出库里没有的
    missing_slugs = {s for s in used if s not in alias2pid}
    missing_names = {n for n in used_name if n.lower() not in alias2pid}
    if not missing_slugs and not missing_names:
        if verbose:
            print("  球员无缺失")
        return alias2pid

    # 3) 从 players_r.csv 取国籍等信息
    info = {}
    with open(pf, encoding="utf-8", errors="replace", newline="") as fh:
        for r in csv.DictReader(fh):
            sl = (r.get("id") or "").strip().lower()
            if sl:
                info[sl] = ((r.get("full_name") or "").strip(),
                            (r.get("country") or "").strip() or None)

    cur.execute("SELECT COALESCE(MAX(player_id),0) FROM player")
    next_pid = cur.fetchone()[0] + 1
    # player.name_en 有唯一键，按名字去重，已有球员只补别名
    cur.execute("SELECT player_id, name_en FROM player")
    name2pid = {n.strip().lower(): p for p, n in cur.fetchall() if n}

    todo = []
    for sl in sorted(missing_slugs):
        nm = used.get(sl) or (info.get(sl) or ("", None))[0] or sl
        nat = (info.get(sl) or ("", None))[1]
        todo.append((sl, nm, nat))
    name_to_slug = {v.lower(): k for k, v in used.items()}
    for nm in sorted(missing_names):
        sl = name_to_slug.get(nm.lower())
        nat = (info.get(sl) or ("", None))[1] if sl else None
        todo.append((sl, nm, nat))

    added = linked = 0
    for sl, nm, nat in todo:
        if not nm:
            continue
        key = nm.strip().lower()
        pid = name2pid.get(key)
        if pid is None:
            pid = next_pid
            try:
                cur.execute("INSERT INTO player (player_id, name_en, nationality) "
                            "VALUES (%s,%s,%s)", (pid, nm[:128], nat))
                name2pid[key] = pid
                next_pid += 1
                added += 1
            except Exception:
                # 同名并发/变体大小写冲突：回查复用
                cur.execute("SELECT player_id FROM player WHERE name_en=%s",
                            (nm[:128],))
                row = cur.fetchone()
                if not row:
                    continue
                pid = row[0]
                name2pid[key] = pid
                linked += 1
        else:
            linked += 1
        for al in {a for a in (nm, sl) if a}:
            try:
                cur.execute("INSERT INTO player_alias (player_id, alias, source) "
                            "VALUES (%s,%s,'csv')", (pid, al.strip().lower()))
            except Exception:
                pass
        alias2pid[nm.strip().lower()] = pid
        if sl:
            alias2pid[sl] = pid
    conn.commit()
    print(f"  + 补全球员 {added} 名，复用同名 {linked} 名"
          f"（matches 里出现但库中没有）")
    return alias2pid


def ensure_schema(cur):
    cur.execute("SHOW COLUMNS FROM matches")
    cols = {r[0] for r in cur.fetchall()}
    for col, ddl in (("best_of", "INT"),
                     ("frame_scores", "TEXT")):
        if col not in cols:
            cur.execute(f"ALTER TABLE matches ADD COLUMN {col} {ddl}")
            print(f"  + matches.{col} 已添加")
    # match_id 改自增（原来是手动赋值）
    cur.execute("SHOW COLUMNS FROM matches LIKE 'match_id'")
    row = cur.fetchone()
    if row and "auto_increment" not in (row[5] or "").lower():
        try:
            cur.execute("ALTER TABLE matches MODIFY match_id BIGINT NOT NULL AUTO_INCREMENT")
            print("  + matches.match_id 改为自增")
        except Exception as e:
            print(f"  ! match_id 未改自增: {e}")
    # 索引
    cur.execute("SHOW INDEX FROM matches")
    idx = {r[2] for r in cur.fetchall()}
    if "edition_id" not in idx:
        try:
            cur.execute("ALTER TABLE matches ADD INDEX idx_edition (edition_id)")
            print("  + matches.idx_edition 索引已添加")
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

    path = pick_src()
    if not path:
        print(f"! 找不到 {SRC_FILE}（已试 {WSL_CSV_SRC} / {CSV_SRC}）")
        return
    print(f"源文件: {path}")

    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    try:
        if L:
            ensure_schema(cur)
            conn.commit()

        # ---- 映射表 ----
        cur.execute("SELECT src_id, edition_id FROM edition_src WHERE src='csv'")
        t2ed = {str(a): b for a, b in cur.fetchall()}
        print(f"  届次映射 {len(t2ed)} 条")

        alias2pid = {}
        cur.execute("SELECT alias, player_id FROM player_alias")
        for a, p in cur.fetchall():
            alias2pid[str(a).strip().lower()] = p
        cur.execute("SELECT player_id, name_en FROM player")
        for p, n in cur.fetchall():
            if n:
                alias2pid[str(n).strip().lower()] = p
        cur.execute("SELECT player_id, name_cn FROM player WHERE name_cn IS NOT NULL")
        for p, n in cur.fetchall():
            if n:
                alias2pid[str(n).strip().lower()] = p
        print(f"  球员别名 {len(alias2pid)} 条")
        if L:
            alias2pid = fill_players(cur, conn, os.path.dirname(path), alias2pid)
        else:
            print("  （dry 模式不补全球员，--load 时会先补全再导入）")

        # ---- 已有对阵（去重）----
        cur.execute("SELECT edition_id, round, player1_id, player2_id FROM matches")
        seen = set()
        for e, r, p1, p2 in cur.fetchall():
            seen.add((e, r, p1, p2))
        print(f"  库内已有对阵 {len(seen)} 条")

        rows = []
        miss_p = miss_e = dup = bad = 0
        miss_names = Counter()
        t0 = time.time()
        with open(path, encoding="utf-8", errors="replace", newline="") as fh:
            for r in csv.DictReader(fh):
                eid = t2ed.get(str(r.get("tournament_id") or "").strip())
                if not eid:
                    miss_e += 1
                    continue
                n1 = (r.get("player1_name") or "").strip()
                n2 = (r.get("player2_name") or "").strip()
                u1 = (r.get("player1_url") or "").strip()
                u2 = (r.get("player2_url") or "").strip()

                def pid_of(name, url):
                    if name:
                        p = alias2pid.get(name.lower())
                        if p:
                            return p
                    m = re.search(r"/players/([^/?#]+)", url)
                    if m:
                        p = alias2pid.get(m.group(1).lower())
                        if p:
                            return p
                    return None

                p1, p2 = pid_of(n1, u1), pid_of(n2, u2)
                if not p1 or not p2 or p1 == p2:
                    miss_p += 1
                    for nm, pp in ((n1, p1), (n2, p2)):
                        if not pp and nm:
                            miss_names[nm] += 1
                    continue

                rd = norm_round(r.get("stage"))
                if (eid, rd, p1, p2) in seen:
                    dup += 1
                    continue
                seen.add((eid, rd, p1, p2))

                s1, s2 = (r.get("score1") or "").strip(), (r.get("score2") or "").strip()
                winner = None
                try:
                    if s1 != "" and s2 != "":
                        a, b = int(float(s1)), int(float(s2))
                        winner = p1 if a > b else (p2 if b > a else None)
                except ValueError:
                    pass
                if winner is None:
                    bad += 1
                score = f"{s1}-{s2}" if (s1 or s2) else None
                date = (r.get("date") or "").strip() or None
                if date:
                    date = date[:10]
                    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
                        date = None
                try:
                    bo = int(float(r.get("best_of"))) if (r.get("best_of") or "").strip() else None
                except ValueError:
                    bo = None
                fs = (r.get("frames_scores") or "").strip() or None
                if fs and len(fs) > 6000:
                    fs = fs[:6000]
                rows.append((eid, rd, p1, p2, winner, score, date, bo, fs))

                if L and len(rows) >= BATCH:
                    cur.executemany("""INSERT INTO matches
                        (edition_id, round, player1_id, player2_id, winner_id,
                         score, match_date, best_of, frame_scores)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""", rows)
                    conn.commit()
                    rows.clear()
        if L and rows:
            cur.executemany("""INSERT INTO matches
                (edition_id, round, player1_id, player2_id, winner_id,
                 score, match_date, best_of, frame_scores)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""", rows)
            conn.commit()

        print(f"  读取完成 {time.time()-t0:.1f}s")
        print(f"  待写入 {len(rows)} ｜ 缺届次 {miss_e} ｜ 缺球员 {miss_p} ｜ 重复 {dup} ｜ 无胜者 {bad}")
        if miss_names:
            print(f"  缺失球员名 top20（共 {len(miss_names)} 个不同名字）：")
            for nm, c in miss_names.most_common(20):
                print(f"     {c:6d}  {nm}")
        cur.execute("SELECT COUNT(*) FROM matches")
        print(f"  matches 表现有 {cur.fetchone()[0]} 条"
              + ("" if L else "（dry 未写入）"))
        cur.execute("SELECT COUNT(DISTINCT edition_id) FROM matches")
        print(f"  有对阵的届次 {cur.fetchone()[0]} 个")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
