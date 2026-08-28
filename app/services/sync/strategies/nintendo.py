import uuid
from typing import Dict

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import SyncPlatformEnum
from app.common.platforms import collection_platforms_for_sync
from app.models.game import GameUserRepo
from app.schemas.sync import AuthorizeOut, AuthorizePrepareOut, SyncBoardCard
from app.services.sync.nintendo_sync_service import nintendo_sync_service
from app.services.sync.strategies.base import SyncPlatformStrategy
from app.services.sync.strategies.support import get_platform_db_aggregates, make_board_card
from app.utils.sync.account_util import SyncAccountUtil


class NintendoStrategy(SyncPlatformStrategy):
    platform = SyncPlatformEnum.NINTENDO.value
    env_var_name = "Nintendo 一次性授权"

    def __init__(self):
        self._verifier_cache: Dict[str, str] = {}

    async def prepare_authorize(self, payload, *, public_base_url: str) -> AuthorizeOut:
        auth_url, verifier = nintendo_sync_service.generate_auth_url()
        session_id = str(uuid.uuid4())
        self._verifier_cache[session_id] = verifier
        return AuthorizeOut(
            action="prepare",
            board=None,
            prepare=AuthorizePrepareOut(auth_url=auth_url, session_id=session_id),
        )

    async def authorize(self, db: AsyncSession, payload, *, public_base_url: str) -> AuthorizeOut:
        return await self.prepare_authorize(payload, public_base_url=public_base_url)

    async def bind(self, db: AsyncSession, payload) -> SyncBoardCard:
        token = str(payload.token).strip()
        session_id = str(getattr(payload, "session_id", None) or "").strip()
        if "session_token_code" in token or nintendo_sync_service.authorization_redirect_uri in token:
            verifier = self._verifier_cache.get(session_id)
            if not verifier:
                verifier = list(self._verifier_cache.values())[-1] if self._verifier_cache else None
            if not verifier:
                nintendo_sync_service.disconnect()
                raise HTTPException(status_code=400, detail="任天堂授权会话已过期，请重新点击获取授权链接")
            code = token.split("session_token_code=")[1].split("&")[0] if "session_token_code=" in token else token
            session_token, err = await nintendo_sync_service.exchange_session_token_code(code, verifier)
            if err or not session_token:
                nintendo_sync_service.disconnect()
                raise HTTPException(status_code=400, detail=err or "换取 Session Token 失败")
            token = session_token
        access_token, profile, err = await nintendo_sync_service.exchange_session_token(token)
        if err or not access_token:
            nintendo_sync_service.disconnect()
            raise HTTPException(status_code=400, detail=err or "任天堂凭据验证失败，请检查 Session Token")
        nintendo_sync_service.set_active_session(token, profile)
        return await self.board(db)

    async def unbind(self) -> None:
        nintendo_sync_service.disconnect()

    async def board(self, db: AsyncSession) -> SyncBoardCard:
        has_session = nintendo_sync_service.has_valid_session()
        profile = nintendo_sync_service.get_active_profile() if has_session else None
        state = nintendo_sync_service.get_sync_state()
        synced_count, db_play_hours, db_val, db_perf, db_unplayed, db_latest_ts = (
            await get_platform_db_aggregates(
                db, GameUserRepo.platform.in_(collection_platforms_for_sync(self.platform))
            )
        )
        country_code = ((profile or {}).get("country") or "").upper()
        account_obj = None
        if has_session:
            account_obj = {
                "account_id": (profile or {}).get("user_id")
                or (profile or {}).get("id")
                or (profile or {}).get("nickname")
                or "",
                "nickname": (profile or {}).get("nickname") or "Nintendo 玩家",
                "avatar_url": (profile or {}).get("avatar_url") or "",
                "total_games_count": max(
                    int(state.get("total_games") or 0),
                    synced_count,
                    int((profile or {}).get("total_games_count") or 0),
                ),
                "synced_games_count": synced_count,
                "last_sync_at": SyncAccountUtil.format_sync_date(state.get("finished_at") or db_latest_ts),
                "country": country_code,
                "country_flag": SyncAccountUtil.country_flag(country_code),
                "region_label": SyncAccountUtil.country_label(country_code),
                "online_status": (profile or {}).get("online_status") or None,
                "account_value_cny": int(db_val or 0),
                "total_playtime_hours": db_play_hours or 0,
                "perfect_games_count": db_perf or 0,
                "unplayed_games_count": db_unplayed or 0,
            }
        return make_board_card(
            self.platform, self.env_var_name, has_session, has_session, account_obj, None, state
        )

    async def run(self) -> dict:
        token = None
        if nintendo_sync_service.has_valid_session():
            token = nintendo_sync_service.get_active_session_token()
        if not token:
            raise HTTPException(status_code=400, detail="请先在弹窗完成 Nintendo 一次性授权连接。")
        return await nintendo_sync_service.start_sync_task(session_token=token)

    def status(self) -> dict:
        return nintendo_sync_service.get_sync_state()

    def cancel(self) -> None:
        nintendo_sync_service.cancel_sync()
