# -*- coding: utf-8 -*-
"""逐局比分覆盖率报告：总览 / 按轮次 / 按年份 / 按赛事 / 决赛专项。"""
import sys
sys.path.insert(0, ".")
from db_conf import DB
import pymysql

conn = pymysql.connect(**DB); cur = conn.cursor()

def q(sql, args=None):
    cur.execute(sql, args or ())
    return cur.fetchall()

print("=" * 78)
print("逐局比分覆盖率报告  (数据源: match_frame / matches.frame_scores)")
print("=" * 78)

# 1. 总览（2020+）
r = q("""SELECT COUNT(*) total,
   SUM(CASE WHEN mf.n>0 THEN 1 ELSE 0 END) with_frames,
   SUM(CASE WHEN m.frame_scores IS NOT NULL AND m.frame_scores!='' THEN 1 ELSE 0 END) with_fs,
   COALESCE(SUM(mf.n),0) frames
 FROM matches m JOIN edition e ON e.edition_id=m.edition_id
 LEFT JOIN (SELECT match_id,COUNT(*) n FROM match_frame GROUP BY match_id) mf ON mf.match_id=m.match_id
 WHERE e.year>=2020""")[0]
print(f"\n【2020+ 总览】场次 {r[0]:,} | 有逐局 {r[1]:,} ({r[1]/r[0]*100:.1f}%) | frame_scores {r[2]:,} | 逐局记录 {r[3]:,}")

# 2. 按轮次
print("\n【按轮次覆盖率 · 2020+】")
print(f"  {'轮次':<16}{'场次':>7}{'有逐局':>8}{'覆盖率':>9}")
rows = q("""SELECT m.round, COUNT(*) total, SUM(CASE WHEN mf.n>0 THEN 1 ELSE 0 END) wf
 FROM matches m JOIN edition e ON e.edition_id=m.edition_id
 LEFT JOIN (SELECT match_id,COUNT(*) n FROM match_frame GROUP BY match_id) mf ON mf.match_id=m.match_id
 WHERE e.year>=2020 GROUP BY m.round ORDER BY total DESC""")
for rnd, total, wf in rows:
    pct = wf/total*100 if total else 0
    print(f"  {str(rnd):<16}{total:>7}{wf:>8}{pct:>8.1f}%")

# 3. 按年份
print("\n【按年份覆盖率】")
rows = q("""SELECT e.year, COUNT(*) total, SUM(CASE WHEN mf.n>0 THEN 1 ELSE 0 END) wf
 FROM matches m JOIN edition e ON e.edition_id=m.edition_id
 LEFT JOIN (SELECT match_id,COUNT(*) n FROM match_frame GROUP BY match_id) mf ON mf.match_id=m.match_id
 WHERE e.year>=2019 GROUP BY e.year ORDER BY e.year""")
for y, total, wf in rows:
    print(f"  {y}: {wf}/{total} ({wf/total*100:.1f}%)")

# 4. 决赛/半决赛专项（全库）
print("\n【决赛/半决赛专项 · 全库】")
rows = q("""SELECT LOWER(m.round) rnd, COUNT(*) total, SUM(CASE WHEN mf.n>0 THEN 1 ELSE 0 END) wf
 FROM matches m LEFT JOIN (SELECT match_id,COUNT(*) n FROM match_frame GROUP BY match_id) mf ON mf.match_id=m.match_id
 WHERE LOWER(m.round) IN ('final','f','sf','semi-final','semi-finals','semi final','qf','quarter-final','quarter-finals')
 GROUP BY LOWER(m.round) ORDER BY total DESC""")
for rnd, total, wf in rows:
    print(f"  {str(rnd):<16}{wf}/{total} ({wf/total*100:.1f}%)")

# 5. 按赛事（2024+，按覆盖率排序，重点赛事）
print("\n【各赛事覆盖率 · 2024+】(有逐局/总场次)")
rows = q("""SELECT e.edition_id, ev.name, e.year, COUNT(*) total, SUM(CASE WHEN mf.n>0 THEN 1 ELSE 0 END) wf
 FROM matches m JOIN edition e ON e.edition_id=m.edition_id
 LEFT JOIN event ev ON ev.event_id=e.event_id
 LEFT JOIN (SELECT match_id,COUNT(*) n FROM match_frame GROUP BY match_id) mf ON mf.match_id=m.match_id
 WHERE e.year>=2024 GROUP BY e.edition_id,ev.name,e.year ORDER BY e.year DESC, wf DESC""")
for eid, name, year, total, wf in rows:
    print(f"  {year} ed={eid:<7} {str(name)[:22]:<22} {wf:>4}/{total:<4} ({wf/total*100:>5.1f}%)")

conn.close()
