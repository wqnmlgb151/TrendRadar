#!/usr/bin/env bash
# 定时抓取当前热榜并写入 Kafka；由 trendradar-collect.timer 每 10 分钟触发。
set -euo pipefail

source /etc/profile.d/bigdata.sh
cd /opt/trendradar
export PATH="$HOME/.local/bin:$PATH"

exec uv run python -m bigdata.ingest.source_crawler --sink kafka --max-print 0
