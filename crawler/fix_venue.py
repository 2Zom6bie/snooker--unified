# -*- coding: utf-8 -*-
"""
清洗 edition.venue 的解析脏值。

CueTracker 届次页里 "Qualifiers Venue Total …" 这段表格会让旧的 field(soup,'Venue')
抓到 "Total" 之类的假值，需要清掉，避免赛事详情页显示「举办地：Total」。

用法（WSL 内）：~/venv_snooker/bin/python fix_venue.py
"""
import pymysql

DB = dict(host="127.0.0.1", port=3306, user="snooker",
          password="YourDbPassword", database="snooker", charset="utf8mb4")

BAD = {"total", "qualifiers", "venue", "-", "—", "n/a", "na", "unknown"}


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    cur.execute("SELECT edition_id, venue FROM edition")
    rows = cur.fetchall()
    fixed = 0
    for eid, v in rows:
        if not v:
            continue
        s = v.strip()
        if s.lower() in BAD or len(s) <= 2 or s.isdigit():
            cur.execute("UPDATE edition SET venue=NULL WHERE edition_id=%s", (eid,))
            fixed += 1
    conn.commit()
    print(f"清洗 venue 脏值：{fixed} / {len(rows)} 条")

    cur.execute("""SELECT venue, COUNT(*) FROM edition
                   WHERE venue IS NOT NULL GROUP BY venue ORDER BY 2 DESC LIMIT 10""")
    for v, c in cur.fetchall():
        print(f"  {v[:40]:40s} {c}")
    conn.close()


if __name__ == "__main__":
    main()
