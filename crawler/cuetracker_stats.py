#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CueTracker 球员生涯统计抓取器（第二期）

背景：第一版 cuetracker_import.py 只爬了 2022-2026 的届次，
      导致球员冠军数严重偏低（如奥沙利文排名赛只统计到 1 个，实际 41 个）。

本脚本改用 CueTracker 的「球员生涯统计页」作为权威数据源：
  1) /players/<slug>/career-total-statistics
     - Category 表：Ranking -> Winner  = 排名赛冠军数（奥沙利文 = 41）
     - Breaks 表：100s 列            = 生涯破百数（奥沙利文 = 1335）
     - 信息表：Country / Date of birth / Turned professional
  2) /players/<slug>/Tournament-Record/<event>
     逐届成绩表统计 Finish == 'Winner' 的行数
     三大赛 = world-championship + uk-championship + masters 夺冠数之和
     （奥沙利文 = 7 + 8 + 8 = 23）

用法（Windows 侧，负责抓 + 解析，产出 JSON）：
  python cuetracker_stats.py --fetch          # 抓所有球员统计页
  python cuetracker_stats.py --parse          # 解析缓存 -> player_stats.json
  python cuetracker_stats.py --all            # 抓 + 解析
  python cuetracker_stats.py --check ronnie-osullivan   # 单球员校验
