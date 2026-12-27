# -*- coding: utf-8 -*-
"""
从 CueTracker 抓取赛事逐局比分（frame_scores），回填本地 matches + match_frame 表。

原理：
- CueTracker 赛事页 https://cuetracker.net/tournaments/{slug}/{year}/{id} 里，
  每场比赛是 <div class="match row" data-match-id="...">，含 frame_scores
  （格式 `40-68(56); 79(54)-11`）。决赛与半决赛结构相同，均在此列表中。
- 决赛等后期轮次在赛事页里正常存在，之前"决赛缺逐局"是本地入库任务中途被中断、
  且脚本只在最后 commit 一次导致整体回滚所致，并非数据源缺失。

流程：
1. 从 /tournaments/{year} 列表页建立 src_id -> URL 映射
2. 抓赛事页 HTML（Edge headless 绕过 Cloudflare）
3. 解析比赛，按球员对 + 日期匹配本地 matches，回填 frame_scores
4. 解析 frame_scores 写入 match_frame
5. 每处理完一个赛事即 commit，并写进度文件（支持中断续跑）

依赖：Windows 侧 Edge 浏览器（headless）。虚拟环境 ~/venv_snooker。
"""
import sys, os, re, subprocess, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_conf import DB
import pymysql

EDGE = r"/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
CT_BASE = "https://cuetracker.net"
HERE = os.path.dirname(os.path.abspath(__file__))
PROGRESS_FILE = os.path.join(HERE, "ct_frames_progress.txt")
LOG_FILE = os.path.join(HERE, "ct_frames_run.log")

ROUND_MAP = {
    "Final": "Final", "Semi-final": "SF", "Semi Finals": "SF", "Semi-finals": "SF",
    "Quarter-final": "QF", "Quarter Finals": "QF", "Quarter-finals": "QF",
    "Last 128": "R128", "Last 96": "R96", "Last 80": "R80", "Last 64": "R64",
    "Last 48": "R48", "Last 32": "R32", "Last 24": "R24", "Last 16": "R16",
    "Last 8": "QF", "Last 4": "SF", "Round 1": "R128", "Round 2": "R64",
    "Round 3": "R32", "Round 4": "R16", "Round 5": "QF", "Round 6": "SF",
    "Qualifying": "Qualifying", "Group": "Group", "Round Robin": "Group",
}


class Tee:
    """同时输出到 stdout 和日志文件。"""
    def __init__(self, path):
        self.f = open(path, "a", encoding="utf-8")
        self.stdout = sys.stdout
    def write(self, s):
        self.stdout.write(s); self.stdout.flush()
        self.f.write(s); self.f.flush()
    def flush(self):
        self.stdout.flush(); self.f.flush()


def log(*a):
    print(*a, flush=True)


def norm_round(r):
    r = (r or "").strip()
    for k, v in ROUND_MAP.items():
        if r.lower() == k.lower():
            return v
    m = re.match(r"Round\s+(\d+)", r, re.I)
    if m:
        return f"R{int(m.group(1))}"
    return r or "Unknown"


def fetch_via_edge(url, wait_ms=12000):
    cmd = [EDGE, "--headless", "--disable-gpu", "--disable-extensions",
           "--no-first-run", "--mute-audio", "--dump-dom",
           f"--virtual-time-budget={wait_ms}", url]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=90)
        html = out.stdout.decode("utf-8", "ignore")
        if "Foul And A Miss" in html or len(html) < 2000:
            return None
        return html
    except Exception as e:
        log(f"      fetch 失败 {url}: {type(e).__name__}")
        return None


