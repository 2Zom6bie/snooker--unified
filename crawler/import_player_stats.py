# -*- coding: utf-8 -*-
"""C1/C2：球员生涯单杆统计入库。

从 player_break 聚合每个球员：
  - career_50_plus: 生涯 50+ 单杆总数
  - career_centuries: 生涯破百数（100+）
  - career_high_break: 生涯最高单杆
  - career_147: 147 满分杆次数

写入 player 表新字段（幂等：每次重算覆盖）。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_conf import DB
import pymysql


def ensure_columns(cur):
    cols = [r[0] for r in cur.execute("SHOW COLUMNS FROM player") or []]
    # 上面 execute 返回 None，改用 fetch
    pass


def ensure_columns2(cur):
    cur.execute("SHOW COLUMNS FROM player")
    cols = {r[0] for r in cur.fetchall()}
    additions = [
        ("career_50_plus", "INT NOT NULL DEFAULT 0"),
        ("career_high_break", "INT NOT NULL DEFAULT 0"),
        ("career_147", "INT NOT NULL DEFAULT 0"),
        ("season_centuries", "INT NOT NULL DEFAULT 0"),
    ]
    for name, ddl in additions:
        if name not in cols:
            cur.execute(f"ALTER TABLE player ADD COLUMN {name} {ddl}")
            print(f"  + player.{name} 已添加")


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    ensure_columns2(cur)
    conn.commit()

    # 聚合 player_break
    cur.execute("""
        SELECT player_id,
               COUNT(*) AS c50,
               SUM(CASE WHEN break_score >= 100 THEN 1 ELSE 0 END) AS cc,
               MAX(break_score) AS high,
               SUM(CASE WHEN break_score = 147 THEN 1 ELSE 0 END) AS c147
        FROM player_break
        GROUP BY player_id
    """)
    stats = cur.fetchall()
    print(f"待更新球员: {len(stats)}")

    # 批量更新（用临时表 + JOIN 更高效，但数据量 1783 人，直接逐条即可）
    for pid, c50, cc, high, c147 in stats:
        # century_breaks 已有字段：取 max(现有, 新算) 以保留 WST 官方值
        cur.execute("""
            UPDATE player SET
                career_50_plus = %s,
                career_high_break = GREATEST(career_high_break, %s),
                career_147 = GREATEST(career_147, %s),
                century_breaks = GREATEST(century_breaks, %s)
            WHERE player_id = %s
        """, (c50, high, c147, cc, pid))
    conn.commit()

    # 验证
    cur.execute("""
        SELECT name_en, name_cn, career_50_plus, career_high_break, career_147, century_breaks
        FROM player
        WHERE career_50_plus > 0
        ORDER BY career_50_plus DESC LIMIT 10
    """)
    print("\n50+ 单杆最多的球员:")
    for r in cur.fetchall():
        print(f"  {r[0]} ({r[1]}): 50+={r[2]}, 最高={r[3]}, 147={r[4]}, 破百={r[5]}")

    conn.close()
    print("\nC1/C2 完成")


if __name__ == "__main__":
    main()
