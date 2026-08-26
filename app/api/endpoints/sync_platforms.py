from fastapi import APIRouter, HTTPException, Query, Body, Depends
from typing import Optional, Dict, Any
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.models.game import GameUserRepo
from app.services.psn_sync_service import psn_sync_service
from app.services.xbox_sync_service import xbox_sync_service
from app.services.nintendo_sync_service import nintendo_sync_service
from app.services.steam_sync_service import steam_sync_service
from app.services.epic_sync_service import epic_sync_service
from app.services.sync_reconciliation import (
    SYNC_RESET_PLATFORMS,
    clear_game_library_data,
    reset_synced_digital_collections,
)

router = APIRouter(prefix="/sync", tags=["Multi-Platform Console Digital Sync"])

_nintendo_verifier_cache: Dict[str, str] = {}


@router.post("/reset-requested-platforms", summary="安全清理指定平台的自动同步藏品，供重建同步身份使用")
async def reset_requested_platforms(db: AsyncSession = Depends(get_db)):
    """只清理 PS/Xbox/Steam/Epic 的自动同步数字版；不碰 NS、硬件、手工数据和主档素材。"""
    removed = await reset_synced_digital_collections(db, SYNC_RESET_PLATFORMS)
    await db.commit()
    return {
        "status": "success",
        "removed": removed,
        "platforms": sorted(SYNC_RESET_PLATFORMS),
        "message": "已安全清理指定平台的自动同步藏品，请分别执行一次完整同步重建关联。",
    }


@router.post("/clear-game-library", summary="物理清空游戏资料库和游戏藏品，不影响硬件")
async def clear_game_library(db: AsyncSession = Depends(get_db)):
    removed = await clear_game_library_data(db)
    await db.commit()
    return {
        "status": "success",
        "removed": removed,
        "message": "游戏资料库与游戏藏品已清空；硬件、封面文件和配置未受影响。",
    }

@router.get("/ready-status", summary="批量查询所有平台的直接可同步就绪状态")
async def get_all_platforms_ready_status() -> Dict[str, bool]:
    epic_ready = await epic_sync_service.has_valid_session()
    return {
        "STEAM": bool(settings.STEAM_WEB_API_KEY and settings.STEAM_WEB_API_KEY.strip()),
        "EPIC": bool(epic_ready),
        "PSN": bool(settings.PSN_NPSSO_TOKEN and settings.PSN_NPSSO_TOKEN.strip()),
        "XBOX": bool(settings.XBOX_API_KEY and settings.XBOX_API_KEY.strip()),
        "NINTENDO": bool(nintendo_sync_service.has_valid_session())
    }

@router.get("/status", summary="查询指定平台的后台同步任务进度")
async def get_platform_sync_status(platform: str = Query(..., description="平台标识: STEAM, EPIC, PSN, XBOX, NINTENDO")):
    p = platform.upper().strip()
    if p == "STEAM":
        return steam_sync_service.get_sync_state()
    elif p == "EPIC":
        return epic_sync_service.get_sync_state()
    elif p == "PSN":
        return psn_sync_service.get_sync_state()
    elif p == "XBOX":
        return xbox_sync_service.get_sync_state()
    elif p == "NINTENDO":
        return nintendo_sync_service.get_sync_state()
    else:
        raise HTTPException(status_code=400, detail="不支持的平台类型")

