import unittest
from types import SimpleNamespace

from app.services.sync.strategies.support import make_board_card
from app.utils.game.metadata_util import GameMetadataUtil
from app.utils.sync.psn_profile_util import PsnProfileUtil
from app.utils.sync.xbox_presence_util import XboxPresenceUtil


class PsnProfileParseTests(unittest.TestCase):
    def test_country_from_two_letter_field(self):
        self.assertEqual(PsnProfileUtil.extract_country_code({"country": "jp"}), "JP")

    def test_country_from_locale_list(self):
        self.assertEqual(PsnProfileUtil.extract_country_code({"languages": ["zh-Hans-CN"]}), "CN")
        self.assertEqual(PsnProfileUtil.extract_country_code({"locale": "ja-JP"}), "JP")

    def test_language_only_locale_is_empty(self):
        self.assertEqual(PsnProfileUtil.extract_country_code({"languages": ["en"]}), "")
        self.assertEqual(PsnProfileUtil.extract_country_code({"languages": ["zh-Hans"]}), "")

    def test_about_me_from_personal_detail(self):
        self.assertEqual(
            PsnProfileUtil.extract_about_me({"personalDetail": {"aboutMe": " hello "}}),
            "hello",
        )


class XboxPresenceParseTests(unittest.TestCase):
    def test_online_with_title(self):
        payload = [{
            "xuid": "123",
            "state": "Online",
            "lastSeen": {"titleName": "Halo Infinite"},
        }]
        parsed = XboxPresenceUtil.parse_presence_payload(payload, "123")
        self.assertEqual(parsed["online_status"], "正在玩 Halo Infinite")
        self.assertEqual(parsed["presence"], "正在玩 Halo Infinite")

    def test_offline_state(self):
        parsed = XboxPresenceUtil.parse_presence_payload({"xuid": "123", "state": "Offline"}, "123")
        self.assertEqual(parsed["presence"], "离线")

    def test_ignores_other_xuid(self):
        payload = [{"xuid": "999", "state": "Online"}]
        self.assertEqual(XboxPresenceUtil.parse_presence_payload(payload, "123"), {})

    def test_friend_rank_includes_self(self):
        people = [
            {"xuid": "a", "gamerscore": 400},
            {"xuid": "b", "gamerscore": 100},
        ]
        self.assertEqual(XboxPresenceUtil.parse_friend_rank(people, "me", 250), "2/3")


class GameMetadataFillTests(unittest.TestCase):
    def test_blank_helper(self):
        self.assertTrue(GameMetadataUtil.is_blank(None))
        self.assertTrue(GameMetadataUtil.is_blank(""))
        self.assertTrue(GameMetadataUtil.is_blank("[]"))
        self.assertFalse(GameMetadataUtil.is_blank("简介"))
        self.assertFalse(GameMetadataUtil.is_blank(86.0))

    def test_only_empty_fields_are_filled(self):
        game = SimpleNamespace(
            summary=None,
            original_title="",
            cover_url=None,
            banner_url="keep-banner",
            release_date=None,
            developer="已有厂商",
            publisher=None,
            genres=None,
            critic_rating=None,
            director=None,
            protagonist=None,
            franchise=None,
            story_duration=None,
            completion_duration=None,
            age_rating=None,
            official_price=None,
            screenshots="",
        )
        metadata = SimpleNamespace(
            summary="剧情简介",
            original_title="Elden Ring",
            cover_url="https://cover",
            banner_url="https://new-banner",
            release_date=None,
            developer="FromSoftware",
            publisher="Bandai",
            genres="RPG",
            critic_rating=96.0,
            director=None,
            protagonist=None,
            franchise="Elden Ring",
            story_duration="约 50 小时",
            completion_duration=None,
            age_rating="ESRB M",
            official_price="¥298",
            screenshots='["https://ss"]',
        )
        self.assertTrue(GameMetadataUtil.apply_remote_if_blank(game, metadata))
        self.assertEqual(game.summary, "剧情简介")
        self.assertEqual(game.banner_url, "keep-banner")
        self.assertEqual(game.developer, "已有厂商")
        self.assertEqual(game.publisher, "Bandai")
        self.assertEqual(game.critic_rating, 96.0)

    def test_pair_from_source_writes_the_same_name(self):
        self.assertEqual(
            GameMetadataUtil.pair_from_source("  Elden Ring  "),
            ("Elden Ring", "Elden Ring"),
        )
        self.assertEqual(GameMetadataUtil.pair_from_source(""), ("", ""))

    def test_original_on_create_copies_display_when_blank(self):
        self.assertEqual(GameMetadataUtil.original_on_create("黑神话：悟空", None), "黑神话：悟空")
        self.assertEqual(GameMetadataUtil.original_on_create("黑神话：悟空", "  "), "黑神话：悟空")
        self.assertEqual(GameMetadataUtil.original_on_create("艾尔登法环", "Elden Ring"), "Elden Ring")

    def test_drop_locked_original_fields_does_not_mutate(self):
        data = {"title": "新名", "original_title": "hack", "summary": "简介"}
        out = GameMetadataUtil.drop_locked_fields(data, "original_title")
        self.assertEqual(out, {"title": "新名", "summary": "简介"})
        self.assertEqual(data["original_title"], "hack")


class PlatformEnvelopeTests(unittest.TestCase):
    def test_account_response_includes_sync_state(self):
        out = make_board_card(
            "STEAM", "Steam Web API Key", True, True,
            {"nickname": "Nick"}, None, {"status": "idle", "progress_percent": 0},
        )
        self.assertTrue(out.ready)
        self.assertEqual(out.account["nickname"], "Nick")
        self.assertEqual(out.sync_state["status"], "idle")


if __name__ == "__main__":
    unittest.main()
