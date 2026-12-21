# 热点舆情大数据平台：全流程拆解与原理分析

> 本文按数据实际流经的顺序拆解系统：从 TrendRadar 采集、Kafka 缓冲、HDFS/Hive 数仓、Spark 批流计算，到 MySQL 服务库和 ECharts 大屏，并解释每个阶段的设计原理、关键参数与失败边界。

## 1. 全链路总览

```text
TrendRadar 采集（热榜 / RSS / 联网搜索）
        │  SQLite: output/news/YYYY-MM-DD.db
        ▼
Producer（事件标准化、情感、分词、水位）
        │  JSON
        ▼
Kafka（trendradar.news.raw，2 分区）
        │
        ├──────────────────────────────┐
        ▼                              ▼
Spark ODS 入库                  Spark Structured Streaming
（30 秒微批，HDFS Parquet）      （5 分钟窗口 / 1 分钟滑动）
        │                              │
        ▼                              ├── rt_hotword_window
Hive ODS（dt + hr 分区）              ├── rt_sentiment_window
        │                              └── rt_news_feed
        ▼                                      │
Spark DWD（event_id 去重）                     │
        ▼                                      │
Spark DWS（平台 / 关键词 / 情感小时汇总）       │
        ▼                                      │
Spark SQL + MLlib（ADS 报表、KMeans、LDA）      │
        │                                      │
        ▼                                      ▼
Hive ADS  ────────────────→  MySQL trendradar_serving
                                      │
                                      ▼
                              FastAPI 查询服务
                                      │
                                      ▼
                              ECharts 大屏
```

系统有两条并行链路：

- **批处理链路**：追求可追溯、可重算、适合离线报表与挖掘。
- **实时链路**：追求低延迟，服务大屏的热词、情感和新闻流。

两条链路共享同一个事件契约和 Kafka 数据源，但各自维护消费位点与输出表。

---

## 2. 阶段拆解

### 2.1 采集层：TrendRadar

TrendRadar 负责多源采集：

- 热榜：通过 newsnow API 获取各平台榜单；
- RSS：feedparser 抓取订阅源；
- 联网搜索：按 `search_queries.txt` 的主题调用搜索接口。

热榜结果按天写入 SQLite：

```text
output/news/YYYY-MM-DD.db
  ├─ platforms       平台注册表（id / name）
  ├─ news_items      标题、平台、URL、首次/最后抓取时间、抓取次数
  └─ rank_history    每次抓取的排名观测（news_item_id / rank / crawl_time）
```

`rank_history` 是“观测流水”，同一标题每轮抓取都会新增一行；这为后续实时窗口和排名趋势提供了时间序列。

### 2.2 事件接入：Producer

Producer 采用旁路读取，不修改 TrendRadar 主流程：

1. 选择当天 SQLite；
2. 以 `rank_history.id` 为水位，只读取新增观测；
3. 把 `HH-MM` 转成 `HH:MM`，再与日期、时区拼成 ISO 时间；
4. 生成稳定 `event_id`；
5. 计算情感与分词；
6. 写入 Kafka（或 dry-run / JSONL）。

事件 ID：

```text
event_id = sha1(platform_id | url | title | event_time | rank)
```

同一观测重复投递时 ID 相同，供 DWD 去重；时间或排名变化视为新观测。

事件契约核心字段：

| 字段 | 作用 |
|------|------|
| `event_id` | 幂等键 |
| `event_time` | 事件时间，带时区 |
| `platform_id/name` | 平台身份 |
| `title/url/rank` | 业务内容 |
| `sentiment` | 词典情感：label / score / method |
| `tokens` | 分词结果，供实时热词和 DWS 使用 |
| `ingest_ts` | Producer 写入时间 |

情感使用可解释词典法：正向/负向词命中后归一化到 `[-1,1]`，前 4 个字符内出现否定词则翻转极性。优点是离线、稳定、零 API 成本；局限是反讽和领域词覆盖有限。

