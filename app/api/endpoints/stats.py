from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, exists
from collections import Counter

from app.core.database import get_db
from app.models.game import GameRepo, GameUserRepo
from app.models.hardware import GameHardware, GameUserHardware
from app.schemas.game import DashboardStatsOut
from app.common.consts import CURRENCY_EXCHANGE_RATES

router = APIRouter()

@router.get("/dashboard", response_model=DashboardStatsOut, summary="获取全景资产与金额统计看板 (区分游戏与硬件)")
async def get_dashboard_stats(
    platform: Optional[str] = Query(None, description="按平台筛选"),
    media_type: Optional[str] = Query(None, description="按介质筛选"),
    db: AsyncSession = Depends(get_db)
):
    # 1. 全部游戏始终表示用户当前可见的收藏，不把公共 game_repo 元数据当作用户拥有游戏。
    stmt_global_total = (
        select(func.count(func.distinct(GameUserRepo.game_repo_id)))
        .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
        .where(GameRepo.is_deleted == 0, GameUserRepo.is_deleted == 0)
    )
    global_total_games = (await db.execute(stmt_global_total)).scalar_one() or 0

    # 2. 全局各平台独立游戏数量分布（供左侧栏徽标稳定使用）
    stmt_platform_dist = (
        select(GameUserRepo.platform, func.count(func.distinct(GameUserRepo.game_repo_id)))
        .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
        .where(GameRepo.is_deleted == 0, GameUserRepo.is_deleted == 0)
        .group_by(GameUserRepo.platform)
    )
    res_platform = await db.execute(stmt_platform_dist)
    platform_counter = {row[0]: row[1] for row in res_platform.all() if row[0]}

    # 3. 全局游戏藏品总金额统计 (所有平台未删除藏品)
    stmt_all_collections = select(GameUserRepo).where(GameUserRepo.is_deleted == 0)
    all_collections = (await db.execute(stmt_all_collections)).scalars().all()
    global_game_cost = 0.0
    for item in all_collections:
        rate = CURRENCY_EXCHANGE_RATES.get((item.purchase_currency or "CNY").upper(), 1.0)
        global_game_cost += (item.reference_price or 0.0) * rate
    global_game_cost_cny = round(global_game_cost, 2)

    # 4. 硬件设备款数与资产明细统计
    stmt_hw_count = select(func.count(GameHardware.id)).where(GameHardware.is_deleted == 0)
    total_hardware_count = (await db.execute(stmt_hw_count)).scalar_one() or 0

    stmt_hw_assets = select(GameUserHardware).where(GameUserHardware.is_deleted == 0)
    hw_assets = (await db.execute(stmt_hw_assets)).scalars().all()
    total_hardware_assets = len(hw_assets)
    hardware_cost = 0.0
    for a in hw_assets:
        rate = CURRENCY_EXCHANGE_RATES.get(str(a.purchase_currency or "CNY").upper(), 1.0)
        hardware_cost += (a.purchase_price or 0.0) * rate
    global_hardware_cost_cny = round(hardware_cost, 2)
    global_total_cost_cny = round(global_game_cost_cny + global_hardware_cost_cny, 2)

    # 5. 构造当前游戏筛选条件
    col_conditions = [GameUserRepo.is_deleted == 0]
    if platform and platform.strip():
        col_conditions.append(GameUserRepo.platform == platform.strip())
    if media_type and media_type.strip():
        col_conditions.append(GameUserRepo.media_type == media_type.strip())

    # 6. 当前筛选条件下的独立游戏总数
    stmt_filtered_games = select(func.count(GameRepo.id)).where(GameRepo.is_deleted == 0)
    if col_conditions:
        stmt_filtered_games = stmt_filtered_games.where(
            exists(
                select(1).where(
                    GameUserRepo.game_repo_id == GameRepo.id,
                    *col_conditions
                )
            )
        )
    filtered_games_count = (await db.execute(stmt_filtered_games)).scalar_one() or 0

    # 7. 当前筛选条件下的介质分布统计
    stmt_collections = select(GameUserRepo).join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id).where(GameRepo.is_deleted == 0)
    if col_conditions:
        stmt_collections = stmt_collections.where(*col_conditions)
    filtered_collections = (await db.execute(stmt_collections)).scalars().all()

    media_counter = Counter()
    for item in filtered_collections:
        if item.media_type:
            media_counter[item.media_type] += 1

    return DashboardStatsOut(
        global_total_games=global_total_games,
        total_games=filtered_games_count,
        global_total_cost_cny=global_total_cost_cny,
        global_game_cost_cny=global_game_cost_cny,
        global_hardware_cost_cny=global_hardware_cost_cny,
        total_cost_cny=global_total_cost_cny,
        game_cost_cny=global_game_cost_cny,
        hardware_cost_cny=global_hardware_cost_cny,
        total_hardware_count=total_hardware_count,
        total_hardware_assets=total_hardware_assets,
        platform_distribution=platform_counter,
        media_distribution=dict(media_counter)
    )
