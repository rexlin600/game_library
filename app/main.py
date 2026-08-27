import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core.database import init_db
from app.core.sync_logging import configure_application_logging
from app.api.router import api_router

configure_application_logging()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时自动初始化 SQLite 数据库
    await init_db()
    print("🚀 [Game Library NAS] 数据库初始化就绪")

    async def _auto_calibrate_prices_bg():
        await asyncio.sleep(2.0)
        try:
            from app.core.database import AsyncSessionLocal
            from app.services.price_calibration_service import price_calibration_service
            async with AsyncSessionLocal() as db:
                res = await price_calibration_service.calibrate_zero_prices(db)
                if res.get("updated", 0) > 0:
                    print(f"💰 [Game Library NAS] 自动校准全库价格完成: {res.get('message')}")
        except Exception as e:
            print(f"⚠️ [Game Library NAS] 自动校准价格后台任务异常: {e}")

    asyncio.create_task(_auto_calibrate_prices_bg())
    yield
    print("🛑 [Game Library NAS] 服务已停止")

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan
)

# 允许跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载静态资源目录 (前端页面、图标、海报缓存)
app.mount("/static", StaticFiles(directory=settings.STATIC_DIR), name="static")

# 挂载 API 路由
app.include_router(api_router, prefix=settings.API_V1_STR)

# 挂载 PWA 与单页根路由
@app.get("/manifest.json")
async def get_manifest():
    return FileResponse(settings.STATIC_DIR / "manifest.json", media_type="application/json", headers={"Cache-Control": "no-store"})

@app.get("/sw.js")
async def get_sw():
    return FileResponse(settings.STATIC_DIR / "sw.js", media_type="application/javascript", headers={"Cache-Control": "no-store"})

@app.get("/")
async def serve_index():
    return FileResponse(settings.STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
