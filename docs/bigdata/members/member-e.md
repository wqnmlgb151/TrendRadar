# 成员 E：批处理与数据挖掘

## 摘要

用 Spark SQL 从 DWS 生成 ADS 报表（平台活跃度、关键词 TopN、情感趋势），用 MLlib 做标题聚类与主题模型。结果写入 Hive ADS 并镜像到 MySQL，供大屏和成员报告引用。

## 1. ADS 报表

`bigdata/batch/report_sql.py`：

| 表 | 行数 | 口径 |
|----|------|------|
| `ads_platform_activity` | 11 | 按 dt + 平台聚合事件数、独立标题、平均排名、情感分布 |
| `ads_keyword_topn` | 50 | 按 dt + 关键词汇总后取 Top 50 |
| `ads_sentiment_trend` | 63 | 按 dt + 小时 + 情感 |

平台事件量前五：百度、抖音、微博、今日头条、bilibili 各 660 条观测；独立新闻数分别为 633/640/640/636/638。

## 2. KMeans 标题聚类

特征：`tokens` → `CountVectorizer(vocabSize=2000, minDF=2)` → `IDF` → `KMeans`。

| k | 轮廓系数 |
|---|----------|
| 2 | -0.2635 |
| 3 | 0.3744 |
| 4 | **0.3787** |
| 5 | 0.3593 |
| 6 | -0.2484 |

best k=4。但聚类严重不均衡：一个簇 5,550 条，其余 13 / 9 / 14 条。说明高频公共词（美国、中国、为什么）主导了特征空间；课程数据里标题同质化强，KMeans 更容易把大部分样本归到一个“公共词簇”。

改进方向：

- 提高 `minDF`、降低 `vocabSize`，过滤公共词；
- 对关键词做 TF-IDF 权重或自定义停用词；
- 尝试 HashingTF + 更小的 k；
- 用人工抽样的簇纯度辅助评估，而不只看轮廓系数。

## 3. LDA 主题模型

`CountVectorizer` 后接 `LDA(k=5, maxIter=10)`，`log_perplexity=7.4422`。

| Topic | Top terms（前 3） | 文档数 |
|-------|-------------------|--------|
| 0 | 中国 / 为什么 / ai | 1,350 |
| 1 | 特朗普 / 美国 / 商业 | 1,037 |
| 2 | 男子 / 停火 / 日本 | 951 |
| 3 | 河南 / 手机 / 女子 | 880 |
| 4 | 中国 / 美国 / 中方 | 1,368 |

LDA 的主题比 KMeans 更可解释；但“为什么”等噪声词仍出现在主题名中，后续应补停用词并重算。

## 4. 关于“平台 660”

`ads_platform_activity.event_count` 是“抓取观测条数”，不是热度：

- 2025-12-27 共 22 轮抓取；
- 多个平台每轮约 30 条，`22 × 30 = 660`；
- 独立新闻数不同（633–640），平均排名也不同。

大屏已把平台图改为“各平台最近窗口事件数”，避免把观测条数展示成热度；ADS 平台表仍保留，供离线报告使用。

## 5. ADS 分区问题

KMeans 与 LDA 最初写同一张 `ads_topic_cluster` 且按 `dt` 覆盖，后跑的 LDA 覆盖了 KMeans。修复为 `dt + method` 双分区，并在两个脚本设置 `spark.sql.sources.partitionOverwriteMode=dynamic`；Hive 现在保留 KMeans 4 行 + LDA 5 行。

## 6. 局限与改进

- 没有做参数网格和人工主题标注；
- 没有做 Spark SQL 执行计划/广播 join 对比；
- ADS 作业目前由 `trendradar-ml.timer` 每 6 小时跑，不是实时；
- 课程数据量小，MLlib 结果主要用于演示方法而非生产结论。

## 7. 复现

```bash
bash infra/scripts/run_ads.sh 2025-12-27
spark-submit --master yarn --deploy-mode client bigdata/batch/ml_kmeans.py --dt 2025-12-27
spark-submit --master yarn --deploy-mode client bigdata/batch/ml_lda.py --dt 2025-12-27
```
