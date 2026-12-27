"""Flask 数据工程 + AI 中台 启动入口。
职责：爬虫调度/清洗(预留)、大模型胜率预测、新闻摘要、定时任务。
仅内网暴露（config.HOST=127.0.0.1）。
"""
from flask import Flask, jsonify
from flask_cors import CORS
from config import config
from views import ai_bp, data_bp
from scheduler import start as start_scheduler

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})
app.register_blueprint(ai_bp)
app.register_blueprint(data_bp)


@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": "snooker-flask-ai", "llm": bool(config.LLM_API_KEY)})


if __name__ == "__main__":
    # 启动定时任务（资讯摘要补全）
    try:
        start_scheduler()
    except Exception as e:
        print(f"[warn] scheduler 启动失败: {e}")
    app.run(host=config.HOST, port=config.PORT, debug=False)