### 2.3 消息层：Kafka

| 项 | 设计 |
|----|------|
| Topic | `trendradar.news.raw` |
| 分区 | 2 |
| Key | `platform_id`，保证同平台有序 |
| 保留 | 72 小时 |
| 死信 | `trendradar.news.dlq` |
| 模式 | KRaft 单节点，无 ZooKeeper |

Kafka 的作用不是“存数据”，而是：

- **解耦**：采集与分析互不阻塞；
- **缓冲**：下游短暂故障时消息不丢；
- **回放**：可以从较早 offset 重算实时窗口或补 ODS。

### 2.4 ODS 入库：Kafka → HDFS → Hive

`bigdata/warehouse/ingest_ods.py` 使用 Spark Structured Streaming：

1. 订阅 Kafka；
2. 用 `from_json` 按事件 schema 解析；
3. 按 `dt`（日期）和 `hr`（小时）分区写 Parquet；
4. 每个微批后执行 `MSCK REPAIR TABLE` 刷新 Hive 分区；
5. checkpoint 写 HDFS，记录消费位点。

关键参数：

```text
trigger = 30 seconds
maxOffsetsPerTrigger = 1000
checkpoint = hdfs:///checkpoints/streaming/ods_ingest
```

原理：

- **微批**：Structured Streaming 把流切成小批，兼顾吞吐与延迟；
- **checkpoint**：保存 offset 与状态，重启后从断点继续；
- **分区写**：按 `dt/hr` 目录组织，Hive 只扫描需要的分区；
- **外部表**：Hive 只管理元数据，删除表不会删除 HDFS 数据。

### 2.5 DWD：去重与标准化

`build_dwd.py` 从 ODS 读取：

```sql
row_number() over (
  partition by event_id
  order by ingest_ts desc
) as rn
```

只保留 `rn = 1` 的记录，实现按事件 ID 去重；同时把字符串时间转成 `TIMESTAMP`，按 `dt` 动态覆盖分区。

为什么去重放在 DWD：

- ODS 保留原始观测，便于追溯；
- DWD 是对外可信的明细层；
- Kafka/Streaming 的 at-least-once 语义会在 ODS 产生重复，DWD 负责收敛。

### 2.6 DWS：小时级汇总

`build_dws.py` 生成三张表：

| 表 | 维度 | 指标 |
|----|------|------|
| `dws_platform_hourly` | dt / hr / 平台 | 事件数、独立标题数、平均排名、情感分布 |
| `dws_keyword_hourly` | dt / hr / 平台 / 关键词 | 提及次数 |
| `dws_sentiment_hourly` | dt / hr / 平台 / 情感 | 事件数 |

关键词来自 DWD 的 `tokens` 数组，使用 `explode` 展开后聚合。

DWS 的价值是把“明细”变成“可复用的中间层”，ADS 报表和 MLlib 不需要反复扫描 DWD。

### 2.7 ADS 与 MLlib

`report_sql.py` 生成：

- 平台活跃度；
- 关键词 TopN；
- 情感趋势。

`ml_kmeans.py`：

```text
tokens → CountVectorizer → IDF → KMeans
k = 2..12 评估轮廓系数；离线输出 k=8（可传 --k）
```

最新分区 `2026-12-21` 输出 8 个簇，轮廓系数 -0.1169；簇规模为 984 条主簇 + 7 个各 4 条小簇，说明公共高频词主导特征空间的问题仍然存在。旧分区 `2025-12-27` 保留 best k=4、轮廓系数 0.3787 的结果。

`ml_lda.py`：

```text
tokens → CountVectorizer → LDA(k=8)
```

最新分区实测 `log_perplexity = 8.6428`，主题比 KMeans 更可解释；主题表仍由 `trendradar-ml.timer` 离线更新。

主题表使用 `dt + method` 双分区：

- KMeans 与 LDA 各自覆盖自己的 `method` 分区；
- 避免后跑的作业把前一个算法的结果覆盖。

