from fastapi import APIRouter, HTTPException, Query, Body, Depends
from typing import Optional, Dict, Any
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.models.game import GameRepo, GameUserRepo
from app.services.asset_value_service import sum_reference_value_cny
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

_COUNTRY_FLAGS = {
    "CN": "🇨🇳", "JP": "🇯🇵", "US": "🇺🇸", "HK": "🇭🇰",
    "TW": "🇹🇼", "KR": "🇰🇷", "GB": "🇬🇧", "DE": "🇩🇪",
}
_COUNTRY_LABELS = {
    "CN": "中国", "JP": "日本", "US": "美国", "HK": "中国香港",
    "TW": "中国台湾", "KR": "韩国", "GB": "英国", "DE": "德国",
}


def _has_text(value: Optional[str]) -> bool:
    return bool(value and str(value).strip())


def _format_sync_date(dt_str_or_none: Optional[str]) -> Optional[str]:
    """从未同步时返回 None，避免卡片把「今天」当成上次更新。"""
    if not dt_str_or_none:
        return None
    try:
        dt = datetime.fromisoformat(str(dt_str_or_none))
        return dt.strftime("%Y%m%d")
    except Exception:
        digits = "".join(filter(str.isdigit, str(dt_str_or_none)))
        if len(digits) >= 8:
            return digits[:8]
        return None


def _country_flag(code: Optional[str]) -> str:
    key = (code or "").upper()
    if not key:
        return ""
    return _COUNTRY_FLAGS.get(key, "🌐")


def _country_label(code: Optional[str]) -> str:
    key = (code or "").upper()
    return _COUNTRY_LABELS.get(key, key)


def _steam_short_id(steam_id: Optional[str]) -> str:
    if steam_id and steam_id.isdigit() and len(steam_id) == 17:
        return str(int(steam_id) - 76561197960265728)
    return steam_id or ""


