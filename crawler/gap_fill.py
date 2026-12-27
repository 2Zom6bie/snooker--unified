# -*- coding: utf-8 -*-
"""
增量补齐 2020-2021 赛季缺口（edition / matches / career_event）。

背景：
- 本地 CSV 数据集覆盖到 2019-20 赛季，CueTracker 爬取从 2022 起，中间 2020/2021 断层。
- 切勿使用 cuetracker_import.py --load：它会 TRUNCATE 全表，清掉已导入的 CSV 历史数据。

用法：
  python gap_fill.py --fetch          # 抓取届次页到 cache（Windows 侧可跑）
  python gap_fill.py --dry            # 预览
  python gap_fill.py --load           # 入库（必须在 WSL 内跑）
"""
import os
import re
import sys
import json
import time
import argparse
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cuetracker_import as C  # 复用 fetch / cache_name / parse_edition

GAP_FILE = os.path.join(HERE, "..", "..", "snooker-data", "gap_2020_2021.json")
BASE = "https://cuetracker.net"
TRIPLE_NAMES = {"World Championship", "UK Championship", "Masters"}


def load_gap_list():
    p = os.path.normpath(GAP_FILE)
    with open(p, encoding="utf-8") as fh:
        return [tuple(x) for x in json.load(fh)]


# ------------------------- 抓取 -------------------------
def do_fetch():
    items = load_gap_list()
    print(f"待抓取届次：{len(items)}")

    def job(t):
        slug, y, iid = t
        url = f"{BASE}/tournaments/{slug}/{y}/{iid}"
        dest = C.cache_name("edition", slug, y, iid)
        ok = C.fetch(url, dest)
        return (slug, y, iid, ok)

    ok = fail = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        for slug, y, iid, res in ex.map(job, items):
            if res:
                ok += 1
            else:
                fail += 1
                sys.stderr.write(f"  ! fail {slug} {y} {iid}\n")
    print(f"抓取完成：成功={ok} 失败={fail}")
    return ok


