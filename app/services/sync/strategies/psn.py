from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import SyncPlatformEnum
from app.common.platforms import collection_platforms_for_sync
from app.models.game import GameUserRepo
from app.schemas.sync import AuthorizeOut, AuthorizePrepareOut, SyncBoardCard
from app.services.sync.psn_sync_service import psn_sync_service
from app.services.sync.strategies.base import SyncPlatformStrategy
from app.services.sync.strategies.support import get_platform_db_aggregates, make_board_card
from app.utils.sync.account_util import SyncAccountUtil

PSN_AUTH_URL = "https://www.playstation.com/"


class PsnStrategy(SyncPlatformStrategy):
    platform = SyncPlatformEnum.PSN.value
    env_var_name = "PSN NPSSO"

    async def prepare_authorize(self, payload, *, public_base_url: str) -> AuthorizeOut:
        return AuthorizeOut(
            action="prepare",
            board=None,
            prepare=AuthorizePrepareOut(auth_url=PSN_AUTH_URL, session_id=None),
        )

    async def authorize(self, db: AsyncSession, payload, *, public_base_url: str) -> AuthorizeOut:
        return await self.prepare_authorize(payload, public_base_url=public_base_url)

    async def bind(self, db: AsyncSession, payload) -> SyncBoardCard:
        token = str(payload.token).strip()
        access_token, profile, err = await psn_sync_service.exchange_npsso_for_token(token)
        if err or not access_token:
            psn_sync_service.disconnect()
            raise HTTPException(status_code=400, detail=err or "PlayStation NPSSO 凭据验证失败")
        profile = profile or {}
        try:
            titles = await psn_sync_service.fetch_psn_titles(access_token)
            profile["total_games_count"] = len(titles)
        except Exception:
            profile["total_games_count"] = 0
        psn_sync_service.set_active_session(token, profile)
        return await self.board(db)

    async def unbind(self) -> None:
        psn_sync_service.disconnect()

    async def board(self, db: AsyncSession) -> SyncBoardCard:
        npsso = psn_sync_service.get_active_npsso()
        profile = psn_sync_service.get_cached_profile()
        ready = bool(npsso and profile)
        has_env_key = ready
        state = psn_sync_service.get_sync_state()
        synced_count, db_play_hours, db_val, db_perf, db_unplayed, db_latest_ts = (
            await get_platform_db_aggregates(
                db, GameUserRepo.platform.in_(collection_platforms_for_sync(self.platform))
            )
        )
        account_obj = None
        if ready:
            total_games_count = int((profile or {}).get("total_games_count") or 0)
            country_code = ((profile.get("country") or "").upper() if profile else "")
            trophies = (profile.get("trophies") or {}) if profile else {}
            remote_platinum = int(trophies.get("platinum") or 0)
            perfect_count = remote_platinum or db_perf or 0
            account_obj = {
                "account_id": (profile.get("online_id") or profile.get("account_id") or "") if profile else "",
                "nickname": (profile.get("online_id") if profile else None) or "PlayStation 玩家",
                "avatar_url": (profile.get("avatar_url") or "") if profile else "",
                "total_games_count": max(total_games_count, int(state.get("total_games") or 0), synced_count),
                "synced_games_count": synced_count,
                "last_sync_at": SyncAccountUtil.format_sync_date(state.get("finished_at") or db_latest_ts),
                "country": country_code,
                "country_flag": SyncAccountUtil.country_flag(country_code),
                "region_label": SyncAccountUtil.country_label(country_code),
                "level": int((profile.get("trophy_level") or 0) if profile else 0),
                "level_progress": (profile.get("trophy_level_progress") if profile else None) or "0%",
                "account_value_cny": int(db_val or 0),
                "total_playtime_hours": db_play_hours or 0,
                "perfect_games_count": perfect_count,
                "unplayed_games_count": db_unplayed or 0,
                "completion_rate": f"{round((perfect_count / synced_count) * 100, 1)}%" if synced_count > 0 else "0%",
                "about_me": ((profile.get("about_me") or "").strip() if profile else ""),
                "trophies": {
                    "platinum": int(trophies.get("platinum") or 0),
                    "gold": int(trophies.get("gold") or 0),
                    "silver": int(trophies.get("silver") or 0),
                    "bronze": int(trophies.get("bronze") or 0),
                },
            }
        return make_board_card(self.platform, self.env_var_name, ready, has_env_key, account_obj, None, state)

    async def run(self) -> dict:
        npsso = psn_sync_service.get_active_npsso()
        if not npsso:
            raise HTTPException(status_code=400, detail="请先在弹窗完成 PlayStation 授权。")
        return await psn_sync_service.start_sync_task(npsso=npsso)

    def status(self) -> dict:
        return psn_sync_service.get_sync_state()

    def cancel(self) -> None:
        psn_sync_service.cancel_sync()
