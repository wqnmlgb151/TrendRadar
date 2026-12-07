# 成员 E：批处理与数据挖掘

## 负责范围

Spark SQL + MLlib 读取 Hive DWD/DWS，产出离线报表与挖掘结果，写入 ADS。

- 平台活跃度对比、小时热度、关键词 TopN、情感趋势。
- KMeans：标题 TF-IDF 聚类，轮廓系数选 k。
- LDA：主题模型，输出主题词与文档-主题分布。
- ADS 写 Hive，并镜像到 MySQL 供大屏读取。

## 代码位置

| 文件 | 作用 |
|------|------|
| `bigdata/batch/report_sql.py` | 离线报表 |
| `bigdata/batch/ml_kmeans.py` | KMeans 聚类 |
| `bigdata/batch/ml_lda.py` | LDA 主题 |
| `bigdata/warehouse/ddl/ads.sql` | ADS 建表 |

## 实验设计

| 实验 | 变量 | 指标 |
|------|------|------|
| 平台活跃度 | 时间范围 | 各平台事件量、排名均值 |
| 关键词 TopN | 窗口 / 平台 | 词频、排名变化 |
| KMeans | k = 2..8 | 轮廓系数、簇大小、代表词 |
| LDA | k = 3/5/8 | 主题词、困惑度、人工可解释性 |
| 执行计划 | broadcast / shuffle join | 耗时、shuffle 字节 |
| 资源 | executor 内存 / 分区数 | 任务时长、失败率 |

## 报告结构

1. 背景：离线分析与挖掘在舆情平台中的作用。
2. 数据：DWD/DWS 字段与质量。
3. 报表：SQL 设计与结果。
4. 挖掘：特征、模型、参数、评估。
5. 调优：执行计划与资源。
6. 结论与业务解释。

## 验收

- [ ] 报表 SQL 可重复运行，结果稳定。
- [ ] KMeans 有轮廓系数对比表。
- [ ] LDA 每个主题有 Top 词与人工命名。
- [ ] ADS 与 MySQL 镜像一致。
