# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概览

TrendRadar 是热点新闻聚合、分析与推送工具：抓取热榜（newsnow API）、RSS、联网搜索（默认 DeepSeek），按关键词或 AI 筛选，生成 HTML 报告，并推送到飞书、钉钉、企业微信、Telegram、Slack、邮件、ntfy、Bark、通用 Webhook。仓库同时包含 FastMCP 服务（`mcp_server/`）和 React 可视化配置编辑器（`editor/`）。

技术栈：Python 3.12+（uv 管理）、SQLite、FastMCP 2.0、LiteLLM；编辑器为 React 19 + Vite + Tailwind + CodeMirror。

本 fork 在 TrendRadar 之上扩展「热点舆情大数据分析平台」（2026-12 起）：保留应用层，新增 Kafka → HDFS → Hive → Spark → FastAPI/ECharts 流水线。代码在 `bigdata/` 与 `infra/`，架构、事件契约、成员分工见 `docs/bigdata/`。当前处于 Phase 0（事件契约、资源配置档位、环境体检），后续阶段按 `docs/bigdata/runbook.md` 的阶段表推进。

## 常用命令

所有命令在仓库根目录执行，配置路径是相对 CWD 的。

```bash
# 安装依赖（uv 会自动准备 Python 与 .venv）
uv sync

# 正常运行（采集 → 筛选 → 报告 → 推送）
uv run python -m trendradar

# 诊断 / 调度状态 / 通知连通性测试
uv run python -m trendradar --doctor
uv run python -m trendradar --show-schedule
uv run python -m trendradar --test-notification
```

### Python 测试（unittest，非 pytest）

```bash
# Windows 控制台默认 GBK，doctor 相关测试需要 UTF-8
PYTHONIOENCODING=utf-8 uv run python -m unittest discover -s tests -v
uv run python -m unittest tests.test_frequency -v          # 单个模块
uv run python -m unittest tests.test_frequency.GlobalFilterTests.test_global_filter_supports_regular_expressions -v
```

### 大数据流水线（`bigdata/`）

```bash
# 环境体检（Windows 上缺少 Hadoop 命令属正常）
uv run python -m bigdata.tools.doctor --profile medium-20g

# 安装大数据可选依赖（Kafka / jieba / FastAPI 等；PySpark 由 VM 的 Spark 提供）
uv sync --extra bigdata

# Producer：SQLite → 事件（dry-run / file / kafka）
uv run python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink dry-run

# 历史回放（演示实时窗口）
uv run python -m bigdata.tools.replay --db output/news/2025-12-27.db --rate 30 --sink file

# VM 常驻服务 / 定时任务
systemctl status trendradar-ingest trendradar-realtime trendradar-api
systemctl list-timers --all | grep trendradar
```

资源档位在 `infra/profiles/`；VM 规格、端口与阶段状态见 `docs/bigdata/runbook.md`。

### MCP Server

```bash
uv run python -m mcp_server.server                         # 默认 stdio
uv run python -m mcp_server.server --transport http --host 0.0.0.0 --port 3333
```

### 配置编辑器（`editor/`）

```bash
cd editor
npm ci
npm run dev             # Vite 开发服务器，http://localhost:5178
npm test                # node --experimental-strip-types --test src/lib/__tests__/*.test.ts
npm run test:components # jsdom 组件回归测试
npm run build           # tsc --noEmit + vite build + SEO/GEO 资源生成 → dist/
npm run build:single    # 单文件版 → dist-single/（EDITOR_SINGLE_FILE=true）
npm run verify          # 校验构建产物、SEO/GEO 不变量
```

### Docker（在 `docker/` 目录执行）

```bash
cd docker
docker compose up -d                  # 使用 wantcat/trendradar:latest 与 trendradar-mcp
docker compose build && docker compose up -d   # 本地构建（改用 docker-compose-build.yml）
docker compose up -d trendradar-mcp   # 仅启动 MCP 服务
```

