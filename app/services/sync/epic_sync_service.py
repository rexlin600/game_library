import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import httpx
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.game import GameRepo, GameUserRepo
from app.common.consts import DEFAULT_CURRENCY, play_status_from_hours
from app.common.platforms import collection_platforms_for_sync
from app.common.enums import (
    EntryTypeEnum,
    MediaTypeEnum,
    PlatformEnum,
    PlayStatusEnum,
    PurchaseChannelEnum,
    RegionEnum,
    SourceEnum,
    SyncPlatformEnum,
)
from app.services.scrape.game_scraper import game_scraper_service
from app.services.common.image_service import image_service
from app.services.game.price_service import (
    official_price_text_from_payload,
    sync_reference_price,
    is_missing_official_price,
    usable_official_price,
)
from app.services.scrape.store_price_service import resolve_official_store_price
from app.services.sync.reconciliation import merge_duplicate_sync_collections, remove_stale_synced_digital_collections
from app.utils.game.metadata_util import GameMetadataUtil
from app.utils.sync.reconciliation_util import SyncReconciliationUtil
from app.core.sync_logging import log_sync_failure
from app.services.sync.session_store import sync_session_store


class EpicSyncService:
    """通过 Legendary 读取 Epic 已拥有库；凭据仅保存在持久化 storage 目录。"""

    platform = PlatformEnum.PC_EPIC.value
    command_timeout_seconds = 45

    def __init__(self):
        self._sync_task: Optional[asyncio.Task] = None
        self._sync_state = self._new_state()
        self._cached_profile: Optional[dict[str, Any]] = None
        self._cached_profile_error: Optional[str] = None
        self._cached_profile_time: float = 0.0

    @staticmethod
    def _new_state():
        return {"status": "idle", "progress_percent": 0.0, "total_games": 0,
                "processed": 0, "new_added": 0, "updated": 0, "unchanged": 0, "removed": 0, "current_title": "",
                "error_msg": "", "started_at": None, "finished_at": None}

    def get_sync_state(self):
        return self._sync_state.copy()

    def _env(self):
        config_dir = Path(settings.STORAGE_DIR) / "epic"
        config_dir.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env["XDG_CONFIG_HOME"] = str(config_dir)
        return env

    def _user_file(self) -> Path:
        return Path(settings.STORAGE_DIR) / "epic" / "legendary" / "user.json"

    @staticmethod
    def _count_assets_entries(assets_data: Any) -> int:
        if isinstance(assets_data, list):
            return len(assets_data)
        if isinstance(assets_data, dict):
            return sum(len(v) for v in assets_data.values() if isinstance(v, list))
        return 0

    @staticmethod
    def _count_games_in_list_payload(payload: list) -> int:
        count = 0
        for item in payload:
            if not isinstance(item, dict) or item.get("is_dlc"):
                continue
            if str(item.get("app_title") or "").strip():
                count += 1
        return count

    def _count_assets_from_disk(self) -> int:
        assets_file = Path(settings.STORAGE_DIR) / "epic" / "legendary" / "assets.json"
        if not assets_file.exists():
            return 0
        try:
            with open(assets_file, "r", encoding="utf-8") as af:
                return self._count_assets_entries(json.load(af))
        except Exception:
            return 0

    async def _resolve_library_game_count(self) -> int:
        """优先用 Legendary list 统计非 DLC 游戏数；失败则回退本地 assets.json。"""
        output, error = await self._command("list", "--json", "--platform", "Windows")
        if not error and output.strip():
            try:
                payload = json.loads(output)
                if isinstance(payload, list):
                    return self._count_games_in_list_payload(payload)
            except ValueError:
                pass
        return self._count_assets_from_disk()

    def _read_local_session(self) -> Optional[dict[str, Any]]:
        user_file = self._user_file()
        if not user_file.exists():
            return None
        try:
            with open(user_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return None
            account = str(data.get("displayName") or data.get("account_id") or "").strip()
            if not account:
                return None
            return {
                "account_id": str(data.get("account_id") or account),
                "nickname": account,
                "games_available": self._count_assets_from_disk(),
            }
        except Exception:
            return None

    @staticmethod
    def _friendly_connection_error(error: str) -> Optional[str]:
        """将 Legendary 的网络堆栈转为对用户有用的诊断信息。"""
        value = error.lower()
        if any(marker in value for marker in ("sslerror", "ssleoferror", "unexpected_eof", "ssl_connect", "tls")):
            return (
                "Epic OAuth 网络连接失败，请检查代理或网络后重试。"
                "已入库游戏不会受影响。"
            )
        if "timeout" in value or "timed out" in value:
            return "Epic OAuth 网络连接超时，请检查代理或网络后重试。已入库游戏不会受影响。"
        return None

    async def _command(self, *args: str) -> tuple[str, Optional[str]]:
        try:
            process = await asyncio.create_subprocess_exec(
                "legendary", *args, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE, env=self._env())
        except FileNotFoundError:
            return "", "未安装 Legendary；请重新构建服务镜像或执行 pip install -r requirements.txt。"
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=self.command_timeout_seconds
            )
        except asyncio.TimeoutError:
            process.terminate()
            try:
                await asyncio.wait_for(process.communicate(), timeout=5)
            except asyncio.TimeoutError:
                process.kill()
                await process.communicate()
            return "", "Epic 授权服务响应超时，请检查网络后重新确认授权码。"
        output = stdout.decode("utf-8", "replace")
        error = stderr.decode("utf-8", "replace")
        if process.returncode:
            return "", (error or output or "Legendary 命令执行失败").strip()[-500:]
        return output, None

    async def connect(self, authorization_code: str) -> Optional[str]:
        code = authorization_code.strip()
        if code.startswith("{"):
            sync_session_store.clear("EPIC")
            return "请仅输入 authorizationCode 的值，不要粘贴 JSON 内容。"
        if not code:
            sync_session_store.clear("EPIC")
            return "请输入 Epic 授权页返回的 authorizationCode。"
        _, error = await self._command("auth", "--code", code)
        if error:
            log_sync_failure(SyncPlatformEnum.EPIC.value, "提交授权码", error)
            sync_session_store.clear("EPIC")
            if "未安装 Legendary" in error:
                return error
            if friendly_error := self._friendly_connection_error(error):
                return friendly_error
            return "Epic 授权码无效或已过期，请返回授权页获取新的 authorizationCode 后立即确认。"
        profile, error = await self.session_profile(force_refresh=True)
        if error:
            sync_session_store.clear("EPIC")
            return error
        if not profile:
            sync_session_store.clear("EPIC")
            return "Epic 授权码无效、已过期或未能保存会话，请重新获取 authorizationCode 后立即确认。"
        profile = dict(profile)
        local_prof = self._read_local_session()
        if local_prof:
            profile["account_id"] = local_prof.get("account_id") or profile.get("account_id")
            profile["nickname"] = local_prof.get("nickname") or profile.get("nickname")
        profile["games_available"] = await self._resolve_library_game_count()
        import time
        self._cached_profile = profile
        self._cached_profile_error = None
        self._cached_profile_time = time.time()
        sync_session_store.upsert("EPIC", {}, profile)
        return None

    async def session_profile(self, force_refresh: bool = False) -> tuple[Optional[dict[str, Any]], Optional[str]]:
        """读取 Legendary 当前会话；带内存与本地快速缓存。"""
        import time
        now = time.time()

        if not force_refresh and (now - self._cached_profile_time < 120.0) and self._cached_profile is not None:
            return self._cached_profile, self._cached_profile_error

        # 快速检查本地文件
        local_prof = self._read_local_session()
        if not local_prof and not force_refresh:
            self._cached_profile = None
            self._cached_profile_error = None
            self._cached_profile_time = now
            return None, None

        if local_prof and not force_refresh:
            self._cached_profile = local_prof
            self._cached_profile_error = None
            self._cached_profile_time = now
            return local_prof, None

        output, error = await self._command("status", "--json")
        if error:
            log_sync_failure(SyncPlatformEnum.EPIC.value, "检查授权会话", error)
            friendly = self._friendly_connection_error(error) or "Epic 授权会话暂时无法验证，请稍后重试或重新连接账号。"
            if local_prof:
                self._cached_profile = local_prof
                self._cached_profile_error = None
                self._cached_profile_time = now
                return local_prof, None
            self._cached_profile = None
            self._cached_profile_error = friendly
            self._cached_profile_time = now
            return None, friendly
        try:
            payload = json.loads(output)
        except ValueError:
            if local_prof:
                return local_prof, None
            self._cached_profile = None
            self._cached_profile_error = "无法读取 Epic 授权会话状态。"
            self._cached_profile_time = now
            return None, "无法读取 Epic 授权会话状态。"

        account = str(payload.get("account") or "").strip()
        if not account or account == "<not logged in>":
            self._cached_profile = None
            self._cached_profile_error = None
            self._cached_profile_time = now
            return None, None
        profile = {
            "account_id": account,
            "nickname": account,
            "games_available": int(payload.get("games_available") or 0),
        }
        self._cached_profile = profile
        self._cached_profile_error = None
        self._cached_profile_time = now
        return profile, None

    async def has_valid_session(self) -> bool:
        profile, error = await self.session_profile(force_refresh=False)
        return bool(profile and not error)

    async def disconnect(self) -> Optional[str]:
        self._cached_profile = None
        self._cached_profile_error = None
        self._cached_profile_time = 0.0
        sync_session_store.clear("EPIC")
        _, error = await self._command("auth", "--delete")
        return error

    async def _owned_games(self) -> tuple[list[dict[str, Any]], Optional[str]]:
        # `legendary auth` 在部分失败场景仍可能以退出码 0 结束；
        # 不做此处校验会让随后 list 的 No saved credentials 原始堆栈泄露到前端。
        profile, session_error = await self.session_profile()
        if session_error or not profile:
            return [], session_error or "Epic 授权会话不存在或已失效，请重新连接 Epic 账号后再同步。"
        # `-J` 只会格式化 JSON，并不会启用 JSON 输出；服务端在 macOS 上运行时还需明确读取 Windows 库。
        output, error = await self._command("list", "--json", "--platform", "Windows")
        if error:
            log_sync_failure(SyncPlatformEnum.EPIC.value, "读取已拥有游戏库", error)
            if "No saved credentials" in error or "InvalidCredentials" in error:
                return [], "Epic 授权会话不存在或已失效，请重新连接 Epic 账号后再同步。"
            if friendly_error := self._friendly_connection_error(error):
                return [], friendly_error
            return [], "Epic 游戏库暂时无法读取，请稍后重试。"
        try:
            payload = json.loads(output)
        except ValueError:
            return [], "Legendary 返回的游戏清单无法解析。"
        if not isinstance(payload, list):
            return [], "Legendary 返回的游戏清单格式异常。"

        # Legendary 会在执行 list 时刷新过期的 access token；随后用该令牌读取
        # Epic Library Service 的全量游玩时长，避免把所有新同步条目写成 0 小时。
        playtime_by_artifact, playtime_error = await self._fetch_playtime_by_artifact()
        if playtime_error:
            log_sync_failure(SyncPlatformEnum.EPIC.value, "读取游戏游玩时长", playtime_error)
            return [], playtime_error

        games = []
        for item in payload:
            if not isinstance(item, dict) or item.get("is_dlc"):
                continue
            title = str(item.get("app_title") or "").strip()
            if title:
                games.append({
                    "id": str(item.get("app_name") or title),
                    "title": title,
                    "official_price": official_price_text_from_payload(item),
                    "play_hours": playtime_by_artifact.get(str(item.get("app_name") or title), 0.0),
                })
        return games, None

    async def _fetch_playtime_by_artifact(self) -> tuple[dict[str, float], Optional[str]]:
        """读取 Epic Library Service 的官方累计时长（``totalTime`` 单位为分钟）。"""
        user_file = self._user_file()
        try:
            with open(user_file, "r", encoding="utf-8") as f:
                session = json.load(f)
            account_id = str(session.get("account_id") or "").strip()
            access_token = str(session.get("access_token") or "").strip()
        except (OSError, ValueError, TypeError):
            return {}, "无法读取 Epic 授权会话，无法安全同步游玩时长。请重新连接 Epic 账号。"
        if not account_id or not access_token:
            return {}, "Epic 授权会话缺少访问令牌，无法安全同步游玩时长。请重新连接 Epic 账号。"

        url = (
            "https://library-service.live.use1a.on.epicgames.com/"
            f"library/api/public/playtime/account/{account_id}/all"
        )
        headers = {
            "Authorization": f"Bearer {access_token}",
            "User-Agent": "Legendary/0.21.0 (Game Library)",
            "Accept": "application/json",
        }
        client_options = []
        if settings.effective_proxy_url:
            client_options.append({"proxy": settings.effective_proxy_url})
        client_options.extend(({"trust_env": True}, {"trust_env": False}))
        last_error: Optional[str] = None
        for options in client_options:
            try:
                async with httpx.AsyncClient(timeout=15.0, headers=headers, **options) as client:
                    response = await client.get(url)
                if response.status_code in (401, 403):
                    return {}, "Epic 授权已失效，无法读取游玩时长。请重新连接 Epic 账号。"
                if response.status_code == 429:
                    return {}, "Epic 游玩时长接口请求过于频繁，请稍后重试。"
                if response.status_code != 200:
                    last_error = f"Epic 游玩时长接口返回 HTTP {response.status_code}"
                    continue
                payload = response.json()
                if not isinstance(payload, list):
                    return {}, "Epic 游玩时长接口返回格式异常，已停止同步以避免覆盖为 0 小时。"
                result: dict[str, float] = {}
                for item in payload:
                    if not isinstance(item, dict):
                        continue
                    artifact_id = str(item.get("artifactId") or "").strip()
                    try:
                        total_minutes = float(item.get("totalTime") or 0)
                    except (TypeError, ValueError):
                        continue
                    if artifact_id and total_minutes >= 0:
                        result[artifact_id] = round(total_minutes / 60.0, 1)
                return result, None
            except (httpx.HTTPError, ValueError) as exc:
                last_error = type(exc).__name__
        return {}, f"无法连接 Epic 游玩时长接口（{last_error or '未知网络错误'}）。"

    async def start_sync_task(self):
        if self._sync_state["status"] == "running":
            return {"status": "already_running", "message": "已有 Epic 同步任务正在运行"}
        self._sync_state = self._new_state()
        self._sync_state.update(status="running", current_title="正在读取 Epic 已拥有游戏库...", started_at=datetime.now().isoformat())
        self._sync_task = asyncio.create_task(self._run())
        return {"status": "started", "message": "Epic 游戏库同步已在后台启动"}

    def cancel_sync(self):
        if self._sync_task and not self._sync_task.done():
            self._sync_task.cancel()

    async def _run(self):
        try:
            games, error = await self._owned_games()
            if error or not games:
                log_sync_failure(SyncPlatformEnum.EPIC.value, "读取已拥有游戏库", error or "未返回任何游戏")
                self._sync_state.update(status="failed", error_msg=error or "Epic 账号中未读取到已拥有游戏。", finished_at=datetime.now().isoformat())
                return
            self._sync_state["total_games"] = len(games)
            async with AsyncSessionLocal() as db:
                self._sync_state["current_title"] = "正在比对 Epic 已拥有游戏库..."
                # 逻辑删除记录仍占用唯一键，后续同步应恢复它们而不是重复插入。
                existing_games = {
                    game.source_id: game
                    for game in (await db.execute(select(GameRepo).where(
                        GameRepo.source == SourceEnum.EPIC.value
                    ))).scalars()
                    if game.source_id
                }
                existing_collections = SyncReconciliationUtil.index_sync_collections(
                    (await db.execute(select(GameUserRepo).where(
                        GameUserRepo.platform == self.platform,
                        GameUserRepo.entry_type == EntryTypeEnum.SYNC.value,
                    ))).scalars().all()
                )
                total_games = len(games)
                concurrency = settings.effective_sync_concurrency
                semaphore = asyncio.Semaphore(concurrency)
                store_semaphore = asyncio.Semaphore(min(concurrency, 5))
                lock = asyncio.Lock()
                processed_count = 0

                async def process_one_epic_game(item: dict):
                    nonlocal processed_count
                    if self._sync_state["status"] == "cancelled":
                        return

                    title = item["title"]
                    external_id = item["id"]

                    game = existing_games.get(external_id)
                    if game and game.is_deleted:
                        async with lock:
                            game.is_deleted = 0

                    if not game:
                        async with store_semaphore:
                            if self._sync_state["status"] == "cancelled":
                                return
                            store_price = await resolve_official_store_price(
                                self.platform, [title], None
                            )
                        async with semaphore:
                            if self._sync_state["status"] == "cancelled":
                                return
                            metadata = await game_scraper_service.scrape_igdb_then_rawg(title, platform=self.platform)
                            cover_url = metadata.cover_url if metadata else ""
                            banner_url = metadata.banner_url if metadata else cover_url
                            ingested_title, ingested_original = GameMetadataUtil.pair_from_source(
                                (metadata.title if metadata and metadata.title else title)
                            )
                            cover_local = await image_service.download_and_cache_image(
                                cover_url, "covers", platform=self.platform, game_title=ingested_title, original_title=ingested_original
                            )

                        async with lock:
                            if self._sync_state["status"] == "cancelled":
                                return
                            game = existing_games.get(external_id)
                            if game:
                                if game.is_deleted:
                                    game.is_deleted = 0
                            else:
                                game = GameRepo(
                                    source=SourceEnum.EPIC.value,
                                    source_id=external_id,
                                    title=ingested_title,
                                    original_title=ingested_original,
                                    summary=metadata.summary if metadata else f"Epic Games Store 已拥有游戏 ({title})。",
                                    developer=metadata.developer if metadata else "Epic Games Store",
                                    publisher=metadata.publisher if metadata else "Epic Games Store",
                                    genres=metadata.genres if metadata else "PC 游戏",
                                    release_date=metadata.release_date if metadata else None,
                                    critic_rating=metadata.critic_rating if metadata else None,
                                    official_price=(
                                        store_price
                                        or usable_official_price(metadata.official_price if metadata else None)
                                        or usable_official_price(item.get("official_price"))
                                    ),
                                    cover_url=cover_url,
                                    banner_url=banner_url,
                                    cover_local_path=cover_local,
                                    banner_local_path=None,
                                    screenshots=metadata.screenshots if metadata else None,
                                    is_deleted=0
                                )
                                db.add(game)
                                await db.flush()
                                existing_games[external_id] = game
                    elif is_missing_official_price(game.official_price):
                        async with store_semaphore:
                            if self._sync_state["status"] == "cancelled":
                                return
                            store_price = await resolve_official_store_price(
                                self.platform, [title, game.original_title], game.official_price
                            )
                        if store_price:
                            async with lock:
                                game.official_price = store_price

                    async with lock:
                        if self._sync_state["status"] == "cancelled":
                            return
                        if item.get("official_price") and is_missing_official_price(game.official_price):
                            usable = usable_official_price(item["official_price"])
                            if usable:
                                game.official_price = usable
                        collection_key = (self.platform, external_id)
                        existing_collection = existing_collections.get(collection_key)
                        if existing_collection:
                            SyncReconciliationUtil.revive_deleted_sync_collection(existing_collection, game.id)
                            if not existing_collection.is_deleted:
                                synced_price = sync_reference_price(game.official_price, existing_collection.reference_price)
                                SyncReconciliationUtil.apply_sync_live_fields(
                                    existing_collection,
                                    play_hours=item["play_hours"],
                                    reference_price=synced_price,
                                    digital_status=PlayStatusEnum.PLAYING.value,
                                )
                            self._sync_state["unchanged"] += 1
                        else:
                            synced_price = sync_reference_price(game.official_price, None)
                            new_collection = GameUserRepo(
                                game_repo_id=game.id,
                                platform=self.platform,
                                media_type=MediaTypeEnum.DIGITAL.value,
                                region=RegionEnum.GLOBAL.value,
                                purchase_platform=PurchaseChannelEnum.EPIC.value,
                                reference_price=synced_price if synced_price is not None else 0.0,
                                purchase_currency=DEFAULT_CURRENCY,
                                purchase_date=game.release_date or datetime.now().date(),
                                status=play_status_from_hours(item["play_hours"]),
                                play_hours=item["play_hours"],
                                entry_type=EntryTypeEnum.SYNC.value,
                                sync_external_id=external_id,
                                is_deleted=0
                            )
                            db.add(new_collection)
                            existing_collections[collection_key] = new_collection
                            self._sync_state["new_added"] += 1

                        processed_count += 1
                        self._sync_state["processed"] = processed_count
                        self._sync_state["current_title"] = f"正在并发入库 ({processed_count}/{total_games}): 《{title}》"
                        self._sync_state["progress_percent"] = round((processed_count / total_games) * 100, 1)
                        if processed_count % 10 == 0 or processed_count == total_games:
                            await db.commit()

                await asyncio.gather(*(process_one_epic_game(item) for item in games))
                self._sync_state["current_title"] = "正在合并 Epic 重复的同步记录..."
                self._sync_state["merged"] = await merge_duplicate_sync_collections(
                    db, platforms=collection_platforms_for_sync(SyncPlatformEnum.EPIC.value)
                )

                self._sync_state["current_title"] = "正在清理 Epic 已失效的同步记录..."
                self._sync_state["removed"] = await remove_stale_synced_digital_collections(
                    db, remote_ids_by_platform={self.platform: (item["id"] for item in games)}
                )
                await db.commit()
            self._sync_state.update(status="completed", current_title="Epic 已拥有游戏库同步完成！", finished_at=datetime.now().isoformat())
        except asyncio.CancelledError:
            self._sync_state.update(status="cancelled", finished_at=datetime.now().isoformat())
        except Exception as exc:
            log_sync_failure(SyncPlatformEnum.EPIC.value, "同步任务", exc, exc_info=True)
            self._sync_state.update(status="failed", error_msg="Epic 同步异常中断，请稍后重试。", finished_at=datetime.now().isoformat())


epic_sync_service = EpicSyncService()
