# 基础设施

本目录存放 VM 初始化、资源配置档位与运维脚本。

## 档位

| 档位 | VM | 用途 |
|------|----|------|
| `small-16g` | 16 GB / 6 vCPU | 最低可跑，流批错峰 |
| `medium-20g` | 20 GB / 8 vCPU | 默认档，流 + 轻批 |
| `large-32g` | 32 GB / 12 vCPU | 独立服务器，容错实验 |

档位文件：`infra/profiles/*.env`。

## VM 规格（默认档）

- CPU：2 处理器 × 4 核 = 8 vCPU
- 内存：20 GB
- 系统盘：60 GB
- 数据盘：140 GB，挂载 `/data`
- swap：8 GB 文件
- Ubuntu 22.04 LTS，JDK 11，Python 3.11（PySpark）

## 目录规划

```
infra/
├── profiles/          # 资源档位
├── vm/
│   ├── bootstrap.sh   # Phase 2 实现
│   ├── conf/          # Hadoop/Hive/Spark 配置模板
│   └── systemd/       # 服务单元
├── scripts/           # 初始化与健康检查
└── sql/               # metastore / serving 建库脚本
```

## 当前状态（2026-12-11）

Phase 2 已完成并在 VM（Ubuntu 24.04.5，8 vCPU / 20 GB / 200 GB）上跑通：

- Hadoop 3.3.6：NameNode + 2 DataNode（复制因子 2）+ YARN RM/NM
- Hive 3.1.3：Metastore（MySQL 8.0.46），schema 3.1.0
- Spark 3.5.3：Spark SQL 读 Hive，PySpark on YARN 通过
- Kafka 3.7.2：KRaft，3 个 Topic
- TrendRadar：`/opt/trendradar`，Producer 已向 Kafka 写入 5598 条事件
- 常驻服务：`trendradar-ingest`（Kafka→ODS）、`trendradar-realtime`（实时窗口 + 新闻流）、`trendradar-api`（FastAPI/ECharts，`:8000`）
- 定时任务：API 内置采集调度器（默认 5 分钟，可页面配置；原 `trendradar-collect.timer` 已停用）、`trendradar-batch.timer`（每小时 DWD/DWS）、`trendradar-ml.timer`（每 6 小时 ADS/MLlib）

配置模板在 `vm/conf/`，systemd 单元在 `vm/systemd/`，初始化与健康检查在 `scripts/`。
`bootstrap.sh` 尚未单独脚本化（本次按模板手工部署），后续可把步骤沉淀为一键脚本。

## 约定

- 所有大数据运行时数据放 `/data`，不放系统盘。
- 服务由 systemd 管理，VM 重启后自动拉起。
- 配置由档位模板生成，不手工散改；改档位文件后重新执行 bootstrap。
- 密钥只放在 `/etc/bigdata/secrets.env`（不提交）。
