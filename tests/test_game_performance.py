import unittest
from unittest.mock import AsyncMock, MagicMock, patch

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

    async def test_delete_collection_keeps_game_when_others_remain(self):
        col = MagicMock(game_repo_id=7)
        db = AsyncMock()
        db.scalar = AsyncMock(return_value=1)
        db.get = AsyncMock()
        db.commit = AsyncMock()

        with patch.object(game_service, "_require_collection", new=AsyncMock(return_value=col)):
            result = await game_service.delete_collection(db, 7, 3)

        self.assertEqual(result["message"], "藏品已删除")
        self.assertEqual(col.is_deleted, 1)
        db.get.assert_not_awaited()
        db.commit.assert_awaited_once()

    async def test_delete_last_collection_also_deletes_game(self):
        col = MagicMock(game_repo_id=7)
        game = MagicMock(is_deleted=0)
        db = AsyncMock()
        db.scalar = AsyncMock(return_value=0)
        db.get = AsyncMock(return_value=game)
        db.commit = AsyncMock()

        with patch.object(game_service, "_require_collection", new=AsyncMock(return_value=col)):
            result = await game_service.delete_collection(db, 7, 3)

        self.assertEqual(result["message"], "藏品已删除")
        self.assertEqual(col.is_deleted, 1)
        self.assertEqual(game.is_deleted, 1)
        db.commit.assert_awaited_once()

    async def test_update_collection_vacates_deleted_sync_identity(self):
        from app.schemas.game import CollectionUpdate

        col = MagicMock(
            id=716,
            platform="Nintendo Switch",
            sync_external_id="Nintendo Switch:0400f5802371e000",
            entry_type="sync",
        )
        deleted = MagicMock(id=800, is_deleted=1, sync_external_id="Nintendo Switch:0400f5802371e000")
        db = AsyncMock()
        db.execute = AsyncMock(
            return_value=MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[deleted]))))
        )
        db.commit = AsyncMock()
        db.refresh = AsyncMock()

        with patch.object(game_service, "_require_collection", new=AsyncMock(return_value=col)):
            result = await game_service.update_collection(
                db, 713, 716, CollectionUpdate(platform="Nintendo Switch 2")
            )

        self.assertEqual(result, col)
        self.assertEqual(col.platform, "Nintendo Switch 2")
        self.assertIsNone(deleted.sync_external_id)
        db.commit.assert_awaited_once()

    async def test_update_collection_rejects_live_sync_identity_conflict(self):
        from fastapi import HTTPException

        from app.schemas.game import CollectionUpdate

        col = MagicMock(
            id=716,
            platform="Nintendo Switch",
            sync_external_id="Nintendo Switch:0400f5802371e000",
            entry_type="sync",
        )
        live = MagicMock(id=801, is_deleted=0)
        db = AsyncMock()
        db.execute = AsyncMock(
            return_value=MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[live]))))
        )
        db.commit = AsyncMock()

        with patch.object(game_service, "_require_collection", new=AsyncMock(return_value=col)):
            with self.assertRaises(HTTPException) as ctx:
                await game_service.update_collection(
                    db, 713, 716, CollectionUpdate(platform="Nintendo Switch 2")
                )

        self.assertEqual(ctx.exception.status_code, 409)
        db.commit.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
