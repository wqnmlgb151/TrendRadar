CREATE DATABASE IF NOT EXISTS trendradar;

CREATE EXTERNAL TABLE IF NOT EXISTS trendradar.ods_news_event (
  schema_version INT,
  event_id STRING,
  event_time STRING,
  crawl_date STRING,
  crawl_time STRING,
  platform_id STRING,
  platform_name STRING,
  title STRING,
  url STRING,
  mobile_url STRING,
  rank INT,
  source STRING,
  sentiment_label STRING,
  sentiment_score DOUBLE,
  sentiment_method STRING,
  tokens ARRAY<STRING>,
  ingest_ts STRING
)
PARTITIONED BY (dt STRING, hr STRING)
STORED AS PARQUET
LOCATION 'hdfs://localhost:9000/warehouse/trendradar.db/ods_news_event';
