import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.game.guide_service import (
    GuideService,
    display_guide_title,
    fill_guide_placeholders,
    preset_guide_cover,
)
from app.services.guide.bilibili_guide_client import _parse_article, _parse_video, sign_wbi
from app.services.guide.gamersky_guide_client import parse_guide_cards as parse_gamersky_cards
from app.services.guide.guide_taxonomy import guide_relevance_score, is_relevant_guide, parse_duration, to_int
from app.api.endpoints.common import _allowed_image_url
from app.services.guide.steam_guide_client import parse_guide_cards, resolve_steam_app_id
from app.services.guide.threedm_guide_client import parse_guide_cards as parse_threedm_cards


def _candidate(**overrides):
    item = {
        "source": "BILIBILI",
        "source_id": "BV2",
        "item_type": "video",
        "suggested_item_type": "video",
        "suggested_category": "全流程",
        "category": "全流程",
        "title": "艾尔登法环 全流程攻略",
        "author": "某UP",
        "canonical_url": "https://www.bilibili.com/video/BV2",
        "cover_url": "https://i0.hdslb.com/bfs/cover.jpg",
        "duration_sec": 600,
        "play_count": 200,
        "like_count": 2000,
        "share_count": 2,
        "favorite_count": 8,
        "description": "",
    }
    item.update(overrides)
    return item


class GuideTaxonomyTests(unittest.TestCase):
    def test_to_int_parses_chinese_units(self):
        self.assertEqual(to_int("238.3万"), 2383000)
        self.assertEqual(to_int("1亿"), 100000000)

    def test_parse_duration(self):
        self.assertEqual(parse_duration("12:34"), 754)
        self.assertEqual(parse_duration(90), 90)

    def test_relevance_keeps_guide_and_drops_unbox(self):
        self.assertTrue(
            is_relevant_guide(
                "艾尔登法环 全流程攻略",
                game_title="艾尔登法环",
                original_title="Elden Ring",
            )
        )
        self.assertFalse(
            is_relevant_guide(
                "艾尔登法环 开箱评测",
                game_title="艾尔登法环",
                original_title="Elden Ring",
            )
        )
        self.assertTrue(
            is_relevant_guide(
                "艾尔登法环 全流程",
                author="老迪",
                game_title="艾尔登法环",
                extra_keywords=["老迪"],
                require_intent=False,
            )
        )
        self.assertFalse(
            is_relevant_guide(
                "艾尔登法环 全流程",
                author="其他UP",
                game_title="艾尔登法环",
                extra_keywords=["老迪"],
                require_intent=False,
            )
        )
        targeted = guide_relevance_score(
            "艾尔登法环 全流程",
            author="老迪",
            game_title="艾尔登法环",
            extra_keywords=["老迪"],
        )
        popular = guide_relevance_score(
            "艾尔登法环 全流程攻略",
            author="路人甲",
            game_title="艾尔登法环",
            extra_keywords=["老迪"],
        )
        self.assertGreater(targeted, popular)


class BilibiliClientTests(unittest.TestCase):
    def test_sign_wbi_is_stable(self):
        params = sign_wbi({"keyword": "艾尔登法环", "search_type": "video"}, "img", "sub", wts=1700000000)
        self.assertEqual(params["wts"], "1700000000")
        self.assertEqual(len(params["w_rid"]), 32)
        again = sign_wbi({"search_type": "video", "keyword": "艾尔登法环"}, "img", "sub", wts=1700000000)
        self.assertEqual(params["w_rid"], again["w_rid"])

    def test_parse_video_strips_html_and_fixes_cover(self):
        item = _parse_video(
            {
                "bvid": "BVxxxx",
                "title": "艾尔登法环<em class=\"keyword\">攻略</em>",
                "author": "某UP",
                "pic": "//i0.hdslb.com/bfs/cover.jpg",
                "play": "12.5万",
                "like": 88,
                "favorites": 12,
                "duration": "1:02",
            }
        )
        self.assertEqual(item["source_id"], "BVxxxx")
        self.assertEqual(item["title"], "艾尔登法环攻略")
        self.assertEqual(item["cover_url"], "https://i0.hdslb.com/bfs/cover.jpg")
        self.assertEqual(item["play_count"], 125000)
        self.assertEqual(item["duration_sec"], 62)

    def test_parse_article_builds_read_url(self):
        item = _parse_article({"id": 99, "title": "图文攻略", "uname": "专栏作者", "view": 10})
        self.assertEqual(item["source_id"], "cv99")
        self.assertEqual(item["canonical_url"], "https://www.bilibili.com/read/cv99")
        self.assertEqual(item["item_type"], "article")


