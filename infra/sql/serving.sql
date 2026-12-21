-- TrendRadar serving 库：实时窗口结果
CREATE TABLE IF NOT EXISTS rt_hotword_window (
  window_start DATETIME NOT NULL,
  window_end DATETIME NOT NULL,
  platform_id VARCHAR(64) NOT NULL,
  keyword VARCHAR(128) NOT NULL,
  mention_count BIGINT NOT NULL DEFAULT 0,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (window_start, window_end, platform_id, keyword),
  KEY idx_rt_hotword_window_end (window_end),
  KEY idx_rt_hotword_platform (platform_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS rt_sentiment_window (
  window_start DATETIME NOT NULL,
  window_end DATETIME NOT NULL,
  platform_id VARCHAR(64) NOT NULL,
  sentiment_label VARCHAR(16) NOT NULL,
  event_count BIGINT NOT NULL DEFAULT 0,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (window_start, window_end, platform_id, sentiment_label),
  KEY idx_rt_sentiment_window_end (window_end),
  KEY idx_rt_sentiment_platform (platform_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS rt_news_feed (
  event_id VARCHAR(40) NOT NULL,
  event_time DATETIME NOT NULL,
  crawl_date VARCHAR(16) NOT NULL,
  crawl_time VARCHAR(8) NOT NULL,
  platform_id VARCHAR(64) NOT NULL,
  platform_name VARCHAR(128) NOT NULL DEFAULT '',
  title VARCHAR(512) NOT NULL,
  url VARCHAR(1024) NOT NULL DEFAULT '',
  mobile_url VARCHAR(1024) NOT NULL DEFAULT '',
  news_rank INT NOT NULL DEFAULT 0,
  sentiment_label VARCHAR(16) NOT NULL DEFAULT 'neutral',
  sentiment_score DOUBLE NOT NULL DEFAULT 0,
  ingest_ts DATETIME NULL,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (event_id),
  KEY idx_rt_news_time (event_time),
  KEY idx_rt_news_platform_time (platform_id, event_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS rt_news_report_time (
  item_key CHAR(40) NOT NULL,
  platform_id VARCHAR(64) NOT NULL,
  crawl_date VARCHAR(16) NOT NULL,
  report_time DATETIME NOT NULL,
  source VARCHAR(24) NOT NULL DEFAULT 'source_updated',
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (item_key),
  KEY idx_report_time (report_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ads_platform_activity (
  dt VARCHAR(16) NOT NULL,
  platform_id VARCHAR(64) NOT NULL,
  platform_name VARCHAR(128) NOT NULL DEFAULT '',
  event_count BIGINT NOT NULL DEFAULT 0,
  unique_news BIGINT NOT NULL DEFAULT 0,
  avg_rank DOUBLE NOT NULL DEFAULT 0,
  positive_count BIGINT NOT NULL DEFAULT 0,
  neutral_count BIGINT NOT NULL DEFAULT 0,
  negative_count BIGINT NOT NULL DEFAULT 0,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (dt, platform_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ads_keyword_topn (
  dt VARCHAR(16) NOT NULL,
  keyword VARCHAR(128) NOT NULL,
  mention_count BIGINT NOT NULL DEFAULT 0,
  rank_no INT NOT NULL DEFAULT 0,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (dt, keyword)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ads_sentiment_trend (
  dt VARCHAR(16) NOT NULL,
  hr VARCHAR(8) NOT NULL,
  sentiment_label VARCHAR(16) NOT NULL,
  event_count BIGINT NOT NULL DEFAULT 0,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (dt, hr, sentiment_label)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ads_topic_cluster (
  dt VARCHAR(16) NOT NULL,
  method VARCHAR(16) NOT NULL,
  cluster_id INT NOT NULL,
  cluster_name VARCHAR(255) NOT NULL DEFAULT '',
  news_count BIGINT NOT NULL DEFAULT 0,
  top_terms VARCHAR(1024) NOT NULL DEFAULT '',
  metric DOUBLE NOT NULL DEFAULT 0,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (dt, method, cluster_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
