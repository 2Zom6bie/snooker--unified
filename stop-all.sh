#!/usr/bin/env bash
# 一键停止：先停看门狗（否则它会立刻把服务拉起来），再释放 8080/5000/5173
# 用法（WSL 内）： bash stop-all.sh
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "停止看门狗（先停，避免它立即重启服务）..."
if [ -f /tmp/snooker-watchdog.pid ]; then
  kill "$(cat /tmp/snooker-watchdog.pid)" 2>/dev/null && echo "  看门狗已停止" || echo "  看门狗未在运行"
  rm -f /tmp/snooker-watchdog.pid
fi
pkill -f "$ROOT/watchdog.sh" 2>/dev/null || true

sleep 1

kill_port() {
  local port=$1 name=$2
  local pids
  pids=$(ss -tlnp 2>/dev/null | grep ":$port " | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u)
  if [ -z "$pids" ]; then
    echo "  $name ($port): 未运行"
    return
  fi
  for pid in $pids; do
    kill "$pid" 2>/dev/null && echo "  $name ($port): 已停止 pid=$pid" || echo "  $name ($port): 无法停止 pid=$pid"
  done
}

echo "停止应用服务 ..."
kill_port 8080 "SpringBoot"
kill_port 5000 "Flask"
kill_port 5173 "Vue"
# 兜底：清理可能残留的 setsid 包装进程与应用进程
pkill -f "snooker-gateway-1.0.0.jar" 2>/dev/null || true
pkill -f "vue/node_modules/.bin/vite" 2>/dev/null || true
pkill -f "flask/app.py" 2>/dev/null || true
pkill -f "setsid bash -c" 2>/dev/null || true
sleep 1
echo "剩余相关进程："
ps -eo pid,args 2>/dev/null | grep -E 'java -jar|app\.py|\.bin/vite|watchdog.sh' | grep -v grep || echo "  （无）"
