import unittest

from bigdata.common.schema import (
    NewsEvent,
    Sentiment,
    build_event_id,
    normalize_crawl_time,
)


class EventSchemaTests(unittest.TestCase):
    def make_event(self, **overrides):
        event_time = "2025-12-07T10:33:00+08:00"
        values = {
            "event_id": build_event_id("weibo", "https://example.com/a", "测试标题", event_time, 3),
            "event_time": event_time,
            "crawl_date": "2025-12-07",
            "crawl_time": "10-33",
            "platform_id": "weibo",
            "platform_name": "微博",
            "title": "测试标题",
            "url": "https://example.com/a",
            "mobile_url": "https://m.example.com/a",
            "rank": 3,
            "sentiment": Sentiment("negative", -0.6),
            "tokens": ["测试", "标题"],
            "ingest_ts": "2025-12-07T10:33:05+08:00",
        }
        values.update(overrides)
        return NewsEvent(**values)

    def test_normalize_crawl_time_accepts_dash_and_colon(self):
        self.assertEqual(normalize_crawl_time("10-33"), "10:33")
        self.assertEqual(normalize_crawl_time("10:33"), "10:33")

    def test_normalize_crawl_time_rejects_invalid_value(self):
        with self.assertRaises(ValueError):
            normalize_crawl_time("24:01")
        with self.assertRaises(ValueError):
            normalize_crawl_time("10-3")

    def test_json_roundtrip_keeps_all_fields(self):
        event = self.make_event()
        restored = NewsEvent.from_json(event.to_json())

        self.assertEqual(restored.event_id, event.event_id)
        self.assertEqual(restored.crawl_time, "10:33")
        self.assertEqual(restored.sentiment.label, "negative")
        self.assertAlmostEqual(restored.sentiment.score, -0.6)
        self.assertEqual(restored.tokens, ["测试", "标题"])

    def test_event_id_is_stable_and_sensitive_to_rank(self):
        first = build_event_id("weibo", "https://example.com/a", "测试标题", "2025-12-07T10:33:00+08:00", 3)
        second = build_event_id("weibo", "https://example.com/a", "测试标题", "2025-12-07T10:33:00+08:00", 3)
        changed = build_event_id("weibo", "https://example.com/a", "测试标题", "2025-12-07T10:33:00+08:00", 4)

        self.assertEqual(first, second)
        self.assertNotEqual(first, changed)

    def test_missing_title_is_rejected(self):
        with self.assertRaises(ValueError):
            self.make_event(title="   ")

    def test_naive_event_time_is_rejected(self):
        with self.assertRaises(ValueError):
            self.make_event(event_time="2025-12-07T10:33:00")

    def test_invalid_sentiment_label_is_rejected(self):
        with self.assertRaises(ValueError):
            Sentiment(label="angry", score=0.5)

    def test_from_dict_accepts_plain_sentiment_dict(self):
        event = self.make_event()
        payload = event.to_dict()
        payload["sentiment"] = {"label": "positive", "score": 0.8, "method": "lexicon"}

        restored = NewsEvent.from_dict(payload)

        self.assertEqual(restored.sentiment.label, "positive")
        self.assertAlmostEqual(restored.sentiment.score, 0.8)


if __name__ == "__main__":
    unittest.main()