class SteamGuideHelperTests(unittest.TestCase):
    def test_resolve_steam_app_id_from_collection(self):
        game = SimpleNamespace(
            source="IGDB",
            source_id="12",
            collections=[SimpleNamespace(platform="PC / Steam", sync_external_id="1245620")],
        )
        self.assertEqual(resolve_steam_app_id(game), "1245620")

    def test_resolve_steam_app_id_from_source(self):
        game = SimpleNamespace(source="STEAM", source_id="570", collections=[])
        self.assertEqual(resolve_steam_app_id(game), "570")

    def test_parse_guide_cards(self):
        html = """
        <a data-publishedfileid="3791117832">
          <img class="workshopItemPreviewImage" src="https://example.com/cover.jpg">
          <img class="fileRating" src="https://example.com/4-star.png?v=2" />
          <div class="workshopItemTitle">Elden Ring item locations</div>
          <span class="workshopItemAuthorName">Big G</span>
          <div class="workshopItemShortDesc">A location guide</div>
        </a>
        """
        items = parse_guide_cards(html)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source_id"], "3791117832")
        self.assertEqual(items[0]["author"], "Big G")
        self.assertEqual(items[0]["like_count"], 2000)


class SiteGuideParserTests(unittest.TestCase):
    def test_parse_gamersky_handbook_cards(self):
        html = """
        <ul class="txtlist search-handbook-list">
          <li>
            <div class="tit">
              <div class="t2"><a href="https://www.gamersky.com/handbook/202202/1461277.shtml" target="_blank">《<font>艾尔登法环</font>》全地图探索图文白金攻略</a></div>
            </div>
            <div class="con">可视化图文攻略正式上线</div>
          </li>
        </ul>
        """
        items = parse_gamersky_cards(html)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source"], "GAMERSKY")
        self.assertEqual(items[0]["source_id"], "1461277")
        self.assertIn("全地图探索", items[0]["title"])
        self.assertEqual(items[0]["author"], "游民星空")
        self.assertEqual(items[0]["category"], "白金/成就")

    def test_parse_threedm_guide_cards(self):
        html = """
        <div class="search_lis lis_news">
          <a href="https://www.3dmgame.com/gl/3976546.html" class="bt" target="_blank">《<em>艾尔登法环</em>》超有用的小知识分享</a>
          <a href="https://www.3dmgame.com/gl/3976546.html" class="img" target="_blank"><img src="https://img.3dmgame.com/uploads/a.png" /></a>
          <div class="miaoshu"><p>带异常的据点记得开宝箱</p></div>
        </div>
        """
        items = parse_threedm_cards(html)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source"], "3DM")
        self.assertEqual(items[0]["source_id"], "3976546")
        self.assertEqual(items[0]["cover_url"], "https://img.3dmgame.com/uploads/a.png")
        self.assertEqual(items[0]["author"], "3DM")


class GuidePlaceholderTests(unittest.TestCase):
    def test_preset_cover_by_source(self):
        self.assertEqual(preset_guide_cover("GAMERSKY"), "/static/img/guides/cover-gamersky.svg")
        self.assertEqual(preset_guide_cover("3DM"), "/static/img/guides/cover-3dm.svg")
        self.assertEqual(preset_guide_cover("BILIBILI"), "/static/img/guides/cover-bilibili.svg")
        self.assertEqual(preset_guide_cover("STEAM"), "/static/img/guides/cover-steam.svg")
        self.assertEqual(preset_guide_cover("MANUAL"), "/static/img/guides/cover-other.svg")

    def test_display_title_falls_back_to_source(self):
        self.assertEqual(display_guide_title("GAMERSKY", "已有标题"), "已有标题")
        self.assertEqual(display_guide_title("GAMERSKY", "  ", "全流程"), "游民 · 全流程")
        self.assertEqual(display_guide_title("3DM", "", "其他"), "3DM 攻略")

    def test_fill_placeholders_only_when_missing(self):
        item = SimpleNamespace(source="GAMERSKY", title="  ", category="白金/成就", cover_url=None, cover_local_path=None)
        self.assertTrue(fill_guide_placeholders(item))
        self.assertEqual(item.cover_local_path, "/static/img/guides/cover-gamersky.svg")
        self.assertEqual(item.title, "游民 · 白金/成就")
        kept = SimpleNamespace(
            source="GAMERSKY",
            title="原标题",
            category="全流程",
            cover_url="https://image.gamersky.com/a.jpg",
            cover_local_path=None,
        )
        self.assertFalse(fill_guide_placeholders(kept))
        self.assertEqual(kept.cover_url, "https://image.gamersky.com/a.jpg")
        self.assertIsNone(kept.cover_local_path)


