import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.sync.steam_sync_service import SteamSyncService


class SteamAppDetailsPriceTests(unittest.IsolatedAsyncioTestCase):
    async def test_fetch_keeps_standard_list_price_and_skips_zero_placeholder(self):
        payload = {
            "1245620": {
                "success": True,
                "data": {
                    "name": "艾尔登法环",
                    "is_free": False,
                    "developers": ["FromSoftware"],
                    "publishers": ["Bandai Namco"],
                    "genres": [{"description": "动作角色扮演"}],
                    "short_description": "褪色者",
                    "header_image": "https://example.com/header.jpg",
                    "screenshots": [{"path_full": "https://example.com/ss.jpg"}],
                    "release_date": {"date": "2022 年 2 月 25 日"},
                    "price_overview": {
                        "currency": "CNY",
                        "initial": 29800,
                        "final": 14900,
                        "discount_percent": 50,
                    },
                    "package_groups": [{
                        "name": "default",
                        "subs": [
                            {"option_text": "艾尔登法环 - ¥ 149.00", "is_free_license": False, "price_in_cents_with_discount": 14900},
                            {"option_text": "艾尔登法环 数字豪华版 - ¥ 249.00", "is_free_license": False, "price_in_cents_with_discount": 24900},
                        ],
                    }],
                },
            }
        }
        response = MagicMock(status_code=200, headers={})
        response.json.return_value = payload
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        client_context = MagicMock()
        client_context.__aenter__ = AsyncMock(return_value=client)
        client_context.__aexit__ = AsyncMock(return_value=None)

        with patch("app.services.sync.steam_sync_service.httpx.AsyncClient", return_value=client_context):
            meta = await SteamSyncService().fetch_steam_app_details(1245620)

        self.assertEqual(meta["official_price"], "¥298.00")
        self.assertEqual(meta["launch_price"], 298.0)
        self.assertEqual(meta["chinese_name"], "艾尔登法环")

    async def test_fetch_failure_does_not_fabricate_zero_price(self):
        response = MagicMock(status_code=500, headers={})
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        client_context = MagicMock()
        client_context.__aenter__ = AsyncMock(return_value=client)
        client_context.__aexit__ = AsyncMock(return_value=None)

        with patch("app.services.sync.steam_sync_service.httpx.AsyncClient", return_value=client_context):
            meta = await SteamSyncService().fetch_steam_app_details(1245620)

        self.assertEqual(meta["official_price"], "")
        self.assertEqual(meta["launch_price"], 0.0)
