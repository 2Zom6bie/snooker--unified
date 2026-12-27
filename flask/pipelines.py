"""数据清洗流水线（Pandas）：字段映射、球员名归一、奖金币种规范化。
演示如何从多源 CSV 统一为标准结构并写入 MySQL。
"""
import pandas as pd
from db import execute

# 币种 -> 英镑折算率（演示值，真实环境应取实时汇率）
FX_TO_GBP = {"GBP": 1.0, "USD": 0.79, "EUR": 0.85, "CNY": 0.11}

# 球员名归一字典（CueTracker / 中文站 对齐）
NAME_ALIAS = {
    "Ronnie O'Sullivan": "罗尼·奥沙利文",
    "Ding Junhui": "丁俊晖",
    "Zhao Xintong": "赵心童",
    "Kyren Wilson": "凯伦·威尔逊",
}


def clean_players_csv(csv_path):
    df = pd.read_csv(csv_path)
    # 字段映射
    df = df.rename(columns={
        "name": "name_en", "country": "nationality", "born": "born_year",
        "centuries": "century_breaks", "ranking_titles": "ranking_titles",
        "triple_crown": "triple_crown_titles",
    })
    # 缺失值处理
    df["century_breaks"] = df["century_breaks"].fillna(0).astype(int)
    df["ranking_titles"] = df["ranking_titles"].fillna(0).astype(int)
    df["triple_crown_titles"] = df["triple_crown_titles"].fillna(0).astype(int)
    # 球员名归一
    df["name_cn"] = df["name_en"].map(lambda n: NAME_ALIAS.get(n, n))
    # 去重
    df = df.drop_duplicates(subset=["name_en"])
    return df


def normalize_prize(prize, currency):
    """奖金币种规范化：原值 + 折算英镑双列。"""
    try:
        prize = float(prize)
    except (TypeError, ValueError):
        return 0.0, 0.0
    rate = FX_TO_GBP.get((currency or "GBP").upper(), 1.0)
    return round(prize, 2), round(prize * rate, 2)


def upsert_players(df):
    """将清洗后的球员写入 MySQL（按 name_en 去重更新）。"""
    count = 0
    for _, row in df.iterrows():
        existing = pd.read_sql if False else None
        # 用参数化 upsert
        sql = ("INSERT INTO player (player_id, name_en, name_cn, nationality, born_year, "
               "century_breaks, ranking_titles, triple_crown_titles) "
               "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) "
               "ON DUPLICATE KEY UPDATE name_cn=VALUES(name_cn), nationality=VALUES(nationality), "
               "century_breaks=VALUES(century_breaks), ranking_titles=VALUES(ranking_titles), "
               "triple_crown_titles=VALUES(triple_crown_titles)")
        pid = abs(hash(row["name_en"])) % 100000
        execute(sql, (pid, row["name_en"], row.get("name_cn", row["name_en"]),
                      row.get("nationality"), int(row["born_year"]) if pd.notna(row.get("born_year")) else None,
                      int(row["century_breaks"]), int(row["ranking_titles"]),
                      int(row["triple_crown_titles"])))
        count += 1
    return count
