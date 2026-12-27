"""
wst_players.py — 从 WST 官方 players / rankings API 抓取「球员官方资料」与「实时世界排名」写入 MySQL。

数据源（WST 官方 CMS API，均在公网可直连）：
  球员名录 : https://players.snooker.web.gc.wstservices.co.uk/v2/?page.size=200&page.number=1
             -> 当赛季职业球员共 128 人（firstName/surname/nickname/dob/country/turnedPro/media）
  球员详情 : https://players.snooker.web.gc.wstservices.co.uk/v2/{uuid}
             -> attributes.bio.biography（生平简介 HTML）
                attributes.careerHighlights[]（生涯大事记 {year, description}，即官网球员页的 Career History）
  实时排名 : https://rankings.snooker.web.gc.wstservices.co.uk/v2/
             -> data[] 共 10 个榜单，每个 attributes.positions[] 含 position / prizeMoney / player(uuid…)
                榜单：World Rankings / 1 Year List / BetVictor Series / End of Season / Centuries / Players AST（各有 live 与非 live 两版）
  球员头像 : https://images.gc.wstservices.co.uk/600x600/{media.profile}

写入（幂等可重跑）：
  - player 表补列：wst_uuid / wst_slug / nickname / dob / turned_pro / photo / bio / bio_quote / bio_quote_source / profile_updated_at
  - 新建 player_career_highlight（生涯大事记）
  - 新建 wst_ranking（榜单快照，按 list_type+is_live+player_uuid+snapshot_date 去重）

姓名匹配：官方「名 姓」→ 本地 name_en。优先精确，其次颠倒（两词），再试「去中间名」，最后试 cuetracker slug 别名。
匹配不到的官方球员默认新建一条最简 player 记录（--no-create 可关闭）。

必须在 WSL 内运行（Windows 侧连不上 WSL 的 MySQL）：
  ~/venv_snooker/bin/python wst_players.py                 # 资料 + 排名
  ~/venv_snooker/bin/python wst_players.py --players-only
  ~/venv_snooker/bin/python wst_players.py --rankings-only
  ~/venv_snooker/bin/python wst_players.py --dry-run
"""
import argparse
import html as html_mod
import json
import re
import ssl
import urllib.request
from datetime import date, datetime

import pymysql

from db_conf import DB

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

PLAYERS_BASE = "https://players.snooker.web.gc.wstservices.co.uk/v2/"
RANKINGS_BASE = "https://rankings.snooker.web.gc.wstservices.co.uk/v2/"
PHOTO_CDN = "https://images.gc.wstservices.co.uk/600x600/"


