import unittest

from app.services.nintendo_sync_service import NintendoSyncService, _title_match_key


class NintendoPlayHistoryTests(unittest.TestCase):
    def test_parses_official_minutes_and_switch_generation(self):
        titles = NintendoSyncService._parse_play_histories([
            {
                "titleId": "0100ABCD",
                "titleName": "Example Switch 2 Game",
                "platform": "Nintendo Switch 2",
                "imageUrl": "https://example.test/cover.jpg",
                "totalPlayedMinutes": 125,
            },
            {"titleId": "", "titleName": "Invalid record", "totalPlayedMinutes": 999},
        ])

        self.assertEqual(len(titles), 1)
        self.assertEqual(titles[0]["platform"], "Nintendo Switch 2")
        self.assertEqual(titles[0]["sync_id"], "Nintendo Switch 2:0100ABCD")
        self.assertEqual(titles[0]["play_hours"], 2.1)

    def test_sync_state_contains_all_metrics(self):
        service = NintendoSyncService()
        state = service.get_sync_state()
        for key in ("status", "progress_percent", "total_games", "processed", "new_added", "updated", "unchanged", "removed", "excluded_tools"):
            self.assertIn(key, state)

    def test_get_http_clients_options_provides_fallbacks(self):
        service = NintendoSyncService()
        options = service._get_http_clients_options()
        self.assertTrue(len(options) >= 2)
        self.assertTrue(any(opt.get("trust_env") is False for opt in options))


if __name__ == "__main__":
    unittest.main()
