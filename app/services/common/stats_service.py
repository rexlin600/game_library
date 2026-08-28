from collections import Counter

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.consts import CURRENCY_EXCHANGE_RATES
from app.common.enums import HardwareStatusEnum, MediaTypeEnum
from app.models.game import GameRepo, GameUserRepo
from app.models.hardware import GameHardware, GameUserHardware
from app.schemas.game import DashboardStatsOut
from app.services.game.price_service import reference_value_to_cny


class StatsService:
    async def get_dashboard_stats(self, db: AsyncSession) -> DashboardStatsOut:
        stmt_global_total = (
            select(func.count(func.distinct(GameUserRepo.game_repo_id)))
            .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
            .where(GameRepo.is_deleted == 0, GameUserRepo.is_deleted == 0)
        )
        global_total_games = (await db.execute(stmt_global_total)).scalar_one() or 0

        stmt_platform_dist = (
            select(GameUserRepo.platform, func.count(func.distinct(GameUserRepo.game_repo_id)))
            .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
            .where(GameRepo.is_deleted == 0, GameUserRepo.is_deleted == 0)
            .group_by(GameUserRepo.platform)
        )
        platform_counter = {
            row[0]: row[1]
            for row in (await db.execute(stmt_platform_dist)).all()
            if row[0]
        }

        stmt_media_dist = (
            select(GameUserRepo.media_type, func.count(GameUserRepo.id))
            .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
            .where(GameUserRepo.is_deleted == 0, GameRepo.is_deleted == 0)
            .group_by(GameUserRepo.media_type)
        )
        media_rows = (await db.execute(stmt_media_dist)).all()
        media_counter = Counter({row[0]: row[1] for row in media_rows if row[0]})
        physical_count = media_counter.get(MediaTypeEnum.PHYSICAL_DISC.value, 0) + media_counter.get(
            MediaTypeEnum.PHYSICAL_CARTRIDGE.value, 0
        )
        digital_count = media_counter.get(MediaTypeEnum.DIGITAL.value, 0)

        stmt_collection_totals = (
            select(
                func.count(GameUserRepo.id),
                func.coalesce(func.sum(GameUserRepo.play_hours), 0.0),
            )
            .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
            .where(GameUserRepo.is_deleted == 0, GameRepo.is_deleted == 0)
        )
        collection_total, total_play_hours_raw = (await db.execute(stmt_collection_totals)).one()
        global_total_collections = int(collection_total or 0)
        total_play_hours = round(float(total_play_hours_raw or 0.0), 1)

        stmt_reference_prices = (
            select(GameUserRepo.reference_price, GameUserRepo.purchase_currency)
            .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
            .where(GameUserRepo.is_deleted == 0, GameRepo.is_deleted == 0)
        )
        global_game_cost_cny = round(
            sum(
                reference_value_to_cny(row[0], row[1])
                for row in (await db.execute(stmt_reference_prices)).all()
            ),
            2,
        )

        total_hardware_count = (
            await db.execute(select(func.count(GameHardware.id)).where(GameHardware.is_deleted == 0))
        ).scalar_one() or 0

        hw_assets = (
            await db.execute(select(GameUserHardware).where(GameUserHardware.is_deleted == 0))
        ).scalars().all()
        hardware_cost = 0.0
        hw_status_counter = Counter()
        for asset in hw_assets:
            rate = CURRENCY_EXCHANGE_RATES.get(str(asset.purchase_currency or "CNY").upper(), 1.0)
            hardware_cost += (asset.purchase_price or 0.0) * rate
            status_str = str(getattr(asset.status, "value", asset.status) or "")
            if status_str:
                hw_status_counter[status_str] += 1
        global_hardware_cost_cny = round(hardware_cost, 2)
        global_total_cost_cny = round(global_game_cost_cny + global_hardware_cost_cny, 2)

        return DashboardStatsOut(
            global_total_games=global_total_games,
            global_total_collections=global_total_collections,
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
            total_hardware_assets=len(hw_assets),
            total_play_hours=total_play_hours,
            hardware_status_distribution=dict(hw_status_counter),
            hardware_active_count=hw_status_counter.get(HardwareStatusEnum.ACTIVE.value, 0),
            hardware_idle_count=hw_status_counter.get(HardwareStatusEnum.IDLE.value, 0),
            hardware_collected_count=hw_status_counter.get(HardwareStatusEnum.COLLECTED.value, 0),
            hardware_repairing_count=hw_status_counter.get(HardwareStatusEnum.REPAIRING.value, 0),
            hardware_sold_count=hw_status_counter.get(HardwareStatusEnum.SOLD.value, 0),
            platform_distribution=platform_counter,
            media_distribution=dict(media_counter),
        )


stats_service = StatsService()
