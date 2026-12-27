# -*- coding: utf-8 -*-
"""B 项：单杆数据独立表入库（player_break）。

数据源：scores.csv（93 万行逐局记录，含 50plus_breaks_str 单杆）。
字段：match_id(CueTracker), frame(局号), player(1/2), score(该局得分), 50plus_breaks_str

关键：scores.csv 的 match_id 是 CueTracker ID，需映射到数据库 matches.match_id。
映射方式：复用 match_import.py 的 t2ed(赛事) + alias2pid(球员) + norm_round(轮次)，
用 matches_r.csv 建立 cuetracker_match_id -> (edition_id, round, p1, p2)，
再按 (edition_id, round, p1, p2) 反查数据库 matches.match_id。

输出 player_break 表：
  break_id    BIGINT AUTO_INCREMENT
  match_id    BIGINT  (数据库 matches.match_id)
  player_id   BIGINT  (打单杆的球员)
  frame_no    INT     (第几局)
  break_score INT     (单杆分数，>=50)
  唯一键 (match_id, player_id, frame_no, break_score)

运行（WSL 内）：
  python import_breaks.py --dry
  python import_breaks.py --load
"""
import argparse, csv, os, re, sys, time
from collections import Counter
import pymysql

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_conf import DB, WSL_CSV_SRC, CSV_SRC  # noqa: E402
import match_import as MI  # noqa: E402  复用 norm_round / slug_of 等

csv.field_size_limit(10 ** 9)
BATCH = 2000


def pick_src():
    for p in (WSL_CSV_SRC, CSV_SRC):
        if os.path.isdir(p):
            if os.path.exists(os.path.join(p, "matches_r.csv")) and \
               os.path.exists(os.path.join(p, "scores.csv")):
                return p
    return None


