"""APScheduler 定时任务：周期性补全未摘要资讯（大模型或规则兜底）。"""
from apscheduler.schedulers.background import BackgroundScheduler
from db import query, execute
from ai_client import summarize


def summarize_pending_news():
    rows = query("SELECT news_id, title, content FROM news "
                 "WHERE summary IS NULL OR summary = '' LIMIT 20")
    for r in rows:
        s, t = summarize(r["title"], r["content"])
        execute("UPDATE news SET summary=%s, tags=%s WHERE news_id=%s",
                (s, t, r["news_id"]))
        print(f"[scheduler] 已摘要资讯 #{r['news_id']}")


def start():
    sched = BackgroundScheduler()
    sched.add_job(summarize_pending_news, "interval", minutes=1, id="news_summary")
    sched.start()
    return sched
