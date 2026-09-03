import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.guide import GuideItemOut, GuideListOut, GuideSearchOut
from app.services.game.guide_service import suggest_category, suggest_item_type


class GuideRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._patches = [
            patch("app.main.init_db", new_callable=AsyncMock),
            patch("app.main._start_background_price_calibration"),
        ]
        for item in cls._patches:
            item.start()
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        for item in reversed(cls._patches):
            item.stop()

    def test_list_guides_returns_empty_payload(self):
        empty = GuideListOut(game_id=12, counts={"video": 0, "article": 0, "other": 0}, categories={}, items=[])
        with patch(
            "app.api.endpoints.guides.guide_service.list_guides",
            new_callable=AsyncMock,
            return_value=empty,
        ):
            res = self.client.get("/api/games/12/guides")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertEqual(data["game_id"], 12)
        self.assertEqual(data["items"], [])

    def test_search_guides_does_not_require_external_hits(self):
        payload = GuideSearchOut(q="艾尔登法环", items=[])
        with patch(
            "app.api.endpoints.guides.guide_service.search_guides",
            new_callable=AsyncMock,
            return_value=payload,
        ) as mocked:
            res = self.client.get("/api/games/12/guides/search", params={"q": "艾尔登法环", "page": 2, "page_size": 20})
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertEqual(data["items"], [])
        self.assertEqual(data["page"], 1)
        self.assertFalse(data["has_more"])
        mocked.assert_awaited()
        self.assertEqual(mocked.await_args.args[6], 2)
        self.assertEqual(mocked.await_args.args[7], 20)

    def test_delete_guide_returns_ok(self):
        with patch(
            "app.api.endpoints.guides.guide_service.delete_item",
            new_callable=AsyncMock,
            return_value={"ok": True},
        ) as mocked:
            res = self.client.delete("/api/games/12/guides/9")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"]["ok"], True)
        mocked.assert_awaited_once()

    def test_create_manual_guide(self):
        item = GuideItemOut(
            id=1,
            item_type="video",
            category="全流程",
            source="MANUAL",
            source_id="abc",
            title="全流程",
            canonical_url="https://www.bilibili.com/video/BVxxxx",
            origin="manual",
        )
        with patch(
            "app.api.endpoints.guides.guide_service.create_manual",
            new_callable=AsyncMock,
            return_value=item,
        ):
            res = self.client.post(
                "/api/games/12/guides",
                json={"canonical_url": "https://www.bilibili.com/video/BVxxxx", "title": "全流程"},
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"]["canonical_url"], "https://www.bilibili.com/video/BVxxxx")


class GuideHelperTests(unittest.TestCase):
    def test_suggest_category_from_title(self):
        self.assertEqual(suggest_category("艾尔登法环 无伤"), "无伤")
        self.assertEqual(suggest_category("白金路线"), "白金/成就")
        self.assertEqual(suggest_category("随便看看"), "其他")

    def test_suggest_item_type_from_url(self):
        self.assertEqual(suggest_item_type("https://www.bilibili.com/video/BVxxxx"), "video")
        self.assertEqual(suggest_item_type("https://www.bilibili.com/read/cv1"), "article")
        self.assertEqual(suggest_item_type("https://steamcommunity.com/sharedfiles/filedetails/?id=1"), "article")
        self.assertEqual(suggest_item_type("https://www.gamersky.com/handbook/202202/1461277.shtml"), "article")
        self.assertEqual(suggest_item_type("https://www.3dmgame.com/gl/3976546.html"), "article")
