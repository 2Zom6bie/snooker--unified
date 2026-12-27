# -*- coding: utf-8 -*-
"""
数据更新服务（爬虫编排 + 每日自动更新）

职责：
  1. 把现有的「增量爬虫」包装成可被网站调用的 HTTP 接口：
       - 新闻：wst_news.py（抓 WST 官网）→ wst_news_load.py（写 news 表）
       - 比赛：recent_seasons.py（抓 CueTracker 赛季）→ recent_load.py（写 event/edition/matches）
       - 赛事：wst_tournaments.py（WST 官方 tournaments API 补缺失届次，绝不新建重复 event）
       - 球员：wst_players.py（WST 官方 players/rankings API 写球员生平+生涯大事记+实时排名）
  2. 提供手动刷新接口，让前端「点一下就更新」。
  3. 内置每日定时任务（默认 06:30），后端运行期间自动拉取最新新闻、比赛、赛事与球员排名。

运行（WSL 内，依赖 venv_snooker：flask / pymysql / requests / bs4）：
  ~/venv_snooker/bin/python updater/app.py
默认 127.0.0.1:5002（不与 Spring 8080 / Flask 5000 / 5001 / Vue 5173 冲突）。

前端对接：Vue 经 Vite 代理 /crawl -> http://localhost:5002（见 vue/vite.config.js）。
"""
import os
import sys
import json
import time
import datetime
import subprocess
import threading

from flask import Flask, jsonify, request, Response

# 该服务进程本身在 venv 内启动，子进程直接复用同一个 python 即可（已含 pymysql/requests/bs4）
PY = sys.executable

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CRAWLER = os.path.join(ROOT, "crawler")
os.makedirs(CRAWLER, exist_ok=True)

app = Flask(__name__)

# 手动 CORS：即使不经过 Vite 代理、浏览器直连 5002 也能用
@app.after_request
def cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization"
    return resp

# ---------------------------------------------------------------------------
# 状态机（线程安全）
# ---------------------------------------------------------------------------
LOCK = threading.Lock()
STATE = {
    "running": False,
    "current": None,          # "news" | "matches" | "tournaments" | "players" | "all"
    "last_news": None,
    "last_matches": None,
    "last_tournaments": None,
    "last_players": None,
    "last_all": None,
    "news_count": None,
    "match_count": None,
    "message": "就绪",
    "error": "",
    "log": [],                # 最近若干行日志
}

def now_iso():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def log_line(s):
    with LOCK:
        STATE["log"].append(f"[{now_iso()}] {s}")
        if len(STATE["log"]) > 300:
            STATE["log"] = STATE["log"][-300:]

def db_counts():
    try:
        import pymysql
        sys.path.insert(0, CRAWLER)
        from db_conf import DB
        c = pymysql.connect(**DB); cur = c.cursor()
        cur.execute("SELECT COUNT(*) FROM news")
        n = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM matches")
        m = cur.fetchone()[0]
        c.close()
        with LOCK:
            STATE["news_count"] = n
            STATE["match_count"] = m
    except Exception as e:
        log_line(f"统计失败: {e}")

def run_cmd(args, label):
    """在 crawler 目录运行子脚本，捕获输出写入日志。"""
    log_line(f">> {label}")
    log_line("   $ " + " ".join(args))
    try:
        p = subprocess.run(args, cwd=CRAWLER, capture_output=True, text=True,
                           timeout=1800)
        out = (p.stdout or "") + (p.stderr or "")
        for ln in out.splitlines():
            if ln.strip():
                log_line("   " + ln[:400])
        if p.returncode != 0:
            log_line(f"   ! 退出码 {p.returncode}")
            return False
        return True
    except subprocess.TimeoutExpired:
        log_line("   ! 超时（>30min）")
        return False
    except Exception as e:
        log_line(f"   ! 异常 {type(e).__name__}: {e}")
        return False

# ---------------------------------------------------------------------------
# 具体任务
# ---------------------------------------------------------------------------
def _do_news():
    ok1 = run_cmd([PY, "wst_news.py"], "抓取 WST 新闻（列表 + 正文）")
    ok2 = run_cmd([PY, "wst_news_load.py", "--load"], "写入 news 表（增量 upsert）")
    # 新抓到的英文标题自动机翻成中文（仅处理 title_cn 为空的条目，有缓存/断点续跑）
    run_cmd([PY, "translate_news.py", "--limit", "80"], "翻译新增新闻标题为中文")
    with LOCK:
        STATE["last_news"] = now_iso()
        STATE["message"] = ("新闻更新完成" if (ok1 and ok2) else "新闻更新部分失败")
    return ok1 and ok2

def _do_matches(refetch=False, seasons=None):
    # 官方 WST tournaments API 是权威、可用的数据源；比赛数据（含最新场次、冠军、日期）
    # 一律从 WST 抓取。CueTracker 已被 Cloudflare 拦截（403），不再作为更新来源。
    # 注意：refetch 参数已弃用——不跑 CueTracker，避免每日定时任务卡在其 30min 超时上。
    run_cmd([PY, "wst_latest.py", "--season", str(current_season())],
            f"从 WST 官方补齐 {current_season()} 赛季最新比赛（含冠军/日期/增量场次）")
    # 排名跟随比赛一起更新（rankings-only 轻量刷新，世界排名/单赛季/破百榜等实时变化）
    _do_players(rankings_only=True)
    with LOCK:
        STATE["last_matches"] = now_iso()
        STATE["message"] = "比赛与排名数据更新完成"