def parse_tournament_page(html):
    out = []
    matches = re.split(r'<div class="match row[^"]*" data-match-id="[^"]*"', html)
    for blk in matches[1:]:
        p1 = re.search(r'player_1_name[^>]*>.*?<a[^>]*>([^<]+)</a>', blk, re.S)
        p2 = re.search(r'player_2_name[^>]*>.*?<a[^>]*>([^<]+)</a>', blk, re.S)
        s1 = re.search(r'player_1_score[^>]*>\s*<b>\s*(\d+)', blk, re.S)
        s2 = re.search(r'player_2_score[^>]*>\s*(\d+)', blk, re.S)
        rn = re.search(r'round_name[^>]*>\s*<h5[^>]*>([^<]+)</h5>', blk, re.S)
        pd = re.search(r'played_on[^>]*>\s*([\d-]+)', blk, re.S)
        fs = re.search(r'frame_scores[^>]*>\s*([^<]+?)\s*</div>', blk, re.S)
        if not (p1 and p2):
            continue
        out.append({
            "round": norm_round(rn.group(1)) if rn else None,
            "p1": p1.group(1).strip(), "p2": p2.group(1).strip(),
            "s1": int(s1.group(1)) if s1 else None,
            "s2": int(s2.group(1)) if s2 else None,
            "date": pd.group(1).strip() if pd else None,
            "frames": fs.group(1).strip() if fs else None,
        })
    return out


def parse_frame_scores(s):
    """把 '40-68(56); 79(54)-11; ...' 解析成 [{p1,p2,b1,b2}, ...]。"""
    out = []
    s = re.sub(r"[;,]", ";", s)
    for seg in re.split(r";", s):
        seg = seg.strip()
        if not seg:
            continue
        m = re.match(r"^\s*(\d+)\s*(?:\(([^)]*)\))?\s*-\s*(\d+)\s*(?:\(([^)]*)\))?\s*$", seg)
        if m:
            out.append({"p1": int(m.group(1)), "b1": m.group(2) or None,
                        "p2": int(m.group(3)), "b2": m.group(4) or None})
    return out


def build_src_url_map(years):
    url_map = {}
    for y in years:
        html = fetch_via_edge(f"{CT_BASE}/tournaments/{y}", wait_ms=12000)
        if not html:
            log(f"  ! 列表页抓取失败: {y}")
            continue
        n = 0
        for m in re.finditer(r'href="(?:https?://cuetracker\.net)?(/tournaments/[a-z0-9-]+/' + str(y) + r'/(\d+))"', html):
            url_map[m.group(2)] = CT_BASE + m.group(1)
            n += 1
        log(f"  列表页 {y}: {n} 个赛事")
    return url_map


def load_progress():
    done = set()
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    done.add(line)
    return done


def mark_progress(eid, status="ok"):
    with open(PROGRESS_FILE, "a", encoding="utf-8") as f:
        f.write(f"{eid}\t{status}\n")