@router.get("/account", summary="获取指定平台的凭证状态（无状态只读）")
async def get_platform_account(
    platform: str = Query(..., description="平台标识: STEAM, EPIC, PSN, XBOX, NINTENDO"),
    db: AsyncSession = Depends(get_db)
):
    p = platform.upper().strip()
    
    if p == "STEAM":
        has_env_key = bool(settings.STEAM_WEB_API_KEY and settings.STEAM_WEB_API_KEY.strip())
        state = steam_sync_service.get_sync_state()
        stmt = select(func.count(GameUserRepo.id)).where(GameUserRepo.platform == "PC / Steam", GameUserRepo.is_deleted == 0)
        synced_count = (await db.execute(stmt)).scalar_one() or 0
        account_obj = None
        if has_env_key:
            steam_id = steam_sync_service.get_active_steam_id()
            if steam_id:
                profile = steam_sync_service.get_active_profile()
                if not profile:
                    try:
                        profile = await steam_sync_service.fetch_player_summary(steam_id)
                        if profile:
                            steam_sync_service.set_active_account(steam_id, profile)
                    except Exception:
                        pass
                remote_count = 0
                try:
                    games, _ = await steam_sync_service.fetch_owned_games(steam_id)
                    remote_count = len(games)
                except Exception:
                    pass
                final_total = max(remote_count, state.get("total_games", 0), synced_count)
                nickname = profile.get("persona_name", f"Steam 玩家_{steam_id[-4:]}") if profile else f"Steam 玩家_{steam_id[-4:]}"
                avatar_url = profile.get("avatar_full", profile.get("avatar_url", "https://images.unsplash.com/photo-1550745165-9bc0b252726f?auto=format&fit=crop&w=600&q=80")) if profile else "https://images.unsplash.com/photo-1550745165-9bc0b252726f?auto=format&fit=crop&w=600&q=80"
                account_obj = {
                    "account_id": steam_id,
                    "nickname": nickname,
                    "avatar_url": avatar_url,
                    "total_games_count": final_total,
                    "synced_games_count": synced_count,
                    "last_sync_at": state.get("finished_at")
                }
        return {
            "platform": "STEAM",
            "has_env_key": bool(has_env_key and account_obj is not None),
            "env_var_name": "STEAM_WEB_API_KEY",
            "account": account_obj
        }
    elif p == "EPIC":
        profile, session_error = await epic_sync_service.session_profile()
        stmt = select(func.count(GameUserRepo.id)).where(GameUserRepo.platform == "PC / Epic", GameUserRepo.is_deleted == 0)
        synced_count = (await db.execute(stmt)).scalar_one() or 0
        if not profile:
            return {
                "platform": "EPIC",
                "has_env_key": False,
                "env_var_name": "Epic 授权会话",
                "account": None,
                "session_error": session_error or "Epic 授权会话不存在或已失效，请重新连接。"
            }
        state = epic_sync_service.get_sync_state()
        final_total = max(profile.get("games_available", 0), state.get("total_games", 0), synced_count)
        return {
            "platform": "EPIC",
            "has_env_key": True,
            "env_var_name": "Epic 授权会话",
            "account": {
                "account_id": profile["account_id"],
                "nickname": profile["nickname"],
                "avatar_url": "https://images.unsplash.com/photo-1550745165-9bc0b252726f?auto=format&fit=crop&w=600&q=80",
                "total_games_count": final_total,
                "synced_games_count": synced_count,
                "last_sync_at": state.get("finished_at")
            },
            "session_error": None
        }
    elif p == "PSN":
        has_env_key = bool(settings.PSN_NPSSO_TOKEN and settings.PSN_NPSSO_TOKEN.strip())
        state = psn_sync_service.get_sync_state()
        stmt = select(func.count(GameUserRepo.id)).where(
            GameUserRepo.platform.in_(["PlayStation 5", "PlayStation 4"]),
            GameUserRepo.is_deleted == 0
        )
        synced_count = (await db.execute(stmt)).scalar_one() or 0
        account_obj = None
        if has_env_key:
            profile, total_games_count = await psn_sync_service.get_or_fetch_profile_and_count()
            final_total = max(total_games_count, state.get("total_games", 0), synced_count)
            nickname = profile.get("online_id", "PlayStation 玩家") if profile else "PlayStation 官方授权"
            account_id = profile.get("account_id", "PSN_NPSSO") if profile else "PSN_NPSSO"
            avatar_url = profile.get("avatar_url", "https://images.unsplash.com/photo-1550745165-9bc0b252726f?auto=format&fit=crop&w=600&q=80") if profile else "https://images.unsplash.com/photo-1550745165-9bc0b252726f?auto=format&fit=crop&w=600&q=80"
            account_obj = {
                "account_id": account_id,
                "nickname": nickname,
                "avatar_url": avatar_url,
                "total_games_count": final_total,
                "synced_games_count": synced_count,
                "last_sync_at": state.get("finished_at")
            }
        return {
            "platform": "PSN",
            "has_env_key": has_env_key,
            "env_var_name": "PSN_NPSSO_TOKEN",
            "account": account_obj
        }
    elif p == "XBOX":
        has_env_key = bool(settings.XBOX_API_KEY and settings.XBOX_API_KEY.strip())
        state = xbox_sync_service.get_sync_state()
        stmt = select(func.count(GameUserRepo.id)).where(GameUserRepo.platform == "Xbox Series X|S", GameUserRepo.is_deleted == 0)
        synced_count = (await db.execute(stmt)).scalar_one() or 0
        account_obj = None
        if has_env_key:
            profile, total_games_count = await xbox_sync_service.get_or_fetch_profile_and_count()
            final_total = max(total_games_count, state.get("total_games", 0), synced_count)
            gamertag = profile.get("gamertag", "Xbox 玩家") if profile else "Xbox 官方授权账号"
            account_id = profile.get("xuid", "XBOX_ACCOUNT") if profile else "XBOX_ACCOUNT"
            avatar_url = profile.get("avatar_url", "https://images.unsplash.com/photo-1550745165-9bc0b252726f?auto=format&fit=crop&w=600&q=80") if profile else "https://images.unsplash.com/photo-1550745165-9bc0b252726f?auto=format&fit=crop&w=600&q=80"
            account_obj = {
                "account_id": account_id,
                "nickname": gamertag,
                "avatar_url": avatar_url,
                "total_games_count": final_total,
                "synced_games_count": synced_count,
                "last_sync_at": state.get("finished_at")
            }
        return {
            "platform": "XBOX",
            "has_env_key": has_env_key,
            "env_var_name": "XBOX_API_KEY",
            "account": account_obj
        }
    elif p == "NINTENDO":
        has_session = nintendo_sync_service.has_valid_session()
        profile = nintendo_sync_service.get_active_profile()
        state = nintendo_sync_service.get_sync_state()
        stmt = select(func.count(GameUserRepo.id)).where(
            GameUserRepo.platform.in_(["Nintendo Switch", "Nintendo Switch 2"]),
            GameUserRepo.is_deleted == 0
        )
        synced_count = (await db.execute(stmt)).scalar_one() or 0
        final_total = max(state.get("total_games", 0), synced_count)
        return {
            "platform": "NINTENDO",
            "has_env_key": has_session,
            "env_var_name": "Nintendo 一次性授权",
            "account": {
                "account_id": profile.get("id", "NINTENDO") if profile else "NINTENDO",
                "nickname": profile.get("nickname", "Nintendo 玩家") if profile else "Nintendo 玩家",
                "avatar_url": "",
                "total_games_count": final_total,
                "synced_games_count": synced_count,
                "last_sync_at": state.get("finished_at")
            } if has_session else None
        }
    else:
        raise HTTPException(status_code=400, detail="不支持的平台类型")