### 2.8 实时链路：Spark Structured Streaming

`realtime_analytics.py` 同时维护三个输出：

1. 热词：`explode(tokens)` 后按窗口 + 平台 + 关键词计数；
2. 情感：按窗口 + 平台 + 情感标签计数；
3. 新闻流：保留单条事件，按 `event_id` 写入 `rt_news_feed`。

窗口参数：

```text
窗口长度 = 5 分钟
滑动步长 = 1 分钟
水位线 = 10 分钟
触发间隔 = 30 秒
maxOffsetsPerTrigger = 1000
```

原理：

- **事件时间**：按 `event_time` 而不是处理时间聚合，迟到数据可被正确归窗；
- **水位线**：允许一定迟到，超过水位线的数据被丢弃；
- **滑动窗口**：同一事件会出现在多个窗口中，所以查询时必须去重或取对齐窗口；
- **checkpoint**：保存 offset、窗口状态和聚合状态，重启后恢复。

### 2.9 大屏查询：非重叠窗口

如果直接对 1 分钟滑动的 5 分钟窗口求和，同一事件会被重复计入多次。API 查询因此只取 5 分钟对齐窗口：

```sql
WHERE window_end > (SELECT MAX(window_end) FROM rt_hotword_window) - INTERVAL %s MINUTE
  AND MOD(MINUTE(window_end), 5) = 0
GROUP BY keyword
```

这样每个 5 分钟桶只统计一次，滚动累计值随新抓取增长，而不是被滑动窗口放大。

### 2.10 服务层：FastAPI + MySQL

MySQL 保存两类结果：

- 实时表：`rt_hotword_window`、`rt_sentiment_window`、`rt_news_feed`、`rt_news_report_time`（新闻源报道/更新时间旁路）；
- ADS 镜像：`ads_platform_activity`、`ads_keyword_topn`、`ads_sentiment_trend`、`ads_topic_cluster`。

FastAPI 只读 MySQL，不直接访问 Spark/Hive：

- 实时接口：热词、关键词、平台、情感趋势、新闻流；
- 离线接口：平台报表、关键词 TopN、情感趋势、主题聚类；
- 健康接口：各表行数。

所有写 MySQL 的地方都使用主键 upsert：

```sql
INSERT INTO ... VALUES (...)
ON DUPLICATE KEY UPDATE ...
```

这是 at-least-once 语义下的幂等收敛手段。

### 2.10.1 源报道时间旁路

热榜平台多数不提供逐条文章发布时间。`source_crawler` 从 NewsNow 响应中读取条目 `extra.date`（如 ifeng）和源级 `updatedTime`，写入 MySQL `rt_news_report_time`：

- 有 `extra.date` 时使用条目发布时间（`item_published`）；
- 否则使用 NewsNow 源更新时间 `updatedTime`（`source_updated`）；
- 两者都没有时 API 回退到该热点首次获取时间。

`/api/realtime/sentiment-trend` 左连接该表，按报道时间聚合并补齐时间轴；离线批处理与 Kafka 事件契约不变，旁路表写入失败不影响采集主链路。

### 2.11 展示层：ECharts

大屏由单页 HTML + 本地 ECharts 资源组成：

- KPI：热词、情感、新闻流、平台、主题行数；
- 实时新闻流：标题可点击原文，支持平台/情感/关键词筛选；
- 热词 / 关键词 / 平台 / 情感趋势：支持“最近 N 分钟”或“指定起止时间段”统计窗口；
- 每张图右侧显示 10 秒刷新倒计时；
- 页面时钟每秒跳动，数据每 10 秒轮询；
- 主题聚类标注为离线结果，避免误认为实时。

前端不直接访问 Spark，所有查询走 FastAPI；接口无状态，可水平扩展。

---

## 3. 关键原理

### 3.1 事件时间与处理时间

