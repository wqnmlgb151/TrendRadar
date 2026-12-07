import sqlite3
import tempfile
import unittest
from pathlib import Path

from bigdata.ingest.source_sqlite import (
    iter_observations,
    parse_db_date,
    read_batch,
    read_observations,
)

SCHEMA = """
CREATE TABLE platforms (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    is_active INTEGER DEFAULT 1,
    updated_at TEXT
);
CREATE TABLE news_items (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    platform_id TEXT,
    rank INTEGER,
    url TEXT,
    mobile_url TEXT,
    first_crawl_time TEXT,
    last_crawl_time TEXT,
    crawl_count INTEGER,
    created_at TEXT,
    updated_at TEXT
);
CREATE TABLE rank_history (
    id INTEGER PRIMARY KEY,
    news_item_id INTEGER,
    rank INTEGER,
    crawl_time TEXT,
    created_at TEXT
);
"""


def create_sample_db(directory: str) -> Path:
    db_path = Path(directory) / "2025-12-27.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.executescript(SCHEMA)
        connection.execute(
            "INSERT INTO platforms (id, name) VALUES (?, ?)",
            ("weibo", "微博"),
        )
        connection.execute(
            "INSERT INTO news_items "
            "(id, title, platform_id, rank, url, mobile_url, first_crawl_time, last_crawl_time, crawl_count) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (1, "测试标题一", "weibo", 1, "https://example.com/1", "", "09-00", "11-00", 2),
        )
        connection.execute(
            "INSERT INTO news_items "
            "(id, title, platform_id, rank, url, mobile_url, first_crawl_time, last_crawl_time, crawl_count) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (2, "测试标题二", "weibo", 2, "https://example.com/2", "", "10-00", "10-00", 1),
        )
        connection.executemany(
            "INSERT INTO rank_history (id, news_item_id, rank, crawl_time) VALUES (?, ?, ?, ?)",
            [
                (1, 1, 1, "10-00"),
                (2, 2, 2, "10-00"),
                (3, 1, 2, "11-00"),
            ],
        )
        connection.commit()
    finally:
        connection.close()
    return db_path


class SqliteSourceTests(unittest.TestCase):
    def test_parse_db_date(self):
        self.assertEqual(parse_db_date(Path("output/news/2025-12-27.db")), "2025-12-27")

    def test_read_observations_supports_watermark(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = create_sample_db(directory)
            all_rows = read_observations(db_path)
            new_rows = read_observations(db_path, after_id=1)

        self.assertEqual([row.history_id for row in all_rows], [1, 2, 3])
        self.assertEqual([row.history_id for row in new_rows], [2, 3])

    def test_read_batch_builds_events(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = create_sample_db(directory)
            batch = read_batch(db_path)

        self.assertEqual(batch.rows, 3)
        self.assertEqual(len(batch.events), 3)
        self.assertEqual(batch.max_history_id, 3)
        self.assertEqual(batch.events[0].event_time, "2025-12-27T10:00:00+08:00")
        self.assertEqual(batch.events[0].platform_name, "微博")
        self.assertEqual(len(batch.events[0].event_id), 40)

    def test_new_only_mode_keeps_first_crawl_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = create_sample_db(directory)
            batch = read_batch(db_path, mode="new-only")

        self.assertEqual(len(batch.events), 1)
        self.assertEqual(batch.events[0].title, "测试标题二")
        self.assertEqual(batch.skipped, 2)

    def test_iter_observations_walks_all_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = create_sample_db(directory)
            rows = list(iter_observations(db_path, batch_size=2))

        self.assertEqual([row.history_id for row in rows], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
