"""全库游戏参考发售价自动对账与校准服务。"""

from __future__ import annotations

import asyncio
from typing import Any, Optional

from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.game import GameRepo, GameUserRepo
from app.common.enums import PlatformEnum, SourceEnum
from app.services.game.price_service import (
    is_free_official_price,
    is_missing_official_price,
    is_placeholder_reference_price,
    official_price_to_cny,
    sync_reference_price,
)
from app.services.scrape.store_price_service import (
    fetch_steam_appdetails_price,
    is_known_free_game,
    resolve_official_store_price,
)


class PriceCalibrationService:
    """自动扫描并校准全库缺失、占位或为0的官方标价与参考价格"""

    def __init__(self):
        self._is_calibrating = False

    async def calibrate_single_game(
        self, game: GameRepo, collections: list[GameUserRepo]
    ) -> tuple[Optional[str], Optional[float]]:
        """为单个游戏执行多级商店价格检索与回填"""
        titles = [t for t in (game.title, game.original_title) if t]
        
        # 1. 优先免费游戏判定
        if is_known_free_game(*titles) or is_free_official_price(game.official_price):
            official_price = "免费游玩"
            cny = 0.0
            return official_price, cny

        official_price = None

        # 2. 如果是 Steam 游戏且有 AppID，优先读取官方 AppDetails
        if game.source == SourceEnum.STEAM.value and game.source_id and str(game.source_id).isdigit():
            try:
                official_price = await fetch_steam_appdetails_price(int(game.source_id))
            except Exception:
                pass

        # 3. 尝试全平台通用官方商店检索
        if not official_price or is_missing_official_price(official_price):
            platforms = [col.platform for col in collections if col and col.is_deleted == 0]
            platform = platforms[0] if platforms else PlatformEnum.PC_STEAM.value
            try:
                official_price = await resolve_official_store_price(platform, titles, None)
            except Exception:
                pass

        if official_price and not is_missing_official_price(official_price):
            cny = official_price_to_cny(official_price)
            return official_price, cny

        return None, None

    async def calibrate_zero_prices(
        self, db: AsyncSession, limit: Optional[int] = None
    ) -> dict[str, Any]:
        """批量扫描数据库中参考价格为 0 或缺失的藏品，自动补全真实发售价"""
        if self._is_calibrating:
            return {"status": "busy", "message": "价格校准任务正在运行中"}

        self._is_calibrating = True
        try:
            # 查找所有藏品中存在 reference_price == 0 / NULL，或者主档 official_price 缺失的游戏
            stmt = (
                select(GameRepo)
                .join(GameUserRepo, GameUserRepo.game_repo_id == GameRepo.id)
                .where(
                    GameRepo.is_deleted == 0,
                    GameUserRepo.is_deleted == 0,
                    or_(
                        GameUserRepo.reference_price == 0,
                        GameUserRepo.reference_price.is_(None),
                        GameRepo.official_price.is_(None),
                        GameRepo.official_price == "",
                        GameRepo.official_price == "¥0.00",
                    ),
                )
                .distinct()
            )
            if limit:
                stmt = stmt.limit(limit)

            games = (await db.execute(stmt)).scalars().all()
            if not games:
                return {"status": "success", "scanned": 0, "updated": 0, "message": "所有游戏参考价格均已完整就绪"}

            semaphore = asyncio.Semaphore(5)
            updated_count = 0
            free_count = 0

            async def process_game(game: GameRepo):
                nonlocal updated_count, free_count
                async with semaphore:
                    col_stmt = select(GameUserRepo).where(
                        GameUserRepo.game_repo_id == game.id,
                        GameUserRepo.is_deleted == 0,
                    )
                    collections = (await db.execute(col_stmt)).scalars().all()
                    
                    # 如果已经是合法的非零官方价，只更新其下的 0 参考价藏品
                    if game.official_price and not is_missing_official_price(game.official_price):
                        cny = official_price_to_cny(game.official_price)
                        if cny is not None:
                            changed = False
                            for col in collections:
                                if col.reference_price == 0 or is_placeholder_reference_price(col.reference_price):
                                    col.reference_price = cny
                                    changed = True
                            if changed:
                                updated_count += 1
                            return

                    # 重新从官方商店解析标价
                    official_price, cny = await self.calibrate_single_game(game, collections)
                    if official_price and cny is not None:
                        game.official_price = official_price
                        for col in collections:
                            if col.reference_price == 0 or col.reference_price is None or is_placeholder_reference_price(col.reference_price):
                                col.reference_price = cny
                        if cny == 0.0:
                            free_count += 1
                        updated_count += 1

            await asyncio.gather(*(process_game(g) for g in games))
            await db.commit()

            return {
                "status": "success",
                "scanned": len(games),
                "updated": updated_count,
                "free_games": free_count,
                "message": f"成功校准 {updated_count} 款游戏的价格数据！",
            }
        finally:
            self._is_calibrating = False


price_calibration_service = PriceCalibrationService()
