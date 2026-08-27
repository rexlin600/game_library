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

    def test_manual_title_key_ignores_spacing_and_trademark_noise(self):
        self.assertEqual(
            _title_match_key("Super Mario Bros.™ Wonder"),
            _title_match_key("super mario bros wonder"),
        )


if __name__ == "__main__":
    unittest.main()
