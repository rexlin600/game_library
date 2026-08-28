import unittest
from unittest.mock import AsyncMock, MagicMock

from app.services.game.game_service import game_service


class GamePerformanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_delete_game_uses_bulk_update(self):
        db = AsyncMock()
        db.execute = AsyncMock(
            side_effect=[
                MagicMock(scalar_one_or_none=MagicMock(return_value=1)),
                MagicMock(),
                MagicMock(),
            ]
        )
        db.commit = AsyncMock()

        result = await game_service.delete_game(db, 42)

        self.assertEqual(result["message"], "游戏已删除")
        self.assertEqual(db.execute.await_count, 3)
        db.commit.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
