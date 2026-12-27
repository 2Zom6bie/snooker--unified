# 斯诺克数据可视化与智能赛事分析系统 — WSL 本地部署与环境安装指南

> 整理自《基于 Flask 与 Spring Boot 的斯诺克历史数据可视化与智能赛事分析系统设计文档》。
>
> **部署目标环境**：本地 **WSL2（Ubuntu 24.04 noble）**，仅用于开发 / 毕设演示 / 本地联调，非生产环境。
>
> **⚠️ 实际部署记录（2026-09-08）**：原 Ubuntu 虚拟硬盘位于 C 盘且 C 盘仅剩 ~727M，已整体迁移到 **D 盘**（`D:\wsl\ubuntu`，WSL 根文件系统 vhdx 在此）。所有软件（JDK/MySQL/Redis/Python/Node、apt 缓存）现均落在 D 盘。实测版本：**Python 3.12.3 / JDK 17.0.20 / Node 20.20.2 / npm 10.8.2 / MySQL 8.0.46 / Redis 7.0.15**。迁移后 C 盘约 4.6G 可用、D 盘约 88G 可用。
>
> 本文聚焦"要装什么、怎么装、怎么跑起来"，不涉及业务代码本身。

---

## 一、部署架构概览（WSL 内）

```
┌──────────────────────────────────────────────────────────┐
│  WSL2 (Ubuntu 22.04)                                        │
│                                                            │
│   [Vue 前端]  npm run dev (Vite)  :5173  ─┐                │
│                                            │ HTTPS / WS     │
│   [Spring Boot 网关+JWT+WebSocket] :8080 ◄─┘               │
│         │ 业务数据 / 用户 / 赛事 / 对阵                      │
│         ▼                                                   │
│   [MySQL 8.0]  :3306   ◄──┐                                │
│                           │ 写入/同步                       │
│   [Flask 数据工程/AI中台] :5000 ──┘                         │
│     ├─ Scrapy + Scrapy-Redis (任务队列/去重)               │
│     ├─ APScheduler 定时任务                                │
│     ├─ GNE 新闻抽取 / Pandas 清洗                          │
│     ├─ Playwright 无头渲染                                 │
│     └─ 大模型 API (DeepSeek / Qwen)                        │
│         ▲                                                   │
│   [Redis 7]  :6379 ─── Scrapy-Redis 指纹/队列              │
└──────────────────────────────────────────────────────────┘
```

> **职责边界（来自设计文档双后端划分）**
> - Flask = 数据工程 + AI 中台（爬虫调度、清洗、定时任务、大模型调用），不直接面向终端用户。
> - Spring Boot = 业务核心 + 接口网关（球员/赛事/对阵/用户/权限 + JWT + WebSocket），面向前端统一入口。
> - 预留 HDFS/Spark 接口，本期**非必装**（见第七节）。

---

## 二、环境清单总表（必须 / 可选）

| 类别 | 组件 | 推荐版本 | 用途 | 是否必装 |
|------|------|----------|------|----------|
| 系统 | WSL2 + Ubuntu | 22.04 LTS | 基础运行环境 | ✅ 必须 |
| 系统 | 编译/构建工具链 | build-essential | gcc/make，编译部分 Python 包与 Node 原生模块 | ✅ 必须 |
| 运行时 | Python | 3.12.x（Ubuntu 24.04 自带 3.12.3，替代原计划的 3.11） | Flask / Scrapy / GNE / Pandas / APScheduler / Playwright | ✅ 必须 |
| 运行时 | JDK | 17 (LTS) | Spring Boot 3.x 运行 | ✅ 必须 |
| 运行时 | Node.js | 20 LTS | Vue 前端构建与 dev server | ✅ 必须 |
| 数据库 | MySQL | 8.0 | 主业务库（player/event/match/...） | ✅ 必须 |
| 中间件 | Redis | 7.x | Scrapy-Redis 去重指纹 + 任务队列 | ✅ 必须（爬虫启用时） |
| 浏览器 | Playwright Chromium | 最新 | 动态渲染 JS 重度页面 | ⚠️ 按需（动渲页面才需要） |
| 大数据 | Hadoop / Spark | — | HDFS/Spark SQL 外部表（预留扩展） | ❌ 本期可选 |
| 外部 | 大模型 API Key | DeepSeek / Qwen | 胜率预测 + 资讯摘要 | ✅ 需配置密钥 |

---

## 三、基础环境：WSL 准备

