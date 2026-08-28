from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from app.services.sync.steam_sync_service import steam_sync_service

router = APIRouter(prefix="/steam", tags=["Steam 库同步"])

@router.get("/auth", summary="Steam 授权", include_in_schema=True)
async def steam_openid_auth(request: Request):
    """发起 Steam 官方 OpenID 2.0 授权登录跳转。浏览器跳转，不走 JSON 信封。"""
    base_url = str(request.base_url).rstrip("/")
    return_to = f"{base_url}/api/steam/auth-callback"
    auth_url = steam_sync_service.build_openid_login_url(return_to)
    return RedirectResponse(url=auth_url)

@router.get("/auth-callback", summary="Steam 回调", include_in_schema=True)
async def steam_openid_callback(request: Request):
    """处理 Steam 官方 OpenID 2.0 回调并完成会话建立。返回 HTML 页面，不走 JSON 信封。"""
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

    api_key = steam_sync_service.get_active_api_key()
    bound = False
    if api_key:
        try:
            profile = await steam_sync_service.fetch_player_summary(steam_id, api_key=api_key) or {}
            games, games_err = await steam_sync_service.fetch_owned_games(steam_id, api_key=api_key)
            if games_err and ("无效" in games_err or "未授权" in games_err):
                steam_sync_service.disconnect()
            else:
                profile["total_games_count"] = len(games or [])
                steam_sync_service.set_active_account(steam_id, api_key, profile)
                bound = True
        except Exception:
            pass

    if bound:
        heading = "🎮 Steam 授权成功"
        body = f'已成功连接 SteamID: <strong style="color:#38bdf8;font-family:monospace;">{steam_id}</strong>'
        hint = "正在返回主页面并刷新状态..."
    else:
        heading = "🎮 已取得 SteamID"
        body = f'SteamID: <strong style="color:#38bdf8;font-family:monospace;">{steam_id}</strong>'
        hint = "已取得 SteamID，请回到弹窗填写 Web API Key 后绑定"

    return HTMLResponse(
        content=f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Steam 授权成功</title></head>
<body style="font-family: system-ui; text-align: center; padding: 50px; background: #0f172a; color: #fff;">
  <div style="max-width: 420px; margin: 0 auto; background: #1e293b; padding: 30px; border-radius: 16px; border: 1px solid #334155; box-shadow: 0 10px 25px rgba(0,0,0,0.5);">
    <h2 style="color: #60a5fa; margin-top: 0;">{heading}</h2>
    <p style="color: #cbd5e1; font-size: 14px;">{body}</p>
    <p style="color: #94a3b8; font-size: 12px; margin-top: 15px;">{hint}</p>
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
