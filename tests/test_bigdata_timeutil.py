import unittest

from bigdata.common.timeutil import now_iso, to_event_time


class TimeUtilTests(unittest.TestCase):
    def test_dash_time_is_converted_to_iso_with_timezone(self):
        self.assertEqual(
            to_event_time("2025-12-07", "10-33"),
            "2025-12-07T10:33:00+08:00",
        )

    def test_colon_time_is_accepted(self):
        self.assertEqual(
            to_event_time("2025-12-07", "10:33", "UTC"),
            "2025-12-07T10:33:00+00:00",
        )

    def test_invalid_date_is_rejected(self):
        with self.assertRaises(ValueError):
            to_event_time("2025-13-07", "10:33")

    def test_invalid_time_is_rejected(self):
        with self.assertRaises(ValueError):
            to_event_time("2025-12-07", "24:00")

    def test_now_iso_carries_timezone(self):
        self.assertTrue(now_iso().endswith("+08:00"))


if __name__ == "__main__":
    unittest.main()
