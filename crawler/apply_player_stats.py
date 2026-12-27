#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
把 cuetracker_stats.py 产出的 player_stats.json 写回数据库。

必须在 WSL 内运行（Windows 侧无法连接 WSL 内的 MySQL，会被识别为 socket-only 账户）：
  ~/venv_snooker/bin/python apply_player_stats.py

更新内容：
  1) player 表：ranking_titles / triple_crown_titles / century_breaks / nationality / born_year
  2) career_event 表：用三大赛逐届成绩重建（type='三大赛'），替换旧的窗口期数据
"""

import os
import sys
import json

import pymysql

# 在 WSL 内访问 Windows 盘符
CANDIDATES = [
    "/mnt/d/projects/snooker-data/player_stats.json",
    "/mnt/d/projects/snooker-system/crawler/player_stats.json",
]
STATS_JSON = os.environ.get("STATS_JSON")
if not STATS_JSON:
    for p in CANDIDATES:
        if os.path.exists(p):
            STATS_JSON = p
            break
if not STATS_JSON or not os.path.exists(STATS_JSON):
    sys.exit(f"找不到 player_stats.json，先运行 cuetracker_stats.py --all（Windows 侧）")

DB = dict(host="127.0.0.1", port=3306, user="snooker",
          password="YourDbPassword", database="snooker", charset="utf8mb4")

# 三大赛展示名
EVENT_LABEL = {
    "world-championship": "World Championship 世界锦标赛",
    "uk-championship": "UK Championship 英国锦标赛",
    "masters": "Masters 大师赛",
}

# 逐届成绩中文
FINISH_CN = {
    "Winner": "冠军",
    "Final": "亚军",
    "Semi-final": "四强",
    "Quarter-final": "八强",
    "Last 16": "16强",
    "Last 32": "32强",
    "Last 8": "八强",
}


def main():
    data = json.load(open(STATS_JSON, encoding="utf-8"))
    print(f"读取 {len(data)} 名球员统计：{STATS_JSON}")

    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    # slug -> player_id
    # 注意：别名有两批来源（source='cuetracker' 为原爬虫，'csv' 为本地历史数据集导入），
    # 必须全取，否则 CSV 导入的历史球员匹配不到 player_id。
    cur.execute("SELECT alias, player_id FROM player_alias")
    alias_map = dict(cur.fetchall())
    print(f"alias 映射：{len(alias_map)} 条")

    # 自管主键（career_event 无 AUTO_INCREMENT）
    cur.execute("SELECT COALESCE(MAX(career_id),0) FROM career_event")
    next_id = cur.fetchone()[0] + 1

    upd_player = 0
    ins_career = 0
    skipped = []

    # 只清空「本次会重建」的那些球员的三大赛记录，
    # 保留 CSV 导入的历史球员（如 Steve Davis）的三大赛冠军记录
    covered = [alias_map[p["slug"]] for p in data if p.get("slug") in alias_map]
    if covered:
        ph = ",".join(["%s"] * len(covered))
        cur.execute(f"DELETE FROM career_event WHERE type='三大赛' AND player_id IN ({ph})",
                    covered)
        print(f"已清空 {len(covered)} 名球员的旧三大赛 career_event：{cur.rowcount} 条")

    for p in data:
        slug = p.get("slug")
        pid = alias_map.get(slug)
        if not pid:
            skipped.append(slug)
            continue

        cur.execute(
            """UPDATE player SET ranking_titles=%s, triple_crown_titles=%s,
               century_breaks=%s, nationality=%s, born_year=%s
               WHERE player_id=%s""",
            (p.get("rankingTitles", 0), p.get("tripleCrownTitles", 0),
             p.get("centuryBreaks", 0), p.get("nationality"),
             p.get("bornYear"), pid),
        )
        upd_player += 1

        # 三大赛逐届成绩
        for ev, det in (p.get("tripleCrownDetail") or {}).items():
            label = EVENT_LABEL.get(ev, ev)
            for h in det.get("history", []):
                finish = h.get("finish", "")
                cn = FINISH_CN.get(finish, finish)
                cur.execute(
                    """INSERT INTO career_event
                       (career_id, player_id, year, type, title, description)
                       VALUES (%s,%s,%s,%s,%s,%s)""",
                    (next_id, pid, h.get("year"), "三大赛", label, cn),
                )
                next_id += 1
                ins_career += 1

    # CSV 导入的历史球员（如 Steve Davis）没有生涯统计页，
    # 用 career_event 里已导入的冠军记录聚合补全，避免显示为 0
    if covered:
        ph = ",".join(["%s"] * len(covered))
        cur.execute(f"""
            UPDATE player p SET
              ranking_titles = (
                SELECT COUNT(*) FROM career_event c
                WHERE c.player_id = p.player_id AND c.type = '排名赛'
                  AND c.description = '冠军'),
              triple_crown_titles = (
                SELECT COUNT(*) FROM career_event c
                WHERE c.player_id = p.player_id AND c.type = '三大赛'
                  AND c.description = '冠军')
            WHERE p.player_id NOT IN ({ph})
        """, covered)
        print(f"已从 career_event 聚合补全历史球员冠军数：{cur.rowcount} 名")

    conn.commit()
    print(f"\n更新 player：{upd_player} 名")
    print(f"插入 career_event（三大赛逐届）：{ins_career} 条")
    if skipped:
        print(f"未匹配到 player_id 的 slug：{len(skipped)} 个 -> {skipped[:10]}")

    # 校验
    cur.execute(
        """SELECT p.name_en, p.ranking_titles, p.triple_crown_titles, p.century_breaks
           FROM player p ORDER BY p.ranking_titles DESC LIMIT 8""")
    print("\n=== 更新后 排名赛冠军 Top8 ===")
    for n, r, t, c in cur.fetchall():
        print(f"  {n:24s} 排名赛={r:3d} 三大赛={t:3d} 破百={c:5d}")

    cur.execute(
        """SELECT p.name_en, p.triple_crown_titles, p.ranking_titles
           FROM player p ORDER BY p.triple_crown_titles DESC LIMIT 8""")
    print("\n=== 更新后 三大赛冠军 Top8 ===")
    for n, t, r in cur.fetchall():
        print(f"  {n:24s} 三大赛={t:3d} 排名赛={r:3d}")

    cur.execute("SELECT COUNT(*), SUM(century_breaks) FROM player")
    n, s = cur.fetchone()
    print(f"\n球员总数={n}  破百总数={s}")

    conn.close()


if __name__ == "__main__":
    main()
