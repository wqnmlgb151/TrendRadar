# 成员 D：流处理与实时分析

## 负责范围

Spark Structured Streaming 消费 Kafka，做 5 分钟窗口的实时热词与情感统计。

- 事件时间、水位线、迟到数据处理。
- 5 分钟窗口 / 1 分钟滑动。
- 热词：停用词过滤后按窗口 + 平台计数。
- 情感：按窗口 + 平台统计三分类占比。
- 结果写入 MySQL 实时表；checkpoint 写 HDFS。

## 代码位置

| 文件 | 作用 |
|------|------|
| `bigdata/streaming/realtime_analytics.py` | 主任务 |
| `bigdata/streaming/sinks.py` | MySQL upsert / Kafka / HDFS 输出 |

## 关键配置

```properties
spark.sql.shuffle.partitions=8
spark.sql.streaming.checkpointLocation=hdfs:///checkpoints/streaming/realtime_analytics
spark.streaming.kafka.maxRatePerPartition  # 旧 API 不再使用
maxOffsetsPerTrigger=500
trigger(processingTime="30 seconds")
```

## 实验设计

| 实验 | 变量 | 指标 |
|------|------|------|
| 窗口语义 | 事件时间 vs 处理时间 | 结果偏差、迟到数据比例 |
| 水位线 | 5 / 10 / 20 分钟 | 延迟与完整性权衡 |
| 反压 | `maxOffsetsPerTrigger` 100/500/2000 | 消费延迟、Kafka lag、批次耗时 |
| 故障恢复 | kill 任务后重启 | 从 checkpoint 恢复、重复计数 |
| 状态规模 | 运行 1 / 6 / 24 小时 | state store 大小、GC |

## 报告结构

1. 背景：为什么用 Structured Streaming，而不是 DStream。
2. 设计：事件时间、窗口、水位线、状态。
3. 实现：解析、聚合、sink、checkpoint。
4. 实验：反压、恢复、迟到数据。
5. 结论：延迟与完整性的取舍。

## 验收

- [ ] 回放时 MySQL 实时表 30 秒内更新。
- [ ] 重启任务不重复累计。
- [ ] 调整 `maxOffsetsPerTrigger` 能看到 lag 变化。
- [ ] 迟到超过水位线的数据被明确丢弃并可统计。
