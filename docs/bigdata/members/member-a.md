# 成员 A：数据采集与接入

## 负责范围

把 TrendRadar 的抓取结果转换成统一事件，写入 Kafka。

- 读取 `output/news/YYYY-MM-DD.db`，维护增量水位。
- 直接调用 `DataFetcher` 的独立采集模式（用于演示与回放）。
- 标题分词、初步情感、事件 ID、字段校验。
- 历史数据回放器，解决实时窗口无数据的问题。

## 代码位置

| 文件 | 作用 |
|------|------|
| `bigdata/ingest/source_sqlite.py` | SQLite 读取与水位 |
| `bigdata/ingest/source_crawler.py` | 独立采集模式 |
| `bigdata/ingest/sentiment.py` | 情感词典 |
| `bigdata/ingest/tokenizer.py` | jieba 分词与停用词 |
| `bigdata/ingest/producer.py` | 主入口，`--sink kafka/file/dry-run` |
| `bigdata/ingest/state.py` | 水位持久化 |
| `bigdata/tools/replay.py` | 历史回放 |

## 已实现命令

```bash
# 干跑：只看前 5 条事件
uv run python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink dry-run

# 写本地 JSONL（默认 data/raw/events.jsonl）
uv run python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink file

# 持续跟踪当天数据库（VM 上接 Kafka）
uv run python -m bigdata.ingest.producer --db output/news --date 2025-12-27 --sink kafka --follow

# 只发新增标题
uv run python -m bigdata.ingest.producer --db output/news/2025-12-27.db --mode new-only --sink dry-run

# 历史回放
uv run python -m bigdata.tools.replay --db output/news/2025-12-27.db --rate 30 --sink file
```

## 实验设计

| 实验 | 变量 | 指标 |
|------|------|------|
| 字段映射完整性 | 真实 SQLite 样本 | 必填字段缺失率、时间转换正确率 |
| 情感抽样 | 100 条人工标注标题 | 三分类准确率、混淆矩阵 |
| Producer 吞吐 | 批量大小 / 压缩开关 | 条/秒、P99 延迟 |
| 幂等性 | 重复投递同一批 | `event_id` 重复率、Kafka 重复消息数 |
| 回放放大 | 10 / 30 / 50 条每秒 | 下游窗口延迟、Kafka 积压 |

## 报告结构

1. 背景：TrendRadar 数据结构与接入难点（HH-MM 时间、观测 vs 新增）。
2. 设计：事件契约、水位、情感与分词方案。
3. 实现：Producer 流程、异常与死信。
4. 实验：吞吐、准确率、幂等性。
5. 结论与改进：词典局限、后续可换模型。

## 验收

- [ ] `--dry-run` 能输出合法事件 JSON。
- [ ] 同一批重复投递不产生重复 `event_id`。
- [ ] 回放器可指定 DB、速率、条数。
- [ ] 单元测试覆盖时间转换、情感、水位。