- **处理时间**：作业处理到这条数据的时刻，简单但受延迟影响；
- **事件时间**：数据本身携带的时间，能正确处理乱序和迟到。

本项目统一使用 `event_time`，窗口、水位线、趋势都基于事件时间。

### 3.2 窗口与水位线

5 分钟窗口、1 分钟滑动意味着：

- 每个事件会进入最多 5 个窗口；
- 窗口结果会随水位线推进而“最终确定”；
- 查询历史窗口时应只取对齐窗口，或明确接受重复计数。

水位线 10 分钟表示：事件时间超过当前最大事件时间 10 分钟的数据会被丢弃。

### 3.3 At-least-once 与幂等

Kafka → Spark 的默认语义是 at-least-once：

- 故障恢复可能重复消费；
- 不能假设“每条只处理一次”。

系统用三层手段收敛：

1. `event_id` 稳定；
2. DWD 按 `event_id` 去重；
3. MySQL 按主键 upsert。

因此最终结果是幂等的，中间过程允许重复。

### 3.4 分区与裁剪

- ODS 按 `dt + hr` 分区；
- DWD/DWS 按 `dt` 分区；
- 主题表按 `dt + method` 分区。

查询时带分区条件可以只扫描相关目录，减少 I/O。Hive 外部表只管理元数据，数据仍在 HDFS。

### 3.5 资源与调度

YARN 上同时运行：

- ODS 入库流任务；
- 实时窗口流任务；
- 定时批处理与 ML 任务。

默认 AM 资源上限 0.1 时，第三个应用会一直 `ACCEPTED`；调到 0.5 后可以并行。批量作业使用 2 GB / 1 core，流任务使用 2 GB executor，避免把 12 GB 队列挤爆。

### 3.6 失败恢复

| 故障 | 恢复方式 |
|------|----------|
| Spark 流任务重启 | 从 HDFS checkpoint 恢复 offset 与状态 |
| YARN RM 重启 | 流任务重启后从 checkpoint 继续 |
| Kafka 短暂不可用 | 消息保留 72 小时，恢复后继续消费 |
| Hive 表分区缺失 | `MSCK REPAIR TABLE` |
| MySQL 写入重复 | 主键 upsert |

---

## 4. 数据模型

### 4.1 事件

```json
{
  "schema_version": 1,
  "event_id": "sha1(...)",
  "event_time": "2025-12-27T10:33:00+08:00",
  "crawl_date": "2025-12-27",
  "crawl_time": "10:33",
  "platform_id": "weibo",
  "platform_name": "微博",
  "title": "示例热点",
  "url": "https://example.com/1",
  "rank": 3,
  "sentiment": {"label": "neutral", "score": 0.0, "method": "lexicon-v1"},
  "tokens": ["示例", "热点"],
  "ingest_ts": "2025-12-27T10:33:05+08:00"
}
```

### 4.2 Hive 分层

| 层 | 表 | 分区 |
|----|----|------|
| ODS | `ods_news_event` | dt, hr |
| DWD | `dwd_news_detail` | dt |
| DWS | `dws_platform_hourly` / `dws_keyword_hourly` / `dws_sentiment_hourly` | dt |
| ADS | `ads_platform_activity` / `ads_keyword_topn` / `ads_sentiment_trend` / `ads_topic_cluster` | dt（主题额外 method） |

### 4.3 MySQL 实时表

| 表 | 主键 | 用途 |
|----|------|------|
| `rt_hotword_window` | window_start, window_end, platform_id, keyword | 热词 |
| `rt_sentiment_window` | window_start, window_end, platform_id, sentiment_label | 情感 |
| `rt_news_feed` | event_id | 单条新闻流 |

---

## 5. 调度与运维

