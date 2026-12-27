"""从 matches 表真实重算球员交手记录（head_to_head）。

原表 4715 条是错的（wins_b 恒为 0），这里全部清空重算：
  - 按 (min(p1,p2), max(p1,p2)) 归一化成对
  - wins_a / wins_b 以 pair 内较小 id 为 A
  - last_event 取最近一次交手的赛事名 + 年份
  - 只保留交手 >= 1 场的组合（可按 --min 调整）

必须在 WSL 内运行：
  ~/venv_snooker/bin/python h2h_build.py --dry
  ~/venv_snooker/bin/python h2h_build.py --load
"""
import argparse
import os
import sys
from collections import defaultdict

import pymysql

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_conf import DB  # noqa: E402

BATCH = 5000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--load", action="store_true")
    ap.add_argument("--min", type=int, default=1, help="最少交手场次，默认 1")
    args = ap.parse_args()
    if not (args.dry or args.load):
        ap.print_help()
        return
    L = args.load

    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    try:
        print("统计交手记录…")
        cur.execute("""SELECT m.player1_id, m.player2_id, m.winner_id,
                              e.year, ev.name
                       FROM matches m
                       LEFT JOIN edition e ON e.edition_id = m.edition_id
                       LEFT JOIN event ev ON ev.event_id = e.event_id
                       WHERE m.player1_id IS NOT NULL
                         AND m.player2_id IS NOT NULL
                         AND m.player1_id <> m.player2_id""")
        agg = {}
        total = 0
        for p1, p2, w, year, evname in cur.fetchall():
            total += 1
            a, b = (p1, p2) if p1 < p2 else (p2, p1)
            k = (a, b)
            rec = agg.get(k)
            if rec is None:
                rec = [0, 0, 0, None, None]   # matches, winsA, winsB, lastYear, lastEv
                agg[k] = rec
            rec[0] += 1
            if w == a:
                rec[1] += 1
            elif w == b:
                rec[2] += 1
            if year and (rec[3] is None or year > rec[3]):
                rec[3] = year
                rec[4] = evname
        print(f"  扫描 {total} 场，得到 {len(agg)} 对交手组合")

        keep = [(k, v) for k, v in agg.items() if v[0] >= args.min]
        print(f"  保留（>= {args.min} 场）{len(keep)} 对")

        if L:
            cur.execute("DELETE FROM head_to_head")
            print(f"  已清空 head_to_head（{cur.rowcount} 行）")
            rows = []
            for (a, b), (n, wa, wb, y, ev) in keep:
                last = f"{ev} {y}" if ev and y else (str(y) if y else None)
                rows.append((a, b, n, wa, wb, (last or "")[:128] or None))
                if len(rows) >= BATCH:
                    cur.executemany("""INSERT INTO head_to_head
                        (player_a_id, player_b_id, matches, wins_a, wins_b,
                         last_event, updated_at)
                        VALUES (%s,%s,%s,%s,%s,%s,NOW())""", rows)
                    conn.commit()
                    rows.clear()
            if rows:
                cur.executemany("""INSERT INTO head_to_head
                    (player_a_id, player_b_id, matches, wins_a, wins_b,
                     last_event, updated_at)
                    VALUES (%s,%s,%s,%s,%s,%s,NOW())""", rows)
                conn.commit()

        cur.execute("SELECT COUNT(*) FROM head_to_head")
        print(f"  head_to_head 现有 {cur.fetchone()[0]} 条"
              + ("" if L else "（dry 未写入）"))

        # 抽查：known 对决
        cur.execute("""SELECT player_id FROM player
                       WHERE name_en IN ('Ronnie O''Sullivan','Mark Selby',
                                         'Judd Trump','John Higgins')""")
        ids = [r[0] for r in cur.fetchall()]
        if len(ids) >= 2:
            ph = ",".join(["%s"] * len(ids))
            cur.execute(f"""SELECT p1.name_en, p2.name_en, h.matches,
                                   h.wins_a, h.wins_b, h.last_event
                            FROM head_to_head h
                            JOIN player p1 ON p1.player_id = h.player_a_id
                            JOIN player p2 ON p2.player_id = h.player_b_id
                            WHERE h.player_a_id IN ({ph}) AND h.player_b_id IN ({ph})
                            ORDER BY h.matches DESC LIMIT 10""", ids + ids)
            print("  抽查 TOP 对决：")
            for a, b, n, wa, wb, ev in cur.fetchall():
                print(f"     {a} vs {b}: {n} 场 {wa}-{wb}  最近 {ev}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
