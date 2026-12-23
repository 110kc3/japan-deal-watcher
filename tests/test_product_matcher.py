import unittest

from watcher.product_matcher import MATCH, MISMATCH, UNCERTAIN, ProductMatcher


def verdict(model, category_id, seller_title):
    return ProductMatcher.verify_deal({"model": model, "category_id": category_id}, {"seller_title": seller_title})


KNOWN_MISMATCHES = [
    ("m50999156610", "PlayStation 4 Metal Gear Solid V Limited Edition (Boxed)", "high_margin_curated_consoles",
     "[まとめ売り] PS4 メタルギアソリッドV 2本セット"),
    ("m21968455105", "Olympus [mju:]-II (μ-II 35mm f/2.8 Prime - Czarny)", "film_cameras_point_shoot",
     "オリンパス　ミュー(mju:)ZOOM PANORAMA"),
    ("m63811160268", "Nintendo DS Lite Pokémon Dialga & Palkia Edition", "nintendo_ds_handhelds",
     "Nintendo DS Liteシリコンカバー ディアルガ　パルキア　ダークライ"),
    ("m35606738599", "PSP-2000 Mint Green", "psp_handheld", "22.0　ASICS　SUKU2 (スクスク) 　TOPSPEED MINI"),
    ("m88450883898", "Game Boy Advance SP (AGS-001) Komplet", "gameboy_advance_retro",
     "ゲームボーイアドバンスSP 外箱 取扱説明書 オニキスブラック"),
    ("m62431207953", "Nintendo GameCube DOL-001 Spice Orange", "high_margin_curated_consoles",
     "ゲームキューブ コントローラー オレンジ"),
    ("m15645134061", "SMC Pentax-M 50mm f/2 (K-mount)", "analog_lenses",
     "Takumar 49mm用 レンズフード・被せキャップ・リアキャップ　セット"),
    ("m10006553647", "Game Boy Color Pokémon Center 3rd Anniversary", "gameboy_advance_retro",
     "Nintendo Switchソフト『ポケモンファイアレッド』特別版"),
]

GENUINE_LISTINGS = [
    ("Nintendo DS Lite", "nintendo_ds_handhelds", "ニンテンドーDS Lite 本体 箱 説明書付き クリスタルホワイト"),
    ("Nintendo 3DS LL (XL - Old)", "nintendo_3ds_handhelds", "【液晶美品】任天堂 Nintendo 3DS LL 本体 レッド×ブラック"),
    ("PCH-2000 Slim", "ps_vita", "SONY PS Vita PCH-2000 本体 ライトブルー/ホワイト"),
    ("PSP-2000 Ceramic White", "psp_handheld", "SONY PSP-2000 セラミックホワイト 本体 ACアダプター 16GB付"),
    ("Canon FD 50mm f/1.8 S.C.", "analog_lenses", "Canon FTb QL シルバー FD 50mm F1.8 S.C. 動作品"),
    ("Pentax Espio 738 (38-70mm SMC Pentax)", "film_cameras_point_shoot", "PENTAX ESPIO 738 フィルムカメラ ケース付き"),
    ("DualSense Astro Bot Limited Edition", "ps5_limited_controllers", "DualSense ASTRO BOT リミテッドエディション"),
    ("Game Boy Color CGB-001", "gameboy_advance_retro", "任天堂 ゲームボーイカラー クリアパープル 本体　ソフト付き"),
]


class KnownMismatchTests(unittest.TestCase):
    def test_every_documented_mismatch_is_rejected(self):
        for listing_id, model, category_id, title in KNOWN_MISMATCHES:
            with self.subTest(listing_id=listing_id):
                result = verdict(model, category_id, title)
                self.assertEqual(result.status, MISMATCH, result.reason)

    def test_genuine_listings_are_not_rejected(self):
        for model, category_id, title in GENUINE_LISTINGS:
            with self.subTest(title=title):
                self.assertEqual(verdict(model, category_id, title).status, MATCH)


