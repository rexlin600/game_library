import unittest

from app.common.enums import FilterTabEnum, PlatformEnum, SourceEnum, SyncPlatformEnum
from app.common.platforms import (
    SCRAPE_XBOX_PLATFORMS,
    XBOX_ONE_ALIAS,
    collection_platforms_for_filter,
    collection_platforms_for_sync,
    normalize_external_platform_name,
    resolve_filter_tab,
    resolve_sync_platform,
    tab_counts_from_platform_rows,
)


class PlatformCatalogTests(unittest.TestCase):
    def test_resolve_filter_tab_accepts_tab_alias_and_collection_name(self):
        self.assertEqual(resolve_filter_tab("PSN"), FilterTabEnum.PSN.value)
        self.assertEqual(resolve_filter_tab("psn"), FilterTabEnum.PSN.value)
        self.assertEqual(resolve_filter_tab("PlayStation 5"), FilterTabEnum.PSN.value)
        self.assertEqual(resolve_filter_tab("nintendo"), FilterTabEnum.SWITCH.value)
        self.assertEqual(resolve_filter_tab("PC / Steam"), FilterTabEnum.STEAM.value)
        self.assertEqual(resolve_filter_tab("NINTENDO"), FilterTabEnum.SWITCH.value)
        self.assertIsNone(resolve_filter_tab(""))
        self.assertIsNone(resolve_filter_tab("Unknown Console"))

    def test_collection_platforms_for_filter_psn(self):
        names = collection_platforms_for_filter("psn")
        self.assertIn(PlatformEnum.PS5.value, names)
        self.assertIn(PlatformEnum.PS4.value, names)
        self.assertIn("PS5", names)
        self.assertEqual(collection_platforms_for_filter(""), ())

    def test_collection_platforms_for_sync(self):
        self.assertEqual(
            collection_platforms_for_sync(SyncPlatformEnum.STEAM.value),
            (PlatformEnum.PC_STEAM.value,),
        )
        self.assertIn(PlatformEnum.SWITCH.value, collection_platforms_for_sync("nintendo"))
        self.assertIn(XBOX_ONE_ALIAS, collection_platforms_for_sync("XBOX"))

    def test_resolve_sync_platform(self):
        self.assertEqual(resolve_sync_platform("Switch"), SyncPlatformEnum.NINTENDO.value)
        self.assertEqual(resolve_sync_platform("PSN"), SyncPlatformEnum.PSN.value)
        self.assertEqual(resolve_sync_platform("PlayStation 5"), SyncPlatformEnum.PSN.value)
        self.assertEqual(resolve_sync_platform("STEAM"), SyncPlatformEnum.STEAM.value)
        self.assertIsNone(resolve_sync_platform(""))

    def test_normalize_external_platform_name(self):
        self.assertEqual(normalize_external_platform_name("PlayStation 5"), PlatformEnum.PS5.value)
        self.assertEqual(normalize_external_platform_name("Nintendo Switch 2"), PlatformEnum.SWITCH2.value)
        self.assertEqual(normalize_external_platform_name("Xbox Series X"), PlatformEnum.XBOX_SERIES.value)
        self.assertEqual(normalize_external_platform_name("Steam"), PlatformEnum.PC_STEAM.value)
        self.assertEqual(normalize_external_platform_name("Epic Games Store"), PlatformEnum.PC_EPIC.value)
        self.assertIsNone(normalize_external_platform_name(""))

    def test_scrape_xbox_platforms_exclude_360(self):
        self.assertIn(PlatformEnum.XBOX_SERIES.value, SCRAPE_XBOX_PLATFORMS)
        self.assertIn(XBOX_ONE_ALIAS, SCRAPE_XBOX_PLATFORMS)
        self.assertNotIn("Xbox 360", SCRAPE_XBOX_PLATFORMS)

    def test_source_enum_scrape_default(self):
        self.assertEqual(SourceEnum.ALL.value, "ALL")
        self.assertEqual(SourceEnum.MANUAL.value, "MANUAL")
        self.assertEqual(SourceEnum.PLAYSTATION.value, "PLAYSTATION")
        self.assertEqual(SourceEnum.PSN.value, "PSN")

    def test_tab_counts_from_platform_rows(self):
        counts = tab_counts_from_platform_rows(
            [
                (1, PlatformEnum.PS5.value),
                (1, PlatformEnum.PS4.value),
                (2, "PS5"),
                (3, PlatformEnum.PC_STEAM.value),
                (4, "Unknown Console"),
            ]
        )
        self.assertEqual(counts[FilterTabEnum.PSN.value], 2)
        self.assertEqual(counts[FilterTabEnum.STEAM.value], 1)
        self.assertNotIn(FilterTabEnum.SWITCH.value, counts)
