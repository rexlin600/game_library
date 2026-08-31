from fastapi import APIRouter
from app.api.endpoints import scrape, games, guides, stats, hardware, steam, sync_platforms, common

api_router = APIRouter()

api_router.include_router(common.router, prefix="/common", tags=["公共选项"])
api_router.include_router(scrape.router, prefix="/scrape", tags=["刮削搜索"])
api_router.include_router(games.router, prefix="/games", tags=["游戏与藏品"])
api_router.include_router(guides.router, prefix="/games", tags=["游戏攻略"])
api_router.include_router(hardware.router, prefix="/hardware", tags=["硬件设备"])
api_router.include_router(steam.router)
api_router.include_router(sync_platforms.router)
api_router.include_router(stats.router, prefix="/stats", tags=["资产看板"])


