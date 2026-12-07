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

## 当前状态

Phase 0：档位与目录已建立；`bootstrap.sh`、systemd 单元、健康检查脚本在 Phase 2 实现。

## 约定

- 所有大数据运行时数据放 `/data`，不放系统盘。
- 服务由 systemd 管理，VM 重启后自动拉起。
- 配置由档位模板生成，不手工散改；改档位文件后重新执行 bootstrap。
- 密钥只放在 `/etc/bigdata/secrets.env`（不提交）。
