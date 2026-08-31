from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings

engine = create_async_engine(
    settings.sqlalchemy_database_url,
    echo=False,
    future=True,
    pool_pre_ping=True,
    pool_recycle=3600,
    # 多平台可并行同步，各自占用连接；提高池容量避免互相等待
    pool_size=10,
    max_overflow=20,
    connect_args={"connect_timeout": 10},
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)

class Base(DeclarativeBase):
    pass

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session

async def init_db():
    # 导入所有模型以确保注册到 Base.metadata
    from app.models.game import GameRepo, GameUserRepo  # noqa: F401
    from app.models.guide import GameGuideItem  # noqa: F401
    from app.models.hardware import GameHardware, GameUserHardware  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
