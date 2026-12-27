# -*- coding: utf-8 -*-
"""
把 recent_seasons.py 产出的 recent_editions.json（2019-2020 ~ 2026-2027 赛季，189 届）写入数据库。

与旧 cuetracker_import.py --load 的区别：
  - 旧版只认 17 个写死的赛事 slug，漏掉邀请赛（Champion of Champions、Riyadh Season
    Championship）和联赛（Championship League），导致球员「总冠军数」偏低。
  - 新版按赛季页抓全量届次，并从届次页 Status 字段判定排名赛/邀请赛口径。

必须在 WSL 内运行：
  ~/venv_snooker/bin/python recent_load.py --dry
  ~/venv_snooker/bin/python recent_load.py --load
"""

import os
import re
import json
import argparse

import pymysql

CANDIDATES = [
    "/mnt/d/projects/snooker-data/recent_editions.json",
    "/mnt/d/projects/snooker-system/crawler/recent_editions.json",
]
JSON_PATH = os.environ.get("RECENT_JSON")
if not JSON_PATH:
    for p in CANDIDATES:
        if os.path.exists(p):
            JSON_PATH = p
            break

DB = dict(host="127.0.0.1", port=3306, user="snooker",
          password="YourDbPassword", database="snooker", charset="utf8mb4")

TRIPLE = {"world championship", "uk championship", "masters"}


def norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


def key(s):
    return norm(s).lower()