class VariantTests(unittest.TestCase):
    def test_switch_variants_do_not_substitute_for_each_other(self):
        self.assertEqual(verdict("Nintendo Switch Lite", "nintendo_switch_lite", "Nintendo Switch 本体 有機ELモデル").status, MISMATCH)
        self.assertEqual(verdict("Nintendo Switch", "nintendo_switch", "Nintendo Switch Lite 本体 ターコイズ").status, MISMATCH)
        self.assertEqual(verdict("Nintendo Switch", "nintendo_switch", "Nintendo Switch 2 本体").status, MISMATCH)
        self.assertEqual(verdict("Nintendo Switch", "nintendo_switch", "Nintendo Switch ジョイコン ネオンブルー").status, MISMATCH)

    def test_new_3ds_is_not_an_old_3ds(self):
        self.assertEqual(verdict("Nintendo 3DS LL (XL - Old)", "nintendo_3ds_handhelds", "Newニンテンドー3DS LL 本体").status, MISMATCH)

    def test_different_model_code_is_rejected(self):
        self.assertEqual(verdict("PCH-2000 Slim", "ps_vita", "PSヴィータ PCH-1000 ブラック").status, MISMATCH)
        self.assertEqual(verdict("Olympus AF-10 Twin", "film_cameras_point_shoot", "OLYMPUS AF-1 TWIN QUARTZ DATE").status, MISMATCH)

    def test_motorised_pc35af_is_rejected(self):
        self.assertEqual(verdict("Pentax PC35AF (manual)", "film_cameras_point_shoot", "PENTAX PC35AF-M SE DATE 本体").status, MISMATCH)

    def test_dsi_is_not_a_ds_lite(self):
        self.assertEqual(verdict("Nintendo DS Lite", "nintendo_ds_handhelds", "ニンテンドーDSi 本体 ホワイト").status, MISMATCH)


class ConsoleModelCodeTests(unittest.TestCase):
    def assert_verdicts(self, expected, cases):
        for model, category_id, title in cases:
            with self.subTest(model=model, title=title):
                self.assertEqual(verdict(model, category_id, title).status, expected)

    def test_another_model_is_rejected_however_the_code_is_written(self):
        self.assert_verdicts(MISMATCH, [
            ("PSP-3000 (CIB)", "psp_handheld", "SONY PSP-1000 本体 ブラック"),
            ("PSP-3000 (CIB)", "psp_handheld", "SONY PSP 1000 本体 ブラック"),
            ("PSP-3000 (CIB)", "psp_handheld", "SONY PSP1000本体 ブラック"),
            ("PSP-3000 (CIB)", "psp_handheld", "SONY PSP　２０００ 本体"),
            ("PSP-3000 (CIB)", "psp_handheld", "SONY PSP ー 2000 本体"),
            ("PSP-2000 Felicia Blue", "psp_handheld", "PSP 3000 本体"),
            ("PSP-2000 Felicia Blue", "psp_handheld", "PSP 本体 3000 ブルー"),
            ("PSP-2000 Felicia Blue", "psp_handheld", "PSP-3000PB 本体"),
            ("PCH-1000 OLED", "ps_vita", "PS Vita PCH 2000 本体"),
            ("PCH-1000 OLED", "ps_vita", "PS Vita 2000 本体"),
            ("PCH-1000 OLED", "ps_vita", "PSVITA PCH-2000ZA11 本体"),
            ("Game Boy Advance SP (AGS-101 Brighter LCD)", "gameboy_advance_retro", "ゲームボーイアドバンスSP AGS 001 本体"),
        ])

    def test_the_target_model_matches_however_the_code_is_written(self):
        self.assert_verdicts(MATCH, [
            ("PSP-3000 (CIB)", "psp_handheld", "SONY PSP 3000 本体 ブラック"),
            ("PSP-3000 (CIB)", "psp_handheld", "SONY PSP-3000PB 本体"),
            ("PSP-2000 Felicia Blue", "psp_handheld", "裏蓋+バッテリー無し SONY PSP-2000 本体 フェリシアブルー"),
            ("PCH-2000 Slim", "ps_vita", "PS Vita PCH 2000 本体"),
            ("Game Boy Advance SP (AGS-101 Brighter LCD)", "gameboy_advance_retro", "ゲームボーイアドバンスSP AGS 101 本体"),
        ])

    def test_a_title_without_the_code_needs_checking(self):
        self.assert_verdicts(UNCERTAIN, [
            ("PSP-3000 (CIB)", "psp_handheld", "SONY PSP 本体 ブラック"),
            ("PSP-3000 (CIB)", "psp_handheld", "SONY PSP 本体 1000円スタート"),
            ("PSP-3000 (CIB)", "psp_handheld", "PSP go 本体"),
            ("PCH-1000 OLED", "ps_vita", "PS Vita 本体 16GB"),
            ("Game Boy Advance SP (AGS-101 Brighter LCD)", "gameboy_advance_retro", "【美品】任天堂 ゲームボーイアドバンスSP 本体 パールブルー"),
        ])

    def test_a_lot_target_accepts_each_model_it_lists(self):
        result = verdict("Sony PSP-1000 / 2000 / 3000 Pakiet Hurtowy", "danshari_mystery_lots", "PSP 3000 まとめ売り")
        self.assertNotEqual(result.status, MISMATCH, result.reason)


