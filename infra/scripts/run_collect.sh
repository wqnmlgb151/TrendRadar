#!/usr/bin/env bash
# 抓取当前热榜并写入 Kafka；由 API 采集调度器按可配置间隔触发。
set -euo pipefail

source /etc/profile.d/bigdata.sh
cd /opt/trendradar
export PATH="$HOME/.local/bin:$PATH"

exec uv run python -m bigdata.ingest.source_crawler --sink kafka --max-print 0
