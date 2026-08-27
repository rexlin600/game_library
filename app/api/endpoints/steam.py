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

@router.get("/auth")
async def steam_openid_auth(request: Request):
    """发起 Steam 官方 OpenID 2.0 授权登录跳转"""
    base_url = str(request.base_url).rstrip("/")
    return_to = f"{base_url}/api/steam/auth-callback"
    auth_url = steam_sync_service.build_openid_login_url(return_to)
    return RedirectResponse(url=auth_url)

@router.get("/auth-callback")
async def steam_openid_callback(request: Request):
    """处理 Steam 官方 OpenID 2.0 回调并完成会话建立"""
    from fastapi.responses import HTMLResponse
    params = dict(request.query_params)
    steam_id = await steam_sync_service.verify_openid_callback(params)
    
    if not steam_id:
        return HTMLResponse(
            content="""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Steam 授权失败</title></head>
<body style="font-family: system-ui; text-align: center; padding: 50px; background: #0f172a; color: #f87171;">
  <h2>❌ Steam 授权校验未通过</h2>
  <p style="color: #94a3b8; font-size: 14px;">未能从 Steam 返回信息中获取到有效的 SteamID64，请重试或在弹窗中手动输入。</p>
  <button onclick="window.close()" style="margin-top:20px;padding:10px 20px;background:#334155;color:#fff;border:none;border-radius:8px;cursor:pointer;">关闭窗口</button>
</body>
</html>""",
            status_code=400
        )
    
    # 尝试拉取资料并写入当前会话
    profile = None
    try:
        profile = await steam_sync_service.fetch_player_summary(steam_id)
    except Exception:
        pass
    steam_sync_service.set_active_account(steam_id, profile)

    return HTMLResponse(
        content=f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Steam 授权成功</title></head>
<body style="font-family: system-ui; text-align: center; padding: 50px; background: #0f172a; color: #fff;">
  <div style="max-width: 420px; margin: 0 auto; background: #1e293b; padding: 30px; border-radius: 16px; border: 1px solid #334155; box-shadow: 0 10px 25px rgba(0,0,0,0.5);">
    <h2 style="color: #60a5fa; margin-top: 0;">🎮 Steam 授权成功</h2>
    <p style="color: #cbd5e1; font-size: 14px;">已成功连接 SteamID: <strong style="color:#38bdf8;font-family:monospace;">{steam_id}</strong></p>
    <p style="color: #94a3b8; font-size: 12px; margin-top: 15px;">正在返回主页面并刷新状态...</p>
  </div>
  <script>
    if (window.opener) {{
      window.opener.postMessage({{ type: 'STEAM_AUTH_SUCCESS', steam_id: '{steam_id}' }}, '*');
      setTimeout(() => window.close(), 1200);
    }} else {{
      setTimeout(() => window.location.href = '/#/auth?platform=Steam', 1500);
    }}
  </script>
</body>
</html>"""
    )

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
