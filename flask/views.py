"""Flask 路由：AI 中台接口 + 数据导入接口。"""
from flask import Blueprint, request, jsonify
from ai_client import predict, summarize
from pipelines import clean_players_csv, normalize_prize, upsert_players
from db import query
import os
import re
import math
import json
import ssl
import time
import datetime
import urllib.request

ai_bp = Blueprint("ai", __name__)
data_bp = Blueprint("data", __name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


@ai_bp.post("/ai/predict")
def ai_predict():
    body = request.get_json(silent=True) or {}
    a = body.get("player_a")
    b = body.get("player_b")
    if not a or not b:
        return jsonify({"error": "player_a 与 player_b 必填"}), 400
    return jsonify(predict(a, b, body.get("event_context", "")))


# ---------------------------------------------------------------------------
# 当赛季赛程（WST 官方 tournaments API，服务端拉取 + 10 分钟缓存）
#   - /ai/upcoming-events : 整赛季「未打完」的赛事列表（含进行中 + 未来）
#   - /ai/event-draw      : 指定赛事的签表（对阵列表），供「点对阵直接预测」
# ---------------------------------------------------------------------------
_TOUR_CACHE = {"ts": 0, "data": None}
_DRAW_CACHE = {}          # tid -> {"ts", "data"}
_TOUR_TTL = 600
_API = "https://tournaments.snooker.web.gc.wstservices.co.uk/v2"
_UA = {"User-Agent": "Mozilla/5.0"}


def _get_json(url):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(url, headers=_UA)
    return json.loads(urllib.request.urlopen(req, timeout=30, context=ctx).read())


def _season_now():
    n = datetime.datetime.now()
    return n.year if n.month >= 6 else n.year - 1


def _tournament_row(x):
    a = x.get("attributes") or {}
    mc = a.get("matchCount") or 0
    name = a.get("name")
    return {
        "id": x.get("id"),
        "name": name,
        "eventId": _match_local_event(name),
        "startDate": a.get("startDate"),
        "endDate": a.get("endDate"),
        "city": a.get("city"),
        "country": a.get("country"),
        "venue": a.get("venue"),
        "prizeFund": a.get("prizeFund"),
        "ticketingLink": a.get("ticketingLink"),
        "informationPage": a.get("informationPage"),
        "scheduleArticleURL": a.get("scheduleArticleURL"),
        "matchCount": mc,
        "drawContentType": a.get("drawContentType"),
        # 有签表：官方给了对阵内容类型，或已排出对阵场次
        "hasDraw": bool(a.get("drawContentType")) or mc > 0,
    }


def _match_local_event(name):
    """把 WST 官方赛事名解析到本地 event 表的 event_id（供前端跳转赛事历届页）。对不上返回 None。"""
    if not name:
        return None
    try:
        from predict_engine import resolve_event
        ev = resolve_event(name)
        return ev["event_id"] if ev else None
    except Exception:
        return None


def _fetch_upcoming_events():
    """整赛季尚未结束的赛事（endDate >= 今天），按开赛日升序。"""
    now = time.time()
    if _TOUR_CACHE["data"] is not None and now - _TOUR_CACHE["ts"] < _TOUR_TTL:
        return _TOUR_CACHE["data"]
    url = f"{_API}/?season={_season_now()}"
    d = _get_json(url)
    today = datetime.date.today().isoformat()
    items = []
    for x in (d.get("data") or []):
        row = _tournament_row(x)
        end = row.get("endDate") or row.get("startDate") or ""
        if not row.get("startDate") or end < today:
            continue
        items.append(row)
    items.sort(key=lambda i: i["startDate"])
    _TOUR_CACHE.update(data=items, ts=now)
    return items


@ai_bp.get("/ai/upcoming-events")
def ai_upcoming_events():
    try:
        return jsonify({"events": _fetch_upcoming_events()})
    except Exception as e:
        return jsonify({"events": [], "error": str(e)})


# --- 签表解析 -------------------------------------------------------------
_round_cache = {}


def _round_weight(rd):
    """轮次排序权重：越小越早。Round N → N；Last N → 10-log2(N)；Final → 10。"""
    s = (rd or "").strip().lower()
    if not s:
        return 50.0
    if s == "final" or s.endswith(" final"):
        return 10.0
    if "semi" in s:
        return 9.0
    if "quarter" in s:
        return 8.0
    m = re.search(r"last\s+(\d+)", s)
    if m:
        return 10.0 - math.log2(int(m.group(1)))
    m = re.search(r"round\s+(\d+)", s)
    if m:
        return float(m.group(1))
    if "group" in s:
        return 1.5
    return 50.0


def _wst_uuid_index():
    if _round_cache.get("idx_ts", 0) > time.time() - 3600:
        return _round_cache["idx"]
    try:
        rows = query("SELECT player_id, name_cn, wst_uuid FROM player "
                     "WHERE wst_uuid IS NOT NULL AND wst_uuid<>''")
    except Exception:
        rows = []
    idx = {r["wst_uuid"]: {"player_id": r["player_id"], "name_cn": r.get("name_cn")}
           for r in rows}
    _round_cache["idx"] = idx
    _round_cache["idx_ts"] = time.time()
    return idx


def _pname(p):
    if not p:
        return ""
    fn = p.get("customFirstName") or p.get("firstName") or ""
    sn = p.get("customSurname") or p.get("surname") or ""
    return (fn + " " + sn).strip()


def _local_player(name):
    """按 en/cn 精确名匹配本地球员（供中文名 + 跳转球员页 / 交手记录）。"""
    if not name:
        return None
    try:
        rows = query("SELECT player_id, name_cn FROM player "
                     "WHERE name_en=%s OR name_cn=%s LIMIT 1", (name, name))
        return rows[0] if rows else None
    except Exception:
        return None


def _side(p, fallback_name, idx):
    name = _pname(p) or (fallback_name or "")
    uuid = (p or {}).get("playerID")
    rec = idx.get(uuid) if uuid else None
    if not rec:
        rec = _local_player(name)
    return {
        "name": name,
        "nameCn": (rec or {}).get("name_cn"),
        "playerId": (rec or {}).get("player_id"),
        "country": (p or {}).get("countryCode") or (p or {}).get("country"),
        "countryName": (p or {}).get("country"),
    }


def _fetch_draw(tid):
    now = time.time()
    c = _DRAW_CACHE.get(tid)
    if c and now - c["ts"] < _TOUR_TTL:
        return c["data"]
    d = _get_json(f"{_API}/{tid}")
    a = (d.get("data") or {}).get("attributes") or {}
    idx = _wst_uuid_index()
    matches = []
    for m in (a.get("matches") or []):
        nm = m.get("name") or ""
        parts = [s.strip() for s in re.split(r"\s+vs\s+", nm, flags=re.I)]
        home = _side(m.get("homePlayer"), parts[0] if parts else "", idx)
        away = _side(m.get("awayPlayer"), parts[1] if len(parts) > 1 else "", idx)
        matches.append({
            "matchId": m.get("matchID"),
            "round": m.get("round"),
            "startDateTime": m.get("startDateTime"),
            "status": m.get("status"),
            "frames": m.get("numberOfFrames"),
            "homeScore": m.get("homePlayerScore"),
            "awayScore": m.get("awayPlayerScore"),
            "home": home,
            "away": away,
            "allocated": bool(m.get("playersAllocated", True)) and bool(home["name"]) and bool(away["name"]),
        })
    matches.sort(key=lambda x: (_round_weight(x["round"]), x["startDateTime"] or ""))
    data = {
        "id": tid,
        "name": a.get("name"),
        "city": a.get("city"),
        "country": a.get("country"),
        "venue": a.get("venue"),
        "startDate": a.get("startDate"),
        "endDate": a.get("endDate"),
        "ticketingLink": a.get("ticketingLink"),
        "informationPage": a.get("informationPage"),
        "scheduleArticleURL": a.get("scheduleArticleURL"),
        "matches": matches,
    }
    _DRAW_CACHE[tid] = {"ts": now, "data": data}
    return data


@ai_bp.get("/ai/event-draw")
def ai_event_draw():
    tid = request.args.get("id")
    if not tid:
        return jsonify({"matches": [], "error": "id required"}), 400
    try:
        return jsonify(_fetch_draw(tid))
    except Exception as e:
        return jsonify({"id": tid, "matches": [], "error": str(e)})


@ai_bp.post("/ai/summarize")
def ai_summarize():
    body = request.get_json(silent=True) or {}
    s, t = summarize(body.get("title", ""), body.get("content", ""))
    return jsonify({"summary": s, "tags": t})


@data_bp.post("/data/import")
def data_import():
    csv_path = request.get_json(silent=True)
    csv_path = (csv_path or {}).get("csv_path") or os.path.join(BASE_DIR, "data", "sample_players.csv")
    if not os.path.exists(csv_path):
        return jsonify({"error": f"未找到 {csv_path}"}), 400
    df = clean_players_csv(csv_path)
    count = upsert_players(df)
    return jsonify({"imported": count, "columns": list(df.columns)})


@data_bp.get("/data/health")
def data_health():
    return jsonify({"status": "ok", "module": "flask-data-ai"})


@data_bp.get("/data/normalize-prize")
def demo_prize():
    prize = float(request.args.get("prize", 0))
    cur = request.args.get("currency", "GBP")
    raw, gbp = normalize_prize(prize, cur)
    return jsonify({"raw": raw, "currency": cur, "gbp": gbp})