@router.delete("/account", summary="清除平台临时授权状态")
async def unbind_platform_account(platform: str = Query(...)):
    p = platform.upper().strip()
    if p == "EPIC":
        error = await epic_sync_service.disconnect()
        if error:
            raise HTTPException(status_code=400, detail=f"清除 Epic 授权会话失败: {error}")
    elif p == "NINTENDO":
        nintendo_sync_service.disconnect()
    elif p == "STEAM":
        steam_sync_service.disconnect()
    return {"status": "success", "message": f"{p} 会话已重置"}

@router.post("/bind", summary="在页面上即时验证凭据有效性")
async def bind_platform_account(payload: Dict[str, Any] = Body(...)):
    p = str(payload.get("platform", "")).upper().strip()
    token = str(payload.get("token", "")).strip()
    session_id = str(payload.get("session_id", "")).strip()
    
    if p == "STEAM":
        identifier = str(payload.get("token") or payload.get("steam_id") or "").strip()
        steam_id, err = await steam_sync_service.resolve_steam_id(identifier)
        if err or not steam_id:
            raise HTTPException(status_code=400, detail=err or "未能识别该 SteamID，请输入 17位数字 SteamID64 或个人主页链接")
        profile = await steam_sync_service.fetch_player_summary(steam_id)
        games, g_err = await steam_sync_service.fetch_owned_games(steam_id)
        steam_sync_service.set_active_account(steam_id, profile)
        return {
            "status": "success",
            "message": f"🎉 Steam 账号 ({profile.get('persona_name') if profile else steam_id}) 绑定成功，库中共有 {len(games)} 款游戏！",
            "steam_id": steam_id,
            "profile": profile,
            "total_games": len(games)
        }
    elif p == "NINTENDO":
        if "session_token_code" in token or "npf71b963c1b7b6d119" in token:
            verifier = _nintendo_verifier_cache.get(session_id)
            if not verifier:
                verifier = list(_nintendo_verifier_cache.values())[-1] if _nintendo_verifier_cache else None
            if not verifier:
                raise HTTPException(status_code=400, detail="任天堂授权会话已过期，请重新点击获取授权链接")
            code = token.split("session_token_code=")[1].split("&")[0] if "session_token_code=" in token else token
            st, err = await nintendo_sync_service.exchange_session_token_code(code, verifier)
            if err or not st:
                raise HTTPException(status_code=400, detail=err or "换取 Session Token 失败")
            token = st

        access_token, profile, err = await nintendo_sync_service.exchange_session_token(token)
        if err or not access_token:
            raise HTTPException(status_code=400, detail=err or "任天堂凭据验证失败，请检查 Session Token")
        
        # 保存有效 session 会话状态
        nintendo_sync_service.set_active_session(token, profile)
        return {"status": "success", "message": f"🎉 任天堂账号 ({profile['nickname']}) 凭证验证成功！", "token": token, "profile": profile}

    elif p == "PSN":
        access_token, profile, err = await psn_sync_service.exchange_npsso_for_token(token)
        if err or not access_token:
            raise HTTPException(status_code=400, detail=err or "PlayStation NPSSO 凭据验证失败")
        return {"status": "success", "message": f"🎉 PlayStation 账号 ({profile['online_id']}) 验证成功！", "profile": profile}

    elif p == "XBOX":
        profile, err = await xbox_sync_service.fetch_xbox_account(token)
        if err or not profile:
            raise HTTPException(status_code=400, detail=err or "Xbox API Key 验证失败")
        return {"status": "success", "message": f"🎉 Xbox 账号 ({profile['gamertag']}) 验证成功！", "profile": profile}
    else:
        raise HTTPException(status_code=400, detail="不支持的平台类型")

