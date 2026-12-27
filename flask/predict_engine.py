# -*- coding: utf-8 -*-
"""AI 胜率预测引擎（v2）—— 多维度、可解释、赛事背景真实校验。

与旧版 `ai_client._fallback` 的区别：
  * 不再只看「破百 + 冠军 + 交手」三项，而是六维度加权：
      生涯荣誉 / 当赛季表现 / 得分能力 / 压制对手能力 / 交手记录 / 近期状态
  * 「赛事背景」必须能在本地赛事库里对应上真实数据才生效，
    对不上就明确告知用户「未匹配到赛事库，本预测不含赛事专项数据」，绝不编造
  * 依据赛事局制（短局 / 中局 / 长局）动态调整各维度权重
  * 输出结构化「依据」便于前端逐条展示，而不是一句黑箱结论

所有数据来自本站本地库：
  matches(211k 场，含 best_of / score / frame_scores) · player · career_event
  edition · event · wst_ranking · head_to_head
"""
import datetime
import re
import time

from db import query

# ---------------------------------------------------------------------------
# 小工具
# ---------------------------------------------------------------------------
_EPS = 1e-9
_SEASON_MONTH = 6          # 6 月起算新赛季（与全站口径一致）


def season_start_year(d=None):
    d = d or datetime.date.today()
    return d.year if d.month >= _SEASON_MONTH else d.year - 1


def season_label(y):
    return "%d-%02d" % (y, (y + 1) % 100)


def _season_bounds(y):
    return "%d-%02d-01" % (y, _SEASON_MONTH), "%d-%02d-01" % (y + 1, _SEASON_MONTH)


def _f(x, d=0.0):
    try:
        return float(x)
    except Exception:
        return d


def _num(v):
    """从 '10-7' 这类比分里取出 (a, b)。"""
    m = re.match(r"^\s*(\d+)\s*[-:]\s*(\d+)\s*$", v or "")
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


def rel(sa, sb):
    """把两个维度的原始强度压到 [-1, 1]，表示 A 相对 B 的优势。"""
    sa, sb = _f(sa), _f(sb)
    den = abs(sa) + abs(sb)
    if den < _EPS:
        return 0.0
    return (sa - sb) / den


# ---------------------------------------------------------------------------
# 单局数据解析（frame_scores）
#   '71-8; 50-71(55); 117(60,57)-6'  → 每局 "本方得分(本方50+单杆)-对手得分(对手单杆)"
# ---------------------------------------------------------------------------
_frame_cache = {}          # player_id -> {"ts", "data"}
_FRAME_TTL = 3600


def frame_stats(player_id):
    """从 frame_scores 解析球员的得分能力（50+ / 破百 / 最高单杆 / 单局均值）。"""
    if not player_id:
        return None
    c = _frame_cache.get(player_id)
    if c and time.time() - c["ts"] < _FRAME_TTL:
        return c["data"]
    rows = query(
        "SELECT player1_id, frame_scores FROM matches "
        "WHERE (player1_id=%s OR player2_id=%s) "
        "AND frame_scores IS NOT NULL AND frame_scores<>'' "
        "ORDER BY match_date DESC LIMIT 1200",
        (player_id, player_id))
    frames = 0
    pts = 0
    b50 = b100 = 0
    hi = 0
    hi_break = 0
    for r in rows:
        p1 = r["player1_id"] == player_id
        for fr in (r["frame_scores"] or "").split(";"):
            fr = fr.strip()
            if not fr or "-" not in fr:
                continue
            left, _, right = fr.partition("-")
            mine, theirs = (left, right) if p1 else (right, left)
            mv = _score_of(mine)
            tv = _score_of(theirs)
            if mv is None:
                continue
            sc, breaks = mv
            frames += 1
            pts += sc
            if sc >= 100:
                b100 += 1
            elif sc >= 50:
                b50 += 1
            if sc > hi:
                hi = sc
            if breaks:
                hi_break = max(hi_break, max(breaks))
    data = {
        "sample": frames,
        "avgPoints": round(pts / frames, 1) if frames else 0.0,
        "b50": b50,
        "b100": b100,
        "rate50": round((b50 + b100) / frames * 100, 1) if frames else 0.0,
        "rate100": round(b100 / frames * 100, 2) if frames else 0.0,
        "highest": hi,
        "highestBreak": hi_break,
    }
    _frame_cache[player_id] = {"ts": time.time(), "data": data}
    return data


def _score_of(token):
    """'117(60,57)' → (117, [60, 57])；'x' → None"""
    token = (token or "").strip()
    m = re.match(r"^(\d+)\s*(?:\(([^)]*)\))?$", token)
    if not m:
        return None
    sc = int(m.group(1))
    br = [int(x) for x in re.findall(r"\d+", m.group(2) or "")]
    return sc, br