def current_season():
    """WST 赛季口径：6 月起算新赛季（世锦赛春季收尾）。"""
    n = datetime.datetime.now()
    return n.year if n.month >= 6 else n.year - 1

def _do_tournaments(season=None):
    """从 WST 官方 tournaments API 补齐赛季赛事/届次/签表（只补缺失届次，绝不新建重复 event）。
    用于兜住 CueTracker 尚未更新的最新赛事（如 Shenzhen Open 正赛）。"""
    season = season or current_season()
    # 统一走增强版 wst_latest.py：补届次 + 冠军 + 赛事日期 + JSON 签表
    run_cmd([PY, "wst_latest.py", "--season", str(season)],
            f"从 WST 官方补全 {season}-{str(season + 1)[2:]} 赛季赛事（含冠军/日期）")
    with LOCK:
        STATE["last_tournaments"] = now_iso()

def _do_players(rankings_only=False):
    """从 WST 官方 players / rankings API 更新「球员官方资料 + 实时世界排名」。
    rankings_only=True 时只刷排名（轻量，适合每日定时）；False 时连生平/大事记一起重抓。"""
    args = [PY, "wst_players.py"]
    if rankings_only:
        args.append("--rankings-only")
    run_cmd(args, "从 WST 官方更新球员资料与排名"
                  + ("（仅排名）" if rankings_only else "（资料+排名）"))
    with LOCK:
        STATE["last_players"] = now_iso()
        STATE["message"] = "球员资料/排名更新完成"

def _refresh(refetch_matches=False, seasons="2025-2026,2026-2027"):
    with LOCK:
        if STATE["running"]:
            return False
        STATE["running"] = True
        STATE["current"] = "all"
        STATE["message"] = "开始更新：新闻 + 比赛"
        STATE["error"] = ""
    try:
        _do_news()
        _do_matches(refetch=refetch_matches, seasons=seasons)
        _do_tournaments()
        _do_players(rankings_only=True)
        with LOCK:
            STATE["last_all"] = now_iso()
            STATE["message"] = "全部更新完成"
        db_counts()
    except Exception as e:
        with LOCK:
            STATE["error"] = f"{type(e).__name__}: {e}"
            STATE["message"] = "更新出错"
        log_line(f"!! 更新异常: {e}")
    finally:
        with LOCK:
            STATE["running"] = False
            STATE["current"] = None
    return True

def _news_only():
    with LOCK:
        if STATE["running"]:
            return False
        STATE["running"] = True
        STATE["current"] = "news"
        STATE["message"] = "开始更新新闻"
        STATE["error"] = ""
    try:
        _do_news()
        with LOCK:
            STATE["last_all"] = now_iso()
        db_counts()
    except Exception as e:
        with LOCK:
            STATE["error"] = f"{type(e).__name__}: {e}"
        log_line(f"!! 新闻更新异常: {e}")
    finally:
        with LOCK:
            STATE["running"] = False
            STATE["current"] = None
    return True

def _matches_only(refetch=False, seasons="2025-2026,2026-2027"):
    with LOCK:
        if STATE["running"]:
            return False
        STATE["running"] = True
        STATE["current"] = "matches"
        STATE["message"] = "开始更新比赛"
        STATE["error"] = ""
    try:
        _do_matches(refetch=refetch, seasons=seasons)
        with LOCK:
            STATE["last_all"] = now_iso()
        db_counts()
    except Exception as e:
        with LOCK:
            STATE["error"] = f"{type(e).__name__}: {e}"
        log_line(f"!! 比赛更新异常: {e}")
    finally:
        with LOCK:
            STATE["running"] = False
            STATE["current"] = None
    return True

def _tournaments_only(season=None):
    with LOCK:
        if STATE["running"]:
            return False
        STATE["running"] = True
        STATE["current"] = "tournaments"
        STATE["message"] = "开始从 WST 官方补全赛事"
        STATE["error"] = ""
    try:
        _do_tournaments(season)
        with LOCK:
            STATE["last_all"] = now_iso()
        db_counts()
    except Exception as e:
        with LOCK:
            STATE["error"] = f"{type(e).__name__}: {e}"
        log_line(f"!! 赛事更新异常: {e}")
    finally:
        with LOCK:
            STATE["running"] = False
            STATE["current"] = None
    return True

def _players_only(rankings_only=False):
    with LOCK:
        if STATE["running"]:
            return False
        STATE["running"] = True
        STATE["current"] = "players"
        STATE["message"] = "开始更新球员资料/排名"
        STATE["error"] = ""
    try:
        _do_players(rankings_only=rankings_only)
        with LOCK:
            STATE["last_all"] = now_iso()
        db_counts()
    except Exception as e:
        with LOCK:
            STATE["error"] = f"{type(e).__name__}: {e}"
        log_line(f"!! 球员更新异常: {e}")
    finally:
        with LOCK:
            STATE["running"] = False
            STATE["current"] = None
    return True

