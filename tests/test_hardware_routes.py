import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.database import engine
from app.main import app


class HardwareRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._patches = [
            patch("app.main.init_db", new_callable=AsyncMock),
            patch("app.main._start_background_price_calibration"),
        ]
        for item in cls._patches:
            item.start()
        engine.sync_engine.dispose()
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        for item in reversed(cls._patches):
            item.stop()

    def test_list_includes_pagination_fields(self):
        res = self.client.get("/api/hardware", params={"page": 1, "page_size": 24})
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        for key in ("items", "total", "page", "page_size", "total_pages"):
            self.assertIn(key, data)

    def test_counts_returns_total(self):
        with patch(
            "app.api.endpoints.hardware.hardware_service.hardware_counts",
            new_callable=AsyncMock,
            return_value={"total": 6},
        ):
            res = self.client.get("/api/hardware/counts")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertEqual(data["total"], 6)
        self.assertNotIn("category_counts", data)

    def test_hardware_update_schema_excludes_original_name(self):
        from app.schemas.hardware import HardwareUpdate

        self.assertIn("name", HardwareUpdate.model_fields)
        self.assertNotIn("original_name", HardwareUpdate.model_fields)

    def test_old_scrape_and_flat_asset_paths_are_404(self):
        self.assertEqual(self.client.get("/api/hardware/scrape/search", params={"query": "ps5"}).status_code, 404)
        self.assertEqual(self.client.put("/api/hardware/assets/1", json={}).status_code, 404)
        self.assertEqual(self.client.delete("/api/hardware/assets/1").status_code, 404)
