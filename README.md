# 斯诺克历史数据可视化与智能赛事分析平台

> 基于 Flask 与 Spring Boot 的斯诺克历史数据可视化与智能赛事分析平台的设计与实现
> 成都锦城学院 · 计算机与软件学院 · 专业综合实战-2 课程项目

一个把「数据采集 → 清洗入库 → 接口服务 → 可视化前端 → 智能预测」全链路打通的前后端分离项目：
覆盖 1968 年至今的 21 万场职业斯诺克对阵、53.8 万条逐局比分、1.4 万名球员，提供赛事历届/签表、
球员档案、交手记录、世界排名、AI 胜率预测与资讯中心等功能。

![可视化大屏](docs/screenshots/01-可视化大屏Dashboard.png)

---

## 一、功能特性

| 模块 | 说明 |
|---|---|
| 可视化大屏 | 当赛季赛事与冠军、KPI 统计卡、冠军/破百趋势图（ECharts） |
| 赛事历届 | 按赛季懒加载历届赛事与冠军，支持切换赛季 |
| 签表与逐局 | 按轮次分列的对阵图，高亮晋级路径，点击比赛展开逐局比分与单杆 |
| 球员详情 | 生涯冠军轨迹、世界排名、破百/147 满分、赛季数据 |
| 世界排名 | 10 个榜单（奖金榜/世界排名等）切换，奖金积分完整显示 |
| 交手记录 H2H | 两名球员历史总战绩、按年份/赛事分布、最近交手明细 |
| AI 胜率预测 | 六维可解释评分（荣誉/当季/得分/压制/交手/状态）+ Sigmoid 融合，输出胜率与因子贡献 |
| 资讯中心 | WST 官方新闻抓取与中英切换 |
| 数据更新服务 | 四方采集编排（新闻/比赛/赛事/球员）、状态与日志查询、每日 06:30 定时更新 |

| 赛事签表 | AI 胜率预测 |
|---|---|
| ![签表](docs/screenshots/03-赛事签表-英锦赛2026.png) | ![预测](docs/screenshots/06-AI胜率预测.png) |

---

## 二、系统架构

```
Vue3 + Vite (5173)  ──/api──▶  Spring Boot 网关 (8080)  ──▶  MySQL 8 (3306)
        │                          │ 鉴权 JWT / 赛事 / 球员 / 对阵 / H2H
        ├──/ai────────────────▶  Flask AI 中台 (5000)  ──▶  MySQL（同一库）
        └──/crawl─────────────▶  数据更新服务 updater (5002)
                                       └─ 调度 Python 爬虫（WST 官方 API / CueTracker）
```

架构图、用例图、E-R 图、时序图见 `docs/screenshots/09~12` 与 `docs/diagrams/*.puml`。

---

## 三、技术栈

| 层次 | 技术 |
|---|---|
| 前端 | Vue 3 + Vite + Vue Router + ECharts + Axios |
| 业务网关 | Spring Boot 3.2.5 / Spring Security + JWT(JJWT 0.12.5) + Spring Data JPA + MySQL 8 |
| AI 中台 | Flask 3 + Pandas + PyMySQL（六维加权预测引擎，可选接入大模型生成解说文本） |
| 数据采集 | Python 3.12 + requests（WST 官方 API）+ Edge 无头浏览器（CueTracker 逐局）+ Scrapy 示例 |
| 数据更新 | updater（Flask + threading + APScheduler 风格定时线程） |
| 数据库 | MySQL 8.0（ODSS 原始层 + DWD 明细层：matches / match_frame / player_break 等） |
| 运行环境 | WSL2 Ubuntu 24.04，全部服务仅监听 127.0.0.1 |

---

## 四、目录结构

```
.
├── springboot/            # Spring Boot 业务网关（8080）
│   ├── pom.xml
│   └── src/main/java/com/snooker/{config,controller,dto,entity,repository,security,service}
├── vue/                   # Vue3 前端（5173）
│   ├── package.json  vite.config.js  index.html
│   └── src/{api,components,views,router,utils}
├── flask/                 # Flask AI 中台（5000）：predict_engine.py 六维预测 + 接口
├── flask_frontend/        # 单页演示版（5001）
├── updater/               # 数据更新服务（5002）：采集编排 / 状态 / 日志 / 定时
├── crawler/               # 采集与清洗入库脚本（--fetch 抓取 / --load 入库）
├── db/                    # schema.sql 建表 + seed.sql 基础数据
├── docs/                  # 设计文档、部署与运行指南、图表源码、答辩截图
├── start-all.sh           # 一键启动（自动定位脚本目录）
├── stop-all.sh            # 一键停止（先停 watchdog 再停服务）
├── watchdog.sh            # 看门狗：15s 检测端口掉线自动重启
└── README.md
```

---

## 五、快速开始

### 1. 环境要求

| 组件 | 版本 | 端口 |
|---|---|---|
| WSL2 Ubuntu 24.04（或 Linux） | — | — |
| Python 3.12（venv） | 3.12.x | 5000 / 5001 / 5002 |
| JDK + Maven | JDK 17 / Maven 3.9 | 8080 |
| Node.js | 20.x | 5173 |
| MySQL | 8.0 | 3306 |
| Redis | 7.0（采集去重/队列预留） | 6379 |

### 2. 初始化数据库

```bash
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS snooker DEFAULT CHARACTER SET utf8mb4;"
mysql -u root -p snooker < db/schema.sql
mysql -u root -p snooker < db/seed.sql
```

### 3. 修改数据库密码（重要）

仓库中的数据库密码已脱敏为占位符 `YourDbPassword`，本地运行前改成自己的密码：