def ensure_schema(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS player_break (
            break_id    BIGINT NOT NULL AUTO_INCREMENT,
            match_id    BIGINT NOT NULL,
            player_id   BIGINT NOT NULL,
            frame_no    INT NOT NULL,
            break_score INT NOT NULL,
            PRIMARY KEY (break_id),
            UNIQUE KEY uk_break (match_id, player_id, frame_no, break_score),
            KEY idx_break_player (player_id),
            KEY idx_break_match (match_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)


def build_maps(cur):
    """复用 match_import 的映射：edition_src + player_alias。"""
    cur.execute("SELECT src_id, edition_id FROM edition_src WHERE src='csv'")
    t2ed = {str(a): b for a, b in cur.fetchall()}

    alias2pid = {}
    cur.execute("SELECT alias, player_id FROM player_alias")
    for a, p in cur.fetchall():
        alias2pid[str(a).strip().lower()] = p
    cur.execute("SELECT player_id, name_en FROM player")
    for p, n in cur.fetchall():
        if n:
            alias2pid[str(n).strip().lower()] = p
    return t2ed, alias2pid


def pid_of(name, url, alias2pid):
    if name:
        p = alias2pid.get(name.lower())
        if p:
            return p
    m = re.search(r"/players/([^/?#]+)", url or "")
    if m:
        p = alias2pid.get(m.group(1).lower())
        if p:
            return p
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--load", action="store_true")
    args = ap.parse_args()
    L = args.load

    base = pick_src()
    if not base:
        print("! 找不到 matches_r.csv / scores.csv")
        return
    print(f"数据目录: {base}")

    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    t2ed, alias2pid = build_maps(cur)
    print(f"届次映射 {len(t2ed)} 条, 球员别名 {len(alias2pid)} 条")

    # 库内已有 matches 的 (edition_id, round, p1, p2) -> match_id
    cur.execute("SELECT match_id, edition_id, round, player1_id, player2_id FROM matches")
    db_key_to_mid = {}
    for mid, e, r, p1, p2 in cur.fetchall():
        db_key_to_mid.setdefault((e, r, p1, p2), mid)
    print(f"库内 matches 键 {len(db_key_to_mid)} 条")

    # Step 1: 用 matches_r.csv 建立 cuetracker match_id -> db match_id
    print("Step 1: 建立 CueTracker match_id -> 数据库 match_id 映射 ...")
    ct2db = {}
    miss_e = miss_p = 0
    with open(os.path.join(base, "matches_r.csv"), encoding="utf-8", errors="replace", newline="") as fh:
        for r in csv.DictReader(fh):
            ctid = (r.get("match_id") or "").strip()
            if not ctid:
                continue
            tid = str(r.get("tournament_id") or "").strip()
            eid = t2ed.get(tid)
            if not eid:
                miss_e += 1
                continue
            p1 = pid_of(r.get("player1_name"), r.get("player1_url"), alias2pid)
            p2 = pid_of(r.get("player2_name"), r.get("player2_url"), alias2pid)
            if not p1 or not p2:
                miss_p += 1
                continue
            rd = MI.norm_round(r.get("stage"))
            mid = db_key_to_mid.get((eid, rd, p1, p2))
            if mid:
                ct2db[ctid] = mid
    print(f"  ct->db 映射 {len(ct2db)} 条 (缺届次 {miss_e}, 缺球员 {miss_p})")

    # Step 2: 用 scores.csv 提取单杆，映射到 db match_id + player_id
    print("Step 2: 解析 scores.csv 单杆 ...")
    ensure_schema(cur)

    # 反向：db match_id -> (p1, p2) 用于把 scores.csv 的 player(1/2) 映射到 player_id
    cur.execute("SELECT match_id, player1_id, player2_id FROM matches")
    mid_to_players = {m: (p1, p2) for m, p1, p2 in cur.fetchall()}

    n_break = n_miss_ct = n_miss_player = 0
    batch = []
    with open(os.path.join(base, "scores.csv"), encoding="utf-8", errors="replace", newline="") as fh:
        for r in csv.DictReader(fh):
            ctid = (r.get("match_id") or "").strip()
            db_mid = ct2db.get(ctid)
            if not db_mid:
                n_miss_ct += 1
                continue
            breaks_str = (r.get("50plus_breaks_str") or "").strip()
            if not breaks_str:
                continue
            frame = r.get("frame") or "0"
            player_side = (r.get("player") or "").strip()  # '1' 或 '2'
            players = mid_to_players.get(db_mid)
            if not players:
                n_miss_player += 1
                continue
            # 确定打单杆的球员
            if player_side == "1":
                p = players[0]
            elif player_side == "2":
                p = players[1]
            else:
                # 兜底：按 50plus_breaks_str 前缀判断（通常 'player1,player2' 或单数）
                p = players[0]
            if not p:
                n_miss_player += 1
                continue
            try:
                frame_no = int(frame)
            except ValueError:
                frame_no = 0
            # 解析单杆值（可能是逗号分隔多杆，也可能带其他字符）
            for tok in re.split(r'[,;\s]+', breaks_str):
                tok = tok.strip().strip("()")
                if tok.isdigit():
                    v = int(tok)
                    if v >= 50:
                        batch.append((db_mid, p, frame_no, v))
                        n_break += 1
            if len(batch) >= BATCH:
                if L:
                    cur.executemany(
                        "INSERT IGNORE INTO player_break (match_id, player_id, frame_no, break_score) "
                        "VALUES (%s,%s,%s,%s)", batch)
                    conn.commit()
                batch.clear()

    if batch and L:
        cur.executemany(
            "INSERT IGNORE INTO player_break (match_id, player_id, frame_no, break_score) "
            "VALUES (%s,%s,%s,%s)", batch)
        conn.commit()

    print(f"  提取单杆 {n_break} 次 (缺 ct 映射 {n_miss_ct}, 缺球员 {n_miss_player})")
    if L:
        cur.execute("SELECT COUNT(*), COUNT(DISTINCT player_id), MIN(break_score), MAX(break_score) FROM player_break")
        r = cur.fetchone()
        print(f"  player_break 已入库: {r[0]} 条, {r[1]} 名球员, 分数范围 {r[2]}~{r[3]}")
    else:
        print("  (dry 模式未写入)")
    conn.close()


if __name__ == "__main__":
    main()
