#!/usr/bin/env bash
# 运行实时热词/情感窗口；默认持续运行，追加 --once 处理当前数据后退出。
set -euo pipefail

source /etc/profile.d/bigdata.sh
if [ -f /opt/trendradar/.env ]; then
  set -a
  # shellcheck disable=SC1091
  . /opt/trendradar/.env
  set +a
fi

cd /opt/trendradar
VENV_SITE=$(/opt/trendradar/.venv/bin/python -c 'import site; print(site.getsitepackages()[0])')
export PYTHONPATH=/opt/trendradar:$VENV_SITE${PYTHONPATH:+:$PYTHONPATH}
export PYSPARK_PYTHON=/opt/trendradar/.venv/bin/python
export PYSPARK_DRIVER_PYTHON=/opt/trendradar/.venv/bin/python

exec spark-submit --master yarn --deploy-mode client \
  --conf spark.executor.memory=2g \
  --conf spark.pyspark.python=/opt/trendradar/.venv/bin/python \
  bigdata/streaming/realtime_analytics.py "$@"
