"""统一 matches.round 的命名。

历史原因库里混着两套叫法：
  - champions_build / recent_load 写入的是 CueTracker 原样名：Semi-final / Quarter-final / Last 16 …
  - match_import 写入的是归一化名：SF / QF / R16 …
后果：对阵图分列时同一轮被拆成两列、顺序错乱；对阵树回溯也失效。

本脚本把这些名字统一成归一化写法（SF / QF / R16 …），可重复执行。

必须在 WSL 内运行：
  ~/venv_snooker/bin/python normalize_rounds.py --dry
  ~/venv_snooker/bin/python normalize_rounds.py --load
"""
import argparse
import os
import re
import sys
from collections import Counter

import pymysql

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_conf import DB  # noqa: E402

FIX = {
    "semi-final": "SF", "semi-finals": "SF", "semi final": "SF",
    "semi finals": "SF", "semifinal": "SF", "semifinals": "SF", "sf": "SF",
    "quarter-final": "QF", "quarter-finals": "QF", "quarter final": "QF",
    "quarter finals": "QF", "quarterfinal": "QF", "quarterfinals": "QF", "qf": "QF",
    "last 8": "QF", "last 4": "SF", "last 2": "Final",
    "last 16": "R16", "last 32": "R32", "last 64": "R64", "last 128": "R128",
    "last 96": "R96", "last 112": "R112", "last 144": "R144", "last 80": "R80",
    "last 48": "R48", "last 160": "R160", "last 24": "R24", "last 12": "R12",
    "round of 16": "R16", "round of 32": "R32", "round of 64": "R64",
    "round of 128": "R128", "round of 256": "R256",
    # 注意：「Round N」是「第 N 轮」（资格赛阶段，序号越小越早），
    # 与「Last N」（剩余 N 人，数字越大越早）语义相反，不能都写成 R{N}。
    "final": "Final", "?": "Unknown", "": "Unknown",
    "n/a": "Unknown", "tbd": "Unknown",
}


def norm(r):
    if r is None:
        return "Unknown"
    s = re.sub(r"\s+", " ", str(r)).strip()
    if not s:
        return "Unknown"
    key = s.lower()
    if key in FIX:
        return FIX[key]
    m = re.match(r"^round\s*(\d+)$", key)
    if m:
        return f"Round{int(m.group(1))}"
    m = re.match(r"^last\s*(\d+)$", key)
    if m:
        n = int(m.group(1))
        return {2: "Final", 4: "SF", 8: "QF"}.get(n, f"R{n}")
    m = re.match(r"^pre-?qualifying\s*(\d+)$", key)
    if m:
        return f"PreQ{int(m.group(1))}"
    if key.startswith("group"):
        return "Group"
    if "qualif" in key:
        return "Qualifying"
    return s


# 把早期误归一化产生的 R1..R15 还原成 Round N（CSV 里没有字面 R\d+）
LEGACY_ROUND = {f"R{i}": f"Round{i}" for i in range(1, 16)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--load", action="store_true")
    args = ap.parse_args()
    if not (args.dry or args.load):
        ap.print_help()
        return
    L = args.load

    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    try:
        cur.execute("SELECT round, COUNT(*) FROM matches GROUP BY round ORDER BY 2 DESC")
        rows = cur.fetchall()
        print(f"当前 {len(rows)} 种轮次写法：")
        plan = []
        for r, n in rows:
            t = LEGACY_ROUND.get(str(r), norm(r))
            if t != r:
                plan.append((t, r))
            print(f"  {str(r)[:24]:24s} {n:7d}  ->  {t}")

        print(f"\n需要改名的写法 {len(plan)} 种")
        if L and plan:
            total = 0
            for t, old in plan:
                cur.execute(
                    "UPDATE matches SET round=%s WHERE round <=> %s", (t, old))
                total += cur.rowcount
                print(f"  {str(old)[:24]:24s} -> {t:10s} 改 {cur.rowcount} 行")
            conn.commit()
            print(f"共更新 {total} 行")

        cur.execute("SELECT round, COUNT(*) FROM matches GROUP BY round ORDER BY 2 DESC LIMIT 18")
        print("\n改名后：" + ("" if L else "（dry 未写入，下面是改动前的样子）"))
        for r, n in cur.fetchall():
            print(f"  {str(r)[:24]:24s} {n:7d}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