Windows 快捷脚本：`setup-windows.bat`（安装依赖）、`start-http.bat`（以 HTTP 模式启动 MCP）；macOS/Linux 对应 `setup-mac.sh`、`start-http.sh`。

## 运行时架构

主链路在 `trendradar/__main__.py` 的 `NewsAnalyzer`：

```
load_config() → AppContext → Scheduler.resolve()
  → 采集（热榜 / RSS / 联网搜索）
  → 写入存储（SQLite + 可选 TXT/HTML 快照）
  → 筛选（keyword 或 ai）
  → 生成报告（HTML + 推送内容）
  → NotificationDispatcher 多渠道推送
```

### 1. 配置与调度

- `config/config.yaml` 是主配置；`trendradar/core/loader.py` 把它拍平成**全大写键**的 dict，并让环境变量覆盖 YAML（例如 `TIMEZONE`、`AI_API_KEY`、`S3_*`、`STORAGE_BACKEND`）。业务代码应通过 `load_config()` / `AppContext` 读取，不要在各模块里直接解析 YAML。
- `config/timeline.yaml` 定义时间段预设（`always_on`、`morning_evening`、`office_hours`、`night_owl`、`custom`）。`trendradar/core/scheduler.py` 将其与 `schedule.preset` 合成 `ResolvedSchedule`，决定当前时刻是否采集、分析、推送，以及报告模式（daily / current / incremental）、是否联网搜索、使用哪个关键词/搜索文件。
- 自定义配置文件支持短文件名查找：关键词 → `config/custom/keyword/`，搜索主题 → `config/custom/search/`，AI 提示词 → `config/custom/ai/`。
- 中英文配置成对存在（如 `config.yaml` / `config.en.yaml`、`frequency_words.txt` / `frequency_words.en.txt`）；改语义时要同步两份，编辑器也直接读取这些文件。

### 2. 采集

- `trendradar/crawler/fetcher.py`：从 newsnow API（默认 `https://newsnow.busiyi.world/api/s`）抓热榜；支持重试、代理，并用 `expected_domain` 校验返回链接的 HTTPS 与域名。
- `trendradar/crawler/rss/`：feedparser 抓 RSS/Atom，带请求间隔与新鲜度过滤（`max_age_days`）。
- `trendradar/crawler/search/`：联网搜索。`search_queries.txt` 用空行分隔多个主题；`providers/deepseek.py` 负责调用；`query_rewriter.py` 支持 `smart` 模式；`fetcher.py` 执行本地 5 步质量漏斗（排除词/域名、时效、质量分、权威度、截断）。
- 各数据源都是独立的“总开关 + 调度开关”双重控制：`config.yaml` 的 `enabled` 优先，关闭后调度也无法开启。

### 3. 存储

- `trendradar/storage/manager.py` 选择后端：`auto` 时 GitHub Actions 且配置了远程 → `remote`，否则 `local`。远程为 S3 兼容协议（R2/OSS/COS/S3/MinIO），走 boto3，下载当天 SQLite 合并后再上传。
- 本地布局：`output/news/YYYY-MM-DD.db`、`output/rss/YYYY-MM-DD.db`、`output/search/YYYY-MM-DD.db`；TXT/HTML 快照在 `output/txt/{date}/`、`output/html/{date}/`。
- 表结构在 `trendradar/storage/*.sql`；数据模型（`NewsItem`、`RSSItem`、`SearchItem`）在 `trendradar/storage/base.py`。热榜以 `url + platform_id` 去重，RSS 以 `url/guid + feed_id` 去重。
- 支持启动时从远程拉取最近 N 天数据，以及按保留天数清理本地/远程数据。

### 4. 筛选与分析

