<div align="center">

# 热点舆情大数据分析平台

面向热榜舆情的批流一体数据平台：多源采集、Kafka 缓冲、HDFS/Hive 数仓、Spark 批流处理、MySQL 服务库、FastAPI + ECharts 大屏。

**中文** | **[English](README-EN.md)**

</div>

## 项目简介

本项目基于 TrendRadar 的多源采集能力，构建从数据接入到可视化的完整链路。采集侧把热榜事件标准化后写入 Kafka；批处理侧完成 ODS/DWD/DWS 分层、ADS 报表与 MLlib 挖掘；流处理侧提供 5 分钟窗口热词、情感统计和可点击新闻流；服务侧通过 FastAPI 查询 MySQL，并由 ECharts 大屏展示。

## 核心能力

- **多源采集**：热榜、RSS、联网搜索统一转换为事件契约。
- **实时新闻流**：单条热点展示，标题可直接跳转原文，支持平台、情感、关键词筛选。
- **实时窗口**：5 分钟窗口、1 分钟滑动、10 分钟水位线，产出热词与情感统计。
- **离线数仓**：ODS / DWD / DWS / ADS 分层，Parquet + Hive 外部表。
- **报表与挖掘**：平台活跃度、关键词 TopN、情感趋势、KMeans 聚类、LDA 主题（离线主题 8 簇 + 8 主题，共 16 行）。
- **可视化**：FastAPI 查询服务 + ECharts 大屏，10 秒轮询、页面时钟 1 秒刷新。
- **主题切换**：极夜蓝 / 曜石黑 / 森系绿 / 赤霞红 / 纸墨浅色 5 套配色，选择结果本地记忆。
- **中英文切换**：中文 / English 双语文案，情感标签、筛选、图表、状态提示全部随语言切换并本地记忆。
- **情感趋势口径**：优先使用新闻源条目发布时间（如 ifeng `extra.date`），缺省使用 NewsNow 源更新时间 `updatedTime`，再回退首次获取时间；不按采集窗口重复统计。
- **统计窗口自定义**：支持“最近 N 分钟”或“指定起止时间段”（按天/时段，最长 366 天），选择本地记忆。
- **采集间隔可调**：大屏可设置后台采集间隔（1/5/10/15/30/60 分钟），即时调整抓取负荷；旧 systemd timer 停用，由 API 调度器接管。
- **运维**：systemd 常驻服务、定时抓取、批量调度、HDFS checkpoint。

## 系统架构

```text
TrendRadar（多源采集）
        ↓
     Producer
        ↓
      Kafka
   ┌────┴─────────────┐
   ↓                  ↓
Spark ODS 入库     Spark Streaming
   ↓                  ↓
HDFS / Hive         实时窗口 + 新闻流
ODS → DWD → DWS           ↓
   ↓                    MySQL
Spark SQL / MLlib         ↓
   ↓                  FastAPI
ADS → MySQL ───────→ ECharts 大屏
```

## 技术栈

| 层 | 组件 | 说明 |
|----|------|------|
| 接入 | TrendRadar + Producer | 热榜/RSS/搜索 → 统一事件 |
| 消息 | Kafka 3.7（KRaft） | 解耦、缓冲、可回放 |
| 存储 | HDFS 3.3 + Hive 3.1 | ODS/DWD/DWS/ADS、外部表 |
| 计算 | Spark 3.5 | Structured Streaming + SQL + MLlib |
| 服务 | MySQL 8 + FastAPI | 实时表、ADS 镜像、查询 API |
| 展示 | ECharts | 单页大屏、本地静态资源 |

## 快速开始

```bash
# 本机安装可选依赖
uv sync --extra bigdata

# 环境体检
uv run python -m bigdata.tools.doctor --profile medium-20g

# 本机事件干跑
uv run python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink dry-run
```

VM 集群部署、服务启停与数据节奏见 [`docs/bigdata/runbook.md`](docs/bigdata/runbook.md)。

## 目录结构

```text
bigdata/        # 采集接入、数仓、流处理、批处理/MLlib、FastAPI/ECharts
infra/          # Hadoop/Hive/Spark/Kafka/MySQL 配置、systemd、资源档位
docs/bigdata/   # 架构、事件契约、实测结果、运维手册、答辩 PPT
config/         # TrendRadar 原有配置
trendradar/     # TrendRadar 原有应用层
```

## 文档

- [系统架构与数据流](docs/bigdata/architecture.md)
- [实测结果与复现](docs/bigdata/results.md)
- [运维手册](docs/bigdata/runbook.md)
- [全流程拆解与原理分析](docs/bigdata/full-process.md)
- [数据全流程零基础讲解](docs/bigdata/data-flow-explained.md)
- [单文件答辩 PPT](docs/bigdata/defense.html)

## 版本

- `master`：工程项目展示分支。
- 里程碑标签：`bigdata-v0.1-scaffold` → `bigdata-v1.10.0`。

## 许可证与归属

本项目遵循 GPL-3.0，基于 [sansan0/TrendRadar](https://github.com/sansan0/TrendRadar) 的应用层扩展。大数据链路不修改 TrendRadar 原有采集、报告与推送逻辑。

## 与上游 TrendRadar 的关系

本项目复用 [TrendRadar](https://github.com/sansan0/TrendRadar) 的应用层与采集能力，在其外围实现大数据流水线。TrendRadar 原有功能、配置、多端部署与更新日志不再在本 README 重复；需要时请查看上游仓库文档及仓库内的 `config/`、`trendradar/` 代码。

