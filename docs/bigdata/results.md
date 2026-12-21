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
> 660 是“抓取观测条数”（22 轮 × 30 条），不是热度；独立新闻数为 633–640。大屏已改为“各平台最近窗口事件数”，ADS 平台表仍保留离线口径。

关键词 Top：美国 247、中国 240、为什么 118、男子 104、企业 103。

### ADS 与 MLlib

| 表 / 模型 | 结果 |
|-----------|------|
| `ads_platform_activity` | 11 个平台 |
| `ads_keyword_topn` | 50 个关键词 |
| `ads_sentiment_trend` | 63 行（小时 × 情感） |
| KMeans | 评估 k=2..12；离线输出 **k=8**（silhouette -0.1169）；簇规模 984 + 7×4 |
| LDA | **k=8**，log_perplexity=8.6428 |
| `ads_topic_cluster` | 最新分区 `2026-12-21`：KMeans 8 行 + LDA 8 行 = **16 行**；旧 `2025-12-27` 分区保留 k=4/5 结果 |

LDA 主题示例：曼联/分别/天气、ai/为什么/openai、以色列/上演/一幕、王者/这些/正向、上海/清退/网约车。KMeans 扩大后出现 984 条主簇 + 7 个 4 条小簇；主题聚类仍由 `trendradar-ml.timer` 离线更新。

### 实时层

| 项 | 结果 |
|----|------|
| 初始一次性处理 | 5598 条事件，热词 152850 行、情感 2830 行、110 个窗口 |
| 窗口 | 5 分钟窗口、1 分钟滑动、10 分钟水位线 |
| 连续服务 | `trendradar-ingest`、`trendradar-realtime` 常驻 systemd |
| 实时新闻流 | `rt_news_feed` 5,628 条（5,598 历史 + 30 实时），自动抓取后增至 5,882；标题可点击原文 |
| 实时实测 | 2026-12-11 16:54 抓取 30 条微博 → ODS `dt=2026-12-11/hr=16` → 实时窗口 `16:59`，MySQL 行数继续增长 |
| 自动抓取 | API 内置采集调度器默认每 5 分钟抓取当前热榜写 Kafka，可在大屏设置采集间隔（1/5/10/15/30/60 分钟）；旧 `trendradar-collect.timer` 已停用；一次实测发送 254 条；新闻源报道时间写入 `rt_news_report_time` |
| 页面刷新 | API 10 秒轮询；右上角页面时钟 1 秒跳动；每张图右侧 10 秒刷新倒计时；热词/关键词/平台/趋势支持“最近 N 分钟”或“指定起止时间段”查询窗口（最长 366 天，本地记忆）；支持极夜蓝/曜石黑/森系绿/赤霞红/纸墨浅色 5 套主题切换并本地记忆；支持中文/English 切换并本地记忆；采集间隔支持 1/5/10/15/30/60 分钟并由 API 调度器执行；情感趋势优先新闻源条目发布时间（如 ifeng extra.date），缺省 NewsNow 源 updatedTime，再回退首次获取，并按分钟补齐时间轴 |
| 平台图 | 各平台最近窗口事件数：30/30/30/30/30/30/20/20/13/12/10，不再出现五个 660 |
| 批量调度 | `trendradar-batch.timer` 每小时 DWD/DWS；`trendradar-ml.timer` 每 6 小时 ADS/ML |
| 批量实测 | 手动触发 `trendradar-batch.service`，2026-12-11 数据：DWS 平台 1 / 关键词 105 / 情感 2 |
| API | `:8000`，health 返回热词/情感/新闻流/平台/主题行数；新闻流与平台接口已联调 |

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
curl 'http://192.168.147.154:8000/api/realtime/news?limit=10'
curl 'http://192.168.147.154:8000/api/realtime/platforms'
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
| E 批处理/ML | 平台/关键词/情感 ADS；KMeans k=8（-0.1169）；LDA k=8（8.6428）；最新分区主题 16 行 |
| F 可视化 | FastAPI 12 个接口路径 / 13 个方法（含采集配置/实时/离线）；ECharts 大屏；5 套主题与中文/English；新闻流可点击原文；10 秒轮询 |

## 6. 已知问题与后续

- KMeans 严重不均衡（一个簇 5550/5598）：特征/权重需调整，报告中应作为实验结论。
- 关键词含“为什么”等噪声：需补充停用词并重算 DWS/ADS。
- 单盘双 DataNode 只能演示副本与进程故障，不防磁盘故障。
- 两个常驻 Spark 流任务占用 YARN 资源；已把 AM 上限调到 0.5，批量作业用 2g/1core，仍建议演示批量前临时停流任务。
- 实时与 ODS 是 at-least-once：靠 `event_id` 去重和窗口主键 upsert 保证最终一致。
- 新闻流默认返回最近 36 条，没有服务端分页；后续可加游标/筛选组合索引。
- 原生 TrendRadar 的 AI Key 与通知渠道为空，推送未启用；HTML 报告可生成，但尚未做完整原生流程验收。
