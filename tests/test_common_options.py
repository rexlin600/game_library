import json
import unittest

from app.api.endpoints.common import get_common_options
from app.common.catalog import OPTIONS_REVISION, build_common_options


class CommonOptionsCatalogTests(unittest.TestCase):
    def test_revision_and_required_keys(self):
        payload = build_common_options()
        self.assertEqual(payload["revision"], OPTIONS_REVISION)
        for key in (
            "defaults",
            "filter_tabs",
            "platforms",
            "regions",
            "media_types",
            "purchase_channels",
            "hardware_categories",
            "hardware_statuses",
            "exchange_rates",
        ):
            self.assertIn(key, payload)
        self.assertEqual(len(payload["filter_tabs"]), 5)
        self.assertIn("CNY", payload["exchange_rates"])
        self.assertTrue(payload["platforms"])
        self.assertTrue(payload["purchase_channels"]["playstation"])
        self.assertEqual(payload["revision"], "20260828-4")
        self.assertIn("filter_tab_platforms", payload)
        self.assertIn("filter_tab_to_sync", payload)
        self.assertIn("filter_tab_query_aliases", payload)
        self.assertIn("sync_platforms", payload)
        self.assertEqual(payload["defaults"]["filter_tab"], "PSN")
        self.assertEqual(payload["defaults"]["sort_by"], "play_hours_desc")
        self.assertEqual(payload["defaults"]["source"], "MANUAL")
        self.assertEqual(payload["defaults"]["entry_type"], "manual")
        self.assertEqual(payload["defaults"]["hardware_category_all"], "全部")
        self.assertEqual(payload["defaults"]["scrape_source"], "ALL")
        self.assertEqual(payload["filter_tab_to_sync"]["Switch"], "NINTENDO")
        self.assertIn("PlayStation 5", payload["filter_tab_platforms"]["PSN"])
        self.assertIn("STEAM", payload["sync_platforms"])


class CommonOptionsEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_cache_headers_and_body(self):
        resp = await get_common_options()
        self.assertEqual(resp.headers.get("etag"), f'"{OPTIONS_REVISION}"')
        self.assertIn("max-age=86400", resp.headers.get("cache-control", ""))
        payload = json.loads(resp.body)
        self.assertEqual(payload["retCode"], 1)
        self.assertEqual(payload["data"]["revision"], OPTIONS_REVISION)
        self.assertIn("filter_tabs", payload["data"])
