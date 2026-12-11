# 事件契约 v1

Producer、Kafka、HDFS、Hive、Spark 全部使用同一个事件结构。字段变更必须提升 `SCHEMA_VERSION` 并同步本文档。

## 1. JSON 示例

```json
{
  "schema_version": 1,
  "event_id": "9f2c1d7e6b8a4c3d2e1f0a9b8c7d6e5f4a3b2c1d",
  "event_time": "2025-12-07T10:33:00+08:00",
  "crawl_date": "2025-12-07",
  "crawl_time": "10:33",
  "platform_id": "weibo",
  "platform_name": "微博",
  "title": "示例热点标题",
  "url": "https://example.com/news/1",
  "mobile_url": "https://m.example.com/news/1",
  "rank": 3,
  "source": "trendradar",
  "sentiment": {
    "label": "neutral",
    "score": 0.12,
    "method": "lexicon"
  },
  "tokens": ["示例", "热点", "标题"],
  "ingest_ts": "2025-12-07T10:33:05+08:00"
}
```

## 2. 字段说明

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `schema_version` | int | 是 | 当前为 1 |
| `event_id` | string | 是 | `sha1(platform_id|url|title|event_time|rank)`，40 位十六进制 |
| `event_time` | string | 是 | ISO 8601，必须带时区，例如 `+08:00` |
| `crawl_date` | string | 是 | `YYYY-MM-DD`，来自 TrendRadar 日期目录 |
| `crawl_time` | string | 是 | `HH:MM`；源数据可能是 `HH-MM`，Producer 负责转换 |
| `platform_id` | string | 是 | 平台唯一 ID，如 `weibo`、`toutiao` |
| `platform_name` | string | 否 | 展示名称 |
| `title` | string | 是 | 新闻标题 |
| `url` | string | 否 | 原文链接 |
| `mobile_url` | string | 否 | 移动端链接 |
| `rank` | int | 是 | 本次抓取排名，非负；缺失时使用 99 |
| `source` | string | 否 | 固定 `trendradar` |
| `sentiment` | object | 是 | 初步情感；无结果时 `neutral / 0.0` |
| `sentiment.label` | string | 是 | `positive` / `neutral` / `negative` |
| `sentiment.score` | float | 是 | `[-1.0, 1.0]`，负向为负 |
| `sentiment.method` | string | 是 | 当前为 `lexicon`，可扩展 `snownlp` |
| `tokens` | string[] | 否 | 标题分词结果，Producer 侧生成，D 直接聚合 |
| `ingest_ts` | string | 否 | Producer 写入 Kafka 的时间，ISO 8601 |

## 3. 事件粒度

- **每次抓取观测一条事件**，不是只发新增标题。
- 同一标题在多次抓取中出现，会生成多条 `event_id` 不同的事件（时间/排名不同）。
- DWD 按 `event_id` 去重，重复投递不会重复计数。
- 若需要“只发新增”，Producer 提供 `--mode new-only`，以 `first_crawl_time == 当前批次` 过滤；默认 `observation`。

## 4. 时间规则

TrendRadar 的时间文件名是 `HH-MM`（`trendradar/utils/time.py:53`），事件契约统一为 `HH:MM`：

```text
crawl_time = "10-33"  →  "10:33"
event_time = crawl_date + "T" + crawl_time + ":00" + 配置时区
```

时区来自 `config/config.yaml` 的 `app.timezone`，默认 `Asia/Shanghai`。跨日抓取时以 `crawl_date` 为准，不做额外偏移。

## 5. Kafka 约定

| 项 | 值 |
|----|-----|
| Topic | `trendradar.news.raw` |
| 分区 | 2（small / medium），3（large） |
| Key | `platform_id`，保证同平台有序 |
| 保留 | 72 小时（默认档） |
| 死信 | `trendradar.news.dlq`，写入序列化/校验失败的消息 |
| 编码 | UTF-8 JSON，无压缩（课程演示便于排查），可切换 gzip |

## 6. 情感与分词

- 情感：内置中文情感词典，统计正向/负向词得分并归一化到 `[-1, 1]`；`score >= 0.1` 为 positive，`<= -0.1` 为 negative，其余 neutral。阈值可配置。
- 分词：`jieba` 精确模式；过滤停用词、单字、纯数字与 URL。
- 两件事都在 Producer 侧完成，D 只做窗口聚合，降低 Spark UDF 开销。

## 7. 规模估算

| 项 | 估算 |
|----|------|
| 平台数 | 11 |
| 每平台每轮标题 | 约 50 |
| 抓取频率 | 每小时 1 次 |
| 真实事件量 | 约 1.3 万条/天 |
| 单事件 JSON | 约 0.5–1 KB |
| 真实原始数据 | 约 10 MB/天 |
| 回放放大 30 倍 | 约 300 MB/天 |
| HDFS 复制因子 2 | 约 600 MB/天 |

课程演示使用回放器放大到每分钟数百条即可，不需要造百万级数据；报告里说明「真实规模 / 演示规模 / 扩容方案」三段即可。
