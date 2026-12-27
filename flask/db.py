"""MySQL 访问层（PyMySQL 单连接池式工具）。"""
import pymysql
from pymysql.cursors import DictCursor
from config import config


def get_conn():
    return pymysql.connect(
        host=config.MYSQL_HOST,
        port=config.MYSQL_PORT,
        user=config.MYSQL_USER,
        password=config.MYSQL_PASSWORD,
        database=config.MYSQL_DB,
        charset="utf8mb4",
        cursorclass=DictCursor,
    )


def query(sql, args=None):
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args or ())
            return cur.fetchall()
    finally:
        conn.close()


def execute(sql, args=None):
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args or ())
            conn.commit()
            return cur.lastrowid
    finally:
        conn.close()


def get_player_by_name(name):
    """实体对齐：依次按 name_en / name_cn / player_alias 匹配。"""
    if not name:
        return None
    rows = query("SELECT * FROM player WHERE name_en=%s OR name_cn=%s", (name, name))
    if rows:
        return rows[0]
    rows = query("SELECT player_id FROM player_alias WHERE alias=%s", (name,))
    if rows:
        return query("SELECT * FROM player WHERE player_id=%s", (rows[0]["player_id"],))[0]
    # 模糊
    rows = query("SELECT * FROM player WHERE name_en LIKE %s OR name_cn LIKE %s",
                 (f"%{name}%", f"%{name}%"))
    return rows[0] if rows else None


def get_player_by_id(player_id):
    """按 player_id 直接取球员行（predict 接口允许传 id 或名字）。"""
    if player_id is None:
        return None
    try:
        rows = query("SELECT * FROM player WHERE player_id=%s", (int(player_id),))
        return rows[0] if rows else None
    except (ValueError, TypeError):
        return None


def get_h2h(a_id, b_id):
    rows = query(
        "SELECT * FROM head_to_head WHERE (player_a_id=%s AND player_b_id=%s) "
        "OR (player_a_id=%s AND player_b_id=%s)",
        (a_id, b_id, b_id, a_id))
    return rows[0] if rows else None


def get_current_rank_by_id(player_id):
    """当赛季最新世界排名（live 榜，最新快照）。"""
    if not player_id:
        return None
    try:
        rows = query(
            "SELECT position, prize_money FROM wst_ranking "
            "WHERE player_id=%s AND list_type='world' AND is_live=1 "
            "ORDER BY snapshot_date DESC LIMIT 1", (player_id,))
        return rows[0] if rows else None
    except Exception:
        return None


def get_recent_form(player_id, n=12):
    """近 n 场胜负（依据 matches 表 winner/loser）。"""
    if not player_id:
        return None
    try:
        rows = query(
            "SELECT winner_id, loser_id FROM matches "
            "WHERE winner_id=%s OR loser_id=%s ORDER BY match_date DESC LIMIT %s",
            (player_id, player_id, n))
        wins = sum(1 for r in rows if r.get("winner_id") == player_id)
        return {"wins": wins, "losses": len(rows) - wins, "sample": len(rows)}
    except Exception:
        return None
