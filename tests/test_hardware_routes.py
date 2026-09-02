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

    def test_hardware_asset_update_schema_excludes_profile_source_fields(self):
        from app.schemas.hardware import HardwareAssetUpdate

        self.assertNotIn("source", HardwareAssetUpdate.model_fields)
        self.assertNotIn("source_id", HardwareAssetUpdate.model_fields)

    def test_hardware_asset_update_coerces_blank_optional_fields(self):
        from app.schemas.hardware import HardwareAssetUpdate

        payload = HardwareAssetUpdate.model_validate({
            "condition": "全新未拆",
            "purchase_price": 1100,
            "purchase_currency": "CNY",
            "purchase_platform": "",
            "purchase_date": "",
            "serial_number": "  ",
            "status": "active",
            "storage_location": "",
            "notes": "",
        })
        self.assertIsNone(payload.purchase_date)
        self.assertIsNone(payload.serial_number)
        self.assertIsNone(payload.storage_location)
        self.assertIsNone(payload.notes)
        self.assertIsNone(payload.purchase_platform)

    def test_iter_asset_updates_skips_null_non_nullable_and_unknown_fields(self):
        from app.schemas.hardware import HardwareAssetUpdate
        from app.services.hardware.hardware_service import HardwareService

        payload = HardwareAssetUpdate.model_validate({
            "condition": "95新/微瑕",
            "purchase_price": None,
            "purchase_platform": None,
            "purchase_date": None,
            "notes": "桌面主力",
            "status": "idle",
        })
        applied = dict(HardwareService._iter_asset_updates(payload))
        self.assertEqual(applied["condition"], "95新/微瑕")
        self.assertEqual(applied["status"], "idle")
        self.assertEqual(applied["notes"], "桌面主力")
        self.assertIsNone(applied["purchase_date"])
        self.assertNotIn("purchase_price", applied)
        self.assertNotIn("purchase_platform", applied)
        self.assertNotIn("source", applied)

    def test_patch_asset_accepts_blank_optional_fields(self):
        from datetime import date, datetime

        from app.schemas.hardware import HardwareAssetRead

        fake = HardwareAssetRead(
            id=7,
            hardware_id=7,
            condition="9成新/正常成色",
            purchase_price=1100,
            purchase_currency="CNY",
            purchase_platform="闲鱼",
            purchase_date=date(2026, 9, 1),
            serial_number=None,
            status="active",
            storage_location=None,
            notes=None,
            created_at=datetime(2026, 9, 2, 7, 9, 58),
            updated_at=datetime(2026, 9, 2, 7, 10, 23),
            is_deleted=0,
        )
        with patch(
            "app.api.endpoints.hardware.hardware_service.update_asset",
            new_callable=AsyncMock,
            return_value=fake,
        ):
            res = self.client.patch(
                "/api/hardware/7/assets/7",
                json={
                    "serial_number": "",
                    "condition": "9成新/正常成色",
                    "purchase_price": 1100,
                    "purchase_currency": "CNY",
                    "purchase_platform": "闲鱼",
                    "purchase_date": "",
                    "status": "active",
                    "storage_location": "",
                    "notes": "",
                },
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["retCode"], 1)

    def test_old_scrape_and_flat_asset_paths_are_404(self):
        self.assertEqual(self.client.get("/api/hardware/scrape/search", params={"query": "ps5"}).status_code, 404)
        self.assertEqual(self.client.put("/api/hardware/assets/1", json={}).status_code, 404)
        self.assertEqual(self.client.delete("/api/hardware/assets/1").status_code, 404)