def main():
    sys.stdout = Tee(LOG_FILE)
    ap = argparse.ArgumentParser()
    ap.add_argument("--editions", help="逗号分隔的 edition_id 列表（可选，默认全部 2020+ 有 ct src_id 的）")
    ap.add_argument("--years", default="2020,2021,2022,2023,2024,2025,2026")
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 个赛事（测试用）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="忽略进度文件，重跑全部")
    args = ap.parse_args()

    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    if args.editions:
        eids = [int(x) for x in args.editions.split(",")]
        ph = ",".join(["%s"] * len(eids))
        cur.execute(f"""
            SELECT es.edition_id, es.src_id, e.event_id, ev.name, e.year
            FROM edition_src es JOIN edition e ON e.edition_id=es.edition_id
            LEFT JOIN event ev ON ev.event_id=e.event_id
            WHERE es.src='ct' AND es.edition_id IN ({ph})
        """, eids)
    else:
        cur.execute("""
            SELECT es.edition_id, es.src_id, e.event_id, ev.name, e.year
            FROM edition_src es JOIN edition e ON e.edition_id=es.edition_id
            LEFT JOIN event ev ON ev.event_id=e.event_id
            WHERE es.src='ct' AND e.year>=2020
            ORDER BY e.year DESC, es.edition_id DESC
        """)
    targets = cur.fetchall()
    log(f"目标 edition 数: {len(targets)}")

    done = set() if args.force else load_progress()
    if done:
        log(f"进度文件已有 {len(done)} 条记录，将跳过")

    years = [int(x) for x in args.years.split(",")]
    log("抓取赛事列表页建立 URL 映射...")
    url_map = build_src_url_map(years)
    log(f"  建立 src_id->URL 映射 {len(url_map)} 条")

    cur.execute("SELECT player_id, name_en FROM player WHERE name_en IS NOT NULL")
    name2pid = {}
    for pid, ne in cur.fetchall():
        key = (ne or "").strip().lower()
        name2pid.setdefault(key, pid)
        parts = key.split()
        if len(parts) == 2:
            name2pid.setdefault(f"{parts[1]} {parts[0]}", pid)
    cur.execute("SELECT alias, player_id FROM player_alias")
    for al, pid in cur.fetchall():
        name2pid.setdefault((al or "").strip().lower(), pid)

    n_done = n_match = n_frame = n_no_match = n_skip = 0
    for eid, src_id, event_id, evname, year in targets:
        if args.limit and n_done >= args.limit:
            break
        if str(eid) in done:
            n_skip += 1
            continue
        url = url_map.get(str(src_id))
        if not url and evname:
            # 兜底：列表页分页截断漏掉的赛事，直接用赛事名 slug 构造 URL
            slug = re.sub(r"[^a-z0-9]+", "-", evname.lower()).strip("-")
            url = f"{CT_BASE}/tournaments/{slug}/{year}/{src_id}"
            log(f"  [兜底URL] edition={eid} {evname}({year}) -> {url}")
        if not url:
            log(f"  [跳过] edition={eid} {evname}({year}) src_id={src_id} 无 URL 映射")
            mark_progress(eid, "no_url")
            continue
        n_done += 1
        log(f"[{n_done}/{len(targets)}] edition={eid} {evname}({year}) src_id={src_id} -> {url}")
        html = fetch_via_edge(url, wait_ms=12000)
        if not html:
            log(f"    ! 抓取失败")
            continue  # 不标记进度，下次可重试
        matches = parse_tournament_page(html)
        log(f"    解析到 {len(matches)} 场比赛")
        ed_match = ed_frame = 0
        for mt in matches:
            if not mt["frames"]:
                continue
            p1id = name2pid.get((mt["p1"] or "").lower())
            p2id = name2pid.get((mt["p2"] or "").lower())
            if not p1id or not p2id:
                continue
            cur.execute("""
                SELECT match_id FROM matches WHERE edition_id=%s
                AND ((player1_id=%s AND player2_id=%s) OR (player1_id=%s AND player2_id=%s))
                ORDER BY match_id LIMIT 1
            """, (eid, p1id, p2id, p2id, p1id))
            row = cur.fetchone()
            if not row and mt["date"]:
                cur.execute("""
                    SELECT match_id FROM matches
                    WHERE ((player1_id=%s AND player2_id=%s) OR (player1_id=%s AND player2_id=%s))
                      AND match_date=%s ORDER BY match_id LIMIT 1
                """, (p1id, p2id, p2id, p1id, mt["date"]))
                row = cur.fetchone()
            if not row:
                n_no_match += 1
                continue
            mid = row[0]
            nmatch_flag = False
            if not args.dry_run:
                cur.execute("UPDATE matches SET frame_scores=%s WHERE match_id=%s", (mt["frames"], mid))
                nmatch_flag = True
            frames = parse_frame_scores(mt["frames"])
            for i, f in enumerate(frames, 1):
                if not args.dry_run:
                    cur.execute("""
                        INSERT INTO match_frame (match_id, frame_no, player1_score, player2_score, p1_breaks, p2_breaks)
                        VALUES (%s,%s,%s,%s,%s,%s)
                        ON DUPLICATE KEY UPDATE player1_score=VALUES(player1_score), player2_score=VALUES(player2_score),
                          p1_breaks=VALUES(p1_breaks), p2_breaks=VALUES(p2_breaks)
                    """, (mid, i, f["p1"], f["p2"], f["b1"], f["b2"]))
                n_frame += 1; ed_frame += 1
            if nmatch_flag:
                n_match += 1; ed_match += 1
        # 每个赛事提交一次，确保中断不丢数据
        if not args.dry_run:
            conn.commit()
        mark_progress(eid, "ok")
        log(f"    ✓ 本赛事匹配 {ed_match} 场 / 写入 {ed_frame} 局")

    conn.close()
    log("\n===== 汇总 =====")
    log(f"  本次处理赛事: {n_done}（跳过已完成 {n_skip}）")
    log(f"  匹配到本地场次: {n_match}（未匹配 {n_no_match}）")
    log(f"  写入逐局记录: {n_frame}")
    log("DONE" + (" (dry-run)" if args.dry_run else ""))


if __name__ == "__main__":
    main()
