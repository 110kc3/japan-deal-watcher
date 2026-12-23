import json
import unittest

from watcher.config import WATCHLIST_FILE, YAHOO_DEALS_FILE
from watcher.edition_matcher import EDITION_WORDING, find_edition
from watcher.product_matcher import MATCH, UNCERTAIN, ProductMatcher, normalise, target_kind

DS = "nintendo_ds_handhelds"
CONSOLES = "high_margin_curated_consoles"
GAMEBOY = "gameboy_advance_retro"
THREE_DS = "nintendo_3ds_handhelds"
PS5_PADS = "ps5_limited_controllers"
PADS = "ps_retro_limited_controllers"

CRYSTAL = ("Nintendo DS Lite Final Fantasy III Crystal Edition", DS)
RATHALOS = ("PlayStation 4 Pro Monster Hunter World Rathalos (1TB CIB)", CONSOLES)
METAL_GEAR = ("PlayStation 4 Metal Gear Solid V Limited Edition (Boxed)", CONSOLES)

ORDINARY_LISTINGS = [
    (*CRYSTAL, "ニンテンドーDS Lite 本体 クリスタルホワイト"),
    (*RATHALOS, "PS4 Pro 本体 CUH-7000 ジェットブラック 1TB"),
    (*METAL_GEAR, "PlayStation4 本体 CUH-1200 ブラック 500GB"),
    (*CRYSTAL, "ニンテンドーDS Lite 本体 ファイナルファンタジーXII 限定版"),
    ("Nintendo DS Lite Pokémon Dialga & Palkia Edition", DS, "ニンテンドーDS Lite 本体 ブラック"),
    ("Game Boy Advance SP Famicom 20th Anniversary", GAMEBOY, "ゲームボーイアドバンスSP 本体 シルバー"),
    ("Game Boy Advance SP Tribal Edition", GAMEBOY, "ゲームボーイアドバンスSP 本体 シルバー"),
    ("Game Boy Advance SP Pokémon Torchic Edition", GAMEBOY, "ゲームボーイアドバンスSP 本体 オレンジ"),
    ("Game Boy Color Pokémon Center 3rd Anniversary", GAMEBOY, "ゲームボーイカラー 本体 クリア"),
    ("New Nintendo 3DS XL Monster Hunter 4G Edition", THREE_DS, "Newニンテンドー3DS LL 本体 メタリックブラック"),
    ("New Nintendo 3DS LL Super Famicom Edition", THREE_DS, "Newニンテンドー3DS LL 本体 メタリックブルー"),
    ("PSP-3000 Monster Hunter Portable 3rd Hunters Model", "psp_handheld", "PSP-3000 本体 ブラック"),
    ("DualSense Astro Bot Limited Edition", PS5_PADS, "PS5 DualSense ワイヤレスコントローラー ホワイト"),
    ("DualSense 30th Anniversary Limited Edition", PS5_PADS, "PS5 DualSense ワイヤレスコントローラー ホワイト"),
    ("DualShock 4 Monster Hunter World: Rathalos Edition", PADS, "PS4 DUALSHOCK4 コントローラー ブラック"),
    ("DualShock 4 Berry Blue Limited Edition", PADS, "PS4 DUALSHOCK4 コントローラー ブラック"),
    ("DualShock 3 Metallic Blue Limited (CECHZC2J)", PADS, "DUALSHOCK3 コントローラー ブラック"),
    ("HORI Dragon Quest Slime Controller PS2 (HP2-177)", PADS, "HORI PS2 コントローラー"),
]

