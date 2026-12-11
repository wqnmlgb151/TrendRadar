# 成员 D：流处理与实时分析

## 摘要

使用 Spark Structured Streaming 消费 Kafka，按事件时间做 5 分钟窗口、1 分钟滑动、10 分钟水位线，产出实时热词、实时情感和单条新闻流。聚合结果与新闻流分别 upsert 到 MySQL；checkpoint 放在 HDFS，重启后从断点恢复。

## 1. 设计

| 项 | 选择 |
|----|------|
| 流引擎 | Spark Structured Streaming |
| 时间语义 | 事件时间 `event_time` |
| 窗口 | 5 分钟窗口，1 分钟滑动 |
| 水位线 | 10 分钟 |
| 触发 | 30 秒微批；`--once` 用 `availableNow` |
| 反压 | `maxOffsetsPerTrigger=1000` |
| 状态 | HDFS checkpoint：hot / sentiment / news 三个目录 |
| 结果 | MySQL：`rt_hotword_window`、`rt_sentiment_window`、`rt_news_feed` |

三个输出共用同一个 Kafka 源：

- 热词：`explode(tokens) → groupBy(window, platform_id, keyword).count()`
- 情感：`groupBy(window, platform_id, sentiment_label).count()`
- 新闻流：保留 `event_id/title/url/rank/sentiment`，按 `event_id` upsert

## 2. 实时结果

初始一次性处理 5,598 条历史事件：

| 表 | 行数 |
|----|------|
| `rt_hotword_window` | 152,850 |
| `rt_sentiment_window` | 2,830 |
| 窗口数 | 110 |

真实抓取 30 条微博后：

- ODS 新增 `dt=2026-12-11/hr=16` 分区；
- 最新实时窗口推进到 `2026-12-11 16:59`；
- `rt_news_feed` 回填 5,628 条（5,598 历史 + 30 实时），大屏可按时间倒序展示并点击原文。

## 3. 语义与一致性

- Kafka → Spark 是 at-least-once；checkpoint 可能造成重复消费；
- 热词/情感按 `(window_start, window_end, platform_id, keyword/label)` 主键 upsert；
- 新闻流按 `event_id` 主键 upsert；
- DWD 层再按 `event_id` 去重，因此最终结果一致。

## 4. 实测中的资源与恢复

- 两个常驻流任务（ODS ingest、realtime）各占一个 YARN AM；批量作业被 AM 上限阻塞，B 已将 `maximum-am-resource-percent` 调至 0.5；
- 重启 ResourceManager 后，两个流任务的 YARN 应用丢失，但 systemd 服务重启后从 HDFS checkpoint 恢复；
- 当前批量作业降为 1 core / 2 GB，避免与流任务争抢。

## 5. 反压与迟到数据实验设计

| 实验 | 变量 | 指标 |
|------|------|------|
| 反压 | `maxOffsetsPerTrigger` 100/500/2000 | 消费延迟、Kafka lag、批次耗时 |
| 水位线 | 5/10/20 分钟 | 结果延迟与完整性 |
| 迟到数据 | 超过水位线的事件 | 丢弃数量、是否可统计 |
| 故障恢复 | kill 任务后重启 | 从 checkpoint 恢复、重复计数 |
| 状态规模 | 运行 1/6/24 小时 | state store 大小、GC |

以上实验尚未全部执行，报告可把当前配置与观察作为基线。

## 6. 局限与改进

- 当前只验证了“重启恢复”，没有做正式的反压/迟到数据压测；
- 两个流任务占用固定 executor，批量作业需要错峰或降资源；
- 新闻流没有做保留期清理，后续可按 `ingest_ts` 保留 30 天；
- 实时情感依赖 Producer 词典，流内不做二次 NLP。

## 7. 复现

```bash
bash infra/scripts/run_realtime.sh --once     # 处理当前数据后退出
bash infra/scripts/run_realtime.sh            # 常驻
systemctl status trendradar-realtime
journalctl -u trendradar-realtime -f
```