> **C 盘空间不足时把 WSL 迁到 D 盘（本次采用）**：若 C 盘已满，先把发行版整体迁移，避免 apt 安装撑爆 C 盘。
> ```powershell
> wsl --terminate Ubuntu
> wsl --export Ubuntu D:\wsl\ubuntu_export.tar      # 备份到 D 盘
> wsl --unregister Ubuntu                            # 释放 C 盘 vhdx
> wsl --import Ubuntu D:\wsl\ubuntu D:\wsl\ubuntu_export.tar --version 2
> ```
> 导入后在 WSL 内写 `/etc/wsl.conf` 追加 `[user] default=pc` 并重启，恢复默认用户。

### 3.1 启用并安装 WSL（在 Windows PowerShell / 终端，管理员）
```powershell
wsl --install -d Ubuntu-22.04
wsl --set-default-version 2
```
安装完成后从开始菜单启动 **Ubuntu**，首次进入设置用户名/密码。

### 3.2 进入 WSL 后更新系统并装基础工具链
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y build-essential curl wget git unzip \
     software-properties-common apt-transport-https \
     ca-certificates gnupg lsb-release net-tools
```

---

## 四、运行时环境安装

### 4.1 Python 3.11（Flask 中台）
Ubuntu 22.04 默认已带 Python 3.10，建议显式装 3.11 并用 venv 隔离：
```bash
sudo apt install -y python3.11 python3.11-venv python3.11-dev python3-pip
# 验证
python3.11 --version
```
> 建议为每个后端建独立虚拟环境（见第六节），避免依赖冲突。

### 4.2 JDK 17（Spring Boot）
```bash
sudo apt install -y openjdk-17-jdk
# 验证
java -version
```
> 设计文档未指定 Spring Boot 版本；若使用 **Spring Boot 3.x**，必须 JDK 17+。若使用 2.7.x，可用 JDK 8/11。统一按 3.x + JDK 17 规划。

### 4.3 Node.js 20 LTS（Vue）
```bash
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs
# 验证
node -v && npm -v
```

---

## 五、数据库与中间件安装（WSL 内）

### 5.1 MySQL 8.0
```bash
sudo apt install -y mysql-server
sudo systemctl start mysql
sudo systemctl enable mysql
# 初始化安全配置（设 root 密码、移除匿名用户）
sudo mysql_secure_installation
```
建库（对应设计文档表结构）：
```sql
CREATE DATABASE snooker DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'snooker'@'localhost' IDENTIFIED BY 'YourDbPassword';
GRANT ALL PRIVILEGES ON snooker.* TO 'snooker'@'localhost';
FLUSH PRIVILEGES;
```
> 表结构（player / event / edition / match / ranking_record / news / prediction / user / role 等）见设计文档第四节，由 Spring Boot JPA / 初始化脚本建表。

### 5.2 Redis 7（Scrapy-Redis）
```bash
sudo apt install -y redis-server
sudo systemctl start redis-server
sudo systemctl enable redis-server
# 验证
redis-cli ping   # 期望返回 PONG
```
> 若只需单机爬取，Redis 默认配置即可；分布式多节点时再配置 `bind` 与 `requirepass`。

### 5.3 Playwright 无头浏览器（按需）
在 Flask 的 Python venv 内：
```bash
pip install playwright
playwright install chromium
# 安装系统依赖（WSL 常见缺失）
sudo apt install -y libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 \
     libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 \
     libxfixes3 libxrandr2 libgbm1 libpango-1.0-0 libcairo2 libasound2
```

---

## 六、各模块部署步骤

### 6.1 Flask 数据工程 / AI 中台（端口 5000）
```bash
cd ~/snooker/flask-backend
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# 关键依赖：flask scrapy scrapy-redis gne pandas apscheduler playwright openpyxl(可选)
```
环境变量（`.env` 或 `config.py`）：
```bash
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=snooker
MYSQL_PASSWORD=YourDbPassword
MYSQL_DB=snooker
REDIS_HOST=localhost
REDIS_PORT=6379
DEEPSEEK_API_KEY=sk-xxxxxxxx      # 大模型密钥（必填）
QWEN_API_KEY=sk-xxxxxxxx          # 备用模型密钥
```
启动：
```bash
flask run --host=0.0.0.0 --port=5000
# 或 gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

