from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from collections import Counter

from app.core.database import get_db
from app.models.game import GameRepo, GameUserRepo
from app.models.hardware import GameHardware, GameUserHardware
from app.schemas.game import DashboardStatsOut
from app.common.consts import CURRENCY_EXCHANGE_RATES

router = APIRouter()

def _get_platform_condition(platform_str: str):
    p = platform_str.strip()
    p_lower = p.lower()
    if p_lower in ("psn", "playstation", "ps"):
        return GameUserRepo.platform.in_(["PlayStation 5", "PlayStation 4", "PlayStation", "PS5", "PS4", "PS3", "PSV"])
    elif p_lower in ("switch", "nintendo switch", "ns"):
        return GameUserRepo.platform.in_(["Nintendo Switch", "Nintendo Switch 2", "NS", "Switch"])
    elif p_lower in ("steam", "pc / steam", "pc/steam"):
        return GameUserRepo.platform.in_(["PC / Steam", "Steam", "PC", "Windows"])
    elif p_lower in ("xbox", "xbox series x|s", "xbox series", "xbox one", "xbox 360"):
        return GameUserRepo.platform.in_(["Xbox Series X|S", "Xbox One", "Xbox 360", "Xbox"])
    elif p_lower in ("epic", "epic games", "pc / epic", "pc/epic"):
        return GameUserRepo.platform.in_(["PC / Epic", "Epic Games", "Epic"])
    return GameUserRepo.platform == p

@router.get("/dashboard", response_model=DashboardStatsOut, summary="获取全景资产与金额统计看板 (区分游戏与硬件)")
async def get_dashboard_stats(db: AsyncSession = Depends(get_db)):
    # 看板永远使用全局口径，不能跟随当前页面的平台或介质筛选状态。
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

    # 3. 全部个人游戏藏品与介质分布。
    stmt_all_collections = (
        select(GameUserRepo)
        .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
        .where(GameUserRepo.is_deleted == 0, GameRepo.is_deleted == 0)
    )
    all_collections = (await db.execute(stmt_all_collections)).scalars().all()
    media_counter = Counter(item.media_type for item in all_collections if item.media_type)
    physical_count = media_counter.get("实体光盘", 0) + media_counter.get("实体卡带", 0)
    digital_count = media_counter.get("数字版", 0)
    # “总投入”只统计用户实际录入/购买的游戏版本。平台同步记录中的
    # reference_price 是官方参考价，不代表用户已支付金额，不能计入支出。
    global_game_cost = 0.0
    for item in all_collections:
        if item.entry_type == "sync":
            continue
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

    return DashboardStatsOut(
        global_total_games=global_total_games,
        global_total_collections=len(all_collections),
        physical_count=physical_count,
        digital_count=digital_count,
        total_games=global_total_games,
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
