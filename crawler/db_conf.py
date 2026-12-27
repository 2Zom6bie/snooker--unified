"""统一的数据库连接配置（WSL 内使用）。

Windows 侧连不上 WSL 里的 MySQL，所以凡是写库的脚本都必须在 WSL 内跑：
  ~/venv_snooker/bin/python xxx.py
"""
DB = dict(
    host="127.0.0.1",
    port=3306,
    user="snooker",
    password="YourDbPassword",
    database="snooker",
    charset="utf8mb4",
)

# 本地 CSV 数据集（用户提供，覆盖 1968 - 2019/20）
CSV_SRC = r"F:\sad.3\wstshuju"
WSL_CSV_SRC = "/mnt/d/data/wstshuju"
