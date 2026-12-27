# -*- coding: utf-8 -*-
"""
重建「赛事历届冠军」与「球员生涯夺冠轨迹」。

背景（本次要修的两个问题）：
  1) 每项赛事的历届冠军资料不足：DB 有 2825 个届次，却只有 ~98 个有 Final 记录。
     本地 CSV 数据集的 matches_r.csv 含 2634 条 Final 对阵（冠军+亚军+比分），
     覆盖 2627 个届次 —— 这是补齐历届冠军的主要来源。
  2) 球员生涯冠军轨迹展示不全：career_event 里 17595 条 type='三大赛' 其实是
     「逐届参赛成绩」（含亚军/四强…），不是夺冠；而真正的夺冠记录只有 CSV 导入的
     一部分，2022 年之后的排名赛/邀请赛冠军（如塞尔比 2026 中国公开赛）完全缺失。

本脚本做四件事：
  [1] 建 edition_src 映射表（CSV tournament_id <-> DB edition_id），保证可重复执行
  [2] 把 CSV 的 Final 对阵写入 matches（round='Final'），历届冠军/亚军/比分就位
  [3] 清洗 career_event：删掉「参赛成绩」脏数据，只保留 description='冠军'
  [4] 从所有有 Final 的届次重新生成球员夺冠记录（含排名赛/邀请赛/联赛/三大赛）

必须在 WSL 内运行（Windows 侧连不上 WSL 内的 MySQL）：
  ~/venv_snooker/bin/python champions_build.py --dry
  ~/venv_snooker/bin/python champions_build.py --load
"""

import os
import re
import sys
import csv
import argparse

import pymysql

SRC = os.environ.get("SNOOKER_CSV", "/mnt/d/data/wstshuju")
ID_BASE = 100000

DB = dict(host="127.0.0.1", port=3306, user="snooker",
          password="YourDbPassword", database="snooker", charset="utf8mb4")

csv.field_size_limit(10 ** 9)

# 三大赛
TRIPLE = {"World Championship", "UK Championship", "Masters"}

