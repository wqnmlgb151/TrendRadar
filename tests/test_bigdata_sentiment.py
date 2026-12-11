import unittest

from bigdata.ingest.sentiment import analyze_sentiment


class SentimentTests(unittest.TestCase):
    def test_positive_title(self):
        result = analyze_sentiment("公司业绩增长并获政府表彰")
        self.assertEqual(result.label, "positive")
        self.assertGreater(result.score, 0)

    def test_negative_title(self):
        result = analyze_sentiment("发生严重事故，多人受伤")
        self.assertEqual(result.label, "negative")
        self.assertLess(result.score, 0)

    def test_neutral_title(self):
        result = analyze_sentiment("今日天气晴朗")
        self.assertEqual(result.label, "neutral")
        self.assertEqual(result.score, 0.0)

    def test_negation_flips_polarity(self):
        result = analyze_sentiment("没有发生事故")
        self.assertEqual(result.label, "positive")
        self.assertGreater(result.score, 0)

    def test_empty_title_is_neutral(self):
        result = analyze_sentiment("   ")
        self.assertEqual(result.label, "neutral")
        self.assertEqual(result.score, 0.0)

    def test_score_stays_in_range(self):
        for title in ("增长", "事故", "增长事故", "没有事故"):
            result = analyze_sentiment(title)
            self.assertGreaterEqual(result.score, -1.0)
            self.assertLessEqual(result.score, 1.0)


if __name__ == "__main__":
    unittest.main()
