# 成员 B：分布式存储与运维

## 负责范围

搭建并维护 HDFS + YARN + Kafka + Hive Metastore + MySQL 的单机伪分布式环境。

- VM 初始化、JDK / Hadoop / Hive / Spark / Kafka / MySQL 安装。
- HDFS 目录、副本、YARN 资源、Kafka 持久化配置。
- systemd 服务、健康检查、备份与故障恢复。
- 容量规划与资源档位。

## 代码与配置位置

| 文件 | 作用 |
|------|------|
| `infra/vm/bootstrap.sh` | 一键安装与配置 |
| `infra/vm/conf/` | core-site / hdfs-site / yarn-site / mapred-site / hive-site 模板 |
| `infra/vm/systemd/` | 服务单元 |
| `infra/scripts/hdfs-init.sh` | 目录与权限初始化 |
| `infra/scripts/kafka-init.sh` | Topic 初始化 |
| `infra/scripts/healthcheck.sh` | 全链路健康检查 |
| `infra/profiles/*.env` | 16G / 20G / 32G 档位 |

## 实验设计

| 实验 | 操作 | 指标 |
|------|------|------|
| 容量规划 | 按事件量、复制因子、保留期估算 | 原始/副本/峰值占用 |
| 副本容错 | 停一个 DataNode | 读可用性、副本补齐时间 |
| NameNode 恢复 | 重启 NameNode | 启动耗时、元数据完整性 |
| YARN 资源 | 调整 NM 内存/vcore | 任务排队时间、失败率 |
| Kafka 持久化 | 重启 Broker | 消息不丢、消费位点 |
| 备份恢复 | distcp + mysqldump | 恢复耗时、校验结果 |

## 报告结构

1. 背景：为什么选 HDFS + YARN，而不是对象存储。
2. 部署：单机拓扑、目录、服务与端口。
3. 容量规划：公式、参数、结论。
4. 容错：副本、故障注入、恢复步骤。
5. 运维：监控、备份、常见故障。
6. 局限：单机同磁盘不防磁盘故障，生产建议 3 节点。

## 验收

- [ ] `healthcheck.sh` 全绿。
- [ ] VM 重启后服务自动拉起。
- [ ] 停一个 DataNode 后数据仍可读，重启后副本恢复。
- [ ] 备份文件可恢复到空目录。
