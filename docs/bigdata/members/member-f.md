# 成员 F：可视化与系统集成

## 负责范围

FastAPI 查询服务 + ECharts 大屏，并保留 TrendRadar 原生报告/推送入口。

- 实时接口：热词、情感。
- 离线接口：平台活跃度、主题聚类、情感趋势。
- 10 秒轮询刷新；本地 ECharts 资源，不依赖 CDN。
- 与 TrendRadar `index.html`、通知推送做入口集成。

## 代码位置

| 文件 | 作用 |
|------|------|
| `bigdata/serving/api.py` | FastAPI 应用 |
| `bigdata/serving/db.py` | MySQL 连接与查询 |
| `bigdata/serving/static/` | ECharts 资源与单页大屏 |
| `infra/sql/serving.sql` | serving 库表结构 |

## 接口草案

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 服务与数据库状态 |
| GET | `/api/realtime/hotwords?limit=20` | 最近窗口热词 |
| GET | `/api/realtime/sentiment?window=5m` | 最近窗口情感占比 |
| GET | `/api/offline/platform-activity?dt=` | 平台活跃度 |
| GET | `/api/offline/topics?dt=` | 主题聚类 |
| GET | `/api/offline/sentiment-trend?dt=` | 情感趋势 |

## 实验设计

| 实验 | 变量 | 指标 |
|------|------|------|
| API 延迟 | 并发 1 / 10 / 50 | P50 / P95 / P99 |
| 刷新机制 | 5 / 10 / 30 秒 | 数据新鲜度、请求量 |
| 端到端延迟 | 事件产生 → 大屏可见 | 秒 |
| 降级 | MySQL 断开 | 错误提示、恢复时间 |
| 集成 | TrendRadar 报告/推送 | 入口可达、原功能不受影响 |

## 报告结构

1. 背景：为什么保留应用层，另做大屏。
2. 设计：接口、数据表、刷新机制。
3. 实现：FastAPI、ECharts、静态资源。
4. 联调：跨域、时间字段、空数据。
5. 实验：延迟、刷新、降级。
6. 演示脚本。

## 验收

- [ ] 大屏四类图表随回放变化。
- [ ] API P95 < 200 ms（本地）。
- [ ] MySQL 断开时页面有明确提示。
- [ ] TrendRadar 原生报告与推送仍可用。
