# -*- coding: utf-8 -*-
"""
合并重复球员（同一人不同写法，如 David Gilbert / Dave Gilbert）。

仅处理高置信组：国籍相同 + 出生年相同 + 生涯破百数相同且 >= 50
（破百数小的时候同国籍同年龄的业余球员容易巧合撞值，会造成误合并）。

合并动作：
1. 保留 player_id 较小的作为主记录（通常为原始爬取记录，字段更全）
2. matches / career_event / ranking_record / player_alias 中的 player_id 改指向主记录
   （head_to_head 涉及两列，一并处理）
3. 删除被合并的多余球员
4. 冠军数取两者最大值（同一冠军不重复累加）
"""
import argparse
import pymysql

MIN_BREAKS = 50


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真正执行合并（默认仅预览）")
    args = ap.parse_args()

    conn = pymysql.connect(host="127.0.0.1", user="snooker", password="YourDbPassword",
                           database="snooker", charset="utf8mb4")
    cur = conn.cursor()

    # 找出高置信重复组
    cur.execute("""SELECT player_id, name_en, nationality, born_year, century_breaks,
                          ranking_titles, triple_crown_titles
                   FROM player
                   WHERE century_breaks >= %s AND nationality IS NOT NULL AND born_year IS NOT NULL
                   ORDER BY player_id""", (MIN_BREAKS,))
    rows = cur.fetchall()

    from collections import defaultdict
    groups = defaultdict(list)
    for r in rows:
        groups[(r[2], r[3], r[4])].append(r)
    dups = {k: v for k, v in groups.items() if len(v) > 1}

    print(f"破百 >= {MIN_BREAKS} 的球员：{len(rows)}")
    print(f"高置信重复组：{len(dups)}")
    if not dups:
        conn.close()
        return

    for k, v in dups.items():
        v_sorted = sorted(v, key=lambda r: r[0])
        main_p = v_sorted[0]
        others = v_sorted[1:]
        names = ", ".join(f"{r[1]}#{r[0]}" for r in v_sorted)
        print(f"\n  [{k[0]} {k[1]} 破百{k[2]}]  主记录={main_p[1]}#{main_p[0]}  合并={[r[1] for r in others]}")

        if not args.apply:
            continue

        # 冠军数取最大值
        max_rank = max(r[5] or 0 for r in v_sorted)
        max_triple = max(r[6] or 0 for r in v_sorted)
        cur.execute("UPDATE player SET ranking_titles=%s, triple_crown_titles=%s WHERE player_id=%s",
                    (max_rank, max_triple, main_p[0]))

        for o in others:
            oid = o[0]
            # 外键表改指向主记录（用 IGNORE 跳过会撞唯一键的行）
            cur.execute("UPDATE IGNORE matches SET player1_id=%s WHERE player1_id=%s", (main_p[0], oid))
            cur.execute("UPDATE IGNORE matches SET player2_id=%s WHERE player2_id=%s", (main_p[0], oid))
            cur.execute("UPDATE IGNORE matches SET winner_id=%s WHERE winner_id=%s", (main_p[0], oid))
            cur.execute("UPDATE IGNORE career_event SET player_id=%s WHERE player_id=%s", (main_p[0], oid))
            cur.execute("UPDATE IGNORE ranking_record SET player_id=%s WHERE player_id=%s", (main_p[0], oid))
            cur.execute("UPDATE IGNORE player_alias SET player_id=%s WHERE player_id=%s", (main_p[0], oid))
            cur.execute("UPDATE IGNORE head_to_head SET player_a_id=%s WHERE player_a_id=%s", (main_p[0], oid))
            cur.execute("UPDATE IGNORE head_to_head SET player_b_id=%s WHERE player_b_id=%s", (main_p[0], oid))
            # 残留行直接清理，避免外键约束阻止删除
            cur.execute("DELETE FROM matches WHERE player1_id=%s OR player2_id=%s OR winner_id=%s",
                        (oid, oid, oid))
            cur.execute("DELETE FROM career_event WHERE player_id=%s", (oid,))
            cur.execute("DELETE FROM ranking_record WHERE player_id=%s", (oid,))
            cur.execute("DELETE FROM player_alias WHERE player_id=%s", (oid,))
            cur.execute("DELETE FROM head_to_head WHERE player_a_id=%s OR player_b_id=%s", (oid, oid))
            cur.execute("DELETE FROM player WHERE player_id=%s", (oid,))
            print(f"    已合并 {o[1]}#{oid} -> {main_p[1]}#{main_p[0]}（冠军数 {max_rank}/{max_triple}）")

    if args.apply:
        conn.commit()
        print("\n已提交")
        # 复核
        cur.execute("""SELECT name_en, ranking_titles, century_breaks FROM player
                       WHERE name_en LIKE '%Gilbert%' AND century_breaks > 100""")
        print("复核 Gilbert：", cur.fetchall())
        cur.execute("SELECT COUNT(*) FROM player")
        print("球员总数：", cur.fetchone()[0])
    else:
        print("\n（预览模式，未修改。加 --apply 执行）")

    conn.close()


if __name__ == "__main__":
    main()
