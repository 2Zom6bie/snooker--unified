# -*- coding: utf-8 -*-
"""
给 player 表加 total_titles（生涯总冠军数，含邀请赛/联赛等所有类型），
并从 career_event 聚合回填。

背景：player.ranking_titles 只统计排名赛，不含邀请赛，
      而奥沙利文生涯总冠军约 80 个，需要单独口径展示。

用法（WSL 内）：
  ~/venv_snooker/bin/python add_total_titles.py
"""

import pymysql

DB = dict(host="127.0.0.1", port=3306, user="snooker",
          password="YourDbPassword", database="snooker", charset="utf8mb4")


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    cur.execute("SHOW COLUMNS FROM player LIKE 'total_titles'")
    if not cur.fetchone():
        cur.execute("ALTER TABLE player ADD COLUMN total_titles INT DEFAULT 0")
        print("已新增列 player.total_titles")

    cur.execute("""
        UPDATE player p SET total_titles = (
            SELECT COUNT(*) FROM career_event c
            WHERE c.player_id = p.player_id AND c.description = '冠军')
    """)
    print("已回填 total_titles：", cur.rowcount, "名球员")
    conn.commit()

    print("\n=== 总冠军 Top15（含邀请赛） ===")
    cur.execute("""SELECT p.name_en, p.name_cn, p.total_titles, p.ranking_titles,
                          p.triple_crown_titles, p.century_breaks
                   FROM player p WHERE p.total_titles > 0
                   ORDER BY p.total_titles DESC LIMIT 15""")
    for n, cn, tt, rt, tc, cb in cur.fetchall():
        print(f"  {(cn or n):22s} 总冠军={tt:3d}  排名赛={rt:3d}  三大赛={tc:3d}  破百={cb}")

    cur.execute("SELECT SUM(total_titles) FROM player")
    print("\n冠军人次合计：", cur.fetchone()[0])
    conn.close()


if __name__ == "__main__":
    main()
