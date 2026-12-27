#!/usr/bin/env bash
# 一键启动：MySQL/Redis + Spring Boot(8080) / Flask(5000) / Vue(5173)
# 幂等：端口已被占用则跳过，不报错。
# 关键：用 setsid 让各服务脱离当前 shell 会话，避免父进程退出时被一起杀掉。
# 用法（WSL 内）： bash start-all.sh
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

port_in_use() { ss -tln 2>/dev/null | grep -q ":$1 "; }

echo "[1/3] 基础服务 MySQL / Redis ..."
service mysql start 2>/dev/null || true
service redis-server start 2>/dev/null || true
sleep 1
mysqladmin ping 2>/dev/null | grep -q alive && echo "  MySQL: alive" || echo "  MySQL: 请检查"
redis-cli ping 2>/dev/null | grep -q PONG && echo "  Redis: PONG" || echo "  Redis: 请检查"

echo "[2/3] Spring Boot 网关 (8080) ..."
if port_in_use 8080; then
  echo "  8080 已在运行，跳过"
else
  setsid bash -c "cd $ROOT/springboot && java -jar target/snooker-gateway-1.0.0.jar" > /tmp/snooker-springboot.log 2>&1 &
  echo "  已启动 (setsid)，日志 /tmp/snooker-springboot.log"
fi

echo "[3/3] Flask AI 中台 (5000) 与 Vue 前端 (5173) ..."
if port_in_use 5000; then
  echo "  5000 已在运行，跳过"
else
  if [ -f "$HOME/venv_snooker/bin/activate" ]; then
    setsid bash -c "cd $ROOT/flask && source \$HOME/venv_snooker/bin/activate && python app.py" > /tmp/snooker-flask.log 2>&1 &
    echo "  已启动 (setsid)，日志 /tmp/snooker-flask.log"
  else
    echo "  venv_snooker 不存在：请先创建虚拟环境并 pip install flask requests numpy apscheduler pandas pymysql"
  fi
fi
if port_in_use 5173; then
  echo "  5173 已在运行，跳过"
else
  setsid bash -c "cd $ROOT/vue && npm run dev" > /tmp/snooker-vue.log 2>&1 &
  echo "  已启动 (setsid)，日志 /tmp/snooker-vue.log"
fi

echo "[4/4] 漂亮前端 flask_frontend (5001) ..."
if port_in_use 5001; then
  echo "  5001 已在运行，跳过"
else
  if [ -f "$HOME/venv_snooker/bin/activate" ]; then
    setsid bash -c "source \$HOME/venv_snooker/bin/activate && cd $ROOT/flask_frontend && python app.py" > /tmp/ff.log 2>&1 &
    echo "  已启动 (setsid)，日志 /tmp/ff.log"
  else
    echo "  venv_snooker 不存在，跳过 5001"
  fi
fi

echo "[5/5] 数据更新服务 updater (5002) ..."
if port_in_use 5002; then
  echo "  5002 已在运行，跳过"
else
  if [ -f "$HOME/venv_snooker/bin/activate" ]; then
    setsid bash -c "source \$HOME/venv_snooker/bin/activate && cd $ROOT/updater && python app.py" > /tmp/updater.log 2>&1 &
    echo "  已启动 (setsid)，日志 /tmp/updater.log（每日 06:30 自动更新）"
  else
    echo "  venv_snooker 不存在，跳过 5002"
  fi
fi

echo
echo "[守护] 启动看门狗（端口掉线自动重启）..."
if [ -f "$ROOT/watchdog.sh" ]; then
  setsid bash "$ROOT/watchdog.sh" > /tmp/snooker-watchdog.log 2>&1 &
  echo "  看门狗已启动，日志 /tmp/snooker-watchdog.log"
fi

echo "完成。浏览器打开 http://localhost:5173"
echo "如需停止： bash $ROOT/stop-all.sh"