# ---------------------------------------------------------------------------
# 各项统计
# ---------------------------------------------------------------------------
def career_record(pid):
    """生涯胜负（matches 表只有 winner_id，参赛方用 player1/player2 判定）。"""
    r = query("SELECT COUNT(*) c, SUM(winner_id=%s) w FROM matches "
              "WHERE player1_id=%s OR player2_id=%s", (pid, pid, pid))
    r = r[0] if r else {}
    total = int(r.get("c") or 0)
    win = int(r.get("w") or 0)
    return {"total": total, "win": win, "loss": total - win,
            "rate": round(win / total * 100, 1) if total else 0.0}


def season_record(pid, sy):
    """某赛季（起始年 sy）的胜负 + 夺冠。"""
    s0, s1 = _season_bounds(sy)
    r = query("SELECT COUNT(*) c, SUM(winner_id=%s) w FROM matches "
              "WHERE (player1_id=%s OR player2_id=%s) AND match_date>=%s AND match_date<%s",
              (pid, pid, pid, s0, s1))
    r = r[0] if r else {}
    total = int(r.get("c") or 0)
    win = int(r.get("w") or 0)
    titles = query("SELECT title,type FROM career_event WHERE player_id=%s AND year=%s",
                   (pid, sy)) or []
    return {"season": season_label(sy), "total": total, "win": win,
            "loss": total - win,
            "rate": round(win / total * 100, 1) if total else 0.0,
            "titles": titles}


def dominance(pid, best_of_max=None):
    """压制对手能力：场均净胜局、零封率、决胜局（1 分差）胜率。"""
    sql = ("SELECT score, winner_id, best_of, player1_id FROM matches "
           "WHERE (player1_id=%s OR player2_id=%s) AND score IS NOT NULL AND score<>'' "
           "ORDER BY match_date DESC LIMIT 4000")
    rows = query(sql, (pid, pid)) or []
    won_margin = []
    played = swept = swept_by = 0
    dec_win = dec_total = 0
    for r in rows:
        if best_of_max:
            bo = r.get("best_of") or 0
            if bo and bo > best_of_max:
                continue
        sc = _num(r.get("score"))
        if not sc:
            continue
        a, b = sc
        # score 的左右与 player1/player2 一一对应
        mine, theirs = (a, b) if r["player1_id"] == pid else (b, a)
        diff = abs(a - b)
        played += 1
        if mine > theirs:
            won_margin.append(mine - theirs)
            if theirs == 0:
                swept += 1
        else:
            if mine == 0:
                swept_by += 1
        if diff == 1:
            dec_total += 1
            if mine > theirs:
                dec_win += 1
    return {
        "sample": played,
        "avgMargin": round(sum(won_margin) / len(won_margin), 2) if won_margin else 0.0,
        "sweep": swept,
        "sweepRate": round(swept / played * 100, 1) if played else 0.0,
        "sweptBy": swept_by,
        "deciderRate": round(dec_win / dec_total * 100, 1) if dec_total else None,
        "deciderSample": dec_total,
    }


def long_match_record(pid, threshold=17):
    """长局制战绩（best_of >= threshold）：耐力与长盘经验。"""
    r = query("SELECT COUNT(*) c, SUM(winner_id=%s) w FROM matches "
              "WHERE (player1_id=%s OR player2_id=%s) AND best_of>=%s",
              (pid, pid, pid, threshold))
    r = r[0] if r else {}
    total = int(r.get("c") or 0)
    win = int(r.get("w") or 0)
    return {"total": total, "win": win,
            "rate": round(win / total * 100, 1) if total else 0.0}


def recent_matches(pid, n=5):
    """最近 n 场（含对手名、比分、赛事名）。"""
    rows = query(
        "SELECT m.match_date, m.round, m.score, m.winner_id, m.best_of, "
        "       m.player1_id, m.player2_id, e.event_id, ev.name event_name, ev.type event_type "
        "FROM matches m "
        "LEFT JOIN edition e ON e.edition_id=m.edition_id "
        "LEFT JOIN event ev ON ev.event_id=e.event_id "
        "WHERE (m.player1_id=%s OR m.player2_id=%s) AND m.winner_id IS NOT NULL "
        "ORDER BY m.match_date DESC LIMIT %s", (pid, pid, n)) or []
    out = []
    for r in rows:
        opp = r["player2_id"] if r["player1_id"] == pid else r["player1_id"]
        out.append({
            "date": str(r["match_date"] or ""),
            "round": r["round"],
            "score": r["score"],
            "bestOf": r["best_of"],
            "eventName": r["event_name"],
            "eventType": r["event_type"],
            "win": r["winner_id"] == pid,
            "opponentId": opp,
        })
    _fill_names(out, "opponentId", "opponent")
    return out


