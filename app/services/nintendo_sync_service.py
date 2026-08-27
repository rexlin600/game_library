import json
import asyncio
import httpx
import re
import unicodedata
from datetime import datetime, date
from typing import List, Dict, Optional, Any, Tuple
from sqlalchemy import select, delete, exists

from app.models.game import GameRepo, GameUserRepo, Game, UserCollection
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.services.igdb_service import igdb_service
from app.services.image_service import image_service
from app.services.price_service import (
    is_missing_official_price,
    sync_reference_price,
    usable_official_price,
)
from app.services.store_price_service import resolve_official_store_price
from app.services.sync_reconciliation import (
    index_sync_collections,
    remove_stale_synced_digital_collections,
)
from app.core.sync_logging import log_sync_failure

from pathlib import Path


def _title_match_key(value: Optional[str]) -> str:
    """用于把 Nintendo 活动记录回填到已有手动游戏的保守标题键。"""
    raw_value = re.sub(r"[™®©]", "", str(value or ""))
    normalized = unicodedata.normalize("NFKC", raw_value).lower()
    return re.sub(r"[^\w\u4e00-\u9fff]+", "", normalized)


class NintendoSyncService:
    """Nintendo Switch / eShop 官方数字版游戏库一键全量同步服务 (全量覆盖)"""

    # Nintendo Store / My Nintendo App 的 OAuth 客户端。它签发的令牌可读取
    # play_histories；授权、授权码兑换和令牌兑换必须始终使用同一客户端。
    authorization_client_id = "5c38e31cd085304b"
    authorization_redirect_uri = f"npf{authorization_client_id}://auth"

    def __init__(self):
        self._sync_task: Optional[asyncio.Task] = None
        self._active_session_token: Optional[str] = None
        self._active_profile: Optional[dict] = None
        self._sync_state = {
            "status": "idle",
            "progress_percent": 0.0,
            "total_games": 0,
            "processed": 0,
            "new_added": 0,
            "updated": 0,
            "unchanged": 0,
            "removed": 0,
            "excluded_tools": 0,
            "current_title": "",
            "error_msg": "",
            "started_at": None,
            "finished_at": None
        }
        self._load_session_from_disk()

    @property
    def _session_file(self) -> Path:
        return Path(settings.STORAGE_DIR) / "nintendo_session.json"

    def _load_session_from_disk(self):
        try:
            if self._session_file.exists():
                with open(self._session_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._active_session_token = data.get("session_token")
                    self._active_profile = data.get("profile")
        except Exception:
            pass

    def _save_session_to_disk(self):
        try:
            self._session_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self._session_file, "w", encoding="utf-8") as f:
                json.dump({
                    "session_token": self._active_session_token,
                    "profile": self._active_profile
                }, f, ensure_ascii=False)
        except Exception:
            pass

    def _clear_session_from_disk(self):
        try:
            if self._session_file.exists():
                self._session_file.unlink()
        except Exception:
            pass

    @staticmethod
    def _session_token_is_expired(token: Optional[str]) -> bool:
        """本地检查 Nintendo session_token JWT 是否过期；无法解析视为无效。"""
        raw = (token or "").strip()
        if not raw:
            return True
        try:
            import base64
            import time

            parts = raw.split(".")
            if len(parts) < 2:
                return True
            payload = parts[1] + "=" * (-len(parts[1]) % 4)
            data = json.loads(base64.urlsafe_b64decode(payload))
            exp = data.get("exp")
            if exp is None:
                return True
            return int(exp) <= int(time.time())
        except Exception:
            return True

    def has_valid_session(self) -> bool:
        if not self._active_session_token:
            self._load_session_from_disk()
        token = (self._active_session_token or "").strip()
        if not token:
            return False
        if self._session_token_is_expired(token):
            self.disconnect()
            return False
        return True

    def set_active_session(self, session_token: str, profile: Optional[dict] = None):
        self._active_session_token = session_token.strip() if session_token else None
        self._active_profile = profile
        self._save_session_to_disk()

    def disconnect(self):
        self._active_session_token = None
        self._active_profile = None
        self._clear_session_from_disk()

    def get_active_profile(self) -> Optional[dict]:
        if not self._active_profile:
            self._load_session_from_disk()
        return self._active_profile

    def get_sync_state(self) -> dict:
        return self._sync_state.copy()

    def cancel_sync(self):
        if self._sync_task and not self._sync_task.done():
            self._sync_task.cancel()
            self._sync_state["status"] = "cancelled"
            self._sync_state["finished_at"] = datetime.now().isoformat()
            self._sync_state["current_title"] = "用户已取消同步任务"

    def _get_http_clients_options(self) -> List[dict]:
        """按显式代理、环境代理、直连的顺序提供网络回退方案。"""
        import socket
        from urllib.parse import urlsplit, urlunsplit

        def _is_port_open(host: str, port: int, timeout: float = 0.2) -> bool:
            try:
                with socket.create_connection((host, port), timeout=timeout):
                    return True
            except Exception:
                return False

        configured_proxy = settings.effective_proxy_url
        is_docker = Path("/.dockerenv").exists() or Path("/run/.containerenv").exists()
        if configured_proxy and is_docker:
            parsed = urlsplit(configured_proxy)
            if parsed.hostname in {"127.0.0.1", "localhost", "::1"}:
                host = "host.docker.internal"
                netloc = f"{host}:{parsed.port}" if parsed.port else host
                if parsed.username:
                    auth = parsed.username
                    if parsed.password:
                        auth += f":{parsed.password}"
                    netloc = f"{auth}@{netloc}"
                configured_proxy = urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))

        options: List[dict] = []
        if configured_proxy:
            parsed = urlsplit(configured_proxy)
            if not parsed.port or _is_port_open(parsed.hostname or "127.0.0.1", parsed.port):
                options.append({"proxy": configured_proxy})

        # 本地常见代理端口自动探测回退
        for port in (7897, 7890, 10808, 10809, 8080):
            if _is_port_open("127.0.0.1", port):
                p_url = f"http://127.0.0.1:{port}"
                if not any(opt.get("proxy") == p_url for opt in options):
                    options.append({"proxy": p_url})

        # 环境代理与直连回退
        options.extend([{"trust_env": True}, {"trust_env": False}])
        return options

    @staticmethod
    def _nintendo_error_detail(response: httpx.Response) -> str:
        """将 Nintendo OAuth 的失败响应压缩成可展示的诊断信息，不暴露凭据。"""
        try:
            payload = response.json()
            message = payload.get("error_description") or payload.get("error") or json.dumps(payload, ensure_ascii=False)
        except (ValueError, json.JSONDecodeError):
            message = response.text.strip().replace("\n", " ")[:180]
        return f"HTTP {response.status_code}{f'：{message}' if message else ''}"

    def generate_auth_url(self) -> Tuple[str, str]:
        """生成任天堂官方 OAuth 授权链接及 PKCE verifier"""
        import os, base64, hashlib, urllib.parse
        verifier = base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip('=')
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        state = base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip('=')
        
        params = {
            'client_id': self.authorization_client_id,
            'redirect_uri': self.authorization_redirect_uri,
            'response_type': 'session_token_code',
            # 这是 Nintendo Store 客户端登记的 scope；使用 Switch Online 的
            # birthday / screenName scope 会导致 Nintendo 登录页提示“要求无效”。
            'scope': 'openid user user.mii user.email user.links[].id',
            'session_token_code_challenge': challenge,
            'session_token_code_challenge_method': 'S256',
            'state': state,
            # Nintendo 的移动端授权页要求此参数；缺失 PKCE/主题参数会直接返回“要求的内容有误”。
            'theme': 'login_form',
        }
        auth_url = 'https://accounts.nintendo.com/connect/1.0.0/authorize?' + urllib.parse.urlencode(params)
        parsed = urllib.parse.urlparse(auth_url)
        query = urllib.parse.parse_qs(parsed.query)
        if (
            parsed.scheme != "https"
            or parsed.netloc != "accounts.nintendo.com"
            or parsed.path != "/connect/1.0.0/authorize"
            or query.get("client_id") != [self.authorization_client_id]
            or query.get("redirect_uri") != [self.authorization_redirect_uri]
            or query.get("response_type") != ["session_token_code"]
            or query.get("scope") != ["openid user user.mii user.email user.links[].id"]
            or query.get("session_token_code_challenge_method") != ["S256"]
        ):
            raise RuntimeError("Nintendo 授权链接生成校验失败")
        return auth_url, verifier

    async def exchange_session_token_code(self, session_token_code: str, verifier: str) -> Tuple[Optional[str], Optional[str]]:
        """使用 session_token_code 换取 session_token"""
        url = "https://accounts.nintendo.com/connect/1.0.0/api/session_token"
        data = {
            "client_id": self.authorization_client_id,
            "session_token_code": session_token_code.strip(),
            "session_token_code_verifier": verifier.strip()
        }
        headers = {
            # Nintendo 会校验此 OAuth 流程的客户端特征；普通 Web/自定义 UA 会被拒绝。
            "User-Agent": "OnlineLounge/1.10.0 NASDKAPI Android",
            "Accept-Language": "en-US",
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        }
        errors: List[str] = []
        for opt in self._get_http_clients_options():
            try:
                async with httpx.AsyncClient(timeout=10.0, **opt) as client:
                    res = await client.post(url, data=data, headers=headers)
                    if res.status_code == 200:
                        payload = res.json()
                        st = payload.get("session_token")
                        if st:
                            return st, None
                    errors.append(self._nintendo_error_detail(res))
            except Exception as e:
                errors.append(f"网络请求失败：{type(e).__name__}")
        detail = errors[-1] if errors else "无响应"
        return None, f"未能换取 Nintendo Session Token（{detail}）。请重新完成授权后立即提交。"

    async def exchange_session_token(self, session_token: str) -> Tuple[Optional[str], Optional[dict], Optional[str]]:
        """使用 Session Token 换取 Nintendo Account Access Token 及个人信息"""
        token_url = "https://accounts.nintendo.com/connect/1.0.0/api/token"
        data = {
            # session_token 与授权码一样绑定到签发它的 OAuth 客户端；必须与
            # generate_auth_url / exchange_session_token_code 保持一致，否则
            # Nintendo 会返回 "The provided grant is invalid"。
            "client_id": self.authorization_client_id,
            "session_token": session_token.strip(),
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer-session-token"
        }
        access_token = None
        errors: List[str] = []
        for opt in self._get_http_clients_options():
            try:
                async with httpx.AsyncClient(timeout=8.0, **opt) as client:
                    # 官方 Android 客户端以 JSON 请求 token；少数网络出口会按旧端点行为
                    # 要求表单，因此两种兼容格式均尝试一次。
                    attempts = (
                        ("json", {"User-Agent": "Dalvik/2.1.0 (Linux; U; Android 14; Pixel 7a Build/UQ1A.240105.004)", "Accept": "application/json", "Accept-Language": "en-US", "Content-Type": "application/json"}),
                        ("form", {"User-Agent": "OnlineLounge/1.10.0 NASDKAPI Android", "Accept": "application/json", "Accept-Language": "en-US", "Content-Type": "application/x-www-form-urlencoded"}),
                    )
                    for payload_format, headers in attempts:
                        request_args = {"json": data} if payload_format == "json" else {"data": data}
                        res = await client.post(token_url, headers=headers, **request_args)
                        if res.status_code == 200:
                            payload = res.json()
                            access_token = payload.get("access_token")
                            if access_token:
                                break
                        errors.append(self._nintendo_error_detail(res))
                    if access_token:
                        break
            except Exception as e:
                errors.append(f"网络请求失败：{type(e).__name__}")

        if not access_token:
            detail = errors[-1] if errors else "无响应"
            return None, None, (
                "Nintendo 授权会话无法读取游戏活动（"
                f"{detail}）。请重新连接 Nintendo Account 后再同步游玩时长。"
            )

        # 获取个人信息
        user_url = "https://api.accounts.nintendo.com/2.0.0/users/me"
        user_headers = {
            "Authorization": f"Bearer {access_token}",
            "User-Agent": "OnlineLounge/1.10.0 NASDKAPI Android",
            "Accept": "application/json",
            "Accept-Language": "en-US",
        }
        profile = {"nickname": "Nintendo 玩家", "user_id": "me", "country": "HK", "avatar_url": ""}
        
        for opt in self._get_http_clients_options():
            try:
                async with httpx.AsyncClient(timeout=6.0, headers=user_headers, **opt) as client:
                    res = await client.get(user_url)
                    if res.status_code == 200:
                        u_data = res.json()
                        profile["nickname"] = u_data.get("nickname") or u_data.get("screen_name") or "Nintendo 玩家"
                        profile["user_id"] = u_data.get("id") or u_data.get("account_id") or "me"
                        profile["country"] = u_data.get("country", "JP")
                        avatar = u_data.get("iconUri") or ""
                        if not avatar:
                            mii = u_data.get("mii")
                            if isinstance(mii, dict):
                                avatar = mii.get("image_url") or mii.get("store_url") or mii.get("image_uri") or ""
                            elif isinstance(mii, str) and mii.startswith("http"):
                                avatar = mii
                        if not avatar:
                            avatar = u_data.get("image_uri") or u_data.get("avatar_url") or u_data.get("profile_image_url") or ""
                        profile["avatar_url"] = avatar
                        self.set_active_session(session_token, profile)
                        break
            except Exception:
                continue

        return access_token, profile, None

    async def fetch_nintendo_titles(self, access_token: str) -> Tuple[List[dict], Optional[str]]:
        """读取 Nintendo Account 的完整游玩记录，``totalPlayedMinutes`` 为官方分钟数。"""
        endpoint = "https://app-api.znej.nintendo.com/api/v2.0/users/me/play_histories"
        network_errors: List[str] = []
        last_error: Optional[str] = None
        
        # Nintendo API 要求 gentry-locale 传 ja-JP, en-US 等支持的区域代码（不能传 zh-CN，否则返回 400 Request validation failed）
        for locale in ("ja-JP", "en-US"):
            headers = {
                "Authorization": f"Bearer {access_token}",
                "User-Agent": "com.nintendo.znej/1.13.0 (Android/7.1.2)",
                "Accept": "application/json",
                "gentry-locale": locale,
            }
            for options in self._get_http_clients_options():
                route = options.get("proxy") or f"trust_env={options.get('trust_env')}"
                try:
                    async with httpx.AsyncClient(timeout=15.0, headers=headers, **options) as client:
                        response = await client.get(endpoint)
                    if response.status_code in (401, 403):
                        return [], "Nintendo 授权不包含游戏活动权限或已过期。请重新连接 Nintendo Account 后再同步。"
                    if response.status_code == 429:
                        return [], "Nintendo 游玩记录接口请求过于频繁，请稍后重试。"
                    if response.status_code == 400:
                        continue
                    if response.status_code != 200:
                        last_error = f"Nintendo 游玩记录接口返回 HTTP {response.status_code}"
                        continue
                    payload = response.json()
                    records = payload.get("playHistories", []) if isinstance(payload, dict) else []
                    if not isinstance(records, list):
                        return [], "Nintendo 游玩记录接口返回格式异常。"
                    return self._parse_play_histories(records), None
                except (httpx.HTTPError, ValueError) as exc:
                    last_error = type(exc).__name__
                    network_errors.append(f"{route}: {type(exc).__name__}")
        if network_errors:
            return [], (
                "无法连接 Nintendo 游玩记录接口（"
                + "；".join(network_errors[-3:])
                + "）。请检查 PROXY_URL；Docker 中请使用 host.docker.internal:代理端口，而非 127.0.0.1。"
            )
        return [], last_error or "无法连接 Nintendo 游玩记录接口，请检查网络后重试。"

    @staticmethod
    def _parse_play_histories(records: List[dict]) -> List[dict]:
        titles: List[dict] = []
        for record in records:
            if not isinstance(record, dict):
                continue
            title_id = str(record.get("titleId") or "").strip()
            title = str(record.get("titleName") or "").strip()
            if not title_id or not title:
                continue
            raw_platform = str(record.get("platform") or "Nintendo Switch")
            platform = "Nintendo Switch 2" if "2" in raw_platform else "Nintendo Switch"
            try:
                minutes = float(record.get("totalPlayedMinutes") or 0)
            except (TypeError, ValueError):
                minutes = 0.0
            titles.append({
                "id": title_id,
                "sync_id": f"{platform}:{title_id}",
                "title": title,
                "platform": platform,
                "image_url": str(record.get("imageUrl") or "").strip(),
                "play_hours": round(max(minutes, 0.0) / 60.0, 1),
                "first_played_at": record.get("firstPlayedAt"),
            })
        return titles

    async def start_sync_task(self, session_token: Optional[str] = None) -> dict:
        if self._sync_state["status"] == "running":
            return {"status": "already_running", "message": "已有 Nintendo 任务正在同步中"}

        target_token = (session_token or "").strip()
        if not target_token:
            return {"status": "error", "message": "请先在页面完成 Nintendo 一次性授权连接。"}

        self._sync_state = {
            "status": "running",
            "progress_percent": 0.0,
            "total_games": 0,
            "processed": 0,
            "new_added": 0,
            "updated": 0,
            "unchanged": 0,
            "removed": 0,
            "current_title": "正在验证 Nintendo Account 授权与个人档案...",
            "error_msg": "",
            "started_at": datetime.now().isoformat(),
            "finished_at": None
        }

        self._sync_task = asyncio.create_task(self._run_nintendo_sync_pipeline(target_token))
        return {"status": "started", "message": "任天堂数字版游戏库全量同步已在后台启动"}

    async def _run_nintendo_sync_pipeline(self, session_token: str):
        try:
            token, profile, err = await self.exchange_session_token(session_token)
            if err or not token:
                log_sync_failure("NINTENDO", "交换授权令牌", err or "未返回访问令牌")
                # Nintendo 返回 invalid_grant 代表 Session Token 已被撤销或过期；
                # 立即清理本地会话，避免前端继续把该平台展示为“已就绪”。
                error_text = (err or "").lower()
                if "invalid_grant" in error_text or "provided grant is invalid" in error_text:
                    self.disconnect()
                self._sync_state["status"] = "failed"
                self._sync_state["error_msg"] = err or "获取任天堂授权失败"
                self._sync_state["finished_at"] = datetime.now().isoformat()
                return

            self.set_active_session(session_token, profile)
            self._sync_state["current_title"] = "正在读取 Nintendo Switch 游玩记录..."
            titles, titles_error = await self.fetch_nintendo_titles(token)
            if titles_error:
                log_sync_failure("NINTENDO", "读取游玩记录", titles_error)
                self._sync_state.update(status="failed", error_msg=titles_error, finished_at=datetime.now().isoformat())
                return
            if not titles:
                self._sync_state.update(
                    status="failed",
                    error_msg="Nintendo 未返回任何游玩记录。请确认该账号的游戏活动可见，并至少启动过一款游戏。",
                    finished_at=datetime.now().isoformat(),
                )
                return

            self._sync_state["total_games"] = len(titles)
            async with AsyncSessionLocal() as db:
                existing_games = {
                    game.source_id: game
                    for game in (await db.execute(select(GameRepo).where(GameRepo.source == "NINTENDO"))).scalars()
                    if game.source_id
                }
                existing_collections = index_sync_collections(
                    (await db.execute(select(GameUserRepo).where(
                        GameUserRepo.platform.in_(["Nintendo Switch", "Nintendo Switch 2"]),
                        GameUserRepo.entry_type == "sync",
                    ))).scalars().all()
                )
                # 早期导入的 Switch 游戏为手动版本，没有 Nintendo 的 titleId。
                # 先按“同平台 + 标题（含原始标题）”精确匹配，避免同步后生成重复版本，
                # 并将官方游玩时长回填到该已有版本。
                manual_collections_by_title: Dict[Tuple[str, str], List[GameUserRepo]] = {}
                manual_rows = (await db.execute(
                    select(GameUserRepo, GameRepo)
                    .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
                    .where(
                        GameUserRepo.platform.in_(["Nintendo Switch", "Nintendo Switch 2"]),
                        GameUserRepo.entry_type != "sync",
                        GameUserRepo.is_deleted == 0,
                        GameRepo.is_deleted == 0,
                    )
                )).all()
                for manual_collection, manual_game in manual_rows:
                    for title_variant in (manual_game.title, manual_game.original_title):
                        title_key = _title_match_key(title_variant)
                        if title_key:
                            bucket = manual_collections_by_title.setdefault(
                                (manual_collection.platform, title_key), []
                            )
                            if all(item.id != manual_collection.id for item in bucket):
                                bucket.append(manual_collection)
                remote_ids_by_platform: Dict[str, List[str]] = {"Nintendo Switch": [], "Nintendo Switch 2": []}
                for index, item in enumerate(titles, 1):
                    if self._sync_state["status"] == "cancelled":
                        return
                    title = item["title"]
                    sync_id = item["sync_id"]
                    platform = item["platform"]
                    remote_ids_by_platform.setdefault(platform, []).append(sync_id)
                    self._sync_state.update(
                        processed=index,
                        progress_percent=round(index / len(titles) * 100, 1),
                        current_title=f"正在入库 ({index}/{len(titles)}): 《{title}》",
                    )
                    try:
                        async with db.begin_nested():
                            manual_matches = manual_collections_by_title.get(
                                (platform, _title_match_key(title)), []
                            )
                            if len(manual_matches) == 1:
                                manual_collection = manual_matches[0]
                                if item["play_hours"] > (manual_collection.play_hours or 0):
                                    manual_collection.play_hours = item["play_hours"]
                                    if manual_collection.status == "unplayed":
                                        manual_collection.status = "playing"
                                    self._sync_state["updated"] += 1
                                else:
                                    self._sync_state["unchanged"] += 1
                            else:
                                game = existing_games.get(sync_id)
                                if game and game.is_deleted:
                                    game.is_deleted = 0
                                if not game:
                                    try:
                                        metadata = await igdb_service.scrape_igdb_then_rawg(title, platform=platform)
                                    except Exception as scrape_error:
                                        log_sync_failure("NINTENDO", f"刮削《{title}》", scrape_error, exc_info=True)
                                        metadata = None
                                    try:
                                        store_price = await resolve_official_store_price(
                                            platform,
                                            [title, metadata.title if metadata else None, metadata.original_title if metadata else None],
                                            None,
                                        )
                                    except Exception as price_error:
                                        log_sync_failure("NINTENDO", f"询价《{title}》", price_error, exc_info=True)
                                        store_price = None
                                    cover_url = item["image_url"] or (metadata.cover_url if metadata else "")
                                    cover_local = await image_service.download_and_cache_image(
                                        cover_url, "covers", platform=platform, game_title=title, original_title=title
                                    )
                                    game = existing_games.get(sync_id)
                                    if game:
                                        if game.is_deleted:
                                            game.is_deleted = 0
                                    else:
                                        game = GameRepo(
                                            source="NINTENDO", source_id=sync_id,
                                            title=metadata.title if metadata else title,
                                            original_title=title,
                                            summary=metadata.summary if metadata else f"Nintendo Account 游玩记录 ({title})。",
                                            developer=metadata.developer if metadata else "Nintendo",
                                            publisher=metadata.publisher if metadata else "Nintendo",
                                            genres=metadata.genres if metadata else "Nintendo Switch 游戏",
                                            release_date=metadata.release_date if metadata else None,
                                            critic_rating=metadata.critic_rating if metadata else None,
                                            official_price=(
                                                store_price
                                                or usable_official_price(metadata.official_price if metadata else None)
                                            ),
                                            cover_url=cover_url,
                                            banner_url=metadata.banner_url if metadata else cover_url,
                                            cover_local_path=cover_local,
                                            banner_local_path=None,
                                            screenshots=metadata.screenshots if metadata else None,
                                            is_deleted=0,
                                        )
                                        db.add(game)
                                        await db.flush()
                                        existing_games[sync_id] = game
                                elif is_missing_official_price(game.official_price):
                                    try:
                                        store_price = await resolve_official_store_price(
                                            platform,
                                            [title, game.title, game.original_title],
                                            game.official_price,
                                        )
                                    except Exception as price_error:
                                        log_sync_failure("NINTENDO", f"询价《{title}》", price_error, exc_info=True)
                                        store_price = None
                                    if store_price:
                                        game.official_price = store_price

                                collection_key = (platform, sync_id)
                                collection = existing_collections.get(collection_key)
                                if collection and collection.is_deleted:
                                    collection.is_deleted = 0
                                    collection.game_repo_id = game.id
                                synced_price = sync_reference_price(
                                    game.official_price,
                                    collection.reference_price if collection else None,
                                )
                                if collection:
                                    if synced_price is not None:
                                        collection.reference_price = synced_price
                                    if item["play_hours"] > 0 and (not collection.play_hours or item["play_hours"] > collection.play_hours):
                                        collection.play_hours = item["play_hours"]
                                        collection.status = "playing"
                                        self._sync_state["updated"] += 1
                                    else:
                                        self._sync_state["unchanged"] += 1
                                else:
                                    collection = GameUserRepo(
                                        game_repo_id=game.id,
                                        platform=platform,
                                        region="全区",
                                        media_type="数字版",
                                        purchase_platform="Nintendo eShop",
                                        reference_price=synced_price if synced_price is not None else 0.0,
                                        purchase_currency="CNY",
                                        purchase_date=game.release_date or datetime.now().date(),
                                        status="playing" if item["play_hours"] > 0 else "unplayed",
                                        play_hours=item["play_hours"],
                                        entry_type="sync",
                                        sync_external_id=sync_id,
                                        is_deleted=0,
                                    )
                                    db.add(collection)
                                    existing_collections[collection_key] = collection
                                    self._sync_state["new_added"] += 1
                    except Exception as item_error:
                        log_sync_failure("NINTENDO", f"入库《{title}》", item_error, exc_info=True)
                        continue
                    if index % 10 == 0:
                        await db.commit()

                self._sync_state["current_title"] = "正在核对 Nintendo 同步记录..."
                self._sync_state["removed"] = await remove_stale_synced_digital_collections(
                    db, remote_ids_by_platform=remote_ids_by_platform, inventory_complete=True
                )
                await db.commit()
            self._sync_state.update(
                status="completed",
                current_title=f"Nintendo 账号 [{profile['nickname']}] 游戏库与游玩时长同步完成！",
                finished_at=datetime.now().isoformat(),
            )
        except Exception as e:
            log_sync_failure("NINTENDO", "同步任务", e, exc_info=True)
            self._sync_state["status"] = "failed"
            self._sync_state["error_msg"] = "Nintendo 同步异常中断，请稍后重试。"
            self._sync_state["finished_at"] = datetime.now().isoformat()

nintendo_sync_service = NintendoSyncService()
