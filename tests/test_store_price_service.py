import unittest

from app.services.scrape.store_price_service import (
    expand_nintendo_search_titles,
    extract_nintendo_standard_official_price,
    extract_psn_standard_official_price,
    extract_xbox_standard_official_price,
    nintendo_english_aliases,
    titles_match,
)


class StorePriceParseTests(unittest.TestCase):
    def test_xbox_uses_msrp_not_deluxe(self):
        product = {
            "DisplaySkuAvailabilities": [
                {
                    "Sku": {"LocalizedProperties": [{"SkuTitle": "《極地戰嚎 6》- 黃金版"}]},
                    "Availabilities": [{
                        "OrderManagementData": {"Price": {"MSRP": 699.0, "CurrencyCode": "HKD"}}
                    }],
                },
                {
                    "Sku": {"LocalizedProperties": [{"SkuTitle": "《極地戰嚎 6》"}]},
                    "Availabilities": [{
                        "OrderManagementData": {"Price": {"MSRP": 469.0, "CurrencyCode": "HKD"}}
                    }],
                },
            ]
        }
        self.assertEqual(extract_xbox_standard_official_price(product), "469.00 HKD")

    def test_psn_prefers_standard_edition_list_price(self):
        payload = {
            "links": [
                {
                    "name": "艾尔登法环 黄金树幽影版 PS4 & PS5",
                    "game_contentType": "制品版游戏",
                    "top_category": "downloadable_game",
                    "default_sku": {"display_price": "HK$599.00"},
                },
                {
                    "name": "艾尔登法环 一般版",
                    "game_contentType": "制品版游戏",
                    "top_category": "downloadable_game",
                    "default_sku": {"display_price": "HK$398.00"},
                },
                {
                    "name": "艾尔登法环 原声带",
                    "game_contentType": "音乐原声",
                    "top_category": "add_on",
                    "default_sku": {"display_price": "HK$23.00"},
                },
            ]
        }
        self.assertEqual(
            extract_psn_standard_official_price(payload, "艾尔登法环"),
            "HK$398.00",
        )

    def test_nintendo_uses_regular_price_not_sale(self):
        docs = [{
            "title": "The Legend of Zelda: Tears of the Kingdom",
            "nsuid_txt": ["70010000063715"],
            "price_regular_f": 59.99,
        }]
        price_payload = {
            "prices": [{
                "sales_status": "onsale",
                "regular_price": {"raw_value": "59.99", "currency": "GBP"},
                "discount_price": {"raw_value": "39.99", "currency": "GBP"},
            }]
        }
        self.assertEqual(
            extract_nintendo_standard_official_price(
                docs, "zelda tears of the kingdom", price_payload
            ),
            "£59.99",
        )

    def test_nintendo_keeps_complete_edition_when_that_is_the_query(self):
        docs = [
            {
                "title": "Lies of P: Complete Edition",
                "nsuid_txt": ["70010000103578"],
                "price_regular_f": None,
            },
            {
                "title": "Telling Lies",
                "nsuid_txt": ["70010000012345"],
                "price_regular_f": 14.99,
            },
        ]
        price_payload = {
            "prices": [{
                "sales_status": "onsale",
                "regular_price": {"raw_value": "49.99", "currency": "GBP"},
            }]
        }
        self.assertEqual(
            extract_nintendo_standard_official_price(
                docs, "Lies of P: Complete Edition", price_payload
            ),
            "£49.99",
        )

    def test_nintendo_skips_unrelated_chinese_search_hits(self):
        docs = [{
            "title": "Japan Stigmatized Property -日本事故物件監視協会-",
            "nsuid_txt": ["70010000127796"],
            "price_regular_f": 6.69,
        }]
        self.assertIsNone(
            extract_nintendo_standard_official_price(docs, "集合啦！动物森友会")
        )

    def test_nintendo_prefers_standard_over_gold_when_query_is_base_game(self):
        docs = [
            {
                "title": "Xenoblade Chronicles 3 Gold Edition",
                "nsuid_txt": ["1"],
                "price_regular_f": 99.99,
            },
            {
                "title": "Xenoblade Chronicles 3",
                "nsuid_txt": ["2"],
                "price_regular_f": 59.99,
            },
        ]
        self.assertEqual(
            extract_nintendo_standard_official_price(docs, "Xenoblade Chronicles 3"),
            "€59.99",
        )

    def test_titles_match_ignores_trademark_noise(self):
        self.assertTrue(titles_match("Detroit: Become Human", "Detroit: Become Human™ 一般版"))
        self.assertFalse(titles_match("Detroit: Become Human", "Kiss - Detroit Rock City"))
        self.assertFalse(titles_match("Lies of P", "Telling Lies"))
        self.assertTrue(titles_match("Lies of P", "Lies of P: Complete Edition"))

    def test_chinese_nintendo_titles_expand_to_english_aliases(self):
        queries = expand_nintendo_search_titles("集合啦！动物森友会")
        self.assertTrue(any("Animal Crossing" in item for item in queries))
        self.assertEqual(
            nintendo_english_aliases("超级马力欧兄弟 惊奇")[0],
            "Super Mario Bros. Wonder",
        )
        self.assertEqual(
            nintendo_english_aliases("路易吉洋馆３")[0],
            "Luigi's Mansion 3",
        )

    def test_known_free_games_detection(self):
        from app.services.scrape.store_price_service import is_known_free_game
        self.assertTrue(is_known_free_game("Counter-Strike 2"))
        self.assertTrue(is_known_free_game("PUBG: BATTLEGROUNDS"))
        self.assertTrue(is_known_free_game("Apex Legends"))
        self.assertTrue(is_known_free_game("Genshin Impact"))
        self.assertFalse(is_known_free_game("Cyberpunk 2077"))
        self.assertFalse(is_known_free_game("Elden Ring"))

