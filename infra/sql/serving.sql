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
