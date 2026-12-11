# 实测结果与演示（2026-12-11）

> 答辩 PPT：`docs/bigdata/defense.html`（单文件、纯静态、内嵌大屏截图，键盘左右翻页，可直接打印 PDF）。

## 1. 环境

| 项 | 值 |
|----|----|
| VM | Ubuntu 24.04.5，8 vCPU，约 20 GB 内存，200 GB 单盘 |
| JDK | OpenJDK 8 |
| Hadoop | 3.3.6（NameNode + 2 DataNode + YARN） |
| Hive | 3.1.3 Metastore（MySQL 8.0.46） |
| Spark | 3.5.3，Spark SQL + Structured Streaming + MLlib |
| Kafka | 3.7.2 KRaft，Topic 各 2 分区 |
| 应用 | `/opt/trendradar`，Python 3.12 + uv |
| 大屏 | FastAPI + ECharts，`http://192.168.147.154:8000/` |

## 2. 数据链路结果

### 批量层

| 表 | 行数 | 说明 |
|----|------|------|
| `trendradar.ods_news_event` | 5598 | 2025-12-27 的 21 个小时分区 |
| `trendradar.dwd_news_detail` | 5598 | 按 `event_id` 去重，`event_time` 空值 0 |
| `trendradar.dws_platform_hourly` | 230 | 平台 × 小时 |
| `trendradar.dws_keyword_hourly` | 29427 | 关键词 × 小时 |
| `trendradar.dws_sentiment_hourly` | 541 | 平台 × 情感 × 小时 |

平台事件量：百度/抖音/微博/今日头条/bilibili 各 660，知乎/澎湃各 440。
关键词 Top：美国 247、中国 240、为什么 118、男子 104、企业 103。

### ADS 与 MLlib

| 表 / 模型 | 结果 |
|-----------|------|
| `ads_platform_activity` | 11 个平台 |
| `ads_keyword_topn` | 50 个关键词 |
| `ads_sentiment_trend` | 63 行（小时 × 情感） |
| KMeans | k=2..6 轮廓系数：-0.2635 / 0.3744 / **0.3787** / 0.3593 / -0.2484，best k=4 |
| LDA | k=5，log_perplexity=7.4422 |
| `ads_topic_cluster` | KMeans 4 行 + LDA 5 行（Hive 按 dt+method 双分区） |

LDA 主题示例：中国/为什么/ai、特朗普/美国/商业、男子/停火/日本、河南/手机/女子、中国/美国/中方。

### 实时层

| 项 | 结果 |
|----|------|
| 初始一次性处理 | 5598 条事件，热词 152850 行、情感 2830 行、110 个窗口 |
| 窗口 | 5 分钟窗口、1 分钟滑动、10 分钟水位线 |
| 连续服务 | `trendradar-ingest`、`trendradar-realtime` 常驻 systemd |
| 实时实测 | 2026-12-11 16:54 抓取 30 条微博 → ODS `dt=2026-12-11/hr=16` → 实时窗口 `16:59`，MySQL 行数继续增长 |
| API | `:8000`，health 返回 152850 / 2830 / 11 / 9（初始） |

## 3. 演示入口

```bash
# 浏览器
http://192.168.147.154:8000/

# 服务状态
systemctl status hadoop-namenode hadoop-datanode hadoop-datanode2
systemctl status yarn-resourcemanager yarn-nodemanager
systemctl status hive-metastore kafka mysql
systemctl status trendradar-ingest trendradar-realtime trendradar-api

# 关键接口
curl http://192.168.147.154:8000/api/health
curl http://192.168.147.154:8000/api/realtime/hotwords?limit=10
curl http://192.168.147.154:8000/api/offline/topics
```

## 4. 复现顺序

```bash
# 1. 安装依赖（VM）
cd /opt/trendradar
uv sync --frozen --extra bigdata

# 2. 初始化 Hive 表
spark-sql -f bigdata/warehouse/ddl/ods.sql
spark-sql -f bigdata/warehouse/ddl/dwd.sql
spark-sql -f bigdata/warehouse/ddl/dws.sql
spark-sql -f bigdata/warehouse/ddl/ads.sql

# 3. 批量层（可在停止实时服务后运行）
bash infra/scripts/run_ods.sh --once
bash infra/scripts/run_batch.sh 2025-12-27
bash infra/scripts/run_ads.sh 2025-12-27

# 4. 实时层
bash infra/scripts/run_realtime.sh --once
# 或常驻：systemctl start trendradar-ingest trendradar-realtime

# 5. 大屏
bash infra/scripts/run_api.sh
```

## 5. 六名成员可引用结果

| 成员 | 可用结果 |
|------|----------|
| A 采集接入 | 5598 条事件；实时 30 条微博；事件契约、情感/分词、回放 |
| B 存储运维 | HDFS 2 DN/复制 2；YARN 12288 MB/6 vCore；systemd 服务清单；容量与故障实验 |
| C 数仓 | ODS/DWD/DWS 行数与分区；DWD 去重；`dt+method` 分区修正 |
| D 流处理 | 5 分钟窗口/1 分钟滑动/10 分钟水位线；152850 热词行、2830 情感行；实时 16:59 窗口 |
| E 批处理/ML | 平台/关键词/情感 ADS；KMeans k=4 轮廓系数 0.3787；LDA k=5 log_perplexity 7.4422 |
| F 可视化 | FastAPI 7 个接口；ECharts 大屏；10 秒轮询；浏览器截图 |

## 6. 已知问题与后续

- KMeans 严重不均衡（一个簇 5550/5598）：特征/权重需调整，报告中应作为实验结论。
- 关键词含“为什么”等噪声：需补充停用词并重算 DWS/ADS。
- 单盘双 DataNode 只能演示副本与进程故障，不防磁盘故障。
- 两个常驻 Spark 流任务占用 YARN 资源；批量作业可能排队，演示批量前可先停实时服务。
- 实时与 ODS 是 at-least-once：靠 `event_id` 去重和窗口主键 upsert 保证最终一致。
