import re
import json
import asyncio
import httpx
from datetime import datetime, date
from typing import List, Dict, Optional, Any, Tuple
from sqlalchemy import select, or_

from app.models.game import GameRepo, GameUserRepo
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.common.consts import DEFAULT_CURRENCY, DEFAULT_REGION, play_status_from_hours
from app.common.enums import (
    EntryTypeEnum,
    MediaTypeEnum,
    PlatformEnum,
    PurchaseChannelEnum,
    SourceEnum,
    SyncPlatformEnum,
)
from app.common.platforms import collection_platforms_for_sync
from app.services.scrape.game_scraper import game_scraper_service
from app.services.common.image_service import image_service
from app.services.game.price_service import (
    official_price_text_from_payload,
    sync_reference_price,
    is_missing_official_price,
    usable_official_price,
)
from app.services.scrape.store_price_service import resolve_official_store_price
from app.utils.game.metadata_util import GameMetadataUtil
from app.services.sync.reconciliation import merge_duplicate_sync_collections, remove_stale_synced_digital_collections
from app.utils.sync.reconciliation_util import SyncReconciliationUtil
from app.core.sync_logging import log_sync_failure
from app.utils.sync.psn_profile_util import PsnProfileUtil
from app.services.sync.session_store import sync_session_store
from app.utils.text_util import TextUtil

AUTH_RETRY_HINT = "请在弹窗重新授权。"