"""

import os
import re
import sys
import json
import time
import glob
import argparse

import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "https://cuetracker.net"
# 存档根目录（与原始 HTML 缓存分开，避免污染 snooker-data 根目录）
DATA_ROOT = os.environ.get("SNOOKER_DATA", r"D:\projects\snooker-data")
STATS_DIR = os.path.join(DATA_ROOT, "stats")
OUT_JSON = os.path.join(DATA_ROOT, "player_stats.json")

# 三大赛 slug（奥沙利文 7+8+8=23）
TRIPLE_EVENTS = ["world-championship", "uk-championship", "masters"]

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
    "Accept-Language": "en-US,en;q=0.9",
}
SLEEP = 0.5
MIN_SIZE = 2000  # 小于此字节视为无效页

os.makedirs(STATS_DIR, exist_ok=True)


# ---------------------------------------------------------------- 抓取
def fetch(url, dest, tries=3):
    """带重试与断点续传的抓取。返回 True 表示 dest 有可用内容。"""
    if os.path.exists(dest) and os.path.getsize(dest) >= MIN_SIZE:
        return True
    for i in range(tries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=45)
            if r.status_code == 200 and len(r.content) >= MIN_SIZE:
                with open(dest, "wb") as f:
                    f.write(r.content)
                return True
            if r.status_code == 404:
                with open(dest, "w", encoding="utf-8") as f:
                    f.write("<!-- 404 -->")
                return False
        except Exception as e:
            sys.stderr.write(f"    retry {i + 1}: {e}\n")
        time.sleep(1.2 * (i + 1))
    return False


def player_slugs():
    """球员 slug 列表：优先用 all_slugs.json（由数据库 player_alias 导出），
    否则退回从 player_*.html 文件名推导。"""
    p = os.path.join(DATA_ROOT, "all_slugs.json")
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    out = []
    for f in sorted(glob.glob(os.path.join(DATA_ROOT, "player_*.html"))):
        m = re.match(r"player_(.+)\.html$", os.path.basename(f))
        if m:
            out.append(m.group(1))
    return out


def do_fetch(limit=None, only=None, workers=6):
    slugs = [only] if only else player_slugs()
    if limit:
        slugs = slugs[:limit]
    total = len(slugs)

    jobs = []
    for slug in slugs:
        jobs.append((f"{BASE}/players/{slug}/career-total-statistics",
                     os.path.join(STATS_DIR, f"cts_{slug}.html")))
        for ev in TRIPLE_EVENTS:
            jobs.append((f"{BASE}/players/{slug}/Tournament-Record/{ev}",
                         os.path.join(STATS_DIR, f"rec_{slug}_{ev}.html")))

    # 断点续传：已存在的直接跳过
    todo = [(u, d) for u, d in jobs
            if not (os.path.exists(d) and os.path.getsize(d) >= MIN_SIZE)]
    print(f"待抓取球员：{total}（每人 1 个统计页 + {len(TRIPLE_EVENTS)} 个三大赛记录页）")
    print(f"总页面 {len(jobs)}，已缓存跳过 {len(jobs) - len(todo)}，待抓 {len(todo)}，并发 {workers}")

    done = 0
    failed = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(fetch, u, d): (u, d) for u, d in todo}
        for fut in as_completed(futs):
            u, d = futs[fut]
            try:
                okp = fut.result()
            except Exception as e:
                okp = False
                sys.stderr.write(f"  ! {u}: {e}\n")
            done += 1
            if not okp:
                failed.append(u)
            if done % 100 == 0 or done == len(todo):
                print(f"  [{done}/{len(todo)}] 成功 {done - len(failed)}  失败 {len(failed)}")

    print(f"抓取结束：待抓 {len(todo)}，失败 {len(failed)}")
    if failed:
        print("  失败样例：", failed[:5])


# ---------------------------------------------------------------- 解析
def table_rows(html):
    """提取所有表格的二维文本，过滤空单元格。"""
    soup = BeautifulSoup(html, "html.parser")
    tables = []
    for tb in soup.find_all("table"):
        rs = []
        for tr in tb.find_all("tr"):
            cs = [re.sub(r"\s+", " ", td.get_text(" ", strip=True))
                  for td in tr.find_all(["td", "th"])]
            cs = [c for c in cs if c != ""]
            if cs:
                rs.append(cs)
        if rs:
            tables.append(rs)
    return tables


def to_int(s):
    if s is None:
        return None
    m = re.search(r"[\d,]+", str(s).replace(" ", ""))
    return int(m.group(0).replace(",", "")) if m else None


def parse_career(slug):
    """解析 career-total-statistics 页。"""
    p = os.path.join(STATS_DIR, f"cts_{slug}.html")
    if not os.path.exists(p):
        return None
    html = open(p, encoding="utf-8", errors="replace").read()
    T = table_rows(html)
    r = {"slug": slug, "rankingTitles": 0, "totalTitles": 0, "centuryBreaks": 0,
         "nationality": None, "bornYear": None, "turnedPro": None,
         "minorRankingTitles": 0, "invitationalTitles": 0}

    for t in T:
        for row in t:
            if not row:
                continue
            head = row[0]
            # Category 汇总表：Ranking / Total / Invitational ...
            if head in ("Ranking", "Total", "Minor Ranking", "Invitational") and len(row) >= 2:
                v = to_int(row[1])
                if v is None:
                    continue
                if head == "Ranking":
                    r["rankingTitles"] = v
                elif head == "Total":
                    r["totalTitles"] = v
                elif head == "Minor Ranking":
                    r["minorRankingTitles"] = v
                elif head == "Invitational":
                    r["invitationalTitles"] = v
            # Breaks 表：'Breaks' | 50s 60s 70s 80s 90s 100s Total
            elif head == "Breaks" and len(row) >= 8:
                v = to_int(row[6])
                if v is not None:
                    r["centuryBreaks"] = v
            # 球员信息表
            elif head == "Country:" and len(row) >= 2:
                r["nationality"] = row[1]
            elif head == "Date of birth:" and len(row) >= 2:
                m = re.search(r"((?:19|20)\d{2})", row[1])
                if m:
                    r["bornYear"] = int(m.group(1))
            elif head == "Turned professional:" and len(row) >= 2:
                v = to_int(row[1])
                if v:
                    r["turnedPro"] = v
    return r


def parse_event_record(slug, ev):
    """解析 Tournament-Record/<ev> 逐届表，返回 (夺冠次数, 逐届成绩列表)。"""
    p = os.path.join(STATS_DIR, f"rec_{slug}_{ev}.html")
    if not os.path.exists(p):
        return 0, []
    html = open(p, encoding="utf-8", errors="replace").read()
    if "<!-- 404 -->" in html[:200]:
        return 0, []
    T = table_rows(html)
    wins = 0
    hist = []
    for t in T:
        # 逐届表：Tournament | Finish | Prize Money (GBP)
        for row in t:
            # 行形如 ['2026 World Championship', 'Last 16', '30,000']
            if len(row) < 2:
                continue
            m = re.match(r"^(\d{4})\s+(.+)$", row[0])
            if not m:
                continue
            year = int(m.group(1))
            finish = row[1]
            hist.append({"year": year, "finish": finish})
            if finish.strip().lower() == "winner":
                wins += 1
    return wins, hist


def do_parse():
    # 解析所有已抓取的统计页（不限于 player_slugs，保证已缓存的不丢）
    slugs = sorted(re.match(r"cts_(.+)\.html$", os.path.basename(f)).group(1)
                   for f in glob.glob(os.path.join(STATS_DIR, "cts_*.html")))
    out = []
    miss_cts = miss_rec = 0
    for slug in slugs:
        c = parse_career(slug)
        if not c:
            miss_cts += 1
            continue
        triple = 0
        triple_detail = {}
        for ev in TRIPLE_EVENTS:
            w, hist = parse_event_record(slug, ev)
            triple += w
            if hist:
                triple_detail[ev] = {"wins": w, "history": hist}
        c["tripleCrownTitles"] = triple
        c["tripleCrownDetail"] = triple_detail
        if not triple_detail:
            miss_rec += 1
        out.append(c)

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print(f"解析完成：{len(out)} 名球员 -> {OUT_JSON}")
    print(f"缺统计页：{miss_cts}   缺三大赛记录：{miss_rec}")

    # Top 榜自检
    top = sorted(out, key=lambda x: -x["rankingTitles"])[:8]
    print("\n排名赛冠军 Top8：")
    for p in top:
        print(f"  {p['slug']:26s} 排名赛={p['rankingTitles']:3d} "
              f"三大赛={p['tripleCrownTitles']:3d} 破百={p['centuryBreaks']:5d}")
    top3 = sorted(out, key=lambda x: -x["tripleCrownTitles"])[:8]
    print("\n三大赛冠军 Top8：")
    for p in top3:
        print(f"  {p['slug']:26s} 三大赛={p['tripleCrownTitles']:3d} 排名赛={p['rankingTitles']:3d}")


def do_check(slug):
    c = parse_career(slug)
    if not c:
        print(f"{slug}: 无统计页缓存")
        return
    tot = 0
    print(f"=== {slug} ===")
    print(f"  国籍={c['nationality']} 出生年={c['bornYear']} 转职业={c['turnedPro']}")
    print(f"  排名赛冠军={c['rankingTitles']}  生涯破百={c['centuryBreaks']}")
    for ev in TRIPLE_EVENTS:
        w, hist = parse_event_record(slug, ev)
        tot += w
        yrs = [h["year"] for h in hist if h["finish"] == "Winner"]
        print(f"  {ev:20s} 夺冠 {w} 次  {sorted(yrs)}")
    print(f"  三大赛合计 = {tot}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--parse", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--check", metavar="SLUG")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    if args.check:
        do_check(args.check)
    elif args.all:
        do_fetch(limit=args.limit or None)
        do_parse()
    elif args.fetch:
        do_fetch(limit=args.limit or None)
    elif args.parse:
        do_parse()
    else:
        ap.print_help()