def fetch_json(url, timeout=45):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def clean_html(s):
    """官方 bio 是 <p>…&nbsp;</p>，去掉标签做纯文本，保留段落换行。"""
    if not s:
        return None
    t = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    t = re.sub(r"</p\s*>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = html_mod.unescape(t).replace("\xa0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{2,}", "\n", t)
    return t.strip() or None


def full_name(a):
    parts = [a.get("firstName"), a.get("middleName"), a.get("surname")]
    return " ".join(p.strip() for p in parts if p and p.strip()).strip()


def norm_season(s):
    """'1 Year List for the 2026/2027 Season' -> '2026-27'"""
    m = re.search(r"(\d{4})\s*[/-]\s*(\d{4})", s or "")
    if m:
        return f"{int(m.group(1))}-{int(m.group(2)) % 100:02d}"
    return None


LIST_TYPES = [
    ("world ranking", "world"),
    ("1 year list", "one_year"),
    ("betvictor series", "betvictor"),
    ("end of season", "end_of_season"),
    ("centur", "centuries"),
    ("ast", "ast"),
]


def list_type_of(name):
    n = (name or "").lower()
    for key, t in LIST_TYPES:
        if key in n:
            return t
    return re.sub(r"[^a-z0-9]+", "_", n).strip("_")[:40] or "other"


PLAYER_COLUMNS = [
    ("wst_uuid", "VARCHAR(64) NULL"),
    ("wst_slug", "VARCHAR(128) NULL"),
    ("nickname", "VARCHAR(128) NULL"),
    ("dob", "DATE NULL"),
    ("turned_pro", "INT NULL"),
    ("photo", "VARCHAR(255) NULL"),
    ("bio", "TEXT NULL"),
    ("bio_quote", "VARCHAR(512) NULL"),
    ("bio_quote_source", "VARCHAR(255) NULL"),
    ("profile_updated_at", "DATETIME NULL"),
    # 官方生涯数据（careerStats）
    ("career_max_breaks", "INT NULL"),        # 生涯 147 满分杆次数（官方权威）
    ("highest_rank", "INT NULL"),             # 生涯最高世界排名
    ("world_championships", "INT NULL"),      # 世锦赛冠军次数
    ("masters_titles", "INT NULL"),           # 大师赛冠军次数
    ("uk_championships", "INT NULL"),         # 英锦赛冠军次数
    ("ranking_finals", "INT NULL"),           # 排名赛决赛次数
]

# wst_ranking 的增量列（老表补列用）
RANKING_EXTRA_COLUMNS = [("player_ast", "DECIMAL(5,1) NULL")]

SCHEMA_HIGHLIGHT = """
CREATE TABLE IF NOT EXISTS player_career_highlight (
  highlight_id BIGINT NOT NULL AUTO_INCREMENT,
  player_id    BIGINT NOT NULL,
  year         INT NULL,
  description  TEXT NULL,
  sort_order   INT NOT NULL DEFAULT 0,
  PRIMARY KEY (highlight_id),
  UNIQUE KEY uk_pch (player_id, sort_order),
  KEY idx_pch_player (player_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""

SCHEMA_SEASON_STAT = """
CREATE TABLE IF NOT EXISTS player_season_stat (
  id                  BIGINT NOT NULL AUTO_INCREMENT,
  player_id           BIGINT NOT NULL,
  season              INT NOT NULL,
  ranking             INT NULL,
  matches_played      INT NULL,
  matches_won         INT NULL,
  tournaments_won     INT NULL,
  fifty_plus_breaks   INT NULL,
  hundred_plus_breaks INT NULL,
  max_breaks          INT NULL,
  highest_break       INT NULL,
  avg_break           DECIMAL(6,1) NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uk_pss (player_id, season),
  KEY idx_pss_player (player_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""

SCHEMA_RANKING = """
CREATE TABLE IF NOT EXISTS wst_ranking (
  id                 BIGINT NOT NULL AUTO_INCREMENT,
  list_type          VARCHAR(48) NOT NULL,
  list_name          VARCHAR(160) NOT NULL,
  is_live            TINYINT(1) NOT NULL DEFAULT 0,
  season_label       VARCHAR(32) NULL,
  recalculate_after  VARCHAR(255) NULL,
  position           INT NOT NULL,
  player_uuid        VARCHAR(64) NOT NULL,
  player_id          BIGINT NULL,
  player_name        VARCHAR(160) NULL,
  country            VARCHAR(64) NULL,
  prize_money        BIGINT NULL,
  centuries_count    INT NULL,
  player_ast         DECIMAL(5,1) NULL,
  snapshot_date      DATE NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uk_wst_rank (list_type, is_live, player_uuid, snapshot_date),
  KEY idx_wst_rank_list (list_type, is_live, snapshot_date, position)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""


class Importer:
    def __init__(self, cur, dry=False, create_missing=True):
        self.cur = cur
        self.dry = dry
        self.create_missing = create_missing
        self.snapshot = date.today()
        self.exact, self.rev, self.alias = {}, {}, {}
        self.pcache = {}
        self.max_pid = 0
        self.stat = dict(matched=0, created=0, unmatched=[], players=0, highlights=0,
                         lists=0, positions=0, rank_matched=0, season_stats=0)

    # ---------- schema ----------
    def ensure_schema(self):
        self.cur.execute("SHOW COLUMNS FROM player")
        have = {r[0] for r in self.cur.fetchall()}
        for col, ddl in PLAYER_COLUMNS:
            if col not in have:
                print(f"  [DDL] player 增加列 {col} {ddl}")
                if not self.dry:
                    self.cur.execute(f"ALTER TABLE player ADD COLUMN {col} {ddl}")
        for name, ddl in (("player_career_highlight", SCHEMA_HIGHLIGHT), ("wst_ranking", SCHEMA_RANKING)):
            if not self.dry:
                self.cur.execute(ddl)
            print(f"  [DDL] 确保表 {name} 存在")
        if not self.dry:
            self.cur.execute(SCHEMA_SEASON_STAT)
            print("  [DDL] 确保表 player_season_stat 存在")
        # 老表补列（表已存在时 CREATE IF NOT EXISTS 不会改结构）
        if not self.dry:
            self.cur.execute("SHOW COLUMNS FROM wst_ranking")
            have_r = {r[0] for r in self.cur.fetchall()}
            for col, ddl in RANKING_EXTRA_COLUMNS:
                if col not in have_r:
                    print(f"  [DDL] wst_ranking 增加列 {col} {ddl}")
                    self.cur.execute(f"ALTER TABLE wst_ranking ADD COLUMN {col} {ddl}")
        if not self.dry:
            self.cur.execute("SHOW INDEX FROM player WHERE Key_name='uk_player_wst_uuid'")
            if not self.cur.fetchall():
                try:
                    self.cur.execute("ALTER TABLE player ADD UNIQUE KEY uk_player_wst_uuid (wst_uuid)")
                    print("  [DDL] player 增加唯一键 uk_player_wst_uuid")
                except Exception as e:
                    print(f"  [DDL] 唯一键建立跳过: {e}")

    # ---------- 姓名索引 ----------
    def build_index(self):
        self.cur.execute("SELECT player_id, name_en FROM player")
        for pid, ne in self.cur.fetchall():
            if not ne:
                continue
            e = ne.strip().lower()
            self.exact.setdefault(e, pid)
            p = e.split()
            if len(p) == 2:
                self.rev.setdefault(" ".join(reversed(p)), pid)
        self.cur.execute("SELECT alias, player_id FROM player_alias")
        for al, pid in self.cur.fetchall():
            if al:
                self.alias.setdefault(al.strip().lower(), pid)
        self.cur.execute("SELECT COALESCE(MAX(player_id),0) FROM player")
        self.max_pid = int(self.cur.fetchone()[0] or 0)
        print(f"  索引：球员 {len(self.exact)} 名（颠倒 {len(self.rev)}）· 别名 {len(self.alias)} · max_player_id={self.max_pid}")

    def map_player(self, name):
        """官方姓名 -> 本地 player_id；找不到时按需新建。"""
        name = (name or "").strip()
        if not name:
            return None
        if name in self.pcache:
            return self.pcache[name]
        k = name.lower()
        pid = self.exact.get(k) or self.rev.get(k)
        if pid is None:                       # 去中间名再试（三词 -> 首+尾）
            parts = k.split()
            if len(parts) >= 3:
                pid = self.exact.get(f"{parts[0]} {parts[-1]}") or self.rev.get(f"{parts[-1]} {parts[0]}")
        if pid is None:                       # cuetracker slug 别名
            pid = self.alias.get(k.replace(" ", "-"))
        if pid is None:
            if self.create_missing:
                self.max_pid += 1
                pid = self.max_pid
                if not self.dry:
                    self.cur.execute("INSERT INTO player (player_id, name_en) VALUES (%s,%s)", (pid, name))
                self.exact[k] = pid
                self.stat["created"] += 1
                print(f"    + 新建球员 id={pid} name={name!r}")
            else:
                self.stat["unmatched"].append(name)
                pid = None
        else:
            self.stat["matched"] += 1
        self.pcache[name] = pid
        return pid

    # ---------- 球员资料 ----------
    def fetch_players(self):
        out, page = [], 1
        while True:
            d = fetch_json(PLAYERS_BASE + f"?page.size=100&page.number={page}")
            data = d.get("data") or []
            out.extend(data)
            total = (d.get("meta") or {}).get("totalCount") or len(out)
            if not data or len(out) >= total:
                break
            page += 1
        return out

    def import_players(self):
        lst = self.fetch_players()
        print(f"[球员] 官方职业球员 {len(lst)} 人")
        for it in lst:
            uuid = it.get("id")
            a = it.get("attributes") or {}
            try:
                detail = fetch_json(PLAYERS_BASE + uuid)["data"]["attributes"]
            except Exception as e:
                print(f"    ! 详情失败 {full_name(a)}: {type(e).__name__}: {e}")
                detail = a
            name = full_name(detail) or full_name(a)
            pid = self.map_player(name)
            if pid is None:
                continue
            bio = detail.get("bio") or {}
            self.stat["players"] += 1
            photo = ((detail.get("media") or {}).get("profile")) or ((a.get("media") or {}).get("profile"))
            dob = detail.get("customDob") or detail.get("dob")
            turned = detail.get("customTurnedPro") or detail.get("turnedPro")
            try:
                if not self.dry:
                    self.cur.execute(
                        """UPDATE player SET wst_uuid=%s, wst_slug=%s, nickname=%s, dob=%s, turned_pro=%s,
                           photo=%s, bio=%s, bio_quote=%s, bio_quote_source=%s, profile_updated_at=%s
                           WHERE player_id=%s""",
                        (uuid, detail.get("playerSlug"), detail.get("customNickname") or detail.get("nickname"),
                         dob, turned, photo, clean_html(bio.get("biography")),
                         bio.get("quote"), bio.get("quoteSource"), datetime.now(), pid))
                # 官方生涯数据 careerStats（含权威的 147 次数 maxBreaks）
                cs = detail.get("careerStats") or {}
                if cs:
                    if not self.dry:
                        self.cur.execute(
                            """UPDATE player SET
                                 career_max_breaks=GREATEST(COALESCE(career_max_breaks,0), %s),
                                 highest_rank=%s, world_championships=%s, masters_titles=%s,
                                 uk_championships=%s, ranking_finals=%s
                               WHERE player_id=%s""",
                            (cs.get("maxBreaks"), cs.get("highestRanking"), cs.get("worldChampionships"),
                             cs.get("masters"), cs.get("ukChampionships"), cs.get("rankingFinals"), pid))
                    # 官方生涯 147 次数覆盖本地聚合值（本地 CSV 只到 2019，官方最全）
                    if cs.get("maxBreaks") is not None and not self.dry:
                        self.cur.execute(
                            "UPDATE player SET career_147=%s WHERE player_id=%s",
                            (cs.get("maxBreaks"), pid))
                # 官方逐赛季单杆数据 seasonStats
                ss = detail.get("seasonStats") or []
                for st in ss:
                    season = st.get("season")
                    if season is None:
                        continue
                    self.stat["season_stats"] += 1
                    if not self.dry:
                        self.cur.execute(
                            """INSERT INTO player_season_stat
                               (player_id, season, ranking, matches_played, matches_won, tournaments_won,
                                fifty_plus_breaks, hundred_plus_breaks, max_breaks, highest_break, avg_break)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                               ON DUPLICATE KEY UPDATE ranking=VALUES(ranking),
                                 matches_played=VALUES(matches_played), matches_won=VALUES(matches_won),
                                 tournaments_won=VALUES(tournaments_won), fifty_plus_breaks=VALUES(fifty_plus_breaks),
                                 hundred_plus_breaks=VALUES(hundred_plus_breaks), max_breaks=VALUES(max_breaks),
                                 highest_break=VALUES(highest_break), avg_break=VALUES(avg_break)""",
                            (pid, season, st.get("ranking"), st.get("matchesPlayed"), st.get("matchesWon"),
                             st.get("tournamentsWon"), st.get("fiftyPlusBreaks"), st.get("hundredPlusBreaks"),
                             st.get("maxBreaks"), st.get("highestBreak"), st.get("avgBreak")))
            except pymysql.err.IntegrityError as e:
                # wst_uuid 唯一键冲突等，跳过该球员继续，避免整批中断
                print(f"    ! 写入冲突 {name} (pid={pid}): {e}")
                continue
            # 生涯大事记
            hl = detail.get("careerHighlights") or []
            if not self.dry:
                self.cur.execute("DELETE FROM player_career_highlight WHERE player_id=%s", (pid,))
            for i, h in enumerate(hl):
                desc = clean_html(h.get("description"))
                if not desc:
                    continue
                self.stat["highlights"] += 1
                if not self.dry:
                    self.cur.execute(
                        "INSERT INTO player_career_highlight (player_id, year, description, sort_order) "
                        "VALUES (%s,%s,%s,%s)", (pid, h.get("year"), desc, i))
            print(f"    {name:<24} id={pid:<7} 大事记 {len(hl):>2} 条  bio={'有' if bio.get('biography') else '无'}")

    # ---------- 官方排名 ----------
    def import_rankings(self):
        d = fetch_json(RANKINGS_BASE)
        lists = d.get("data") or []
        print(f"[排名] 榜单 {len(lists)} 个（快照日 {self.snapshot}）")
        for rk in lists:
            a = rk.get("attributes") or {}
            name = a.get("name") or "?"
            lt = list_type_of(name)
            live = 1 if a.get("live") else 0
            season = norm_season(name)
            positions = a.get("positions") or []
            self.stat["lists"] += 1
            if not self.dry:
                # 同一榜单同一快照先清，保证重跑幂等
                self.cur.execute(
                    "DELETE FROM wst_ranking WHERE list_type=%s AND is_live=%s AND snapshot_date=%s",
                    (lt, live, self.snapshot))
            n_match = 0
            for p in positions:
                pl = p.get("player") or {}
                nm = full_name(pl)
                pid = self.map_player(nm) if nm else None
                if pid:
                    n_match += 1
                self.stat["positions"] += 1
                if not self.dry:
                    self.cur.execute(
                        """INSERT INTO wst_ranking (list_type, list_name, is_live, season_label,
                           recalculate_after, position, player_uuid, player_id, player_name, country,
                           prize_money, centuries_count, player_ast, snapshot_date)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                           ON DUPLICATE KEY UPDATE position=VALUES(position), prize_money=VALUES(prize_money),
                           centuries_count=VALUES(centuries_count), player_ast=VALUES(player_ast),
                           player_id=VALUES(player_id), player_name=VALUES(player_name)""",
                        (lt, name, live, season, a.get("recalculateAfter"), p.get("position"),
                         p.get("playerID") or pl.get("playerID"), pid, nm, pl.get("country"),
                         p.get("prizeMoney"), p.get("centuriesCount"), p.get("playerAst"), self.snapshot))
            self.stat["rank_matched"] += n_match
            print(f"    {name[:46]:<48} live={live} n={len(positions):>3} 匹配本地 {n_match}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--players-only", action="store_true")
    ap.add_argument("--rankings-only", action="store_true")
    ap.add_argument("--no-create", action="store_true", help="匹配不到的官方球员不新建")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    imp = Importer(cur, dry=args.dry_run, create_missing=not args.no_create)
    imp.ensure_schema()
    imp.build_index()

    if not args.rankings_only:
        imp.import_players()
    if not args.players_only:
        imp.import_rankings()

    if not args.dry_run:
        conn.commit()
    conn.close()

    s = imp.stat
    print("\n===== 汇总 =====")
    print(f"  球员资料写入      : {s['players']}")
    print(f"  生涯大事记        : {s['highlights']}")
    print(f"  逐赛季单杆统计    : {s['season_stats']}")
    print(f"  姓名匹配 / 新建   : {s['matched']} / {s['created']}")
    print(f"  榜单数            : {s['lists']}")
    print(f"  排位条数          : {s['positions']}（匹配本地 {s['rank_matched']}）")
    if s["unmatched"]:
        print(f"  未匹配（{len(s['unmatched'])}）: {', '.join(s['unmatched'][:40])}")
    print("DONE" + (" (dry-run)" if args.dry_run else ""))


if __name__ == "__main__":
    main()
