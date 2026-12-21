# 运维手册（Runbook）

## 1. VM 规格（实际）

| 项目 | 实际值 |
|------|--------|
| CPU | 2 处理器 × 4 核 = 8 vCPU |
| 内存 | 约 19 GiB（标称 20 GB） |
| 磁盘 | 单盘 200 GB，根分区 197 GB，可用约 176 GB |
| `/data` | 单盘上的目录，承载 HDFS/Kafka/checkpoint/日志 |
| swap | 3.8 GB `/swap.img`（未扩到 8 GB） |
| 系统 | Ubuntu 24.04.5 LTS |
| 网络 | `ens33` 192.168.147.154/24，桥接；宿主机可直接访问 |
| 代理 | VM 内 Clash Verge `127.0.0.1:7897`；GitHub/PyPI 直连不稳时使用 |
| JDK | OpenJDK 8（`/usr/lib/jvm/java-8-openjdk-amd64`） |
| Python（PySpark） | 3.12.3（系统自带，实测 PySpark 3.5.3 可用） |

宿主机 32 GB 时给 VM 20 GB，Windows 保留 12 GB；若只能给 16 GB，改用 `small-16g` 档并让流/批错峰。

## 2. 服务与端口

| 服务 | 端口 | 说明 |
|------|------|------|
| SSH | 22 | 管理入口 |
| Kafka | 9092 | 仅 VM 内或受控网络 |
| HDFS NameNode UI | 9870 | 浏览器访问 |
| YARN ResourceManager UI | 8088 | 浏览器访问 |
| HiveServer2 | 10000 | 可选，默认关闭 |
| MySQL | 3306 | 仅监听 127.0.0.1 |
| FastAPI / 大屏 | 8000 | 浏览器访问 |

## 3. 目录约定

```
/opt/bigdata/            # Hadoop / Hive / Spark / Kafka 安装目录
/opt/bigdata/hadoop-dn2/ # 第二个 DataNode 的独立配置
/opt/trendradar/         # TrendRadar 应用代码（uv 虚拟环境）
/data/hadoop/name        # NameNode 元数据
/data/hadoop/data        # DataNode 1 数据
/data/hadoop/data2       # DataNode 2 数据（同一物理盘）
/data/hadoop/yarn-local  # YARN 本地目录
/data/kafka-logs         # Kafka 日志（KRaft）
/data/checkpoints        # 本地临时 checkpoint（正式 checkpoint 在 HDFS）
/data/logs/              # Hadoop/YARN/Hive/Spark/Kafka 日志
```

MySQL 数据仍使用 apt 默认的 `/var/lib/mysql`（数据量小，未迁移 datadir）。

## 4. 档位

```bash
# 查看档位
cat infra/profiles/medium-20g.env

# 体检（在 VM 上执行）
python -m bigdata.tools.doctor --profile medium-20g

# 安装（Phase 2 实现）
bash infra/vm/bootstrap.sh --profile medium-20g
```

档位变量会写入 `/etc/profile.d/bigdata.sh`，包括 `BIGDATA_PROFILE`、`SPARK_EXECUTOR_MEMORY`、`YARN_NM_MEMORY_MB` 等。

## 5. 常用命令（Phase 2 完成后）

```bash
# 服务状态
systemctl status hadoop-namenode hadoop-datanode yarn-resourcemanager yarn-nodemanager
systemctl status kafka mysql hive-metastore

# HDFS
hdfs dfs -ls /
hdfs dfs -df -h
hdfs fsck /trendradar -files -blocks

# YARN
yarn node -list
yarn application -list

# Kafka
kafka-topics.sh --bootstrap-server localhost:9092 --list
kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group realtime-analytics

# Hive
spark-sql -e "show databases;"
# 若启用 HiveServer2
beeline -u jdbc:hive2://localhost:10000 -e "show databases;"

# API / 大屏
systemctl status trendradar-api
curl -s http://localhost:8000/api/health
curl -s 'http://localhost:8000/api/realtime/news?limit=5'
curl -s http://localhost:8000/api/realtime/platforms
```

<small>新闻流接口支持 `platform` / `sentiment` / `keyword` / `minutes` / `limit`；平台接口按“各平台最近窗口”聚合，避免离线观测数被当成热度。</small>

## 5.1 已实测（2026-12-11）