- keyword 模式：`trendradar/core/frequency.py` 解析 `frequency_words.txt`——空行分隔词组，`[GLOBAL_FILTER]` 定义全局过滤，`+词` 表示必须词，`!词` 表示排除词，`@数字` 限制展出条数，支持 `/正则/`。`core/analyzer.py` 按排名、出现频次、高排名占比计算权重并统计。
- AI 模式：`filter.method: ai` 时走 `ai/filter_pipeline.py`（兴趣描述 → 标签提取 → 批量分类 → 结果缓存，提示词在 `config/ai_filter/`）。
- AI 分析/翻译：`trendradar/ai/`，统一 LiteLLM 客户端；提示词文件用 `[system]` / `[user]` 分段，由 `prompt_loader.py` 加载。`max_news_for_analysis` 等配置直接影响 token 成本。

### 5. 报告

- `trendradar/report/generator.py` 准备数据并写出 HTML：时间戳快照 `output/html/{date}/{time}.html`、`output/html/latest/{mode}.html`、`output/index.html`，以及仓库根目录 `index.html`（生成的展示入口，不要当源码手改）。
- `trendradar/report/html.py` 负责渲染；区域顺序由 `display.region_order` 控制，默认 `hotlist → rss → web_search → new_items → standalone → ai_analysis`。
- 三种报告模式：`daily`（当日汇总）、`current`（当前榜单）、`incremental`（仅新增，零重复）。

### 6. 通知

- `trendradar/notification/dispatcher.py` 统一分发；同一渠道可用 `;` 配置多个账号，默认每渠道最多 3 个（`MAX_ACCOUNTS_PER_CHANNEL`）。
- `splitter.py` 按渠道字节上限分批（内置飞书、钉钉、ntfy 与通用默认值），`renderer.py` 渲染飞书/钉钉专用格式，`senders.py` 实现 9 个渠道发送；`formatters.py` 做 Markdown 降级/转换。开启 `ai_translation` 时先翻译再发送。

### 7. MCP Server

- `mcp_server/server.py` 用 FastMCP 注册 30+ 工具与 5 个 resource（平台、RSS、关键词、搜索主题、可用日期）。工具实现分布在 `mcp_server/tools/`，数据读取经 `mcp_server/services/`（SQLite 解析 + 缓存）。
- stdio 模式下 stdout 是 JSON-RPC 通道，启动 banner 必须走 stderr（`run_server` 已处理）。
- 有副作用的工具：`trigger_crawl`（临时爬取）、`sync_from_remote`（拉取远程数据）、`send_notification`（真实推送）；调用前确认意图。

### 8. 配置编辑器

- `editor/src/lib/defaults.ts` 在构建时以 `?raw` 导入 `config/*` 与 `version_configs`，因此编辑器构建依赖仓库配置文件的当前内容。
- 七类可编辑文件：`config.yaml`、`timeline.yaml`、`frequency_words.txt`、`search_queries.txt`、`ai_interests.txt`、`ai_analysis_prompt.txt`、`ai_translation_prompt.txt`。
- 状态集中在 `editor/src/store/editor-store.tsx`（React Context + localStorage 草稿/快照）；`lib/yaml-doc.ts`、`lib/yaml-fields.ts` 负责 YAML 源码与表单的双向定位；`lib/validator.ts` 做健康检查；`lib/remote-sync.ts` 可从 GitHub / jsdelivr 拉取上游模板；`i18n/` 提供中英及多语言界面。
- 工作流分为引导模式（Guided）和专业模式（Pro），阶段元数据在 `lib/workflow-stages.ts`。

### 9. 部署与 CI

- `.github/workflows/crawler.yml`：每小时定时跑 `uv run python -m trendradar`，带 7 天试用期检查与 Cloudflare Pages 可选部署。
- `.github/workflows/deploy-editor.yml`：编辑器测试、构建、校验后发布 GitHub Pages。
- `docker/entrypoint.sh` 用 supercronic 跑 cron（`CRON_SCHEDULE`、`RUN_MODE=cron|once`），`docker/manage.py` 提供容器内 Web 服务器与手动执行；MCP 镜像见 `docker/Dockerfile.mcp`。

## 大数据扩展（`bigdata/`）

