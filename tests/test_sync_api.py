import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.database import engine
from app.main import app


class SyncApiContractTests(unittest.TestCase):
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

    def setUp(self):
        engine.sync_engine.dispose()

    def test_boards_returns_items_for_all_platforms(self):
        from app.services.sync.session_store import sync_session_store
        previous_epic = sync_session_store.get("EPIC")
        previous_nintendo = sync_session_store.get("NINTENDO")
        try:
            res = self.client.get("/api/sync/boards")
            self.assertEqual(res.status_code, 200)
            items = res.json()["data"]["items"]
            platforms = {row["platform"] for row in items}
            self.assertEqual(platforms, {"STEAM", "EPIC", "PSN", "XBOX", "NINTENDO"})
        finally:
            if previous_epic:
                sync_session_store.upsert(
                    "EPIC",
                    previous_epic.get("credentials") or {},
                    previous_epic.get("profile") or {},
                )
            else:
                sync_session_store.clear("EPIC")
            if previous_nintendo:
                sync_session_store.upsert(
                    "NINTENDO",
                    previous_nintendo.get("credentials") or {},
                    previous_nintendo.get("profile") or {},
                )
            else:
                sync_session_store.clear("NINTENDO")

    def test_boards_unknown_platform_is_400(self):
        res = self.client.get("/api/sync/boards", params={"platform": "NES"})
        self.assertEqual(res.status_code, 400)

    def test_steam_bind_is_400(self):
        res = self.client.post("/api/sync/bind", json={"platform": "STEAM"})
        self.assertEqual(res.status_code, 400)
        self.assertIn("authorize", res.json()["msg"])

    def test_psn_bind_missing_token_is_422(self):
        res = self.client.post("/api/sync/bind", json={"platform": "PSN"})
        self.assertEqual(res.status_code, 422)

    def test_run_unbound_is_400(self):
        from app.services.sync.session_store import sync_session_store
        previous = sync_session_store.get("EPIC")
        try:
            with patch(
                "app.services.sync.strategies.epic.epic_sync_service.has_valid_session",
                new_callable=AsyncMock,
                return_value=False,
            ):
                res = self.client.post("/api/sync/run", json={"platform": "EPIC"})
            self.assertEqual(res.status_code, 400)
            self.assertIn("重新连接 Epic", res.json()["msg"])
        finally:
            if previous:
                sync_session_store.upsert(
                    "EPIC",
                    previous.get("credentials") or {},
                    previous.get("profile") or {},
                )
            else:
                sync_session_store.clear("EPIC")

    def test_old_account_path_is_404(self):
        self.assertEqual(self.client.get("/api/sync/account", params={"platform": "STEAM"}).status_code, 404)
        self.assertEqual(self.client.get("/api/sync/ready-status").status_code, 404)
        self.assertEqual(self.client.get("/api/sync/nintendo/auth-url").status_code, 404)

    def test_steam_authorize_without_api_key_is_400(self):
        from app.services.sync.session_store import sync_session_store
        previous = sync_session_store.get("STEAM")
        try:
            res = self.client.post(
                "/api/sync/authorize",
                json={"platform": "STEAM", "steam_id": "76561197960265729"},
            )
            self.assertEqual(res.status_code, 400)
            self.assertIn("API Key", res.json()["msg"])
        finally:
            if previous:
                sync_session_store.upsert(
                    "STEAM",
                    previous.get("credentials") or {},
                    previous.get("profile") or {},
                )
            else:
                sync_session_store.clear("STEAM")

    def test_psn_bind_invalid_token_clears_session(self):
        from app.services.sync.session_store import sync_session_store
        previous = sync_session_store.get("PSN")
        try:
            sync_session_store.upsert("PSN", {"npsso": "old"}, {"online_id": "x"})
            with patch(
                "app.services.sync.strategies.psn.psn_sync_service.exchange_npsso_for_token",
                new_callable=AsyncMock,
                return_value=(None, None, "NPSSO 已失效"),
            ):
                res = self.client.post("/api/sync/bind", json={"platform": "PSN", "token": "x" * 64})
            self.assertEqual(res.status_code, 400)
            self.assertIsNone(sync_session_store.get("PSN"))
        finally:
            if previous:
                sync_session_store.upsert(
                    "PSN",
                    previous.get("credentials") or {},
                    previous.get("profile") or {},
                )
            else:
                sync_session_store.clear("PSN")

    def test_xbox_bind_invalid_key_clears_session(self):
        from app.services.sync.session_store import sync_session_store
        previous = sync_session_store.get("XBOX")
        try:
            sync_session_store.upsert("XBOX", {"api_key": "old"}, {"gamertag": "x"})
            with patch(
                "app.services.sync.strategies.xbox.xbox_sync_service.fetch_xbox_account",
                new_callable=AsyncMock,
                return_value=(None, "Xbox API Key 已失效"),
            ):
                res = self.client.post("/api/sync/bind", json={"platform": "XBOX", "token": "x" * 64})
            self.assertEqual(res.status_code, 400)
            self.assertIsNone(sync_session_store.get("XBOX"))
        finally:
            if previous:
                sync_session_store.upsert(
                    "XBOX",
                    previous.get("credentials") or {},
                    previous.get("profile") or {},
                )
            else:
                sync_session_store.clear("XBOX")

    def test_boards_uses_cached_steam_session_without_remote(self):
        from app.services.sync.session_store import sync_session_store
        previous = sync_session_store.get("STEAM")
        try:
            sync_session_store.upsert(
                "STEAM",
                {"steam_id": "76561197960265729", "api_key": "k"},
                {
                    "persona_name": "cached",
                    "avatar_full": "",
                    "total_games_count": 3,
                    "loccountrycode": "CN",
                },
            )
            with patch(
                "app.services.sync.strategies.steam.steam_sync_service.fetch_player_summary",
                new_callable=AsyncMock,
            ) as fetch_summary, patch(
                "app.services.sync.strategies.steam.steam_sync_service.fetch_owned_games",
                new_callable=AsyncMock,
            ) as fetch_games:
                res = self.client.get("/api/sync/boards", params={"platform": "STEAM"})
            self.assertEqual(res.status_code, 200)
            card = res.json()["data"]["items"][0]
            self.assertTrue(card["ready"])
            self.assertEqual(card["account"]["nickname"], "cached")
            fetch_summary.assert_not_called()
            fetch_games.assert_not_called()
        finally:
            if previous:
                sync_session_store.upsert(
                    "STEAM",
                    previous.get("credentials") or {},
                    previous.get("profile") or {},
                )
            else:
                sync_session_store.clear("STEAM")

    def test_run_steam_without_session_is_400(self):
        from app.services.sync.session_store import sync_session_store
        previous = sync_session_store.get("STEAM")
        try:
            sync_session_store.clear("STEAM")
            res = self.client.post("/api/sync/run", json={"platform": "STEAM"})
            self.assertEqual(res.status_code, 400)
            self.assertIn("授权", res.json()["msg"])
        finally:
            if previous:
                sync_session_store.upsert(
                    "STEAM",
                    previous.get("credentials") or {},
                    previous.get("profile") or {},
                )
            else:
                sync_session_store.clear("STEAM")

    def test_concurrent_run_different_platforms_are_independent(self):
        """不同平台可同时启动同步，互不阻塞；各自返回 started。"""
        steam_started = {"status": "started", "message": "ok", "state": {"status": "running"}}
        epic_started = {"status": "started", "message": "ok", "state": {"status": "running"}}
        with patch(
            "app.services.sync.strategies.steam.steam_sync_service.get_active_steam_id",
            return_value="76561197960265729",
        ), patch(
            "app.services.sync.strategies.steam.steam_sync_service.get_active_api_key",
            return_value="test-key",
        ), patch(
            "app.services.sync.strategies.steam.steam_sync_service.start_sync_task",
            new_callable=AsyncMock,
            return_value=steam_started,
        ) as steam_run, patch(
            "app.services.sync.strategies.epic.epic_sync_service.has_valid_session",
            new_callable=AsyncMock,
            return_value=True,
        ), patch(
            "app.services.sync.strategies.epic.epic_sync_service.start_sync_task",
            new_callable=AsyncMock,
            return_value=epic_started,
        ) as epic_run, patch(
            "app.services.sync.strategies.steam.steam_sync_service.get_sync_state",
            return_value={"status": "running", "processed": 1},
        ), patch(
            "app.services.sync.strategies.epic.epic_sync_service.get_sync_state",
            return_value={"status": "running", "processed": 2},
        ):
            steam_res = self.client.post("/api/sync/run", json={"platform": "STEAM"})
            epic_res = self.client.post("/api/sync/run", json={"platform": "EPIC"})
            self.assertEqual(steam_res.status_code, 200)
            self.assertEqual(epic_res.status_code, 200)
            self.assertEqual(steam_res.json()["data"]["status"], "started")
            self.assertEqual(epic_res.json()["data"]["status"], "started")
            steam_run.assert_awaited_once()
            epic_run.assert_awaited_once()

            steam_status = self.client.get("/api/sync/run/STEAM")
            epic_status = self.client.get("/api/sync/run/EPIC")
            self.assertEqual(steam_status.status_code, 200)
            self.assertEqual(epic_status.status_code, 200)
            self.assertEqual(steam_status.json()["data"]["status"], "running")
            self.assertEqual(epic_status.json()["data"]["status"], "running")
