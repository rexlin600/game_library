from datetime import datetime
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Request, Body
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.core.config import settings
from app.services.steam_sync_service import steam_sync_service

router = APIRouter(prefix="/steam", tags=["Steam 库同步"])

class SteamSyncRequest(BaseModel):
    steam_id: Optional[str] = None
    api_key: Optional[str] = None

@router.get("/account")
async def get_steam_account():
    """获取当前 Steam 凭证配置状态（来自环境变量或内存）"""
    has_env_key = bool(settings.STEAM_WEB_API_KEY and settings.STEAM_WEB_API_KEY.strip())
    state = steam_sync_service.get_sync_state()
    
    return {
        "bound": has_env_key or bool(state.get("total_games")),
        "has_api_key": has_env_key,
        "env_var_name": "STEAM_WEB_API_KEY",
        "account": None
    }

@router.post("/sync")
async def start_steam_sync(payload: Optional[SteamSyncRequest] = None):
    """启动 Steam 数字版游戏库增量对账同步任务（一次性凭证传入）"""
    steam_id = payload.steam_id if payload else None
    api_key = payload.api_key if payload else None
    
    result = await steam_sync_service.start_sync_task(steam_id, api_key)
    return result

@router.get("/sync/status")
async def get_steam_sync_status():
    """获取当前 Steam 同步任务的实时进度"""
    return steam_sync_service.get_sync_state()

@router.post("/sync/cancel")
async def cancel_steam_sync():
    """取消当前正在运行的同步任务"""
    steam_sync_service.cancel_sync_task()
    return {"message": "已发出取消同步指令"}
