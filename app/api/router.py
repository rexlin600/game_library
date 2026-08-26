from fastapi import APIRouter
from app.api.endpoints import scrape, games, stats, common, hardware, steam, sync_platforms

api_router = APIRouter()

api_router.include_router(common.router, prefix="/common", tags=["Common Enums & Constants"])
api_router.include_router(scrape.router, prefix="/scrape", tags=["Scraper"])
api_router.include_router(games.router, prefix="/games", tags=["Games & Collections"])
api_router.include_router(hardware.router, prefix="/hardware", tags=["Hardware & Devices"])
api_router.include_router(steam.router, tags=["Steam Library Sync"])
api_router.include_router(sync_platforms.router, tags=["Multi-Platform Console Digital Sync"])
api_router.include_router(stats.router, prefix="/stats", tags=["Dashboard & Stats"])


