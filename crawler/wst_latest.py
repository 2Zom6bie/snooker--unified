# -*- coding: utf-8 -*-
"""WST 官方赛事增量补齐（刷新比赛数据的权威入口）。

背景：CueTracker 已被 Cloudflare 拦截（403 "Just a moment..."），recent_seasons.py
的缓存命中即跳过，导致"刷新比赛数据"永远拿旧数据。本脚本改走 WST 官方
tournaments API（权威、可用），把当前赛季赛事补进库，重点解决：
  1) 新赛事届次缺失（英锦赛资格赛 11-21、冠中冠 11-09 等）
  2) 冠军缺失（冠中冠 2026 冠军 Kyren Wilson，官方 API 有 winner 但无 JSON 签表）
  3) 赛事日期缺失（edition.start_date / end_date）

策略（安全、可重复运行）：
  - event 只复用同名归一化匹配，绝不重复新建（除非 --create-new）。
  - edition 以 (event_id, year) 去重；已存在则只补日期/venue/冠军，不重复写对阵。
  - 有 JSON 签表且 Completed 的赛事：复用 wst_tournaments.Importer 写完整对阵。
  - 无签表但有 winner 的赛事（如冠中冠）：写一条 Final 占位记录承载冠军与日期，
    使历届页/大屏能显示冠军与日期；round 记为 'Final'，winner_id=官方冠军。

运行（WSL 内）：
  python wst_latest.py --season 2026            # 补当前赛季
  python wst_latest.py --season 2026 --create-new  # 允许新建缺失 event
"""
import argparse, json, re, ssl, sys, urllib.request, time
from datetime import date
import pymysql
from db_conf import DB
import wst_tournaments as WT

TODAY = date.today().isoformat()

CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
BASE = "https://tournaments.snooker.web.gc.wstservices.co.uk/v2/"

# WST 官方赛事名里出现过的冠名商（归一化时剔除，便于与库内 event 名匹配）
EXTRA_SPONSORS = [
    "sportsbet.io", "sportsbet", "leasing options", "leasing",
    "victorian plumbing", "betvictor", "halo", "riyadh season",
    "machineseeker", "taom", "johnstone's paint", "johnstones paint",
    "wuhan", "xi'an", "xian",
]
EVENT_ALIAS = {
    "champion of champions": "Champion of Champions",
    "uk championship": "UK Championship",
    "international championship": "International Championship",
    "world championship": "World Championship",
    "masters": "The Masters",
    "players championship": "Players Championship",
    "tour championship": "Tour Championship",
    "championship league": "Championship League",
    "german masters": "German Masters",
    "welsh open": "Welsh Open",
    "scottish open": "Scottish Open",
    "english open": "English Open",
    "northern ireland open": "Northern Ireland Open",
    "shanghai masters": "Shanghai Masters",
    "shenzhen open": "Shenzhen Open",
    "china open": "China Open",
    "british open": "British Open",
    "shoot out": "Snooker Shoot Out",
    "shootout": "Snooker Shoot Out",
    "masters 202": "The Masters",
}


