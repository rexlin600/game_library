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

class XboxSyncService:
    """Xbox Live / Microsoft 官方数字版游戏库增量对账服务。"""

    def __init__(self):
        self._sync_task: Optional[asyncio.Task] = None
        self._cached_profile: Optional[dict] = None
        self._active_api_key: Optional[str] = None
        self._disconnected: bool = False
        self._last_attempt_time: float = 0.0
        self._sync_state = {
            "status": "idle",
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

    def set_active_session(self, api_key: str, profile: Optional[dict] = None):
        self._active_api_key = (api_key or "").strip()
        self._disconnected = False
        if profile:
            self._cached_profile = profile
            self._save_session_to_disk()

    def disconnect(self):
        self._active_api_key = None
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
        return Path(settings.STORAGE_DIR) / "xbox_session.json"

    def _load_session_from_disk(self):
        if self._disconnected:
            return
        try:
            if self._session_file.exists():
                with open(self._session_file, "r", encoding="utf-8") as f:
                    self._cached_profile = json.load(f)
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

    def get_cached_profile(self) -> Optional[dict]:
        return self._cached_profile

    async def get_or_fetch_profile_and_count(self, api_key: Optional[str] = None) -> Tuple[Optional[dict], int]:
        """获取 Xbox 玩家档案及游戏库真实数字版游戏总数"""
        import time
        if self._disconnected:
            return None, 0
        target_key = (api_key or self._active_api_key or settings.XBOX_API_KEY or "").strip()
        if not target_key:
            return None, 0

        if not self._cached_profile:
            self._load_session_from_disk()

        if self._cached_profile and "total_games_count" in self._cached_profile and "gamerscore" in self._cached_profile:
            return self._cached_profile, self._cached_profile.get("total_games_count", 0)

        now = time.time()
        if now - self._last_attempt_time < 60.0:
            return None, 0
        self._last_attempt_time = now

        profile, err = await self.fetch_xbox_account(target_key)
        if not profile:
            return None, 0

        try:
            titles, _ = await self.fetch_xbox_titles(target_key)
            total_count = len(titles)
            profile["total_games_count"] = total_count
            self._cached_profile = profile
            self._save_session_to_disk()
            return profile, total_count
        except Exception as e:
            print(f"[Xbox] fetch_xbox_titles count error: {e}")
            profile["total_games_count"] = 0
            self._cached_profile = profile
            self._save_session_to_disk()
            return profile, 0

    def get_sync_state(self) -> dict:
        return self._sync_state.copy()

    def cancel_sync(self):
        if self._sync_task and not self._sync_task.done():
            self._sync_task.cancel()
            self._sync_state["status"] = "cancelled"
            self._sync_state["finished_at"] = datetime.now().isoformat()
            self._sync_state["current_title"] = "用户已取消同步任务"

    def _get_http_clients_options(self) -> List[dict]:
        options = []
        if settings.effective_proxy_url:
            options.append({"proxy": settings.effective_proxy_url})
        options.extend([
            {"trust_env": True},
            {"proxy": "http://127.0.0.1:7897"},
            {"proxy": "http://127.0.0.1:7890"},
            {"trust_env": False}
        ])
        return options

    async def fetch_xbox_account(self, api_key: str) -> Tuple[Optional[dict], Optional[str]]:
        """验证 Xbox API Key 并获取玩家 Gamertag 和 XUID"""
        url = "https://api.xbl.io/v2/account"
        headers = {"X-Authorization": api_key, "User-Agent": "Mozilla/5.0", "Accept": "application/json"}
        
        for opt in self._get_http_clients_options():
            try:
                async with httpx.AsyncClient(timeout=10.0, headers=headers, **opt) as client:
                    res = await client.get(url)
                    if res.status_code == 200:
                        data = res.json()
                        api_code = data.get("code") if isinstance(data, dict) else None
                        if api_code in (401, 403):
                            return None, "Xbox API Key 无效、已过期或未绑定目标 Xbox 账号。请重新生成并配置 API Key。"
                        if api_code == 429:
                            return None, "Xbox API 请求过于频繁，请稍后再试。"
                        if api_code not in (None, 200):
                            return None, f"读取 Xbox 账号档案失败（OpenXBL API {api_code}）。"
                        content = data.get("content", data) if isinstance(data, dict) else None
                        profile_users = content.get("profileUsers", []) if isinstance(content, dict) else []
                        if not isinstance(profile_users, list) or not profile_users or not isinstance(profile_users[0], dict):
                            return None, "Xbox API 未返回账号档案。请检查 API Key 是否绑定了正确的 Xbox 账号。"
                        profile = profile_users[0]
                        if not profile.get("id"):
                            return None, "Xbox API 返回的账号档案不完整。请重新生成并配置 API Key。"
                        gamertag = profile.get("gamertag") or "Xbox玩家"
                        avatar_url = profile.get("avatar_url", "")
                        gamerscore = 0
                        location = ""
                        bio = ""
                        tier = ""
                        for setting in profile.get("settings", []):
                            sid = setting.get("id", "")
                            val = setting.get("value", "")
                            if sid in ("Gamertag", "ModernGamertag", "UniqueModernGamertag", "AppDisplayName"):
                                if sid == "Gamertag" or gamertag == "Xbox玩家":
                                    gamertag = val
                            elif sid in ("GameDisplayPicRaw", "PublicGamerpic", "Gamerpic", "AppDisplayPicRaw"):
                                if val and not avatar_url:
                                    avatar_url = val
                            elif sid == "Gamerscore":
                                try:
                                    gamerscore = int(val)
                                except (ValueError, TypeError):
                                    pass
                            elif sid == "Location":
                                location = str(val or "").strip()
                            elif sid == "Bio":
                                bio = str(val or "").strip()
                            elif sid == "AccountTier":
                                tier = str(val or "").strip()
                        return {
                            "xuid": profile.get("id", "me"),
                            "gamertag": gamertag,
                            "avatar_url": avatar_url,
                            "gamerscore": gamerscore,
                            "location": location,
                            "bio": bio,
                            "tier": tier,
                        }, None
            except Exception:
                continue
        return None, "未能通过 Xbox Live API 连接玩家账号。请检查 XBOX_API_KEY 配置。"

    def _clean_title_for_search(self, raw_name: str) -> str:
        """清理 Xbox 标题中的特殊平台修饰词，保证 IGDB 能够高精度匹配"""
        import re
        s = raw_name
        s = re.sub(r'[\(（](?:Xbox Series X\|S|Xbox One|Xbox 360|Xbox|Win10|Win|Windows|PC|逆转裁判123成步堂精选集)[\)）]', '', s, flags=re.I)
        s = re.sub(r'《|》|™|®', '', s)
        s = re.sub(r'(?:Xbox Series X\|S|Xbox One|Xbox)\s*版', '', s, flags=re.I)
        s = re.sub(r'(?:公开试玩|试玩版|体验版|Demo|Beta|Trial)', '', s, flags=re.I)
        return s.strip()

    def _is_garbage_or_demo(self, name: str) -> bool:
        """只过滤明确不是游戏本体的工具、运行库和服务端组件。"""
        t = name.lower()
        return any(k in t for k in [
            'dedicated server', '专用服务器', 'server tool', '服务器工具',
            'sdk', 'editor', 'mod tools', '创意工坊工具', 'benchmark', '性能测试',
            'redistributable', '运行库', 'anti-cheat', '反作弊', 'launcher', '启动器'
        ])

    async def fetch_xbox_titles(self, api_key: str) -> Tuple[List[dict], Optional[str]]:
        """获取 Xbox 账号中的游戏库历史与所有权列表，并保留请求失败原因。"""
        url = "https://api.xbl.io/v2/titles"
        headers = {"X-Authorization": api_key, "User-Agent": "Mozilla/5.0", "Accept": "application/json"}
        last_error: Optional[str] = None

        for opt in self._get_http_clients_options():
            try:
                async with httpx.AsyncClient(timeout=15.0, headers=headers, **opt) as client:
                    res = await client.get(url)
                    if res.status_code == 401 or res.status_code == 403:
                        return [], "Xbox API Key 无效、已过期或没有读取游戏历史的权限。"
                    if res.status_code == 429:
                        return [], "Xbox API 请求过于频繁，请稍后再试。"
                    if res.status_code != 200:
                        return [], f"读取 Xbox 游戏清单失败（OpenXBL HTTP {res.status_code}）。"

                    try:
                        data = res.json()
                    except (json.JSONDecodeError, ValueError):
                        return [], "Xbox 游戏清单接口返回了无法解析的数据，请稍后再试。"

                    api_code = data.get("code") if isinstance(data, dict) else None
                    if api_code in (401, 403):
                        return [], "Xbox API Key 无效、已过期或未绑定目标 Xbox 账号。请重新生成并配置 API Key。"
                    if api_code == 429:
                        return [], "Xbox API 请求过于频繁，请稍后再试。"
                    if api_code not in (None, 200):
                        return [], f"读取 Xbox 游戏清单失败（OpenXBL API {api_code}）。"

                    content = data.get("content", data) if isinstance(data, dict) else None
                    if not isinstance(content, dict) or "titles" not in content or not isinstance(content["titles"], list):
                        return [], "Xbox 游戏清单接口返回格式异常，请稍后再试。"

                    titles = content.get("titles", [])
                    play_minutes_by_title, stats_error = await self._fetch_xbox_play_minutes(
                        client, str(content.get("xuid") or ""), titles
                    )
                    if stats_error:
                        return [], stats_error
                    parsed = []

                    for t in titles:
                        if not isinstance(t, dict):
                            continue
                        name = t.get("name", "").strip()
                        if not name or t.get("type") in ["Application", "SystemApp"]:
                            continue
                        if self._is_garbage_or_demo(name):
                            continue

                        # 提取海报与时长
                        display_image = t.get("displayImage", "")
                        if not display_image and t.get("images"):
                            for img in t.get("images", []):
                                if img.get("type") in ["Poster", "BoxArt", "SuperHeroArt"]:
                                    display_image = img.get("url")
                                    break
                            if not display_image and len(t.get("images", [])) > 0:
                                display_image = t["images"][0].get("url", "")

                        # 时长与成就进度解析
                        play_hours = round(play_minutes_by_title.get(str(t.get("titleId") or ""), 0) / 60.0, 1)
                        stats = t.get("stats", {})
                        if play_hours == 0.0 and stats and "MinutesPlayed" in stats:
                            play_hours = round(stats["MinutesPlayed"] / 60.0, 1)

                        ach = t.get("achievement", {}) or {}
                        progress_pct = ach.get("progressPercentage", 0) or 0
                        gamerscore = ach.get("currentGamerscore", 0) or 0

                        parsed.append({
                            "title_id": t.get("titleId", ""),
                            "name": name,
                            "search_name": self._clean_title_for_search(name),
                            "display_image": display_image,
                            "official_price": official_price_text_from_payload(t),
                            "play_hours": play_hours,
                            "progress_pct": progress_pct,
                            "gamerscore": gamerscore,
                            "devices": t.get("devices", [])
                        })
                    return parsed, None
            except httpx.HTTPError as exc:
                last_error = str(exc)
                continue
            except Exception:
                return [], "读取 Xbox 游戏清单时发生未知错误，请稍后再试。"
        if last_error:
            return [], "未能连接到 Xbox 游戏清单接口，请检查网络或代理设置后重试。"
        return [], "未能读取 Xbox 游戏清单，请稍后再试。"

    async def _fetch_xbox_play_minutes(
        self, client: httpx.AsyncClient, xuid: str, titles: List[dict]
    ) -> Tuple[Dict[str, int], Optional[str]]:
        """批量读取 Xbox ``MinutesPlayed`` 统计，titleHistory 不会包含该字段。"""
        if not xuid:
            return {}, "Xbox 游戏清单未返回 XUID，无法读取游玩时长。"
        title_ids = [str(title.get("titleId") or "").strip() for title in titles if str(title.get("titleId") or "").strip()]
        result: Dict[str, int] = {}
        # OpenXBL 的统计接口一次请求携带多项统计；分批可避免超大账号触发网关限制。
        for start in range(0, len(title_ids), 50):
            batch = title_ids[start:start + 50]
            try:
                response = await client.post(
                    "https://api.xbl.io/v2/player/stats",
                    json={
                        "xuids": [xuid],
                        "stats": [{"name": "MinutesPlayed", "titleId": title_id} for title_id in batch],
                    },
                )
            except httpx.HTTPError:
                return {}, "无法连接 Xbox 游玩时长接口，请检查网络后重试。"
            if response.status_code in (401, 403):
                return {}, "Xbox API Key 无效、已过期或没有读取游玩统计的权限。"
            if response.status_code == 429:
                return {}, "Xbox 游玩时长接口请求过于频繁，请稍后重试。"
            if response.status_code != 200:
                return {}, f"读取 Xbox 游玩时长失败（OpenXBL HTTP {response.status_code}）。"
            try:
                payload = response.json()
                content = payload.get("content", payload) if isinstance(payload, dict) else {}
                collections = content.get("statlistscollection", []) if isinstance(content, dict) else []
            except (ValueError, AttributeError):
                return {}, "Xbox 游玩时长接口返回格式异常。"
            for collection in collections:
                for stat in collection.get("stats", []) if isinstance(collection, dict) else []:
                    if not isinstance(stat, dict) or stat.get("name") != "MinutesPlayed":
                        continue
                    try:
                        minutes = int(float(stat.get("value") or 0))
                    except (TypeError, ValueError):
                        continue
                    title_id = str(stat.get("titleid") or stat.get("titleId") or "").strip()
                    if title_id and minutes >= 0:
                        result[title_id] = minutes
        return result, None

    def _extract_cny_price(self, price_str: Optional[str]) -> float:
        if not price_str:
            return 299.0
        import re
        # 1. 匹配人民币 ¥ 或 元
        m_rmb = re.search(r'(?:约\s*)?[¥￥]\s*([\d\.]+)', price_str) or re.search(r'([\d\.]+)\s*(?:元|RMB|CNY)', price_str, re.I)
        if m_rmb:
            try:
                return round(float(m_rmb.group(1)), 2)
            except Exception:
                pass
        # 2. 匹配港币 HKD (换算 ~0.92)
        m_hkd = re.search(r'([\d\.]+)\s*(?:HKD|港币|HK\$)', price_str, re.I) or re.search(r'(?:HKD|港币|HK\$)\s*([\d\.]+)', price_str, re.I)
        if m_hkd:
            try:
                return round(float(m_hkd.group(1)) * 0.92, 2)
            except Exception:
                pass
        # 3. 匹配美元 USD (换算 ~7.25)
        m_usd = re.search(r'\$\s*([\d\.]+)', price_str) or re.search(r'([\d\.]+)\s*USD', price_str, re.I)
        if m_usd:
            try:
                return round(float(m_usd.group(1)) * 7.25, 2)
            except Exception:
                pass
        return 299.0

    def _parse_release_date(self, date_val: Any) -> date:
        if isinstance(date_val, date):
            return date_val
        if isinstance(date_val, str) and len(date_val) >= 4:
            try:
                clean_s = date_val.strip()[:10]
                return date.fromisoformat(clean_s)
            except Exception:
                try:
                    parts = date_val.strip().split("-")
                    if len(parts) >= 1 and parts[0].isdigit() and len(parts[0]) == 4:
                        return date(int(parts[0]), 1, 1)
                except Exception:
                    pass
        return datetime.now().date()

    KNOWN_XGPU_KEYWORDS = [
        'forza', '极限竞速', 'halo', '光环', 'gears', '战争机器', 'starfield', '星空', 'sea of thieves', '盗贼之海',
        'grounded', '禁闭求生', 'hi-fi rush', 'hifi rush', '完美音浪', 'psychonaut', '意航员', 'age of empires', '帝国时代',
        'flight simulator', '模拟飞行', 'senua', 'hellblade', '地狱之刃', 'doom', '毁灭战士', 'fallout', '辐射',
        'elder scrolls', '上古卷轴', 'skyrim', 'wolfenstein', '德军总部', 'dishonored', '羞辱', 'deathloop', '死亡循环',
        'prey', '掠食', 'quake', '雷神之锤', 'lies of p', '匹诺曹', 'palworld', '幻兽帕鲁', 'persona', '女神异闻录',
        'monster hunter rise', '怪物猎人 崛起', 'atomic heart', '原子之心', 'dead cells', '死亡细胞',
        'slay the spire', '杀戮尖塔', 'hollow knight', '空洞骑士', 'cocoon', '茧', 'battlefield', '战地',
        'fifa', 'ea sports', 'madden', 'need for speed', '极品飞车', 'dead space', '死亡空间', 'mass effect', '质量效应',
        'star wars', '星球大战', 'it takes two', '双人成行', 'back 4 blood', '喋血复仇', 'wo long', '卧龙',
        'as dusk falls', '暮色降临', 'quantum break', '量子破碎', 'sunset overdrive', '日落过载', 'state of decay', '腐烂国度',
        'recore', 'ori', '奥日', 'minecraft', '我的世界', 'fable', '神鬼寓言', 'crackdown', '除暴战警',
        'killer instinct', '杀手本能', 'the lamplighters league', '分灯者联盟', 'stardew valley', '星露谷', 'far cry', '孤岛惊魂',
        'assassin', '刺客信条', 'yakuza', 'like a dragon', '人中之龙', 'phoenix wright', '逆转裁判', 'terraria', '泰拉瑞亚',
        'no man\'s sky', '无人深空', 'subnautica', '美丽水世界', '深海迷航', 'vampire survivors', '吸血鬼幸存者',
        'tunic', 'celeste', '蔚蓝', 'inside', 'limbo', '地狱边境', 'a plague tale', '瘟疫传说', 'chained echoes',
        'sea of stars', '星之海', 'bramble', '荆棘', 'jusant', '退潮', 'still wakes the deep', '熄灯沉眠',
        'flintlock', 'kunitsu-gami', '祇', 'valheim', '英灵神殿', 'party animals', '猛兽派对', 'plants vs', '植物大战僵尸',
        'prodeus', '普罗丢斯', 'road 96', '九十六号公路', 'solar ash', '太阳灰烬', 'spiritfarer', '灵魂摆渡者',
        'trek to yomi', '黄泉之路', 'watch dogs', '看门狗', '看門狗', 'the big con', '大盗', 'the bookwalker', '书行者',
        'the inner world', '内心世界', 'the texas chain saw', '德州电锯杀人狂', 'amnesia: the bunker', '失忆症：地堡',
        'planet of lana', '拉娜之星', 'ghost song', '幽灵之歌', 'death\'s door', '死亡之门', 'slayers x',
        'moonscars', '月痕', 'dordogne', '多尔多涅', 'battletoads', '忍者蛙', 'monster sanctuary', '怪物圣所',
        'exoprimal', '原始袭变', 'djmax', 'everspace', '永恒空间', 'overcooked', '胡闹厨房', 'moving out', '胡闹搬家',
        'sniper elite 5', '狙击精英5', 'teenage mutant ninja turtles', '忍者神龟', 'omori', 'blue fire'
    ]

    def is_game_pass(self, title: str, orig: str = "") -> bool:
        t = (title + " " + (orig or "")).lower()
        return any(k.lower() in t for k in self.KNOWN_XGPU_KEYWORDS)

    async def start_sync_task(self, api_key: Optional[str] = None) -> dict:
        if self._sync_state["status"] == "running":
            return {"status": "already_running", "message": "已有 Xbox 任务正在同步中"}

        target_key = api_key or settings.XBOX_API_KEY
        if not target_key:
            return {"status": "error", "message": "未配置 Xbox API 凭证。请在 .env 中设置 XBOX_API_KEY。"}

        self._sync_state = {
            "status": "running",
            "progress_percent": 0.0,
            "total_games": 0,
            "processed": 0,
            "new_added": 0,
            "updated": 0,
            "unchanged": 0,
            "removed": 0,
            "current_title": "正在验证 Xbox Live 授权与玩家档案...",
            "error_msg": "",
            "started_at": datetime.now().isoformat(),
            "finished_at": None
        }

        self._sync_task = asyncio.create_task(self._run_xbox_sync_pipeline(target_key))
        return {"status": "started", "message": "Xbox 数字版游戏库增量同步已在后台启动"}

    async def _run_xbox_sync_pipeline(self, api_key: str):
        try:
            account, err = await self.fetch_xbox_account(api_key)
            if err or not account:
                log_sync_failure("XBOX", "验证账号档案", err or "未返回账号档案")
                self._sync_state["status"] = "failed"
                self._sync_state["error_msg"] = err or "获取 Xbox 账号信息失败"
                self._sync_state["finished_at"] = datetime.now().isoformat()
                return

            titles, titles_error = await self.fetch_xbox_titles(api_key)
            if titles_error:
                log_sync_failure("XBOX", "读取游戏清单", titles_error)
                self._sync_state["status"] = "failed"
                self._sync_state["error_msg"] = titles_error
                self._sync_state["finished_at"] = datetime.now().isoformat()
                return
            if not titles:
                log_sync_failure("XBOX", "读取游戏清单", "未返回任何游戏")
                self._sync_state["status"] = "failed"
                self._sync_state["error_msg"] = "未能在该 Xbox 账号中读取到游戏清单。"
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
                # 以 Xbox Title ID 差异同步，不重建已存在的数字版记录。
                self._sync_state["current_title"] = "正在比对 Xbox 已拥有游戏库..."
                # 逻辑删除记录仍占用唯一键，后续同步应恢复它们而不是重复插入。
                existing_games = {
                    game.source_id: game
                    for game in (await db.execute(select(GameRepo).where(
                        GameRepo.source == "XBOX"
                    ))).scalars()
                    if game.source_id
                }
                existing_collections = index_sync_collections(
                    (await db.execute(select(GameUserRepo).where(
                        GameUserRepo.platform == "Xbox Series X|S",
                        GameUserRepo.entry_type == "sync",
                    ))).scalars().all()
                )

                async def process_one_title(item: dict):
                    nonlocal processed_count
                    if self._sync_state["status"] == "cancelled":
                        return

                    name = item["name"]
                    play_hours = item["play_hours"]
                    image_url = item["display_image"]
                    progress_pct = item.get("progress_pct", 0)
                    gamerscore = item.get("gamerscore", 0)
                    platform = "Xbox Series X|S"
                    external_id = str(item.get("title_id") or f"legacy:{name}")

                    # 1. Xbox Title ID 是唯一同步身份；绝不按标题或其他平台 ID 复用。
                    existing_game = existing_games.get(external_id)
                    if existing_game and existing_game.is_deleted:
                        existing_game.is_deleted = 0

                    # 2. 官方清单决定身份、标题和封面；商店标准版发售价优先于 IGDB 猜测价。
                    search_term = item.get("search_name") or name
                    if not existing_game:
                        async with store_semaphore:
                            if self._sync_state["status"] == "cancelled":
                                return
                            store_price = await resolve_official_store_price(
                                platform, [name, search_term], None
                            )
                        async with semaphore:
                            if self._sync_state["status"] == "cancelled":
                                return
                            scraped = await igdb_service.scrape_igdb_then_rawg(search_term, platform=platform)
                            cover_url = image_url or (scraped.cover_url if scraped else None)
                            banner_url = (scraped and scraped.banner_url) or image_url
                            cover_local = await image_service.download_and_cache_image(
                                cover_url, "covers", platform=platform, game_title=name, original_title=name
                            )
                            screenshots_raw = (scraped and scraped.screenshots) or json.dumps([image_url])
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
                                    # 刮削提供者不等于账户库来源；此处固定为 Xbox 身份空间。
                                    source="XBOX",
                                    source_id=external_id,
                                    title=name,
                                    original_title=name,
                                    developer=scraped.developer if scraped else "Xbox 认证厂商",
                                    publisher=scraped.publisher if scraped else "Xbox Game Studios",
                                    genres=scraped.genres if scraped else "Xbox 游戏",
                                    release_date=scraped.release_date if scraped else None,
                                    critic_rating=scraped.critic_rating if scraped else None,
                                    official_price=official_price,
                                    director=scraped.director if scraped else "核心主创团队",
                                    protagonist=scraped.protagonist if scraped else "自定义主角 / 团队主角",
                                    franchise=scraped.franchise if scraped else "独立世界观作品",
                                    story_duration=scraped.story_duration if scraped else "约 20-30 小时",
                                    completion_duration=scraped.completion_duration if scraped else "约 60-80 小时",
                                    age_rating=scraped.age_rating if scraped else "ESRB Teen (13+)",
                                    summary=scraped.summary if scraped else f"Xbox 官方数字版作品 ({name})。",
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
                                [name, search_term, existing_game.original_title],
                                existing_game.official_price,
                            )
                        if store_price:
                            existing_game.official_price = store_price

                    # 3. 按同步身份绑定藏品；已有实体版只回填价格/时长，不改介质。新建才写数字版。
                    is_xgp = self.is_game_pass(existing_game.title, existing_game.original_title or name)
                    col_channel = "Xbox Game Pass" if is_xgp else "Xbox Store"

                    # 判定游玩状态
                    item_status = "unplayed"
                    if progress_pct == 100:
                        item_status = "completed"
                    elif play_hours > 0 or gamerscore > 0 or progress_pct > 0:
                        item_status = "playing"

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
                                existing_col.status = item_status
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
                                status=item_status,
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

                self._sync_state["current_title"] = "正在清理 Xbox 已失效的同步记录..."
                self._sync_state["removed"] = await remove_stale_synced_digital_collections(
                    db,
                    remote_ids_by_platform={
                        "Xbox Series X|S": (
                            str(item.get("title_id") or f"legacy:{item.get('name', '')}") for item in titles
                        )
                    },
                )
                await db.commit()

            self._sync_state["status"] = "completed"
            self._sync_state["current_title"] = f"同步完成！共入库/更新 {self._sync_state['new_added'] + self._sync_state['updated']} 款数字版游戏"
            self._sync_state["finished_at"] = datetime.now().isoformat()
        except Exception as e:
            log_sync_failure("XBOX", "同步任务", e, exc_info=True)
            self._sync_state["status"] = "failed"
            self._sync_state["error_msg"] = "Xbox 同步异常中断，请稍后重试。"
            self._sync_state["finished_at"] = datetime.now().isoformat()

xbox_sync_service = XboxSyncService()
