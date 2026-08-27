import re
import json
import asyncio
import httpx
from datetime import datetime, date
from typing import List, Dict, Optional, Any, Tuple
from sqlalchemy import select, or_

from app.models.game import GameRepo, GameUserRepo, Game, UserCollection
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.services.igdb_service import igdb_service
from app.services.image_service import image_service
from app.services.price_service import (
    official_price_text_from_payload,
    sync_reference_price,
    is_missing_official_price,
    usable_official_price,
)
from app.services.store_price_service import resolve_official_store_price
from app.services.sync_reconciliation import (
    index_sync_collections,
    remove_stale_synced_digital_collections,
)
from app.core.sync_logging import log_sync_failure

class PSNSyncService:
    """PlayStation Network (PSN) 官方游戏库增量对账服务。"""

    def __init__(self):
        self._sync_task: Optional[asyncio.Task] = None
        self._cached_profile: Optional[dict] = None
        self._active_npsso: Optional[str] = None
        self._disconnected: bool = False
        self._last_attempt_time: float = 0.0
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
        self._load_session_from_disk()

    def set_active_session(self, npsso: str, profile: Optional[dict] = None):
        self._active_npsso = (npsso or "").strip()
        self._disconnected = False
        if profile:
            self._cached_profile = profile
            self._save_session_to_disk()

    def disconnect(self):
        self._active_npsso = None
        self._cached_profile = None
        self._disconnected = True
        self._last_attempt_time = 0.0
        try:
            if self._session_file.exists():
                self._session_file.unlink(missing_ok=True)
        except Exception:
            pass

    @property
    def _session_file(self):
        from pathlib import Path
        return Path(settings.STORAGE_DIR) / "psn_session.json"

    def _load_session_from_disk(self):
        if self._disconnected:
            return
        try:
            if self._session_file.exists():
                with open(self._session_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        if "unsplash" in str(data.get("avatar_url", "")):
                            data["avatar_url"] = ""
                        self._cached_profile = data
        except Exception:
            pass

    def _save_session_to_disk(self):
        if self._disconnected or not self._cached_profile:
            return
        try:
            self._session_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self._session_file, "w", encoding="utf-8") as f:
                json.dump(self._cached_profile, f, ensure_ascii=False)
        except Exception:
            pass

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
            return None, None, "未提供有效的 NPSSO 凭证。请在 .env 中配置 PSN_NPSSO_TOKEN。"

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
        except Exception:
            pass

        self._cached_profile = profile_info
        self._save_session_to_disk()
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

        # 1. 尝试通过 users/{account_id}/profiles 获取真实头像与 OnlineID
        if target_acc_id and target_acc_id != "me":
            url = f"https://m.np.playstation.com/api/userProfile/v1/internal/users/{target_acc_id}/profiles"
            for opt in self._get_http_clients_options():
                try:
                    async with httpx.AsyncClient(timeout=8.0, **opt) as client:
                        res = await client.get(url, headers=headers)
                        if res.status_code == 200:
                            data = res.json()
                            profile["online_id"] = data.get("onlineId") or profile["online_id"]
                            
                            # 解析官方 Avatar 图标（优先选 xl / l 大图）
                            avatars = data.get("avatars") or []
                            if isinstance(avatars, list) and avatars:
                                for av in avatars:
                                    if isinstance(av, dict) and av.get("url"):
                                        profile["avatar_url"] = av["url"]
                                        if av.get("size") in ["xl", "l"]:
                                            break
                            
                            # 若无公开头像，尝试 personalDetail 个人头像
                            if not profile["avatar_url"]:
                                pics = (data.get("personalDetail") or {}).get("profilePictures") or []
                                if isinstance(pics, list) and pics:
                                    for pic in pics:
                                        if isinstance(pic, dict) and pic.get("url"):
                                            profile["avatar_url"] = pic["url"]
                                            if pic.get("size") in ["xl", "l"]:
                                                break
                            break
                except Exception:
                    continue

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

    def get_cached_profile(self) -> Optional[dict]:
        return self._cached_profile

    async def get_or_fetch_profile_and_count(self, npsso: Optional[str] = None) -> Tuple[Optional[dict], int]:
        """获取玩家档案并获取远端实际数字版游戏总数"""
        import time
        if self._disconnected:
            return None, 0
        target_npsso = (npsso or self._active_npsso or settings.PSN_NPSSO_TOKEN or "").strip()
        if not target_npsso:
            return None, 0

        if not self._cached_profile:
            self._load_session_from_disk()

        if self._cached_profile and "total_games_count" in self._cached_profile and self._cached_profile.get("avatar_url"):
            return self._cached_profile, self._cached_profile.get("total_games_count", 0)

        now = time.time()
        if now - self._last_attempt_time < 60.0:
            return self._cached_profile, (self._cached_profile.get("total_games_count", 0) if self._cached_profile else 0)
        self._last_attempt_time = now

        access_token, profile, err = await self.exchange_npsso_for_token(target_npsso)
        if not access_token or not profile:
            return profile, 0

        try:
            titles = await self.fetch_psn_titles(access_token)
            total_count = len(titles)
            profile["total_games_count"] = total_count
            self._cached_profile = profile
            self._save_session_to_disk()
            return profile, total_count
        except Exception as e:
            print(f"[PSN] fetch_psn_titles count error: {e}")
            return profile, 0

    def _parse_id_token(self, id_token: Optional[str]) -> dict:
        online_id = "PlayStation Player"
        account_id = "me"
        avatar_url = ""
        if id_token and "." in id_token:
            try:
                import base64
                part = id_token.split(".")[1]
                part += "=" * (-len(part) % 4)
                data = json.loads(base64.urlsafe_b64decode(part))
                online_id = data.get("online_id", online_id)
                account_id = data.get("sub", account_id)
            except Exception:
                pass
        return {"online_id": online_id, "account_id": account_id, "avatar_url": avatar_url}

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
                                "platform": "PlayStation 5" if is_ps5 else "PlayStation 4",
                                "image_url": image_url,
                                "official_price": official_price_text_from_payload(t),
                                "play_hours": play_hours,
                                "is_ps_plus": is_ps_plus,
                                "first_played": t.get("firstPlayedDateTime"),
                                "last_played": t.get("lastPlayedDateTime")
                            })
                        return parsed_list
            except Exception:
                continue
        return []

    async def start_sync_task(self, npsso: Optional[str] = None) -> dict:
        if self._sync_state["status"] == "running":
            return {"status": "already_running", "message": "已有 PSN 任务正在同步中"}

        target_npsso = npsso or settings.PSN_NPSSO_TOKEN
        if not target_npsso:
            return {"status": "error", "message": "未配置 PSN NPSSO 凭证。请在 .env 中设置 PSN_NPSSO_TOKEN。"}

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
                log_sync_failure("PSN", "交换授权令牌", err or "未返回访问令牌")
                self._sync_state["status"] = "failed"
                self._sync_state["error_msg"] = err or "获取 PSN 授权令牌失败"
                self._sync_state["finished_at"] = datetime.now().isoformat()
                return

            titles = await self.fetch_psn_titles(token)
            if not titles:
                log_sync_failure("PSN", "读取游戏清单", "未返回任何数字版游戏")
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
                        GameRepo.source == "PSN"
                    ))).scalars()
                    if game.source_id
                }
                # PSN 可同时返回 PS4 与 PS5 条目，索引必须带 platform，避免
                # 旧格式外部 ID 在不同平台间错误复用。
                existing_collections = index_sync_collections(
                    (await db.execute(select(GameUserRepo).where(
                        GameUserRepo.platform.in_(["PlayStation 4", "PlayStation 5"]),
                        GameUserRepo.entry_type == "sync",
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
                            scraped = await igdb_service.scrape_igdb_then_rawg(name, platform=platform)
                            cover_url = image_url or (scraped.cover_url if scraped else None)
                            banner_url = scraped.banner_url if (scraped and scraped.banner_url) else cover_url
                            cover_local = await image_service.download_and_cache_image(
                                cover_url, "covers", platform=platform, game_title=name, original_title=name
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
                                    source="PSN",
                                    source_id=external_id,
                                    title=name,
                                    original_title=name,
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
                    col_channel = "PlayStation Plus" if is_ps_plus else "PlayStation Store"

                    async with lock:
                        if self._sync_state["status"] == "cancelled":
                            return

                        # 商店标准版发售价回填空档；已有真实参考价不覆盖。
                        if item.get("official_price") and is_missing_official_price(existing_game.official_price):
                            existing_game.official_price = item["official_price"]

                        collection_key = (platform, external_id)
                        existing_col = existing_collections.get(collection_key)
                        if existing_col and existing_col.is_deleted:
                            existing_col.is_deleted = 0
                            existing_col.game_repo_id = existing_game.id

                        synced_price = sync_reference_price(existing_game.official_price, existing_col.reference_price if existing_col else None)
                        if existing_col:
                            if synced_price is not None:
                                existing_col.reference_price = synced_price
                            if play_hours > 0 and (not existing_col.play_hours or play_hours > existing_col.play_hours):
                                existing_col.play_hours = play_hours
                                if existing_col.status == "unplayed":
                                    existing_col.status = "playing"
                            self._sync_state["unchanged"] += 1
                        else:
                            new_col = GameUserRepo(
                                game_repo_id=existing_game.id,
                                platform=platform,
                                region="港区",
                                media_type="数字版",
                                purchase_platform=col_channel,
                                reference_price=synced_price if synced_price is not None else 0.0,
                                purchase_currency="CNY",
                                purchase_date=existing_game.release_date or datetime.now().date(),
                                status="playing" if play_hours > 0 else "unplayed",
                                play_hours=play_hours,
                                entry_type="sync",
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
            log_sync_failure("PSN", "同步任务", e, exc_info=True)
            self._sync_state["status"] = "failed"
            self._sync_state["error_msg"] = "PSN 同步异常中断，请稍后重试。"
            self._sync_state["finished_at"] = datetime.now().isoformat()

psn_sync_service = PSNSyncService()
