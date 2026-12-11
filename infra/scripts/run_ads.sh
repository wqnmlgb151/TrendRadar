#!/usr/bin/env bash
# 运行 ADS 报表 + KMeans + LDA；参数为日期，默认今天。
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

DT=${1:-$(date +%F)}

spark-submit --master yarn --deploy-mode client --conf spark.executor.memory=2g --conf spark.executor.cores=1 \
  bigdata/batch/report_sql.py --dt "$DT"
spark-submit --master yarn --deploy-mode client --conf spark.executor.memory=2g --conf spark.executor.cores=1 \
  bigdata/batch/ml_kmeans.py --dt "$DT"
spark-submit --master yarn --deploy-mode client --conf spark.executor.memory=2g --conf spark.executor.cores=1 \
  bigdata/batch/ml_lda.py --dt "$DT"
