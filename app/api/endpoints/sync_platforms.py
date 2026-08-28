from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.response import ApiResponse
from app.schemas.sync import (
    AuthorizeOut,
    AuthorizeRequest,
    BindRequest,
    SyncBoardCard,
    SyncBoardListOut,
    SyncRunIn,
)
from app.services.sync.strategies.facade import sync_facade

router = APIRouter(prefix="/sync", tags=["多平台数字同步"])


@router.get("/boards", response_model=ApiResponse[SyncBoardListOut], summary="授权看板")
async def list_sync_boards(
    platform: Optional[str] = Query(None, description="平台标识；省略则返回全部平台"),
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse.ok(await sync_facade.list_boards(db, platform))


@router.post("/authorize", response_model=ApiResponse[AuthorizeOut], summary="账号授权")
async def authorize_platform(
    payload: AuthorizeRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    base = str(request.base_url).rstrip("/")
    return ApiResponse.ok(await sync_facade.authorize(db, payload, public_base_url=base))


@router.post("/bind", response_model=ApiResponse[SyncBoardCard], summary="认证绑定")
async def bind_platform(payload: BindRequest, db: AsyncSession = Depends(get_db)):
    return ApiResponse.ok(await sync_facade.bind(db, payload))


@router.delete("/bindings/{platform}", response_model=ApiResponse[dict], summary="解除绑定")
async def unbind_platform(platform: str):
    return ApiResponse.ok(await sync_facade.unbind(platform))


@router.post("/run", response_model=ApiResponse[dict], summary="立即同步")
async def run_platform_sync(payload: SyncRunIn):
    return ApiResponse.ok(await sync_facade.run(payload))


@router.get("/run/{platform}", response_model=ApiResponse[dict], summary="同步进度")
async def get_run_status(platform: str):
    return ApiResponse.ok(sync_facade.status(platform))


@router.post("/run/{platform}/cancel", response_model=ApiResponse[dict], summary="取消同步")
async def cancel_run(platform: str):
    return ApiResponse.ok(sync_facade.cancel(platform))
