from typing import Any, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import PlayStatusEnum
from app.models.game import GameRepo, GameUserRepo
from app.schemas.sync import SyncBoardCard
from app.services.game.price_service import sum_reference_value_cny


def make_board_card(
    platform: str,
    env_var_name: str,
    ready: bool,
    has_env_key: bool,
    account: Optional[dict[str, Any]],
    session_error: Optional[str],
    sync_state: Optional[dict[str, Any]] = None,
) -> SyncBoardCard:
    return SyncBoardCard(
        platform=platform,
        has_env_key=has_env_key,
        ready=ready,
        env_var_name=env_var_name,
        account=account,
        session_error=session_error,
        sync_state=sync_state or {},
    )


async def get_platform_db_aggregates(
    db: AsyncSession, platform_condition
) -> Tuple[int, float, float, int, int, Optional[str]]:
    stmt = (
        select(GameUserRepo)
        .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
        .where(platform_condition, GameUserRepo.is_deleted == 0, GameRepo.is_deleted == 0)
    )
    collections = (await db.execute(stmt)).scalars().all()
    latest_ts = None
    for item in collections:
        ts = item.updated_at or item.created_at
        if ts:
            ts_iso = ts.isoformat() if hasattr(ts, "isoformat") else str(ts)
            if latest_ts is None or ts_iso > latest_ts:
                latest_ts = ts_iso
    return (
        len(collections),
        round(sum(float(item.play_hours or 0.0) for item in collections), 1),
        round(sum_reference_value_cny(collections), 0),
        sum(item.status == PlayStatusEnum.PLATINUM.value for item in collections),
        sum(item.status == PlayStatusEnum.UNPLAYED.value for item in collections),
        latest_ts,
    )
