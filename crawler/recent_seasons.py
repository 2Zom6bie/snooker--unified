# -*- coding: utf-8 -*-
"""
按赛季抓取 CueTracker 全部赛事届次（2019-2020 ~ 2026-2027），补齐 CSV 数据集之后的最新数据。

与第一版 cuetracker_import.py 的区别：
  - 第一版只抓写死的 17 个赛事 slug，漏掉了邀请赛（Champion of Champions、
    Riyadh Season Championship、Shanghai Masters）和联赛（Championship League）。
  - 本脚本改为从「赛季页 /seasons/<yyyy-yyyy>」抓全部届次链接，保证一个赛季不漏。

用法（Windows 侧，负责抓 + 解析，产出 JSON）：
  python recent_seasons.py --fetch              # 抓赛季页 + 届次页到缓存
  python recent_seasons.py --parse              # 解析缓存 -> recent_editions.json
  python recent_seasons.py --all                # 抓 + 解析
"""

import os
import re
import sys
import json
import time
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cuetracker_import as C  # 复用 fetch / cache_name / load_html

DATA_ROOT = os.environ.get("SNOOKER_DATA", r"D:\projects\snooker-data")
SEASON_DIR = os.path.join(DATA_ROOT, "seasons")
OUT_JSON = os.path.join(DATA_ROOT, "recent_editions.json")
os.makedirs(SEASON_DIR, exist_ok=True)

BASE = "https://cuetracker.net"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
# CSV 数据集覆盖到 2019/20，往前留一个赛季做交叉验证
SEASONS = ["2019-2020", "2020-2021", "2021-2022", "2022-2023",
           "2023-2024", "2024-2025", "2025-2026", "2026-2027"]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})


def get(url, dest, tries=3, min_size=2000):
    if dest and os.path.exists(dest) and os.path.getsize(dest) >= min_size:
        return True
    for i in range(tries):
        try:
            r = SESSION.get(url, timeout=45)
            if r.status_code == 200 and len(r.content) >= min_size:
                if dest:
                    with open(dest, "wb") as f:
                        f.write(r.content)
                return True
            if r.status_code == 404:
                if dest:
                    with open(dest, "w", encoding="utf-8") as f:
                        f.write("<!-- 404 -->")
                return False
        except Exception as e:
            sys.stderr.write(f"    retry {i+1}: {e}\n")
        time.sleep(1.2 * (i + 1))
    return False


def season_path(s):
    return os.path.join(SEASON_DIR, f"season_{s}.html")


def edition_status(slug, y, iid):
    """届次页的 Status 字段：Professional Ranking / Professional Invitational …
    用来区分「排名赛 / 邀请赛」，是统计总冠军数的关键口径。"""
    from bs4 import BeautifulSoup
    p = C.cache_name("edition", slug, y, iid)
    if not os.path.exists(p):
        return None
    soup = BeautifulSoup(open(p, encoding="utf-8", errors="replace").read(), "html.parser")
    for el in soup.find_all(string=lambda t: t and t.strip() == "Status:"):
        nxt = el.parent.find_next_sibling()
        if nxt:
            return nxt.get_text(" ", strip=True)
    return None


def do_fetch():
    print(">> 抓取赛季页")
    editions = []          # (slug, year, iid, season)
    seen = set()
    for s in SEASONS:
        p = season_path(s)
        ok = get(f"{BASE}/seasons/{s}", p)
        if not ok:
            print(f"  {s}: 无此赛季（跳过）")
            continue
        txt = open(p, encoding="utf-8", errors="replace").read()
        links = re.findall(r"/tournaments/([a-z0-9\-]+)/(\d{4})/(\d+)", txt)
        n = 0
        for slug, y, iid in links:
            if (slug, y, iid) in seen:
                continue
            seen.add((slug, y, iid))
            editions.append((slug, y, iid, s))
            n += 1
        print(f"  {s}: {n} 届")
        time.sleep(0.8)

    print(f">> 共 {len(editions)} 个届次，抓取届次页…")
    done = 0

    def one(it):
        slug, y, iid, s = it
        dest = C.cache_name("edition", slug, y, iid)
        return it, get(f"{BASE}/tournaments/{slug}/{y}/{iid}", dest, tries=2)

    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(one, it) for it in editions]
        for f in as_completed(futs):
            it, ok = f.result()
            done += 1
            if done % 20 == 0:
                print(f"  ... {done}/{len(editions)}")
    print(f">> 届次页抓取完成：{done}")


def do_parse():
    items = []
    for s in SEASONS:
        p = season_path(s)
        if not os.path.exists(p):
            continue
        txt = open(p, encoding="utf-8", errors="replace").read()
        for slug, y, iid in re.findall(r"/tournaments/([a-z0-9\-]+)/(\d{4})/(\d+)", txt):
            cache = C.cache_name("edition", slug, y, iid)
            if not os.path.exists(cache) or os.path.getsize(cache) < 2000:
                continue
            try:
                d = C.parse_edition(slug, y, iid)
            except Exception as e:
                sys.stderr.write(f"  parse fail {slug} {y}: {e}\n")
                continue
            if not d.get("matches"):
                continue
            d.update(slug=slug, ct_id=iid, season=s, status=edition_status(slug, y, iid))
            items.append(d)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False)
    print(f"解析 {len(items)} 届 -> {OUT_JSON}")
    # 摘要
    nofinal = [i for i in items if not any(m["round"] == "Final" for m in i["matches"])]
    print(f"  其中含 Final 的届次：{len(items) - len(nofinal)}，无 Final：{len(nofinal)}")
    for i in sorted(items, key=lambda x: -int(x.get("year") or 0))[:12]:
        fm = [m for m in i["matches"] if m["round"] == "Final"]
        w = fm[0]["winner"] if fm else "?"
        print(f"  {i['year']} {i['evt_name'][:34]:34s} [{i.get('status')}] 冠军={w}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--parse", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--seasons", help="只抓指定赛季，逗号分隔，如 2025-2026,2026-2027")
    a = ap.parse_args()
    if a.seasons:
        global SEASONS
        SEASONS = [s.strip() for s in a.seasons.split(",") if s.strip()]
        print(f">> 限定赛季：{SEASONS}")
    if a.fetch or a.all:
        do_fetch()
    if a.parse or a.all:
        do_parse()
    if not (a.fetch or a.parse or a.all):
        ap.print_help()


if __name__ == "__main__":
    main()
