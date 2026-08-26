import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.igdb_service import MultiSourceScraperService


class SearchRawgTests(unittest.IsolatedAsyncioTestCase):
    async def test_search_rawg_accepts_null_optional_collections(self):
        response = MagicMock(status_code=200)
        response.json.return_value = {
            "results": [{
                "id": 1,
                "name": "Null-safe game",
                "platforms": None,
                "short_screenshots": None,
                "genres": None,
            }]
        }
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        client_context = MagicMock()
        client_context.__aenter__ = AsyncMock(return_value=client)
        client_context.__aexit__ = AsyncMock(return_value=None)

        with patch("app.services.igdb_service.httpx.AsyncClient", return_value=client_context):
            result = await MultiSourceScraperService().search_rawg("Null-safe game")

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].title, "Null-safe game")
        self.assertEqual(result[0].genres, "")
        self.assertIsNone(result[0].screenshots)