EDITION_LISTINGS = [
    (*CRYSTAL, "任天堂 ニンテンドーDS Lite 限定版ファイナルファンタジーIII"),
    (*CRYSTAL, "DS Lite 本体 FFⅢ クリスタルエディション"),
    (*RATHALOS, "PS4Proリオレウスエディション（モンスターハンターワールド）"),
    (*METAL_GEAR, "PS4 本体 メタルギアソリッドV リミテッドエディション"),
    (*METAL_GEAR, "PlayStation4 METAL GEAR SOLID Ⅴ LIMITED PACK 本体"),
    ("Nintendo DS Lite Pokémon Dialga & Palkia Edition", DS, "DS Lite 本体 ディアルガ・パルキアエディション"),
    ("Game Boy Advance SP Famicom 20th Anniversary", GAMEBOY, "ゲームボーイアドバンスSP 本体 ファミコンカラー"),
    ("Game Boy Advance SP Tribal Edition", GAMEBOY, "ゲームボーイアドバンスSP 本体 トライバル"),
    ("Game Boy Advance SP Pokémon Torchic Edition", GAMEBOY, "ゲームボーイアドバンスSP 本体 アチャモオレンジ"),
    ("Game Boy Color Pokémon Center 3rd Anniversary", GAMEBOY, "ゲームボーイカラー 本体 ポケモンセンター3周年記念"),
    ("New Nintendo 3DS XL Monster Hunter 4G Edition", THREE_DS, "Newニンテンドー3DS LL 本体 モンハン4G スペシャルパック"),
    ("New Nintendo 3DS LL Super Famicom Edition", THREE_DS, "Newニンテンドー3DS LL 本体 スーパーファミコン エディション"),
    ("PSP-3000 Monster Hunter Portable 3rd Hunters Model", "psp_handheld", "PSP-3000 本体 ハンターズモデル"),
    ("DualSense Astro Bot Limited Edition", PS5_PADS, "PS5 DualSense 純正 コントローラー ASTRO BOT"),
    ("DualSense Final Fantasy XVI Limited Edition", PS5_PADS, "DualSense ワイヤレスコントローラー FINAL FANTASY XVI"),
    ("DualSense Marvel's Spider-Man 2 Limited Edition", PS5_PADS, "PS5 DualSense コントローラー スパイダーマン2"),
    ("DualSense Monster Hunter Wilds Limited Edition", PS5_PADS, "PS5 DualSense モンスターハンターワイルズ 限定版"),
    ("DualSense God of War Ragnarök Limited Edition", PS5_PADS, "PS5 DualSense ゴッド・オブ・ウォー ラグナロク"),
    ("DualSense 30th Anniversary Limited Edition", PS5_PADS, "PS5 DualSense 30周年 アニバーサリー"),
    ("DualShock 4 500 Million Limited Edition (CUH-ZCT2J50)", PADS, "PS4 DUALSHOCK4 500 Million コントローラー"),
    ("DualShock 4 Death Stranding Limited Edition", PADS, "PS4 DUALSHOCK4 デス・ストランディングエディション"),
    ("DualShock 4 Berry Blue Limited Edition", PADS, "PS4 DUALSHOCK4 コントローラー ベリーブルー"),
    ("DualShock 4 Sunset Orange Limited Edition", PADS, "PS4 DUALSHOCK4 コントローラー サンセット・オレンジ"),
    ("DualShock 3 Metallic Blue Limited (CECHZC2J)", PADS, "SONY PS3 DUALSHOCK3 コントローラー メタリックブルー"),
    ("HORI Dragon Quest Slime Controller PS2 (HP2-177)", PADS, "HORI ドラゴンクエスト スライムコントローラー PS2"),
]

GAME_BUNDLED_WITH_AN_ORDINARY_CONSOLE = [
    (*METAL_GEAR, "PS4 本体 CUH-1200 メタルギアソリッドV付き"),
    (*METAL_GEAR, "PS4 本体 メタルギアソリッドV 限定版ソフト付き"),
    (*CRYSTAL, "DS Lite 本体 ファイナルファンタジーIII ソフト付き"),
    ("New Nintendo 3DS XL Monster Hunter 4G Edition", THREE_DS, "Newニンテンドー3DS LL 本体 モンスターハンター4G付き"),
    ("DualSense Astro Bot Limited Edition", PS5_PADS, "PS5 DualSense コントローラー ASTRO BOT ソフト付き"),
]


def verify(model, category_id, title):
    return ProductMatcher.verify_deal({"model": model, "category_id": category_id}, {"seller_title": title})


def stored_targets():
    watchlist = json.loads(WATCHLIST_FILE.read_text(encoding="utf-8"))
    for category in watchlist["categories"]:
        for item in category["tracked_items"]:
            yield item["model"], category["id"]
    for record in json.loads(YAHOO_DEALS_FILE.read_text(encoding="utf-8")):
        yield record["model"], record["category_id"]


class EditionTests(unittest.TestCase):
    def assert_status(self, expected, cases):
        for model, category_id, title in cases:
            with self.subTest(model=model, title=title):
                result = verify(model, category_id, title)
                self.assertEqual(result.status, expected, result.reason)

    def test_ordinary_hardware_does_not_match_an_edition_target(self):
        self.assert_status(UNCERTAIN, ORDINARY_LISTINGS)

    def test_the_edition_matches_in_english_and_japanese(self):
        self.assert_status(MATCH, EDITION_LISTINGS)

    def test_a_bundled_game_does_not_prove_the_edition(self):
        self.assert_status(UNCERTAIN, GAME_BUNDLED_WITH_AN_ORDINARY_CONSOLE)

    def test_an_edition_without_known_aliases_needs_checking(self):
        self.assert_status(UNCERTAIN, [("PlayStation 4 God Eater Limited Edition", CONSOLES, "PS4 本体 ゴッドイーター 限定版")])

    def test_an_ordinary_target_is_not_affected(self):
        self.assert_status(MATCH, [("Nintendo DS Lite", DS, "ニンテンドーDS Lite 本体 クリスタルホワイト")])

    def test_every_stored_edition_target_has_known_aliases(self):
        for model, category_id in stored_targets():
            if target_kind(category_id, model) not in {"console", "controller"}:
                continue
            if EDITION_WORDING.search(normalise(model)):
                with self.subTest(model=model):
                    self.assertIsNotNone(find_edition(normalise(model)))


if __name__ == "__main__":
    unittest.main()
