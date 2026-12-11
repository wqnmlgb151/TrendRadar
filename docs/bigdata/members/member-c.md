# 成员 C：数仓分层与 Hive

## 摘要

把 Kafka 中的事件按 ODS → DWD → DWS → ADS 分层落 Hive：ODS 保留原始观测，DWD 按 `event_id` 去重并解析时间，DWS 做平台/关键词/情感的小时级汇总，ADS 承载报表与挖掘结果。分区以 `dt` 为主，ODS 额外按 `hr` 分区。

## 1. 分层设计

| 层 | 表 | 粒度 | 分区 |
|----|----|------|------|
| ODS | `ods_news_event` | 原始事件 | `dt`, `hr` |
| DWD | `dwd_news_detail` | 去重后观测 | `dt` |
| DWS | `dws_platform_hourly` | 平台 × 小时 | `dt` |
| DWS | `dws_keyword_hourly` | 关键词 × 小时 | `dt` |
| DWS | `dws_sentiment_hourly` | 平台 × 情感 × 小时 | `dt` |
| ADS | `ads_*` | 报表/聚类 | `dt`（主题表额外 `method`） |

ODS 与 DWD 均为 Parquet 外部表，数据路径在 `hdfs:///warehouse/trendradar.db/`；Hive 只管理元数据，删表不删数据。

## 2. 入库与清洗

- `ingest_ods.py`：Spark Structured Streaming 读 Kafka，解析 JSON，按 `dt/hr` 写 Parquet，`foreachBatch` 后 `MSCK REPAIR TABLE`；checkpoint 在 HDFS。
- `build_dwd.py`：`row_number() over (partition by event_id order by ingest_ts desc)` 取最新一条，解析 `event_time` 为 TIMESTAMP，动态分区覆盖 `dt`。
- `build_dws.py`：从 DWD 生成三张 DWS；平台表统计事件数、独立标题数、平均排名、三分类情感；关键词表 explode `tokens`；情感表按平台/标签计数。

## 3. 实测结果

| 表 | 行数 / 说明 |
|----|-------------|
| ODS | 5,598，2025-12-27 的 21 个小时分区 |
| DWD | 5,598，`event_time` 空值 0 |
| DWS 平台 | 230 |
| DWS 关键词 | 29,427 |
| DWS 情感 | 541 |

平台 Top：百度/抖音/微博/今日头条/bilibili 各 660 条观测，知乎/澎湃 440，财联社 286，凤凰 264，华尔街见闻 210。

批量定时任务已验证：手动触发 `trendradar-batch.service` 处理 2026-12-11 数据，DWS 产出平台 1 / 关键词 105 / 情感 2（当天只有实时微博 30 条进入 ODS）。

> 660 是“抓取观测条数”，不是热度：当天 22 轮抓取 × 每轮 30 条。独立新闻数是 633–640 不等。大屏已改为“各平台最近窗口事件数”，避免把观测数当热度。

## 4. 一个真实的分区覆盖问题

KMeans 与 LDA 最初都写同一张 `ads_topic_cluster`，且都按 `dt` 覆盖，后跑的 LDA 把 KMeans 分区覆盖了（Hive 只剩 5 行，MySQL 有 9 行）。

修复：主题表改为 `PARTITIONED BY (dt, method)`，两个作业分别 `partitionBy("dt","method")`，动态分区覆盖只影响自己的 `method` 分区；同时确认 `spark.sql.sources.partitionOverwriteMode=dynamic`。修复后 Hive 为 KMeans 4 行 + LDA 5 行。

## 5. 优化实验设计

| 实验 | 变量 | 指标 |
|------|------|------|
| 分区裁剪 | 带/不带 `dt` 条件 | 扫描字节数、耗时 |
| 数据倾斜 | 热门平台放大 10 倍 | 最长 task 时间、shuffle 读写 |
| 倾斜治理 | 加盐 / AQE skew join | 任务时间方差 |
| 小文件 | 合并前后 | 文件数、NameNode 内存、查询耗时 |
| 存储格式 | Text vs Parquet | 压缩率、扫描耗时 |

上述实验尚未全部跑完，报告可把它们列为“下一步实验”。

## 6. 局限与改进

- 当前 DWD/DWS 采用每小时批处理，实时性由 D 的流任务承担；
- 关键词含“为什么”等噪声，需要补停用词后重算；
- 小文件合并、倾斜治理还未落地；
- ADS 报表目前按 `dt` 覆盖，历史日期需要保留时要注意分区覆盖范围。

## 7. 复现

```bash
spark-sql -f bigdata/warehouse/ddl/ods.sql
spark-sql -f bigdata/warehouse/ddl/dwd.sql
spark-sql -f bigdata/warehouse/ddl/dws.sql
spark-sql -f bigdata/warehouse/ddl/ads.sql

bash infra/scripts/run_ods.sh --once
bash infra/scripts/run_batch.sh 2025-12-27
bash infra/scripts/run_ads.sh 2025-12-27
```
