"""把 snooker-data/wst_news.json 写入 news 表（WSL 内运行）。

- 先给 news 表补 image_url / author 列（幂等）
- 按 url 去重，已存在则更新正文与摘要
- 清掉 example.com 的演示假数据

用法：
  ~/venv_snooker/bin/python wst_news_load.py --dry
  ~/venv_snooker/bin/python wst_news_load.py --load
"""
import argparse
import json
import os
import re
import sys

import pymysql

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_conf import DB  # noqa: E402

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "snooker-data", "wst_news.json")


def ensure_cols(cur):
    cur.execute("SHOW COLUMNS FROM news")
    cols = {r[0] for r in cur.fetchall()}
    for col, ddl in (("image_url", "VARCHAR(512)"),
                     ("author", "VARCHAR(128)")):
        if col not in cols:
            cur.execute(f"ALTER TABLE news ADD COLUMN {col} {ddl}")
            print(f"  + news.{col} 已添加")


CDN_PREFIX = "https://images.gc.wstservices.co.uk/1200x675/"


def fix_img(u):
    """S3 直链会被 403 拒绝，统一换成官网 CDN 缩略图地址。"""
    if not u:
        return u
    if "s3." not in u:
        return u
    fn = str(u).split("?")[0].rstrip("/").split("/")[-1]
    return (CDN_PREFIX + fn) if fn else u


def parse_time(s):
    """2026-08-02T14:46:00.000Z -> 2026-08-02 14:46:00"""
    if not s:
        return None
    m = re.match(r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})", s)
    return f"{m.group(1)} {m.group(2)}" if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--load", action="store_true")
    args = ap.parse_args()
    if not (args.dry or args.load):
        ap.print_help()
        return
    L = args.load

    if not os.path.exists(SRC):
        print(f"! 缺少 {SRC}，先在 Windows 侧跑 wst_news.py")
        return
    items = json.load(open(SRC, encoding="utf-8"))
    print(f"读取 {len(items)} 条新闻")

    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    try:
        if L:
            ensure_cols(cur)

        # 清理演示假数据
        cur.execute("SELECT COUNT(*) FROM news WHERE url LIKE '%example.com%'")
        n_fake = cur.fetchone()[0]
        if n_fake:
            print(f"  清理演示假数据 {n_fake} 条")
            if L:
                cur.execute("DELETE FROM news WHERE url LIKE '%example.com%'")

        ins = upd = skip = 0
        for it in items:
            url = it.get("url")
            title = (it.get("title") or "").strip()
            if not url or not title:
                skip += 1
                continue
            pt = parse_time(it.get("publishTime"))
            summary = it.get("summary") or ""
            content = it.get("content") or ""
            img = fix_img(it.get("image"))
            author = it.get("author") or "World Snooker Tour"
            cat = it.get("category") or ""

            cur.execute("SELECT news_id FROM news WHERE url=%s", (url,))
            row = cur.fetchone()
            # 兜底：历史抓取曾把个别 slug 截断（如 .../wilson-sets-/），
            # 按「标题+发布时间」再匹配一次，避免同一篇产生重复行。
            if not row and title and pt:
                cur.execute("SELECT news_id FROM news WHERE title=%s AND publish_time=%s",
                            (title, pt))
                row = cur.fetchone()
            if row:
                if L:
                    cur.execute("""UPDATE news SET title=%s, source=%s, url=%s,
                                   content=%s, summary=%s, tags=%s, publish_time=%s,
                                   image_url=%s, author=%s
                                   WHERE news_id=%s""",
                                (title, "World Snooker Tour", url, content, summary,
                                 cat, pt, img, author, row[0]))
                upd += 1
            else:
                if L:
                    cur.execute("""INSERT INTO news
                        (title, source, url, content, summary, tags,
                         publish_time, created_at, image_url, author)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,NOW(),%s,%s)""",
                                (title, "World Snooker Tour", url, content,
                                 summary, cat, pt, img, author))
                ins += 1

        if L:
            conn.commit()
        cur.execute("SELECT COUNT(*) FROM news")
        total = cur.fetchone()[0]
        print(f"  新增 {ins} / 更新 {upd} / 跳过 {skip}")
        print(f"  news 表现有 {total} 条"
              + ("" if L else "（dry 模式未写入）"))
        cur.execute("SELECT title, publish_time FROM news ORDER BY publish_time DESC LIMIT 5")
        for r in cur.fetchall():
            print("   ", r)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
