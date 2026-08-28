import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app


class ScrapeRouteTests(unittest.TestCase):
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

    def test_games_search_empty_query_returns_empty_list(self):
        res = self.client.get("/api/scrape/games")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"], [])

    def test_old_search_path_is_404(self):
        self.assertEqual(self.client.get("/api/scrape/search", params={"query": "elden"}).status_code, 404)

    def test_hardware_search_requires_query(self):
        self.assertEqual(self.client.get("/api/scrape/hardware").status_code, 422)
