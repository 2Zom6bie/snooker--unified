# -*- coding: utf-8 -*-
"""
清理 career_event 重复记录。

成因：CSV 历史数据与 CueTracker 新爬数据对同一赛事使用了不同的 title 写法
（如 "World Championship 世界锦标赛" vs "World Championship"），
导致同一球员同一年的同一冠军被写入两次。

规则：按 (player_id, year, type, description, 英文标题) 归一后分组，保留 career_id 最小的一条。
"""
import re
import argparse
import pymysql

CN_RE = re.compile(r"[\u4e00-\u9fff]+")


def norm_title(t):
    """去掉中文部分与多余空白，得到英文标题用于比对。"""
    if not t:
        return ""
    t = CN_RE.sub("", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真正执行删除（默认仅预览）")
    args = ap.parse_args()

    conn = pymysql.connect(host="127.0.0.1", user="snooker", password="YourDbPassword",
                           database="snooker", charset="utf8mb4")
    cur = conn.cursor()

    cur.execute("""SELECT career_id, player_id, year, type, title, description
                   FROM career_event""")
    rows = cur.fetchall()
    print(f"总记录：{len(rows)}")

    seen = {}
    dup_ids = []
    for cid, pid, year, typ, title, desc in rows:
        key = (pid, year, typ, desc, norm_title(title))
        if key in seen:
            dup_ids.append(cid)
        else:
            seen[key] = cid

    print(f"重复记录：{len(dup_ids)}")

    if dup_ids:
        # 抽样展示
        cur.execute("""SELECT career_id, player_id, year, type, title, description
                       FROM career_event WHERE career_id IN (%s) LIMIT 8"""
                    % ",".join(str(x) for x in dup_ids[:8]))
        print("重复样例：")
        for r in cur.fetchall():
            print("  ", r)

        if args.apply:
            # 分批删除，避免 SQL 过长
            B = 500
            for i in range(0, len(dup_ids), B):
                batch = dup_ids[i:i + B]
                cur.execute("DELETE FROM career_event WHERE career_id IN (%s)"
                            % ",".join(str(x) for x in batch))
            conn.commit()
            print(f"已删除 {len(dup_ids)} 条重复记录")
        else:
            print("（预览模式，未删除。加 --apply 执行）")

    cur.execute("SELECT COUNT(*) FROM career_event")
    print("当前 career_event 总数：", cur.fetchone()[0])

    # 校验：奥沙利文三大赛夺冠
    cur.execute("""SELECT COUNT(*) FROM career_event
                   WHERE player_id=117 AND type='三大赛' AND description='冠军'""")
    print("奥沙利文三大赛夺冠数：", cur.fetchone()[0], "（权威值 23）")
    conn.close()


if __name__ == "__main__":
    main()