def norm2(name):
    """更彻底归一化：去年份、去冠名商、去标点、折叠空格。"""
    s = (name or "").lower()
    s = re.sub(r"\b20\d\d\b", "", s)
    for sp in EXTRA_SPONSORS:
        s = s.replace(sp, " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def build_event_index(cur):
    """库内 event -> 归一化名 -> event_id（含别名归并）。"""
    cur.execute("SELECT event_id, name FROM event")
    idx = {}
    for eid, nm in cur.fetchall():
        k = norm2(nm)
        if k and k not in idx:
            idx[k] = eid
    return idx


def match_event_id(nm, idx):
    """先精确，再包含匹配（官方名常带赞助商/届次后缀）。"""
    k = norm2(nm)
    if k in idx:
        return idx[k]
    # 去掉 qualifiers / stage one / week N 等后缀再试
    base = re.sub(r"\b(qualifiers?|stage\s*\w+|week\s*\d+|group\s*\w+)\b", " ", k)
    base = re.sub(r"\s+", " ", base).strip()
    if base in idx:
        return idx[base]
    # 包含匹配：库内归一化名是官方名的子串（取最长）
    cands = [(len(ek), eid) for ek, eid in idx.items() if ek and (ek in k or ek in base)]
    if cands:
        return max(cands)[1]
    return None


def fetch_json(url, tries=3, timeout=60):
    """带重试的 GET JSON。WST draws/detail 接口偶发超时，重试可显著提高一次抓取成功率。"""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:
            last = e
            if i < tries - 1:
                time.sleep(2 * (i + 1))
    raise last


def map_player_id(cur, name, cache):
    """按 name_en 精确 / 颠倒匹配；都无则新建最简球员。"""
    name = (name or "").strip()
    if not name:
        return None
    if name in cache:
        return cache[name]
    key = name.lower()
    cur.execute("SELECT player_id FROM player WHERE LOWER(name_en)=%s", (key,))
    r = cur.fetchone()
    if not r:
        parts = key.split()
        if len(parts) == 2:
            cur.execute("SELECT player_id FROM player WHERE LOWER(name_en)=%s", (" ".join(reversed(parts)),))
            r = cur.fetchone()
    if not r:
        cur.execute("SELECT COALESCE(MAX(player_id),0)+1 FROM player")
        pid = cur.fetchone()[0]
        cur.execute("INSERT INTO player (player_id, name_en) VALUES (%s,%s)", (pid, name))
        print(f"    + 新建球员 id={pid} {name!r}")
    else:
        pid = r[0]
    cache[name] = pid
    return pid


def clean_event_name(nm):
    """从官方名提取稳健 event 名：去年份、去冠名商、去括号后缀。"""
    s = re.sub(r"\s*\([^)]*\)", "", nm or "")
    s = re.sub(r"\s*\b20\d\d\b\s*$", "", s)
    for sp in WT.SPONSORS:
        s = re.sub(r"\b" + re.escape(sp) + r"\b", "", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip(" -–")
    return s or nm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, required=True, help="赛季年份，如 2026 表示 2026-27")
    ap.add_argument("--create-new", action="store_true", help="允许新建缺失 event")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    c = pymysql.connect(**DB); cur = c.cursor()
    imp = WT.Importer(cur, dry=args.dry_run)
    ev_index = build_event_index(cur)
    pcache = {}
    lst = fetch_json(BASE + f"?page.size=200&page.number=1&season={args.season}")["data"]
    print(f"[WST] season={args.season} tournaments={len(lst)}")
    n_edition = n_detail = n_champion = n_skip = 0

    for it in lst:
        a = it["attributes"]; tid = it["id"]; nm = a.get("name") or ""
        start = (a.get("startDate") or "")[:10] or None
        end = (a.get("endDate") or "")[:10] or None
        year = int(start[:4]) if start else None
        city = (a.get("city") or "").strip() or None
        winner = (a.get("winner") or "").strip() or None
        mc = a.get("matchCount") or 0
        dtype = a.get("drawContentType")

        # 只补「已开赛/已结束」或有冠军或有 JSON 签表的赛事，跳过纯未来空壳
        if start and start > TODAY and not winner and dtype != "json":
            continue

        # 归一化匹配 event（去赞助商/后缀 + 包含匹配 + 别名兜底）
        evid = match_event_id(nm, ev_index)
        if evid is None:
            # 别名表兜底
            k = norm2(nm)
            for alias, canonical in EVENT_ALIAS.items():
                if alias in k and norm2(canonical) in ev_index:
                    evid = ev_index[norm2(canonical)]
                    break
        if evid is None:
            if not args.create_new:
                print(f"  ! 无匹配 event 跳过: {nm!r}")
                n_skip += 1
                continue
            ename = clean_event_name(nm)
            cur.execute("SELECT COALESCE(MAX(event_id),0)+1 FROM event")
            evid = cur.fetchone()[0]
            print(f"  + 新建 event id={evid} {ename!r}")
            if not args.dry_run:
                cur.execute("INSERT INTO event (event_id,name) VALUES (%s,%s)", (evid, ename))
            ev_index[norm2(nm)] = evid

        # 届次去重：优先用 (event_id, start_date) 精确匹配（区分资格赛/正赛）。
        # 关键：WST 把「资格赛」和「正赛」拆成两个 tournament 但归同一 event、同年，
        # 若退回 (event_id, year) 会让正赛误命中资格赛届次而被跳过。
        # 因此——只要官方给了 start_date，就只按 start_date 匹配；匹配不到即视为新一届。
        existing = None
        if start:
            cur.execute("SELECT edition_id FROM edition WHERE event_id=%s AND start_date=%s", (evid, start))
            r = cur.fetchone()
            if r:
                existing = r[0]
        else:
            # 官方无 start_date（极少数）：退回 year 匹配，兼容旧数据
            existing = imp.find_edition(evid, year)

        if existing:
            eid = existing
            # 补日期/venue（旧 edition 无这些字段）
            if not args.dry_run:
                cur.execute("UPDATE edition SET start_date=COALESCE(start_date,%s), end_date=COALESCE(end_date,%s), venue=COALESCE(venue,%s) WHERE edition_id=%s",
                            (start, end, city, eid))
        else:
            cur.execute("SELECT COALESCE(MAX(edition_id),0)+1 FROM edition")
            eid = cur.fetchone()[0]
            imp.maxp['eid'] = eid
            print(f"  + 新建 edition id={eid} event={evid} year={year} dates={start}~{end} champion={winner!r}")
            if not args.dry_run:
                cur.execute("INSERT INTO edition (edition_id,event_id,year,venue,start_date,end_date) VALUES (%s,%s,%s,%s,%s,%s)",
                            (eid, evid, year, city, start, end))
            n_edition += 1

        # 幂等：只有 player2_id 非空的才视为「真实签表」；冠军占位(p2=NULL)不算
        cur.execute("SELECT COUNT(*) FROM matches WHERE edition_id=%s AND player2_id IS NOT NULL", (eid,))
        has_real = cur.fetchone()[0] > 0
        cur.execute("SELECT COUNT(*) FROM matches WHERE edition_id=%s AND round='Final' AND player2_id IS NOT NULL AND winner_id IS NOT NULL", (eid,))
        has_real_final = cur.fetchone()[0] > 0

        wrote_draw = False
        # 关键修复：不再用「not has_real」闸门。即使届次已有对阵，也要重新拉官方数据
        # 增量补齐——正在进行的赛事会持续新增场次（如苏格兰公开赛 48→63 场），
        # 若因「已有对阵」就跳过，新增场次永远补不进来。
        if not args.dry_run and mc > 0:
            if dtype == "json":
                try:
                    draws = fetch_json(BASE + tid + "/draws?format=json")["data"]["attributes"]
                    n_add, n_upd = _write_draws(cur, imp, draws, eid, pcache)
                    print(f"    签表 新增 {n_add} 场 / 刷新 {n_upd} 场")
                    wrote_draw = (n_add + n_upd) > 0
                    if n_add: n_detail += 1
                except Exception as e:
                    print(f"    签表失败 {type(e).__name__}: {e}")
            else:
                # 冠中冠/Shoot Out 这类 drawContentType=None 的赛事：详情接口 data.attributes.matches
                # 里带有全部对阵（homePlayer/awayPlayer + 比分），增量写进来。
                try:
                    detail = fetch_json(BASE + tid)["data"]["attributes"]
                    n_add, n_upd = _write_detail_matches(cur, imp, detail, eid, pcache)
                    print(f"    详情对阵 新增 {n_add} 场 / 刷新 {n_upd} 场")
                    wrote_draw = (n_add + n_upd) > 0
                    if n_add: n_detail += 1
                except Exception as e:
                    print(f"    详情对阵失败 {type(e).__name__}: {e}")
            if wrote_draw:
                # 清掉之前可能写过的冠军占位（只有 winner、p2=NULL 的 Final），
                # 否则一届出现两条 Final，champion 判定会失效。
                cur.execute("DELETE FROM matches WHERE edition_id=%s AND player2_id IS NULL AND round='Final'", (eid,))

        # 冠军补写（关键修复）：
        # 官方给了 winner，但库里该届 Final 还没有 winner 时，无论是否有真实签表，都要补冠军。
        # 这样「已结束但签表抓取失败」的赛事，冠军也不会丢。
        if winner and not args.dry_run:
            wid = map_player_id(cur, winner, pcache)
            if wid:
                if not has_real_final:
                    # 没有真实 Final 冠军：优先更新已有的 Final 行的 winner，否则写占位
                    cur.execute("""UPDATE matches SET winner_id=%s
                                   WHERE edition_id=%s AND round='Final' AND (winner_id IS NULL OR winner_id=0)""",
                                (wid, eid))
                    cur.execute("SELECT COUNT(*) FROM matches WHERE edition_id=%s AND round='Final' AND winner_id=%s", (eid, wid))
                    if cur.fetchone()[0] == 0:
                        cur.execute("SELECT COALESCE(MAX(match_id),0)+1 FROM matches")
                        mid = cur.fetchone()[0]
                        cur.execute("""INSERT INTO matches (match_id,edition_id,round,player1_id,player2_id,winner_id,score,match_date)
                                       VALUES (%s,%s,'Final',%s,NULL,%s,NULL,%s)""",
                                    (mid, eid, wid, wid, end or start))
                        print(f"    + 冠军占位 Final id={mid} winner={winner} date={end or start}")
                        n_champion += 1
                else:
                    # 已有真实 Final 且可能有不同 winner：确保 winner 一致（以官方为准）
                    cur.execute("""UPDATE matches SET winner_id=%s
                                   WHERE edition_id=%s AND round='Final' AND player2_id IS NOT NULL""",
                                (wid, eid))

    if not args.dry_run:
        c.commit()
    print(f"DONE season={args.season}: 新建届次 {n_edition}, 签表赛事 {n_detail}, 冠军占位 {n_champion}, 跳过(无匹配event) {n_skip}")
    c.close()


def _detail_name(p):
    """详情接口 homePlayer/awayPlayer 对象 -> 球员全名。"""
    if not p:
        return None
    first = p.get("customFirstName") or p.get("firstName") or ""
    last = p.get("customSurname") or p.get("surname") or ""
    return (first + " " + last).strip() or None


def _existing_match(cur, eid, rname, p1, p2):
    """按 (edition_id, round, player1_id, player2_id) 找已存在的真实对阵，返回 match_id 或 None。"""
    cur.execute("""SELECT match_id FROM matches
                   WHERE edition_id=%s AND round=%s AND player1_id=%s AND player2_id=%s
                   LIMIT 1""", (eid, rname, p1, p2))
    r = cur.fetchone()
    return r[0] if r else None


def _upsert_match(cur, eid, rname, p1, p2, winner, score, dt, best_of):
    """增量写入一场对阵：已存在则刷新比分/胜者/日期，不存在则插入。返回 1=新增, 0=已存在更新。

    注意：Scheduled/未打场次的 score 为 None，此时更新时不要覆盖已有的真实比分/胜者——
    只有拿到新比分（score 非空）才刷新，避免「未打」状态把已打完的比分抹掉。
    """
    existing = _existing_match(cur, eid, rname, p1, p2)
    if existing:
        if score is not None:
            cur.execute("""UPDATE matches SET winner_id=%s, score=%s,
                           match_date=COALESCE(match_date,%s), best_of=COALESCE(best_of,%s)
                           WHERE match_id=%s""",
                        (winner, score, dt, best_of, existing))
        else:
            cur.execute("""UPDATE matches SET match_date=COALESCE(match_date,%s),
                           best_of=COALESCE(best_of,%s) WHERE match_id=%s""",
                        (dt, best_of, existing))
        return 0
    cur.execute("SELECT COALESCE(MAX(match_id),0)+1 FROM matches")
    mid = cur.fetchone()[0]
    cur.execute("""INSERT INTO matches (match_id,edition_id,round,player1_id,player2_id,winner_id,score,match_date,best_of)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (mid, eid, rname, p1, p2, winner, score, dt, best_of))
    return 1


def _write_detail_matches(cur, imp, detail, eid, pcache):
    """把赛事详情里的 attributes.matches 增量写入给定 edition_id（冠中冠等无独立签表接口的邀请赛）。

    score 存 player1-player2 顺序；winner 优先取官方 winningPlayerID，否则按比分推断。
    增量语义：已存在的对阵只刷新比分/胜者，不重复插入，因此可安全反复运行追最新。
    """
    n_add = n_upd = 0
    for m in detail.get("matches", []):
        if (m.get("status") or "").lower() != "completed":
            continue
        hs, aws = m.get("homePlayerScore"), m.get("awayPlayerScore")
        if hs is None or aws is None:
            continue
        hs, aws = int(hs), int(aws)
        p1 = map_player_id(cur, _detail_name(m.get("homePlayer")), pcache)
        p2 = map_player_id(cur, _detail_name(m.get("awayPlayer")), pcache)
        if not p1 or not p2:
            continue
        wid = m.get("winningPlayerID")
        if wid == m.get("homePlayerID"):
            winner = p1
        elif wid == m.get("awayPlayerID"):
            winner = p2
        else:
            winner = p1 if hs > aws else (p2 if aws > hs else None)
        score = f"{hs}-{aws}"   # player1-player2
        # 冠中冠详情用 "Group Semi Finals"(8场)/"Group Final"(4场)/"Semi-Finals"(2场)/"Final"(1场)，
        # 归一化成历史届次一致的标准轮次，bracket 才能正确分列排序。
        raw_round = (m.get("round") or "").strip().lower()
        ROUND_MAP = {
            "group semi finals": "R16", "group semi final": "R16",
            "group final": "QF", "group finals": "QF",
            "semi-finals": "SF", "semi finals": "SF", "semi-final": "SF",
            "quarter-finals": "QF", "quarter finals": "QF", "quarter-final": "QF",
            "final": "Final",
        }
        rname = ROUND_MAP.get(raw_round) or WT.normalize_round(m.get("round")) or "Unknown"
        dt = (m.get("startDateTime") or "")[:10] or None
        r = _upsert_match(cur, eid, rname, p1, p2, winner, score, dt, m.get("numberOfFrames"))
        if r:
            n_add += 1
        else:
            n_upd += 1
    return n_add, n_upd


def _write_draws(cur, imp, draws, eid, pcache):
    """把官方 draws 增量写入给定 edition_id。

    关键：不只写 Completed 场次，也要写「球员已确定但尚未开打」的场次（Scheduled / Live）——
    进行中的赛事，下一轮对阵（如 16 强）的双方往往已经确定，只有比分为空；若不写入，
    签表就缺了已确定的下一轮名单。跳过 "Winner of Match N" 这类占位场次。

    增量语义：已存在的对阵只刷新比分/胜者，不重复插入，可反复运行追最新场次。
    返回 (新增数, 更新数)。
    """
    n_add = n_upd = 0
    for r in draws.get("rounds", []):
        rname = WT.normalize_round(r.get("roundName"))
        for m in r.get("matches", []):
            mt = m.get("match") or {}
            p1n = (m.get("player1Name") or "").strip()
            p2n = (m.get("player2Name") or "").strip()
            # 跳过占位场次（球员尚未确定）
            if not p1n or not p2n or p1n.lower().startswith("winner of") or p2n.lower().startswith("winner of"):
                continue
            p1 = map_player_id(cur, p1n, pcache)
            p2 = map_player_id(cur, p2n, pcache)
            if not p1 or not p2:
                continue
            hs, aws = mt.get("homePlayerScore"), mt.get("awayPlayerScore")
            status = (mt.get("status") or "").strip().lower()
            dt = (mt.get("startDateTime") or m.get("fixtureDate") or "")[:10] or None
            if status == "completed" and hs is not None and aws is not None:
                # 已打完：写完整比分与胜者
                hs, aws = int(hs), int(aws)
                winner = p1 if hs > aws else (p2 if aws > hs else None)
                score = f"{hs}-{aws}"   # player1-player2 顺序（与前端 Bracket.sideScore 一致）
            elif status == "live" and hs is not None and aws is not None:
                # 正在打：写实时比分，但尚未决出胜者（避免提前定胜负）
                hs, aws = int(hs), int(aws)
                winner = None
                score = f"{hs}-{aws}"
            else:
                # 已排定未开打（Scheduled 或比分未知）：写对阵双方，比分/胜者留空
                winner = None
                score = None
            r = _upsert_match(cur, eid, rname, p1, p2, winner, score, dt, mt.get("numberOfFrames"))
            if r:
                n_add += 1
            else:
                n_upd += 1
    return n_add, n_upd


if __name__ == "__main__":
    main()