@router.post("/start", summary="启动指定平台的数字版游戏库增量对账同步")
async def start_platform_sync(
    payload: Dict[str, Any] = Body(...)
):
    p = str(payload.get("platform", "")).upper().strip()
    
    if p == "STEAM":
        key = payload.get("api_key") or settings.STEAM_WEB_API_KEY
        if not key or not key.strip():
            raise HTTPException(status_code=400, detail="未检测到 STEAM_WEB_API_KEY，请在弹窗输入或在 .env 中配置。")
        steam_id = payload.get("steam_id") or steam_sync_service.get_active_steam_id()
        if not steam_id:
            raise HTTPException(status_code=400, detail="请先在上方输入并绑定 SteamID64 或个人主页链接。")
        return await steam_sync_service.start_sync_task(steam_id=steam_id, api_key=key)
    elif p == "EPIC":
        if not await epic_sync_service.has_valid_session():
            raise HTTPException(status_code=400, detail="Epic 授权会话不存在或已失效，请先重新连接 Epic 账号。")
        return await epic_sync_service.start_sync_task()
    elif p == "PSN":
        npsso = payload.get("npsso") or settings.PSN_NPSSO_TOKEN
        if not npsso or not npsso.strip():
            raise HTTPException(status_code=400, detail="未检测到 PSN_NPSSO_TOKEN，请在弹窗输入或在 .env 中配置。")
        return await psn_sync_service.start_sync_task(npsso=npsso)
    elif p == "XBOX":
        key = payload.get("api_key") or settings.XBOX_API_KEY
        if not key or not key.strip():
            raise HTTPException(status_code=400, detail="未检测到 XBOX_API_KEY，请在弹窗输入或在 .env 中配置。")
        return await xbox_sync_service.start_sync_task(api_key=key)
    elif p == "NINTENDO":
        token = payload.get("session_token")
        if not token and nintendo_sync_service.has_valid_session():
            token = nintendo_sync_service._active_session_token
        if not token:
            raise HTTPException(status_code=400, detail="请先在弹窗完成 Nintendo 一次性授权连接。")
        return await nintendo_sync_service.start_sync_task(session_token=token)
    else:
        raise HTTPException(status_code=400, detail="不支持的平台类型")

