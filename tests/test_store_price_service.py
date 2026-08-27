import unittest

from app.services.store_price_service import (
    extract_nintendo_standard_official_price,
    extract_psn_standard_official_price,
    extract_xbox_standard_official_price,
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

    def test_titles_match_ignores_trademark_noise(self):
        self.assertTrue(titles_match("Detroit: Become Human", "Detroit: Become Human™ 一般版"))
        self.assertFalse(titles_match("Detroit: Become Human", "Kiss - Detroit Rock City"))
