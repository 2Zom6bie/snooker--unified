# -*- coding: utf-8 -*-
"""A 项：逐局比分结构化入库。

把 matches.frame_scores 字符串解析成 match_frame 表：
  match_id, frame_no, player1_score, player2_score, p1_breaks, p2_breaks

解析规则（frame_scores 格式）：
  - 每局用 ';' 分隔（少数历史数据用 ','，但括号内也有逗号，需先处理）
  - 每局格式：<p1_score>[(breaks)]-<p2_score>[(breaks)]
    例：64(50)-52   → p1=64, p1_breaks=[50], p2=52
        34-77(52)   → p1=34, p2=77, p2_breaks=[52]
        117(60,57)-6 → p1=117, p1_breaks=[60,57], p2=6
        1-100(70)   → p1=1, p2=100, p2_breaks=[70]
  - 无法解析的帧（如纯数字 '93'、空帧）跳过，不写错误数据

幂等：先清空该 match 的 frame 再重写（按 match_id 去重）。
"""
import sys, re
sys.path.insert(0, '/mnt/d/projects/snooker-unified/crawler')
from db_conf import DB
import pymysql

BATCH = 2000


def ensure_schema(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS match_frame (
            match_id    BIGINT NOT NULL,
            frame_no    INT NOT NULL,
            player1_score INT NULL,
            player2_score INT NULL,
            p1_breaks   VARCHAR(64) NULL,
            p2_breaks   VARCHAR(64) NULL,
            PRIMARY KEY (match_id, frame_no),
            KEY idx_frame_match (match_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)


def parse_frame_scores(s):
    """解析整串 frame_scores，返回 [(p1, p2, [p1_breaks], [p2_breaks]), ...]。
    无法解析的帧返回 None 占位（调用方跳过）。"""
    if not s:
        return []
    # 先按 ';' 分帧；但历史少数用 ',' 分隔。策略：先按 ';' 分，若结果只有 1 段且有 ',' 且不含括号内逗号，再按 ',' 分。
    raw_frames = [f.strip() for f in s.split(';') if f.strip()]
    out = []
    for f in raw_frames:
        parsed = parse_one_frame(f)
        if parsed is not None:
            out.append(parsed)
    return out


def parse_one_frame(f):
    """解析单帧 '64(50)-52' -> (p1, p2, [p1b], [p2b]) 或 None。"""
    # 匹配：数字(可选带括号单杆) - 数字(可选带括号单杆)
    m = re.match(r'^(\d+)(?:\(([^)]*)\))?\s*-\s*(\d+)(?:\(([^)]*)\))?$', f)
    if not m:
        return None
    p1 = int(m.group(1))
    p2 = int(m.group(3))
    p1b = parse_breaks(m.group(2))
    p2b = parse_breaks(m.group(4))
    return (p1, p2, p1b, p2b)


def parse_breaks(s):
    """解析括号内单杆 '50' 或 '60,57' -> [50] 或 [60,57]。空 -> []。"""
    if not s:
        return []
    out = []
    for tok in re.split(r'[,;]', s):
        tok = tok.strip()
        if tok.isdigit():
            out.append(int(tok))
    return out


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    ensure_schema(cur)

    cur.execute("SELECT match_id, frame_scores FROM matches WHERE frame_scores IS NOT NULL AND frame_scores <> ''")
    rows = cur.fetchall()
    total_matches = len(rows)
    print(f"待处理场次: {total_matches}")

    n_frames = 0
    n_skipped = 0
    batch = []
    for mid, fs in rows:
        # 先删旧 frame（幂等重写）
        cur.execute("DELETE FROM match_frame WHERE match_id=%s", (mid,))
        frames = parse_frame_scores(fs)
        for i, fp in enumerate(frames, start=1):
            p1, p2, p1b, p2b = fp
            batch.append((mid, i, p1, p2,
                          ','.join(map(str, p1b)) if p1b else None,
                          ','.join(map(str, p2b)) if p2b else None))
            n_frames += 1
        # 统计跳过的帧（原始帧数 vs 解析成功数）
        raw_count = len([x for x in fs.split(';') if x.strip()])
        n_skipped += max(0, raw_count - len(frames))

        if len(batch) >= BATCH:
            cur.executemany(
                "INSERT INTO match_frame (match_id, frame_no, player1_score, player2_score, p1_breaks, p2_breaks) "
                "VALUES (%s,%s,%s,%s,%s,%s)", batch)
            conn.commit()
            batch.clear()

    if batch:
        cur.executemany(
            "INSERT INTO match_frame (match_id, frame_no, player1_score, player2_score, p1_breaks, p2_breaks) "
            "VALUES (%s,%s,%s,%s,%s,%s)", batch)
        conn.commit()

    cur.execute("SELECT COUNT(*), COUNT(DISTINCT match_id) FROM match_frame")
    r = cur.fetchone()
    print(f"完成：写入 {n_frames} 条逐局记录，覆盖 {r[1]} 场次（总记录 {r[0]}），跳过无法解析帧 {n_skipped}")
    conn.close()


if __name__ == "__main__":
    main()
