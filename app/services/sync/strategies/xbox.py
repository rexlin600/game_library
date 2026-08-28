from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import SyncPlatformEnum
from app.common.platforms import collection_platforms_for_sync
from app.models.game import GameUserRepo
from app.schemas.sync import AuthorizeOut, AuthorizePrepareOut, SyncBoardCard
from app.services.sync.strategies.base import SyncPlatformStrategy
from app.services.sync.strategies.support import get_platform_db_aggregates, make_board_card
from app.services.sync.xbox_sync_service import xbox_sync_service
from app.utils.sync.account_util import SyncAccountUtil

XBOX_AUTH_URL = "https://xbl.io/dashboard"


class XboxStrategy(SyncPlatformStrategy):
    platform = SyncPlatformEnum.XBOX.value
    env_var_name = "Xbox API Key"

    async def prepare_authorize(self, payload, *, public_base_url: str) -> AuthorizeOut:
        return AuthorizeOut(
            action="prepare",
            board=None,
            prepare=AuthorizePrepareOut(auth_url=XBOX_AUTH_URL, session_id=None),
        )

    async def authorize(self, db: AsyncSession, payload, *, public_base_url: str) -> AuthorizeOut:
        return await self.prepare_authorize(payload, public_base_url=public_base_url)

    async def bind(self, db: AsyncSession, payload) -> SyncBoardCard:
        token = str(payload.token).strip()
        profile, err = await xbox_sync_service.fetch_xbox_account(token)
        if err or not profile:
            xbox_sync_service.disconnect()
            raise HTTPException(status_code=400, detail=err or "Xbox API Key 验证失败")
        try:
            titles, titles_err = await xbox_sync_service.fetch_xbox_titles(token)
            if titles_err and xbox_sync_service.is_auth_error(titles_err):
                xbox_sync_service.disconnect()
                raise HTTPException(status_code=400, detail=titles_err)
            profile["total_games_count"] = len(titles or [])
        except HTTPException:
            raise
        except Exception:
            profile["total_games_count"] = 0
        xbox_sync_service.set_active_session(token, profile)
        return await self.board(db)

    async def unbind(self) -> None:
        xbox_sync_service.disconnect()

    async def board(self, db: AsyncSession) -> SyncBoardCard:
        api_key = xbox_sync_service.get_active_api_key()
        profile = xbox_sync_service.get_cached_profile()
        ready = bool(api_key and profile)
        has_env_key = ready
        state = xbox_sync_service.get_sync_state()
        synced_count, db_play_hours, db_val, db_perf, db_unplayed, db_latest_ts = (
            await get_platform_db_aggregates(
                db, GameUserRepo.platform.in_(collection_platforms_for_sync(self.platform))
            )
        )
        account_obj = None
        if ready:
            total_games_count = int((profile or {}).get("total_games_count") or 0)
            account_obj = {
                "account_id": (profile.get("gamertag") or profile.get("xuid") or "") if profile else "",
                "nickname": (profile.get("gamertag") if profile else None) or "Xbox 玩家",
                "avatar_url": (profile.get("avatar_url") or "") if profile else "",
                "total_games_count": max(total_games_count, int(state.get("total_games") or 0), synced_count),
                "synced_games_count": synced_count,
                "last_sync_at": SyncAccountUtil.format_sync_date(state.get("finished_at") or db_latest_ts),
                "online_status": (profile.get("presence") or profile.get("online_status") or "离线") if profile else "离线",
                "month_gamerscore": int((profile.get("month_gamerscore") or 0) if profile else 0),
                "friend_rank": (profile.get("friend_rank") or "") if profile else "",
                "gamerscore": int((profile.get("gamerscore") or 0) if profile else 0),
                "account_value_cny": int(db_val or 0),
                "total_playtime_hours": db_play_hours or 0,
                "perfect_games_count": db_perf or 0,
                "unplayed_games_count": db_unplayed or 0,
                "location": (profile.get("location") or "") if profile else "",
                "bio": (profile.get("bio") or "") if profile else "",
                "tier": (profile.get("tier") or "") if profile else "",
            }
        return make_board_card(self.platform, self.env_var_name, ready, has_env_key, account_obj, None, state)

    async def run(self) -> dict:
        key = xbox_sync_service.get_active_api_key()
        if not key:
            raise HTTPException(status_code=400, detail="请先在弹窗完成 Xbox 授权。")
        return await xbox_sync_service.start_sync_task(api_key=key)

    def status(self) -> dict:
        return xbox_sync_service.get_sync_state()

    def cancel(self) -> None:
        xbox_sync_service.cancel_sync()
