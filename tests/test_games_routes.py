import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app


class GameCollectionRouteTests(unittest.TestCase):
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

    def test_old_collection_path_is_404(self):
        self.assertEqual(self.client.delete("/api/games/collections/1").status_code, 404)
        self.assertEqual(self.client.put("/api/games/collections/1", json={}).status_code, 404)

    def test_counts_returns_platforms(self):
        with patch(
            "app.api.endpoints.games.game_service.platform_counts",
            new_callable=AsyncMock,
            return_value={"platforms": {"PSN": 45, "Switch": 0}, "total": 45},
        ):
            res = self.client.get("/api/games/counts")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertEqual(data["platforms"]["PSN"], 45)
        self.assertEqual(data["total"], 45)

    def test_game_update_schema_excludes_original_title(self):
        from app.schemas.game import GameUpdate

        self.assertNotIn("original_title", GameUpdate.model_fields)
