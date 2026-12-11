#!/usr/bin/env bash
# 启动 FastAPI + 大屏；监听 0.0.0.0:8000。
set -euo pipefail

source /etc/profile.d/bigdata.sh
if [ -f /opt/trendradar/.env ]; then
  set -a
  # shellcheck disable=SC1091
  . /opt/trendradar/.env
  set +a
fi

cd /opt/trendradar
export PYTHONPATH=/opt/trendradar${PYTHONPATH:+:$PYTHONPATH}
exec /opt/trendradar/.venv/bin/uvicorn bigdata.serving.api:app \
  --host 0.0.0.0 \
  --port "${API_PORT:-8000}"