def type_of(status, name):
    """Status: 'Professional Ranking' / 'Professional Invitational' ... -> 中文类别"""
    st = (status or "")
    if re.search(r"non-?ranking", st, re.I):
        return "邀请赛"
    if re.search(r"invitational", st, re.I):
        return "邀请赛"
    if re.search(r"ranking", st, re.I):
        return "排名赛"
    if re.search(r"league", st, re.I):
        return "联赛"
    if re.search(r"amateur", st, re.I):
        return "业余赛事"
    return "职业赛事"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--load", action="store_true")
    args = ap.parse_args()
    if not (args.dry or args.load):
        ap.print_help()
        return
    L = args.load

    items = json.load(open(JSON_PATH, encoding="utf-8"))
    print(f"读取 {len(items)} 届：{JSON_PATH}")

    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS edition_src (
        edition_id BIGINT NOT NULL, src VARCHAR(16) NOT NULL, src_id VARCHAR(32) NOT NULL,
        PRIMARY KEY (src, src_id), INDEX idx_ed (edition_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")

    cur.execute("SELECT alias, player_id FROM player_alias")
    alias2pid = dict(cur.fetchall())
    cur.execute("SELECT player_id, name_en FROM player")
    pid2name = dict(cur.fetchall())
    name2pid = {norm(v): k for k, v in pid2name.items()}
    cur.execute("SELECT event_id, name, type, level FROM event")
    evrows = cur.fetchall()
    by_key = {key(n): (i, t, lv) for i, n, t, lv in evrows}
    cur.execute("SELECT edition_id, event_id, year FROM edition")
    ed_idx = {}
    for eid, evid, yr in cur.fetchall():
        ed_idx.setdefault((evid, yr), []).append(eid)
    cur.execute("SELECT src, src_id, edition_id FROM edition_src")
    src_map = {(a, b): c for a, b, c in cur.fetchall()}
    # 已有对阵的届次不再重复灌入
    cur.execute("SELECT DISTINCT edition_id FROM matches")
    has_matches = {r[0] for r in cur.fetchall()}

    cur.execute("SELECT COALESCE(MAX(event_id),0) FROM event")
    next_ev = max(cur.fetchone()[0], 100000) + 1
    cur.execute("SELECT COALESCE(MAX(edition_id),0) FROM edition")
    next_ed = max(cur.fetchone()[0], 100000) + 1
    cur.execute("SELECT COALESCE(MAX(match_id),0) FROM matches")
    next_mt = max(cur.fetchone()[0], 100000) + 1
    cur.execute("SELECT COALESCE(MAX(player_id),0) FROM player")
    next_pl = max(cur.fetchone()[0], 100000) + 1

    st_new = dict(ev=0, ed=0, mt=0, pl=0, skip=0)
    # 已被本届次认领的 edition_id：同一 (赛事, 年份) 可能有多届
    # （如 Championship League 一年有邀请赛版 + 排名赛版），不能挤进同一届
    claimed = set()

    def resolve(name, slug):
        nonlocal next_pl
        if slug and slug in alias2pid:
            return alias2pid[slug]
        n = norm(name)
        if not n:
            return None
        if n in name2pid:
            return name2pid[n]
        next_pl += 1
        pid = next_pl
        if L:
            cur.execute("INSERT INTO player (player_id, name_en) VALUES (%s,%s)", (pid, n))
        pid2name[pid] = n
        name2pid[n] = pid
        st_new["pl"] += 1
        if slug:
            if L:
                cur.execute("INSERT INTO player_alias (player_id, alias, source) "
                            "VALUES (%s,%s,%s)", (pid, slug, "cuetracker"))
            alias2pid[slug] = pid
        return pid

    for it in items:
        name = norm(it.get("evt_name"))
        year = it.get("year")
        ctid = str(it.get("ct_id"))
        if not name or not year:
            continue

        # --- event ---
        k = key(name)
        if k in by_key:
            evid, etype, elev = by_key[k]
        else:
            next_ev += 1
            evid = next_ev
            etype = type_of(it.get("status"), name)
            elev = "三大赛" if k in TRIPLE else etype
            if L:
                cur.execute("INSERT INTO event (event_id, name, type, level) VALUES (%s,%s,%s,%s)",
                            (evid, name, etype, elev))
            by_key[k] = (evid, etype, elev)
            st_new["ev"] += 1

        # --- edition ---
        eid = src_map.get(("ct", ctid))
        if not eid:
            cands = [c for c in ed_idx.get((evid, year), []) if c not in claimed]
            # 优先复用已经有对阵的届次（旧爬虫留下的），避免产生重复届
            cands.sort(key=lambda c: 0 if c in has_matches else 1)
            pick = cands[0] if cands else None
            if pick:
                eid = pick
                claimed.add(pick)
            else:
                next_ed += 1
                eid = next_ed
                if L:
                    cur.execute("""INSERT INTO edition (edition_id, event_id, year, venue,
                                   currency, prize_fund_gbp) VALUES (%s,%s,%s,%s,%s,%s)""",
                                (eid, evid, year, norm(it.get("venue")) or None,
                                 "GBP", it.get("prize")))
                ed_idx.setdefault((evid, year), []).append(eid)
                st_new["ed"] += 1
            src_map[("ct", ctid)] = eid
            if L:
                cur.execute("INSERT INTO edition_src (edition_id, src, src_id) VALUES (%s,%s,%s) "
                            "ON DUPLICATE KEY UPDATE edition_id=%s", (eid, "ct", ctid, eid))

        if eid in has_matches:
            st_new["skip"] += 1
            continue

        # --- matches ---
        for m in it.get("matches", []):
            a = resolve(m.get("p1"), m.get("slug1"))
            b = resolve(m.get("p2"), m.get("slug2"))
            if not a or not b:
                continue
            s1, s2 = m.get("s1"), m.get("s2")
            if s1 is not None and s2 is not None and s1 != s2:
                w = a if s1 > s2 else b
            else:
                w = a if norm(m.get("winner")) == norm(m.get("p1")) else (
                    b if norm(m.get("winner")) == norm(m.get("p2")) else None)
            next_mt += 1
            if L:
                cur.execute("""INSERT INTO matches
                    (match_id, edition_id, round, player1_id, player2_id, winner_id,
                     score, match_date) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                            (next_mt, eid, m.get("round") or "?", a, b, w,
                             f"{s1}-{s2}" if s1 is not None else None,
                             m.get("date")))
            st_new["mt"] += 1
        has_matches.add(eid)

    if L:
        conn.commit()

    print("\n=== 汇总 ===")
    for k, v in st_new.items():
        print(f"  {k:6s} {v}")

    print("\n=== 校验 ===")
    cur.execute("SELECT COUNT(*) FROM matches WHERE round='Final'")
    print("  Final 对阵：", cur.fetchone()[0])
    cur.execute("SELECT COUNT(DISTINCT edition_id) FROM matches WHERE round='Final'")
    print("  有冠军届次：", cur.fetchone()[0])
    cur.execute("""SELECT COUNT(*) FROM edition e JOIN event v ON v.event_id=e.event_id
                   WHERE e.year>=2020""")
    print("  2020+ 届次：", cur.fetchone()[0])
    print("\n=== 2025/2026 冠军一览 ===")
    cur.execute("""SELECT e.year, v.name, v.type, p.name_en
                   FROM matches m JOIN edition e ON e.edition_id=m.edition_id
                   JOIN event v ON v.event_id=e.event_id
                   JOIN player p ON p.player_id=m.winner_id
                   WHERE m.round='Final' AND e.year>=2025
                   ORDER BY e.year DESC, v.name""")
    for y, n, t, w in cur.fetchall():
        print(f"  {y} {n[:32]:32s} [{t}] {w}")
    print("\n" + ("已提交。" if L else "（dry 模式，未写库）"))
    conn.close()


if __name__ == "__main__":
    main()