# ------------------------- 入库 -------------------------
def do_run(load):
    import pymysql

    conn = pymysql.connect(host="127.0.0.1", user="snooker", password="YourDbPassword",
                           database="snooker", charset="utf8mb4")
    cur = conn.cursor()

    # 当前最大 ID，从其后续接，避免与已有数据冲突
    def maxid(table, col):
        cur.execute(f"SELECT COALESCE(MAX({col}),0) FROM {table}")
        return cur.fetchone()[0]

    nid = {
        "event": maxid("event", "event_id"),
        "edition": maxid("edition", "edition_id"),
        "match": maxid("matches", "match_id"),
        "career": maxid("career_event", "career_id"),
        "player": maxid("player", "player_id"),
    }
    print("当前最大 ID：", nid)

    # 现有映射
    cur.execute("SELECT alias, player_id FROM player_alias")
    alias2pid = {a: p for a, p in cur.fetchall()}
    cur.execute("SELECT player_id, name_en FROM player")
    pid2name = dict(cur.fetchall())
    name2pid = {v: k for k, v in pid2name.items()}
    cur.execute("SELECT event_id, name FROM event")
    # event.name 有唯一键 uk_event_name，MySQL 默认排序规则大小写不敏感，
    # 因此这里统一用小写做键，避免 "Champion Of Champions" vs "Champion of Champions" 重复插入
    evname2id = {n.lower(): i for i, n in cur.fetchall() if n}
    # 已有届次去重键 (event_id, year)
    cur.execute("SELECT event_id, year FROM edition")
    existing_ed = set(cur.fetchall())

    stats = dict(event_new=0, edition_new=0, match_new=0, career_new=0,
                 player_new=0, skip_dup=0)

    def resolve_pid(name, slug):
        if not name:
            return None
        if slug and slug in alias2pid:
            return alias2pid[slug]
        if name in name2pid:
            return name2pid[name]
        # 新建
        nid["player"] += 1
        pid = nid["player"]
        if load:
            cur.execute("INSERT INTO player (player_id, name_en) VALUES (%s,%s)", (pid, name))
            if slug:
                cur.execute("INSERT INTO player_alias (player_id, alias, source) VALUES (%s,%s,%s)",
                            (pid, slug, "gap"))
                alias2pid[slug] = pid
        name2pid[name] = pid
        pid2name[pid] = name
        stats["player_new"] += 1
        return pid

    items = load_gap_list()
    print(f"\n处理 {len(items)} 个届次…")

    for slug, y, iid in items:
        try:
            ed = C.parse_edition(slug, y, iid)
        except Exception as e:
            sys.stderr.write(f"  ! parse fail {slug}/{y}/{iid}: {e}\n")
            continue

        evt_name = (ed.get("evt_name") or slug).strip()
        year = ed.get("year") or int(y)

        # event（大小写不敏感匹配，插入前再查一次兜底）
        eid = evname2id.get(evt_name.lower())
        if not eid and load:
            cur.execute("SELECT event_id FROM event WHERE LOWER(name)=LOWER(%s) LIMIT 1", (evt_name,))
            row = cur.fetchone()
            if row:
                eid = row[0]
        if not eid:
            nid["event"] += 1
            eid = nid["event"]
            if load:
                lvl = "三大赛" if evt_name in TRIPLE_NAMES else ""
                cur.execute("INSERT INTO event (event_id, name, level) VALUES (%s,%s,%s)",
                            (eid, evt_name, lvl))
            evname2id[evt_name.lower()] = eid
            stats["event_new"] += 1

        # 去重
        if (eid, year) in existing_ed:
            stats["skip_dup"] += 1
            continue

        # edition
        nid["edition"] += 1
        edid = nid["edition"]
        if load:
            cur.execute(
                """INSERT INTO edition (edition_id, event_id, year, venue, currency, prize_fund_gbp)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (edid, eid, year, ed.get("venue") or None, "GBP", ed.get("prize")))
        existing_ed.add((eid, year))
        stats["edition_new"] += 1

        # matches + 冠军
        winner_name = None
        winner_slug = None
        for mt in ed.get("matches", []):
            a = resolve_pid(mt["p1"], mt["slug1"])
            b = resolve_pid(mt["p2"], mt["slug2"])
            if not (a and b):
                continue
            s1, s2 = mt["s1"], mt["s2"]
            w = a if (s1 is not None and s2 is not None and s1 >= s2) else b
            if load:
                nid["match"] += 1
                cur.execute(
                    """INSERT INTO matches
                       (match_id, edition_id, round, player1_id, player2_id, winner_id, score, match_date)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (nid["match"], edid, mt["round"], a, b, w,
                     f"{s1}-{s2}" if s1 is not None else None, mt.get("date")))
            stats["match_new"] += 1
            if mt["round"] == "Final":
                winner_name = mt["p1"] if w == a else mt["p2"]
                winner_slug = mt["slug1"] if w == a else mt["slug2"]

        # 冠军入 career_event
        if winner_name:
            wpid = resolve_pid(winner_name, winner_slug)
            if wpid:
                typ = "三大赛" if evt_name in TRIPLE_NAMES else "排名赛"
                if load:
                    nid["career"] += 1
                    cur.execute(
                        """INSERT INTO career_event (career_id, player_id, year, type, title, description)
                           VALUES (%s,%s,%s,%s,%s,%s)""",
                        (nid["career"], wpid, year, typ, evt_name, "冠军"))
                stats["career_new"] += 1

    if load:
        conn.commit()
    conn.close()

    print("\n===== 结果 =====")
    print(f"  新建赛事     {stats['event_new']}")
    print(f"  新建届次     {stats['edition_new']}  (跳过重复 {stats['skip_dup']})")
    print(f"  新建对阵     {stats['match_new']}")
    print(f"  新建冠军记录 {stats['career_new']}")
    print(f"  新建球员     {stats['player_new']}")
    print(f"  模式         {'LOAD（已写入）' if load else 'DRY（仅预览）'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--load", action="store_true")
    args = ap.parse_args()

    if args.fetch:
        do_fetch()
    elif args.dry:
        do_run(False)
    elif args.load:
        do_run(True)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
