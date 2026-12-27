"""用 CueTracker 官方「对手总表」补全 head_to_head 权威交手总数。

背景：matches 表本身不完整（例：Trump vs Higgins 库里仅 48 场，CueTracker 官方为 58 场），
导致 /h2h 页面与预测的交手数偏低。CueTracker 每个球员一页
  https://cuetracker.net/players/<slug>/opponents/all-time
含该球员对所有对手的（场次, 胜场）汇总，可直接作为权威总数。

做法：
  1. 取库里按比赛场次排名靠前的知名球员（默认 top 300），推导其 CueTracker slug；
  2. 抓对手总表，解析每行（对手名, matches, wins_from_perspective）；
  3. 按归一化姓名映射到我们的 player_id；
  4. 以 (min_id,max_id) 为键 upsert 进 head_to_head（matches/wins_a/wins_b 用官方值，
     wins_a 对应较小 id 一方，与 h2h_build.py 约定一致）；不删除 matches 派生行。

必须在 WSL 内运行（连库）：
  ~/venv_snooker/bin/python h2h_authoritative.py --limit 2     # 试跑
  ~/venv_snooker/bin/python h2h_authoritative.py --limit 300   # 全量
"""
import argparse
import os
import sys
import time
import pymysql
from collections import defaultdict

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_conf import DB  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
BASE = "https://cuetracker.net"
DELAY = 0.4
TOP_N = 300


def norm_name(s):
    if not s:
        return ""
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = " ".join(s.lower().split())
    return s


def slug_of(name_en):
    return norm_name(name_en).replace(" ", "-")


def build_id_map(cur):
    """归一化姓名 -> player_id（含 name_cn / player_alias）。"""
    id_map = {}
    cur.execute("SELECT player_id, name_en, name_cn FROM player")
    for pid, ne, nc in cur.fetchall():
        for nm in (ne, nc):
            if nm:
                id_map.setdefault(norm_name(nm), pid)
    try:
        cur.execute("SELECT player_id, alias FROM player_alias")
        for pid, al in cur.fetchall():
            if al:
                id_map.setdefault(norm_name(al), pid)
    except Exception:
        pass
    return id_map


def top_players(cur, n):
    """按 matches 表中出现次数排名靠前的球员。"""
    cur.execute("""
        SELECT p.player_id, p.name_en, COUNT(*) c
        FROM (
            SELECT player1_id AS pid FROM matches
            UNION ALL
            SELECT player2_id AS pid FROM matches
        ) x
        JOIN player p ON p.player_id = x.pid
        WHERE x.pid IS NOT NULL
        GROUP BY p.player_id, p.name_en
        ORDER BY c DESC LIMIT %s
    """, (n,))
    return [(pid, ne, c) for pid, ne, c in cur.fetchall()]


def fetch_opponents(slug):
    url = f"{BASE}/players/{slug}/opponents/all-time"
    r = requests.get(url, headers=UA, timeout=30)
    if r.status_code != 200:
        return None
    soup = BeautifulSoup(r.text, "html.parser")
    out = []
    for tr in soup.find_all("table")[0].find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        # 表头跳过；数据行: ['', name, matches, wins, win%, frames, framesWon]
        if len(cells) < 4:
            continue
        name = cells[1]
        try:
            m = int(cells[2])
            w = int(cells[3])
        except (ValueError, IndexError):
            continue
        if not name or m <= 0:
            continue
        out.append((name, m, w))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=TOP_N)
    args = ap.parse_args()

    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    try:
        id_map = build_id_map(cur)
        players = top_players(cur, args.limit)
        print(f"待处理球员 {len(players)} 人，id_map 规模 {len(id_map)}")

        agg = {}  # (lo,hi) -> [matches, wins_lo, wins_hi]
        fetched = 0
        failed = 0
        for pid, ne, cnt in players:
            slug = slug_of(ne)
            try:
                rows = fetch_opponents(slug)
            except Exception as e:
                failed += 1
                print(f"  FETCH FAIL {ne} ({slug}): {e}")
                time.sleep(DELAY)
                continue
            if not rows:
                failed += 1
                print(f"  EMPTY/NOTFOUND {ne} ({slug})")
                time.sleep(DELAY)
                continue
            fetched += 1
            for opp_name, m, w in rows:
                oid = id_map.get(norm_name(opp_name))
                if not oid or oid == pid:
                    continue
                lo, hi = (pid, oid) if pid < oid else (oid, pid)
                if pid == lo:
                    # 以较小 id 球员那页为准，确定地写一次
                    agg[(lo, hi)] = [m, w, m - w]
                elif (lo, hi) not in agg:
                    # 较小 id 球员不在抓取范围时，退而用本页（反向换算）
                    agg[(lo, hi)] = [m, m - w, w]
            if fetched % 25 == 0:
                print(f"  ...已抓 {fetched} 人，累计 {len(agg)} 对")
            time.sleep(DELAY)

        print(f"抓取完成：成功 {fetched}，失败/空 {failed}，得到 {len(agg)} 对权威交手")
        # upsert
        up = 0
        ins = 0
        for (lo, hi), (m, wlo, whi) in agg.items():
            cur.execute(
                "UPDATE head_to_head SET matches=%s, wins_a=%s, wins_b=%s, updated_at=NOW() "
                "WHERE player_a_id=%s AND player_b_id=%s",
                (m, wlo, whi, lo, hi))
            if cur.rowcount == 0:
                cur.execute(
                    "INSERT INTO head_to_head(player_a_id,player_b_id,matches,wins_a,wins_b,updated_at) "
                    "VALUES(%s,%s,%s,%s,%s,NOW())",
                    (lo, hi, m, wlo, whi))
                ins += 1
            else:
                up += 1
        conn.commit()
        print(f"head_to_head upsert 完成：更新 {up} 对，新增 {ins} 对")

        # 抽查 Trump(9) vs Higgins(55)
        cur.execute(
            "SELECT matches,wins_a,wins_b,last_event FROM head_to_head "
            "WHERE (player_a_id=9 AND player_b_id=55) OR (player_a_id=55 AND player_b_id=9)")
        print("抽查 Trump(9) vs Higgins(55):", cur.fetchall())
    finally:
        conn.close()


if __name__ == "__main__":
    main()
