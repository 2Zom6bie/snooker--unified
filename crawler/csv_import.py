#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
导入本地历史数据集 D:/data/wstshuju（源自 cuetracker.net，覆盖 1968 ~ 2019/2020 赛季）。

用途：补齐第一版爬虫缺失的历史数据。第一版只爬了 2022-2026，
      导致球员冠军数严重偏低（奥沙利文排名赛被记为 1，实际 41）。
      这批 CSV 提供 1968-2019 的完整赛事/对阵/排名历史，
      与 CueTracker 生涯统计页交叉验证一致（到 2019 年 Ronnie 排名赛 37 冠 + 2020 后 4 冠 = 41）。

必须在 WSL 内运行（Windows 侧连不上 WSL 内的 MySQL）：
  ~/venv_snooker/bin/python csv_import.py --dry      # 只统计，不写库
  ~/venv_snooker/bin/python csv_import.py --load     # 写库
  ~/venv_snooker/bin/python csv_import.py --load --with-matches   # 连对阵明细一起导入

新记录主键从 ID_BASE 起分配，避免与现有数据（1-278 等）冲突。
"""

import os
import re
import sys
import csv
import argparse

import pymysql

SRC = os.environ.get("SNOOKER_CSV", "/mnt/d/data/wstshuju")
ID_BASE = 100000  # 新记录 ID 起始，避开现有数据

DB = dict(host="127.0.0.1", port=3306, user="snooker",
          password="YourDbPassword", database="snooker", charset="utf8mb4")

csv.field_size_limit(10 ** 9)

# 赛事类别 -> 中文
TYPE_CN = {
    "Ranking": "排名赛",
    "Non-ranking": "非排名赛",
    "Invitational": "邀请赛",
    "League": "联赛",
    "Minor Ranking": "小型排名赛",
    "World Event": "世界赛事",
    "Event": "赛事",
    "National Championship": "国家锦标赛",
    "Continental Event": "洲际赛事",
    "Tour Qualifier": "资格赛",
    "National Ranking": "国家排名赛",
    "6-reds": "六红球",
}

# 三大赛（用于标记）
TRIPLE_NAMES = {"World Championship", "UK Championship", "Masters"}


def rd(name):
    p = os.path.join(SRC, name)
    if not os.path.exists(p):
        print(f"  ! 缺少 {name}")
        return []
    with open(p, encoding="utf-8", errors="replace", newline="") as fh:
        return list(csv.DictReader(fh))


def slug_from_url(u):
    if not u:
        return None
    m = re.search(r"/players/([^/?#]+)", u)
    return m.group(1) if m else None


def norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--load", action="store_true")
    ap.add_argument("--with-matches", action="store_true")
    ap.add_argument("--career-only", action="store_true",
                    help="只重建冠军记录（清理旧的 CSV 冠军记录后重新导入）")
    args = ap.parse_args()
    if not (args.dry or args.load):
        ap.print_help()
        return

    print(f"数据源：{SRC}")
    players_r = rd("players_r.csv")
    tourns = rd("tournaments.csv")
    finals = rd("final_tourn_df.csv")
    ranks = rd("WS_ranks.csv")
    number_ones = rd("number_ones.csv")
    print(f"  球员 {len(players_r)} / 赛事届次 {len(tourns)} / 冠军记录 {len(finals)} "
          f"/ 排名 {len(ranks)} / 世界第一 {len(number_ones)}")

    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    # ---------- 现有映射 ----------
    cur.execute("SELECT alias, player_id FROM player_alias")
    alias2pid = dict(cur.fetchall())
    cur.execute("SELECT player_id, name_en FROM player")
    pid2name = dict(cur.fetchall())
    name2pid = {norm(v): k for k, v in pid2name.items()}
    cur.execute("SELECT name, event_id FROM event")
    evname2id = {norm(k): v for k, v in cur.fetchall()}
    print(f"  现有：球员 {len(pid2name)}，别名 {len(alias2pid)}，赛事 {len(evname2id)}")

    # slug -> 球员信息（来自 CSV）
    csv_by_slug = {}
    csv_by_name = {}
    for r in players_r:
        s = r.get("id") or slug_from_url(r.get("url"))
        fn = norm(r.get("full_name"))
        if s:
            csv_by_slug[s] = r
        if fn:
            csv_by_name[fn] = r

    # ---------- 需要入库的球员集合 ----------
    # 只导入「有排名记录 / 有夺冠记录 / 已存在」的球员，避免灌入上万业余球员
    need_names = set()
    for r in ranks:
        if norm(r.get("player")):
            need_names.add(norm(r["player"]))
    for r in finals:
        if norm(r.get("Winner")):
            need_names.add(norm(r["Winner"]))
    print(f"  需要入库的球员名：{len(need_names)}")

    nid = {"player": ID_BASE, "event": ID_BASE, "edition": ID_BASE,
           "matches": ID_BASE, "rank": ID_BASE, "career": ID_BASE}
    stats = {k: 0 for k in ["player_new", "alias_new", "event_new", "edition_new",
                            "career_new", "rank_new", "match_new", "no1_new"]}

    def resolve_pid(name, slug=None):
        """球员名/slug -> player_id，必要时新建。"""
        if slug and slug in alias2pid:
            return alias2pid[slug]
        n = norm(name)
        if n in name2pid:
            return name2pid[n]
        if n in csv_by_name:
            s = csv_by_name[n].get("id")
            if s and s in alias2pid:
                return alias2pid[s]
        # 新建（dry 模式只在内存里模拟，保证后续统计口径一致）
        nid["player"] += 1
        pid = nid["player"]
        country = None
        if slug and slug in csv_by_slug:
            country = csv_by_slug[slug].get("country")
        elif n in csv_by_name:
            country = csv_by_name[n].get("country")
        if args.load:
            cur.execute("INSERT INTO player (player_id, name_en, nationality) VALUES (%s,%s,%s)",
                        (pid, n, country))
        pid2name[pid] = n
        name2pid[n] = pid
        stats["player_new"] += 1
        if slug:
            if args.load:
                cur.execute(
                    "INSERT INTO player_alias (player_id, alias, source) VALUES (%s,%s,%s)",
                    (pid, slug, "csv"))
            alias2pid[slug] = pid
            stats["alias_new"] += 1
        return pid

    if args.career_only:
        # 只重建 CSV 来源的冠军记录（特征：title 以 4 位年份开头）
        skip_others = True
        if args.load:
            cur.execute("DELETE FROM career_event WHERE title REGEXP '^[0-9]{4} '")
            print(f"\n已清理旧的 CSV 冠军记录：{cur.rowcount} 条")
            conn.commit()
        cur.execute("SELECT COALESCE(MAX(career_id),0) FROM career_event")
        nid["career"] = cur.fetchone()[0]
    else:
        skip_others = False

    # ---------- 1. 预建需要的球员 ----------
    if not skip_others:
        print("\n[1/5] 建立球员…")
        for n in sorted(need_names):
            slug = None
            if n in csv_by_name:
                slug = csv_by_name[n].get("id")
            resolve_pid(n, slug)
        print(f"  新建球员 {stats['player_new']}，新建别名 {stats['alias_new']}")

    # ---------- 2. 赛事 + 届次 ----------
    if not skip_others:
        print("\n[2/5] 导入赛事与届次…")
    tmap = {r["id"]: r for r in tourns}
    ed_by_tid = {}   # CSV tournament_id -> edition_id
    for r in ([] if skip_others else tourns):
        nm = norm(r.get("name"))
        if not nm:
            continue
        if nm not in evname2id:
            nid["event"] += 1
            eid = nid["event"]
            if args.load:
                cat = r.get("category") or ""
                cur.execute(
                    "INSERT INTO event (event_id, name, type, level) VALUES (%s,%s,%s,%s)",
                    (eid, nm, TYPE_CN.get(cat, cat), r.get("status") or ""))
            evname2id[nm] = eid
            stats["event_new"] += 1
        eid = evname2id[nm]
        # 届次
        year = None
        m = re.search(r"(\d{4})", r.get("year") or "")
        if m:
            year = int(m.group(1))
        prize = r.get("prize")
        try:
            prize_gbp = float(prize) if prize not in (None, "", "nan") else None
        except ValueError:
            prize_gbp = None
        nid["edition"] += 1
        edid = nid["edition"]
        ed_by_tid[r["id"]] = edid
        if args.load:
            venue = " / ".join(x for x in [r.get("city"), r.get("country")] if x)
            cur.execute(
                """INSERT INTO edition
                   (edition_id, event_id, year, venue, currency, prize_fund_gbp)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (edid, eid if eid and eid > 0 else None, year, venue or None,
                 "GBP", prize_gbp))
        stats["edition_new"] += 1
    print(f"  新建赛事 {stats['event_new']}，届次 {stats['edition_new']}")

    # ---------- 3. 冠军记录 -> career_event ----------
    print("\n[3/5] 导入冠军记录…")
    for r in finals:
        w = norm(r.get("Winner"))
        if not w:
            continue
        pid = resolve_pid(w)
        if pid is None:
            continue
        # 注意：final_tourn_df.csv 的 tourn_id 与 tournaments.csv 的 id 是两套 ID 体系，
        # 无法按 ID 关联，因此赛事类型直接从赛事名判断。
        season = norm(r.get("season"))
        title = norm(r.get("Tournament"))
        # "2020 World Championship" -> 事件名 "World Championship"、年份 2020
        ev_name = re.sub(r"^\d{4}\s+", "", title).strip()
        m = re.search(r"(\d{4})", title) or re.search(r"(\d{4})", season)
        year = int(m.group(1)) if m else None
        typ = TYPE_CN.get(norm(r.get("Type")), norm(r.get("Type")))
        # 三大赛单独归类，便于前端统计
        if ev_name in TRIPLE_NAMES:
            typ = "三大赛"
        nid["career"] += 1
        if args.load:
            cur.execute(
                """INSERT INTO career_event
                   (career_id, player_id, year, type, title, description)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (nid["career"], pid, year, typ, title or ev_name, "冠军"))
        stats["career_new"] += 1
    print(f"  新建冠军记录 {stats['career_new']}")

    # ---------- 4. 排名历史 ----------
    if not skip_others:
        print("\n[4/5] 导入排名历史…")
    for r in ([] if skip_others else ranks):
        p = norm(r.get("player"))
        if not p:
            continue
        pid = resolve_pid(p)
        if pid is None:
            continue
        try:
            rank = int(r.get("rank"))
        except (TypeError, ValueError):
            continue
        season = norm(r.get("season"))
        nid["rank"] += 1
        if args.load:
            cur.execute(
                """INSERT INTO ranking_record (record_id, player_id, season, rank_pos)
                   VALUES (%s,%s,%s,%s)""",
                (nid["rank"], pid, season, rank))
        stats["rank_new"] += 1
    print(f"  新建排名记录 {stats['rank_new']}")

    # ---------- 5. 对阵明细（可选） ----------
    if args.with_matches and not skip_others:
        print("\n[5/5] 导入对阵明细…")
        cnt = 0
        with open(os.path.join(SRC, "matches_r.csv"), encoding="utf-8",
                  errors="replace", newline="") as fh:
            for r in csv.DictReader(fh):
                p1 = norm(r.get("player1_name"))
                p2 = norm(r.get("player2_name"))
                if not p1 or not p2:
                    continue
                a = resolve_pid(p1, slug_from_url(r.get("player1_url")))
                b = resolve_pid(p2, slug_from_url(r.get("player2_url")))
                if not a or not b:
                    continue
                s1, s2 = r.get("score1"), r.get("score2")
                try:
                    i1, i2 = int(s1), int(s2)
                except (TypeError, ValueError):
                    i1 = i2 = None
                winner = a if (i1 is not None and i2 is not None and i1 > i2) else (
                    b if (i1 is not None and i2 is not None and i2 > i1) else None)
                nid["matches"] += 1
                if args.load:
                    cur.execute(
                        """INSERT INTO matches
                           (match_id, edition_id, round, player1_id, player2_id,
                            winner_id, score, match_date)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (nid["matches"], ed_by_tid.get(r.get("tournament_id")),
                         r.get("stage") or "", a, b, winner,
                         f"{s1}-{s2}" if s1 is not None else None,
                         r.get("date") or None))
                stats["match_new"] += 1
                cnt += 1
        print(f"  读入对阵 {cnt} 条，写入 {stats['match_new']}")

    if args.load:
        conn.commit()
        print("\n已提交。")

    print("\n========== 汇总 ==========")
    for k, v in stats.items():
        print(f"  {k:14s} {v}")
    if args.dry:
        print("\n（dry 模式，未写库。加 --load 实际导入）")

    if args.load:
        cur.execute("SELECT COUNT(*) FROM player")
        print(f"\n球员总数：{cur.fetchone()[0]}")
        cur.execute("SELECT COUNT(*) FROM edition")
        print(f"届次总数：{cur.fetchone()[0]}")
        cur.execute("SELECT COUNT(*) FROM ranking_record")
        print(f"排名记录总数：{cur.fetchone()[0]}")
        cur.execute("SELECT COUNT(*) FROM career_event")
        print(f"生涯记录总数：{cur.fetchone()[0]}")

    conn.close()


if __name__ == "__main__":
    main()
