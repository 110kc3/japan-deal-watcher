import unittest
from unittest.mock import patch, MagicMock
from watcher.fetcher import DealFetcher, classify_condition

class TestFetcher(unittest.TestCase):
    def setUp(self):
        self.fetcher = DealFetcher(rate=0.025, enable_mercapi=False)

    def test_classify_condition_broken(self):
        broken_text = "本体は電源は入りますがゲーム読み込みが出来ません。ジャンク品です。"
        res = classify_condition(broken_text)
        self.assertTrue(res["is_broken"])
        self.assertEqual(res["condition_type"], "broken")
        self.assertIn("Uszkodzony", res["condition_badge"])

    def test_classify_condition_untested(self):
        untested_text = "充電器がない為動作未確認です。現状渡しとなります。"
        res = classify_condition(untested_text)
        self.assertFalse(res["is_broken"])
        self.assertTrue(res["is_untested"])
        self.assertEqual(res["condition_type"], "untested_opportunity")
        self.assertIn("niesprawdzone", res["condition_badge"])

    def test_classify_condition_working(self):
        working_text = "動作確認済みです。ボタン操作良好、液晶綺麗です。"
        res = classify_condition(working_text)
        self.assertFalse(res["is_broken"])
        self.assertFalse(res["is_untested"])
        self.assertTrue(res["is_working"])
        self.assertEqual(res["condition_type"], "confirmed_working")

    def test_classify_condition_empty_text_is_unknown(self):
        res = classify_condition("")
        self.assertFalse(res["is_broken"])
        self.assertTrue(res["is_untested"])
        self.assertIsNone(res["is_working"])
        self.assertEqual(res["condition_type"], "unknown")
        self.assertIn("Nieznany", res["condition_badge"])

    def test_classify_condition_negation(self):
        negation_text = "液晶画面割れなし。ボタン故障はありません。美品。"
        res = classify_condition(negation_text)
        self.assertFalse(res["is_broken"])

    def test_http_observation_records_seller_title_and_time(self):
        with patch("urllib.request.urlopen") as mock_open:
            mock_resp = MagicMock()
            mock_resp.read.return_value = b'<meta name="product:price:amount" content="5000"/><title>PSP-2000 \xe6\x9c\xac\xe4\xbd\x93 - Mercari</title>'
            mock_resp.__enter__.return_value = mock_resp
            mock_open.return_value = mock_resp
            res = self.fetcher.fetch_item_info("m999888777", {"model": "PSP-2000", "target_price_jpy": 1})
        self.assertEqual(res["availability"], "available")
        self.assertEqual(res["price_jpy"], 5000)
        self.assertEqual(res["seller_title"], "PSP-2000 本体")
        self.assertIsNotNone(res["observed_at"])

    def test_sold_item_detection(self):
        with patch("urllib.request.urlopen") as mock_open:
            mock_resp = MagicMock()
            mock_resp.read.return_value = b'<meta name="robots" content="noindex"/><meta name="product:price:amount" content="12000"/><title>X - Mercari</title>'
            mock_resp.__enter__.return_value = mock_resp
            mock_open.return_value = mock_resp
            res = self.fetcher.fetch_item_info("m111222333", {"target_price_jpy": 1})
        self.assertEqual(res["availability"], "sold")

    def test_not_found_is_removed_and_price_is_not_taken_from_target(self):
        import urllib.error
        with patch("urllib.request.urlopen") as mock_open:
            mock_open.side_effect = urllib.error.HTTPError("url", 404, "Not Found", {}, None)
            res = self.fetcher.fetch_item_info("m1234567890", {"target_price_jpy": 10000})
        self.assertEqual(res["availability"], "removed")
        self.assertIsNone(res["price_jpy"])

    def test_network_failure_is_an_error_not_a_sale(self):
        with patch("urllib.request.urlopen") as mock_open:
            mock_open.side_effect = TimeoutError()
            res = self.fetcher.fetch_item_info("m1234567890", {"target_price_jpy": 10000})
        self.assertEqual(res["availability"], "fetch_error")
        self.assertIsNone(res["observed_at"])

    def test_unrelated_mercapi_error_is_not_treated_as_removed(self):
        client = MagicMock()
        client.item.side_effect = ValueError("missing data field")
        self.fetcher.enable_mercapi = True
        self.fetcher.mercapi_client = client
        with patch.object(self.fetcher, "_get_loop") as loop, patch("urllib.request.urlopen") as mock_open:
            loop.return_value.run_until_complete.side_effect = ValueError("missing data field")
            mock_open.side_effect = TimeoutError()
            res = self.fetcher.fetch_item_info("m1234567890", {})
        self.assertEqual(res["availability"], "fetch_error")

    def test_synthetic_target_is_not_an_offer(self):
        res = self.fetcher.fetch_item_info("danshari_box", {"target_price_jpy": 3000})
        self.assertEqual(res["availability"], "search_target")
        self.assertIsNone(res["price_jpy"])

if __name__ == "__main__":
    unittest.main()