TYPE_CN = {
    "Ranking": "排名赛",
    "Non-ranking": "邀请赛",      # 职业非排名赛（大师赛除外）对外统称邀请赛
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

# 明显的业余/青少年赛事，不计入职业冠军轨迹
AMATEUR_STATUS = {"Amateur", "Amateur/Professional", "Women", "Senior", "Junior"}


def norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


def slugof(u):
    m = re.search(r"/players/([^/?#]+)", u or "")
    return m.group(1) if m else None


def rd(name):
    p = os.path.join(SRC, name)
    if not os.path.exists(p):
        print(f"  ! 缺少 {name}")
        return []
    with open(p, encoding="utf-8", errors="replace", newline="") as fh:
        return list(csv.DictReader(fh))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--load", action="store_true")
    args = ap.parse_args()
    if not (args.dry or args.load):
        ap.print_help()
        return
    L = args.load

    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    # ---------- 建映射表 ----------
    cur.execute("""CREATE TABLE IF NOT EXISTS edition_src (
        edition_id BIGINT NOT NULL,
        src        VARCHAR(16) NOT NULL,
        src_id     VARCHAR(32) NOT NULL,
        PRIMARY KEY (src, src_id),
        INDEX idx_ed (edition_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")

    # ---------- 现有映射 ----------
    cur.execute("SELECT alias, player_id FROM player_alias")
    alias2pid = dict(cur.fetchall())
    cur.execute("SELECT player_id, name_en FROM player")
    pid2name = dict(cur.fetchall())
    name2pid = {norm(v): k for k, v in pid2name.items()}
    cur.execute("SELECT event_id, name, type FROM event")
    evrows = cur.fetchall()
    evname2id = {norm(n): i for i, n, _ in evrows}
    evtype = {i: t for i, _, t in evrows}
    cur.execute("SELECT src, src_id, edition_id FROM edition_src")
    src_map = {(a, b): c for a, b, c in cur.fetchall()}
    cur.execute("SELECT COALESCE(MAX(event_id),0) FROM event")
    next_ev = max(cur.fetchone()[0], ID_BASE) + 1
    cur.execute("SELECT COALESCE(MAX(edition_id),0) FROM edition")
    next_ed = max(cur.fetchone()[0], ID_BASE) + 1
    cur.execute("SELECT COALESCE(MAX(match_id),0) FROM matches")
    next_mt = max(cur.fetchone()[0], ID_BASE) + 1
    cur.execute("SELECT COALESCE(MAX(player_id),0) FROM player")
    next_pl = max(cur.fetchone()[0], ID_BASE) + 1

    # 已有 Final 的届次（避免重复写）
    cur.execute("SELECT edition_id FROM matches WHERE round='Final'")
    has_final = {r[0] for r in cur.fetchall()}
    # 届次索引：(event_id, year) -> [edition_id...]
    cur.execute("SELECT edition_id, event_id, year FROM edition")
    ed_idx = {}
    for eid, evid, yr in cur.fetchall():
        ed_idx.setdefault((evid, yr), []).append(eid)
    print(f"现有：球员 {len(pid2name)}，别名 {len(alias2pid)}，赛事 {len(evname2id)}，"
          f"已有 Final 届次 {len(has_final)}")

    # ---------- 读 CSV ----------
    print(f"\n读取 CSV：{SRC}")
    tourns = rd("tournaments.csv")
    finals_df = rd("final_tourn_df.csv")
    print(f"  届次 {len(tourns)} / final_tourn_df {len(finals_df)}")

    tinfo = {}
    for r in tourns:
        tinfo[r["id"]] = dict(
            name=norm(r.get("name")),
            year=int(re.search(r"(\d{4})", r.get("year") or "").group(1))
            if re.search(r"(\d{4})", r.get("year") or "") else None,
            category=norm(r.get("category")),
            status=norm(r.get("status")),
            city=norm(r.get("city")),
            country=norm(r.get("country")),
        )
    # final_tourn_df 的冠军作为兜底（比分缺失时用）
    champ_by_tid = {r["tourn_id"]: norm(r.get("Winner")) for r in finals_df}

    # ---------- 球员解析 ----------
    new_player = [0]

    def resolve(name, slug=None):
        if slug and slug in alias2pid:
            return alias2pid[slug]
        n = norm(name)
        if not n:
            return None
        if n in name2pid:
            return name2pid[n]
        # 新建
        nonlocal next_pl
        next_pl += 1
        pid = next_pl
        if L:
            cur.execute("INSERT INTO player (player_id, name_en) VALUES (%s,%s)", (pid, n))
        pid2name[pid] = n
        name2pid[n] = pid
        new_player[0] += 1
        if slug:
            if L:
                cur.execute("INSERT INTO player_alias (player_id, alias, source) "
                            "VALUES (%s,%s,%s)", (pid, slug, "csv"))
            alias2pid[slug] = pid
        return pid

    # ---------- 1+2. 赛事/届次映射 + 写 Final ----------
    print("\n[1/2] 解析 matches_r.csv 的 Final 对阵并写入…")
    ins_match = 0
    ins_ed = 0
    ins_ev = 0
    pend = []          # (edition_id, year, event_name, champ_pid, runner_pid, score)
    scanned = 0
    with open(os.path.join(SRC, "matches_r.csv"), encoding="utf-8",
              errors="replace", newline="") as fh:
        for r in csv.DictReader(fh):
            if r.get("stage") != "Final":
                continue
            scanned += 1
            tid = r.get("tournament_id")
            info = tinfo.get(tid)
            if not info or not info["name"]:
                continue
            p1n, p2n = norm(r.get("player1_name")), norm(r.get("player2_name"))
            if not p1n or not p2n:
                continue
            try:
                s1, s2 = int(r.get("score1")), int(r.get("score2"))
            except (TypeError, ValueError):
                s1 = s2 = None
            s1s, s2s = slugof(r.get("player1_url")), slugof(r.get("player2_url"))
            p1 = resolve(p1n, s1s)
            p2 = resolve(p2n, s2s)
            if not p1 or not p2:
                continue
            if s1 is not None and s2 is not None and s1 != s2:
                w, l, sc = (p1, p2, f"{s1}-{s2}") if s1 > s2 else (p2, p1, f"{s1}-{s2}")
            else:
                # 比分缺失：用 final_tourn_df 的 Winner 兜底
                cname = champ_by_tid.get(tid)
                if cname == p1n:
                    w, l, sc = p1, p2, None
                elif cname == p2n:
                    w, l, sc = p2, p1, None
                else:
                    w = l = None
                    sc = None
            if not w:
                continue

            # --- 定位/创建 edition ---
            eid = src_map.get(("csv", tid))
            if not eid:
                nm = info["name"]
                if nm not in evname2id:
                    next_ev += 1
                    evid = next_ev
                    typ = TYPE_CN.get(info["category"], info["category"] or "赛事")
                    if L:
                        cur.execute("INSERT INTO event (event_id, name, type, level) "
                                    "VALUES (%s,%s,%s,%s)",
                                    (evid, nm, typ, info["status"] or ""))
                    evname2id[nm] = evid
                    evtype[evid] = typ
                    ins_ev += 1
                evid = evname2id[nm]
                cands = ed_idx.get((evid, info["year"]), [])
                # 优先挑还没有 Final 的届次，避免把两届数据糊到一起
                pick = next((c for c in cands if c not in has_final), None) or \
                    (cands[0] if cands else None)
                if pick:
                    eid = pick
                else:
                    next_ed += 1
                    eid = next_ed
                    venue = " / ".join(x for x in [info["city"], info["country"]] if x)
                    if L:
                        cur.execute("""INSERT INTO edition
                            (edition_id, event_id, year, venue, currency)
                            VALUES (%s,%s,%s,%s,%s)""",
                                    (eid, evid, info["year"], venue or None, "GBP"))
                    ed_idx.setdefault((evid, info["year"]), []).append(eid)
                    ins_ed += 1
                src_map[("csv", tid)] = eid
                if L:
                    cur.execute("INSERT INTO edition_src (edition_id, src, src_id) "
                                "VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE edition_id=%s",
                                (eid, "csv", tid, eid))

            if eid in has_final:
                continue
            next_mt += 1
            if L:
                cur.execute("""INSERT INTO matches
                    (match_id, edition_id, round, player1_id, player2_id, winner_id, score)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                            (next_mt, eid, "Final", p1, p2, w, sc))
            has_final.add(eid)
            ins_match += 1
            pend.append((eid, info["year"], info["name"], w, l, sc, info["category"],
                         info["status"]))

    print(f"  Final 行 {scanned}，新建赛事 {ins_ev}，新建届次 {ins_ed}，"
          f"写入 Final 对阵 {ins_match}，新建球员 {new_player[0]}")

    # ---------- 3. 清洗 career_event 参赛脏数据 ----------
    print("\n[2/2] 重建球员夺冠记录…")
    if L:
        cur.execute("DELETE FROM career_event WHERE type='三大赛' AND description<>'冠军'")
        print(f"  清理三大赛参赛脏数据：{cur.rowcount} 条")
        cur.execute("DELETE FROM career_event WHERE description='冠军'")
        print(f"  清理旧夺冠记录：{cur.rowcount} 条")
        conn.commit()

    # ---------- 4. 从所有 Final 生成夺冠记录 ----------
    cur.execute("SELECT COALESCE(MAX(career_id),0) FROM career_event")
    next_cid = cur.fetchone()[0] + 1

    # 已有夺冠记录去重键
    added = set()
    cnt = 0

    def add_title(pid, year, evname, cat, status):
        nonlocal next_cid, cnt
        if not pid or not year:
            return
        key = (pid, year, norm(evname))
        if key in added:
            return
        added.add(key)
        if norm(evname) in TRIPLE:
            typ = "三大赛"
        else:
            typ = TYPE_CN.get(cat, cat or "赛事")
        if L:
            cur.execute("""INSERT INTO career_event
                (career_id, player_id, year, type, title, description)
                VALUES (%s,%s,%s,%s,%s,%s)""",
                        (next_cid, pid, year, typ, norm(evname), "冠军"))
        next_cid += 1
        cnt += 1

    # 4a. CSV 决赛（load 模式下这些已写进 matches，交给 4b 统一处理）
    if not L:
        for eid, year, evname, w, l, sc, cat, status in pend:
            add_title(w, year, evname, cat, status)

    # 4b. 库内所有 Final（含 2022-2027 爬取部分）
    # 注意：冠军联赛等分组赛制一届会有多个 Final（各小组决赛），
    # 只有「该届恰好一条 Final」才判定为真正的夺冠，否则会虚高冠军数。
    cur.execute("""SELECT m.edition_id, e.year, ev.name, ev.type, m.winner_id
                   FROM matches m
                   JOIN edition e ON e.edition_id = m.edition_id
                   JOIN event ev ON ev.event_id = e.event_id
                   WHERE m.round='Final' AND m.winner_id IS NOT NULL""")
    db_finals = cur.fetchall()
    n_by_ed = {}
    for r in db_finals:
        n_by_ed[r[0]] = n_by_ed.get(r[0], 0) + 1
    multi = 0
    for eid, year, evname, evtyp, wid in db_finals:
        if n_by_ed[eid] > 1:
            multi += 1
            continue
        add_title(wid, year, evname, evtyp, None)
    print(f"  生成夺冠记录 {cnt} 条"
          f"（库内 Final {len(db_finals)}，其中分组赛制多决赛跳过 {multi} 条）")

    if L:
        conn.commit()

    # ---------- 校验 ----------
    print("\n=== 校验 ===")
    cur.execute("SELECT COUNT(*) FROM matches WHERE round='Final'")
    print("  Final 对阵总数：", cur.fetchone()[0])
    cur.execute("SELECT COUNT(DISTINCT edition_id) FROM matches WHERE round='Final'")
    print("  有冠军的届次：", cur.fetchone()[0])
    cur.execute("SELECT type, COUNT(*) FROM career_event GROUP BY type ORDER BY 2 DESC")
    for t, c in cur.fetchall():
        print(f"  career_event {t}: {c}")

    for nm in ("Mark Selby", "Ronnie O'Sullivan", "Judd Trump"):
        cur.execute("SELECT player_id FROM player WHERE name_en=%s", (nm,))
        row = cur.fetchone()
        if not row:
            continue
        pid = row[0]
        cur.execute("SELECT COUNT(*) FROM career_event WHERE player_id=%s AND description='冠军'", (pid,))
        tot = cur.fetchone()[0]
        cur.execute("SELECT year, type, title FROM career_event WHERE player_id=%s "
                    "AND description='冠军' ORDER BY year DESC LIMIT 6", (pid,))
        print(f"  {nm}: 冠军 {tot} 个，最近：{cur.fetchall()}")

    if L:
        print("\n已提交。")
    else:
        print("\n（dry 模式，未写库。加 --load 实际导入）")
    conn.close()


if __name__ == "__main__":
    main()