# ---------------------------------------------------------------------------
# 每日定时任务（后端运行期间生效）
# ---------------------------------------------------------------------------
DAILY_HOUR = int(os.environ.get("CRAWL_HOUR", "6"))
DAILY_MINUTE = int(os.environ.get("CRAWL_MINUTE", "30"))
_daily_done_day = {"v": None}

def daily_loop():
    """每分钟检查一次，到设定时刻触发一次「全量更新（含重新抓取数据源）」。"""
    while True:
        try:
            now = datetime.datetime.now()
            today = now.strftime("%Y-%m-%d")
            if (now.hour == DAILY_HOUR and now.minute == DAILY_MINUTE
                    and _daily_done_day["v"] != today):
                _daily_done_day["v"] = today
                log_line(f"== 每日定时更新触发（{today} {DAILY_HOUR:02d}:{DAILY_MINUTE:02d}）==")
                threading.Thread(
                    target=_refresh,
                    kwargs={"refetch_matches": False,
                            "seasons": "2025-2026,2026-2027"},
                    daemon=True,
                ).start()
        except Exception as e:
            log_line(f"每日任务异常: {e}")
        time.sleep(60)

# ---------------------------------------------------------------------------
# HTTP 接口
# ---------------------------------------------------------------------------
@app.route("/health")
def health():
    return jsonify({"ok": True, "ts": now_iso()})

@app.route("/api/crawl/status")
def status():
    with LOCK:
        return jsonify(dict(STATE))

@app.route("/api/crawl/log")
def log_view():
    with LOCK:
        return jsonify({"log": STATE["log"][-100:]})

def _json_body():
    try:
        return request.get_json(silent=True) or {}
    except Exception:
        return {}

def _start(task_fn, **kwargs):
    """在后台线程启动任务，立即返回（避免阻塞 HTTP 请求）。"""
    with LOCK:
        if STATE["running"]:
            return False
    threading.Thread(target=task_fn, kwargs=kwargs, daemon=True).start()
    return True

@app.route("/api/crawl/refresh", methods=["POST", "OPTIONS"])
def refresh():
    if request.method == "OPTIONS":
        return ("", 204)
    body = _json_body()
    refetch = request.args.get("refetch") == "1" or bool(body.get("refetch"))
    seasons = request.args.get("seasons") or body.get("seasons") or "2025-2026,2026-2027"
    started = _start(_refresh, refetch_matches=refetch, seasons=seasons)
    with LOCK:
        return jsonify({"started": started, "running": STATE["running"],
                        "message": STATE["message"]})

@app.route("/api/crawl/news", methods=["POST", "OPTIONS"])
def news():
    if request.method == "OPTIONS":
        return ("", 204)
    started = _start(_news_only)
    with LOCK:
        return jsonify({"started": started, "running": STATE["running"],
                        "message": STATE["message"]})

@app.route("/api/crawl/matches", methods=["POST", "OPTIONS"])
def matches():
    if request.method == "OPTIONS":
        return ("", 204)
    refetch = request.args.get("refetch") == "1"
    started = _start(_matches_only, refetch=refetch)
    with LOCK:
        return jsonify({"started": started, "running": STATE["running"],
                        "message": STATE["message"]})

@app.route("/api/crawl/tournaments", methods=["POST", "OPTIONS"])
def tournaments():
    """从 WST 官方 tournaments API 补全赛季赛事（默认当前赛季）。"""
    if request.method == "OPTIONS":
        return ("", 204)
    season = request.args.get("season") or _json_body().get("season")
    season = int(season) if season else None
    started = _start(_tournaments_only, season=season)
    with LOCK:
        return jsonify({"started": started, "running": STATE["running"],
                        "message": STATE["message"]})

@app.route("/api/crawl/players", methods=["POST", "OPTIONS"])
def players():
    """从 WST 官方更新球员资料/排名。?full=1 时连生平/大事记一起重抓，否则仅刷实时排名（轻量）。"""
    if request.method == "OPTIONS":
        return ("", 204)
    full = request.args.get("full") == "1"
    started = _start(_players_only, rankings_only=not full)
    with LOCK:
        return jsonify({"started": started, "running": STATE["running"],
                        "message": STATE["message"]})

if __name__ == "__main__":
    db_counts()
    threading.Thread(target=daily_loop, daemon=True).start()
    log_line(f"数据更新服务已启动，每日 {DAILY_HOUR:02d}:{DAILY_MINUTE:02d} 自动更新")
    # 启动时自动异步抓一次最新比赛（不阻塞服务启动），确保每次运行项目都能拿到最新数据
    threading.Thread(target=_matches_only, kwargs={"refetch": False}, daemon=True).start()
    log_line("启动时自动抓取最新比赛（异步，后台执行）")
    port = int(os.environ.get("PORT", 5002))
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
