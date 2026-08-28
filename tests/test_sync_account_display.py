import base64
import json
import tempfile
import time
import unittest
from pathlib import Path

from app.services.sync.nintendo_sync_service import NintendoSyncService
from app.services.sync.session_store import SyncSessionStore
from app.utils.sync.account_util import SyncAccountUtil


def _make_jwt(exp):
    header = base64.urlsafe_b64encode(b'{"alg":"none"}').rstrip(b"=").decode()
    payload = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).rstrip(b"=").decode()
    return f"{header}.{payload}.sig"


class FormatSyncDateTests(unittest.TestCase):
    def test_missing_date_is_none_not_today(self):
        self.assertIsNone(SyncAccountUtil.format_sync_date(None))
        self.assertIsNone(SyncAccountUtil.format_sync_date(""))

    def test_iso_datetime_becomes_yyyymmdd(self):
        self.assertEqual(SyncAccountUtil.format_sync_date("2026-08-01T12:34:56"), "20260801")

    def test_unparseable_value_is_none(self):
        self.assertIsNone(SyncAccountUtil.format_sync_date("not-a-date"))


class SteamAccountHelperTests(unittest.TestCase):
    def test_short_id_from_steam64(self):
        self.assertEqual(SyncAccountUtil.steam_short_id("76561197960265729"), "1")

    def test_short_id_without_steam64_is_empty(self):
        self.assertEqual(SyncAccountUtil.steam_short_id(None), "")
        self.assertEqual(SyncAccountUtil.steam_short_id("abc"), "abc")

    def test_account_age_missing_is_none(self):
        self.assertIsNone(SyncAccountUtil.account_age_years(None))
        self.assertIsNone(SyncAccountUtil.account_age_years(""))


class NintendoSessionExpiryTests(unittest.TestCase):
    def test_expired_jwt_is_invalid(self):
        expired = _make_jwt(int(time.time()) - 30)
        self.assertTrue(NintendoSyncService._session_token_is_expired(expired))

    def test_future_jwt_is_valid(self):
        active = _make_jwt(int(time.time()) + 3600)
        self.assertFalse(NintendoSyncService._session_token_is_expired(active))

    def test_malformed_token_is_invalid(self):
        self.assertTrue(NintendoSyncService._session_token_is_expired(""))
        self.assertTrue(NintendoSyncService._session_token_is_expired("not-a-jwt"))
        self.assertTrue(NintendoSyncService._session_token_is_expired("only.one"))


class NintendoStoreExpiryTests(unittest.TestCase):
    def test_expired_session_is_cleared(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = SyncSessionStore(Path(tmp.name))
        store.upsert(
            "NINTENDO",
            {"session_token": _make_jwt(int(time.time()) - 30)},
            {"nickname": "n"},
        )
        svc = NintendoSyncService(store=store)
        self.assertFalse(svc.has_valid_session())
        self.assertIsNone(store.get("NINTENDO"))


if __name__ == "__main__":
    unittest.main()
