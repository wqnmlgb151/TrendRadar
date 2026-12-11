CREATE DATABASE IF NOT EXISTS trendradar;

CREATE EXTERNAL TABLE IF NOT EXISTS trendradar.dwd_news_detail (
  event_id STRING,
  event_time TIMESTAMP,
  crawl_date STRING,
  crawl_time STRING,
  platform_id STRING,
  platform_name STRING,
  title STRING,
  url STRING,
  mobile_url STRING,
  rank INT,
  sentiment_label STRING,
  sentiment_score DOUBLE,
  tokens ARRAY<STRING>,
  ingest_ts TIMESTAMP
)
PARTITIONED BY (dt STRING)
STORED AS PARQUET
LOCATION 'hdfs://localhost:9000/warehouse/trendradar.db/dwd_news_detail';