@router.post("/cancel", summary="取消指定平台的同步任务")
async def cancel_platform_sync(
    payload: Dict[str, Any] = Body(...)
):
    p = str(payload.get("platform", "")).upper().strip()
    if p == "STEAM":
        steam_sync_service.cancel_sync_task()
    elif p == "EPIC":
        epic_sync_service.cancel_sync()
    elif p == "PSN":
        psn_sync_service.cancel_sync()
    elif p == "XBOX":
        xbox_sync_service.cancel_sync()
    elif p == "NINTENDO":
        nintendo_sync_service.cancel_sync()
    return {"status": "success", "message": f"{p} 同步任务已取消"}

@router.post("/epic/connect", summary="使用 Legendary 授权码绑定 Epic 账号")
async def connect_epic_account(payload: Dict[str, Any] = Body(...)):
    error = await epic_sync_service.connect(str(payload.get("authorization_code", "")))
    if error:
        raise HTTPException(status_code=400, detail=f"Epic 授权失败: {error}")
    profile, error = await epic_sync_service.session_profile()
    if error or not profile:
        raise HTTPException(status_code=400, detail=error or "Epic 授权会话未验证成功，请重新连接。")
    return {"status": "success", "message": "Epic 账号已连接，可以开始同步游戏库。", "profile": profile}

@router.get("/nintendo/auth-url", summary="生成任天堂官方授权登录 URL")
async def get_nintendo_auth_url():
    import uuid
    auth_url, verifier = nintendo_sync_service.generate_auth_url()
    session_id = str(uuid.uuid4())
    _nintendo_verifier_cache[session_id] = verifier
    return {
        "auth_url": auth_url,
        "session_id": session_id
    }

@router.post("/nintendo/exchange-code", summary="使用授权重定向链接换取 Session Token")
async def exchange_nintendo_code(
    payload: Dict[str, Any] = Body(...)
):
    session_id = str(payload.get("session_id", "")).strip()
    redirect_url = str(payload.get("redirect_url", "")).strip()
    verifier = _nintendo_verifier_cache.get(session_id)
    if not verifier:
        verifier = list(_nintendo_verifier_cache.values())[-1] if _nintendo_verifier_cache else None
    if not verifier:
        raise HTTPException(status_code=400, detail="授权会话已过期，请重新生成授权链接")
    
    code = None
    if "session_token_code=" in redirect_url:
        code = redirect_url.split("session_token_code=")[1].split("&")[0]
    else:
        code = redirect_url.strip()
        
    if not code:
        raise HTTPException(status_code=400, detail="未能解析到有效的 session_token_code")
        
    token, err = await nintendo_sync_service.exchange_session_token_code(code, verifier)
    if err or not token:
        raise HTTPException(status_code=400, detail=err or "换取 Session Token 失败")
        
    return {"status": "success", "token": token, "message": "Nintendo 会话已换取成功，请在页面中继续完成账号验证。"}
