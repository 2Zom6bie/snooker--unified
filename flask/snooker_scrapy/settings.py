"""Scrapy 设置：限流 + Scrapy-Redis 去重（演示采集中台设计）。"""
BOT_NAME = "snooker_scrapy"
SPIDER_MODULES = ["snooker_scrapy.spiders"]
NEWSPIDER_MODULE = "snooker_scrapy.spiders"

# 合规限流：>=2s/请求 + 随机退避
DOWNLOAD_DELAY = 2.0
RANDOMIZE_DOWNLOAD_DELAY = True
ROBOTSTXT_OBEY = True
USER_AGENT = "SnookerEduBot/1.0 (+educational)"

# Scrapy-Redis 去重指纹（启用需 pip install scrapy-redis 并配置 REDIS_URL）
# DUPEFILTER_CLASS = "scrapy_redis.dupefilter.RFPDupeFilter"
# SCHEDULER = "scrapy_redis.scheduler.Scheduler"
# REDIS_URL = "redis://localhost:6379/0"
