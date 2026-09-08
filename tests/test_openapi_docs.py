import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.openapi import DOCS_URL, OPENAPI_DESCRIPTION, OPENAPI_URL
from app.main import app

_CHINESE = __import__("re").compile(r"[\u4e00-\u9fff]")


class OpenApiDocsTests(unittest.TestCase):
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

    def test_scalar_docs_page(self):
        response = self.client.get(DOCS_URL)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("text/html"))
        self.assertIn(f"<title>{settings.PROJECT_NAME}</title>", response.text)
        self.assertIn("@scalar/api-reference", response.text)
        self.assertIn(f'"url": "{OPENAPI_URL}"', response.text)
        self.assertIn('"agent": {"disabled": true}', response.text)

    def test_docs_are_not_under_api_prefix(self):
        self.assertEqual(self.client.get("/api/docs").status_code, 404)
        self.assertEqual(self.client.get("/api/openapi.json").status_code, 404)
        self.assertEqual(self.client.get("/redoc").status_code, 404)
        self.assertEqual(self.client.get("/api/redoc").status_code, 404)

    def test_openapi_schema_uses_chinese_metadata(self):
        response = self.client.get(OPENAPI_URL)

        self.assertEqual(response.status_code, 200)
        schema = response.json()
        self.assertEqual(schema["info"]["title"], settings.PROJECT_NAME)
        self.assertEqual(schema["info"]["description"], OPENAPI_DESCRIPTION)
        self.assertIn("`/docs`", schema["info"]["description"])
        self.assertNotIn(DOCS_URL, schema["paths"])
        self.assertNotIn(OPENAPI_URL, schema["paths"])
        self.assertNotIn("/", schema["paths"])

        tag_names = [tag["name"] for tag in schema["tags"]]
        self.assertEqual(
            tag_names,
            ["公共选项", "刮削搜索", "游戏与藏品", "游戏攻略", "硬件设备", "Steam 库同步", "多平台数字同步", "资产看板"],
        )
        for tag in schema["tags"]:
            self.assertTrue(_CHINESE.search(tag["description"]), tag)

        for path, path_item in schema["paths"].items():
            for method, operation in path_item.items():
                if method not in {"get", "post", "put", "patch", "delete"}:
                    continue
                summary = operation.get("summary") or ""
                self.assertTrue(_CHINESE.search(summary), f"{method.upper()} {path} 缺少中文名称")

        game_out = schema["components"]["schemas"]["GameOut"]
        self.assertEqual(game_out.get("title"), "游戏详情")
        self.assertTrue(_CHINESE.search(game_out["properties"]["title"]["description"]))
        self.assertIn("`retCode`", schema["info"]["description"])
        self.assertNotIn("HTTPValidationError", schema["components"]["schemas"])

        paths = schema["paths"]
        self.assertIn("/api/sync/boards", paths)
        self.assertIn("/api/scrape/games", paths)
        self.assertIn("/api/games/counts", paths)
        self.assertIn("/api/hardware/counts", paths)
        self.assertNotIn("/api/scrape/search", paths)
        self.assertNotIn("/api/sync/account", paths)
        self.assertNotIn("/api/sync/reset-requested-platforms", paths)
        self.assertNotIn("/api/sync/clear-game-library", paths)
        expected_summaries = {
            ("get", "/api/games"): "分页列表",
            ("get", "/api/games/counts"): "平台数量",
            ("get", "/api/games/{game_id}"): "游戏详情",
            ("post", "/api/games"): "录入游戏",
            ("patch", "/api/games/{game_id}"): "更新游戏",
            ("delete", "/api/games/{game_id}"): "删除游戏",
            ("post", "/api/games/{game_id}/collections"): "新增游戏版本",
            ("patch", "/api/games/{game_id}/collections/{collection_id}"): "更新游戏版本",
            ("delete", "/api/games/{game_id}/collections/{collection_id}"): "删除游戏版本",
            ("post", "/api/games/{game_id}/calibrate"): "校准游戏",
            ("get", "/api/games/{game_id}/guides"): "已录入攻略",
            ("get", "/api/games/{game_id}/guides/search"): "搜索攻略候选",
            ("post", "/api/games/{game_id}/guides"): "手动粘贴攻略",
            ("post", "/api/games/{game_id}/guides/import"): "录入勾选攻略",
            ("patch", "/api/games/{game_id}/guides/{item_id}"): "更新已录攻略",
            ("delete", "/api/games/{game_id}/guides/{item_id}"): "移除已录攻略",
            ("get", "/api/hardware"): "分页列表",
            ("get", "/api/hardware/counts"): "硬件数量",
            ("get", "/api/hardware/{hardware_id}"): "硬件详情",
            ("post", "/api/hardware"): "录入硬件",
            ("patch", "/api/hardware/{hardware_id}"): "更新硬件",
            ("delete", "/api/hardware/{hardware_id}"): "删除硬件",
            ("post", "/api/hardware/{hardware_id}/assets"): "新增硬件版本",
            ("patch", "/api/hardware/{hardware_id}/assets/{asset_id}"): "更新硬件版本",
            ("delete", "/api/hardware/{hardware_id}/assets/{asset_id}"): "删除硬件版本",
            ("post", "/api/hardware/{hardware_id}/calibrate"): "校准硬件",
            ("get", "/api/sync/boards"): "授权看板",
            ("post", "/api/sync/authorize"): "账号授权",
            ("post", "/api/sync/bind"): "认证绑定",
            ("delete", "/api/sync/bindings/{platform}"): "解除绑定",
            ("post", "/api/sync/run"): "立即同步",
            ("get", "/api/sync/run/{platform}"): "同步进度",
            ("post", "/api/sync/run/{platform}/cancel"): "取消同步",
            ("get", "/api/stats/dashboard"): "资产看板",
            ("get", "/api/scrape/games"): "多源检索游戏元数据",
            ("get", "/api/scrape/hardware"): "多源检索硬件元数据",
            ("get", "/api/common/options"): "公共选项",
            ("get", "/api/common/image"): "代理外链图片",
            ("get", "/api/steam/auth"): "Steam 授权",
            ("get", "/api/steam/auth-callback"): "Steam 回调",
        }
        for (method, path), summary in expected_summaries.items():
            self.assertEqual(paths[path][method]["summary"], summary, f"{method.upper()} {path}")

    def test_frontend_js_is_not_cached(self):
        response = self.client.get("/static/js/composables/app-setup.js")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        self.assertIn("const deleteCollection =", response.text)
