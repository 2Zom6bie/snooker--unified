"""
wst_tournaments.py — 从 WST 官方 tournaments API 补全赛事 / 届次 / 签表到 MySQL。

数据源（WST 官方 CMS，CloudFront 静态站之外的权威 API）：
  列表 : https://tournaments.snooker.web.gc.wstservices.co.uk/v2/?season=2026&page.size=100&page.number=1
  签表 : https://tournaments.snooker.web.gc.wstservices.co.uk/v2/{id}/draws?format=json
         -> data.attributes.rounds[].matches[]  (含 player1Name/player2Name/winningPlayerID/
            frames/fixtureDate 以及嵌套 match.homePlayerScore/awayPlayerScore/startDateTime/numberOfFrames)

两种模式（均在 WSL 内运行，需连 WSL 的 MySQL）：
  1) 单赛事精确导入（用于补「深圳公开赛正赛」这类明确缺失的赛事）：
     python wst_tournaments.py --tid 07497d0d-1558-408c-82d8-2c42f2876007 \
         --event-name "Shenzhen Open" --rename-existing "Shenzhen Open"
  2) 整季安全补齐（只给「已存在同名 event」补缺失届次，绝不新建 event，避免重复）：
     python wst_tournaments.py --season 2026
     如需允许新建 event，加 --create-new。

要点：
  - 球员按 name_en 精确 / 颠倒(姓在前) 匹配；都没有的新球员会新建一条最简记录。
  - score 存「player1-player2」顺序(与历史 CSV 及前端 Bracket 读取一致)；best_of 取 numberOfFrames；match_date 取 startDateTime。
  - 届次去重：event_id+year 已存在则跳过，脚本可安全重复运行。
"""
import argparse, json, re, ssl, sys, urllib.request
import pymysql
from db_conf import DB

CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
BASE = "https://tournaments.snooker.web.gc.wstservices.co.uk/v2/"
SPONSORS = ["betvictor", "unibet", "machineseeker", "taom", "johnstone's paint", "johnstones paint"]


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40, context=CTX) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def norm_name(name):
    """归一化赛事名用于匹配：去年份 / 去冠名商 / 去标点 / 折叠空格。"""
    s = (name or "").lower()
    s = re.sub(r"\b20\d\d\b", "", s)
    for sp in SPONSORS:
        s = s.replace(sp, "")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def normalize_round(name):
    if not name:
        return name
    n = re.sub(r"\s*\(.*?\)", "", name).strip()   # 去掉 "(Held Over)"
    n = n.replace(" Finals", "-Final")            # "Semi Finals"->"Semi-Final" 等
    return n


