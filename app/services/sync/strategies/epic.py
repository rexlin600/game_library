from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import SyncPlatformEnum
from app.common.platforms import collection_platforms_for_sync
from app.models.game import GameUserRepo
from app.schemas.sync import AuthorizeOut, AuthorizePrepareOut, SyncBoardCard
from app.services.sync.epic_sync_service import epic_sync_service
from app.services.sync.session_store import sync_session_store
from app.services.sync.strategies.base import SyncPlatformStrategy
from app.services.sync.strategies.support import get_platform_db_aggregates, make_board_card
from app.utils.sync.account_util import SyncAccountUtil

EPIC_AUTH_URL = (
    "https://www.epicgames.com/id/api/redirect"
    "?clientId=34a02cf8f4414e29b15921876da36f9a&responseType=code"
)


class EpicStrategy(SyncPlatformStrategy):
    platform = SyncPlatformEnum.EPIC.value
    env_var_name = "Epic 授权会话"

    async def prepare_authorize(self, payload, *, public_base_url: str) -> AuthorizeOut:
        return AuthorizeOut(
            action="prepare",
            board=None,
            prepare=AuthorizePrepareOut(auth_url=EPIC_AUTH_URL, session_id=None),
        )

    async def authorize(self, db: AsyncSession, payload, *, public_base_url: str) -> AuthorizeOut:
        return await self.prepare_authorize(payload, public_base_url=public_base_url)

    async def bind(self, db: AsyncSession, payload) -> SyncBoardCard:
        error = await epic_sync_service.connect(str(payload.authorization_code).strip())
        if error:
            await epic_sync_service.disconnect()
            raise HTTPException(status_code=400, detail=f"Epic 授权失败: {error}")
        profile, error = await epic_sync_service.session_profile()
        if error or not profile:
            await epic_sync_service.disconnect()
            raise HTTPException(status_code=400, detail=error or "Epic 授权会话未验证成功，请重新连接。")
        return await self.board(db)

    async def unbind(self) -> None:
        error = await epic_sync_service.disconnect()
        if error:
            raise HTTPException(status_code=400, detail=f"清除 Epic 授权会话失败: {error}")

    async def board(self, db: AsyncSession) -> SyncBoardCard:
        profile, session_error = await epic_sync_service.session_profile(force_refresh=False)
        store_row = sync_session_store.get("EPIC")
        synced_count, db_play_hours, db_val, db_perf, db_unplayed, db_latest_ts = (
            await get_platform_db_aggregates(
                db, GameUserRepo.platform == collection_platforms_for_sync(self.platform)[0]
            )
        )
        state = epic_sync_service.get_sync_state()
        if not profile:
            if store_row:
                sync_session_store.clear("EPIC")
            return make_board_card(self.platform, self.env_var_name, False, False, None, session_error, state)
        store_profile = (store_row or {}).get("profile") if store_row else None
        if store_profile != profile:
            sync_session_store.upsert("EPIC", {}, profile)
        final_total = max(int(profile.get("games_available") or 0), int(state.get("total_games") or 0), synced_count)
        account = {
            "account_id": profile.get("account_id") or profile.get("nickname") or "",
            "nickname": profile.get("nickname") or "Epic 玩家",
            "avatar_url": profile.get("avatar_url") or "",
            "total_games_count": final_total,
            "synced_games_count": synced_count,
            "last_sync_at": SyncAccountUtil.format_sync_date(state.get("finished_at") or db_latest_ts),
            "account_value_cny": int(db_val or 0),
            "achievements_count": int(profile.get("achievements_count") or 0) or (db_perf or 0),
            "total_playtime_hours": db_play_hours or 0,
            "perfect_games_count": db_perf or 0,
            "unplayed_games_count": db_unplayed or 0,
        }
        return make_board_card(self.platform, self.env_var_name, True, True, account, None, state)

    async def run(self) -> dict:
        if not await epic_sync_service.has_valid_session():
            sync_session_store.clear("EPIC")
            raise HTTPException(status_code=400, detail="请先重新连接 Epic 账号。")
        return await epic_sync_service.start_sync_task()

    def status(self) -> dict:
        return epic_sync_service.get_sync_state()

    def cancel(self) -> None:
        epic_sync_service.cancel_sync()
