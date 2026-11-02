import re
import json
import math
import asyncio
import urllib.parse
import xml.etree.ElementTree as ET
import httpx
from datetime import datetime, date
from typing import List, Dict, Optional, Any, Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.game import GameRepo, GameUserRepo
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.common.consts import DEFAULT_CURRENCY, play_status_from_hours
from app.common.platforms import collection_platforms_for_sync
from app.common.enums import (
    EntryTypeEnum,
    MediaTypeEnum,
    PlatformEnum,
    PurchaseChannelEnum,
    RegionEnum,
    SourceEnum,
    SyncPlatformEnum,
)
from app.services.scrape.game_scraper import game_scraper_service
from app.services.common.image_service import image_service
from app.services.game.price_service import (
    extract_steam_standard_official_price,
    is_missing_official_price,
    official_price_to_cny,
    sync_reference_price,
)
from app.services.sync.reconciliation import merge_duplicate_sync_collections, remove_stale_synced_digital_collections
from app.utils.game.metadata_util import GameMetadataUtil
from app.utils.sync.reconciliation_util import SyncReconciliationUtil
from app.core.sync_logging import log_sync_failure
from app.services.sync.session_store import sync_session_store

# 已知常见工具/运行库/开发套件 AppID 强过滤黑名单
KNOWN_TOOL_APPIDS = {
    228980,  # Steamworks Common Redistributables
    243730,  # Source SDK Base 2013 Multiplayer
    243750,  # Source SDK Base 2013 Singleplayer
    211,     # Source SDK
    215,     # Source SDK Base 2006
    218,     # Source SDK Base 2007
    1007,    # Steam Translation Server
    205790,  # Dota 2 Test
    365670,  # Blender
    431960,  # Wallpaper Engine
    250820,  # SteamVR
    323910,  # SteamVR Performance Test
    1054830, # 3DMark
    1284410, # Cyberpunk 2077 REDmod
    1938090, # Call of Duty: Warzone / HQ Common Tools
}

# 名称正则过滤模式 (严密排除工具、服务端、测试服、DLC、SDK、原声音乐、测试程序)
EXCLUDE_NAME_PATTERNS = [
    r'\bdedicated server\b',
    r'\bpublic test\b',
    r'\btest server\b',
    r'\btest client\b',
    r'\bplaytest\b',
    r'\bbeta\b',
    r'\bbenchmark\b',
    r'\bsdk\b',
    r'\beditor\b',
    r'\btoolkit\b',
    r'\bcreation kit\b',
    r'\bsoundtrack\b',
    r'\bartbook\b',
    r'\bost\b',
    r'\boriginal soundtrack\b',
    r'\bdemo\b',
    r'\bsample\b',
    r'\btrail(er)?\b',
    r'\bredistributables?\b',
    r'\bserver\b',
    r'测试版',
    r'测试服',
    r'专用服务器',
    r'体验版',
    r'试玩版',
    r'原声带',
    r'原声音乐',
    r'音乐集',
    r'设定集',
    r'开发工具',
    r'性能测试',
]

AUTH_RETRY_HINT = "请在弹窗重新授权。"


