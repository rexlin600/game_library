import asyncio
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from app.services.sync.psn_sync_service import PSNSyncService
from app.services.sync.reconciliation import merge_duplicate_sync_collections
from app.utils.text_util import TextUtil


class NormalizeTitleKeyTests(unittest.TestCase):
    def test_collapses_trademark_case_and_whitespace(self):
        self.assertEqual(
            TextUtil.normalize_title_key("Ghost of Tsushima™ DIRECTOR'S  Cut® "),
            TextUtil.normalize_title_key("ghost of tsushima director's cut"),
        )

    def test_keeps_edition_suffix_as_distinct_key(self):
        self.assertNotEqual(
            TextUtil.normalize_title_key("对马岛之魂"),
            TextUtil.normalize_title_key("对马岛之魂 导演剪辑版"),
        )

    def test_blank_value_maps_to_empty_key(self):
        self.assertEqual(TextUtil.normalize_title_key(None), "")
        self.assertEqual(TextUtil.normalize_title_key("   "), "")


class PsnMergeDuplicateTitlesTests(unittest.TestCase):
    def setUp(self):
        self.merge = PSNSyncService._merge_duplicate_titles

    def test_merges_store_and_plus_entries_of_same_game(self):
        store = {
            "title_id": "PPSA03210_00", "name": "对马岛之魂", "category": "ps5_native_game",
            "platform": "PlayStation 5", "image_url": "store.png", "official_price": None,
            "play_hours": 22.4, "is_ps_plus": False, "first_played": "2020-07-18T10:00:00Z",
            "last_played": "2024-01-01T10:00:00Z",
        }
        plus = {
            "title_id": "PPSA05033_00", "name": "对马岛之魂", "category": "ps5_native_game",
            "platform": "PlayStation 5", "image_url": "", "official_price": "¥0",
            "play_hours": 29.7, "is_ps_plus": True, "first_played": "2021-08-01T10:00:00Z",
            "last_played": "2025-06-01T10:00:00Z",
        }
        merged = self.merge([store, plus])
        self.assertEqual(len(merged), 1)
        row = merged[0]
        self.assertEqual(row["title_id"], "PPSA03210_00")  # 商店 SKU 保留为长期身份
        self.assertFalse(row["is_ps_plus"])                # 拥有商店版本则不算会员库游戏
        self.assertEqual(row["play_hours"], 52.1)          # 时长跨 SKU 累加
        self.assertEqual(row["image_url"], "store.png")
        self.assertEqual(row["official_price"], "¥0")
        self.assertEqual(row["first_played"], "2020-07-18T10:00:00Z")
        self.assertEqual(row["last_played"], "2025-06-01T10:00:00Z")

    def test_all_plus_group_keeps_plus_channel(self):
        plus_a = {"title_id": "A", "name": "Game", "platform": "PlayStation 5",
                  "play_hours": 1.0, "is_ps_plus": True}
        plus_b = {"title_id": "B", "name": "Game", "platform": "PlayStation 5",
                  "play_hours": 2.0, "is_ps_plus": True}
        merged = self.merge([plus_a, plus_b])
        self.assertEqual(len(merged), 1)
        self.assertTrue(merged[0]["is_ps_plus"])
        self.assertEqual(merged[0]["play_hours"], 3.0)

    def test_keeps_cross_platform_entries_separate(self):
        ps4 = {"title_id": "CUSA1", "name": "对马岛之魂", "platform": "PlayStation 4",
               "play_hours": 5.0, "is_ps_plus": False}
        ps5 = {"title_id": "PPSA1", "name": "对马岛之魂", "platform": "PlayStation 5",
               "play_hours": 5.0, "is_ps_plus": False}
        merged = self.merge([ps4, ps5])
        self.assertEqual(len(merged), 2)

    def test_keeps_different_games_untouched(self):
        base = {"title_id": "X1", "name": "小小梦魇", "platform": "PlayStation 5",
                "play_hours": 4.0, "is_ps_plus": False}
        sequel = {"title_id": "X2", "name": "小小梦魇2", "platform": "PlayStation 5",
                  "play_hours": 6.0, "is_ps_plus": False}
        merged = self.merge([base, sequel])
        self.assertEqual(len(merged), 2)


def _collection(col_id, game_repo_id, *, platform="PlayStation 5", external_id="X",
                media_type="数字版", play_hours=0.0, reference_price=0.0, notes="",
                created_at=None, is_deleted=0):
    return SimpleNamespace(
        id=col_id, game_repo_id=game_repo_id, platform=platform, sync_external_id=external_id,
        media_type=media_type, play_hours=play_hours, reference_price=reference_price,
        notes=notes, created_at=created_at or datetime(2026, 1, 1), is_deleted=is_deleted,
    )


