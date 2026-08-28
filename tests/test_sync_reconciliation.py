import unittest
from types import SimpleNamespace

from app.utils.sync.reconciliation_util import SyncReconciliationUtil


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
        indexed = SyncReconciliationUtil.index_sync_collections([cartridge, disc, digital])
        self.assertIs(
            indexed[("Nintendo Switch", "Nintendo Switch:010015100b514000")],
            cartridge,
        )
        self.assertIs(indexed[("PlayStation 5", "PPSA12345")], disc)
        self.assertIs(indexed[("PC / Steam", "1245620")], digital)

    def test_skips_rows_without_sync_identity(self):
        indexed = SyncReconciliationUtil.index_sync_collections([
            SimpleNamespace(platform="PC / Steam", sync_external_id=None, media_type="实体光盘"),
            SimpleNamespace(platform="", sync_external_id="1245620", media_type="数字版"),
        ])
        self.assertEqual(indexed, {})


class PhysicalSyncGuardTests(unittest.TestCase):
    def test_recognizes_disc_cartridge_and_collector_editions(self):
        self.assertTrue(SyncReconciliationUtil.is_physical_media_type("实体光盘"))
        self.assertTrue(SyncReconciliationUtil.is_physical_media_type("实体卡带"))
        self.assertTrue(SyncReconciliationUtil.is_physical_media_type("典藏限定"))
        self.assertFalse(SyncReconciliationUtil.is_physical_media_type("数字版"))
        self.assertFalse(SyncReconciliationUtil.is_physical_media_type(""))

    def test_physical_sync_updates_only_price_and_hours(self):
        disc = SimpleNamespace(
            media_type="实体光盘",
            reference_price=0.0,
            play_hours=1.0,
            status="completed",
            region="港区",
            notes="手工备注",
            purchase_platform="拼多多",
        )
        changed = SyncReconciliationUtil.apply_sync_live_fields(
            disc,
            play_hours=12.5,
            reference_price=298.0,
            digital_status="playing",
        )
        self.assertTrue(changed)
        self.assertEqual(disc.reference_price, 298.0)
        self.assertEqual(disc.play_hours, 12.5)
        self.assertEqual(disc.status, "completed")
        self.assertEqual(disc.region, "港区")
        self.assertEqual(disc.notes, "手工备注")
        self.assertEqual(disc.purchase_platform, "拼多多")

    def test_physical_sync_does_not_decrease_hours_or_touch_status(self):
        cartridge = SimpleNamespace(
            media_type="实体卡带",
            reference_price=199.0,
            play_hours=30.0,
            status="abandoned",
        )
        changed = SyncReconciliationUtil.apply_sync_live_fields(
            cartridge,
            play_hours=4.0,
            digital_status="playing",
        )
        self.assertFalse(changed)
        self.assertEqual(cartridge.play_hours, 30.0)
        self.assertEqual(cartridge.reference_price, 199.0)
        self.assertEqual(cartridge.status, "abandoned")

    def test_digital_sync_may_update_status_when_hours_increase(self):
        digital = SimpleNamespace(
            media_type="数字版",
            reference_price=0.0,
            play_hours=0.0,
            status="unplayed",
        )
        SyncReconciliationUtil.apply_sync_live_fields(digital, play_hours=3.0, reference_price=58.0)
        self.assertEqual(digital.play_hours, 3.0)
        self.assertEqual(digital.reference_price, 58.0)
        self.assertEqual(digital.status, "playing")

    def test_does_not_revive_deleted_physical_collection(self):
        disc = SimpleNamespace(
            media_type="实体光盘",
            is_deleted=1,
            game_repo_id=11,
        )
        self.assertFalse(SyncReconciliationUtil.revive_deleted_sync_collection(disc, 99))
        self.assertEqual(disc.is_deleted, 1)
        self.assertEqual(disc.game_repo_id, 11)

    def test_revives_deleted_digital_collection(self):
        digital = SimpleNamespace(
            media_type="数字版",
            is_deleted=1,
            game_repo_id=11,
        )
        self.assertTrue(SyncReconciliationUtil.revive_deleted_sync_collection(digital, 99))
        self.assertEqual(digital.is_deleted, 0)
        self.assertEqual(digital.game_repo_id, 99)


if __name__ == "__main__":
    unittest.main()
