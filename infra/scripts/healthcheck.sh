#!/usr/bin/env bash
# Phase 2 全链路健康检查；在 VM 上以 ubuntu 用户执行。
set -u

fail=0
check() {
  local name=$1
  shift
  if "$@" >/tmp/health.out 2>/tmp/health.err; then
    echo "[OK]   $name"
  else
    echo "[FAIL] $name"
    sed -n '1,3p' /tmp/health.err
    fail=1
  fi
}

check "HDFS NameNode" hdfs dfs -ls /
check "YARN NodeManager" yarn node -list
check "Kafka broker" kafka-topics.sh --bootstrap-server localhost:9092 --list
check "Hive Metastore port" bash -c '</dev/tcp/127.0.0.1/9083'
check "MySQL" mysqladmin ping -h 127.0.0.1 --silent
check "Spark SQL + Hive" timeout 120 spark-sql -e "show databases;"

echo
if [ "$fail" -eq 0 ]; then
  echo "ALL CHECKS PASSED"
else
  echo "SOME CHECKS FAILED"
fi
exit "$fail"
