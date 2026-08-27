import unittest
from types import SimpleNamespace

from app.services.sync_reconciliation import index_sync_collections


class IndexSyncCollectionsTests(unittest.TestCase):
    def test_indexes_physical_and_digital_by_platform_and_external_id(self):
        cartridge = SimpleNamespace(
            platform="Nintendo Switch",
            sync_external_id="Nintendo Switch:010015100b514000",
            media_type="实体卡带",
        )
        disc = SimpleNamespace(
            platform="PlayStation 5",
            sync_external_id="PPSA12345",
            media_type="实体光盘",
        )
        digital = SimpleNamespace(
            platform="PC / Steam",
            sync_external_id="1245620",
            media_type="数字版",
        )
        indexed = index_sync_collections([cartridge, disc, digital])
        self.assertIs(
            indexed[("Nintendo Switch", "Nintendo Switch:010015100b514000")],
            cartridge,
        )
        self.assertIs(indexed[("PlayStation 5", "PPSA12345")], disc)
        self.assertIs(indexed[("PC / Steam", "1245620")], digital)

    def test_skips_rows_without_sync_identity(self):
        indexed = index_sync_collections([
            SimpleNamespace(platform="PC / Steam", sync_external_id=None, media_type="实体光盘"),
            SimpleNamespace(platform="", sync_external_id="1245620", media_type="数字版"),
        ])
        self.assertEqual(indexed, {})


if __name__ == "__main__":
    unittest.main()
