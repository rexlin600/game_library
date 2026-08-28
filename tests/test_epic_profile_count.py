import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.services.sync.epic_sync_service import EpicSyncService


class EpicAssetsCountTests(unittest.TestCase):
    def test_count_assets_entries_list(self):
        self.assertEqual(EpicSyncService._count_assets_entries([{}, {}]), 2)

    def test_count_assets_entries_platform_dict(self):
        payload = {"Windows": [{}, {}, {}], "Mac": [{}]}
        self.assertEqual(EpicSyncService._count_assets_entries(payload), 4)

    def test_count_games_in_list_payload_skips_dlc(self):
        payload = [
            {"app_title": "Game A", "is_dlc": False},
            {"app_title": "DLC", "is_dlc": True},
            {"app_title": "", "is_dlc": False},
            {"app_title": "Game B"},
        ]
        self.assertEqual(EpicSyncService._count_games_in_list_payload(payload), 2)

    def test_count_assets_from_disk_uses_platform_lists(self):
        with tempfile.TemporaryDirectory() as tmp:
            legendary = Path(tmp) / "epic" / "legendary"
            legendary.mkdir(parents=True)
            (legendary / "assets.json").write_text(
                json.dumps({"Windows": [{}, {}, {}]}),
                encoding="utf-8",
            )
            service = EpicSyncService()
            with patch("app.services.sync.epic_sync_service.settings") as mock_settings:
                mock_settings.STORAGE_DIR = Path(tmp)
                self.assertEqual(service._count_assets_from_disk(), 3)


class EpicConnectProfileTests(unittest.IsolatedAsyncioTestCase):
    async def test_connect_writes_real_library_count_to_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage = Path(tmp)
            legendary = storage / "epic" / "legendary"
            legendary.mkdir(parents=True)
            (legendary / "user.json").write_text(
                json.dumps({"account_id": "e1", "displayName": "epicuser"}),
                encoding="utf-8",
            )
            from app.services.sync.session_store import SyncSessionStore

            store = SyncSessionStore(storage)
            service = EpicSyncService()
            base_profile = {
                "account_id": "e1",
                "nickname": "epicuser",
                "games_available": 1,
            }
            with patch("app.services.sync.epic_sync_service.settings") as mock_settings, patch(
                "app.services.sync.epic_sync_service.sync_session_store", store
            ), patch.object(service, "_command", new_callable=AsyncMock) as mock_command, patch.object(
                service, "session_profile", new_callable=AsyncMock, return_value=(base_profile, None)
            ), patch.object(
                service, "_resolve_library_game_count", new_callable=AsyncMock, return_value=42
            ):
                mock_settings.STORAGE_DIR = storage
                mock_command.side_effect = [
                    ("", None),
                ]
                err = await service.connect("auth-code")
            self.assertIsNone(err)
            row = store.get("EPIC")
            self.assertIsNotNone(row)
            self.assertEqual(row["profile"]["games_available"], 42)
            self.assertEqual(row["profile"]["nickname"], "epicuser")


if __name__ == "__main__":
    unittest.main()