- `crawler/db_conf.py`
- `flask/config.py`
- `springboot/src/main/resources/application.yml`
- `flask_frontend/app.py`

### 4. 安装依赖

```bash
# Python
python3 -m venv ~/venv_snooker && source ~/venv_snooker/bin/activate
pip install -r flask/requirements.txt

# 前端
cd vue && npm install

# 后端打包
cd springboot && mvn -o package -DskipTests
```

### 5. 启动

```bash
chmod +x start-all.sh stop-all.sh watchdog.sh
bash start-all.sh          # 依次拉起 8080 / 5000 / 5001 / 5002 / 5173 与看门狗
bash stop-all.sh           # 停止（会先停看门狗再停服务）
```

若 `start-all.sh` 在当前终端被回收，可每个服务开一个终端手动启动：

```bash
cd springboot && java -jar target/snooker-gateway-1.0.0.jar     # 8080
cd flask      && python app.py                                   # 5000
cd updater    && python app.py                                   # 5002
cd vue        && npm run dev                                     # 5173
```

### 6. 访问

浏览器打开 <http://localhost:5173>，演示账号：**fan / fan123**（接口在 401/403 时会自动重新登录并重放请求）。

---

## 六、数据规模与来源

| 数据 | 规模 | 来源与方式 |
|---|---|---|
| 历史对阵 | 212,069 场 | 本地历史 CSV（1968–2019/20）导入 + WST 官方 tournaments API 增量 |
| 逐局比分 | 538,000+ 条 | CueTracker 逐局页（Edge 无头浏览器抓取，Cloudflare 拦截绕过） |
| 单杆数据 | 167,000+ 次 | CueTracker / WST 比赛详情 |
| 球员 | 约 1.4 万 | 本地 players_r.csv + WST players API（128 人生平与大事记） |
| 新闻 | 365 条 | WST 官方 news CMS API（含中文标题/摘要） |

**数据口径（为避免统计错误固定下来的规则）**

1. 轮次归一：`Last N → R{N}`（剩余 N 人，越大越早）；`Round N → Round{N}`（第 N 轮，越小越早），两者语义相反不可混用。
2. 赛季归属：按该届**决赛日**判定（月份 ≥ 6 归当年，否则前一年，生成 `2026-27` 标签），不使用 `MAX(match_date)`，避免延迟举行的比赛污染赛季。
3. 比分方向：`matches.score` 统一按 `player1-player2` 顺序存储，展示冠军汇总时再转换。
4. 夺冠判定：该届 `matches` 中恰好 1 场 `round='Final'` 且有胜者；冠军联赛等小组决赛赛事不计入。
5. 签表幂等：只有 `player2_id IS NOT NULL` 才算真实对阵，写入真实对阵后删除冠军占位行，重复运行不产生重复签表。

---

## 七、AI 胜率预测说明

`flask/predict_engine.py` 采用六维加权评分：

| 维度 | 说明 | 基础权重 |
|---|---|---|
| 生涯荣誉 | 排名赛/三大赛冠军、破百、147 | 0.20 |
| 当赛季表现 | 本赛季胜率、场次、冠军 | 0.16 |
| 得分能力 | 场均得分、单杆 50+/100+ | 0.14 |
| 压制对手 | 大比分取胜比例 | 0.14 |
| 交手记录 | H2H 胜率（不足 3 场自动降权） | 0.22 |
| 近期状态 | 最近 N 场胜率与走势 | 0.14 |

相对优势 `rel = (a-b)/(|a|+|b|)` 加权后经 Sigmoid 融合为胜率（限幅 3%–97%），并输出各因子贡献度。
模型为**可解释的规则+统计模型**，未做监督训练与严格回测；长局制会自动下调交手记录权重。预测仅供学习研究参考。

---

## 八、文档与截图

| 文件 | 内容 |
|---|---|
| `docs/部署与运行指南.md` | 从零部署到各服务的完整步骤与故障排查 |
| `docs/系统设计文档.md` | 需求分析、功能模块、技术选型与页面规划 |
| `docs/WSL部署与环境安装指南.md` | WSL2 环境安装与常见问题 |
| `docs/逐局比分与单杆数据盘点报告.md` | 逐局数据覆盖率盘点（2020+ 覆盖率 89.1%，决赛 92.5%） |
| `docs/diagrams/*.puml` | 架构图 / 用例图 / E-R 图 / 时序图源码 |
| `docs/screenshots/*.png` | 15 张答辩与报告用截图（界面 + 架构 + 清洗对比 + 字段含义表） |

---

## 九、常见问题

- **WSL 里连不上 MySQL / 入库脚本报连接失败**：写库脚本必须在 WSL 内执行；Windows 侧的 Python 连不到 WSL 的 3306。
- **改了后端代码不生效**：必须重新 `mvn -o package -DskipTests` 并重启 `snooker-gateway-1.0.0.jar`。
- **停服后服务又自己起来**：说明 watchdog 看门狗仍在运行，先停 watchdog 再停服务（`stop-all.sh` 已处理）。
- **`pkill -f` 把命令自己杀了**：匹配模式要写成 `snooker-gateway-1[.]0` 这类带括号的形式。
- **CueTracker 返回 403**：该站有 Cloudflare 防护，逐局比分改用 Edge 无头浏览器抓取；赛事与排名优先走 WST 官方 API。
- **批量导入时接口超时**：大批量写入期间数据库压力大属正常，导入完成即恢复。

---

## 十、课程信息

- 课程：专业综合实战-2
- 学院：计算机与软件学院
- 专业/班级：计算机科学与技术 · 2023 级
- 学生：张斌（233020420）
- 指导/任课教师：罗尧