def recent_form(pid, n=12):
    rows = query("SELECT winner_id FROM matches WHERE player1_id=%s OR player2_id=%s "
                 "ORDER BY match_date DESC LIMIT %s", (pid, pid, n)) or []
    win = sum(1 for r in rows if r["winner_id"] == pid)
    return {"sample": len(rows), "win": win, "loss": len(rows) - win,
            "rate": round(win / len(rows) * 100, 1) if rows else 0.0}


# ---------------------------------------------------------------------------
# 交手记录
# ---------------------------------------------------------------------------
def h2h_matches(a, b, limit=None, event_id=None):
    """两人之间的比赛（按时间倒序）。"""
    sql = ("SELECT m.match_date, m.round, m.score, m.winner_id, m.best_of, "
           "       m.player1_id, m.player2_id, ev.name event_name, ev.event_id "
           "FROM matches m "
           "LEFT JOIN edition e ON e.edition_id=m.edition_id "
           "LEFT JOIN event ev ON ev.event_id=e.event_id "
           "WHERE ((m.player1_id=%s AND m.player2_id=%s) OR (m.player1_id=%s AND m.player2_id=%s)) "
           "  AND m.winner_id IS NOT NULL ")
    args = [a, b, b, a]
    if event_id:
        sql += " AND ev.event_id=%s "
        args.append(event_id)
    sql += "ORDER BY m.match_date DESC "
    if limit:
        sql += "LIMIT %s"
        args.append(limit)
    rows = query(sql, tuple(args)) or []
    out = []
    for r in rows:
        out.append({
            "date": str(r["match_date"] or ""),
            "round": r["round"],
            "score": r["score"],
            "bestOf": r["best_of"],
            "eventName": r["event_name"],
            "eventId": r["event_id"],
            "winnerId": r["winner_id"],
        })
    return out


def h2h_summary(a, b, matches=None):
    ms = matches if matches is not None else h2h_matches(a, b)
    wa = sum(1 for m in ms if m["winnerId"] == a)
    wb = sum(1 for m in ms if m["winnerId"] == b)
    return {"total": wa + wb, "winsA": wa, "winsB": wb, "matches": ms[:12]}


# ---------------------------------------------------------------------------
# 赛事背景（真实校验）
# ---------------------------------------------------------------------------
# 常用赛事中文名 -> 库内英文名（用于把「苏格兰公开赛」这类中文赛事背景解析到本地 event）
_EVENT_CN = {
    "英国公开赛": "British Open",
    "不列颠公开赛": "British Open",
    "中国公开赛": "China Open",
    "英格兰公开赛": "English Open",
    "欧洲大师赛": "European Masters",
    "德国大师赛": "German Masters",
    "国际锦标赛": "International Championship",
    "大师赛": "Masters",
    "北爱尔兰公开赛": "Northern Ireland Open",
    "球员锦标赛": "Players Championship",
    "苏格兰公开赛": "Scottish Open",
    "上海大师赛": "Shanghai Masters",
    "巡回锦标赛": "Tour Championship",
    "英锦赛": "UK Championship",
    "英国锦标赛": "UK Championship",
    "威尔士公开赛": "Welsh Open",
    "世锦赛": "World Championship",
    "世界锦标赛": "World Championship",
    "世界公开赛": "World Open",
    "冠中冠": "Champion of Champions",
    "冠军联赛": "Championship League",
    "单局限时赛": "Snooker Shoot Out",
    "单局制": "Snooker Shoot Out",
    "武汉公开赛": "Wuhan Open",
    "深圳公开赛": "Shenzhen Open",
    "西安大奖赛": "Xi'an Grand Prix",
}

# 赞助商 / 常见修饰词（归一化时剔除，便于匹配库内赛事名）
_EVENT_SPONSORS = [
    "betvictor", "sportsbet.io", "sportsbet", "leasing options", "leasing",
    "victorian plumbing", "machineseeker", "taom", "johnstone's paint",
    "johnstones paint", "unibet", "dafabet", "ricoh", "coral", "william hill",
    "888sport", "weide", "wst", "19.com", "cazoo", "betfred",
]

# 英文别名（归一化后）-> 库内标准英文名，用于消歧（如 "shoot out" 可能误匹配到历史赛事）
_EVENT_EN_ALIAS = {
    "shoot out": "Snooker Shoot Out",
    "shootout": "Snooker Shoot Out",
    "single frame shoot out": "Snooker Shoot Out",
}