def _account_age_years(timecreated) -> Optional[str]:
    if not timecreated:
        return None
    try:
        years = (datetime.now().timestamp() - int(timecreated)) / (86400 * 365.25)
        return str(round(years, 1))
    except Exception:
        return None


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
    steam_ready = _has_text(settings.STEAM_WEB_API_KEY) and bool(steam_sync_service.get_active_steam_id())
    psn_ready = (not psn_sync_service._disconnected) and bool(_has_text(settings.PSN_NPSSO_TOKEN) or psn_sync_service._active_npsso or psn_sync_service._cached_profile)
    xbox_ready = (not xbox_sync_service._disconnected) and bool(_has_text(settings.XBOX_API_KEY) or xbox_sync_service._active_api_key or xbox_sync_service._cached_profile)
    return {
        "STEAM": bool(steam_ready),
        "EPIC": bool(epic_ready),
        "PSN": bool(psn_ready),
        "XBOX": bool(xbox_ready),
        "NINTENDO": bool(nintendo_sync_service.has_valid_session()),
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

async def _get_platform_db_aggregates(db: AsyncSession, platform_condition):
    stmt = (
        select(GameUserRepo)
        .join(GameRepo, GameUserRepo.game_repo_id == GameRepo.id)
        .where(platform_condition, GameUserRepo.is_deleted == 0, GameRepo.is_deleted == 0)
    )
    collections = (await db.execute(stmt)).scalars().all()
    latest_ts = None
    for item in collections:
        ts = item.updated_at or item.created_at
        if ts:
            ts_iso = ts.isoformat() if hasattr(ts, 'isoformat') else str(ts)
            if latest_ts is None or ts_iso > latest_ts:
                latest_ts = ts_iso
    return (
        len(collections),
        round(sum(float(item.play_hours or 0.0) for item in collections), 1),
        round(sum_reference_value_cny(collections), 0),
        sum(item.status == "platinum" for item in collections),
        sum(item.status == "unplayed" for item in collections),
        latest_ts,
    )


@router.get("/account", summary="获取平台已授权绑定账号基础信息")
async def get_platform_account(
    platform: str = Query(..., description="平台标识: STEAM, EPIC, PSN, XBOX, NINTENDO"),
    db: AsyncSession = Depends(get_db)
):
    p = platform.upper().strip()
    
    if p == "STEAM":
        has_env_key = _has_text(settings.STEAM_WEB_API_KEY)
        steam_id = steam_sync_service.get_active_steam_id()
        ready = bool(has_env_key and steam_id)
        state = steam_sync_service.get_sync_state()
        synced_count, db_play_hours, db_val, db_perf, db_unplayed, db_latest_ts = await _get_platform_db_aggregates(
            db, GameUserRepo.platform == "PC / Steam"
        )
        session_error = None

        account_obj = None
        if ready:
            profile = steam_sync_service.get_active_profile()
            if not profile or not profile.get("persona_name") or "loccountrycode" not in profile or "timecreated" not in profile or "player_level" not in profile:
                try:
                    profile = await steam_sync_service.fetch_player_summary(steam_id)
                    if profile:
                        steam_sync_service.set_active_account(steam_id, profile)
                except Exception:
                    pass
            remote_count = int((profile or {}).get("total_games_count", 0) or 0)
            if not remote_count:
                try:
                    games, _ = await steam_sync_service.fetch_owned_games(steam_id)
                    remote_count = len(games)
                    if profile is not None:
                        profile["total_games_count"] = remote_count
                        steam_sync_service.set_active_account(steam_id, profile)
                except Exception:
                    pass
            country_code = ((profile.get("loccountrycode") or "").upper() if profile else "")
            account_obj = {
                "account_id": steam_id,
                "short_id": _steam_short_id(steam_id),
                "nickname": (profile.get("persona_name") if profile else None) or f"Steam 玩家_{steam_id[-4:]}",
                "avatar_url": ((profile.get("avatar_full") or profile.get("avatar_url") or "") if profile else ""),
                "total_games_count": max(remote_count, int((profile or {}).get("total_games_count") or 0), int(state.get("total_games") or 0), synced_count),
                "synced_games_count": synced_count,
                "last_sync_at": _format_sync_date(state.get("finished_at") or db_latest_ts),
                "country": country_code,
                "country_flag": _country_flag(country_code),
                "level": int((profile or {}).get("player_level") or 0),
                "account_age_years": _account_age_years((profile or {}).get("timecreated")),
                "account_value_cny": int(db_val or 0),
                "total_playtime_hours": db_play_hours or 0,
                "signature": ((profile or {}).get("realname") or "").strip(),
            }
        return {
            "platform": "STEAM",
            "has_env_key": ready,
            "ready": ready,
            "env_var_name": "STEAM_WEB_API_KEY",
            "account": account_obj,
            "session_error": session_error,
        }
    elif p == "EPIC":
        profile, session_error = await epic_sync_service.session_profile()
        synced_count, db_play_hours, db_val, db_perf, db_unplayed, db_latest_ts = await _get_platform_db_aggregates(
            db, GameUserRepo.platform == "PC / Epic"
        )
        if not profile:
            return {
                "platform": "EPIC",
                "has_env_key": False,
                "ready": False,
                "env_var_name": "Epic 授权会话",
                "account": None,
                "session_error": None
            }
        state = epic_sync_service.get_sync_state()
        final_total = max(int(profile.get("games_available") or 0), int(state.get("total_games") or 0), synced_count)
        return {
            "platform": "EPIC",
            "has_env_key": True,
            "ready": True,
            "env_var_name": "Epic 授权会话",
            "account": {
                "account_id": profile.get("account_id") or profile.get("nickname") or "",
                "nickname": profile.get("nickname") or "Epic 玩家",
                "avatar_url": profile.get("avatar_url") or "",
                "total_games_count": final_total,
                "synced_games_count": synced_count,
                "last_sync_at": _format_sync_date(state.get("finished_at") or db_latest_ts),
                "account_value_cny": int(db_val or 0),
                "achievements_count": 0,
                "total_playtime_hours": db_play_hours or 0,
            },
            "session_error": None
        }
    elif p == "PSN":
        has_env_key = (not psn_sync_service._disconnected) and bool(_has_text(settings.PSN_NPSSO_TOKEN) or psn_sync_service._active_npsso or psn_sync_service._cached_profile)
        state = psn_sync_service.get_sync_state()
        synced_count, db_play_hours, db_val, db_perf, db_unplayed, db_latest_ts = await _get_platform_db_aggregates(
            db, GameUserRepo.platform.in_(["PlayStation 5", "PlayStation 4"])
        )
        account_obj = None
        session_error = None
        if has_env_key:
            profile, total_games_count = await psn_sync_service.get_or_fetch_profile_and_count()
            if not profile:
                session_error = "PSN 授权失败或 NPSSO 已失效，请重新配置。"
            else:
                country_code = (profile.get("country") or "").upper()
                trophies = profile.get("trophies") or {}
                account_obj = {
                    "account_id": profile.get("online_id") or profile.get("account_id") or "",
                    "nickname": profile.get("online_id") or "PlayStation 玩家",
                    "avatar_url": profile.get("avatar_url") or "",
                    "total_games_count": max(total_games_count, int(state.get("total_games") or 0), synced_count),
                    "synced_games_count": synced_count,
                    "last_sync_at": _format_sync_date(state.get("finished_at") or db_latest_ts),
                    "country": country_code,
                    "country_flag": _country_flag(country_code),
                    "region_label": _country_label(country_code),
                    "level": int(profile.get("trophy_level") or 0),
                    "level_progress": profile.get("trophy_level_progress") or "0%",
                    "total_playtime_hours": db_play_hours or 0,
                    "perfect_games_count": db_perf or 0,
                    "completion_rate": f"{round((db_perf / synced_count) * 100, 1)}%" if synced_count > 0 else "0%",
                    "trophies": {
                        "platinum": int(trophies.get("platinum") or 0),
                        "gold": int(trophies.get("gold") or 0),
                        "silver": int(trophies.get("silver") or 0),
                        "bronze": int(trophies.get("bronze") or 0),
                    },
                }
        return {
            "platform": "PSN",
            "has_env_key": bool(has_env_key and account_obj),
            "ready": bool(has_env_key and account_obj),
            "env_var_name": "PSN_NPSSO_TOKEN",
            "account": account_obj,
            "session_error": session_error,
        }
    elif p == "XBOX":
        has_env_key = (not xbox_sync_service._disconnected) and bool(_has_text(settings.XBOX_API_KEY) or xbox_sync_service._active_api_key or xbox_sync_service._cached_profile)
        state = xbox_sync_service.get_sync_state()
        synced_count, db_play_hours, db_val, db_perf, db_unplayed, db_latest_ts = await _get_platform_db_aggregates(
            db, GameUserRepo.platform.in_(["Xbox Series X|S", "Xbox One", "Xbox 360", "Xbox"])
        )
        account_obj = None
        session_error = None
        if has_env_key:
            profile, total_games_count = await xbox_sync_service.get_or_fetch_profile_and_count()
            if not profile:
                session_error = "Xbox 授权失败或 API Key 已失效，请重新配置。"
            else:
                account_obj = {
                    "account_id": profile.get("gamertag") or profile.get("xuid") or "",
                    "nickname": profile.get("gamertag") or "Xbox 玩家",
                    "avatar_url": profile.get("avatar_url") or "",
                    "total_games_count": max(total_games_count, int(state.get("total_games") or 0), synced_count),
                    "synced_games_count": synced_count,
                    "last_sync_at": _format_sync_date(state.get("finished_at") or db_latest_ts),
                    "online_status": profile.get("presence") or "离线",
                    "month_gamerscore": int(profile.get("month_gamerscore") or 0),
                    "friend_rank": profile.get("friend_rank") or "",
                    "gamerscore": int(profile.get("gamerscore") or 0),
                    "perfect_games_count": db_perf or 0,
                    "unplayed_games_count": db_unplayed or 0,
                }
        return {
            "platform": "XBOX",
            "has_env_key": bool(has_env_key and account_obj),
            "ready": bool(has_env_key and account_obj),
            "env_var_name": "XBOX_API_KEY",
            "account": account_obj,
            "session_error": session_error,
        }
    elif p == "NINTENDO":
        has_session = nintendo_sync_service.has_valid_session()
        profile = nintendo_sync_service.get_active_profile() if has_session else None
        state = nintendo_sync_service.get_sync_state()
        synced_count, db_play_hours, db_val, db_perf, db_unplayed, db_latest_ts = await _get_platform_db_aggregates(
            db, GameUserRepo.platform.in_(["Nintendo Switch", "Nintendo Switch 2"])
        )
        country_code = ((profile or {}).get("country") or "").upper()
        account_obj = None
        if has_session:
            account_obj = {
                "account_id": (profile or {}).get("user_id") or (profile or {}).get("id") or (profile or {}).get("nickname") or "",
                "nickname": (profile or {}).get("nickname") or "Nintendo 玩家",
                "avatar_url": (profile or {}).get("avatar_url") or "",
                "total_games_count": max(int(state.get("total_games") or 0), synced_count, int((profile or {}).get("total_games_count") or 0)),
                "synced_games_count": synced_count,
                "last_sync_at": _format_sync_date(state.get("finished_at") or db_latest_ts),
                "country": country_code,
                "country_flag": _country_flag(country_code),
                "region_label": _country_label(country_code),
                "online_status": "离线",
                "account_value_cny": int(db_val) if db_val > 0 else None,
                "total_playtime_hours": db_play_hours or 0,
            }
        return {
            "platform": "NINTENDO",
            "has_env_key": has_session,
            "ready": has_session,
            "env_var_name": "Nintendo 一次性授权",
            "account": account_obj,
            "session_error": None,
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
    elif p == "PSN":
        psn_sync_service.disconnect()
    elif p == "XBOX":
        xbox_sync_service.disconnect()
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
        profile = await steam_sync_service.fetch_player_summary(steam_id) or {}
        games, g_err = await steam_sync_service.fetch_owned_games(steam_id)
        profile["total_games_count"] = len(games)
        steam_sync_service.set_active_account(steam_id, profile)
        return {
            "status": "success",
            "message": f"🎉 Steam 账号 ({profile.get('persona_name') or steam_id}) 绑定成功，库中共有 {len(games)} 款游戏！",
            "steam_id": steam_id,
            "profile": profile,
            "total_games": len(games)
        }
    elif p == "NINTENDO":
        if "session_token_code" in token or nintendo_sync_service.authorization_redirect_uri in token:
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
        try:
            titles = await psn_sync_service.fetch_psn_titles(access_token)
            profile["total_games_count"] = len(titles)
        except Exception:
            profile["total_games_count"] = 0
        psn_sync_service.set_active_session(token, profile)
        return {"status": "success", "message": f"🎉 PlayStation 账号 ({profile['online_id']}) 验证成功！", "profile": profile}

    elif p == "XBOX":
        profile, err = await xbox_sync_service.fetch_xbox_account(token)
        if err or not profile:
            raise HTTPException(status_code=400, detail=err or "Xbox API Key 验证失败")
        try:
            titles, _ = await xbox_sync_service.fetch_xbox_titles(token)
            profile["total_games_count"] = len(titles)
        except Exception:
            profile["total_games_count"] = 0
        xbox_sync_service.set_active_session(token, profile)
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
