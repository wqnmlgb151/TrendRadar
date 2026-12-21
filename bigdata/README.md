# TrendRadar 大数据流水线

保留 TrendRadar 的「多源采集 + 报告/推送」应用层，在外围新增一条标准大数据流水线：

```
TrendRadar → SQLite → Producer → Kafka → HDFS → Hive → Spark → MySQL → FastAPI + ECharts
```

当前状态：**Phase 7 展示化完成**。全链路常驻：Kafka → ODS/DWD/DWS → 实时窗口/新闻流/ADS/MLlib → FastAPI + ECharts（`:8000`）。实测结果见 `docs/bigdata/results.md`；全流程拆解与原理分析见 `docs/bigdata/full-process.md`；单文件答辩 PPT 见 `docs/bigdata/defense.html`。自动抓取默认每 5 分钟由 API 采集调度器执行（页面可设 1/5/10/15/30/60 分钟）、DWD/DWS 每小时、ADS/ML 每 6 小时由 systemd timer 触发；大屏支持最近 N 分钟/自定义起止时间段查询窗口（最长 366 天）、每图 10 秒倒计时、5 套主题配色与中文/English 切换；采集间隔可在页面设置并后台调度；情感趋势优先使用新闻源条目发布时间/源更新时间，缺失再回退首次获取时间；离线主题聚类保持离线，KMeans 8 簇 + LDA 8 主题（最新分区共 16 行）。

## 目录

| 目录 | 作用 |
|------|------|
| `bigdata/common/` | 事件契约、运行配置、日志约定 |
| `bigdata/ingest/` | 成员 A：SQLite → 事件 → Kafka |
| `bigdata/warehouse/` | 成员 C：ODS / DWD / DWS 与 Hive DDL |
| `bigdata/streaming/` | 成员 D：实时窗口分析 |
| `bigdata/batch/` | 成员 E：Spark SQL / MLlib |
| `bigdata/serving/` | 成员 F：FastAPI + 大屏 |
| `bigdata/tools/` | 回放、初始化、环境体检 |
| `infra/profiles/` | 16G / 20G / 32G 资源配置档位 |
| `docs/bigdata/` | 架构、事件契约、运维手册、成员报告提纲 |

## 快速开始（Phase 0，本机即可）

```bash
# 可选依赖（Kafka 客户端、jieba、FastAPI 等；PySpark 由 VM 的 Spark 提供）
uv sync --extra bigdata

# 环境体检（Windows 上缺少 Hadoop 命令属正常）
uv run python -m bigdata.tools.doctor --profile medium-20g

# 大数据单测
uv run python -m unittest tests.test_bigdata_schema tests.test_bigdata_source_sqlite tests.test_bigdata_producer -v

# Producer：SQLite → 事件（先干跑，再写 JSONL）
uv run python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink dry-run
uv run python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink file

# 历史回放：按 30 条/秒重新发送，用于演示实时窗口
uv run python -m bigdata.tools.replay --db output/news/2025-12-27.db --rate 30 --sink file

# VM 数仓（Phase 3）
bash infra/scripts/run_ods.sh --once          # Kafka → ODS
bash infra/scripts/run_batch.sh 2025-12-27    # ODS → DWD → DWS

# VM 实时窗口 + 新闻流（Phase 4）
bash infra/scripts/run_realtime.sh --once     # 处理当前数据后退出
bash infra/scripts/run_realtime.sh            # 持续运行

# VM ADS + MLlib（Phase 5）
bash infra/scripts/run_ads.sh 2025-12-27

# VM API + 大屏（Phase 6）
bash infra/scripts/run_api.sh     # http://<VM_IP>:8000/
curl 'http://<VM_IP>:8000/api/realtime/news?limit=10'
```

## 配置方式

1. 选择档位：`infra/profiles/{small-16g,medium-20g,large-32g}.env`。
2. VM 上由 `infra/vm/bootstrap.sh --profile medium-20g` 生成 Hadoop / Spark / Kafka 配置（Phase 2 实现）。
3. 运行参数通过环境变量覆盖，见 `bigdata/common/settings.py`：

```bash
export BIGDATA_PROFILE=medium-20g
export KAFKA_BOOTSTRAP_SERVERS=localhost:9092
export HDFS_URI=hdfs://localhost:9000
export SPARK_EXECUTOR_MEMORY=3g
```

## 约定

- 本包只依赖标准库的部分（`bigdata.common`、`bigdata.tools.doctor`）必须能在未安装 Spark/Kafka 依赖时导入。
- 事件字段变更必须同步 `docs/bigdata/event-contract.md` 与 `SCHEMA_VERSION`。
- 不修改 TrendRadar 主链路；Producer 以旁路方式读取 `output/news/*.db`。
- 大数据运行时产物（`data/`、`checkpoints/`、`spark-warehouse/`、日志）不提交。
