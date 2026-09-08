import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core.database import init_db
from app.core.exceptions import register_exception_handlers
from app.core.openapi import OPENAPI_DESCRIPTION, OPENAPI_TAGS, OPENAPI_URL, docs_router
from app.core.request_id import RequestIdASGIMiddleware
from app.core.sync_logging import configure_application_logging
from app.api.router import api_router

configure_application_logging()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时确认 MySQL 连接，并按模型补齐缺失的表
    await init_db()
    from app.services.sync.session_store import sync_session_store
    sync_session_store.migrate_if_needed()
    print("🚀 [Game Library] 数据库初始化就绪")

    async def _auto_calibrate_prices_bg():
        await asyncio.sleep(2.0)
        try:
            from app.core.database import AsyncSessionLocal
            from app.services.game.price_calibration_service import price_calibration_service
            async with AsyncSessionLocal() as db:
                res = await price_calibration_service.calibrate_zero_prices(db)
                if res.get("updated", 0) > 0:
                    print(f"💰 [Game Library] 自动校准全库价格完成: {res.get('message')}")
        except Exception as e:
            print(f"⚠️ [Game Library] 自动校准价格后台任务异常: {e}")

    _start_background_price_calibration(_auto_calibrate_prices_bg)
    yield
    print("🛑 [Game Library] 服务已停止")


def _start_background_price_calibration(coro_factory):
    asyncio.create_task(coro_factory())

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=OPENAPI_DESCRIPTION,
    openapi_url=OPENAPI_URL,
    openapi_tags=OPENAPI_TAGS,
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)

app.add_middleware(RequestIdASGIMiddleware)

# 允许跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

class NoCacheStaticFiles(StaticFiles):
    """前端 JS/CSS 随页面一起更新，避免 HTML 已刷新但模块仍用旧缓存。"""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if str(path).endswith((".js", ".mjs", ".css", ".html")):
            response.headers["Cache-Control"] = "no-store"
        return response


# 挂载静态资源目录 (前端页面、图标、海报缓存)
app.mount("/static", NoCacheStaticFiles(directory=settings.STATIC_DIR), name="static")

# 挂载 Scalar 文档与 API 路由
app.include_router(docs_router)
app.include_router(api_router, prefix=settings.API_V1_STR)

# 挂载单页根路由
@app.get("/", include_in_schema=False)
async def serve_index():
    return FileResponse(settings.STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.effective_game_library_host,
        port=settings.effective_game_library_port,
        reload=True,
    )