class PSNSyncService:
    """PlayStation Network (PSN) 官方游戏库增量对账服务。"""

    def __init__(self):
        self._sync_task: Optional[asyncio.Task] = None
        self._sync_state = {
            "status": "idle",             # idle, running, completed, failed, cancelled
            "progress_percent": 0.0,
            "total_games": 0,
            "processed": 0,
            "new_added": 0,
            "updated": 0,
            "unchanged": 0,
            "removed": 0,
            "current_title": "",
            "error_msg": "",
            "started_at": None,
            "finished_at": None
        }

    def _psn_entry(self) -> Optional[dict]:
        return sync_session_store.get("PSN")

    def get_active_npsso(self) -> Optional[str]:
        creds = ((self._psn_entry() or {}).get("credentials") or {})
        value = str(creds.get("npsso") or "").strip()
        return value or None

    def get_cached_profile(self) -> Optional[dict]:
        profile = (self._psn_entry() or {}).get("profile")
        if not isinstance(profile, dict):
            return None
        if "unsplash" in str(profile.get("avatar_url", "")):
            cleaned = dict(profile)
            cleaned["avatar_url"] = ""
            return cleaned
        return profile

    def set_active_session(self, npsso: str, profile: Optional[dict] = None):
        existing = self.get_cached_profile() or {}
        merged = dict(existing)
        if profile:
            merged.update(profile)
        if "unsplash" in str(merged.get("avatar_url", "")):
            merged["avatar_url"] = ""
        sync_session_store.upsert("PSN", {"npsso": (npsso or "").strip()}, merged)

    def disconnect(self):
        sync_session_store.clear("PSN")

    def get_sync_state(self) -> dict:
        return self._sync_state.copy()

    def cancel_sync(self):
        if self._sync_task and not self._sync_task.done():
            self._sync_task.cancel()
            self._sync_state["status"] = "cancelled"
            self._sync_state["finished_at"] = datetime.now().isoformat()
            self._sync_state["current_title"] = "用户已取消同步任务"

    def _get_http_clients_options(self) -> List[dict]:
        options = [{"trust_env": True}]
        if settings.effective_proxy_url:
            options.append({"proxy": settings.effective_proxy_url})
        options.append({"trust_env": False})
        return options

    async def exchange_npsso_for_token(self, npsso: str) -> Tuple[Optional[str], Optional[dict], Optional[str]]:
        """使用 64位 NPSSO 换取 PSN OAuth Access Token 及玩家个人信息"""
        npsso = (npsso or "").strip()
        if not npsso:
            return None, None, f"未提供有效的 NPSSO 凭证。{AUTH_RETRY_HINT}"

        # 第一步：获取 Code (最新 Sony authz/v3/oauth 授权端点)
        code_url = "https://ca.account.sony.com/api/authz/v3/oauth/authorize"
        params = {
            "access_type": "offline",
            "client_id": "09515159-7237-4370-9b40-3806e67c0891",
            "redirect_uri": "com.scee.psxandroid.scecompcall://redirect",
            "response_type": "code",
            "scope": "psn:mobile.v2.core psn:clientapp"
        }
        headers = {
            "Cookie": f"npsso={npsso}",
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15"
        }

        auth_code = None
        for opt in self._get_http_clients_options():
            try:
                async with httpx.AsyncClient(timeout=10.0, follow_redirects=False, **opt) as client:
                    res = await client.get(code_url, params=params, headers=headers)
                    if res.status_code in [302, 303, 307]:
                        loc = res.headers.get("location", "")
                        if "code=" in loc:
                            auth_code = loc.split("code=")[1].split("&")[0]
                            break
            except Exception:
                continue

        if not auth_code:
            return None, None, "未能使用 NPSSO 成功换取授权 Code。请检查 NPSSO 是否有效（可通过重新登录索尼官网获取最新 ssocookie）。"

        # 第二步：使用 Code 换取 Access Token
        token_url = "https://ca.account.sony.com/api/authz/v3/oauth/token"
        token_data = {
            "code": auth_code,
            "redirect_uri": "com.scee.psxandroid.scecompcall://redirect",
            "grant_type": "authorization_code",
            "token_format": "jwt"
        }
        token_headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": "Basic MDk1MTUxNTktNzIzNy00MzcwLTliNDAtMzgwNmU2N2MwODkxOnVjUGprYTV0bnRCMktxc1A=",
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15"
        }

        access_token = None
        id_token = None
        for opt in self._get_http_clients_options():
            try:
                async with httpx.AsyncClient(timeout=10.0, **opt) as client:
                    res = await client.post(token_url, data=token_data, headers=token_headers)
                    if res.status_code == 200:
                        payload = res.json()
                        access_token = payload.get("access_token")
                        id_token = payload.get("id_token")
                        if access_token:
                            break
            except Exception:
                continue

        if not access_token:
            return None, None, "未能成功获取 PSN 访问令牌。"

        # 第三步：从 ID Token JWT 解码玩家档案
        profile_info = self._parse_id_token(id_token)
        try:
            remote_profile = await self.fetch_psn_profile(access_token, profile_info.get("account_id"))
            if remote_profile.get("online_id") and remote_profile["online_id"] != "PlayStation Player":
                profile_info["online_id"] = remote_profile["online_id"]
            if remote_profile.get("avatar_url"):
                profile_info["avatar_url"] = remote_profile["avatar_url"]
            if remote_profile.get("trophies"):
                profile_info["trophies"] = remote_profile["trophies"]
            if remote_profile.get("trophy_level"):
                profile_info["trophy_level"] = remote_profile["trophy_level"]
                profile_info["trophy_level_progress"] = remote_profile.get("trophy_level_progress") or "0%"
            if remote_profile.get("country"):
                profile_info["country"] = remote_profile["country"]
            if remote_profile.get("about_me"):
                profile_info["about_me"] = remote_profile["about_me"]
            profile_info["_profile_enriched"] = True
        except Exception:
            pass

        return access_token, profile_info, None

    async def fetch_psn_profile(self, access_token: str, account_id: Optional[str] = None) -> dict:
        """获取 PSN 玩家真实个人主页信息、官方头像与奖杯详情"""
        profile = {"online_id": "PlayStation Player", "avatar_url": ""}
        if not access_token:
            return profile

        target_acc_id = (account_id or "me").strip()
        headers = {
            "Authorization": f"Bearer {access_token}",
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15"
        }

        # 1. 通过 users/{account_id}/profiles 或 /me/profiles 获取头像、地区与简介
        urls = []
        if target_acc_id and target_acc_id != "me":
            urls.append(f"https://m.np.playstation.com/api/userProfile/v1/internal/users/{target_acc_id}/profiles")
        urls.append("https://m.np.playstation.com/api/userProfile/v1/internal/users/me/profiles")
        for url in urls:
            fetched = False
            for opt in self._get_http_clients_options():
                try:
                    async with httpx.AsyncClient(timeout=8.0, **opt) as client:
                        res = await client.get(url, headers=headers)
                        if res.status_code != 200:
                            continue
                        data = res.json()
                        if not isinstance(data, dict):
                            continue
                        profile["online_id"] = data.get("onlineId") or profile["online_id"]

                        avatars = data.get("avatars") or []
                        if isinstance(avatars, list) and avatars:
                            for av in avatars:
                                if isinstance(av, dict) and av.get("url"):
                                    profile["avatar_url"] = av["url"]
                                    if av.get("size") in ["xl", "l"]:
                                        break

                        if not profile["avatar_url"]:
                            pics = (data.get("personalDetail") or {}).get("profilePictures") or []
                            if isinstance(pics, list) and pics:
                                for pic in pics:
                                    if isinstance(pic, dict) and pic.get("url"):
                                        profile["avatar_url"] = pic["url"]
                                        if pic.get("size") in ["xl", "l"]:
                                            break

                        country = PsnProfileUtil.extract_country_code(data)
                        if country:
                            profile["country"] = country
                        about = PsnProfileUtil.extract_about_me(data)
                        if about:
                            profile["about_me"] = about
                        fetched = True
                        break
                except Exception:
                    continue
            if fetched:
                break

        # 2. 拉取真实奖杯统计 (trophySummary)
        try:
            trophy_url = "https://m.np.playstation.com/api/trophy/v1/users/me/trophySummary"
            for opt in self._get_http_clients_options():
                try:
                    async with httpx.AsyncClient(timeout=8.0, **opt) as client:
                        t_res = await client.get(trophy_url, headers=headers)
                        if t_res.status_code == 200:
                            t_data = t_res.json()
                            profile["trophy_level"] = t_data.get("trophyLevel") or 0
                            profile["trophy_level_progress"] = f"{t_data.get('progress') or 0}%"
                            earned = t_data.get("earnedTrophies") or {}
                            profile["trophies"] = {
                                "platinum": earned.get("platinum", 0),
                                "gold": earned.get("gold", 0),
                                "silver": earned.get("silver", 0),
                                "bronze": earned.get("bronze", 0)
                            }
                            if not profile.get("account_id") and t_data.get("accountId"):
                                profile["account_id"] = str(t_data["accountId"])
                            break
                except Exception:
                    continue
        except Exception:
            pass

        return profile

    async def get_or_fetch_profile_and_count(self, npsso: Optional[str] = None) -> Tuple[Optional[dict], int]:
        """返回 Store 中缓存的玩家档案与游戏总数，不打远程。"""
        profile = self.get_cached_profile()
        if not profile:
            return None, 0
        return profile, int(profile.get("total_games_count") or 0)

    def _parse_id_token(self, id_token: Optional[str]) -> dict:
        online_id = "PlayStation Player"
        account_id = "me"
        avatar_url = ""
        country = ""
        if id_token and "." in id_token:
            try:
                import base64
                part = id_token.split(".")[1]
                part += "=" * (-len(part) % 4)
                data = json.loads(base64.urlsafe_b64decode(part))
                online_id = data.get("online_id", online_id)
                account_id = data.get("sub", account_id)
                country = PsnProfileUtil.extract_country_code(data)
            except Exception:
                pass
        profile = {"online_id": online_id, "account_id": account_id, "avatar_url": avatar_url}
        if country:
            profile["country"] = country
        return profile

    def _parse_iso_duration(self, dur_str: str) -> float:
        """解析 ISO 8601 时长 (如 PT42H15M -> 42.3 小时)"""
        if not dur_str:
            return 0.0
        dur_str = dur_str.strip().upper()
        hours = 0.0
        h_match = re.search(r'(\d+)H', dur_str)
        if h_match:
            hours += float(h_match.group(1))
        m_match = re.search(r'(\d+)M', dur_str)
        if m_match:
            hours += float(m_match.group(1)) / 60.0
        s_match = re.search(r'(\d+)S', dur_str)
        if s_match:
            hours += float(s_match.group(1)) / 3600.0
        return round(hours, 1)

    @staticmethod
    def _merge_duplicate_titles(parsed_list: List[dict]) -> List[dict]:
        """把同平台同名的多条 PSN 记录合并成一条。

        PSN 会按权益分别下发同一款游戏：商店购买的 SKU 一条、PS+ 会员库
        权益再一条，两者名称一致但 titleId 不同。按 titleId 对账会入库成
        两张重复卡片，必须在拉取层按（平台 + 规范标题）归并：
        - 身份保留非 PS+ 的商店 SKU（拥有关系比订阅权益更稳定）；
        - 游玩时长累加（时长分散记录在各 SKU 上）；
        - 仅当全部条目都是 PS+ 时才标记 PS+ 渠道。
        """
        if len(parsed_list) < 2:
            return parsed_list

        grouped: Dict[Tuple[str, str], List[dict]] = {}
        ordered_keys: List[Tuple[str, str]] = []
        for item in parsed_list:
            key = (
                (item.get("platform") or "").strip(),
                TextUtil.normalize_title_key(item.get("name") or ""),
            )
            if key not in grouped:
                grouped[key] = []
                ordered_keys.append(key)
            grouped[key].append(item)

        merged_list: List[dict] = []
        for key in ordered_keys:
            items = grouped[key]
            if len(items) == 1:
                merged_list.append(items[0])
                continue

            preferred = next(
                (i for i in items if not i.get("is_ps_plus") and str(i.get("title_id") or "").strip()),
                items[0],
            )
            merged = dict(preferred)
            merged["play_hours"] = round(sum(float(i.get("play_hours") or 0.0) for i in items), 1)
            merged["is_ps_plus"] = all(bool(i.get("is_ps_plus")) for i in items)
            if not merged.get("image_url"):
                merged["image_url"] = next((i.get("image_url") for i in items if i.get("image_url")), "")
            if not merged.get("official_price"):
                merged["official_price"] = next((i.get("official_price") for i in items if i.get("official_price")), None)

            first_played = [i.get("first_played") for i in items if i.get("first_played")]
            last_played = [i.get("last_played") for i in items if i.get("last_played")]
            if first_played:
                merged["first_played"] = min(first_played)
            if last_played:
                merged["last_played"] = max(last_played)
            merged_list.append(merged)
        return merged_list

    async def fetch_psn_titles(self, access_token: str, limit: int = 200) -> List[dict]:
        """获取 PSN 账号中购买和游玩的所有数字版游戏列表及游玩时长（自动过滤媒体播放器 App）"""
        url = f"https://web.np.playstation.com/api/gamelist/v2/users/me/titles?limit={limit}"
        headers = {"Authorization": f"Bearer {access_token}", "User-Agent": "Mozilla/5.0"}
        
        MEDIA_APP_NAMES = {"netflix", "bilibili", "apple music", "spotify", "youtube", "twitch", "disney+", "crunchyroll", "prime video"}
        MEDIA_APP_CATEGORIES = {"ps5_native_media_app", "ps5_web_based_media_app", "media_app", "ps4_media_app"}

        for opt in self._get_http_clients_options():
            try:
                async with httpx.AsyncClient(timeout=12.0, headers=headers, **opt) as client:
                    res = await client.get(url)
                    if res.status_code == 200:
                        data = res.json()
                        titles = data.get("titles", [])
                        parsed_list = []
                        for t in titles:
                            name = t.get("name", "").strip()
                            if not name:
                                continue
                            category = t.get("category", "") # ps4_game, ps5_native_game, pspc_game
                            
                            # 过滤非游戏的视频媒体应用
                            if category.lower() in MEDIA_APP_CATEGORIES or name.lower() in MEDIA_APP_NAMES or "media" in category.lower():
                                continue

                            image_url = t.get("imageUrl", "")
                            play_duration_str = t.get("playDuration", "")
                            play_hours = self._parse_iso_duration(play_duration_str)
                            
                            service_type = str(t.get("serviceType") or t.get("service") or t.get("entitlementType") or "").lower()
                            is_ps_plus = "plus" in service_type or "subscription" in service_type or bool(t.get("isPlus"))

                            is_ps5 = "ps5" in category.lower()
                            parsed_list.append({
                                "title_id": t.get("titleId", ""),
                                "name": name,
                                "category": category,
                                "platform": PlatformEnum.PS5.value if is_ps5 else PlatformEnum.PS4.value,
                                "image_url": image_url,
                                "official_price": official_price_text_from_payload(t),
                                "play_hours": play_hours,
                                "is_ps_plus": is_ps_plus,
                                "first_played": t.get("firstPlayedDateTime"),
                                "last_played": t.get("lastPlayedDateTime")
                            })
                        return self._merge_duplicate_titles(parsed_list)
            except Exception:
                continue
        return []

    async def start_sync_task(self, npsso: Optional[str] = None) -> dict:
        if self._sync_state["status"] == "running":
            return {"status": "already_running", "message": "已有 PSN 任务正在同步中"}

        target_npsso = (npsso or self.get_active_npsso() or "").strip()
        if not target_npsso:
            self.disconnect()
            return {"status": "error", "message": f"未提供有效的 NPSSO 凭证。{AUTH_RETRY_HINT}"}

        self._sync_state = {
            "status": "running",
            "progress_percent": 0.0,
            "total_games": 0,
            "processed": 0,
            "new_added": 0,
            "updated": 0,
            "unchanged": 0,
            "removed": 0,
            "current_title": "正在验证 PSN 官方授权与个人档案...",
            "error_msg": "",
            "started_at": datetime.now().isoformat(),
            "finished_at": None
        }

        self._sync_task = asyncio.create_task(self._run_psn_sync_pipeline(target_npsso))
        return {"status": "started", "message": "PSN 数字版游戏库增量同步已在后台启动"}

    def _extract_cny_price(self, price_str: Optional[str]) -> float:
        if not price_str:
            return 299.0
        import re
        m_rmb = re.search(r'(?:约\s*)?[¥￥]\s*([\d\.]+)', price_str) or re.search(r'([\d\.]+)\s*(?:元|RMB|CNY)', price_str, re.I)
        if m_rmb:
            try:
                return round(float(m_rmb.group(1)), 2)
            except Exception:
                pass
        m_hkd = re.search(r'([\d\.]+)\s*(?:HKD|港币|HK\$)', price_str, re.I) or re.search(r'(?:HKD|港币|HK\$)\s*([\d\.]+)', price_str, re.I)
        if m_hkd:
            try:
                return round(float(m_hkd.group(1)) * 0.92, 2)
            except Exception:
                pass
        m_usd = re.search(r'\$\s*([\d\.]+)', price_str) or re.search(r'([\d\.]+)\s*USD', price_str, re.I)
        if m_usd:
            try:
                return round(float(m_usd.group(1)) * 7.25, 2)
            except Exception:
                pass
        return 299.0

    def _parse_release_date(self, r_date_str: Optional[str]) -> date:
        if not r_date_str:
            return datetime.now().date()
        try:
            if len(r_date_str) == 4:
                return datetime.strptime(f"{r_date_str}-01-01", "%Y-%m-%d").date()
            elif len(r_date_str) >= 10:
                return datetime.strptime(r_date_str[:10], "%Y-%m-%d").date()
        except Exception:
            pass
        return datetime.now().date()

    async def _run_psn_sync_pipeline(self, npsso: str):
        try:
            token, profile, err = await self.exchange_npsso_for_token(npsso)
            if err or not token:
                self.disconnect()
                log_sync_failure(SyncPlatformEnum.PSN.value, "交换授权令牌", err or "未返回访问令牌")
                self._sync_state["status"] = "failed"
                self._sync_state["error_msg"] = err or "获取 PSN 授权令牌失败"
                self._sync_state["finished_at"] = datetime.now().isoformat()
                return

            titles = await self.fetch_psn_titles(token)
            if profile:
                updated = dict(profile)
                updated["total_games_count"] = len(titles or [])
                self.set_active_session(npsso, updated)
            if not titles:
                log_sync_failure(SyncPlatformEnum.PSN.value, "读取游戏清单", "未返回任何数字版游戏")
                self._sync_state["status"] = "failed"
                self._sync_state["error_msg"] = "未能在该 PSN 账号中读取到数字版游戏清单。"
                self._sync_state["finished_at"] = datetime.now().isoformat()
                return

            total_games = len(titles)
            self._sync_state["total_games"] = total_games

            concurrency = settings.effective_sync_concurrency
            semaphore = asyncio.Semaphore(concurrency)
            store_semaphore = asyncio.Semaphore(min(concurrency, 5))
            lock = asyncio.Lock()
            processed_count = 0

            async with AsyncSessionLocal() as db:
                self._sync_state["current_title"] = "正在比对 PlayStation 已拥有游戏库..."
                # 逻辑删除记录仍占用唯一键，后续同步应恢复它们而不是重复插入。
                existing_games = {
                    game.source_id: game
                    for game in (await db.execute(select(GameRepo).where(
                        GameRepo.source == SourceEnum.PSN.value
                    ))).scalars()
                    if game.source_id
                }
                # PSN 可同时返回 PS4 与 PS5 条目，索引必须带 platform，避免
                # 旧格式外部 ID 在不同平台间错误复用。
                existing_collections = SyncReconciliationUtil.index_sync_collections(
                    (await db.execute(select(GameUserRepo).where(
                        GameUserRepo.platform.in_(collection_platforms_for_sync(SyncPlatformEnum.PSN.value)),
                        GameUserRepo.entry_type == EntryTypeEnum.SYNC.value,
                    ))).scalars().all()
                )

                async def process_one_title(item: dict):
                    nonlocal processed_count
                    if self._sync_state["status"] == "cancelled":
                        return

                    name = item["name"]
                    platform = item["platform"]
                    play_hours = item["play_hours"]
                    image_url = item["image_url"]
                    external_id = str(item.get("title_id") or f"legacy:{platform}:{name}")

                    # 1. 只使用 PSN title ID；标题不是同步身份，不能跨平台复用。
                    existing_game = existing_games.get(external_id)
                    if existing_game and existing_game.is_deleted:
                        existing_game.is_deleted = 0

                    # 2. 官方清单决定身份、标题和封面；商店标准版发售价优先于 IGDB 猜测价。
                    if not existing_game:
                        async with store_semaphore:
                            if self._sync_state["status"] == "cancelled":
                                return
                            store_price = await resolve_official_store_price(
                                platform, [name], None
                            )
                        async with semaphore:
                            if self._sync_state["status"] == "cancelled":
                                return
                            scraped = await game_scraper_service.scrape_igdb_then_rawg(name, platform=platform)
                            cover_url = image_url or (scraped.cover_url if scraped else None)
                            banner_url = scraped.banner_url if (scraped and scraped.banner_url) else cover_url
                            ingested_title, ingested_original = GameMetadataUtil.pair_from_source(name)
                            cover_local = await image_service.download_and_cache_image(
                                cover_url, "covers", platform=platform, game_title=ingested_title, original_title=ingested_original
                            )
                            screenshots_raw = scraped.screenshots if (scraped and scraped.screenshots) else json.dumps([banner_url])
                            official_price = (
                                store_price
                                or usable_official_price(scraped.official_price if scraped else None)
                                or usable_official_price(item.get("official_price"))
                            )

                        async with lock:
                            if self._sync_state["status"] == "cancelled":
                                return
                            existing_game = existing_games.get(external_id)
                            if existing_game:
                                if existing_game.is_deleted:
                                    existing_game.is_deleted = 0
                                if official_price and is_missing_official_price(existing_game.official_price):
                                    existing_game.official_price = official_price
                            else:
                                new_game = GameRepo(
                                    source=SourceEnum.PSN.value,
                                    source_id=external_id,
                                    title=ingested_title,
                                    original_title=ingested_original,
                                    developer=scraped.developer if scraped else "PlayStation 认证厂商",
                                    publisher=scraped.publisher if scraped else "Sony Interactive Entertainment",
                                    genres=scraped.genres if scraped else "PlayStation 游戏",
                                    release_date=scraped.release_date if scraped else None,
                                    critic_rating=scraped.critic_rating if scraped else None,
                                    official_price=official_price,
                                    director=scraped.director if scraped else "核心主创团队",
                                    protagonist=scraped.protagonist if scraped else "自定义主角 / 团队主角",
                                    franchise=scraped.franchise if scraped else "独立世界观作品",
                                    story_duration=scraped.story_duration if scraped else "约 20-30 小时",
                                    completion_duration=scraped.completion_duration if scraped else "约 60-80 小时",
                                    age_rating=scraped.age_rating if scraped else "ESRB Teen (13+)",
                                    summary=scraped.summary if scraped else f"PlayStation 官方已购数字版作品 ({name})。",
                                    cover_url=cover_url,
                                    banner_url=banner_url,
                                    cover_local_path=cover_local,
                                    banner_local_path=None,
                                    screenshots=screenshots_raw,
                                    is_deleted=0
                                )
                                db.add(new_game)
                                await db.flush()
                                existing_game = new_game
                                existing_games[external_id] = new_game
                    elif is_missing_official_price(existing_game.official_price):
                        async with store_semaphore:
                            if self._sync_state["status"] == "cancelled":
                                return
                            store_price = await resolve_official_store_price(
                                platform,
                                [name, existing_game.original_title],
                                existing_game.official_price,
                            )
                        if store_price:
                            existing_game.official_price = store_price

                    # 3. 按同步身份绑定藏品；已有实体版只回填价格/时长，不改介质。新建才写数字版。
                    is_ps_plus = item.get("is_ps_plus", False)
                    col_channel = PurchaseChannelEnum.PS_PLUS.value if is_ps_plus else PurchaseChannelEnum.PS_STORE.value

                    async with lock:
                        if self._sync_state["status"] == "cancelled":
                            return

                        # 商店标准版发售价回填空档；已有真实参考价不覆盖。
                        if item.get("official_price") and is_missing_official_price(existing_game.official_price):
                            existing_game.official_price = item["official_price"]

                        collection_key = (platform, external_id)
                        existing_col = existing_collections.get(collection_key)
                        if existing_col:
                            SyncReconciliationUtil.revive_deleted_sync_collection(existing_col, existing_game.id)
                            if not existing_col.is_deleted:
                                synced_price = sync_reference_price(existing_game.official_price, existing_col.reference_price)
                                SyncReconciliationUtil.apply_sync_live_fields(
                                    existing_col,
                                    play_hours=play_hours,
                                    reference_price=synced_price,
                                )
                            self._sync_state["unchanged"] += 1
                        else:
                            synced_price = sync_reference_price(existing_game.official_price, None)
                            new_col = GameUserRepo(
                                game_repo_id=existing_game.id,
                                platform=platform,
                                region=DEFAULT_REGION,
                                media_type=MediaTypeEnum.DIGITAL.value,
                                purchase_platform=col_channel,
                                reference_price=synced_price if synced_price is not None else 0.0,
                                purchase_currency=DEFAULT_CURRENCY,
                                purchase_date=existing_game.release_date or datetime.now().date(),
                                status=play_status_from_hours(play_hours),
                                play_hours=play_hours,
                                entry_type=EntryTypeEnum.SYNC.value,
                                sync_external_id=external_id,
                                is_deleted=0
                            )
                            db.add(new_col)
                            existing_collections[collection_key] = new_col
                            self._sync_state["new_added"] += 1

                        processed_count += 1
                        self._sync_state["processed"] = processed_count
                        self._sync_state["current_title"] = f"正在并发入库 ({processed_count}/{total_games}): 《{name}》"
                        self._sync_state["progress_percent"] = round((processed_count / total_games) * 100, 1)

                        if processed_count % 10 == 0 or processed_count == total_games:
                            await db.commit()

                # 并发执行所有游戏处理任务
                await asyncio.gather(*(process_one_title(t) for t in titles))

                self._sync_state["current_title"] = "正在合并 PlayStation 重复的同步记录..."
                self._sync_state["merged"] = await merge_duplicate_sync_collections(
                    db, platforms=collection_platforms_for_sync(SyncPlatformEnum.PSN.value)
                )

                self._sync_state["current_title"] = "正在清理 PlayStation 已失效的同步记录..."
                remote_ids_by_platform: Dict[str, set[str]] = {}
                for item in titles:
                    platform = item.get("platform")
                    if platform:
                        remote_ids_by_platform.setdefault(platform, set()).add(
                            str(item.get("title_id") or f"legacy:{platform}:{item.get('name', '')}")
                        )
                self._sync_state["removed"] = await remove_stale_synced_digital_collections(
                    db, remote_ids_by_platform=remote_ids_by_platform
                )
                await db.commit()

            self._sync_state["status"] = "completed"
            self._sync_state["current_title"] = f"同步完成！共入库/更新 {self._sync_state['new_added'] + self._sync_state['updated']} 款数字版游戏"
            self._sync_state["finished_at"] = datetime.now().isoformat()
        except Exception as e:
            log_sync_failure(SyncPlatformEnum.PSN.value, "同步任务", e, exc_info=True)
            self._sync_state["status"] = "failed"
            self._sync_state["error_msg"] = "PSN 同步异常中断，请稍后重试。"
            self._sync_state["finished_at"] = datetime.now().isoformat()

psn_sync_service = PSNSyncService()
