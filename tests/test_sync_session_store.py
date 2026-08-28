# tests/test_sync_session_store.py
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.services.sync.session_store import SyncSessionStore


class SyncSessionStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.store = SyncSessionStore(self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def test_get_missing_is_none(self):
        self.assertIsNone(self.store.get("STEAM"))

    def test_upsert_then_get(self):
        self.store.upsert("STEAM", {"steam_id": "1", "api_key": "k"}, {"persona_name": "n"})
        row = self.store.get("STEAM")
        self.assertEqual(row["platform"], "STEAM")
        self.assertEqual(row["credentials"]["api_key"], "k")
        self.assertEqual(row["profile"]["persona_name"], "n")

    def test_upsert_overwrites_same_platform(self):
        self.store.upsert("STEAM", {"steam_id": "1", "api_key": "a"}, {"n": 1})
        self.store.upsert("STEAM", {"steam_id": "2", "api_key": "b"}, {"n": 2})
        rows = self.store.all()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["credentials"]["steam_id"], "2")

    def test_clear_only_one_platform(self):
        self.store.upsert("STEAM", {"steam_id": "1", "api_key": "k"}, {})
        self.store.upsert("PSN", {"npsso": "x" * 64}, {"online_id": "p"})
        self.store.clear("STEAM")
        self.assertIsNone(self.store.get("STEAM"))
        self.assertIsNotNone(self.store.get("PSN"))

    def test_clear_missing_file_is_ok(self):
        self.store.clear("STEAM")

    def test_invalid_json_reads_as_empty(self):
        self.store.path.write_text("{not-json", encoding="utf-8")
        self.assertEqual(self.store.all(), [])
        self.assertIsNone(self.store.get("STEAM"))

    def test_non_array_reads_as_empty(self):
        self.store.path.write_text('{"platform": "STEAM"}', encoding="utf-8")
        self.assertEqual(self.store.all(), [])

    def test_unknown_platform_entries_are_ignored(self):
        self.store.path.write_text(
            json.dumps([{"platform": "NES", "credentials": {}, "profile": {}}]),
            encoding="utf-8",
        )
        self.assertEqual(self.store.all(), [])

    def test_concurrent_upserts_keep_all_platforms(self):
        platforms = ["STEAM", "PSN", "XBOX", "NINTENDO", "EPIC"]

        def write(p):
            self.store.upsert(p, {"k": p}, {"n": p})

        with ThreadPoolExecutor(max_workers=5) as ex:
            list(ex.map(write, platforms * 8))
        self.assertEqual({e["platform"] for e in self.store.all()}, set(platforms))

    def test_migrate_from_env_and_legacy_files(self):
        env = self.dir / ".env"
        env.write_text(
            "STEAM_WEB_API_KEY=steamkey\nSTEAM_64_ID=76561198000000000\n"
            "PSN_NPSSO_TOKEN=" + ("n" * 64) + "\nXBOX_API_KEY=xboxkey\n",
            encoding="utf-8",
        )
        (self.dir / "steam_session.json").write_text(
            json.dumps({"steam_id": "76561198111111111", "profile": {"persona_name": "s"}}),
            encoding="utf-8",
        )
        (self.dir / "psn_session.json").write_text(
            json.dumps({"online_id": "psn", "total_games_count": 3}),
            encoding="utf-8",
        )
        (self.dir / "xbox_session.json").write_text(
            json.dumps({"gamertag": "xb", "total_games_count": 2}),
            encoding="utf-8",
        )
        (self.dir / "nintendo_session.json").write_text(
            json.dumps({"session_token": "jwt", "profile": {"nickname": "ns"}}),
            encoding="utf-8",
        )
        legendary = self.dir / "epic" / "legendary"
        legendary.mkdir(parents=True)
        (legendary / "user.json").write_text(
            json.dumps({"account_id": "e1", "displayName": "epicuser"}),
            encoding="utf-8",
        )
        (legendary / "assets.json").write_text("[{}, {}]", encoding="utf-8")
        store = SyncSessionStore(self.dir, env)
        self.assertTrue(store.migrate_if_needed())
        steam = store.get("STEAM")
        self.assertEqual(steam["credentials"]["api_key"], "steamkey")
        self.assertEqual(steam["credentials"]["steam_id"], "76561198111111111")
        self.assertEqual(store.get("PSN")["credentials"]["npsso"], "n" * 64)
        self.assertEqual(store.get("XBOX")["profile"]["gamertag"], "xb")
        self.assertEqual(store.get("NINTENDO")["credentials"]["session_token"], "jwt")
        self.assertEqual(store.get("EPIC")["profile"]["nickname"], "epicuser")
        self.assertEqual(store.get("EPIC")["profile"]["games_available"], 2)
        self.assertFalse((self.dir / "steam_session.json").exists())
        self.assertFalse((self.dir / "psn_session.json").exists())
        self.assertFalse((self.dir / "xbox_session.json").exists())
        self.assertFalse((self.dir / "nintendo_session.json").exists())
        self.assertTrue((legendary / "user.json").exists())

    def test_migrate_skips_platform_without_credentials(self):
        env = self.dir / ".env"
        env.write_text("STEAM_WEB_API_KEY=onlykey\n", encoding="utf-8")
        store = SyncSessionStore(self.dir, env)
        store.migrate_if_needed()
        self.assertIsNone(store.get("STEAM"))
        self.assertIsNone(store.get("PSN"))

    def test_existing_unified_file_skips_migration(self):
        env = self.dir / ".env"
        env.write_text("STEAM_WEB_API_KEY=k\nSTEAM_ID64=76561198000000000\n", encoding="utf-8")
        self.store.path.write_text("[]", encoding="utf-8")
        (self.dir / "steam_session.json").write_text(
            json.dumps({"steam_id": "1", "profile": {}}), encoding="utf-8"
        )
        self.assertFalse(self.store.migrate_if_needed())
        self.assertEqual(self.store.all(), [])
        self.assertTrue((self.dir / "steam_session.json").exists())

    def test_migrate_steam_id_from_env_when_session_missing(self):
        env = self.dir / ".env"
        env.write_text("STEAM_WEB_API_KEY=k\nSTEAM_ID64=76561198000000000\n", encoding="utf-8")
        store = SyncSessionStore(self.dir, env)
        store.migrate_if_needed()
        self.assertEqual(store.get("STEAM")["credentials"]["steam_id"], "76561198000000000")

    def test_migrate_epic_counts_games_in_platform_dict(self):
        env = self.dir / ".env"
        env.write_text("", encoding="utf-8")
        legendary = self.dir / "epic" / "legendary"
        legendary.mkdir(parents=True)
        (legendary / "user.json").write_text(
            json.dumps({"account_id": "e1", "displayName": "epicuser"}),
            encoding="utf-8",
        )
        (legendary / "assets.json").write_text(
            json.dumps({"Windows": [{}, {}, {}], "Mac": [{}]}),
            encoding="utf-8",
        )
        store = SyncSessionStore(self.dir, env)
        store.migrate_if_needed()
        self.assertEqual(store.get("EPIC")["profile"]["games_available"], 4)


if __name__ == "__main__":
    unittest.main()
