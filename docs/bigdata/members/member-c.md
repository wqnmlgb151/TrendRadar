# 成员 C：数仓分层与 Hive

## 负责范围

Kafka → HDFS ODS → Hive DWD / DWS 的入库、清洗与建模。

- ODS 常驻入库：Kafka → HDFS Parquet → Hive 外部表。
- DWD：按 `event_id` 去重、时间解析、字段标准化。
- DWS：平台 / 关键词 / 情感的小时级汇总。
- 分区、倾斜、小文件治理。

## 代码位置

| 文件 | 作用 |
|------|------|
| `bigdata/warehouse/ddl/ods.sql` | ODS 建表 |
| `bigdata/warehouse/ddl/dwd.sql` | DWD 建表 |
| `bigdata/warehouse/ddl/dws.sql` | DWS 建表 |
| `bigdata/warehouse/ingest_ods.py` | Kafka → HDFS/Hive ODS |
| `bigdata/warehouse/build_dwd.py` | 清洗与去重 |
| `bigdata/warehouse/build_dws.py` | 小时汇总 |
| `bigdata/warehouse/maintenance.py` | 小文件合并、分区清理 |

## 实验设计

| 实验 | 变量 | 指标 |
|------|------|------|
| 分区裁剪 | 带/不带 `dt` 条件 | 扫描字节数、耗时 |
| 数据倾斜 | 热门平台放大 10 倍 | 最长 task 时间、shuffle 读写 |
| 倾斜治理 | 加盐 / AQE skew join | 任务时间方差 |
| 小文件 | 合并前后 | 文件数、NameNode 内存、查询耗时 |
| 存储格式 | Text vs Parquet | 压缩率、扫描耗时 |

## 报告结构

1. 背景：为什么要分层，ODS/DWD/DWS 各自解决什么。
2. 模型设计：表结构、分区、粒度。
3. 实现：入库、去重、汇总。
4. 优化：分区裁剪、倾斜、小文件。
5. 实验与结论。

## 验收

- [ ] ODS/DWD/DWS 行数可对账。
- [ ] 重复运行不产生重复行。
- [ ] `show partitions` 正确，`MSCK REPAIR TABLE` 可用。
- [ ] 合并任务能减少文件数且不丢数据。