def _game(game_id, title, *, is_deleted=0):
    return SimpleNamespace(id=game_id, title=title, is_deleted=is_deleted)


class _FakeResult:
    def __init__(self, items):
        self._items = items

    def scalars(self):
        return self

    def all(self):
        return self._items


def _fake_db(results):
    db = MagicMock()
    db.execute = AsyncMock(side_effect=[_FakeResult(items) for items in results])
    db.flush = AsyncMock()
    return db


class MergeDuplicateSyncCollectionsTests(unittest.TestCase):
    def _run(self, coro):
        return asyncio.run(coro)

    def test_merges_duplicates_keeps_earliest_and_sums_hours(self):
        store_col = _collection(184, 11, external_id="PPSA03210_00", play_hours=22.4,
                                notes="商店版", created_at=datetime(2026, 8, 27, 10, 1, 44))
        plus_col = _collection(237, 22, external_id="PPSA05033_00", play_hours=29.7,
                               reference_price=99.0, notes="会员库版",
                               created_at=datetime(2026, 8, 27, 10, 2, 20))
        store_game = _game(11, "对马岛之魂")
        plus_game = _game(22, "对马岛之魂")
        db = _fake_db([[store_col, plus_col], [store_game, plus_game], []])

        removed = self._run(merge_duplicate_sync_collections(db))

        self.assertEqual(removed, 1)
        self.assertEqual(store_col.is_deleted, 0)
        self.assertEqual(store_col.play_hours, 52.1)   # 两个 SKU 的时长合并
        self.assertEqual(store_col.notes, "商店版")     # 已有备注不被覆盖
        self.assertEqual(plus_col.is_deleted, 1)
        self.assertEqual(store_game.is_deleted, 0)      # 保留条的主档不动
        self.assertEqual(plus_game.is_deleted, 1)       # 失去引用的重复主档一并删除
        self.assertEqual(db.execute.await_count, 3)

    def test_reference_price_and_notes_fill_only_blanks(self):
        keeper = _collection(1, 11, play_hours=0.0, reference_price=0.0, notes="",
                             created_at=datetime(2026, 1, 1))
        dropped = _collection(2, 22, play_hours=5.0, reference_price=59.0, notes="会员库",
                              created_at=datetime(2026, 2, 1))
        db = _fake_db([[keeper, dropped], [_game(11, "同名游戏"), _game(22, "同名游戏")], []])

        removed = self._run(merge_duplicate_sync_collections(db))

        self.assertEqual(removed, 1)
        self.assertEqual(keeper.reference_price, 59.0)
        self.assertEqual(keeper.notes, "会员库")

    def test_manual_and_physical_and_manual_game_rows_untouched(self):
        digital_a = _collection(1, 11, external_id="A", created_at=datetime(2026, 1, 1))
        disc = _collection(2, 22, external_id="B", media_type="实体光盘",
                           created_at=datetime(2026, 2, 1))
        db = _fake_db([[digital_a, disc], [_game(11, "对马岛之魂"), _game(22, "对马岛之魂")], []])

        removed = self._run(merge_duplicate_sync_collections(db))

        # 实体同步记录不参与合并，数字版只剩一条时无事可做
        self.assertEqual(removed, 0)
        self.assertEqual(digital_a.is_deleted, 0)
        self.assertEqual(disc.is_deleted, 0)

    def test_skips_collections_of_already_deleted_games(self):
        col_a = _collection(1, 11, external_id="A", created_at=datetime(2026, 1, 1))
        col_b = _collection(2, 22, external_id="B", created_at=datetime(2026, 2, 1))
        db = _fake_db([[col_a, col_b], [_game(11, "同名"), _game(22, "同名", is_deleted=1)], []])

        removed = self._run(merge_duplicate_sync_collections(db))
        self.assertEqual(removed, 0)
        self.assertEqual(col_a.is_deleted, 0)
        self.assertEqual(col_b.is_deleted, 0)

    def test_keeps_orphan_game_when_other_collections_reference_it(self):
        keeper = _collection(1, 11, external_id="A", created_at=datetime(2026, 1, 1))
        dropped = _collection(2, 22, external_id="B", created_at=datetime(2026, 2, 1))
        # 第三个结果模拟“主档 22 仍被其他有效藏品引用”的查询返回
        db = _fake_db([[keeper, dropped], [_game(11, "同名"), _game(22, "同名")], [22]])

        removed = self._run(merge_duplicate_sync_collections(db))

        self.assertEqual(removed, 1)
        self.assertEqual(dropped.is_deleted, 1)
        self.assertEqual(db.execute.await_count, 3)

    def test_empty_scope_returns_zero_without_db_calls(self):
        db = _fake_db([])
        removed = self._run(merge_duplicate_sync_collections(db, platforms=()))
        self.assertEqual(removed, 0)
        db.execute.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
