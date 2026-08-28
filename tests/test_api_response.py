import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.common.catalog import OPTIONS_REVISION
from app.common.result_code import ResultCode
from app.core.database import get_db
from app.main import app


async def _noop_db():
    yield AsyncMock()


class ApiResponseEnvelopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._patches = [
            patch("app.main.init_db", new_callable=AsyncMock),
            patch("app.main._start_background_price_calibration"),
        ]
        for item in cls._patches:
            item.start()
        app.dependency_overrides[get_db] = _noop_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        app.dependency_overrides.pop(get_db, None)
        for item in reversed(cls._patches):
            item.stop()

    def test_common_options_uses_envelope_and_cache_headers(self):
        response = self.client.get("/api/common/options")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("etag"), f'"{OPTIONS_REVISION}"')
        self.assertIn("max-age=86400", response.headers.get("cache-control", ""))
        body = response.json()
        self.assertEqual(body["retCode"], ResultCode.SUCCESS)
        self.assertEqual(body["msg"], "success")
        self.assertIsInstance(body["requestId"], str)
        self.assertTrue(body["requestId"])
        self.assertEqual(body["data"]["revision"], OPTIONS_REVISION)
        self.assertIn("filter_tabs", body["data"])
        self.assertEqual(response.headers.get("x-request-id"), body["requestId"])

    def test_missing_resource_uses_envelope(self):
        with patch(
            "app.api.endpoints.games.game_service.get_game_detail",
            new_callable=AsyncMock,
            side_effect=HTTPException(status_code=404, detail="游戏档案未找到"),
        ):
            response = self.client.get("/api/games/99999999")
        self.assertEqual(response.status_code, 404)
        body = response.json()
        self.assertEqual(body["retCode"], ResultCode.RESOURCE_NOT_FOUND)
        self.assertEqual(body["msg"], "游戏档案未找到")
        self.assertIsNone(body["data"])
        self.assertTrue(body["requestId"])
        self.assertNotIn("detail", body)
