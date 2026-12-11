import unittest

from bigdata.ingest.tokenizer import tokenize


class TokenizerTests(unittest.TestCase):
    def test_fallback_tokenizer_keeps_keywords(self):
        tokens = tokenize("人工智能技术取得突破", use_jieba=False)
        self.assertIn("人工", tokens)
        self.assertIn("智能", tokens)
        self.assertIn("突破", tokens)

    def test_url_is_removed(self):
        tokens = tokenize("热点新闻 https://example.com/a?b=1", use_jieba=False)
        self.assertNotIn("https", tokens)
        self.assertNotIn("example", tokens)
        self.assertIn("热点", tokens)

    def test_stopwords_are_removed(self):
        self.assertEqual(tokenize("的 的 的", use_jieba=False), [])

    def test_tokens_are_deduplicated(self):
        tokens = tokenize("AI AI 技术", use_jieba=False)
        self.assertEqual(tokens.count("ai"), 1)
        self.assertIn("技术", tokens)

    def test_max_tokens_is_respected(self):
        tokens = tokenize("人工智能技术", use_jieba=False, max_tokens=2)
        self.assertEqual(len(tokens), 2)


if __name__ == "__main__":
    unittest.main()
