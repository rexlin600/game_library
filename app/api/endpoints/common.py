from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.common.catalog import OPTIONS_REVISION, build_common_options
from app.schemas.response import ApiResponse

router = APIRouter()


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
