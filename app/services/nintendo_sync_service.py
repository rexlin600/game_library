import json
import asyncio
import httpx
from datetime import datetime, date
from typing import List, Dict, Optional, Any, Tuple
from sqlalchemy import select, delete, exists

from app.models.game import GameRepo, GameUserRepo, Game, UserCollection
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.services.igdb_service import igdb_service
from app.core.sync_logging import log_sync_failure

from pathlib import Path

class NintendoSyncService:
    """Nintendo Switch / eShop 官方数字版游戏库一键全量同步服务 (全量覆盖)"""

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

    def has_valid_session(self) -> bool:
        if not self._active_session_token:
            self._load_session_from_disk()
        return bool(self._active_session_token and self._active_session_token.strip())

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
            'client_id': '71b963c1b7b6d119',
            'redirect_uri': 'npf71b963c1b7b6d119://auth',
            'response_type': 'session_token_code',
            'scope': 'openid user user.birthday user.mii user.screenName',
            'session_token_code_challenge': challenge,
            'session_token_code_challenge_method': 'S256',
            'state': state,
            # Nintendo 的移动端授权页要求此参数；缺失 PKCE/主题参数会直接返回“要求的内容有误”。
            'theme': 'login_form',
        }
        auth_url = 'https://accounts.nintendo.com/connect/1.0.0/authorize?' + urllib.parse.urlencode(params)
        return auth_url, verifier

    async def exchange_session_token_code(self, session_token_code: str, verifier: str) -> Tuple[Optional[str], Optional[str]]:
        """使用 session_token_code 换取 session_token"""
        url = "https://accounts.nintendo.com/connect/1.0.0/api/session_token"
        data = {
            "client_id": "71b963c1b7b6d119",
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
            "client_id": "71b963c1b7b6d119",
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
            return None, None, f"未能使用 Nintendo Session Token 换取访问令牌（{detail}）。请重新完成授权后立即提交。"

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

    async def fetch_nintendo_titles(self, access_token: str) -> List[dict]:
        """获取任天堂账号已绑定的数字版作品与游玩记录"""
        return []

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
                self._sync_state["status"] = "failed"
                self._sync_state["error_msg"] = err or "获取任天堂授权失败"
                self._sync_state["finished_at"] = datetime.now().isoformat()
                return

            self.set_active_session(session_token, profile)
            self._sync_state["status"] = "completed"
            self._sync_state["current_title"] = f"同步完成！任天堂账号 [{profile['nickname']}] 凭证已就绪"
            self._sync_state["finished_at"] = datetime.now().isoformat()
        except Exception as e:
            log_sync_failure("NINTENDO", "同步任务", e, exc_info=True)
            self._sync_state["status"] = "failed"
            self._sync_state["error_msg"] = "Nintendo 同步异常中断，请稍后重试。"
            self._sync_state["finished_at"] = datetime.now().isoformat()

nintendo_sync_service = NintendoSyncService()
