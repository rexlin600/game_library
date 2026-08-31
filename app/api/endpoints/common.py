from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse, Response

from app.common.catalog import OPTIONS_REVISION, build_common_options
from app.schemas.response import ApiResponse
from app.services.guide.guide_taxonomy import normalize_url
from app.services.guide.http_util import request_bytes

router = APIRouter()

_IMAGE_HOST_SUFFIXES = (
    "hdslb.com",
    "bilibili.com",
    "steamusercontent.com",
    "steamstatic.com",
    "akamaihd.net",
    "fastly.steamstatic.com",
    "gamersky.com",
    "3dmgame.com",
)


def _allowed_image_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == suffix or host.endswith("." + suffix) for suffix in _IMAGE_HOST_SUFFIXES)


@router.get("/options", response_model=ApiResponse[dict], summary="公共选项")
async def get_common_options():
    envelope = ApiResponse.ok(build_common_options())
    return JSONResponse(
        content=envelope.model_dump(mode="json"),
        headers={
            "Cache-Control": "private, max-age=86400",
            "ETag": f'"{OPTIONS_REVISION}"',
        },
    )


@router.get("/image", summary="代理外链图片")
async def proxy_external_image(url: str = Query(..., description="允许的攻略封面外链")):
    target = normalize_url(url)
    if not target.startswith("https://") or not _allowed_image_url(target):
        raise HTTPException(status_code=400, detail="不支持的图片地址")
    headers = {}
    host = (urlparse(target).hostname or "").lower()
    if host.endswith("hdslb.com") or host.endswith("bilibili.com"):
        headers["Referer"] = "https://www.bilibili.com/"
    elif host.endswith("gamersky.com"):
        headers["Referer"] = "https://www.gamersky.com/"
    elif host.endswith("3dmgame.com"):
        headers["Referer"] = "https://www.3dmgame.com/"
    fetched = await request_bytes(target, headers=headers)
    if not fetched:
        raise HTTPException(status_code=502, detail="图片暂不可用")
    content, content_type = fetched
    return Response(
        content=content,
        media_type=content_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )
