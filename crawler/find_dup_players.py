# -*- coding: utf-8 -*-
"""
排查重复球员：同一人因名字写法不同（David Gilbert / Dave Gilbert）被建成多条记录。

判据（需同时满足，避免误伤）：
- 国籍相同
- 出生年相同
- 生涯破百数相同且 > 0（强特征，几乎不会撞）
"""
import re
from collections import defaultdict
import pymysql


def norm(n):
    return re.sub(r"[^a-z]", "", (n or "").lower())


def main():
    conn = pymysql.connect(host="127.0.0.1", user="snooker", password="YourDbPassword",
                           database="snooker", charset="utf8mb4")
    cur = conn.cursor()
    cur.execute("""SELECT player_id, name_en, nationality, born_year,
                          century_breaks, ranking_titles, triple_crown_titles
                   FROM player
                   WHERE century_breaks > 0 AND nationality IS NOT NULL AND born_year IS NOT NULL""")
    rows = cur.fetchall()
    print(f"参与比对（有破百数+国籍+出生年）：{len(rows)}")

    groups = defaultdict(list)
    for r in rows:
        key = (r[2], r[3], r[4])  # nationality, born_year, century_breaks
        groups[key].append(r)

    dups = {k: v for k, v in groups.items() if len(v) > 1}
    print(f"疑似重复组：{len(dups)}")

    for k, v in sorted(dups.items(), key=lambda x: -x[1][0][4]):
        names = " | ".join(f"{r[1]}#{r[0]}(冠{r[5]}/三{r[6]})" for r in v)
        print(f"  [{k[0]} {k[1]} 破百{k[2]}]  {names}")

    # 额外：同国籍同出生年，名字为「昵称变体」（一个是另一个的前缀/缩写）
    print("\n--- 昵称变体检查（同国籍+同出生年，名字互为子串）---")
    by_nat_year = defaultdict(list)
    for r in rows:
        by_nat_year[(r[2], r[3])].append(r)
    cnt = 0
    for k, v in by_nat_year.items():
        for i in range(len(v)):
            for j in range(i + 1, len(v)):
                a, b = norm(v[i][1]), norm(v[j][1])
                if not a or not b or a == b:
                    continue
                # 姓氏相同且名字一个是另一个前缀
                sa, sb = v[i][1].split()[-1].lower(), v[j][1].split()[-1].lower()
                if sa == sb and (a.startswith(b) or b.startswith(a)):
                    print(f"  {v[i][1]}#{v[i][0]}  <->  {v[j][1]}#{v[j][0]}  [{k[0]} {k[1]}]")
                    cnt += 1
    print(f"昵称变体：{cnt} 组")
    conn.close()


if __name__ == "__main__":
    main()