class Importer:
    def __init__(self, cur, dry=False, verbose=True):
        self.cur = cur
        self.dry = dry
        self.verbose = verbose
        self.exact, self.rev = {}, {}
        cur.execute("SELECT player_id, name_en FROM player")
        for pid, ne in cur.fetchall():
            if not ne:
                continue
            e = ne.strip().lower()
            self.exact.setdefault(e, pid)
            p = e.split()
            if len(p) == 2:
                self.rev.setdefault(" ".join(reversed(p)), pid)
        self.maxp = {"pid": self._max("SELECT MAX(player_id) FROM player"),
                     "mid": self._max("SELECT MAX(match_id) FROM matches"),
                     "eid": self._max("SELECT MAX(edition_id) FROM edition"),
                     "evid": self._max("SELECT MAX(event_id) FROM event")}
        self.pcache = {}
        # 现有 event 归一化名 -> event_id
        self.ev_norm = {}
        cur.execute("SELECT event_id, name FROM event")
        for eid, nm in cur.fetchall():
            self.ev_norm.setdefault(norm_name(nm), eid)

    def _max(self, sql):
        self.cur.execute(sql); v = self.cur.fetchone()[0]; return v or 0

    def _nid(self, k):
        self.maxp[k] += 1; return self.maxp[k]

    def find_event_exact(self, name):
        self.cur.execute("SELECT event_id FROM event WHERE name=%s", (name,))
        r = self.cur.fetchone(); return r[0] if r else None

    def find_edition(self, event_id, year):
        self.cur.execute("SELECT edition_id FROM edition WHERE event_id=%s AND year=%s", (event_id, year))
        r = self.cur.fetchone(); return r[0] if r else None

    def map_player(self, name):
        name = (name or "").strip()
        if not name:
            return None
        if name in self.pcache:
            return self.pcache[name]
        k = name.lower()
        pid = self.exact.get(k) or self.rev.get(k)
        if pid is None:
            pid = self._nid("pid")
            if not self.dry:
                self.cur.execute("INSERT INTO player (player_id, name_en) VALUES (%s,%s)", (pid, name))
            if self.verbose:
                print(f"  + 新建球员 id={pid} name={name!r}")
        self.pcache[name] = pid
        return pid

    def rename_event(self, old, new):
        eid = self.find_event_exact(old)
        if eid and self.find_event_exact(new) is None:
            print(f"  改名 event {eid}: {old!r} -> {new!r}")
            if not self.dry:
                self.cur.execute("UPDATE event SET name=%s WHERE event_id=%s", (new, eid))
            return eid
        return None

    def import_tournament(self, tid, detail, event_id, year, city):
        """把官方某赛事的签表写入指定 event 的届次；返回 (新增比赛数, 跳过数) 或 None(已存在)。"""
        if self.find_edition(event_id, year) is not None:
            if self.verbose:
                print(f"  届次已存在 event={event_id} year={year}，跳过")
            return None
        # 未开赛(matchCount=0) 或 非 JSON 签表(html 类型) —— 无可用数据，跳过
        if not detail.get("matchCount") or detail.get("drawContentType") != "json":
            if self.verbose:
                print(f"  无 JSON 签表/未开赛(mc={detail.get('matchCount')}, "
                      f"type={detail.get('drawContentType')})，跳过")
            return None
        try:
            draws = fetch_json(BASE + tid + "/draws?format=json")["data"]["attributes"]
        except Exception as e:
            print(f"  取签表失败，跳过: {type(e).__name__}: {e}")
            return None
        edition_id = self._nid("eid")
        print(f"  + 新建 edition id={edition_id} event={event_id} year={year} venue={city!r}")
        if not self.dry:
            self.cur.execute("INSERT INTO edition (edition_id, event_id, year, venue) VALUES (%s,%s,%s,%s)",
                             (edition_id, event_id, year, city or None))
        n_ins = n_skip = 0
        for r in draws.get("rounds", []):
            rname = normalize_round(r.get("roundName"))
            for m in r.get("matches", []):
                mt = m.get("match") or {}
                hs, aws = mt.get("homePlayerScore"), mt.get("awayPlayerScore")
                if hs is None or aws is None or mt.get("status") != "Completed":
                    n_skip += 1; continue
                hs, aws = int(hs), int(aws)
                p1 = self.map_player(m.get("player1Name"))
                p2 = self.map_player(m.get("player2Name"))
                if p1 is None or p2 is None:
                    n_skip += 1; continue
                # score 统一按 player1-player2 顺序存（与历史 CSV 数据及前端 Bracket.sideScore 一致）
                # 之前写成「胜者-负者」导致 winner=p2 时前端加粗方显示小分，务必保持此顺序。
                winner = p1 if hs > aws else (p2 if aws > hs else None)
                score = f"{hs}-{aws}"
                dt = (mt.get("startDateTime") or m.get("fixtureDate") or "")[:10] or None
                mid = self._nid("mid")
                n_ins += 1
                if not self.dry:
                    self.cur.execute(
                        """INSERT INTO matches (match_id, edition_id, round, player1_id, player2_id,
                           winner_id, score, match_date, best_of, frame_scores)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (mid, edition_id, rname, p1, p2, winner, score, dt, mt.get("numberOfFrames"), None))
        print(f"  写入比赛 {n_ins} 场，跳过 {n_skip} 场")
        return (n_ins, n_skip)

    def run_tid(self, tid, event_name, rename_existing, year=None, city=None):
        detail = fetch_json(BASE + tid)["data"]["attributes"]
        year = year or int(str(detail.get("startDate"))[:4])
        city = city or (detail.get("city") or "").strip()
        print(f"[官方] name={detail.get('name')} {detail.get('startDate')}~{detail.get('endDate')} "
              f"city={city!r} winner={detail.get('winner')} mc={detail.get('matchCount')}")
        if rename_existing:
            self.rename_event(rename_existing, rename_existing + " Qualifiers")
        event_id = self.find_event_exact(event_name)
        if event_id is None:
            event_id = self._nid("evid")
            print(f"  + 新建 event id={event_id} name={event_name!r}")
            if not self.dry:
                self.cur.execute("INSERT INTO event (event_id, name) VALUES (%s,%s)", (event_id, event_name))
        else:
            print(f"  复用 event id={event_id} name={event_name!r}")
        return self.import_tournament(tid, detail, event_id, year, city)

    def run_season(self, season, create_new=False):
        lst = fetch_json(BASE + f"?page.size=200&page.number=1&season={season}")["data"]
        print(f"[官方] season={season} tournaments={len(lst)}")
        n_ok = n_new = n_skip = 0
        for it in lst:
            a = it["attributes"]; tid = it["id"]; nm = a.get("name")
            year = int(str(a.get("startDate"))[:4])
            city = (a.get("city") or "").strip()
            evid = self.ev_norm.get(norm_name(nm))
            if evid is None:
                if not create_new:
                    n_skip += 1; continue
                evid = self._nid("evid")
                ename = re.sub(r"\s*\b20\d\d\b\s*$", "", re.sub(r"\s*\(.*?\)", "", nm)).strip()
                print(f"  + 新建 event id={evid} name={ename!r}  (from {nm!r})")
                if not self.dry:
                    self.cur.execute("INSERT INTO event (event_id, name) VALUES (%s,%s)", (evid, ename))
                self.ev_norm[norm_name(nm)] = evid
            res = self.import_tournament(tid, a, evid, year, city)
            if res:
                n_ok += 1
            else:
                n_skip += 1
        print(f"season {season}: 新增届次 {n_ok}，跳过 {n_skip}")


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--tid", help="官方 tournament id（单赛事精确导入）")
    g.add_argument("--season", type=int, help="赛季年份，如 2026 表示 2026-27（整季安全补齐）")
    ap.add_argument("--event-name", help="--tid 模式下写入 DB 的 event 名(正赛)")
    ap.add_argument("--rename-existing", default=None,
                    help="--tid 模式：若此名的 event 存在(且 Qualifiers 名不存在)，先改名为 '<它> Qualifiers'")
    ap.add_argument("--year", type=int, default=None)
    ap.add_argument("--city", default=None)
    ap.add_argument("--create-new", action="store_true", help="--season 模式：允许新建 event")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    c = pymysql.connect(**DB); cur = c.cursor()
    imp = Importer(cur, dry=args.dry_run)
    if args.tid:
        if not args.event_name:
            print("--tid 模式必须提供 --event-name"); sys.exit(2)
        imp.run_tid(args.tid, args.event_name, args.rename_existing, args.year, args.city)
    else:
        imp.run_season(args.season, create_new=args.create_new)
    if not args.dry_run:
        c.commit()
    c.close()
    print("DONE" + (" (dry-run)" if args.dry_run else ""))


if __name__ == "__main__":
    main()
