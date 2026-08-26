from fastapi import APIRouter, Query
from typing import List, Optional
from app.schemas.game import ScrapedGameItem
from app.services.igdb_service import igdb_service

router = APIRouter()

@router.get("/search", response_model=List[ScrapedGameItem], summary="多源在线搜索游戏元数据")
async def search_games(
    query: Optional[str] = Query(None, description="游戏名称/关键词 (query)"),
    q: Optional[str] = Query(None, description="游戏名称/关键词 (q)"),
    source: str = Query("all", description="数据源: all (全网聚合), igdb, rawg, steam 等")
):
    search_keyword = (query or q or "").strip()
    if not search_keyword:
        return []
    return await igdb_service.search_games(query=search_keyword, source=(source or "all").lower())