def _norm_event(s):
    """赛事名归一化：小写、去赞助商、去年份、去 Qualifiers/Stage 后缀、折叠空格。"""
    s = (s or "").lower()
    s = re.sub(r"\b20\d\d\b", " ", s)
    for sp in _EVENT_SPONSORS:
        s = s.replace(sp, " ")
    s = re.sub(r"\b(qualifiers?|stage\s*\w+|group\s*\w+|week\s*\w+)\b", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def resolve_event(ctx):
    """把用户给的赛事名（中/英文、可带赞助商/年份/资格赛后缀）解析到本地 event 表；对不上返回 None。"""
    if not ctx:
        return None
    ctx = ctx.strip()
    if not ctx:
        return None
    # 1) 精确匹配
    rows = query("SELECT event_id,name,type,level FROM event WHERE name=%s LIMIT 1", (ctx,))
    if rows:
        return rows[0]
    # 2) 中文名映射
    for cn, en in _EVENT_CN.items():
        if cn in ctx:
            rows = query("SELECT event_id,name,type,level FROM event WHERE name=%s LIMIT 1", (en,))
            if rows:
                return rows[0]
    # 3) 归一化后匹配（去赞助商/年份/后缀）
    norm = _norm_event(ctx)
    if norm:
        # 3a) 英文别名消歧优先（如 "shoot out" -> Snooker Shoot Out）
        for alias, canonical in _EVENT_EN_ALIAS.items():
            if alias == norm or alias in norm:
                rows = query("SELECT event_id,name,type,level FROM event WHERE name=%s LIMIT 1", (canonical,))
                if rows:
                    return rows[0]
        # 3b) 与库内赛事名的归一化精确匹配
        rows = query("SELECT event_id,name,type,level FROM event")
        best = None
        for r in rows:
            rn = _norm_event(r["name"])
            if rn and rn == norm:
                return r
            # 3c) 包含匹配（库内名是输入的子串，取最长，避免 "Masters" 误匹配 "Shanghai Masters"）
            if rn and (rn in norm or norm in rn):
                if best is None or len(rn) > len(_norm_event(best["name"])):
                    best = r
        if best:
            return best
    # 4) 兜底 LIKE
    rows = query(
        "SELECT event_id,name,type,level FROM event "
        "WHERE name LIKE %s OR %s LIKE CONCAT('%%',name,'%%') "
        "ORDER BY CHAR_LENGTH(name) DESC LIMIT 1", ("%" + ctx + "%", ctx))
    return rows[0] if rows else None


def event_profile(player_id, event_id):
    """某球员在该赛事的历史战绩。"""
    r = query(
        "SELECT COUNT(*) c, SUM(m.winner_id=%s) w, MAX(m.best_of) mbo "
        "FROM matches m JOIN edition e ON e.edition_id=m.edition_id "
        "WHERE e.event_id=%s AND (m.player1_id=%s OR m.player2_id=%s)",
        (player_id, event_id, player_id, player_id))
    r = r[0] if r else {}
    total = int(r.get("c") or 0)
    win = int(r.get("w") or 0)
    return {"total": total, "win": win, "loss": total - win,
            "rate": round(win / total * 100, 1) if total else 0.0,
            "maxBestOf": r.get("mbo")}


def event_format(event_id, recent=6):
    """该赛事最近几届的局制（取各届决赛/最长局 best_of 的中位数）以判断长短局。"""
    rows = query(
        "SELECT e.year, MAX(m.best_of) mbo "
        "FROM matches m JOIN edition e ON e.edition_id=m.edition_id "
        "WHERE e.event_id=%s AND m.best_of IS NOT NULL AND m.best_of>0 "
        "GROUP BY e.year ORDER BY e.year DESC LIMIT %s", (event_id, recent)) or []
    vals = sorted(int(r["mbo"]) for r in rows if r.get("mbo"))
    if not vals:
        return None
    mid = vals[len(vals) // 2]
    return {"bestOf": mid, "samples": vals, "years": [r["year"] for r in rows]}


def classify_format(best_of):
    if not best_of:
        return {"kind": "unknown", "bestOf": None}
    bo = int(best_of)
    if bo <= 7:
        k = "short"
    elif bo < 17:
        k = "mid"
    else:
        k = "long"
    return {"kind": k, "bestOf": bo}


# ---------------------------------------------------------------------------
# 权重
# ---------------------------------------------------------------------------
BASE_W = {
    "career": 0.20,      # 生涯荣誉
    "season": 0.16,      # 当赛季表现
    "scoring": 0.14,     # 得分能力
    "dominance": 0.14,   # 压制对手能力
    "h2h": 0.22,         # 交手记录
    "form": 0.14,        # 近期状态
}
FORMAT_ADJ = {
    "short": {"career": -0.06, "form": +0.05, "dominance": +0.04, "h2h": -0.03},
    "mid": {},
    "long": {"career": +0.07, "scoring": +0.05, "form": -0.06,
             "dominance": -0.04, "season": -0.02},
    "unknown": {},
}
# 每个维度的「敏感度」，越大越激进
SENS = {"career": 2.2, "season": 2.0, "scoring": 1.6,
        "dominance": 1.7, "h2h": 2.6, "form": 1.8}


def build_weights(fmt_kind, h2h_total):
    w = dict(BASE_W)
    for k, v in FORMAT_ADJ.get(fmt_kind, {}).items():
        w[k] = max(0.02, w[k] + v)
    # 交手样本太少时降低其权重（3 场以内不足以说明问题）
    if h2h_total < 3:
        drop = w["h2h"] * (0.6 if h2h_total else 1.0)
        w["h2h"] = w["h2h"] - drop
        dist = sum(v for k, v in w.items() if k != "h2h") or 1
        for k in w:
            if k != "h2h":
                w[k] += drop * w[k] / dist
    s = sum(w.values()) or 1
    return {k: round(v / s, 3) for k, v in w.items()}


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def _names(ids):
    if not ids:
        return {}
    ph = ",".join(["%s"] * len(ids))
    rows = query("SELECT player_id,name_en,name_cn,nationality FROM player "
                 "WHERE player_id IN (%s)" % ph, tuple(ids)) or []
    return {r["player_id"]: r for r in rows}


def _fill_names(items, id_key, out_key):
    ids = [i[id_key] for i in items if i.get(id_key)]
    m = _names(list(set(ids)))
    for i in items:
        p = m.get(i.get(id_key)) or {}
        i[out_key] = {"nameEn": p.get("name_en"), "nameCn": p.get("name_cn"),
                      "playerId": i.get(id_key), "nationality": p.get("nationality")}


def analyse(pa, pb, event_context="", lang="zh"):
    """核心：返回可解释的完整预测结果。pa / pb 为 player 表行（可能为空）。"""
    ida = (pa or {}).get("player_id")
    idb = (pb or {}).get("player_id")
    sy = season_start_year()

    ev = resolve_event(event_context)
    ev_id = ev["event_id"] if ev else None
    fmt = None
    if ev_id:
        ef = event_format(ev_id)
        fmt = classify_format(ef["bestOf"] if ef else None)
        if ef:
            fmt["samples"] = ef["samples"]
            fmt["years"] = ef["years"]
    if not fmt:
        fmt = {"kind": "unknown", "bestOf": None}

    # ---- 六维度原始强度 -------------------------------------------------
    dims = []

    # 1) 生涯荣誉：三大赛 x25 + 排名赛 x10 + 总冠军 x4 + 破百 x0.6
    def honours(p):
        tc = _f((p or {}).get("triple_crown_titles"))
        rt = _f((p or {}).get("ranking_titles"))
        tt = _f((p or {}).get("total_titles"))
        cb = _f((p or {}).get("century_breaks"))
        return tc * 25 + rt * 10 + tt * 4 + cb * 0.6

    dims.append({
        "key": "career",
        "a": honours(pa), "b": honours(pb),
        "metrics": [
            {"k": "tripleCrown", "a": int(_f((pa or {}).get("triple_crown_titles"))),
             "b": int(_f((pb or {}).get("triple_crown_titles")))},
            {"k": "rankingTitles", "a": int(_f((pa or {}).get("ranking_titles"))),
             "b": int(_f((pb or {}).get("ranking_titles")))},
            {"k": "totalTitles", "a": int(_f((pa or {}).get("total_titles"))),
             "b": int(_f((pb or {}).get("total_titles")))},
            {"k": "centuryBreaks", "a": int(_f((pa or {}).get("century_breaks"))),
             "b": int(_f((pb or {}).get("century_breaks")))},
        ],
    })

    # 2) 当赛季表现
    sra = season_record(ida, sy) if ida else {}
    srb = season_record(idb, sy) if idb else {}
    dims.append({
        "key": "season",
        "a": (sra.get("rate") or 0) + len(sra.get("titles") or []) * 15,
        "b": (srb.get("rate") or 0) + len(srb.get("titles") or []) * 15,
        "metrics": [
            {"k": "seasonWinRate", "a": sra.get("rate"), "b": srb.get("rate")},
            {"k": "seasonMatches", "a": sra.get("total"), "b": srb.get("total")},
            {"k": "seasonTitles", "a": len(sra.get("titles") or []),
             "b": len(srb.get("titles") or [])},
        ],
    })

    # 3) 得分能力：破百率 + 50+ 频率 + 最高单杆
    fsa = frame_stats(ida) or {}
    fsb = frame_stats(idb) or {}
    dims.append({
        "key": "scoring",
        "a": (fsa.get("rate100") or 0) * 6 + (fsa.get("rate50") or 0) * 1.2
             + (fsa.get("highestBreak") or 0) * 0.06,
        "b": (fsb.get("rate100") or 0) * 6 + (fsb.get("rate50") or 0) * 1.2
             + (fsb.get("highestBreak") or 0) * 0.06,
        "metrics": [
            {"k": "rate100", "a": fsa.get("rate100"), "b": fsb.get("rate100")},
            {"k": "rate50", "a": fsa.get("rate50"), "b": fsb.get("rate50")},
            {"k": "avgPoints", "a": fsa.get("avgPoints"), "b": fsb.get("avgPoints")},
            {"k": "highestBreak", "a": fsa.get("highestBreak"), "b": fsb.get("highestBreak")},
            {"k": "frameSample", "a": fsa.get("sample"), "b": fsb.get("sample")},
        ],
    })

    # 4) 压制对手能力
    doma = dominance(ida) if ida else {}
    domb = dominance(idb) if idb else {}
    dims.append({
        "key": "dominance",
        "a": (doma.get("avgMargin") or 0) * 8 + (doma.get("sweepRate") or 0) * 0.5
             + ((doma.get("deciderRate") or 50) - 50) * 0.4,
        "b": (domb.get("avgMargin") or 0) * 8 + (domb.get("sweepRate") or 0) * 0.5
             + ((domb.get("deciderRate") or 50) - 50) * 0.4,
        "metrics": [
            {"k": "avgMargin", "a": doma.get("avgMargin"), "b": domb.get("avgMargin")},
            {"k": "sweep", "a": doma.get("sweep"), "b": domb.get("sweep")},
            {"k": "sweepRate", "a": doma.get("sweepRate"), "b": domb.get("sweepRate")},
            {"k": "deciderRate", "a": doma.get("deciderRate"), "b": domb.get("deciderRate")},
        ],
    })

    # 5) 交手记录（生涯）
    h2h = h2h_summary(ida, idb) if (ida and idb) else {"total": 0, "winsA": 0, "winsB": 0, "matches": []}
    hr_a = h2h["winsA"] / h2h["total"] * 100 if h2h["total"] else 50
    hr_b = h2h["winsB"] / h2h["total"] * 100 if h2h["total"] else 50
    dims.append({
        "key": "h2h",
        "a": hr_a, "b": hr_b,
        "metrics": [
            {"k": "h2hWins", "a": h2h["winsA"], "b": h2h["winsB"]},
            {"k": "h2hRate", "a": round(hr_a, 1) if h2h["total"] else None,
             "b": round(hr_b, 1) if h2h["total"] else None},
            {"k": "h2hTotal", "a": h2h["total"], "b": h2h["total"]},
        ],
    })

    # 6) 近期状态
    rfa = recent_form(ida) if ida else {}
    rfb = recent_form(idb) if idb else {}
    dims.append({
        "key": "form",
        "a": rfa.get("rate") or 0, "b": rfb.get("rate") or 0,
        "metrics": [
            {"k": "formWin", "a": rfa.get("win"), "b": rfb.get("win")},
            {"k": "formLoss", "a": rfa.get("loss"), "b": rfb.get("loss")},
            {"k": "formRate", "a": rfa.get("rate"), "b": rfb.get("rate")},
        ],
    })

    # ---- 赛事专项（只有真的能对上才生效） --------------------------------
    event_insight = {"matched": False, "input": event_context or ""}
    if ev:
        epa = event_profile(ida, ev_id) if ida else {"total": 0, "win": 0, "rate": 0}
        epb = event_profile(idb, ev_id) if idb else {"total": 0, "win": 0, "rate": 0}
        ev_h2h = h2h_summary(ida, idb, h2h_matches(ida, idb, event_id=ev_id))
        cta = query("SELECT COUNT(*) c FROM career_event WHERE player_id=%s AND year IS NOT NULL "
                    "AND title=(SELECT name FROM event WHERE event_id=%s)", (ida, ev_id)) if ida else [{"c": 0}]
        ctb = query("SELECT COUNT(*) c FROM career_event WHERE player_id=%s AND year IS NOT NULL "
                    "AND title=(SELECT name FROM event WHERE event_id=%s)", (idb, ev_id)) if idb else [{"c": 0}]
        event_insight = {
            "matched": True,
            "eventId": ev_id,
            "name": ev["name"],
            "type": ev.get("type"),
            "level": ev.get("level"),
            "aRecord": epa,
            "bRecord": epb,
            "headToHead": ev_h2h,
            "aTitles": int((cta[0] or {}).get("c") or 0),
            "bTitles": int((ctb[0] or {}).get("c") or 0),
            "format": fmt,
        }
        # 赛事专项交手并入手交维度（真实数据，权重再叠加）
        if ev_h2h["total"] >= 2:
            bonus = 0.10
            tot = h2h["total"] + ev_h2h["total"]
            hr_a = (h2h["winsA"] + ev_h2h["winsA"] * 1.5) / (tot + ev_h2h["total"] * 0.5) * 100
            hr_b = (h2h["winsB"] + ev_h2h["winsB"] * 1.5) / (tot + ev_h2h["total"] * 0.5) * 100
            for d in dims:
                if d["key"] == "h2h":
                    d["a"], d["b"] = hr_a, hr_b
        # 该赛事战绩并入手（样本 >= 6 才有统计意义）
        if epa.get("total", 0) >= 6 and epb.get("total", 0) >= 6:
            for d in dims:
                if d["key"] == "season":
                    d["a"] += (epa.get("rate") or 0) * 0.35
                    d["b"] += (epb.get("rate") or 0) * 0.35
                    d["eventBoost"] = True

    # ---- 加权 -----------------------------------------------------------
    w = build_weights(fmt["kind"], h2h["total"])
    logit = 0.0
    parts = []
    for d in dims:
        r = rel(d["a"], d["b"])
        contrib = w.get(d["key"], 0) * SENS.get(d["key"], 1.6) * r
        logit += contrib
        parts.append({
            "key": d["key"],
            "weight": w.get(d["key"], 0),
            "rel": round(r, 4),
            "contrib": round(contrib, 4),
            "favor": "A" if r > 0.02 else ("B" if r < -0.02 else "even"),
            "metrics": d["metrics"],
            "eventBoost": d.get("eventBoost", False),
        })
    import math
    rate_a = 100 / (1 + math.exp(-logit))
    rate_a = max(3.0, min(97.0, rate_a))
    parts.sort(key=lambda x: -abs(x["contrib"]))
    for i, p in enumerate(parts):
        p["rank"] = i + 1

    # ---- 长局制专项维度（长局才展示） ------------------------------------
    if fmt["kind"] == "long" and ida and idb:
        lm_a = long_match_record(ida)
        lm_b = long_match_record(idb)
        if lm_a["total"] >= 5 and lm_b["total"] >= 5:
            parts.append({
                "key": "longMatch", "weight": 0.0, "rel": round(rel(lm_a["rate"], lm_b["rate"]), 4),
                "contrib": 0.0, "rank": len(parts) + 1, "extra": True,
                "favor": "A" if lm_a["rate"] > lm_b["rate"] else "B",
                "metrics": [
                    {"k": "longMatches", "a": lm_a["total"], "b": lm_b["total"]},
                    {"k": "longWinRate", "a": lm_a["rate"], "b": lm_b["rate"]},
                ],
            })

    # ---- 叙述（中英双语，确定性生成；LLM 仅做润色可选） -------------------
    narrative = _narrative(pa, pb, ida, idb, parts, rate_a, fmt, event_insight,
                           h2h, rfa, rfb, sra, srb, fsa, fsb)

    return {
        "win_rate_a": round(rate_a, 1),
        "win_rate_b": round(100 - rate_a, 1),
        "player_a": _brief(pa, ida),
        "player_b": _brief(pb, idb),
        "format": fmt,
        "weights": w,
        "dimensions": parts,
        "h2h": h2h,
        "recent": {"a": recent_matches(ida, 5) if ida else [],
                   "b": recent_matches(idb, 5) if idb else []},
        "season": {"label": season_label(sy), "a": sra, "b": srb},
        "scoring": {"a": fsa, "b": fsb},
        "dominance": {"a": doma, "b": domb},
        "event": event_insight,
        "narrative": narrative,
        "basis": _basis(event_insight, h2h, fsa, fsb),
    }


def _brief(p, pid):
    if not p:
        return {"playerId": pid, "nameEn": None, "nameCn": None}
    return {"playerId": pid, "nameEn": p.get("name_en"), "nameCn": p.get("name_cn"),
            "nationality": p.get("nationality"),
            "turnedPro": p.get("turned_pro"),
            "centuryBreaks": p.get("century_breaks"),
            "rankingTitles": p.get("ranking_titles"),
            "tripleCrownTitles": p.get("triple_crown_titles"),
            "totalTitles": p.get("total_titles")}


def _display(p, pid, lang):
    if p:
        if lang == "zh" and p.get("name_cn"):
            return p["name_cn"]
        return p.get("name_en") or str(pid)
    return str(pid)


def _narrative(pa, pb, ida, idb, parts, rate_a, fmt, ev, h2h, rfa, rfb, sra, srb, fsa, fsb):
    na_en = (pa or {}).get("name_en") or str(ida)
    nb_en = (pb or {}).get("name_en") or str(idb)
    na_cn = (pa or {}).get("name_cn") or na_en
    nb_cn = (pb or {}).get("name_cn") or nb_en
    win_en, lose_en = (na_en, nb_en) if rate_a >= 50 else (nb_en, na_en)
    win_cn, lose_cn = (na_cn, nb_cn) if rate_a >= 50 else (nb_cn, na_cn)
    top = [p for p in parts if not p.get("extra")][:3]
    conf = max(rate_a, 100 - rate_a)

    fmt_txt_en = {"short": "short-format", "mid": "mid-format",
                  "long": "long-format", "unknown": "unspecified format"}[fmt["kind"]]
    fmt_txt_cn = {"short": "短局制", "mid": "中局制",
                  "long": "长局制", "unknown": "局制未定"}[fmt["kind"]]

    def line(p, lang):
        m = {x["k"]: x for x in p["metrics"]}
        k = p["key"]
        if lang == "en":
            if k == "h2h" and m.get("h2hTotal", {}).get("a"):
                return "head-to-head record (%d-%d)" % (m["h2hWins"]["a"], m["h2hWins"]["b"])
            if k == "career":
                return "career honours (triple crown %s-%s)" % (m["tripleCrown"]["a"], m["tripleCrown"]["b"])
            if k == "scoring":
                return "scoring power (century rate %.1f%% vs %.1f%%)" % (
                    _f(m["rate100"]["a"]), _f(m["rate100"]["b"]))
            if k == "dominance":
                return "frame dominance (avg margin %.1f vs %.1f)" % (
                    _f(m["avgMargin"]["a"]), _f(m["avgMargin"]["b"]))
            if k == "season":
                return "current-season form (win rate %s%% vs %s%%)" % (
                    m["seasonWinRate"]["a"], m["seasonWinRate"]["b"])
            if k == "form":
                return "recent form (%s-%s vs %s-%s)" % (
                    m["formWin"]["a"], m["formLoss"]["a"], m["formWin"]["b"], m["formLoss"]["b"])
            return k
        if k == "h2h" and m.get("h2hTotal", {}).get("a"):
            return "交手记录 %d-%d" % (m["h2hWins"]["a"], m["h2hWins"]["b"])
        if k == "career":
            return "生涯荣誉（三大赛 %s-%s）" % (m["tripleCrown"]["a"], m["tripleCrown"]["b"])
        if k == "scoring":
            return "得分能力（破百率 %.1f%% vs %.1f%%）" % (
                _f(m["rate100"]["a"]), _f(m["rate100"]["b"]))
        if k == "dominance":
            return "压制力（场均净胜局 %.1f vs %.1f）" % (
                _f(m["avgMargin"]["a"]), _f(m["avgMargin"]["b"]))
        if k == "season":
            return "当赛季状态（胜率 %s%% vs %s%%）" % (
                m["seasonWinRate"]["a"], m["seasonWinRate"]["b"])
        if k == "form":
            return "近期状态（%s胜%s负 vs %s胜%s负）" % (
                m["formWin"]["a"], m["formLoss"]["a"], m["formWin"]["b"], m["formLoss"]["b"])
        return k

    ev_en = ev_cn = ""
    if ev.get("matched"):
        if ev["headToHead"]["total"]:
            ev_en = (" In this event they have met %d time(s) (%d-%d)."
                     % (ev["headToHead"]["total"], ev["headToHead"]["winsA"], ev["headToHead"]["winsB"]))
            ev_cn = "本届赛事两人交手 %d 次（%d-%d）。" % (
                ev["headToHead"]["total"], ev["headToHead"]["winsA"], ev["headToHead"]["winsB"])
        else:
            ev_en = " They have not met in this event before."
            ev_cn = "两人在该赛事此前没有交手记录。"
    else:
        ev_en = " (Event context not matched in the local database, so no event-specific data is used.)"
        ev_cn = "（赛事背景未在本地赛事库中匹配到，因此本次预测不含赛事专项数据。）"

    zh = ("本次预测基于 %s。综合六维度加权，%s 胜率 %.1f%%（对手 %.1f%%）。"
          "最关键的三项依据是：%s。%s"
          % (fmt_txt_cn, win_cn, conf, 100 - conf,
             "、".join(line(p, "zh") for p in top) or "双方数据接近", ev_cn))
    en = ("Prediction based on %s. Weighting six dimensions, %s wins with %.1f%% probability (opponent %.1f%%). "
          "Top three drivers: %s.%s"
          % (fmt_txt_en, win_en, conf, 100 - conf,
             ", ".join(line(p, "en") for p in top) or "evenly matched", ev_en))
    return {"zh": zh, "en": en}


def _basis(ev, h2h, fsa, fsb):
    b = [
        {"k": "srcMatches", "v": 211041},
        {"k": "srcPlayer"},
        {"k": "srcCareer"},
    ]
    if ev.get("matched"):
        b.append({"k": "srcEvent", "v": ev.get("name")})
    if h2h.get("total"):
        b.append({"k": "srcH2h", "v": h2h["total"]})
    if (fsa or {}).get("sample") or (fsb or {}).get("sample"):
        b.append({"k": "srcFrames", "v": (fsa or {}).get("sample", 0) + (fsb or {}).get("sample", 0)})
    return b
