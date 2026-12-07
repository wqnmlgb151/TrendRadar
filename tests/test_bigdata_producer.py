import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from bigdata.ingest import producer
from tests.test_bigdata_source_sqlite import SCHEMA


def create_producer_db(directory: str) -> Path:
    db_path = Path(directory) / "2025-12-27.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.executescript(SCHEMA)
        connection.execute("INSERT INTO platforms (id, name) VALUES ('weibo', '微博')")
        connection.executemany(
            "INSERT INTO news_items "
            "(id, title, platform_id, rank, url, first_crawl_time, last_crawl_time, crawl_count) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (1, "公司业绩增长", "weibo", 1, "https://example.com/1", "10-00", "10-00", 1),
                (2, "发生严重事故", "weibo", 2, "https://example.com/2", "10-00", "10-00", 1),
            ],
        )
        connection.executemany(
            "INSERT INTO rank_history (id, news_item_id, rank, crawl_time) VALUES (?, ?, ?, ?)",
            [(1, 1, 1, "10-00"), (2, 2, 2, "10-00")],
        )
        connection.commit()
    finally:
        connection.close()
    return db_path


class ProducerTests(unittest.TestCase):
    def test_file_sink_writes_events_and_advances_state(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = create_producer_db(directory)
            output = Path(directory) / "events.jsonl"
            state_path = Path(directory) / "state.json"
            stdout = io.StringIO()

            with contextlib.redirect_stdout(stdout):
                code = producer.main(
                    [
                        "--db",
                        str(db_path),
                        "--sink",
                        "file",
                        "--output",
                        str(output),
                        "--state",
                        str(state_path),
                    ]
                )

            lines = output.read_text(encoding="utf-8").splitlines()
            state = json.loads(state_path.read_text(encoding="utf-8"))

        self.assertEqual(code, 0)
        self.assertEqual(len(lines), 2)
        first = json.loads(lines[0])
        self.assertEqual(first["platform_id"], "weibo")
        self.assertEqual(first["crawl_time"], "10:00")
        self.assertIn(first["sentiment"]["label"], ("positive", "neutral", "negative"))
        self.assertIsInstance(first["tokens"], list)
        self.assertEqual(state, {"2025-12-27": 2})

    def test_second_run_skips_processed_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = create_producer_db(directory)
            output = Path(directory) / "events.jsonl"
            state_path = Path(directory) / "state.json"
            args = [
                "--db",
                str(db_path),
                "--sink",
                "file",
                "--output",
                str(output),
                "--state",
                str(state_path),
            ]

            with contextlib.redirect_stdout(io.StringIO()):
                producer.main(args)
                producer.main(args)

            lines = output.read_text(encoding="utf-8").splitlines()

        self.assertEqual(len(lines), 2)

    def test_dry_run_does_not_persist_state(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = create_producer_db(directory)
            state_path = Path(directory) / "state.json"

            with contextlib.redirect_stdout(io.StringIO()):
                code = producer.main(
                    [
                        "--db",
                        str(db_path),
                        "--sink",
                        "dry-run",
                        "--state",
                        str(state_path),
                    ]
                )

        self.assertEqual(code, 0)
        self.assertFalse(state_path.exists())


if __name__ == "__main__":
    unittest.main()
