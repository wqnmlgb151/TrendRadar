# 热点舆情大数据平台架构

## 1. 目标

在 TrendRadar 之上补齐一条可演示、可实验、可写报告的大数据流水线：

- 保留应用层：热榜 / RSS / 联网搜索采集、HTML 报告、多渠道推送。
- 新增数据层：Kafka 缓冲、HDFS 存储、Hive 数仓、Spark 批流处理、MySQL 服务库。
- 新增展示层：FastAPI + ECharts 大屏。
- 六个成员各负责一段，形成六份可独立答辩的报告。

## 2. 总体数据流

```
┌──────────────────────┐
│ TrendRadar 应用层     │  采集 / 报告 / 推送（保持可合并上游）
│ trendradar/           │
└──────────┬───────────┘
           │ output/news/YYYY-MM-DD.db
           ▼
┌──────────────────────┐
│ A: Producer           │  读 SQLite → 标准化事件 → 情感/分词
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ Kafka                 │  trendradar.news.raw（2 分区，保留 3 天）
└──────┬───────────┬───┘
       │           │
       ▼           ▼
┌────────────┐  ┌──────────────────────────┐
│ C: ODS 入库 │  │ D: 实时窗口分析           │
│ Kafka→HDFS │  │ 5 分钟窗口 / 1 分钟滑动   │
│ →Hive ODS  │  │ 热词 + 情感极性           │
└─────┬──────┘  └────────────┬─────────────┘
      │                      │
      ▼                      ▼
┌────────────┐          ┌──────────────┐
│ C: DWD/DWS │          │ MySQL 实时表  │
│ 清洗/去重/  │          └──────┬───────┘
│ 小时汇总    │                 │
└─────┬──────┘                 │
      ▼                        │
┌────────────┐                 │
│ E: 批处理   │                 │
│ SQL + MLlib│                 │
│ → ADS      │                 │
└─────┬──────┘                 │
      ▼                        ▼
┌──────────────────────────────────────┐
│ MySQL trendradar_serving（ADS 镜像）  │
└──────────────────┬───────────────────┘
                   ▼
┌──────────────────────────────────────┐
│ F: FastAPI + ECharts 大屏             │
│ + 保留 TrendRadar 原生报告/推送入口    │
└──────────────────────────────────────┘
```

## 3. 组件与版本

| 组件 | 版本 | 说明 |
|------|------|------|
| TrendRadar | 6.12.x | 应用层，Python 3.12 + uv |
| Kafka | 3.7.x | KRaft 单节点，无 ZooKeeper |
| Hadoop HDFS / YARN | 3.3.6 | 伪分布式，单 VM |
| Hive | 3.1.3 | Metastore + 可选 HiveServer2 |
| Spark | 3.5.3（hadoop3） | Structured Streaming + SQL + MLlib |
| MySQL | 8.0 | Metastore 与 serving 两个库 |
| FastAPI / Uvicorn | 0.115 / 0.30+ | 查询服务 |
| ECharts | 5.x | 本地静态资源，单页大屏 |
| JDK | 11 | Hadoop / Spark / Hive 运行时 |
| Python（PySpark） | 3.11 | 与 TrendRadar 的 3.12 隔离 |

## 4. HDFS 目录

```
/trendradar/raw/news/dt=YYYY-MM-DD/hr=HH/      # ODS 原始 Parquet
/warehouse/trendradar.db/ods_news_event/        # Hive 外部表
/warehouse/trendradar.db/dwd_news_detail/
/warehouse/trendradar.db/dws_platform_hourly/
/warehouse/trendradar.db/dws_keyword_hourly/
/warehouse/trendradar.db/dws_sentiment_hourly/
/warehouse/trendradar.db/ads_*/
/checkpoints/streaming/ods_ingest/
/checkpoints/streaming/realtime_analytics/
/tmp/spark/
```

- 默认复制因子 2（medium-20g），单机双 DataNode 用于故障实验。
- 块大小 128 MB；小文件由 `warehouse/maintenance.py` 定时合并。

## 5. 数仓分层

| 层 | 表 | 粒度 | 分区 |
|----|----|------|------|
| ODS | `ods_news_event` | 原始事件 | `dt`, `hr` |
| DWD | `dwd_news_detail` | 去重后观测 | `dt` |
| DWS | `dws_platform_hourly` | 平台 × 小时 | `dt` |
| DWS | `dws_keyword_hourly` | 关键词 × 小时 | `dt` |
| DWS | `dws_sentiment_hourly` | 平台 × 情感 × 小时 | `dt` |
| ADS | `ads_hot_keyword_topn` | 热词 TopN | `dt` |
| ADS | `ads_sentiment_trend` | 情感趋势 | `dt` |
| ADS | `ads_platform_activity` | 平台活跃度 | `dt` |
| ADS | `ads_topic_cluster` | 离线主题聚类（KMeans 8 簇 / LDA 8 主题，共 16 行） | `dt`, `method` |

## 6. 实时与离线分工

| 任务 | 负责人 | 触发 | 输出 |
|------|--------|------|------|
| ODS 入库 | C | 常驻流式 | HDFS / Hive ODS |
| DWD / DWS | C | 每小时批处理 | Hive |
| 实时热词 / 情感 / 新闻流 | D | 常驻流式，5 分钟窗口；新闻流旁路写入 `rt_news_report_time`（优先源发布时间，缺省 updatedTime） | MySQL 实时表；趋势 API 用源报道时间 |
| 实时新闻流 | D | 常驻流式，单条事件 upsert | MySQL `rt_news_feed` |
| 自动抓取 | A | API 内置采集调度器，默认 5 分钟，可页面配置 | Kafka |
| DWD / DWS 批处理 | C | `trendradar-batch.timer` 每小时 | Hive DWD/DWS |
| 离线报表 / 聚类 | E | `trendradar-ml.timer` 每 6 小时 | Hive ADS + MySQL 镜像 |
| 大屏 / API | F | 常驻服务，10 秒轮询；支持自定义查询窗口、采集间隔、主题与中英文切换 | 浏览器（新闻标题可跳原文） |

## 7. 资源配置档位

| 档位 | VM | Spark executor | HDFS | 适用 |
|------|----|----------------|------|------|
| `small-16g` | 16 GB / 6 vCPU | 1 × 2500m | 1 DN，复制 1 | 流批错峰，最低可跑 |
| `medium-20g` | 20 GB / 8 vCPU | 1 × 3g | 2 DN，复制 2 | 默认，流 + 轻批 |
| `large-32g` | 32 GB / 12 vCPU | 2 × 6g | 3 DN，复制 3 | 独立服务器，容错实验 |

档位文件在 `infra/profiles/`；`python -m bigdata.tools.doctor` 会给出推荐档位与不匹配警告。

## 8. 不在本期范围

- Flink、Iceberg / Delta Lake、Presto / Trino。
- 多租户、登录鉴权、HTTPS。
- 真正的多节点 HA（报告中给出 3 节点方案与容量规划即可）。
- 实时反向写入 TrendRadar 推送链路（作为后续扩展）。
