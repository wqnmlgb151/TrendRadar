# 成员 A：数据采集与接入

## 摘要

本部分负责把 TrendRadar 的热榜抓取结果转换为统一事件，并写入 Kafka。设计重点是“旁路接入、不修改主链路”：Producer 直接读取 `output/news/YYYY-MM-DD.db`，按 `rank_history.id` 增量推进；同时保留直接调用 `DataFetcher` 的独立采集模式和历史回放器。

## 1. 问题与设计

TrendRadar 的原始数据有以下特点：

- 按天一个 SQLite 文件，`news_items` 保存标题、平台、URL，`rank_history` 保存每轮抓取的排名；
- 时间文件名是 `HH-MM`，不是 `HH:MM`；
- 同一标题会反复出现在多轮抓取中，需要保留“每次观测”，而不是只发新增；
- 生产环境希望不改 TrendRadar 主流程，后续还能合并上游。

因此设计统一事件契约：

| 字段 | 说明 |
|------|------|
| `event_id` | `sha1(platform|url|title|event_time|rank)`，稳定去重 |
| `event_time` | 带时区 ISO 时间，如 `2025-12-27T10:33:00+08:00` |
| `platform_id/name` | 平台身份 |
| `title/url/mobile_url/rank` | 业务字段 |
| `sentiment` | 词典情感：label / score / method |
| `tokens` | jieba 分词结果，供实时热词与数仓使用 |
| `ingest_ts` | 写入 Kafka 的时间 |

Producer 支持 `observation`（默认，每次抓取一条）和 `new-only`（只发首次出现）两种模式；`--sink dry-run|file|kafka` 便于本机调试与 VM 联调。

## 2. 实现

| 模块 | 作用 |
|------|------|
| `bigdata/ingest/source_sqlite.py` | 只读 SQLite、增量水位、`HH-MM → HH:MM` |
| `bigdata/ingest/source_crawler.py` | 直接调用 TrendRadar `DataFetcher` 的独立采集 |
| `bigdata/ingest/sentiment.py` | 内置中文情感词典 + 否定词翻转 |
| `bigdata/ingest/tokenizer.py` | jieba 优先，未安装时退化二元组 |
| `bigdata/ingest/state.py` | 按日期记录 `rank_history.id` 水位 |
| `bigdata/ingest/producer.py` | `dry-run / file / kafka`、`--follow` |
| `bigdata/tools/replay.py` | 历史事件按速率回放，用于实时窗口演示 |

情感采用可解释的词典法：正向/负向词命中后归一化到 `[-1,1]`，前面 4 个字符内出现否定词则翻转极性；不使用 LLM，保证离线、可复现、零成本。

## 3. 实测结果

| 项 | 结果 |
|----|------|
| 批量事件 | 2025-12-27 共 5,598 条观测写入 Kafka |
| 实时抓取 | 2026-12-11 16:54 真实抓取微博 30 条，已进入 Kafka/ODS/实时窗口 |
| Kafka Topic | `trendradar.news.raw`，2 分区，offset 合计 5,628 |
| 单元测试 | 时间转换、情感、分词、SQLite、Producer、回放共 37 个测试通过 |
| 字段完整性 | 5598 条事件 `event_id/title/platform_id/event_time` 均非空 |

示例事件：`谷江山宣布结婚` → `weibo` → `2026-12-11T16:54:00+08:00` → tokens `["江山","宣布","结婚"]`。

## 4. 实验与结论

已验证：

- **幂等**：同一批重复投递时 `event_id` 不变，DWD 与实时表按主键去重/覆盖；
- **回放**：`replay.py` 可按指定速率重放历史观测，解决“实时窗口没数据”的演示问题；
- **降级**：未安装 jieba 时自动退化为中文二元组，Producer 仍可运行。

尚未做正式压测：

- 情感三分类准确率需要人工标注 100 条标题后计算混淆矩阵；
- Producer 吞吐/P99 延迟需要固定批量与压缩参数后压测。

## 5. 局限与改进

- 词典情感对反讽、长句和领域词覆盖有限，后续可换 SnowNLP 或小模型，但要保留可解释基线；
- 当前 `new-only` 依据 `first_crawl_time`，跨天文件切换时需要重新校准；
- 真实数据量小，压测应使用回放放大或合成流量，报告需注明演示规模与真实规模差异。

## 6. 复现

```bash
cd /opt/trendradar
uv run python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink kafka
uv run python -m bigdata.ingest.source_crawler --platform weibo --sink kafka
uv run python -m bigdata.tools.replay --db output/news/2025-12-27.db --rate 30 --sink kafka
```
