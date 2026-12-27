"""创建 player_video 表并灌入示例抖音视频链接（系统不爬取抖音，仅存跳转链接）。

运行（WSL 内）：
  source ~/venv_snooker/bin/activate
  python /mnt/d/projects/snooker-unified/crawler/create_player_video.py
"""
from db_conf import DB
import pymysql

conn = pymysql.connect(**DB)
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS player_video (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  player_id BIGINT NOT NULL,
  category VARCHAR(20) NOT NULL COMMENT 'highlights|review',
  title VARCHAR(255),
  url TEXT,
  cover TEXT,
  source VARCHAR(100),
  sort_order INT DEFAULT 0,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_pv_player (player_id),
  INDEX idx_pv_player_cat (player_id, category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
""")
conn.commit()
print("player_video 表已就绪")

# 示例数据：仅在不空时跳过，避免重复灌入
cur.execute("SELECT COUNT(*) FROM player_video")
if cur.fetchone()[0] == 0:
    def douyin_search(q):
        from urllib.parse import quote
        return "https://www.douyin.com/search/" + quote(q)

    seed = [
        # 贾德·特鲁姆普 (id=9)
        (9, "highlights", "特鲁姆普 斯诺克世界波集锦", douyin_search("特鲁姆普 斯诺克集锦"), "示例"),
        (9, "review",    "特鲁姆普 大师赛决赛复盘",    douyin_search("特鲁姆普 比赛复盘"), "示例"),
        # 约翰·希金斯 (id=55)
        (55, "highlights", "希金斯 经典清台集锦",       douyin_search("希金斯 斯诺克集锦"), "示例"),
        (55, "review",    "希金斯 世锦赛经典复盘",      douyin_search("希金斯 比赛复盘"), "示例"),
    ]
    cur.executemany(
        "INSERT INTO player_video (player_id, category, title, url, source, sort_order) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        [(p, c, t, u, s, i) for i, (p, c, t, u, s) in enumerate(seed)],
    )
    conn.commit()
    print(f"已灌入 {len(seed)} 条示例视频（搜索跳转链接，可在页面替换为真实视频链接）")
else:
    print("player_video 已非空，跳过示例灌入")

cur.execute("SELECT player_id, category, COUNT(*) FROM player_video GROUP BY player_id, category")
for row in cur.fetchall():
    print("  ", row)
cur.close()
conn.close()
