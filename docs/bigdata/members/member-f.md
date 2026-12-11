# 成员 F：可视化与系统集成

## 摘要

用 FastAPI 读取 MySQL 的实时表与 ADS 表，提供 9 个接口；用 ECharts 做单页大屏，支持 10 秒自动刷新、实时新闻流、平台/情感筛选和原文跳转。TrendRadar 原生 HTML 报告与推送保留，作为应用层入口。

## 1. 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 服务与各表行数 |
| GET | `/api/realtime/news` | 实时新闻流，支持 limit/platform/keyword/sentiment/minutes |
| GET | `/api/realtime/hotwords` | 最新窗口热词 TopN |
| GET | `/api/realtime/sentiment` | 最新窗口平台 × 情感 |
| GET | `/api/realtime/platforms` | 各平台最近窗口事件数 |
| GET | `/api/offline/platform-activity` | 离线平台报表 |
| GET | `/api/offline/keywords` | 离线关键词 TopN |
| GET | `/api/offline/sentiment-trend` | 离线情感趋势 |
| GET | `/api/offline/topics` | KMeans/LDA 主题聚类 |

新闻流返回 `title/url/mobile_url/platform_name/news_rank/sentiment_label/event_time`；前端只允许 `http/https` 链接，`target="_blank"` + `rel="noopener noreferrer"`。

## 2. 大屏

- 技术：原生 HTML/CSS/JS + 本地 `echarts.min.js`，无 CDN；
- 布局：KPI → 实时新闻流 → 热词 / 情感 / 平台 / 关键词 / 趋势 / 主题表；
- 刷新：`setInterval(refresh, 10000)`，实测 12 秒内 API 请求从 7 次涨到 21 次，右上角时间同步更新；
- 新闻流：最多 36 条，标题可点击跳原文；平台/情感下拉、标题搜索回车过滤；
- 平台图：从 `/api/realtime/platforms` 取“各平台最近窗口事件数”，不再出现五个 660。

## 3. 实测

- 大屏打开后 KPI：热词 153,375、情感 2,840、新闻流 5,628、平台报表 11、主题 9；
- 新闻流首条为实时微博 `谷江山宣布结婚`，链接指向 `s.weibo.com` 原文；
- 平台图显示 30/30/30/30/30/30/20/20/13/12/10，符合各平台最近窗口的真实计数；
- 浏览器控制台无业务错误（favicon 已用 data URI 处理）。

## 4. 与原功能的关系

- 新大屏只读 MySQL，不直接压 Spark；
- TrendRadar 原生 HTML 报告仍可查看**具体新闻标题与原文链接**，推送逻辑保留；
- 当前 VM 配置：热榜/RSS 开启、调度关闭、AI 分析与翻译开启但 API Key 为空、通知渠道为空，因此原生推送不会发；HTML 报告可生成，但尚未做完整原生流程验收。

## 5. 局限与改进

- 没有登录/鉴权，课程演示环境默认内网；
- 使用 10 秒轮询而非 SSE/WebSocket，实时性够用但会重复请求；
- 新闻流没有服务端分页/游标，只取最近 36 条；
- 平台/关键词筛选是前端触发后重新请求，未做防抖；
- 后续可增加“按关键词跳转原报告”“按情感过滤新闻流”“导出 CSV”。

## 6. 访问方式

```bash
systemctl status trendradar-api
curl http://192.168.147.154:8000/api/health
# 浏览器打开
http://192.168.147.154:8000/
```
