#!/usr/bin/env bash
# 运行 DWD + DWS 批处理；参数为日期，默认今天。
set -euo pipefail

source /etc/profile.d/bigdata.sh
cd /opt/trendradar
export PYTHONPATH=/opt/trendradar${PYTHONPATH:+:$PYTHONPATH}
DT=${1:-$(date +%F)}

spark-submit --master yarn --deploy-mode client --conf spark.executor.memory=2g --conf spark.executor.cores=1 \
  bigdata/warehouse/build_dwd.py --dt "$DT"
spark-submit --master yarn --deploy-mode client --conf spark.executor.memory=2g --conf spark.executor.cores=1 \
  bigdata/warehouse/build_dws.py --dt "$DT"
