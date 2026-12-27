# -*- coding: utf-8 -*-
"""一次性数据修复（安全、幂等）：
  1) 删除 matches 中完全重复的行（同 edition/round/p1/p2/score/date/winner），只保留 match_id 最小的一条。
     根因：wst_latest 曾被重复运行，在 edition 32(北爱) 等写入两批相同签表。
  2) 修正「比分写反」：先前 WST 爬虫把 score 写成 max-min（胜者在前），
     对 winner=p2 的场次交换成 player1-player2 顺序，使前端加粗胜者显示大分。
  3) 冠中冠 2026 无独立签表接口：改从详情接口 attributes.matches 补齐真实对阵，
     并清理只有 winner 的冠军占位 Final。

用法（WSL 内）：
  python repair_match_data.py            # 只预览，不写库
  python repair_match_data.py --apply    # 实际执行
"""
import argparse
import pymysql
from db_conf import DB
import wst_latest as WL

ap = argparse.ArgumentParser()
ap.add_argument("--apply", action="store_true")
args = ap.parse_args()
APPLY = args.apply

c = pymysql.connect(**DB)
cur = c.cursor()

# ---------- 1) 去重 ----------
cur.execute("""SELECT COUNT(*) FROM (
   SELECT 1 FROM matches
   GROUP BY edition_id, round, player1_id, player2_id, winner_id, score, match_date, best_of
   HAVING COUNT(*) > 1) t""")
dup_groups = cur.fetchone()[0]
cur.execute("""SELECT COALESCE(SUM(cnt-1),0) FROM (
   SELECT COUNT(*) cnt FROM matches
   GROUP BY edition_id, round, player1_id, player2_id, winner_id, score, match_date, best_of
   HAVING COUNT(*) > 1) t""")
dup_extra = cur.fetchone()[0]
print(f"[去重] 重复组 {dup_groups}，将删除多余行 {dup_extra}")
if APPLY and dup_extra:
    cur.execute("""DELETE m FROM matches m
      JOIN (
        SELECT MIN(match_id) keep_id, edition_id, round, player1_id, player2_id,
               winner_id, score, match_date, best_of
        FROM matches
        GROUP BY edition_id, round, player1_id, player2_id, winner_id, score, match_date, best_of
        HAVING COUNT(*) > 1) d
      ON  m.edition_id <=> d.edition_id AND m.round <=> d.round
      AND m.player1_id <=> d.player1_id AND m.player2_id <=> d.player2_id
      AND m.winner_id <=> d.winner_id AND m.score <=> d.score
      AND m.match_date <=> d.match_date AND m.best_of <=> d.best_of
      AND m.match_id > d.keep_id""")
    print(f"       实际删除 {cur.rowcount} 行")

# ---------- 2) 修正写反的比分 ----------
# winner=p2 且 score 首位>次位 => 之前按 max-min 写，交换成 player1-player2
cur.execute("""SELECT COUNT(*) FROM matches
   WHERE winner_id = player2_id AND score REGEXP '^[0-9]+-[0-9]+$'
     AND CAST(SUBSTRING_INDEX(score,'-',1) AS UNSIGNED) > CAST(SUBSTRING_INDEX(score,'-',-1) AS UNSIGNED)""")
rev_cnt = cur.fetchone()[0]
print(f"[比分] winner=p2 且分数写反的行 {rev_cnt}")
if APPLY and rev_cnt:
    cur.execute("""UPDATE matches
       SET score = CONCAT(SUBSTRING_INDEX(score,'-',-1), '-', SUBSTRING_INDEX(score,'-',1))
       WHERE winner_id = player2_id AND score REGEXP '^[0-9]+-[0-9]+$'
         AND CAST(SUBSTRING_INDEX(score,'-',1) AS UNSIGNED) > CAST(SUBSTRING_INDEX(score,'-',-1) AS UNSIGNED)""")
    print(f"       实际修正 {cur.rowcount} 行")

# ---------- 3) 冠中冠 2026 真实对阵 ----------
# 找 event + edition
cur.execute("SELECT event_id, name FROM event WHERE name LIKE '%Champion of Champions%' LIMIT 1")
row = cur.fetchone()
if not row:
    print("[冠中冠] 未找到 event，跳过")
else:
    evid = row[0]
    cur.execute("SELECT edition_id FROM edition WHERE event_id=%s AND year=2026", (evid,))
    er = cur.fetchone()
    if not er:
        print("[冠中冠] 未找到 2026 edition，跳过")
    else:
        eid = er[0]
        cur.execute("SELECT COUNT(*) FROM matches WHERE edition_id=%s AND player2_id IS NOT NULL", (eid,))
        real = cur.fetchone()[0]
        print(f"[冠中冠] edition={eid} 已有真实对阵 {real} 场")
        if APPLY and real == 0:
            # 从详情接口补齐
            tid = "31cd828e-2ab7-42b2-8e02-5141bb0d61b7"
            detail = WL.fetch_json(WL.BASE + tid)["data"]["attributes"]
            imp = WL.WT.Importer(cur, dry=False, verbose=False)
            n = WL._write_detail_matches(cur, imp, detail, eid, {})
            cur.execute("DELETE FROM matches WHERE edition_id=%s AND player2_id IS NULL AND round='Final'", (eid,))
            print(f"       补齐真实对阵 {n} 场，清理占位 {cur.rowcount} 条")

if APPLY:
    c.commit()
    print("\n已提交。")
else:
    print("\n（预览模式，未写库。加 --apply 执行）")
c.close()
