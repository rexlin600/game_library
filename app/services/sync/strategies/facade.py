from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import SyncPlatformEnum
from app.schemas.sync import AuthorizeOut, SyncBoardCard, SyncBoardListOut, SyncRunIn
from app.services.sync.strategies.epic import EpicStrategy
from app.services.sync.strategies.nintendo import NintendoStrategy
from app.services.sync.strategies.psn import PsnStrategy
from app.services.sync.strategies.steam import SteamStrategy
from app.services.sync.strategies.xbox import XboxStrategy
from app.utils.text_util import TextUtil


class SyncFacade:
    def __init__(self, strategies: dict):
        self._strategies = strategies

    def _get(self, platform: str):
        key = (getattr(platform, "value", platform) or "").upper().strip()
        if key not in self._strategies:
            raise HTTPException(status_code=400, detail="不支持的平台类型")
        return self._strategies[key]

    async def list_boards(self, db: AsyncSession, platform: str | None) -> SyncBoardListOut:
        if platform:
            card = await self._get(platform).board(db)
            return SyncBoardListOut(items=[card])
        items = []
        for code in SyncPlatformEnum:
            items.append(await self._strategies[code.value].board(db))
        return SyncBoardListOut(items=items)

    async def authorize(self, db: AsyncSession, payload, *, public_base_url: str) -> AuthorizeOut:
        strategy = self._get(payload.platform)
        steam_id = str(getattr(payload, "steam_id", None) or "").strip()
        if payload.platform == SyncPlatformEnum.STEAM.value and TextUtil.has_text(steam_id):
            return await strategy.authorize(db, payload, public_base_url=public_base_url)
        return await strategy.prepare_authorize(payload, public_base_url=public_base_url)

    async def bind(self, db: AsyncSession, payload) -> SyncBoardCard:
        return await self._get(payload.platform).bind(db, payload)

    async def unbind(self, platform: str) -> dict:
        strategy = self._get(platform)
        await strategy.unbind()
        return {"status": "success", "message": f"{strategy.platform} 会话已重置"}

    async def run(self, payload: SyncRunIn) -> dict:
        return await self._get(payload.platform).run()

    def status(self, platform: str) -> dict:
        return self._get(platform).status()

    def cancel(self, platform: str) -> dict:
        strategy = self._get(platform)
        strategy.cancel()
        return {"status": "success", "message": f"{strategy.platform} 同步任务已取消"}


sync_facade = SyncFacade({
    SyncPlatformEnum.STEAM.value: SteamStrategy(),
    SyncPlatformEnum.EPIC.value: EpicStrategy(),
    SyncPlatformEnum.PSN.value: PsnStrategy(),
    SyncPlatformEnum.XBOX.value: XboxStrategy(),
    SyncPlatformEnum.NINTENDO.value: NintendoStrategy(),
})