- **事件契约**：`bigdata/common/schema.py` 与 `docs/bigdata/event-contract.md` 必须同步；字段变更要提升 `SCHEMA_VERSION`。
- **配置**：`bigdata/common/settings.py` 只依赖标准库，通过环境变量读取；资源档位在 `infra/profiles/`，不要把内存/executor 参数硬编码进业务代码。
- **模块分工**：`ingest/`（A 采集接入）、`warehouse/`（C 数仓）、`streaming/`（D 实时）、`batch/`（E 批处理与 MLlib）、`serving/`（F API/大屏）、`tools/`（回放、体检）。
- **文档**：架构与数据流见 `docs/bigdata/architecture.md`，实测结果见 `docs/bigdata/results.md`，运维见 `docs/bigdata/runbook.md`；成员报告不纳入仓库，仅保留在本地 `.local/reports/`。
- **依赖边界**：`bigdata.common` 与 `bigdata.tools.doctor` 必须能在未安装 Spark/Kafka 依赖时导入；重依赖在 Phase 1 以可选依赖组引入。
- **当前状态**：VM 上全链路常驻：HDFS/YARN/Hive/Kafka/MySQL + `trendradar-ingest`/`trendradar-realtime`/`trendradar-api`；自动抓取默认每 5 分钟由 API 采集调度器执行（可在页面设 1/5/10/15/30/60 分钟）、DWD/DWS 每小时、ADS/ML 每 6 小时由 systemd timer 触发；实时新闻流 `rt_news_feed` 6,000+ 条，标题可跳原文；大屏在 `:8000`，10 秒轮询、1 秒页面时钟与每图倒计时，统计窗口支持最近 N 分钟或指定起止时间段；采集间隔可在页面设置，由 API 采集调度器执行；情感趋势优先源条目发布时间/更新时间、缺失回退首次获取；离线主题聚类保持离线（KMeans 8 簇 + LDA 8 主题，共 16 行）。

## 关键约定

- **时间**：一律使用 `trendradar/utils/time.py` 中带配置时区的函数，不要直接 `datetime.now()`；日期目录/文件名的格式也由这些函数统一。
- **配置键**：业务层使用 loader 产出的大写键（`PLATFORMS`、`RSS`、`AI`、`STORAGE`…），不要另造小写读取路径。
- **版本文件**：`version`（主程序）、`version_mcp`（MCP）、`version_configs`（每个配置文件一行 `文件名=版本`），并同步 `trendradar/__init__.py` 与 `mcp_server/__init__.py` 的 `__version__`。修改发行版配置的语义时，要提升对应文件头部注释里的版本号并更新 `version_configs`，否则编辑器和更新检查会判断失准。
- **测试**：Python 使用标准库 `unittest`，没有 pytest/ruff 等开发依赖；新增测试放 `tests/`。
- **生成物**：仓库根 `index.html` 和 `output/` 由运行产生；当前 `output/news/*.db` 已被 git 跟踪，跑爬虫会改动工作区，提交前注意区分代码与数据。
- **依赖**：版本固定在 `pyproject.toml` 与 `uv.lock`，新增依赖需同时更新锁文件。
- **文档**：改功能或配置时同步 `README.md` / `README-EN.md`；MCP 使用问题见 `README-MCP-FAQ.md`。

## 常见改动落点

| 需求 | 主要位置 |
|------|----------|
| 新增数据源 | `trendradar/crawler/` + `storage/*.sql` 与 backend + `report/` 区域 + `notification/splitter.py` + loader + 编辑器 |
| 新增通知渠道 | `notification/senders.py`、`dispatcher.py`、`splitter.py` 批次大小、loader、配置双份 |
| 新增 MCP 工具 | `mcp_server/tools/` 实现 + `mcp_server/server.py` 的 `@mcp.tool` 包装 |
| 新增配置项 | `config.yaml` / `config.en.yaml` + `core/loader.py` + `context.py` + 编辑器 `lib/types.ts`、`lib/defaults.ts`、对应 Section + `version_configs` |
| 调整报告展示 | `report/html.py`、`report/generator.py`、`display.region_order` 配置 |
| 调整调度行为 | `config/timeline.yaml`、`core/scheduler.py` |