### 6.2 Spring Boot 业务网关（端口 8080）
```bash
cd ~/snooker/spring-boot-backend
# 用 Maven Wrapper 构建（无需单独装 Maven）
./mvnw clean package -DskipTests
java -jar target/snooker-api-0.0.1-SNAPSHOT.jar
```
> 或 IDE 内直接运行 `ApiApplication`。`application.yml` 中配置：
> - `spring.datasource` → MySQL 连接（同上账号）
> - `jwt.secret` → JWT 签名密钥
> - `flask.ai.base-url` → `http://localhost:5000`（转发 AI 预测请求）

### 6.3 Vue 前端（端口 5173，Vite）
```bash
cd ~/snooker/frontend
npm install
# 配置后端地址 .env.development
# VITE_API_BASE=http://localhost:8080
# VITE_WS_URL=ws://localhost:8080/ws
npm run dev
```
> 生产/演示可用 `npm run build` 生成静态包，由 Nginx 托管（见第八节端口规划）。

---

## 七、可选 / 预留组件（本期非必装）

| 组件 | 用途 | 安装方式（预留） |
|------|------|------------------|
| Hadoop / HDFS | 清洗结果序列化留档，离线分析接口 | 单机伪分布式或 Docker，本期可跳过 |
| Spark / Spark SQL | 外部表映射 + 后续 MLlib 预测 | 同上，作为扩展路径 |
| Celery + RabbitMQ | Flask 异步任务（设计文档写 Celery/APScheduler 二选一） | 若用 APScheduler 持久化则无需；若要分布式任务再加 |

> 设计文档明确"Hadoop/Spark（预留）、非本期必做"，本地 WSL 演示不装不影响核心功能。

---

## 八、端口规划与访问

| 服务 | 端口 | 访问方式（WSL 内 / Windows 浏览器） |
|------|------|--------------------------------------|
| Vue dev server | 5173 | `http://localhost:5173`（WSL 端口自动转发到 Windows） |
| Spring Boot | 8080 | `http://localhost:8080` |
| Flask | 5000 | 内部调用 / `http://localhost:5000` |
| MySQL | 3306 | 仅本地，勿公网暴露 |
| Redis | 6379 | 仅本地 |

> WSL2 默认将监听端口映射到 Windows `localhost`，直接浏览器访问即可；若需局域网访问，再处理 `wsl.conf` / 防火墙。

---

## 九、配置与密钥核对清单

- [ ] MySQL 已建 `snooker` 库并授权
- [ ] Redis 可 `ping` 通
- [ ] `DEEPSEEK_API_KEY`（或 Qwen）已配置且有效
- [ ] Spring Boot `application.yml` 数据源 / JWT / Flask 地址正确
- [ ] Flask `.env` 中 MySQL / Redis / 模型密钥正确
- [ ] Vue `.env.development` 中 API 与 WS 地址指向 8080
- [ ] 爬虫限频配置（≥2s/请求、随机退避）已写入（合规要求）
- [ ] 数据库公网暴露已关闭（`bind-address = 127.0.0.1`）

---

## 十、一键环境自检脚本（建议）

```bash
#!/usr/bin/env bash
echo "== WSL 环境自检 =="
python3.11 --version || echo "Python 缺失"
java -version 2>&1 | head -1 || echo "JDK 缺失"
node -v || echo "Node 缺失"
mysql --version || echo "MySQL 缺失"
redis-cli ping || echo "Redis 缺失"
echo "== 端口监听 =="
ss -tlnp | grep -E ':3306|:6379|:8080|:5000|:5173' || true
```

---

## 十一、常见问题（WSL 本地部署）

1. **WSL 内 `systemctl` 报错**：Ubuntu 22.04 的 WSL 默认支持 `systemd`；若不支持，用 `service mysql start` / `service redis-server start` 或直接前台进程。可在 `/etc/wsl.conf` 加 `[boot] systemd=true` 后 `wsl --shutdown` 重启。
2. **MySQL 8 认证插件导致连接失败**：Spring Boot 连接报 `caching_sha2_password` 问题，确认用 `mysql_native_password` 或驱动加 `allowPublicKeyRetrieval=true`。
3. **Playwright 缺库**：按 5.3 安装 `libnss3` 等系统依赖；WSL 无显示，用 `headless=True`。
4. **端口被占用**：`ss -tlnp` 查占用进程，或改 `application.yml` / `flask run --port`。
5. **大模型接口超时**：设计文档要求 AI 预测容忍 5–15s 并异步+缓存；前端做好 loading 与降级文案。

---

*本指南依据设计文档技术选型（第六节、第三节、模块 1–5）整理，版本号为推荐值，实际以项目 `pom.xml` / `requirements.txt` / `package.json` 锁定版本为准。*
