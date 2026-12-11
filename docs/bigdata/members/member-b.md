# 成员 B：分布式存储与运维

## 摘要

在一台 Ubuntu 24.04（8 vCPU / 约 20 GB 内存 / 200 GB 单盘）上部署伪分布式大数据底座：HDFS（NameNode + 2 DataNode）、YARN、Hive Metastore、Kafka KRaft、MySQL 8，并用 systemd 管理常驻服务。重点讨论容量规划、副本与故障边界、YARN 资源上限和批量/流任务并存时的调度问题。

## 1. 部署拓扑

| 组件 | 配置 |
|------|------|
| HDFS | NameNode `:9000`，2 个 DataNode，复制因子 2 |
| YARN | RM `:8088`，1 个 NodeManager，12,288 MB / 6 vCore |
| Hive | 3.1.3 Metastore `:9083`，MySQL 8 元数据库 |
| Kafka | 3.7.2 KRaft，`:9092` / `:9093`，3 个 Topic × 2 分区 |
| MySQL | 8.0.46，`metastore` + `trendradar_serving` |
| 应用 | `/opt/trendradar`，FastAPI `:8000` |

目录：`/opt/bigdata/{hadoop,hive,spark,kafka}`；数据落在 `/data/{hadoop,kafka-logs,checkpoints,logs}`。VM 只有一块 200 GB 盘，没有独立数据分区，MySQL 仍使用 `/var/lib/mysql`。

## 2. 容量规划

- 原始事件 5,598 条，Parquet 约 2.6 MB；
- HDFS 复制因子 2，实际占用约 5.2 MB；
- Kafka 保留 72 小时，当前数据量 < 10 MB；
- 200 GB 盘对课程数据非常充裕，主要留给日志、checkpoint、Spark 临时文件和后续回放。

**重要边界**：两个 DataNode 的目录位于同一块物理盘，只能演示“副本 + 进程故障”，不能防磁盘故障。生产建议 3 节点、复制因子 3。

## 3. 服务与运维

systemd 管理：

- `hadoop-namenode`、`hadoop-datanode`、`hadoop-datanode2`
- `yarn-resourcemanager`、`yarn-nodemanager`
- `hive-metastore`、`kafka`、`mysql`
- `trendradar-ingest`、`trendradar-realtime`、`trendradar-api`
- `trendradar-batch.timer`（每小时 DWD/DWS）、`trendradar-ml.timer`（每 6 小时 ADS/ML）

健康检查 `infra/scripts/healthcheck.sh` 覆盖 HDFS、YARN、Kafka、Hive Metastore、MySQL、Spark SQL，实测全部通过。

## 4. 实测中的两个运维问题

### 4.1 YARN AM 上限阻塞批量作业

两个常驻流任务各占一个 ApplicationMaster；默认 `yarn.scheduler.capacity.maximum-am-resource-percent=0.1`，第三个批量作业一直 `ACCEPTED`。

处理：把该值调到 `0.5`（12 GB 队列允许约 6 GB / 3 个 AM），重启 ResourceManager；流任务会短暂丢失 YARN 应用，restart 后从 checkpoint 恢复。批量作业随后成功拿到 AM。

### 4.2 批量与流任务资源竞争

批量脚本改为 `spark.executor.memory=2g`、`spark.executor.cores=1`，降低与两个 3g/2core 流任务争抢的概率；如果仍排队，演示前可临时停流任务。

## 5. 故障与备份设计（计划/部分验证）

| 实验 | 预期 | 状态 |
|------|------|------|
| 停一个 DataNode | 复制因子 2，数据仍可读；重启后补齐 | 待做 |
| 停 Kafka | 消费暂停，重启后按 checkpoint 继续 | 待做 |
| 重启流任务 | 从 HDFS checkpoint 恢复，不重复累计 | 已验证（RM 重启后恢复） |
| HDFS 元数据备份 | `saveNamespace` + 备份 `/data/hadoop/name` | 待做 |
| 业务数据备份 | `distcp` / `mysqldump` | 待做 |

## 6. 局限与改进

- 单机伪分布式没有真正的高可用；NameNode/RM 都是单点；
- 同一物理盘上的双副本不具备磁盘容错；
- 20 GB 内存下，两个流任务 + 批量 + MySQL/Hive 已经接近上限；
- 后续可扩为 3 节点、复制因子 3，并按队列隔离流/批资源。

## 7. 复现

```bash
bash infra/scripts/healthcheck.sh
systemctl status hadoop-namenode hadoop-datanode hadoop-datanode2
systemctl status yarn-resourcemanager yarn-nodemanager
systemctl status kafka hive-metastore mysql
systemctl list-timers --all | grep trendradar
```
