# TrendRadar 大数据流水线

保留 TrendRadar 的「多源采集 + 报告/推送」应用层，在外围新增一条标准大数据流水线：

```
TrendRadar → SQLite → Producer → Kafka → HDFS → Hive → Spark → MySQL → FastAPI + ECharts
```

当前状态：**Phase 0 骨架**。已完成事件契约、运行配置、资源配置档位与环境体检；采集、数仓、流处理、批处理与服务模块按计划逐阶段实现。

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
# 环境体检（Windows 上缺少 Hadoop 命令属正常）
uv run python -m bigdata.tools.doctor --profile medium-20g

# 事件契约与档位建议的单元测试
uv run python -m unittest tests.test_bigdata_schema tests.test_bigdata_doctor -v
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