| 任务 | 频率 | 实现 |
|------|------|------|
| 自动抓取 | 默认 5 分钟，可配置 | API 内置采集调度器 |
| ODS 入库 | 30 秒微批 | `trendradar-ingest.service` |
| 实时窗口/新闻流 | 30 秒微批 | `trendradar-realtime.service` |
| DWD/DWS | 每小时 :15 | `trendradar-batch.timer` |
| ADS/ML | 每 6 小时 :45 | `trendradar-ml.timer` |
| 大屏 API | 10 秒轮询 | FastAPI + ECharts |

服务由 systemd 管理，HDFS/YARN/Kafka/Hive/MySQL 均为常驻服务；健康检查脚本覆盖 HDFS、YARN、Kafka、Hive Metastore、MySQL 和 Spark SQL。

---

## 6. 性能与容量

- 初始真实数据 5,598 条，ODS Parquet 约 2.6 MB；
- HDFS 复制因子 2，实际占用约 5.2 MB；
- 实时新闻流从 5,598 条增长到 7,000+ 条（自动抓取持续写入）；
- Kafka 保留 72 小时，当前数据量远小于磁盘容量；
- 200 GB 单盘对课程数据充足，主要留给日志、checkpoint、Spark 临时文件。

单机双 DataNode 只能演示副本和进程故障，不能防磁盘故障；生产建议 3 节点、复制因子 3。

---

## 7. 局限与改进

1. **KMeans 不均衡**：公共高频词主导特征，需要停用词、特征加权、调整 k 或人工评估。
2. **关键词仍有噪声**：API 已过滤数字和部分通用词，但词典和停用词仍可完善。
3. **主题聚类是离线结果**：当前每 6 小时更新，不适合作为实时指标。
4. **自动抓取使用缓存热榜**：标题重复时 Top 词稳定，但滚动计数会持续增长。
5. **YARN 资源有限**：流任务与批量任务并存时需要降资源或错峰。
6. **单盘副本**：不防磁盘故障，生产需要多节点。

---

## 8. 复现命令

```bash
# 依赖
uv sync --extra bigdata

# 环境体检
uv run python -m bigdata.tools.doctor --profile medium-20g

# 事件干跑 / 写 Kafka
uv run python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink dry-run
uv run python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink kafka

# Hive DDL
spark-sql -f bigdata/warehouse/ddl/ods.sql
spark-sql -f bigdata/warehouse/ddl/dwd.sql
spark-sql -f bigdata/warehouse/ddl/dws.sql
spark-sql -f bigdata/warehouse/ddl/ads.sql

# 批量层
bash infra/scripts/run_ods.sh --once
bash infra/scripts/run_batch.sh 2025-12-27
bash infra/scripts/run_ads.sh 2025-12-27

# 实时层
bash infra/scripts/run_realtime.sh --once
bash infra/scripts/run_realtime.sh

# 大屏
bash infra/scripts/run_api.sh
```

---

## 9. 接口附录

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 服务与各表行数 |
| GET | `/api/config/collect` | 采集间隔、下次采集时间、调度状态 |
| POST | `/api/config/collect?interval_minutes=N` | 设置采集间隔（1–120 分钟，页面提供 1/5/10/15/30/60） |
| GET | `/api/realtime/news` | 新闻流，支持 platform/keyword/sentiment/minutes |
| GET | `/api/realtime/hotwords` | 热词，支持 minutes |
| GET | `/api/realtime/keywords` | 关键词，支持 minutes |
| GET | `/api/realtime/platforms` | 平台事件数，支持 minutes |
| GET | `/api/realtime/sentiment-trend` | 实时情感趋势，支持 minutes |
| GET | `/api/offline/platform-activity` | 离线平台报表 |
| GET | `/api/offline/keywords` | 离线关键词 TopN |
| GET | `/api/offline/sentiment-trend` | 离线情感趋势 |
| GET | `/api/offline/topics` | 离线主题聚类 |

实时热词/关键词/平台/趋势支持“最近 N 分钟”或“指定起止时间段”查询；热词和平台只取 5 分钟对齐窗口，趋势按源报道时间统计并补齐时间轴。
