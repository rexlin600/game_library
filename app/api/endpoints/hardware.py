from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.hardware import (
    HardwareAssetCreate,
    HardwareAssetRead,
    HardwareAssetUpdate,
    HardwareCountsOut,
    HardwareCreate,
    HardwareListOut,
    HardwareRead,
    HardwareUpdate,
    ScrapedHardwareItem,
)
from app.schemas.response import ApiResponse
from app.services.hardware.hardware_service import hardware_service

router = APIRouter()


@router.get("", response_model=ApiResponse[HardwareListOut], summary="分页列表")
async def list_hardware(
    category: Optional[str] = Query(None, description="硬件分类 (主机, PC/掌机, 手柄, 键鼠, 其他)"),
    status: Optional[str] = Query(None, description="服役状态 (active, idle, collected, repairing, sold)"),
    q: Optional[str] = Query(None, description="搜索关键字 (设备名/品牌/规格/原名)"),
    sort_by: str = Query("created_at_desc", description="排序方式"),
    page: int = Query(1, ge=1, description="当前页码，从1开始"),
    page_size: int = Query(24, ge=1, le=100, description="每页条数，默认24条（3排×8个）"),
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(await hardware_service.list_hardware(
        db, category, status, q, sort_by, page, page_size
    ))


@router.get("/counts", response_model=ApiResponse[HardwareCountsOut], summary="硬件数量")
async def hardware_counts(db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await hardware_service.hardware_counts(db))


@router.post("", response_model=ApiResponse[HardwareRead], summary="录入硬件")
async def create_hardware(payload: HardwareCreate, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await hardware_service.create_hardware(db, payload))


@router.get("/{hardware_id}", response_model=ApiResponse[HardwareRead], summary="硬件详情")
async def get_hardware(hardware_id: int, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await hardware_service.get_hardware(db, hardware_id))


@router.patch("/{hardware_id}", response_model=ApiResponse[HardwareRead], summary="更新硬件")
async def update_hardware(hardware_id: int, payload: HardwareUpdate, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await hardware_service.update_hardware(db, hardware_id, payload))


@router.delete("/{hardware_id}", response_model=ApiResponse[dict], summary="删除硬件")
async def delete_hardware(hardware_id: int, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await hardware_service.delete_hardware(db, hardware_id))


@router.post(
    "/{hardware_id}/calibrate",
    response_model=ApiResponse[HardwareRead],
    summary="校准硬件",
)
async def calibrate_hardware(
    hardware_id: int,
    payload: ScrapedHardwareItem,
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(await hardware_service.calibrate_hardware(db, hardware_id, payload))


@router.post("/{hardware_id}/assets", response_model=ApiResponse[HardwareAssetRead], summary="新增硬件版本")
async def add_hardware_asset(
    hardware_id: int,
    payload: HardwareAssetCreate,
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(await hardware_service.add_asset(db, hardware_id, payload))


@router.patch(
    "/{hardware_id}/assets/{asset_id}",
    response_model=ApiResponse[HardwareAssetRead],
    summary="更新硬件版本",
)
async def update_hardware_asset(
    hardware_id: int,
    asset_id: int,
    payload: HardwareAssetUpdate,
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(await hardware_service.update_asset(db, hardware_id, asset_id, payload))


@router.delete(
    "/{hardware_id}/assets/{asset_id}",
    response_model=ApiResponse[dict],
    summary="删除硬件版本",
)
async def delete_hardware_asset(
    hardware_id: int,
    asset_id: int,
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(await hardware_service.delete_asset(db, hardware_id, asset_id))
