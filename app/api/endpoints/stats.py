from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.game import DashboardStatsOut
from app.schemas.response import ApiResponse
from app.services.common.stats_service import stats_service

router = APIRouter()


@router.get("/dashboard", response_model=ApiResponse[DashboardStatsOut], summary="资产看板")
async def get_dashboard_stats(db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await stats_service.get_dashboard_stats(db))
