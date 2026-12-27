"""Flask 数据工程 + AI 中台配置。
通过环境变量覆盖；默认对接本机 WSL 内的 MySQL(snooker) 与 Redis。
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Config:
    # MySQL
    MYSQL_HOST = os.getenv("SNOOKER_MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.getenv("SNOOKER_MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("SNOOKER_MYSQL_USER", "snooker")
    MYSQL_PASSWORD = os.getenv("SNOOKER_MYSQL_PASSWORD", "YourDbPassword")
    MYSQL_DB = os.getenv("SNOOKER_MYSQL_DB", "snooker")

    # Redis（Scrapy-Redis 去重指纹 / 任务队列）
    REDIS_URL = os.getenv("SNOOKER_REDIS_URL", "redis://localhost:6379/0")

    # 大模型（DeepSeek / Qwen 兼容 OpenAI 接口）
    LLM_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1")
    LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")

    # 本地大模型（Ollama，OpenAI 兼容 /v1/chat/completions）。
    # 沙箱内无法下载 Ollama 二进制（GitHub 资产 CDN 被网络策略拦截），
    # 推荐在本机 Windows 安装 Ollama 后，把 OLLAMA_HOST 指向 Windows 侧地址
    # （WSL 内用 Windows 主机 IP，而非 127.0.0.1）。不填则自动跳过、回退确定性模型。
    OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

    # 仅内网暴露
    HOST = os.getenv("FLASK_HOST", "127.0.0.1")
    PORT = int(os.getenv("FLASK_PORT", "5000"))

    # 爬虫限流（>=2s/请求，随机退避）
    CRAWL_MIN_INTERVAL = float(os.getenv("CRAWL_MIN_INTERVAL", "2.0"))


config = Config()
