CREATE DATABASE IF NOT EXISTS trendradar;

CREATE EXTERNAL TABLE IF NOT EXISTS trendradar.dws_platform_hourly (
  hr STRING,
  platform_id STRING,
  platform_name STRING,
  event_count BIGINT,
  unique_news BIGINT,
  avg_rank DOUBLE,
  positive_count BIGINT,
  neutral_count BIGINT,
  negative_count BIGINT
)
PARTITIONED BY (dt STRING)
STORED AS PARQUET
LOCATION 'hdfs://localhost:9000/warehouse/trendradar.db/dws_platform_hourly';

CREATE EXTERNAL TABLE IF NOT EXISTS trendradar.dws_keyword_hourly (
  hr STRING,
  platform_id STRING,
  keyword STRING,
  mention_count BIGINT
)
PARTITIONED BY (dt STRING)
STORED AS PARQUET
LOCATION 'hdfs://localhost:9000/warehouse/trendradar.db/dws_keyword_hourly';

CREATE EXTERNAL TABLE IF NOT EXISTS trendradar.dws_sentiment_hourly (
  hr STRING,
  platform_id STRING,
  sentiment_label STRING,
  event_count BIGINT
)
PARTITIONED BY (dt STRING)
STORED AS PARQUET
LOCATION 'hdfs://localhost:9000/warehouse/trendradar.db/dws_sentiment_hourly';