| 项 | 结果 |
|----|------|
| HDFS | 2 DataNode，复制因子 2，`hdfs dfsadmin -report` 正常 |
| YARN | 1 NodeManager `RUNNING`，12288 MB / 6 vCPU |
| Hive | schema 3.1.0，Metastore 9083 |
| Kafka | 3.7.2 KRaft，Topic 3 个，各 2 分区 |
| Spark | 3.5.3 on YARN，Spark SQL 读 Hive，PySpark `range(10)` 通过 |
| Producer | 5598 条事件写入 `trendradar.news.raw`，offset 合计 5598 |
| 测试 | 37 个 bigdata 单元测试通过 |
| 健康检查 | `infra/scripts/healthcheck.sh` 全部 OK |
| 大屏 API | `:8000`，health 返回 152850 / 2830 / 11 / 9；浏览器渲染正常 |

服务单元：`hadoop-namenode`、`hadoop-datanode`、`hadoop-datanode2`、`yarn-resourcemanager`、`yarn-nodemanager`、`hive-metastore`、`kafka`、`mysql`、`trendradar-ingest`、`trendradar-realtime`、`trendradar-api`、`trendradar-collect.service`（手动/兼容）、`trendradar-batch.timer`、`trendradar-ml.timer`。

数据节奏：

| 环节 | 频率 |
|------|------|
| 自动抓取（`trendradar-collect.service`（手动/兼容）） | 每 5 分钟，抓当前热榜写 Kafka |
| Kafka → ODS | Structured Streaming，30 秒触发 |
| 实时窗口 / 新闻流 | 30 秒触发；5 分钟窗口、1 分钟滑动、10 分钟水位线 |
| 大屏 API | 10 秒轮询；页面时钟与每图倒计时 1 秒跳动；统计窗口支持最近 N 分钟或指定起止时间段 |
| DWD / DWS | `trendradar-batch.timer` 每小时 :15 |
| ADS + KMeans/LDA | `trendradar-ml.timer` 每 6 小时 :45 |

实时新闻流写入 `rt_news_feed`，由 `realtime_analytics.py` 的第三个 query 维护；大屏标题链接跳转原文。实时情感图表已从大屏移除，但 `rt_sentiment_window` 仍保留，供平台最近窗口与报告使用。

端到端结果、六名成员可引用数据见 `docs/bigdata/results.md`。

## 6. 故障排查

| 现象 | 先查 |
|------|------|
| NameNode 启动失败 | `hdfs-site.xml` 路径、`/data/hadoop/name` 权限、格式化是否重复 |
| DataNode 不上线 | `hdfs dfsadmin -report`、防火墙、`dfs.datanode.data.dir` |
| YARN 任务一直 ACCEPTED | `yarn node -list`、NodeManager 内存/vcore 是否耗尽 |
| Spark 报 `No space left` | `df -h /data`、HDFS 配额、checkpoint 是否堆积 |
| Kafka 消费者延迟高 | `kafka-consumer-groups.sh --describe`、`maxOffsetsPerTrigger` |
| Hive 表查不到数据 | 分区是否 `MSCK REPAIR TABLE`、HDFS 路径是否与 `LOCATION` 一致 |
| 流任务重启后重复累计 | checkpoint 是否在 HDFS、MySQL 是否按窗口键 upsert |
| 大屏无数据 | API 是否连上 MySQL、实时任务是否在跑、端口是否放行 |

## 7. 备份与恢复（B 的报告素材）

- HDFS 元数据：定期 `hdfs dfsadmin -saveNamespace`，备份 `/data/hadoop/name`。
- 业务数据：`hdfs dfs -cp` 或 `distcp` 到备份目录；Hive 表为外部表，删表不删数据。
- MySQL：`mysqldump` 备份 metastore 与 serving 库。
- 单机双 DataNode 可演示：停一个 DataNode，复制因子 2 仍可读；重启后自动补齐副本。
- 真实生产建议 3 节点、复制因子 3；单机实验的结论要写明“同一物理磁盘，不防磁盘故障”。
- YARN AM 上限：默认 `maximum-am-resource-percent=0.1` 时第三个应用会一直 `ACCEPTED`；已调为 `0.5` 并写入 `infra/vm/conf/capacity-scheduler.xml`。批量作业使用 2g/1core，仍建议与流任务错峰。

## 8. 阶段状态

| Phase | 内容 | 状态 |
|-------|------|------|
| 0 | 骨架、事件契约、档位、体检 | 已完成 |
| 1 | Producer / 情感 / 分词 / 回放 | 已完成（VM Kafka 端到端已验证） |
| 2 | Hadoop / YARN / Kafka / Hive / MySQL 安装 | 已完成（2026-12-11） |
| 3 | ODS / DWD / DWS | 已完成（2026-12-11） |
| 4 | 实时窗口分析 | 已完成（一次性 + 常驻 systemd） |
| 5 | 批处理与 MLlib | 已完成（2026-12-11） |
| 6 | FastAPI + ECharts | 已完成（API/大屏常驻 systemd） |
| 7 | 联调与展示 | 展示化完成（2026-12-11）：新闻流、批量定时、PPT |
