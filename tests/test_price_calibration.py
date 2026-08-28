import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.models.game import GameRepo, GameUserRepo
from app.services.game.price_calibration_service import PriceCalibrationService


class PriceCalibrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_calibrate_free_game(self):
        service = PriceCalibrationService()
        game = GameRepo(
            id=1,
            title="Counter-Strike 2",
            original_title="Counter-Strike 2",
            source="STEAM",
            source_id="730",
            official_price=None,
        )
        col = GameUserRepo(
            id=1,
            game_repo_id=1,
            platform="PC / Steam",
            reference_price=0.0,
            is_deleted=0,
        )
        official_price, cny = await service.calibrate_single_game(game, [col])
        self.assertEqual(official_price, "免费游玩")
        self.assertEqual(cny, 0.0)

    async def test_calibrate_steam_appdetails_success(self):
        service = PriceCalibrationService()
        game = GameRepo(
            id=2,
            title="Cyberpunk 2077",
            original_title="Cyberpunk 2077",
            source="STEAM",
            source_id="1091500",
            official_price=None,
        )
        col = GameUserRepo(
            id=2,
            game_repo_id=2,
            platform="PC / Steam",
            reference_price=0.0,
            is_deleted=0,
        )
        with patch("app.services.game.price_calibration_service.fetch_steam_appdetails_price", new=AsyncMock(return_value="¥298.00")):
            official_price, cny = await service.calibrate_single_game(game, [col])

        self.assertEqual(official_price, "¥298.00")
        self.assertEqual(cny, 298.0)

    async def test_calibrate_cross_platform_store_search_fallback(self):
        service = PriceCalibrationService()
        game = GameRepo(
            id=3,
            title="Control",
            original_title="Control Ultimate Edition",
            source="EPIC",
            source_id="epic_123",
            official_price=None,
        )
        col = GameUserRepo(
            id=3,
            game_repo_id=3,
            platform="PC / Epic",
            reference_price=0.0,
            is_deleted=0,
        )
        with patch("app.services.game.price_calibration_service.resolve_official_store_price", new=AsyncMock(return_value="¥198.00")):
            official_price, cny = await service.calibrate_single_game(game, [col])

        self.assertEqual(official_price, "¥198.00")
        self.assertEqual(cny, 198.0)
