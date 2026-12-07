import unittest

from bigdata.tools.doctor import recommend_profile


class DoctorRecommendationTests(unittest.TestCase):
    def test_small_host_gets_small_profile(self):
        self.assertEqual(recommend_profile(12.0, 4), "small-16g")

    def test_twenty_gigabyte_host_gets_medium_profile(self):
        self.assertEqual(recommend_profile(20.0, 8), "medium-20g")

    def test_large_host_gets_large_profile(self):
        self.assertEqual(recommend_profile(32.0, 16), "large-32g")

    def test_unknown_memory_falls_back_to_default(self):
        self.assertEqual(recommend_profile(None, 8), "medium-20g")


if __name__ == "__main__":
    unittest.main()
