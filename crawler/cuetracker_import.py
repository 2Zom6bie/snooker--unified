#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CueTracker 真实数据导入器（斯诺克系统）
=======================================
两阶段（因 Windows 侧能访问 CueTracker、但连 WSL 内 MySQL 走 localhost 转发会被识别成
socket-only 账户而拒绝；故抓取在 Windows，解析入库在 WSL）：

  Windows 侧（需 requests）：
     python cuetracker_import.py --fetch
        -> 抓取 /rankings(世界第一历史) + 各大赛事届次页 + 球员页，缓存到 cache/

  WSL 侧（需 beautifulsoup4 + pymysql，用 html.parser）：
     python cuetracker_import.py --load
        -> 解析缓存，写入 MySQL(snooker)

  --dry : 只解析缓存并打印统计，不写库（联调用）
"""
import os, re, sys, time, argparse, html

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
os.makedirs(CACHE, exist_ok=True)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
DELAY = 1.0

# 大赛事 slug（CueTracker URL slug）。三大赛 + 若干排名赛。
TRIPLE = {"world-championship", "uk-championship", "masters"}
EVENTS = [
    "world-championship", "uk-championship", "masters",
    "english-open", "northern-ireland-open", "scottish-open", "welsh-open",
    "german-masters", "european-masters", "british-open",
    "international-championship", "players-championship", "tour-championship",
    "world-open", "china-open", "shanghai-masters", "saudi-arabia-snooker-masters",
]
YEARS = [2022, 2023, 2024, 2025, 2026]

BASE = "https://cuetracker.net"

# ------------------------- 抓取 -------------------------
def fetch(url, path, tries=3, skip_cached=True):
    import requests
    if skip_cached and os.path.exists(path) and os.path.getsize(path) > 2000:
        return True
    for i in range(tries):
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=45)
            if r.status_code == 200 and len(r.content) > 2000:
                open(path, "w", encoding="utf-8").write(r.text)
                return True
            print(f"  [fetch {r.status_code}] {url}")
        except Exception as e:
            print(f"  [err] {url} {e}")
        time.sleep(2)
    return False

def cache_name(*parts):
    return os.path.join(CACHE, "_".join(re.sub(r"[^0-9a-zA-Z]+", "-", p) for p in parts) + ".html")

def do_fetch():
    import requests
    s = requests.Session(); s.headers.update({"User-Agent": UA})
    print(">> rankings (世界第一历史)")
    fetch(f"{BASE}/rankings", cache_name("rankings"))
    edi = []  # (slug, year, id)
    for slug in EVENTS:
        evp = cache_name("event", slug)
        if not fetch(f"{BASE}/tournaments/{slug}", evp):
            continue
        links = re.findall(rf'{re.escape(BASE)}/tournaments/{re.escape(slug)}/(\d{{4}})/(\d+)', open(evp, encoding="utf-8").read())
        seen = set()
        for y, iid in links:
            if int(y) not in YEARS or (y, iid) in seen:
                continue
            seen.add((y, iid)); edi.append((slug, y, iid))
        print(f"  {slug}: {len(seen)} 届")
        time.sleep(DELAY)
    print(f">> 共 {len(edi)} 个届次，抓取结果页 + 球员页")
    slugs = set()
    for n, (slug, y, iid) in enumerate(edi, 1):
        ep = cache_name("edition", slug, y, iid)
        if fetch(f"{BASE}/tournaments/{slug}/{y}/{iid}", ep):
            for m in re.findall(rf'{re.escape(BASE)}/players/([a-z0-9\-]+)', open(ep, encoding="utf-8").read()):
                slugs.add(m)
        if n % 10 == 0:
            print(f"  ... {n}/{len(edi)}")
        time.sleep(DELAY)
    for n, sl in enumerate(sorted(slugs), 1):
        fetch(f"{BASE}/players/{sl}", cache_name("player", sl))
        if n % 20 == 0:
            print(f"  players {n}/{len(slugs)}")
        time.sleep(DELAY)
    print(f">> done. 球员页 {len(slugs)} 个")

# ------------------------- 解析 -------------------------
def load_html(path):
    from bs4 import BeautifulSoup
    return BeautifulSoup(open(path, encoding="utf-8", errors="replace").read(), "html.parser")

def field(soup, label):
    for s in soup.find_all(string=lambda t: t and label in t):
        el = s.parent
        while el and el.name not in ("td", "th"):
            el = el.parent
        if el is None:
            continue
        row = el
        while row and row.name != "tr":
            row = row.parent
        if row is None:
            nxt = el.find_next(["td", "th"])
        else:
            sibs = row.find_all(["td", "th"])
            try:
                idx = sibs.index(el)
            except ValueError:
                idx = -1
            nxt = sibs[idx + 1] if idx >= 0 and idx + 1 < len(sibs) else None
        if nxt is not None:
            return nxt.get_text(" ", strip=True)
    return None

def parse_rankings():
    soup = load_html(cache_name("rankings"))
    out = []
    for t in soup.find_all("table"):
        hdr = [c.get_text(strip=True) for c in t.find_all("th")]
        if hdr and "World Number 1" in hdr:
            for tr in t.find_all("tr")[1:]:
                a = tr.find("a", href=re.compile(r"/players/"))
                if not a:
                    continue
                cells = [c.get_text(strip=True) for c in tr.find_all("td")]
                if not cells:
                    continue
                out.append((cells[0], a.get_text(strip=True)))
            break
    return out

def parse_edition(slug, y, iid):
    soup = load_html(cache_name("edition", slug, y, iid))
    h1 = soup.find("h1")
    h1t = h1.get_text(" ", strip=True) if h1 else ""
    mm = re.search(r"^((?:19|20)\d{2})\s+(.+)$", h1t) or re.search(r"(.+?)\s+((?:19|20)\d{2})\s*$", h1t)
    if mm:
        if mm.group(1).startswith(("19", "20")) and re.match(r"^(?:19|20)\d{2}$", mm.group(1)):
            year, evt_name = int(mm.group(1)), mm.group(2).strip()
        else:
            evt_name, year = mm.group(1).strip(), int(mm.group(2))
    else:
        evt_name, year = h1t, int(y)
    venue = field(soup, "Venue") or ""
    prize_raw = field(soup, "Prize fund") or field(soup, "Prize Money") or ""
    pm = re.search(r"([\d,]+(?:\.\d+)?)", prize_raw.replace("£", "").replace("$", ""))
    prize = float(pm.group(1).replace(",", "")) if pm else None
    season = field(soup, "Season") or ""
    matches = []
    for d in soup.find_all("div", class_=re.compile(r"\bmatch\b")):
        p1a = d.find("div", class_=re.compile(r"player_1"))
        p2a = d.find("div", class_=re.compile(r"player_2"))
        if not (p1a and p2a):
            continue
        la = p1a.find("a", href=re.compile(r"/players/"))
        lb = p2a.find("a", href=re.compile(r"/players/"))
        if not (la and lb):
            continue
        s1div = d.find("div", class_="text-center")
        nums = re.findall(r"\d+", s1div.get_text(strip=True)) if s1div else []
        s1 = int(nums[0]) if len(nums) >= 2 else None
        s2 = int(nums[-1]) if len(nums) >= 2 else None
        rm = re.search(r"\b(Final|Semi-final|Quarter-final|Last \d+|Round \d+|Qualifying\w*)\b", d.get_text(" ", strip=True))
        round_ = rm.group(1) if rm else "?"
        txt = d.get_text(" ", strip=True)
        dm = re.search(r"Played on\s*([\d-]+(?:\s*-\s*[\d-]+)?)", txt)
        date = dm.group(1).split(" - ")[0].strip().replace(" ", "") if dm else None
        slug1 = la["href"].split("/players/")[1].split("/")[0]
        slug2 = lb["href"].split("/players/")[1].split("/")[0]
        winner = la.get_text(strip=True) if (s1 is not None and s2 is not None and s1 >= s2) else lb.get_text(strip=True)
        matches.append(dict(round=round_, p1=la.get_text(strip=True), slug1=slug1,
                             p2=lb.get_text(strip=True), slug2=slug2, s1=s1, s2=s2,
                             winner=winner, date=date))
    return dict(evt_name=evt_name, year=year, venue=venue, prize=prize, season=season, matches=matches)

def parse_player(slug):
    soup = load_html(cache_name("player", slug))
    h1 = soup.find("h1")
    name = h1.get_text(" ", strip=True) if h1 else slug
    name = re.sub(r"\s*-\s*Season.*$", "", name).strip()
    country = field(soup, "Country:") or field(soup, "Country")
    country = country.split("|")[0].strip() if country else None
    dob = field(soup, "Date of birth:")
    m = re.search(r"((?:19|20)\d{2})", dob) if dob else None
    by = m.group(1) if m else None
    return dict(name=name, country=country, born_year=int(by) if by else None)

def collect():
    import glob
    rankings = parse_rankings()
    events = {}      # name -> dict
    editions = []    # list of (evt_name, slug, year, prize, venue, season, matches)
    players = {}     # slug -> name
    # 直接遍历所有届次缓存文件（不依赖赛事主页的届次链接，避免 Masters 这类
    # 主页是搜索聚合页而导致届次被漏收集）
    for f in sorted(glob.glob(os.path.join(CACHE, "edition_*.html"))):
        m = re.match(r"edition_(.+?)_(\d{4})_(\d+)\.html$", os.path.basename(f))
        if not m:
            continue
        slug, y, iid = m.group(1), m.group(2), m.group(3)
        if int(y) not in YEARS:
            continue
        e = parse_edition(slug, y, iid)
        if not e.get("evt_name"):
            continue
        if e["evt_name"] not in events:
            events[e["evt_name"]] = dict(name=e["evt_name"], slug=slug)
        for mt in e["matches"]:
            players.setdefault(mt["slug1"], mt["p1"])
            players.setdefault(mt["slug2"], mt["p2"])
        editions.append((e["evt_name"], slug, y, e["prize"], e["venue"], e["season"], e["matches"]))
    return rankings, events, editions, players

def do_dry():
    rankings, events, editions, players = collect()
    nmatch = sum(len(e[6]) for e in editions)
    print(f"rankings(#1历史): {len(rankings)}")
    print(f"events: {len(events)} -> {list(events)[:20]}")
    print(f"editions: {len(editions)}  总对阵: {nmatch}")
    print(f"players(去重): {len(players)}")
    print("sample edition:", editions[0][0], "year=", editions[0][2], "venue=", editions[0][4], "prize=", editions[0][3], "matches=", len(editions[0][6]))
    print("sample match:", editions[0][6][0] if editions[0][6] else None)
    try:
        if players:
            print("sample player parse:", parse_player(next(iter(players))))
    except FileNotFoundError:
        print("sample player parse: (缓存未含该球员页，真实抓取时会补齐)")

# ------------------------- 入库 -------------------------
def do_load():
    from bs4 import BeautifulSoup
    import pymysql
    rankings, events, editions, players = collect()
    conn = pymysql.connect(host="127.0.0.1", port=3306, user="snooker", password="YourDbPassword",
                           database="snooker", charset="utf8mb4", autocommit=False)
    cur = conn.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS=0")
    for t in ["head_to_head", "career_event", "ranking_record", "matches", "edition",
              "event", "player_alias", "player"]:
        cur.execute(f"TRUNCATE TABLE {t}")
    cur.execute("SET FOREIGN_KEY_CHECKS=1")

    # 自增 id 计数器（这些表主键无 AUTO_INCREMENT，需显式赋值；
    # head_to_head / player_alias 主键自带 AUTO_INCREMENT，不在此列）
    _c = {"event": 0, "player": 0, "edition": 0, "matches": 0, "ranking_record": 0, "career_event": 0}
    def nid(k):
        _c[k] += 1
        return _c[k]

    # events
    ev_ids = {}
    for name, meta in events.items():
        slug = meta["slug"]
        level = "三大赛" if slug in TRIPLE else "排名赛"
        typ = "邀请赛" if slug == "masters" else "排名赛"
        eid = nid("event")
        cur.execute("INSERT INTO event(event_id,name,type,level,description) VALUES(%s,%s,%s,%s,%s)",
                    (eid, name, typ, level, f"CueTracker 真实数据 · {name}"))
        ev_ids[name] = eid

    # players
    pid = {}
    pcount = 0
    player_rows = []
    for sl, nm in players.items():
        p = parse_player(sl)
        player_rows.append((sl, p["name"], p["country"], p["born_year"]))
    # 去重名字
    seen = {}
    pid_by_name = {}
    for sl, nm, c, by in player_rows:
        if nm in seen:
            pid[sl] = seen[nm]; continue
        pidv = nid("player")
        cur.execute("INSERT INTO player(player_id,name_en,name_cn,nationality,born_year) VALUES(%s,%s,%s,%s,%s)",
                    (pidv, nm, None, c, by))
        seen[nm] = pidv; pid[sl] = pidv; pid_by_name[nm] = pidv; pcount += 1
    # player_alias（主键 AUTO_INCREMENT）
    for sl, nm, c, by in player_rows:
        cur.execute("INSERT INTO player_alias(player_id,alias,source) VALUES(%s,%s,%s)",
                    (pid[sl], sl, "cuetracker"))

    # editions + matches
    mcount = 0
    for evt_name, slug, y, prize, venue, season, ms in editions:
        eidv = nid("edition")
        cur.execute("INSERT INTO edition(edition_id,event_id,year,venue,prize_fund,currency,prize_fund_gbp) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                    (eidv, ev_ids[evt_name], y, venue or None, prize, "GBP", prize))
        for mt in ms:
            i1 = pid.get(mt["slug1"]); i2 = pid.get(mt["slug2"])
            if not (i1 and i2):
                continue
            w = pid.get(mt["slug1"]) if (mt["s1"] is not None and mt["s2"] is not None and mt["s1"] >= mt["s2"]) else pid.get(mt["slug2"])
            mid = nid("matches")
            cur.execute("INSERT INTO matches(match_id,edition_id,round,player1_id,player2_id,winner_id,score,match_date) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
                        (mid, eidv, mt["round"], i1, i2, w, f'{mt["s1"]}-{mt["s2"]}' if mt["s1"] is not None else None, mt["date"]))
            mcount += 1
    conn.commit()

    # ranking_record: #1 历史
    rcount = 0
    for season, nm in rankings:
        if nm in pid_by_name:
            rid = nid("ranking_record")
            cur.execute("INSERT INTO ranking_record(record_id,player_id,season,rank_pos,points) VALUES(%s,%s,%s,%s,%s)",
                        (rid, pid_by_name[nm], season, 1, None)); rcount += 1
    conn.commit()

    # career_event + 冠军数（由对阵聚合）
    # 仅「决赛(Final)」胜者算一次夺冠；此前每轮胜场都被累加，导致 ranking_titles /
    # triple_crown_titles 虚高（例如 Ryan Day 被记成 61 个排名赛冠军，实为 3 个）。
    titles = {}  # (pid, kind) -> count ; kind: 排名赛/三大赛
    for evt_name, slug, y, prize, venue, season, ms in editions:
        for mt in ms:
            if mt["round"] != "Final":          # 只统计决赛胜者
                continue
            if mt["s1"] is None or mt["s2"] is None:
                continue
            if mt["s1"] >= mt["s2"]:
                wslug = mt["slug1"]; wname = mt["p1"]
            else:
                wslug = mt["slug2"]; wname = mt["p2"]
            wid = pid.get(wslug)
            if not wid:
                continue
            kind = "三大赛" if slug in TRIPLE else "排名赛"
            titles[(wid, kind)] = titles.get((wid, kind), 0) + 1
    # 更新 player 的 ranking_titles / triple_crown_titles
    rt = {}; tc = {}
    for (wid, kind), c in titles.items():
        if kind == "三大赛":
            tc[wid] = tc.get(wid, 0) + c
        else:
            rt[wid] = rt.get(wid, 0) + c
    for wid, c in rt.items():
        cur.execute("UPDATE player SET ranking_titles=%s WHERE player_id=%s", (c, wid))
    for wid, c in tc.items():
        cur.execute("UPDATE player SET triple_crown_titles=%s WHERE player_id=%s", (c, wid))
    # career_event 明细
    cc = 0
    for (wid, kind), c in titles.items():
        cid = nid("career_event")
        cur.execute("INSERT INTO career_event(career_id,player_id,year,type,title,description) VALUES(%s,%s,%s,%s,%s,%s)",
                    (cid, wid, None, "夺冠", f"{kind}冠军 ×{c}", f"由 CueTracker 真实对阵结果聚合"))
        cc += 1
    # 世界第一经历
    for season, nm in rankings:
        if nm in pid_by_name:
            cid = nid("career_event")
            cur.execute("INSERT INTO career_event(career_id,player_id,year,type,title,description) VALUES(%s,%s,%s,%s,%s,%s)",
                        (cid, pid_by_name[nm], season.split("/")[0] if "/" in season else None, "排名新高", "赛季世界第一", f"{season} 世界第一"))
            cc += 1
    conn.commit()

    # head_to_head 聚合（主键 AUTO_INCREMENT）
    cur.execute("SELECT match_id,player1_id,player2_id,winner_id FROM matches")
    h2h = {}
    for mid, p1, p2, w in cur.fetchall():
        a, b = (p1, p2) if p1 < p2 else (p2, p1)
        key = (a, b)
        h = h2h.setdefault(key, dict(matches=0, w1=0, w2=0))
        h["matches"] += 1
        if w == p1:
            h["w1"] += 1
        else:
            h["w2"] += 1
    for (a, b), h in h2h.items():
        cur.execute("INSERT INTO head_to_head(player_a_id,player_b_id,matches,wins_a,wins_b) VALUES(%s,%s,%s,%s,%s)",
                    (a, b, h["matches"], h["w1"], h["w2"]))
    conn.commit()
    cur.close(); conn.close()
    print(f">> 入库完成: players={pcount}, editions={len(editions)}, matches={mcount}, ranking_record={rcount}, career_event={cc}, h2h={len(h2h)}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--load", action="store_true")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    if args.fetch:
        do_fetch()
    elif args.load:
        do_load()
    elif args.dry:
        do_dry()
    else:
        print("用法: --fetch | --load | --dry")