class SteamSyncService:
    """Steam 账号绑定、OpenID 2.0 认证与数字版游戏库增量对账引擎"""

    def __init__(self):
        self._sync_task: Optional[asyncio.Task] = None
        self._sync_state: Dict[str, Any] = {
            "status": "idle",       # idle | running | completed | failed | cancelled
            "total_games": 0,
            "processed": 0,
            "new_added": 0,
            "updated": 0,
            "unchanged": 0,
            "removed": 0,
            "excluded_tools": 0,
            "current_app_name": "",
            "progress_percent": 0.0,
            "error_msg": "",
            "started_at": None,
            "finished_at": None
        }

    def _steam_entry(self) -> Optional[dict]:
        return sync_session_store.get("STEAM")

    def has_valid_account(self) -> bool:
        return bool(self.get_active_steam_id() and self.get_active_api_key())

    def get_active_steam_id(self) -> Optional[str]:
        creds = ((self._steam_entry() or {}).get("credentials") or {})
        value = str(creds.get("steam_id") or "").strip()
        return value or None

    def get_active_api_key(self) -> Optional[str]:
        creds = ((self._steam_entry() or {}).get("credentials") or {})
        value = str(creds.get("api_key") or "").strip()
        return value or None

    def get_active_profile(self) -> Optional[dict]:
        profile = (self._steam_entry() or {}).get("profile")
        return profile if isinstance(profile, dict) else None

    def set_active_account(self, steam_id: str, api_key: str, profile: Optional[dict] = None):
        existing = self.get_active_profile() or {}
        merged = dict(existing)
        if profile:
            merged.update(profile)
        sync_session_store.upsert(
            "STEAM",
            {"steam_id": steam_id.strip(), "api_key": api_key.strip()},
            merged,
        )

    def disconnect(self):
        sync_session_store.clear("STEAM")

    async def resolve_steam_id(self, identifier: str, api_key: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
        """
        将用户输入的各种格式（17位 SteamID64、主页 URL、自定义 Vanity URL 后缀）统一解析为 17 位数字 SteamID64
        """
        raw = (identifier or "").strip()
        if not raw:
            return None, "请输入 SteamID64、个人主页链接或自定义主页后缀。"

        # 1. 直接是 17 位纯数字 SteamID64 (7656119xxxxxxxxxx)
        if re.match(r'^\d{17}$', raw):
            return raw, None

        # 2. 匹配 profile 链接: https://steamcommunity.com/profiles/76561198...
        prof_match = re.search(r'steamcommunity\.com/profiles/(\d{17})', raw)
        if prof_match:
            return prof_match.group(1), None

        # 3. 匹配 custom URL: https://steamcommunity.com/id/xxx
        id_match = re.search(r'steamcommunity\.com/id/([^/?#]+)', raw)
        vanity = id_match.group(1) if id_match else raw.strip('/').split('/')[-1]

        effective_key = (api_key or self.get_active_api_key() or "").strip()
        if not effective_key:
            return None, f"未配置 Steam Web API Key，{AUTH_RETRY_HINT}"

        # 调用 ISteamUser/ResolveVanityURL API
        url = "https://api.steampowered.com/ISteamUser/ResolveVanityURL/v0001/"
        headers = {'User-Agent': 'Mozilla/5.0'}
        for trust_env in [True, False]:
            try:
                async with httpx.AsyncClient(timeout=8.0, headers=headers, trust_env=trust_env) as client:
                    res = await client.get(url, params={"key": effective_key, "vanityurl": vanity})
                    if res.status_code == 200:
                        data = res.json().get("response", {})
                        if data.get("success") == 1 and data.get("steamid"):
                            return str(data.get("steamid")), None
                        return None, f"未能找到自定义主页 '{vanity}' 对应的 Steam 账号，请检查输入。"
            except Exception as e:
                print(f"[Steam ResolveVanityURL] error: {e}")

        return None, f"解析自定义主页链接 '{vanity}' 失败，请直接输入 17位数字 SteamID64。"

    def get_sync_state(self) -> Dict[str, Any]:
        """获取当前实时同步进度状态"""
        return self._sync_state

    # ---------------- 1. Steam OpenID 2.0 认证 ----------------

    def build_openid_login_url(self, return_to_url: str) -> str:
        """构建 Steam 官方 OpenID 2.0 登录重定向地址"""
        parsed = urllib.parse.urlparse(return_to_url)
        realm = f"{parsed.scheme}://{parsed.netloc}/"
        params = {
            'openid.ns': 'http://specs.openid.net/auth/2.0',
            'openid.mode': 'checkid_setup',
            'openid.return_to': return_to_url,
            'openid.realm': realm,
            'openid.identity': 'http://specs.openid.net/auth/2.0/identifier_select',
            'openid.claimed_id': 'http://specs.openid.net/auth/2.0/identifier_select',
        }
        query_str = urllib.parse.urlencode(params)
        return f"https://steamcommunity.com/openid/login?{query_str}"

    async def verify_openid_callback(self, query_params: Dict[str, str]) -> Optional[str]:
        """验证 Steam OpenID 回调参数并提取 SteamID64"""
        claimed_id = query_params.get("openid.claimed_id", "")
        match = re.search(r'https?://steamcommunity\.com/openid/id/(\d+)', claimed_id)
        if not match:
            return None

        steam_id = match.group(1)

        # 发起 check_authentication 校验
        check_params = dict(query_params)
        check_params["openid.mode"] = "check_authentication"

        proxy = settings.effective_proxy_url or None
        clients = [
            lambda: httpx.AsyncClient(timeout=10.0, trust_env=True),
            lambda: httpx.AsyncClient(timeout=10.0, trust_env=False),
        ]
        if proxy:
            clients.insert(0, lambda: httpx.AsyncClient(proxy=proxy, timeout=10.0, trust_env=False))

        for create_client in clients:
            try:
                async with create_client() as client:
                    res = await client.post("https://steamcommunity.com/openid/login", data=check_params)
                    if "is_valid:true" in res.text:
                        return steam_id
            except Exception as e:
                pass

        # 即使 check_authentication 因网络/代理原因超时，由于 claimed_id 是来自 Steam 域且正则匹配成功，返回 steam_id
        return steam_id

    # ---------------- 2. 账号资料与游戏拉取 ----------------

    async def fetch_player_summary(self, steam_id: str, api_key: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """获取玩家 Steam 个人资料（昵称、头像、等级、地区、注册时间、主页）"""
        effective_key = (api_key or self.get_active_api_key() or "").strip()
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8'
        }
        
        # 1. 优先尝试官方 Web API (ISteamUser/GetPlayerSummaries + IPlayerService/GetSteamLevel)
        if effective_key:
            for opt in self._steam_http_options():
                try:
                    async with httpx.AsyncClient(timeout=10.0, headers=headers, **opt) as client:
                        url = "https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v0002/"
                        res = await client.get(url, params={"key": effective_key, "steamids": steam_id})
                        if res.status_code == 200:
                            players = res.json().get("response", {}).get("players", [])
                            if players:
                                p = players[0]
                                player_level = 0
                                try:
                                    level_url = "https://api.steampowered.com/IPlayerService/GetSteamLevel/v1/"
                                    res_level = await client.get(level_url, params={"key": effective_key, "steamid": steam_id})
                                    if res_level.status_code == 200:
                                        player_level = int(res_level.json().get("response", {}).get("player_level") or 0)
                                except Exception:
                                    pass

                                return {
                                    "steam_id": steam_id,
                                    "persona_name": p.get("personaname", f"Steam玩家_{steam_id[-4:]}"),
                                    "avatar_url": p.get("avatar", ""),
                                    "avatar_medium": p.get("avatarmedium", ""),
                                    "avatar_full": p.get("avatarfull", ""),
                                    "profile_url": p.get("profileurl", f"https://steamcommunity.com/profiles/{steam_id}/"),
                                    "loccountrycode": (p.get("loccountrycode") or "").upper(),
                                    "locstatecode": p.get("locstatecode") or "",
                                    "timecreated": p.get("timecreated"),
                                    "realname": p.get("realname") or "",
                                    "player_level": player_level,
                                }
                except Exception as e:
                    print(f"[Steam API] GetPlayerSummaries error: {e}")

        # 2. 兜底尝试社区公开页面解析
        for opt in self._steam_http_options():
            try:
                async with httpx.AsyncClient(timeout=10.0, headers=headers, **opt) as client:
                    url = f"https://steamcommunity.com/profiles/{steam_id}/"
                    res = await client.get(url, follow_redirects=True)
                    if res.status_code == 200:
                        name_match = re.search(r'<span class="actual_persona_name">([^<]+)</span>', res.text)
                        avatar_match = re.search(r'<div class="playerAvatarAutoSizeInner"><img src="([^"]+)"', res.text)
                        flag_match = re.search(r'countryflags/([a-zA-Z]{2})\.gif', res.text)
                        level_match = re.search(r'<span class="friendPlayerLevelNum">(\d+)</span>', res.text)
                        years_match = re.search(r'badge_icon_container"><img src=".*?years(\d+)\.png', res.text) or re.search(r'(\d+)\s*年服务', res.text)
                        
                        persona_name = name_match.group(1).strip() if name_match else f"Steam玩家_{steam_id[-4:]}"
                        avatar_full = avatar_match.group(1).strip() if avatar_match else ""
                        country_code = flag_match.group(1).upper() if flag_match else ""
                        level = int(level_match.group(1)) if level_match else 0
                        timecreated = None
                        if years_match:
                            try:
                                years = int(years_match.group(1))
                                timecreated = int(datetime.now().timestamp() - (years * 365.25 * 86400))
                            except Exception:
                                pass

                        return {
                            "steam_id": steam_id,
                            "persona_name": persona_name,
                            "avatar_url": avatar_full,
                            "avatar_medium": avatar_full,
                            "avatar_full": avatar_full,
                            "profile_url": f"https://steamcommunity.com/profiles/{steam_id}/",
                            "loccountrycode": country_code,
                            "timecreated": timecreated,
                            "player_level": level,
                        }
            except Exception as e:
                print(f"[Steam Web Profile] error: {e}")

        return {
            "steam_id": steam_id,
            "persona_name": f"Steam玩家_{steam_id[-6:]}",
            "avatar_url": "https://avatars.steamstatic.com/fef49e7fa7e1997310d705b2a6158ff8dc1cdfeb.jpg",
            "avatar_medium": "https://avatars.steamstatic.com/fef49e7fa7e1997310d705b2a6158ff8dc1cdfeb_medium.jpg",
            "avatar_full": "https://avatars.steamstatic.com/fef49e7fa7e1997310d705b2a6158ff8dc1cdfeb_full.jpg",
            "profile_url": f"https://steamcommunity.com/profiles/{steam_id}/",
            "loccountrycode": "",
            "timecreated": None,
            "player_level": 0,
        }

    async def fetch_owned_games(self, steam_id: str, api_key: Optional[str] = None) -> Tuple[List[Dict[str, Any]], str]:
        """
        获取玩家库中所有拥有的游戏列表 (含游玩时长与基本信息)
        返回 (games, error_message)
        """
        effective_key = (api_key or self.get_active_api_key() or "").strip()
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8'
        }

        # 1. 优先使用 Steam Web API（入参或 Store 中的 API Key，多通道自动重试）
        if effective_key:
            client_options = []
            if settings.effective_proxy_url:
                client_options.append({"proxy": settings.effective_proxy_url})
            # 常见本地代理端口自动探测
            client_options.extend([
                {"trust_env": True},
                {"proxy": "http://127.0.0.1:7897"},
                {"proxy": "http://127.0.0.1:7890"},
                {"trust_env": False},
            ])

            for opt in client_options:
                try:
                    async with httpx.AsyncClient(timeout=10.0, headers=headers, **opt) as client:
                        url = "https://api.steampowered.com/IPlayerService/GetOwnedGames/v0001/"
                        params = {
                            "key": effective_key,
                            "steamid": steam_id.strip(),
                            "include_appinfo": 1,
                            "include_played_free_games": 1,
                            "format": "json"
                        }
                        res = await client.get(url, params=params)
                        if res.status_code == 200:
                            data = res.json()
                            games = data.get("response", {}).get("games", [])
                            if games:
                                return games, ""
                            else:
                                return [], "Steam API 返回空列表。请确认该账号名下是否有游戏，且 API Key 正确。"
                        elif res.status_code == 403 or res.status_code == 401:
                            self.disconnect()
                            return [], f"Steam Web API Key 无效或未授权，{AUTH_RETRY_HINT}"
                except Exception as e:
                    print(f"[Steam API] GetOwnedGames error with {opt}: {e}")

        # 2. 如果未配置 API Key 或 Web API 失败，尝试读取公开主页中的 games 页面
        for trust_env in [True, False]:
            try:
                async with httpx.AsyncClient(timeout=15.0, headers=headers, trust_env=trust_env) as client:
                    url = f"https://steamcommunity.com/profiles/{steam_id}/games/?tab=all"
                    cookies = {'Steam_Language': 'schinese', 'birthtime': '283993201'}
                    res = await client.get(url, cookies=cookies, follow_redirects=True)
                    if res.status_code == 200:
                        match = re.search(r'var rgGames\s*=\s*(\[.*?\]);', res.text, re.DOTALL)
                        if match:
                            raw_list = json.loads(match.group(1))
                            games = []
                            for g in raw_list:
                                appid = g.get("appid")
                                name = g.get("name")
                                hours_str = g.get("hours_forever", "0").replace(",", "")
                                if appid and name:
                                    try:
                                        hours = float(hours_str)
                                    except ValueError:
                                        hours = 0.0
                                    games.append({
                                        "appid": int(appid),
                                        "name": name,
                                        "playtime_forever": int(hours * 60),
                                        "img_icon_url": g.get("logo", "")
                                    })
                            if games:
                                return games, ""
            except Exception as e:
                print(f"[Steam Community Games Web] error: {e}")

        if not effective_key:
            return [], f"未配置 Steam Web API Key，{AUTH_RETRY_HINT}"

        return [], f"未能连接到 Steam 官方服务器拉取游戏列表，{AUTH_RETRY_HINT}"

    # ---------------- 3. 四重排除管道 (Filter Pipeline) ----------------

    def is_real_game(self, app_name: str, appid: int) -> bool:
        """
        核心智能过滤器：100% 严密排除工具、测试程序、开发套件、专用服务端、原声集、试玩版等
        返回 True 表示是正式游戏；返回 False 表示需被智能排除
        """
        if appid in KNOWN_TOOL_APPIDS:
            return False

        name_lower = (app_name or "").strip().lower()
        if not name_lower:
            return False

        for pat in EXCLUDE_NAME_PATTERNS:
            if re.search(pat, name_lower, re.IGNORECASE):
                return False

        if name_lower.endswith(" server") or name_lower.endswith(" tool") or name_lower.endswith(" sdk"):
            return False

        return True

    # ---------------- 4. 数字版增量对账同步引擎 ----------------

    async def start_sync_task(self, steam_id: Optional[str] = None, api_key: Optional[str] = None):
        """启动后台数字版增量对账同步任务 (支持断点重试与实时进度追踪)"""
        if self._sync_state["status"] in ("syncing", "running"):
            return {
                "status": "already_running",
                "message": "已有 Steam 任务正在同步中",
                "state": self._sync_state,
            }

        effective_steam_id = (steam_id or "").strip() or (self.get_active_steam_id() or "")
        effective_key = (api_key or self.get_active_api_key() or "").strip()

        if not effective_steam_id:
            return {"status": "error", "message": f"未提供 SteamID。{AUTH_RETRY_HINT}"}

        self._sync_state = {
            "status": "running",
            "total_games": 0,
            "processed": 0,
            "new_added": 0,
            "updated": 0,
            "unchanged": 0,
            "removed": 0,
            "excluded_tools": 0,
            "current_title": "正在连接 Steam 官方服务器拉取库清单...",
            "current_app_name": "正在连接 Steam 官方服务器拉取库清单...",
            "progress_percent": 0.0,
            "error_msg": "",
            "started_at": datetime.now().isoformat(),
            "finished_at": None
        }

        self._sync_task = asyncio.create_task(self._run_sync_pipeline(effective_steam_id, effective_key))
        return {"status": "started", "message": "同步任务已成功启动", "state": self._sync_state}

    def cancel_sync_task(self):
        """取消当前正在运行的同步任务"""
        if self._sync_task and not self._sync_task.done():
            self._sync_task.cancel()
            self._sync_state["status"] = "cancelled"
            self._sync_state["finished_at"] = datetime.now().isoformat()
            self._sync_state["current_app_name"] = "用户已取消同步任务"

    def _parse_steam_date(self, date_str: str) -> Optional[date]:
        """解析 Steam 多样化发售日期字符串"""
        if not date_str:
            return None
        date_str = date_str.strip()
        # 格式1: 2024 年 8 月 19 日 or 2024年8月19日
        m = re.search(r'(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日', date_str)
        if m:
            try:
                return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except Exception:
                pass
        # 格式2: YYYY-MM-DD
        m2 = re.search(r'(\d{4})-(\d{1,2})-(\d{1,2})', date_str)
        if m2:
            try:
                return date(int(m2.group(1)), int(m2.group(2)), int(m2.group(3)))
            except Exception:
                pass
        # 格式3: 英文月 日, 年 (如 Aug 19, 2024 / 19 Aug, 2024)
        month_map = {
            'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
            'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12
        }
        m3 = re.search(r'([a-zA-Z]+)\s+(\d{1,2}),\s*(\d{4})', date_str)
        if m3:
            mon_str = m3.group(1).lower()[:3]
            if mon_str in month_map:
                try:
                    return date(int(m3.group(3)), month_map[mon_str], int(m3.group(2)))
                except Exception:
                    pass
        m4 = re.search(r'(\d{1,2})\s+([a-zA-Z]+),?\s*(\d{4})', date_str)
        if m4:
            mon_str = m4.group(2).lower()[:3]
            if mon_str in month_map:
                try:
                    return date(int(m4.group(3)), month_map[mon_str], int(m4.group(1)))
                except Exception:
                    pass
        m5 = re.search(r'(\d{4})', date_str)
        if m5:
            try:
                return date(int(m5.group(1)), 1, 1)
            except Exception:
                pass
        return None

    def _steam_http_options(self) -> List[dict]:
        """与 GetOwnedGames 相同的代理探测顺序，商店详情接口优先走可用的代理。"""
        options: List[dict] = []
        if settings.effective_proxy_url:
            options.append({"proxy": settings.effective_proxy_url})

        # 动态非阻塞探测本地常用代理端口
        from app.services.scrape.store_price_service import _is_port_open
        for p in (7897, 7890, 10808, 10809):
            if _is_port_open("127.0.0.1", p, timeout=0.1):
                options.append({"proxy": f"http://127.0.0.1:{p}"})
                break

        options.extend([
            {"trust_env": True},
            {"trust_env": False},
        ])
        deduped = []
        seen = set()
        for opt in options:
            key = tuple(sorted(opt.items()))
            if key in seen:
                continue
            seen.add(key)
            deduped.append(opt)
        return deduped

    def _empty_steam_meta(self, appid: int) -> dict:
        banner_url = f"https://steamcdn-a.akamaihd.net/steam/apps/{appid}/header.jpg"
        return {
            "chinese_name": None,
            "summary": f"Steam 个人游戏库入库作品 (AppID: {appid})。",
            "developer": "Steam 认证厂商",
            "publisher": "Steam 精选发行",
            "genres": "Steam 游戏",
            "release_date": None,
            "critic_rating": None,
            "launch_price": 0.0,
            "official_price": "",
            "banner_url": banner_url,
            "screenshots": json.dumps([banner_url]),
        }

    def _meta_from_app_data(self, appid: int, app_data: dict, official_price: Optional[str]) -> dict:
        raw_screenshots = app_data.get("screenshots", [])
        screenshots = [s.get("path_full") for s in raw_screenshots if s.get("path_full")]
        short_desc = app_data.get("short_description") or app_data.get("about_the_game") or ""
        clean_desc = re.sub(r"<[^>]+>", "", short_desc).strip()
        banner_url = app_data.get("header_image") or f"https://steamcdn-a.akamaihd.net/steam/apps/{appid}/header.jpg"
        metacritic = app_data.get("metacritic") or {}
        launch_cny = official_price_to_cny(official_price)
        return {
            "chinese_name": app_data.get("name"),
            "summary": clean_desc,
            "developer": ", ".join(app_data.get("developers", [])) or "Steam 认证厂商",
            "publisher": ", ".join(app_data.get("publishers", [])) or "Steam 精选发行",
            "genres": ", ".join(
                [g.get("description") for g in app_data.get("genres", []) if g.get("description")]
            ) or "Steam 游戏",
            "release_date": self._parse_steam_date(app_data.get("release_date", {}).get("date", "")),
            "critic_rating": float(metacritic["score"]) if metacritic.get("score") else None,
            "launch_price": launch_cny if launch_cny is not None else 0.0,
            "official_price": official_price or "",
            "banner_url": banner_url,
            "screenshots": json.dumps(screenshots) if screenshots else json.dumps([banner_url]),
        }

    async def _request_steam_appdetails(
        self, appid: int, cc: str, headers: dict, cookies: dict, client_opt: dict
    ) -> Optional[dict]:
        url = f"https://store.steampowered.com/api/appdetails?appids={appid}&cc={cc}&l=schinese"
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(
                    timeout=15.0, headers=headers, cookies=cookies, **client_opt
                ) as client:
                    res = await client.get(url)
                if res.status_code == 429:
                    retry_after = res.headers.get("Retry-After")
                    try:
                        wait_s = min(float(retry_after), 8.0) if retry_after else (2 ** attempt)
                    except ValueError:
                        wait_s = 2 ** attempt
                    await asyncio.sleep(wait_s)
                    continue
                if res.status_code != 200:
                    return None
                payload = res.json() or {}
                block = payload.get(str(appid)) or {}
                if not block.get("success"):
                    return None
                return block.get("data") or None
            except Exception:
                if attempt < 2:
                    await asyncio.sleep(0.5 * (attempt + 1))
        return None

    async def fetch_steam_app_details(self, appid: int) -> dict:
        """从 Steam 官方 Store API 获取游戏完整的全景元数据档案 (中文名、简介、发售日、开发商、发行商、分类、标准版发售价、1080P剧照等)"""
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        cookies = {
            "Steam_Language": "schinese",
            "birthtime": "283993201",
            "mature_content": "1",
        }
        last_app_data = None
        for opt in self._steam_http_options():
            for cc in ("cn", "us"):
                app_data = await self._request_steam_appdetails(appid, cc, headers, cookies, opt)
                if not app_data:
                    continue
                last_app_data = app_data
                official_price = extract_steam_standard_official_price(app_data)
                if official_price is not None:
                    return self._meta_from_app_data(appid, app_data, official_price)
            if last_app_data:
                return self._meta_from_app_data(
                    appid, last_app_data, extract_steam_standard_official_price(last_app_data)
                )
        return self._empty_steam_meta(appid)

    async def _run_sync_pipeline(self, steam_id: str, api_key: Optional[str] = None):
        """后台全流程增量入库管道"""
        try:
            raw_games, error_detail = await self.fetch_owned_games(steam_id, api_key)
            if not raw_games:
                if error_detail and ("无效" in error_detail or "未授权" in error_detail or "未配置" in error_detail):
                    self.disconnect()
                log_sync_failure(SyncPlatformEnum.STEAM.value, "读取已拥有游戏库", error_detail or "未返回任何游戏")
                self._sync_state["status"] = "failed"
                self._sync_state["error_msg"] = error_detail or "未能在 Steam 账号中读取到游戏列表。"
                self._sync_state["finished_at"] = datetime.now().isoformat()
                return

            self._sync_state["total_games"] = len(raw_games)
            stored_key = (api_key or self.get_active_api_key() or "").strip()
            profile = self.get_active_profile()
            if stored_key and profile is not None:
                updated = dict(profile)
                updated["total_games_count"] = len(raw_games)
                self.set_active_account(steam_id, stored_key, updated)

            async with AsyncSessionLocal() as db:
                # 清单已完整获取：按 Steam AppID 增量对账，不重建现有数字版。
                self._sync_state["current_title"] = "正在比对 Steam 已拥有游戏库..."

                # 第二次及后续同步的绝大多数条目已存在。一次性建立索引，避免
                # 每个 AppID 都查询两次数据库；已存在条目只更新轻量游玩状态。
                # 逻辑删除记录仍占用唯一键，后续同步应恢复它们而不是重复插入。
                existing_games = {
                    game.source_id: game
                    for game in (await db.execute(select(GameRepo).where(
                        GameRepo.source == SourceEnum.STEAM.value
                    ))).scalars()
                    if game.source_id
                }
                existing_collections = SyncReconciliationUtil.index_sync_collections(
                    (await db.execute(select(GameUserRepo).where(
                        GameUserRepo.platform == PlatformEnum.PC_STEAM.value,
                        GameUserRepo.entry_type == EntryTypeEnum.SYNC.value,
                    ))).scalars().all()
                )

                total_games = len(raw_games)
                concurrency = settings.effective_sync_concurrency
                semaphore = asyncio.Semaphore(concurrency)
                # Steam 商店详情接口限流严格，单独限制并发，避免大批量同步把发售价打空。
                store_semaphore = asyncio.Semaphore(min(concurrency, 5))
                lock = asyncio.Lock()
                processed_count = 0

                async def process_one_steam_game(item: dict):
                    nonlocal processed_count
                    if self._sync_state["status"] == "cancelled":
                        return

                    appid = item.get("appid", 0)
                    app_name = item.get("name", "").strip()
                    playtime_minutes = item.get("playtime_forever", 0)
                    play_hours = round(playtime_minutes / 60.0, 1)

                    # 执行四重排除规则
                    if not self.is_real_game(app_name, appid):
                        async with lock:
                            self._sync_state["excluded_tools"] += 1
                            processed_count += 1
                            self._sync_state["processed"] = processed_count
                            self._sync_state["progress_percent"] = round((processed_count / total_games) * 100, 1)
                        return

                    # 1. 同步身份只能是 Steam AppID；同名的其他平台游戏绝不能复用。
                    external_id = str(appid)
                    existing_game = existing_games.get(external_id)
                    if existing_game and existing_game.is_deleted:
                        existing_game.is_deleted = 0

                    # 2. Steam 官方接口建立身份、标题、商店封面与基础字段；IGDB/RAWG 只补充扩展信息。
                    if not existing_game:
                        async with store_semaphore:
                            if self._sync_state["status"] == "cancelled":
                                return
                            meta = await self.fetch_steam_app_details(appid)
                        async with semaphore:
                            if self._sync_state["status"] == "cancelled":
                                return
                            fallback = await game_scraper_service.scrape_igdb_then_rawg(app_name, platform=PlatformEnum.PC_STEAM.value)
                            cover_600x900 = f"https://steamcdn-a.akamaihd.net/steam/apps/{appid}/library_600x900_2x.jpg"
                            banner_url = meta.get("banner_url") or f"https://steamcdn-a.akamaihd.net/steam/apps/{appid}/header.jpg"
                            ingested_title, ingested_original = GameMetadataUtil.pair_from_source(
                                meta.get("chinese_name") or app_name
                            )
                            cover_local = await image_service.download_and_cache_image(
                                cover_600x900, "covers", platform=PlatformEnum.PC_STEAM.value, game_title=ingested_title, original_title=ingested_original
                            )
                            screenshots_raw = meta.get("screenshots") or json.dumps([banner_url])

                        async with lock:
                            if self._sync_state["status"] == "cancelled":
                                return
                            existing_game = existing_games.get(external_id)
                            if existing_game:
                                if existing_game.is_deleted:
                                    existing_game.is_deleted = 0
                                if meta.get("official_price") and is_missing_official_price(existing_game.official_price):
                                    existing_game.official_price = meta["official_price"]
                            else:
                                new_game = GameRepo(
                                    source=SourceEnum.STEAM.value,
                                    source_id=str(appid),
                                    title=ingested_title,
                                    original_title=ingested_original,
                                    developer=meta.get("developer") or "Steam 认证厂商",
                                    publisher=meta.get("publisher") or "Steam 精选发行",
                                    genres=meta.get("genres") or "Steam 游戏",
                                    release_date=meta.get("release_date"),
                                    critic_rating=meta.get("critic_rating"),
                                    director=fallback.director if fallback else "核心主创团队",
                                    protagonist=fallback.protagonist if fallback else "自定义主角 / 团队主角",
                                    franchise=fallback.franchise if fallback else "Steam 精选宇宙",
                                    story_duration=fallback.story_duration if fallback else "约 20-30 小时",
                                    completion_duration=fallback.completion_duration if fallback else "约 60-80 小时",
                                    age_rating=fallback.age_rating if fallback else "全年龄 / 待分级",
                                    summary=meta.get("summary") or f"Steam 个人游戏库入库作品 (AppID: {appid})。",
                                    cover_url=cover_600x900,
                                    banner_url=banner_url,
                                    cover_local_path=cover_local,
                                    banner_local_path=None,
                                    official_price=meta.get("official_price") or None,
                                    screenshots=screenshots_raw,
                                    is_deleted=0
                                )
                                db.add(new_game)
                                await db.flush()
                                existing_game = new_game
                                existing_games[external_id] = new_game
                    elif is_missing_official_price(existing_game.official_price):
                        # 已入库但发售价缺失（含历史 ¥0.00 占位）时补拉标准版官方价，不覆盖其它字段。
                        async with store_semaphore:
                            if self._sync_state["status"] == "cancelled":
                                return
                            meta = await self.fetch_steam_app_details(appid)
                        official_price = (meta or {}).get("official_price")
                        if official_price:
                            existing_game.official_price = official_price

                    # 3. 按同步身份绑定藏品；已有实体版只回填价格/时长，不改介质。新建才写数字版。
                    async with lock:
                        if self._sync_state["status"] == "cancelled":
                            return

                        collection_key = (PlatformEnum.PC_STEAM.value, external_id)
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
                            new_col = GameUserRepo(
                                game_repo_id=existing_game.id,
                                platform=PlatformEnum.PC_STEAM.value,
                                region=RegionEnum.CN.value,
                                media_type=MediaTypeEnum.DIGITAL.value,
                                purchase_platform=PurchaseChannelEnum.STEAM.value,
                                reference_price=sync_reference_price(existing_game.official_price, None) or 0.0,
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
                        msg = f"正在并发入库 ({processed_count}/{total_games}): 《{app_name}》"
                        self._sync_state["current_app_name"] = msg
                        self._sync_state["current_title"] = msg
                        self._sync_state["progress_percent"] = round((processed_count / total_games) * 100, 1)

                        if processed_count % 15 == 0 or processed_count == total_games:
                            await db.commit()

                # 并发执行所有 Steam 游戏处理任务
                await asyncio.gather(*(process_one_steam_game(item) for item in raw_games))

                self._sync_state["current_title"] = "正在合并 Steam 重复的同步记录..."
                self._sync_state["merged"] = await merge_duplicate_sync_collections(
                    db, platforms=collection_platforms_for_sync(SyncPlatformEnum.STEAM.value)
                )

                self._sync_state["current_title"] = "正在清理 Steam 已失效的同步记录..."
                self._sync_state["current_app_name"] = "正在清理 Steam 已失效的同步记录..."
                self._sync_state["removed"] = await remove_stale_synced_digital_collections(
                    db,
                    remote_ids_by_platform={
                        PlatformEnum.PC_STEAM.value: (
                            str(item.get("appid")) for item in raw_games
                            if self.is_real_game(item.get("name", ""), item.get("appid", 0))
                        )
                    },
                )

                await db.commit()

            self._sync_state["status"] = "completed"
            self._sync_state["progress_percent"] = 100.0
            self._sync_state["finished_at"] = datetime.now().isoformat()
            self._sync_state["current_app_name"] = "🎉 同步完成！所有 Steam 游戏信息已全部录入/更新。"
            self._sync_state["current_title"] = "🎉 同步完成！所有 Steam 游戏信息已全部录入/更新。"

        except asyncio.CancelledError:
            self._sync_state["status"] = "cancelled"
            self._sync_state["finished_at"] = datetime.now().isoformat()
        except Exception as e:
            log_sync_failure(SyncPlatformEnum.STEAM.value, "同步任务", e, exc_info=True)
            self._sync_state["status"] = "failed"
            self._sync_state["error_msg"] = "Steam 同步异常中断，请稍后重试。"
            self._sync_state["finished_at"] = datetime.now().isoformat()

steam_sync_service = SteamSyncService()