class LightColourTests(unittest.TestCase):
    def assert_verdicts(self, expected, cases):
        for model, category, title in cases:
            with self.subTest(title=title):
                self.assertEqual(verdict(model, category, title).status, expected)

    def test_a_light_colour_is_not_a_lite_model(self):
        self.assert_verdicts(MATCH, [
            ("Nintendo Switch", "nintendo_switch", "Nintendo Switch 本体 ライトグレー"),
            ("Nintendo DSi", "nintendo_ds_handhelds", "ニンテンドーDSi 本体 ライトブルー"),
            ("Nintendo DSi", "nintendo_ds_handhelds", "ニンテンドーDSi ライトブルー 本体"),
        ])
        self.assert_verdicts(MISMATCH, [
            ("Nintendo Switch Lite", "nintendo_switch_lite", "Nintendo Switch 本体 ライトグレー"),
        ])

    def test_a_lite_model_is_still_recognised(self):
        self.assert_verdicts(MISMATCH, [
            ("Nintendo Switch", "nintendo_switch", "Nintendo Switch ライト 本体"),
            ("Nintendo Switch", "nintendo_switch", "Nintendo Switch ライト グレー 本体"),
            ("Nintendo Switch", "nintendo_switch", "スイッチライトグレー 本体"),
            ("Nintendo Switch", "nintendo_switch", "Nintendo Switch Lite ライトブルー 本体"),
            ("Nintendo DSi", "nintendo_ds_handhelds", "ニンテンドーDSライト 本体"),
            ("Nintendo DSi", "nintendo_ds_handhelds", "ニンテンドーDSライトブルー 本体"),
        ])
        self.assert_verdicts(MATCH, [
            ("Nintendo Switch Lite", "nintendo_switch_lite", "スイッチライトグレー 本体"),
        ])

    def test_an_ambiguous_light_word_needs_checking(self):
        self.assert_verdicts(UNCERTAIN, [
            ("Nintendo Switch", "nintendo_switch", "Nintendo Switch ライトグレー 本体"),
            ("Nintendo Switch Lite", "nintendo_switch_lite", "Nintendo Switch ライトグレー 本体"),
        ])

    def test_a_light_colour_does_not_match_an_edition_target(self):
        self.assert_verdicts(UNCERTAIN, [
            ("Nintendo Switch Monster Hunter Rise Edition", "nintendo_switch", "Nintendo Switch 本体 ライトグレー"),
            ("Nintendo DSi Dialga & Palkia Edition", "nintendo_ds_handhelds", "ニンテンドーDSi 本体 ライトブルー"),
        ])


class UncertainTests(unittest.TestCase):
    def test_missing_seller_title_is_uncertain(self):
        result = ProductMatcher.verify_deal({"model": "Nintendo DS Lite", "category_id": "nintendo_ds_handhelds"}, {})
        self.assertEqual(result.status, UNCERTAIN)

    def test_target_model_is_never_used_as_the_title(self):
        result = ProductMatcher.verify_deal(
            {"model": "Nintendo DS Lite", "category_id": "nintendo_ds_handhelds"},
            {"model": "Nintendo DS Lite", "title": "Nintendo DS Lite"},
        )
        self.assertEqual(result.status, UNCERTAIN)

    def test_lot_with_different_unit_count_is_uncertain(self):
        result = verdict("Pakiet Gier PSP UMD (15 sztuk)", "retro_games_mix", "PSP ソフト 7本セット まとめ売り")
        self.assertEqual(result.status, UNCERTAIN)

    def test_camera_case_listing_needs_checking(self):
        result = verdict("Fuji Cardia Travel Mini Dual-P", "film_cameras_point_shoot", "FUJI CARDIA Travel mini DUAL-P カメラケース")
        self.assertEqual(result.status, UNCERTAIN)

    def test_game_titled_like_a_controller_is_rejected(self):
        result = verdict("DualSense God of War Ragnarök Limited Edition", "ps5_limited_controllers",
                         "中古 PS5 ゴッド・オブ・ウォー ラグナロク スタンダードエディション")
        self.assertEqual(result.status, MISMATCH)


if __name__ == "__main__":
    unittest.main()
