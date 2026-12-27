# -*- coding: utf-8 -*-
"""
清理球员名中的状态后缀（如 "Alan Brookes - Not active" -> "Alan Brookes"）。

来源：CueTracker 球员页/数据集中带状态标记，被一并写进了 name_en。
若清理后与已有球员重名，则合并两条记录（保留 player_id 较小者）。
"""
import re
import argparse
import pymysql

SUFFIX_RE = re.compile(r"\s+-\s+(Not active|Not Active|Suspended|Retired|Deceased|Amateur)\s*$", re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    conn = pymysql.connect(host="127.0.0.1", user="snooker", password="YourDbPassword",
                           database="snooker", charset="utf8mb4")
    cur = conn.cursor()

    cur.execute("SELECT player_id, name_en FROM player WHERE name_en LIKE '% - %'")
    rows = cur.fetchall()
    print(f"待清理：{len(rows)}")

    # 现有名字索引（不含待清理的）
    cur.execute("""SELECT player_id, name_en FROM player
                   WHERE name_en NOT LIKE '% - %'""")
    name2pid = {}
    for pid, n in cur.fetchall():
        name2pid.setdefault(n, pid)

    rename = 0
    merged = 0
    for pid, name in rows:
        clean = SUFFIX_RE.sub("", name).strip()
        if clean == name:
            continue
        exist = name2pid.get(clean)
        if exist and exist != pid:
            # 合并：记录改指向已有球员，删除本条
            keep, drop = min(exist, pid), max(exist, pid)
            if args.apply:
                for tbl, col in [("matches", "player1_id"), ("matches", "player2_id"),
                                 ("matches", "winner_id"), ("career_event", "player_id"),
                                 ("ranking_record", "player_id"), ("player_alias", "player_id"),
                                 ("head_to_head", "player_a_id"), ("head_to_head", "player_b_id")]:
                    cur.execute(f"UPDATE IGNORE {tbl} SET {col}=%s WHERE {col}=%s", (keep, drop))
                cur.execute("DELETE FROM matches WHERE player1_id=%s OR player2_id=%s OR winner_id=%s",
                            (drop, drop, drop))
                cur.execute("DELETE FROM career_event WHERE player_id=%s", (drop,))
                cur.execute("DELETE FROM ranking_record WHERE player_id=%s", (drop,))
                cur.execute("DELETE FROM player_alias WHERE player_id=%s", (drop,))
                cur.execute("DELETE FROM head_to_head WHERE player_a_id=%s OR player_b_id=%s", (drop, drop))
                cur.execute("DELETE FROM player WHERE player_id=%s", (drop,))
            merged += 1
            print(f"  合并 {name} -> {clean}（保留 #{keep}）")
        else:
            if args.apply:
                cur.execute("UPDATE player SET name_en=%s WHERE player_id=%s", (clean, pid))
                name2pid[clean] = pid
            rename += 1

    if args.apply:
        conn.commit()

    print(f"\n重命名：{rename}   合并：{merged}   {'（已写入）' if args.apply else '（预览，加 --apply）'}")

    cur.execute("SELECT COUNT(*) FROM player WHERE name_en LIKE '% - %'")
    print("剩余带后缀：", cur.fetchone()[0])
    cur.execute("SELECT COUNT(*) FROM player")
    print("球员总数：", cur.fetchone()[0])
    conn.close()


if __name__ == "__main__":
    main()
