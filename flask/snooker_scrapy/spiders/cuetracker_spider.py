"""CueTracker 球员统计爬虫（示例，演示分布式采集设计）。

运行（需先 pip install scrapy）：
    cd flask
    scrapy crawl cuetracker -a letter=A

说明：
- 使用 Scrapy-Redis 作为去重指纹与任务队列（见 pipelines.RedisDupePipeline）。
- 遵守限流：DOWNLOAD_DELAY >= 2s、随机退避（见 settings.py）。
- 解析结果交由 Pandas 清洗流水线统一字段后写入 MySQL。
该爬虫为"数据采集与清洗中台"的能力演示，默认不接入演示库，避免对外部站点造成压力。
"""
import scrapy


class CueTrackerSpider(scrapy.Spider):
    name = "cuetracker"
    allowed_domains = ["cuetracker.net"]
    # 真实地址仅为示例，实际以站点可用页面为准
    start_urls = ["https://cuetracker.net/players/"]

    def __init__(self, letter="A", *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.letter = letter

    def parse(self, response):
        for row in response.css("table.ranking-table tr")[1:]:
            yield {
                "name_en": row.css("td a::text").get(),
                "nationality": row.css("td:nth-child(3)::text").get(),
                "century_breaks": row.css("td:nth-child(5)::text").get(),
                "ranking_titles": row.css("td:nth-child(6)::text").get(),
            }
