from typing import List, Optional

from fastapi import APIRouter, Query

from app.common.enums import SourceEnum
from app.schemas.game import ScrapedGameItem
from app.schemas.hardware import ScrapedHardwareItem
from app.schemas.response import ApiResponse
from app.services.scrape.game_scraper import game_scraper_service
from app.services.scrape.hardware_scraper import hardware_scraper_service

router = APIRouter()


@router.get("/games", response_model=ApiResponse[List[ScrapedGameItem]], summary="多源检索游戏元数据")
async def search_games(
    query: Optional[str] = Query(None, description="游戏名称/关键词"),
    source: str = Query(SourceEnum.ALL.value, description="数据源: ALL, IGDB, RAWG, STEAM 等"),
):
    search_keyword = (query or "").strip()
    if not search_keyword:
        return ApiResponse.ok([])
    return ApiResponse.ok(await game_scraper_service.search_games(
        query=search_keyword,
        source=(source or SourceEnum.ALL.value).lower(),
    ))


@router.get("/hardware", response_model=ApiResponse[List[ScrapedHardwareItem]], summary="多源检索硬件元数据")
async def search_hardware(query: str = Query(..., min_length=1, description="搜索关键字")):
    return ApiResponse.ok(await hardware_scraper_service.search_hardware(query))
