import asyncio
import unittest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.game import CollectionOut, GameDetailOut, GameOut
from app.services.game.game_service import game_service


class GameDetailRelatedTests(unittest.TestCase):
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

    def test_game_detail_response_includes_other_platform_games(self):
        now = datetime.utcnow()
        detail = GameDetailOut(
            id=1,
            title="Sekiro™: Shadows Die Twice",
            created_at=now,
            collections=[
                CollectionOut(
                    id=11,
                    game_id=1,
                    game_repo_id=1,
                    platform="PlayStation 4",
                    media_type="数字版",
                    region="港区",
                    reference_price=366.16,
                    purchase_currency="CNY",
                    purchase_platform="PlayStation Store",
                    status="playing",
                    play_hours=93.6,
                    created_at=now,
                    updated_at=now,
                )
            ],
            other_platform_games=[
                GameOut(
                    id=2,
                    title="Sekiro™: Shadows Die Twice",
                    created_at=now,
                    collections=[
                        CollectionOut(
                            id=21,
                            game_id=2,
                            game_repo_id=2,
                            platform="PC / Steam",
                            media_type="数字版",
                            region="国行",
                            reference_price=268.0,
                            purchase_currency="CNY",
                            purchase_platform="Steam",
                            status="completed",
                            play_hours=40.0,
                            created_at=now,
                            updated_at=now,
                        )
                    ],
                )
            ],
        )
        with patch(
            "app.api.endpoints.games.game_service.get_game_detail",
            new_callable=AsyncMock,
            return_value=detail,
        ):
            response = self.client.get("/api/games/1")

        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertIsNone(data["platform"])
        self.assertEqual(len(data["other_platform_games"]), 1)
        self.assertEqual(data["other_platform_games"][0]["collections"][0]["platform"], "PC / Steam")

    def test_game_detail_forwards_platform_query(self):
        now = datetime.utcnow()
        detail = GameDetailOut(
            id=1,
            title="Sekiro™: Shadows Die Twice",
            created_at=now,
            platform="PSN",
        )
        with patch(
            "app.api.endpoints.games.game_service.get_game_detail",
            new_callable=AsyncMock,
            return_value=detail,
        ) as mocked:
            response = self.client.get("/api/games/1?platform=PSN")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["platform"], "PSN")
        mocked.assert_awaited()
        self.assertEqual(mocked.await_args.args[1], 1)
        self.assertEqual(mocked.await_args.args[2], "PSN")

    def test_list_other_platform_games_by_title(self):
        async def _case():
            steam = MagicMock(id=2, title="Sekiro™: Shadows Die Twice", is_deleted=0)
            result = MagicMock()
            result.scalars.return_value.unique.return_value.all.return_value = [steam]
            db = AsyncMock()
            db.execute = AsyncMock(return_value=result)
            return await game_service.list_other_platform_games_by_title(
                db, game_id=1, title="Sekiro™: Shadows Die Twice"
            )

        items = asyncio.run(_case())
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].id, 2)
