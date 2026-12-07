import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from bigdata.tools import replay
from tests.test_bigdata_source_sqlite import create_sample_db


class ReplayTests(unittest.TestCase):
    def test_replay_respects_limit_and_writes_file(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = create_sample_db(directory)
            output = Path(directory) / "replay.jsonl"

            with contextlib.redirect_stdout(io.StringIO()):
                code = replay.main(
                    [
                        "--db",
                        str(db_path),
                        "--rate",
                        "0",
                        "--sink",
                        "file",
                        "--output",
                        str(output),
                        "--limit",
                        "2",
                    ]
                )

            lines = output.read_text(encoding="utf-8").splitlines()

        self.assertEqual(code, 0)
        self.assertEqual(len(lines), 2)


if __name__ == "__main__":
    unittest.main()
