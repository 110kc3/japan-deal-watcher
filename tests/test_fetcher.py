import unittest
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from watcher.fetcher import DealFetcher, classify_condition, is_not_found_error, parse_mercari_html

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

    def assert_condition_type(self, expected, phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertEqual(classify_condition(phrase)["condition_type"], expected)

    def test_power_on_or_reset_alone_is_not_confirmed_working(self):
        self.assert_condition_type("untested_opportunity", [
            "PSP-3000 本体 起動確認のみ",
            "動作確認済み（起動のみ）",
            "起動確認済み 本体",
            "初期化済みです。",
            "起動確認できませんでした",
            "動作確認はできていません",
            "動作確認できておらず",
            "起動確認しておりません",
        ])

    def test_console_that_does_not_power_on_is_broken(self):
        self.assert_condition_type("broken", [
            "初期化済みですが電源が入りません",
            "動作確認済みでしたが電源がつきません",
            "電源は入りません",
            "電源入らず",
            "起動できません",
            "ジャンク 電源が入らなくなりました",
        ])

    def test_junk_sale_is_never_confirmed_working(self):
        self.assert_condition_type("unknown", [
            "PSP-3000 ジャンク 初期化済み",
            "PSP-3000 本体 ジャンク",
            "動作確認済みですがジャンク品として出品します",
            "カビなし ジャンク",
        ])

    def test_reversed_working_claim_is_not_confirmed(self):
        self.assert_condition_type("unknown", [
            "動作品ではありません",
            "不動作品です",
            "完動品ではない",
            "動作確認済みではございません",
            "動作品かどうか不明",
        ])

    def test_genuine_working_claims_stay_confirmed(self):
        self.assert_condition_type("confirmed_working", [
            "動作確認済み、初期化済みです",
            "初期化/動作確認済",
            "動作確認、初期化済み",
            "起動確認、動作確認済み",
            "作動確認済",
            "【動作品】Nikon TW2D",
            "ジャンクではありません。動作確認済みです",
            "動作確認済みです。電源は入ります",
        ])

    def test_denied_defect_is_not_broken(self):
        self.assert_condition_type("confirmed_working", [
            "レンズにカビが見られません 動作確認済み",
            "スティックドリフトもありません 動作確認済み",
            "故障ではありません 動作確認済み",
            "液漏れがなく動作確認済み",
            "カビありません。動作確認済み",
        ])

    def test_defect_next_to_a_denial_stays_broken(self):
        self.assert_condition_type("broken", [
            "ヒビが無数にあります 動作確認済み",
            "故障がないわけではありません 動作確認済み",
            "故障がないとは言えません 動作確認済み",
            "故障がないか不明",
            "ドリフトが確認済み",
            "液漏れもありませんが、画面割れがあります",
            "カビが見られます 動作確認済み",
        ])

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

    def test_only_a_404_status_means_removed(self):
        too_many = Exception("429 Too Many Requests for m21958640471")
        missing = Exception("gone")
        missing.response = SimpleNamespace(status_code=404)
        limited = Exception("not found in cache")
        limited.response = SimpleNamespace(status_code=429)
        self.assertEqual([is_not_found_error(e) for e in (too_many, missing, limited)], [False, True, False])

    def test_an_unrecognised_page_is_a_fetch_error(self):
        observation = parse_mercari_html("<html><title>Just a moment...</title></html>")
        self.assertEqual(observation["availability"], "fetch_error")

    def test_synthetic_target_is_not_an_offer(self):
        res = self.fetcher.fetch_item_info("danshari_box", {"target_price_jpy": 3000})
        self.assertEqual(res["availability"], "search_target")
        self.assertIsNone(res["price_jpy"])

if __name__ == "__main__":
    unittest.main()
