import base64
import json
import time
import unittest

from app.api.endpoints.sync_platforms import (
    _account_age_years,
    _format_sync_date,
    _steam_short_id,
)
from app.services.nintendo_sync_service import NintendoSyncService


def _make_jwt(exp):
    header = base64.urlsafe_b64encode(b'{"alg":"none"}').rstrip(b"=").decode()
    payload = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).rstrip(b"=").decode()
    return f"{header}.{payload}.sig"


class FormatSyncDateTests(unittest.TestCase):
    def test_missing_date_is_none_not_today(self):
        self.assertIsNone(_format_sync_date(None))
        self.assertIsNone(_format_sync_date(""))

    def test_iso_datetime_becomes_yyyymmdd(self):
        self.assertEqual(_format_sync_date("2026-08-01T12:34:56"), "20260801")

    def test_unparseable_value_is_none(self):
        self.assertIsNone(_format_sync_date("not-a-date"))


class SteamAccountHelperTests(unittest.TestCase):
    def test_short_id_from_steam64(self):
        self.assertEqual(_steam_short_id("76561197960265729"), "1")

    def test_short_id_without_steam64_is_empty(self):
        self.assertEqual(_steam_short_id(None), "")
        self.assertEqual(_steam_short_id("abc"), "abc")

    def test_account_age_missing_is_none(self):
        self.assertIsNone(_account_age_years(None))
        self.assertIsNone(_account_age_years(""))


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


if __name__ == "__main__":
    unittest.main()
