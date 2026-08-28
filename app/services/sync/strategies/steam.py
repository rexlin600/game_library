from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import SyncPlatformEnum
from app.common.platforms import collection_platforms_for_sync
from app.models.game import GameUserRepo
from app.schemas.sync import AuthorizeOut, AuthorizePrepareOut, SyncBoardCard
from app.services.sync.steam_sync_service import steam_sync_service
from app.services.sync.strategies.base import SyncPlatformStrategy
from app.services.sync.strategies.support import get_platform_db_aggregates, make_board_card
from app.utils.sync.account_util import SyncAccountUtil


class SteamStrategy(SyncPlatformStrategy):
    platform = SyncPlatformEnum.STEAM.value
    env_var_name = "Steam Web API Key"

    async def prepare_authorize(self, payload, *, public_base_url: str) -> AuthorizeOut:
        auth_url = f"{public_base_url.rstrip('/')}/api/steam/auth"
        return AuthorizeOut(
            action="prepare",
            board=None,
            prepare=AuthorizePrepareOut(auth_url=auth_url, session_id=None),
        )

    async def authorize(self, db: AsyncSession, payload, *, public_base_url: str) -> AuthorizeOut:
        identifier = str(getattr(payload, "steam_id", None) or "").strip()
        api_key = str(getattr(payload, "api_key", None) or "").strip()
        if not identifier:
            return await self.prepare_authorize(payload, public_base_url=public_base_url)
        if not api_key:
            steam_sync_service.disconnect()
            raise HTTPException(status_code=400, detail="请填写 Steam Web API Key")
        steam_id, err = await steam_sync_service.resolve_steam_id(identifier, api_key=api_key)
        if err or not steam_id:
            steam_sync_service.disconnect()
            raise HTTPException(status_code=400, detail=err or "未能识别该 SteamID，请在弹窗重新授权。")
        profile = await steam_sync_service.fetch_player_summary(steam_id, api_key=api_key) or {}
        games, games_err = await steam_sync_service.fetch_owned_games(steam_id, api_key=api_key)
        if games_err and ("无效" in games_err or "未配置" in games_err or "未授权" in games_err):
            steam_sync_service.disconnect()
            raise HTTPException(status_code=400, detail=games_err)
        profile["total_games_count"] = len(games)
        steam_sync_service.set_active_account(steam_id, api_key, profile)
        return AuthorizeOut(action="bound", board=await self.board(db), prepare=None)

    async def bind(self, db: AsyncSession, payload) -> SyncBoardCard:
        raise HTTPException(status_code=400, detail="Steam 请使用 POST /api/sync/authorize 完成账号授权")

    async def unbind(self) -> None:
        steam_sync_service.disconnect()

    async def board(self, db: AsyncSession) -> SyncBoardCard:
        steam_id = steam_sync_service.get_active_steam_id()
        api_key = steam_sync_service.get_active_api_key()
        profile = steam_sync_service.get_active_profile()
        ready = bool(steam_id and api_key and profile)
        has_env_key = ready
        state = steam_sync_service.get_sync_state()
        synced_count, db_play_hours, db_val, db_perf, db_unplayed, db_latest_ts = (
            await get_platform_db_aggregates(
                db, GameUserRepo.platform == collection_platforms_for_sync(self.platform)[0]
            )
        )
        account_obj = None
        if ready:
            country_code = ((profile.get("loccountrycode") or "").upper() if profile else "")
            account_obj = {
                "account_id": steam_id,
                "short_id": SyncAccountUtil.steam_short_id(steam_id),
                "nickname": (profile.get("persona_name") if profile else None) or f"Steam 玩家_{steam_id[-4:]}",
                "avatar_url": ((profile.get("avatar_full") or profile.get("avatar_url") or "") if profile else ""),
                "profile_url": ((profile.get("profile_url") or "") if profile else ""),
                "total_games_count": max(
                    int((profile or {}).get("total_games_count") or 0),
                    int(state.get("total_games") or 0),
                    synced_count,
                ),
                "synced_games_count": synced_count,
                "last_sync_at": SyncAccountUtil.format_sync_date(state.get("finished_at") or db_latest_ts),
                "country": country_code,
                "country_flag": SyncAccountUtil.country_flag(country_code),
                "region_label": SyncAccountUtil.country_label(country_code),
                "level": int((profile or {}).get("player_level") or 0),
                "account_age_years": SyncAccountUtil.account_age_years((profile or {}).get("timecreated")),
                "account_value_cny": int(db_val or 0),
                "total_playtime_hours": db_play_hours or 0,
                "perfect_games_count": db_perf or 0,
                "unplayed_games_count": db_unplayed or 0,
                "signature": ((profile or {}).get("realname") or "").strip(),
            }
        return make_board_card(
            self.platform, self.env_var_name, ready, has_env_key, account_obj, None, state
        )

    async def run(self) -> dict:
        steam_id = steam_sync_service.get_active_steam_id()
        key = steam_sync_service.get_active_api_key()
        if not steam_id or not key:
            raise HTTPException(status_code=400, detail="请先在弹窗完成 Steam 授权。")
        return await steam_sync_service.start_sync_task(steam_id=steam_id, api_key=key)

    def status(self) -> dict:
        return steam_sync_service.get_sync_state()

    def cancel(self) -> None:
        steam_sync_service.cancel_sync_task()
