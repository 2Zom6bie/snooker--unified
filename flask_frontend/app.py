"""统一项目的前端服务：托管用户原有漂亮单页(index.html) + 实现其 9 个 API。

设计：各取优点
  - 前端：用户原 db-wst-snooker 的 index.html（好看、单页、图表齐全）—— 已复制到 templates/，原文件不动
  - 数据：统一 MySQL（snooker），含 21 万对阵、7321 条排名史、80 季世界第一、历届冠军(career_event)
  - 后端：本 Flask 仅做“把原前端接口接到 MySQL”的薄适配，不重复造轮子

运行（WSL 内，Windows 连不上 WSL MySQL）：
  ~/venv_snooker/bin/python flask_frontend/app.py
默认 127.0.0.1:5001（避开 Spring 8080 / 原 Flask 5000 / Vue 5173）
"""
import os
import re
import sys

from flask import Flask, jsonify, request, send_from_directory

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "crawler"))
try:
    from db_conf import DB
except Exception:
    DB = dict(host="127.0.0.1", port=3306, user="snooker",
              password="YourDbPassword", database="snooker", charset="utf8mb4")

import pymysql

app = Flask(__name__, template_folder="templates")
TMPL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")


def conn():
    return pymysql.connect(**DB, cursorclass=pymysql.cursors.Cursor)


def name_to_pid(cur, name):
    """按 name_en / name_cn（不区分大小写）解析 player_id。"""
    if not name:
        return None
    n = name.strip()
    cur.execute("SELECT player_id FROM player WHERE name_en=%s OR name_cn=%s", (n, n))
    r = cur.fetchone()
    if r:
        return r[0]
    cur.execute("SELECT player_id FROM player WHERE LOWER(name_en)=%s OR LOWER(name_cn)=%s",
                (n.lower(), n.lower()))
    r = cur.fetchone()
    return r[0] if r else None


@app.route("/")
def index():
    return send_from_directory(TMPL, "index.html")


@app.route("/api/seasons")
def api_seasons():
    c = conn(); cur = c.cursor()
    cur.execute("SELECT DISTINCT season FROM ranking_record ORDER BY season")
    rows = [r[0] for r in cur.fetchall()]
    c.close()
    return jsonify(rows)


@app.route("/api/players")
def api_players():
    c = conn(); cur = c.cursor()
    # 只返回在对阵里出现过的球员，保证 H2H / 预测可查
    cur.execute("""SELECT DISTINCT p.name_en FROM player p
                   WHERE p.player_id IN (SELECT player1_id FROM matches)
                      OR p.player_id IN (SELECT player2_id FROM matches)
                   ORDER BY p.name_en""")
    rows = [r[0] for r in cur.fetchall() if r[0]]
    c.close()
    return jsonify(rows)


@app.route("/api/rankings")
def api_rankings():
    season = request.args.get("season", "")
    if not season:
        return jsonify({"error": "Missing season"}), 400
    c = conn(); cur = c.cursor()
    cur.execute("""SELECT rr.rank_pos, p.name_en, p.name_cn, p.nationality
                   FROM ranking_record rr JOIN player p ON p.player_id=rr.player_id
                   WHERE rr.season=%s ORDER BY rr.rank_pos""", (season,))
    data = [{"rank": r[0], "points": 0, "name_en": r[1],
             "name_cn": r[2] or "", "nationality": r[3] or "", "photo_url": ""}
            for r in cur.fetchall()]
    c.close()
    return jsonify({"data": data, "total": len(data)})


@app.route("/api/player/ranking-history")
def api_ranking_history():
    name = request.args.get("name")
    since = request.args.get("since", "1976")
    if not name:
        return jsonify({"error": "Missing name"}), 400
    c = conn(); cur = c.cursor()
    pid = name_to_pid(cur, name)
    if not pid:
        c.close(); return jsonify({"data": []})
    cur.execute("""SELECT season, rank_pos FROM ranking_record
                   WHERE player_id=%s AND season>=%s ORDER BY season""", (pid, since))
    data = [{"season": r[0], "rank": r[1]} for r in cur.fetchall()]
    c.close()
    return jsonify({"data": data})


@app.route("/api/tournaments")
def api_tournaments():
    season = request.args.get("season")
    c = conn(); cur = c.cursor()
    if season:
        cur.execute("""SELECT ce.title, ce.type, ce.year, p.name_en, ed.prize_fund
                       FROM career_event ce JOIN player p ON p.player_id=ce.player_id
                       LEFT JOIN event e ON e.name=ce.title
                       LEFT JOIN edition ed ON ed.event_id=e.event_id AND ed.year=ce.year
                       WHERE ce.year=%s ORDER BY ce.year DESC""", (int(season),))
    else:
        cur.execute("""SELECT ce.title, ce.type, ce.year, p.name_en, ed.prize_fund
                       FROM career_event ce JOIN player p ON p.player_id=ce.player_id
                       LEFT JOIN event e ON e.name=ce.title
                       LEFT JOIN edition ed ON ed.event_id=e.event_id AND ed.year=ce.year
                       ORDER BY ce.year DESC""")
    data = [{"name": r[0], "type": r[1] or "", "winner": r[3] or "",
             "season": r[2], "prize_fund": (str(r[4]) if r[4] is not None else "")}
            for r in cur.fetchall()]
    c.close()
    return jsonify({"data": data})


