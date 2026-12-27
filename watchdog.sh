#!/usr/bin/env bash
# 看门狗：每 15 秒检测三个服务端口，谁掉了自动用 setsid 拉起。
# 以 pc 用户运行（与项目/venv 一致，避免 /tmp 日志权限问题）。
# 单独启动： setsid bash $ROOT/watchdog.sh > /tmp/snooker-watchdog.log 2>&1 &
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PIDFILE=/tmp/snooker-watchdog.pid
port_up() { ss -tln 2>/dev/null | grep -q ":$1 "; }

echo $$ > "$PIDFILE"

while true; do
  # 基础服务（pc 无权限起 mysql/redis，仅检测，缺失提示）
  if ! redis-cli ping >/dev/null 2>&1; then
    service redis-server start >/dev/null 2>&1 || true
  fi

  if ! port_up 8080; then
    echo "$(date '+%F %T') [watchdog] 8080 缺失，重启 Spring Boot"
    setsid bash -c "cd $ROOT/springboot && java -jar target/snooker-gateway-1.0.0.jar" > /tmp/snooker-springboot.log 2>&1 &
  fi

  if ! port_up 5000; then
    echo "$(date '+%F %T') [watchdog] 5000 缺失，重启 Flask"
    if [ -f "$HOME/venv_snooker/bin/activate" ]; then
      setsid bash -c "source \$HOME/venv_snooker/bin/activate && cd $ROOT/flask && python app.py" > /tmp/snooker-flask.log 2>&1 &
    fi
  fi

  if ! port_up 5173; then
    echo "$(date '+%F %T') [watchdog] 5173 缺失，重启 Vue"
    setsid bash -c "cd $ROOT/vue && npm run dev" > /tmp/snooker-vue.log 2>&1 &
  fi

  if ! port_up 5002; then
    echo "$(date '+%F %T') [watchdog] 5002 缺失，重启 数据更新服务"
    if [ -f "$HOME/venv_snooker/bin/activate" ]; then
      setsid bash -c "source \$HOME/venv_snooker/bin/activate && cd $ROOT/updater && python app.py" > /tmp/updater.log 2>&1 &
    fi
  fi

  sleep 15
done
