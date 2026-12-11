#!/usr/bin/env bash
# 初始化 Kafka Topic；在 VM 上以 ubuntu 用户执行。
set -euo pipefail

BROKER=${KAFKA_BROKER:-localhost:9092}

for topic in trendradar.news.raw trendradar.news.dlq trendradar.analytics.realtime; do
  kafka-topics.sh --bootstrap-server "$BROKER" \
    --create --if-not-exists \
    --topic "$topic" \
    --partitions 2 \
    --replication-factor 1
done

kafka-topics.sh --bootstrap-server "$BROKER" --describe
