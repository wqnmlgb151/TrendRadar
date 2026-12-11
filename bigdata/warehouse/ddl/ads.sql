CREATE DATABASE IF NOT EXISTS trendradar;

CREATE EXTERNAL TABLE IF NOT EXISTS trendradar.ads_platform_activity (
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
LOCATION 'hdfs://localhost:9000/warehouse/trendradar.db/ads_platform_activity';

CREATE EXTERNAL TABLE IF NOT EXISTS trendradar.ads_keyword_topn (
  keyword STRING,
  mention_count BIGINT,
  rank_no INT
)
PARTITIONED BY (dt STRING)
STORED AS PARQUET
LOCATION 'hdfs://localhost:9000/warehouse/trendradar.db/ads_keyword_topn';

CREATE EXTERNAL TABLE IF NOT EXISTS trendradar.ads_sentiment_trend (
  hr STRING,
  sentiment_label STRING,
  event_count BIGINT
)
PARTITIONED BY (dt STRING)
STORED AS PARQUET
LOCATION 'hdfs://localhost:9000/warehouse/trendradar.db/ads_sentiment_trend';

CREATE EXTERNAL TABLE IF NOT EXISTS trendradar.ads_topic_cluster (
  cluster_id INT,
  cluster_name STRING,
  news_count BIGINT,
  top_terms STRING,
  metric DOUBLE
)
PARTITIONED BY (dt STRING, method STRING)
STORED AS PARQUET
LOCATION 'hdfs://localhost:9000/warehouse/trendradar.db/ads_topic_cluster';
