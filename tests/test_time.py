import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from trendradar.utils.time import (
    calculate_days_old,
    format_iso_time_friendly,
    is_within_days,
)


class TimeTests(unittest.TestCase):
    def assert_equivalent_timestamp(self, stamp):
        now = datetime(2026, 10, 2, 5, tzinfo=timezone.utc)
        with patch("trendradar.utils.time.get_configured_time", return_value=now):
            self.assertAlmostEqual(
                calculate_days_old(stamp),
                (86400 - 0.5) / 86400,
                places=6,
            )
            self.assertTrue(is_within_days(stamp, 1))
        self.assertEqual(
            format_iso_time_friendly(stamp, "Asia/Shanghai"),
            "10-01 13:00",
        )

    def test_equivalent_fractional_timestamps(self):
        for stamp in (
            "2026-10-01T00:00:00.500-05:00",
            "2026-10-01T05:00:00.500Z",
            "2026-10-01T13:00:00.500+08:00",
            "2026-10-01T05:00:00.500",
        ):
            with self.subTest(stamp=stamp):
                self.assert_equivalent_timestamp(stamp)

    def test_fractional_negative_offset_at_freshness_boundary(self):
        now = datetime(2026, 10, 2, 3, tzinfo=timezone.utc)
        with patch("trendradar.utils.time.get_configured_time", return_value=now):
            self.assertTrue(is_within_days("2026-10-01T00:00:00.500-05:00", 1))
            self.assertFalse(is_within_days("2026-09-30T00:00:00.500-05:00", 1))

    def test_invalid_timestamp_and_disabled_filter_fallbacks(self):
        self.assertIsNone(calculate_days_old("invalid"))
        self.assertTrue(is_within_days("invalid", 1))
        self.assertTrue(is_within_days("2020-01-01T00:00:00Z", 0))


if __name__ == "__main__":
    unittest.main()