class GuideCoverProxyTests(unittest.TestCase):
    def test_allows_bilibili_and_rejects_other_hosts(self):
        self.assertTrue(_allowed_image_url("https://i0.hdslb.com/bfs/archive/a.jpg"))
        self.assertTrue(_allowed_image_url("https://images.steamusercontent.com/ugc/1.jpg"))
        self.assertTrue(_allowed_image_url("https://img.3dmgame.com/uploads/images/thumbnews/2026/0115/a.png"))
        self.assertTrue(_allowed_image_url("https://image.gamersky.com/cover.jpg"))
        self.assertFalse(_allowed_image_url("https://evil.example/a.jpg"))


class SearchGuidesServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_search_merges_dedupes_and_marks_imported(self):
        game = SimpleNamespace(
            id=12,
            title="艾尔登法环",
            original_title="Elden Ring",
            source="IGDB",
            source_id="1",
            collections=[],
        )
        service = GuideService()
        service._require_game = AsyncMock(return_value=game)
        service._title_group_games = AsyncMock(return_value=[game])
        service._imported_map = AsyncMock(return_value={("BILIBILI", "BV1"): 11})
        videos = [
            _candidate(source_id="BV1", title="艾尔登法环 全流程攻略", play_count=100, canonical_url="https://www.bilibili.com/video/BV1"),
            _candidate(source_id="BV2", title="艾尔登法环 无伤攻略", play_count=300, canonical_url="https://www.bilibili.com/video/BV2"),
        ]
        with (
            patch("app.services.game.guide_service.bilibili_guide_client.search_videos", new=AsyncMock(return_value=videos)),
            patch("app.services.game.guide_service.bilibili_guide_client.search_articles", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.steam_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.gamersky_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.threedm_guide_client.search_guides", new=AsyncMock(return_value=[])),
        ):
            out = await service.search_guides(MagicMock(), 12, "艾尔登法环", "all", None)

        self.assertEqual({item.source_id for item in out.items}, {"BV1", "BV2"})
        imported = next(item for item in out.items if item.source_id == "BV1")
        self.assertTrue(imported.already_imported)
        self.assertEqual(imported.imported_id, 11)
        self.assertFalse(next(item for item in out.items if item.source_id == "BV2").already_imported)
        self.assertEqual(out.page, 1)
        self.assertEqual(out.page_size, 20)
        self.assertFalse(out.has_more)
        self.assertIsNone(out.warning)

    async def test_search_warns_when_bilibili_fails(self):
        game = SimpleNamespace(
            id=12,
            title="艾尔登法环",
            original_title="Elden Ring",
            source="IGDB",
            source_id="1",
            collections=[],
        )
        service = GuideService()
        service._require_game = AsyncMock(return_value=game)
        service._title_group_games = AsyncMock(return_value=[game])
        service._imported_map = AsyncMock(return_value={})
        with (
            patch("app.services.game.guide_service.bilibili_guide_client.search_videos", new=AsyncMock(side_effect=RuntimeError("-352"))),
            patch("app.services.game.guide_service.bilibili_guide_client.search_articles", new=AsyncMock(side_effect=RuntimeError("-352"))),
            patch("app.services.game.guide_service.gamersky_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.threedm_guide_client.search_guides", new=AsyncMock(return_value=[])),
        ):
            out = await service.search_guides(MagicMock(), 12, "艾尔登法环", "all", None)
        self.assertEqual(out.items, [])
        self.assertEqual(out.warning, "B 站暂不可用")


class TitleGroupGuideTests(unittest.IsolatedAsyncioTestCase):
    def test_dedupe_keeps_first_source_pair(self):
        first = SimpleNamespace(source="BILIBILI", source_id="BV1", id=1)
        second = SimpleNamespace(source="BILIBILI", source_id="BV1", id=2)
        other = SimpleNamespace(source="STEAM", source_id="9", id=3)
        items = GuideService._dedupe_items([first, second, other])
        self.assertEqual([item.id for item in items], [1, 3])

    def test_default_query_uses_single_keyword(self):
        game = SimpleNamespace(title="艾尔登法环", collections=[])
        videos, articles = GuideService()._build_search_queries(
            game, "艾尔登法环", [], None, True, False
        )
        self.assertEqual(videos, ["艾尔登法环 攻略"])
        self.assertEqual(articles, [])
        videos, articles = GuideService()._build_search_queries(
            game, "艾尔登法环", ["老迪"], None, True, True
        )
        self.assertEqual(videos, ["艾尔登法环 老迪"])
        self.assertEqual(articles, ["艾尔登法环 老迪"])

    async def test_list_guides_reads_title_group_items(self):
        game = SimpleNamespace(id=2, title="艾尔登法环")
        item = SimpleNamespace(
            id=9,
            item_type="video",
            category="全流程",
            source="BILIBILI",
            source_id="BV1",
            title="全流程",
            author="UP",
            canonical_url="https://www.bilibili.com/video/BV1",
            cover_url=None,
            cover_local_path=None,
            duration_sec=None,
            play_count=0,
            like_count=0,
            share_count=0,
            favorite_count=0,
            is_pinned=0,
            origin="scrape",
            fetched_at=None,
        )
        service = GuideService()
        service._require_game = AsyncMock(return_value=game)
        service._title_group_ids = AsyncMock(return_value=[1, 2])
        service._active_items = AsyncMock(return_value=[item])
        out = await service.list_guides(AsyncMock(), 2)
        self.assertEqual(out.game_id, 2)
        self.assertEqual([row.source_id for row in out.items], ["BV1"])
        self.assertEqual(out.items[0].cover_local_path, "/static/img/guides/cover-bilibili.svg")
        self.assertEqual(item.cover_local_path, "/static/img/guides/cover-bilibili.svg")
        service._active_items.assert_awaited_once()
        self.assertEqual(service._active_items.await_args.args[1], [1, 2])

    async def test_search_uses_sibling_steam_and_imported_keys(self):
        switch = SimpleNamespace(
            id=2,
            title="艾尔登法环",
            original_title="Elden Ring",
            source="IGDB",
            source_id="1",
            collections=[],
        )
        steam = SimpleNamespace(
            id=1,
            title="艾尔登法环",
            original_title="Elden Ring",
            source="STEAM",
            source_id="1245620",
            collections=[SimpleNamespace(platform="PC / Steam", sync_external_id="1245620")],
        )
        service = GuideService()
        service._require_game = AsyncMock(return_value=switch)
        service._title_group_games = AsyncMock(return_value=[steam, switch])
        service._imported_map = AsyncMock(return_value={("STEAM", "3791117832"): 88})
        steam_item = {
            "source": "STEAM",
            "source_id": "3791117832",
            "item_type": "article",
            "suggested_item_type": "article",
            "suggested_category": "地图点位",
            "category": "地图点位",
            "title": "Elden Ring item locations",
            "author": "Big G",
            "canonical_url": "https://steamcommunity.com/sharedfiles/filedetails/?id=3791117832",
            "cover_url": None,
            "play_count": 0,
            "like_count": 2000,
            "share_count": 0,
            "favorite_count": 0,
        }
        with (
            patch("app.services.game.guide_service.bilibili_guide_client.search_videos", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.bilibili_guide_client.search_articles", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.steam_guide_client.search_guides", new=AsyncMock(return_value=[steam_item])) as steam_search,
            patch("app.services.game.guide_service.gamersky_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.threedm_guide_client.search_guides", new=AsyncMock(return_value=[])),
        ):
            out = await service.search_guides(MagicMock(), 2, "艾尔登法环", "article", None)
        steam_search.assert_awaited()
        self.assertEqual(steam_search.await_args.args[0], "1245620")
        self.assertEqual(out.items[0].source_id, "3791117832")
        self.assertTrue(out.items[0].already_imported)
        self.assertEqual(out.items[0].imported_id, 88)
        service._imported_map.assert_awaited_once()
        self.assertEqual(service._imported_map.await_args.args[1], [1, 2])

    async def test_search_merges_site_articles_and_warns_partial_failure(self):
        game = SimpleNamespace(
            id=12,
            title="艾尔登法环",
            original_title="Elden Ring",
            source="IGDB",
            source_id="1",
            collections=[],
        )
        service = GuideService()
        service._require_game = AsyncMock(return_value=game)
        service._title_group_games = AsyncMock(return_value=[game])
        service._imported_map = AsyncMock(return_value={})
        site_item = {
            "source": "GAMERSKY",
            "source_id": "1461277",
            "item_type": "article",
            "suggested_item_type": "article",
            "suggested_category": "白金/成就",
            "category": "白金/成就",
            "title": "《艾尔登法环》全地图探索图文白金攻略",
            "author": "游民星空",
            "canonical_url": "https://www.gamersky.com/handbook/202202/1461277.shtml",
            "cover_url": None,
            "play_count": 0,
            "like_count": 0,
            "share_count": 0,
            "favorite_count": 0,
        }
        with (
            patch("app.services.game.guide_service.bilibili_guide_client.search_videos", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.bilibili_guide_client.search_articles", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.steam_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.gamersky_guide_client.search_guides", new=AsyncMock(return_value=[site_item])),
            patch("app.services.game.guide_service.threedm_guide_client.search_guides", new=AsyncMock(side_effect=RuntimeError("timeout"))),
        ):
            out = await service.search_guides(MagicMock(), 12, "艾尔登法环", "article", None)
        self.assertEqual(out.items[0].source, "GAMERSKY")
        self.assertEqual(out.items[0].cover_url, "/static/img/guides/cover-gamersky.svg")
        self.assertEqual(out.warning, "3DM 暂不可用")

    async def test_search_passes_extra_keyword_to_sources(self):
        game = SimpleNamespace(
            id=12,
            title="艾尔登法环",
            original_title="Elden Ring",
            source="IGDB",
            source_id="1",
            collections=[],
        )
        service = GuideService()
        service._require_game = AsyncMock(return_value=game)
        service._title_group_games = AsyncMock(return_value=[game])
        service._imported_map = AsyncMock(return_value={})
        hit = _candidate(source_id="BV9", title="艾尔登法环 全流程", author="老迪")
        with (
            patch("app.services.game.guide_service.bilibili_guide_client.search_videos", new=AsyncMock(return_value=[hit])) as bili,
            patch("app.services.game.guide_service.bilibili_guide_client.search_articles", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.steam_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.gamersky_guide_client.search_guides", new=AsyncMock(return_value=[])) as sky,
            patch("app.services.game.guide_service.threedm_guide_client.search_guides", new=AsyncMock(return_value=[])),
        ):
            out = await service.search_guides(MagicMock(), 12, "艾尔登法环 老迪", "all", None)
        bili.assert_awaited()
        self.assertEqual(bili.await_args.args[0], "艾尔登法环 老迪")
        sky.assert_awaited()
        self.assertEqual(sky.await_args.args[0], "艾尔登法环 老迪")
        self.assertEqual(out.items[0].author, "老迪")

    async def test_search_ranks_author_keyword_ahead_of_hotter_video(self):
        game = SimpleNamespace(
            id=12,
            title="艾尔登法环",
            original_title="Elden Ring",
            source="IGDB",
            source_id="1",
            collections=[],
        )
        service = GuideService()
        service._require_game = AsyncMock(return_value=game)
        service._title_group_games = AsyncMock(return_value=[game])
        service._imported_map = AsyncMock(return_value={})
        videos = [
            _candidate(source_id="BV_hot", title="艾尔登法环 全流程攻略", author="路人甲", like_count=99000),
            _candidate(source_id="BV_di", title="艾尔登法环 全流程", author="老迪", like_count=1600),
        ]
        with (
            patch("app.services.game.guide_service.bilibili_guide_client.search_videos", new=AsyncMock(return_value=videos)),
            patch("app.services.game.guide_service.bilibili_guide_client.search_articles", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.steam_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.gamersky_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.threedm_guide_client.search_guides", new=AsyncMock(return_value=[])),
        ):
            out = await service.search_guides(MagicMock(), 12, "艾尔登法环 老迪", "all", None)
        self.assertEqual([item.source_id for item in out.items], ["BV_di"])

    async def test_search_keeps_selected_category_first(self):
        game = SimpleNamespace(
            id=12,
            title="艾尔登法环",
            original_title="Elden Ring",
            source="IGDB",
            source_id="1",
            collections=[],
        )
        service = GuideService()
        service._require_game = AsyncMock(return_value=game)
        service._title_group_games = AsyncMock(return_value=[game])
        service._imported_map = AsyncMock(return_value={})
        videos = [
            _candidate(
                source_id="BV_flow",
                title="艾尔登法环 全流程攻略",
                suggested_category="全流程",
                category="全流程",
                like_count=88000,
            ),
            _candidate(
                source_id="BV_boss",
                title="艾尔登法环 碎星玛丽尼亚无伤",
                suggested_category="无伤",
                category="无伤",
                like_count=1800,
            ),
        ]
        with (
            patch("app.services.game.guide_service.bilibili_guide_client.search_videos", new=AsyncMock(return_value=videos)),
            patch("app.services.game.guide_service.bilibili_guide_client.search_articles", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.steam_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.gamersky_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.threedm_guide_client.search_guides", new=AsyncMock(return_value=[])),
        ):
            out = await service.search_guides(MagicMock(), 12, "艾尔登法环", "all", "无伤")
        self.assertEqual([item.source_id for item in out.items], ["BV_boss"])

    async def test_video_search_only_queries_bilibili(self):
        game = SimpleNamespace(
            id=12,
            title="艾尔登法环",
            original_title="Elden Ring",
            source="STEAM",
            source_id="1245620",
            collections=[SimpleNamespace(platform="PC / Steam", sync_external_id="1245620")],
        )
        service = GuideService()
        service._require_game = AsyncMock(return_value=game)
        service._title_group_games = AsyncMock(return_value=[game])
        service._imported_map = AsyncMock(return_value={})
        with (
            patch("app.services.game.guide_service.bilibili_guide_client.search_videos", new=AsyncMock(return_value=[_candidate()])) as videos,
            patch("app.services.game.guide_service.bilibili_guide_client.search_articles", new=AsyncMock(return_value=[])) as articles,
            patch("app.services.game.guide_service.steam_guide_client.search_guides", new=AsyncMock(return_value=[])) as steam,
            patch("app.services.game.guide_service.gamersky_guide_client.search_guides", new=AsyncMock(return_value=[])) as sky,
            patch("app.services.game.guide_service.threedm_guide_client.search_guides", new=AsyncMock(return_value=[])) as threedm,
        ):
            await service.search_guides(MagicMock(), 12, "艾尔登法环", "video", None)
        videos.assert_awaited()
        self.assertEqual(videos.await_args.kwargs.get("page"), 1)
        self.assertEqual(videos.await_args.kwargs.get("page_size"), 20)
        articles.assert_not_awaited()
        steam.assert_not_awaited()
        sky.assert_not_awaited()
        threedm.assert_not_awaited()

    async def test_article_search_queries_text_sites(self):
        game = SimpleNamespace(
            id=12,
            title="艾尔登法环",
            original_title="Elden Ring",
            source="IGDB",
            source_id="1",
            collections=[],
        )
        service = GuideService()
        service._require_game = AsyncMock(return_value=game)
        service._title_group_games = AsyncMock(return_value=[game])
        service._imported_map = AsyncMock(return_value={})
        with (
            patch("app.services.game.guide_service.bilibili_guide_client.search_videos", new=AsyncMock(return_value=[])) as videos,
            patch("app.services.game.guide_service.bilibili_guide_client.search_articles", new=AsyncMock(return_value=[])) as articles,
            patch("app.services.game.guide_service.steam_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.gamersky_guide_client.search_guides", new=AsyncMock(return_value=[])) as sky,
            patch("app.services.game.guide_service.threedm_guide_client.search_guides", new=AsyncMock(return_value=[])) as threedm,
        ):
            await service.search_guides(MagicMock(), 12, "艾尔登法环", "article", None)
        videos.assert_not_awaited()
        articles.assert_awaited()
        sky.assert_awaited()
        threedm.assert_awaited()
        self.assertEqual(sky.await_args.kwargs.get("page"), 1)
        self.assertEqual(threedm.await_args.kwargs.get("page"), 1)

    async def test_search_keeps_low_like_keyword_hits_and_pages(self):
        game = SimpleNamespace(
            id=12,
            title="艾尔登法环",
            original_title="Elden Ring",
            source="IGDB",
            source_id="1",
            collections=[],
        )
        service = GuideService()
        service._require_game = AsyncMock(return_value=game)
        service._title_group_games = AsyncMock(return_value=[game])
        service._imported_map = AsyncMock(return_value={})
        videos = [
            _candidate(source_id=f"BV{i}", title=f"艾尔登法环 全流程攻略 {i}", like_count=10 + i)
            for i in range(25)
        ]
        with (
            patch("app.services.game.guide_service.bilibili_guide_client.search_videos", new=AsyncMock(return_value=videos)) as bili,
            patch("app.services.game.guide_service.bilibili_guide_client.search_articles", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.steam_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.gamersky_guide_client.search_guides", new=AsyncMock(return_value=[])),
            patch("app.services.game.guide_service.threedm_guide_client.search_guides", new=AsyncMock(return_value=[])),
        ):
            first = await service.search_guides(MagicMock(), 12, "艾尔登法环", "video", None, None, 1, 20)
            second = await service.search_guides(MagicMock(), 12, "艾尔登法环", "video", None, None, 2, 20)
        self.assertEqual(len(first.items), 20)
        self.assertTrue(first.has_more)
        self.assertNotEqual(first.items[0].source_id, "BV24")
        self.assertEqual(first.items[0].like_count, 10)
        self.assertEqual(second.page, 2)
        self.assertEqual(bili.await_args.kwargs.get("page"), 2)
        self.assertEqual(bili.await_args.kwargs.get("page_size"), 20)

    def test_rank_candidates_puts_author_keyword_first(self):
        ranked = GuideService._rank_candidates(
            [
                _candidate(source_id="BV_hot", title="艾尔登法环 全流程攻略", author="路人甲", like_count=99000),
                _candidate(source_id="BV_di", title="艾尔登法环 全流程", author="老迪", like_count=1600),
            ],
            game_title="艾尔登法环",
            original_title="Elden Ring",
            keyword="艾尔登法环",
            extras=["老迪"],
            category=None,
        )
        self.assertEqual([item["source_id"] for item in ranked], ["BV_di", "BV_hot"])

    def test_rank_candidates_puts_selected_category_first(self):
        ranked = GuideService._rank_candidates(
            [
                _candidate(
                    source_id="BV_flow",
                    title="艾尔登法环 全流程攻略",
                    suggested_category="全流程",
                    category="全流程",
                    like_count=88000,
                ),
                _candidate(
                    source_id="BV_boss",
                    title="艾尔登法环 碎星玛丽尼亚无伤",
                    suggested_category="无伤",
                    category="无伤",
                    like_count=1800,
                ),
            ],
            game_title="艾尔登法环",
            original_title="Elden Ring",
            keyword="艾尔登法环",
            extras=[],
            category="无伤",
        )
        self.assertEqual([item["source_id"] for item in ranked], ["BV_boss", "BV_flow"])

    def test_parse_search_query_splits_extra_keywords(self):
        game = SimpleNamespace(title="艾尔登法环", original_title="Elden Ring")
        self.assertEqual(GuideService._parse_search_query("艾尔登法环 老迪", game), ("艾尔登法环", ["老迪"]))
        self.assertEqual(GuideService._parse_search_query("老迪", game), ("艾尔登法环", ["老迪"]))
        self.assertEqual(GuideService._parse_search_query("艾尔登法环", game), ("艾尔登法环", []))
        self.assertEqual(GuideService._parse_search_query("Elden Ring boss", game), ("艾尔登法环", ["boss"]))