@app.route("/api/world-number-ones")
def api_world_number_ones():
    c = conn(); cur = c.cursor()
    cur.execute("""SELECT rr.season, p.name_en, p.name_cn FROM ranking_record rr
                   JOIN player p ON p.player_id=rr.player_id
                   WHERE rr.rank_pos=1 ORDER BY rr.season""")
    data = [{"season": r[0], "player": r[2] or r[1], "method": ""} for r in cur.fetchall()]
    c.close()
    return jsonify({"data": data})


@app.route("/api/majors")
def api_majors():
    c = conn(); cur = c.cursor()
    cur.execute("""SELECT ce.title, ce.year, p.name_en, p.name_cn FROM career_event ce
                   JOIN player p ON p.player_id=ce.player_id ORDER BY ce.year DESC""")
    rows = cur.fetchall()
    c.close()
    filtered = []
    for title, year, ne, nc in rows:
        if title.endswith(" Masters"):
            if re.match(r"^\d{4} Masters$", title):
                filtered.append((title, year, nc or ne))
        else:
            filtered.append((title, year, nc or ne))
    # 仅保留三大赛
    out = [{"name": t, "season": y, "winner": w} for t, y, w in filtered
           if (t.endswith("World Championship") or t.endswith("UK Championship")
               or re.match(r"^\d{4} Masters$", t))]
    return jsonify({"data": out})


@app.route("/api/h2h-history")
def api_h2h_history():
    a = request.args.get("playerA")
    b = request.args.get("playerB")
    since = request.args.get("since", "1992")
    if not a or not b:
        return jsonify({"error": "Missing player names"}), 400
    c = conn(); cur = c.cursor()
    pa, pb = name_to_pid(cur, a), name_to_pid(cur, b)
    if not pa or not pb:
        c.close(); return jsonify({"data": [], "total": 0})
    cur.execute("""SELECT ed.year, m.round, m.score, p1.name_en, p2.name_en
                   FROM matches m JOIN edition ed ON ed.edition_id=m.edition_id
                   JOIN player p1 ON p1.player_id=m.player1_id
                   JOIN player p2 ON p2.player_id=m.player2_id
                   WHERE ((m.player1_id=%s AND m.player2_id=%s) OR (m.player1_id=%s AND m.player2_id=%s))
                     AND ed.year>=%s ORDER BY ed.year""",
                (pa, pb, pb, pa, since))
    data = [{"season": r[0], "stage": r[1] or "", "scores": r[2] or "",
             "player1": r[3], "player2": r[4]} for r in cur.fetchall()]
    c.close()
    return jsonify({"data": data, "total": len(data)})


@app.route("/api/predict")
def api_predict():
    a = request.args.get("playerA")
    b = request.args.get("playerB")
    if not a or not b:
        return jsonify({"error": "Missing player names"}), 400
    c = conn(); cur = c.cursor()
    pa, pb = name_to_pid(cur, a), name_to_pid(cur, b)
    if not pa or not pb:
        c.close(); return jsonify({"error": "player not found"}), 404

    # 1) H2H（1992 后）
    cur.execute("""SELECT m.winner_id, m.score FROM matches m JOIN edition ed ON ed.edition_id=m.edition_id
                   WHERE ((m.player1_id=%s AND m.player2_id=%s) OR (m.player1_id=%s AND m.player2_id=%s))
                     AND ed.year>=1992""", (pa, pb, pb, pa))
    h2h = cur.fetchall()
    total = len(h2h)
    wins_a = sum(1 for w, _ in h2h if w == pa)
    h2h_rate = wins_a / total if total else 0.5

    # 2) 排名（最新赛季）
    def latest_rank(pid):
        cur.execute("SELECT rank_pos FROM ranking_record WHERE player_id=%s ORDER BY season DESC LIMIT 1", (pid,))
        r = cur.fetchone()
        return r[0] if r else 100
    ra, rb = latest_rank(pa), latest_rank(pb)
    rs_a, rs_b = 1 / (ra + 1), 1 / (rb + 1)
    rank_factor = rs_a / (rs_a + rs_b) if (rs_a + rs_b) else 0.5

    # 3) 近期状态（各取最近 5 场）
    def recent_rate(pid):
        cur.execute("""SELECT m.winner_id FROM matches m
                       WHERE m.player1_id=%s OR m.player2_id=%s ORDER BY m.match_id DESC LIMIT 5""", (pid, pid))
        rec = cur.fetchall()
        if not rec:
            return 0.5
        return sum(1 for (w,) in rec if w == pid) / len(rec)
    rr_a, rr_b = recent_rate(pa), recent_rate(pb)

    # 4) 综合（H2H 0.5 / 排名 0.3 / 近期 0.2）
    score_a = h2h_rate * 0.5 + rank_factor * 0.3 + rr_a * 0.2
    wa = round(score_a * 100, 2)
    wb = round((1 - score_a) * 100, 2)
    c.close()
    return jsonify({
        "playerA": a, "playerB": b,
        "winRateA": wa, "winRateB": wb,
        "totalMatches": total, "h2hWinsA": wins_a, "h2hWinsB": total - wins_a,
        "rankA": ra, "rankB": rb,
        "recentWinRateA": round(rr_a * 100, 2), "recentWinRateB": round(rr_b * 100, 2),
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(host="127.0.0.1", port=port, debug=False)
