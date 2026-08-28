import unittest

from app.services.game.price_service import (
    extract_steam_standard_official_price,
    is_missing_official_price,
    is_unwanted_extra_edition,
    official_price_to_cny,
    sync_reference_price,
)


def _elden_ring_payload(*, discounted: bool = False) -> dict:
    standard_cents = 14900 if discounted else 29800
    return {
        "name": "艾尔登法环",
        "is_free": False,
        "price_overview": {
            "currency": "CNY",
            "initial": 29800,
            "final": standard_cents,
            "discount_percent": 50 if discounted else 0,
        },
        "package_groups": [{
            "name": "default",
            "subs": [
                {
                    "option_text": "艾尔登法环 - ¥ 298.00" if not discounted else "艾尔登法环 - ¥ 149.00",
                    "is_free_license": False,
                    "price_in_cents_with_discount": standard_cents,
                },
                {
                    "option_text": "艾尔登法环 黄金树幽影版 - ¥ 398.00",
                    "is_free_license": False,
                    "price_in_cents_with_discount": 39800,
                },
                {
                    "option_text": "艾尔登法环 黄金树幽影 数字豪华版 - ¥ 498.00",
                    "is_free_license": False,
                    "price_in_cents_with_discount": 49800,
                },
            ],
        }],
    }


class SteamStandardPriceTests(unittest.TestCase):
    def test_uses_list_price_not_sale_or_deluxe(self):
        self.assertEqual(extract_steam_standard_official_price(_elden_ring_payload(discounted=True)), "¥298.00")
        self.assertEqual(official_price_to_cny("¥298.00"), 298.0)

    def test_standard_package_when_price_overview_missing(self):
        payload = _elden_ring_payload()
        payload.pop("price_overview")
        self.assertEqual(extract_steam_standard_official_price(payload), "¥298.00")

    def test_free_game_is_zero_not_placeholder(self):
        payload = {
            "name": "Counter-Strike 2",
            "is_free": True,
            "package_groups": [{
                "name": "default",
                "subs": [
                    {"option_text": "Counter-Strike 2 - 免费", "is_free_license": True, "price_in_cents_with_discount": 0},
                    {"option_text": "优先状态升级 - ¥ 103.00", "is_free_license": False, "price_in_cents_with_discount": 10300},
                ],
            }],
        }
        self.assertEqual(extract_steam_standard_official_price(payload), "免费游玩")
        self.assertEqual(official_price_to_cny("免费游玩"), 0.0)
        self.assertFalse(is_missing_official_price("免费游玩"))

    def test_unknown_payload_is_not_written_as_zero(self):
        self.assertIsNone(extract_steam_standard_official_price({}))
        self.assertIsNone(extract_steam_standard_official_price({"is_free": False}))
        self.assertTrue(is_missing_official_price(""))
        self.assertTrue(is_missing_official_price("¥0.00"))
        self.assertTrue(is_missing_official_price(None))
        self.assertIsNone(official_price_to_cny("¥0.00"))

    def test_sync_fills_empty_reference_with_official_msrp(self):
        self.assertEqual(sync_reference_price("¥268.00", 0.0), 268.0)
        self.assertEqual(sync_reference_price("¥268.00", None), 268.0)
        self.assertIsNone(sync_reference_price("¥268.00", 99.0))
        self.assertIsNone(sync_reference_price("¥0.00", 0.0))

    def test_igdb_lore_placeholder_is_not_official_msrp(self):
        lore = "$69.99 (约 ¥508.00 / 568 HKD)"
        self.assertTrue(is_missing_official_price(lore))
        self.assertIsNone(sync_reference_price(lore, 0.0))
        self.assertIsNone(sync_reference_price(lore, 508.0))
        self.assertEqual(sync_reference_price("HK$148.00", 508.0), 136.16)

    def test_complete_edition_is_kept_when_query_is_that_sku(self):
        self.assertTrue(
            is_unwanted_extra_edition("Lies of P", "Lies of P: Complete Edition")
        )
        self.assertFalse(
            is_unwanted_extra_edition(
                "Lies of P: Complete Edition", "Lies of P: Complete Edition"
            )
        )


class OfficialPriceCnyTests(unittest.TestCase):
    def test_free_and_empty(self):
        self.assertEqual(official_price_to_cny("免费游玩 (Free to Play)"), 0.0)
        self.assertIsNone(official_price_to_cny(""))
        self.assertIsNone(official_price_to_cny(None))

    def test_gbp_and_eur(self):
        self.assertEqual(official_price_to_cny("£59.99"), round(59.99 * 9.3, 2))
        self.assertEqual(official_price_to_cny("€59.99"), round(59.99 * 7.8, 2))
