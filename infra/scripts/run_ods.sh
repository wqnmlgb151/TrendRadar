#!/usr/bin/env bash
# 运行 Kafka → ODS 入库；默认处理当前可用数据后退出。
# 持续模式：去掉 --once，追加 --trigger "30 seconds"。
set -euo pipefail

source /etc/profile.d/bigdata.sh
cd /opt/trendradar
export PYTHONPATH=/opt/trendradar${PYTHONPATH:+:$PYTHONPATH}

args=("$@")
if [ ${#args[@]} -eq 0 ]; then
  args=(--once)
fi

exec spark-submit --master yarn --deploy-mode client \
  --conf spark.executor.memory=2g \
  bigdata/warehouse/ingest_ods.py "${args[@]}"
