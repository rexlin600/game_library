from typing import AsyncGenerator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True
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
        try:
            yield session
        finally:
            await session.close()

async def init_db():
    # 导入所有模型以确保注册到 Base.metadata
    from app.models.game import GameRepo, GameUserRepo  # noqa: F401
    from app.models.hardware import GameHardware, GameUserHardware  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # 为高频关联查询创建索引
        await conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_game_user_repo_game_repo_id "
            "ON game_user_repo (game_repo_id)"
        ))
        await conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_game_user_hardware_hardware_id "
            "ON game_user_hardware (game_hardware_id)"
        ))
        # SQLite 的 create_all 不会为已存在的表新增列或调整旧索引；同步身份迁移在此显式处理。
        game_user_columns = (await conn.execute(text("PRAGMA table_info(game_user_repo)"))).mappings().all()
        if "sync_external_id" not in {column["name"] for column in game_user_columns}:
            await conn.execute(text("ALTER TABLE game_user_repo ADD COLUMN sync_external_id VARCHAR(255)"))
        game_user_column_names = {column["name"] for column in game_user_columns}
        if "reference_price" not in game_user_column_names and "purchase_price" in game_user_column_names:
            await conn.execute(text("ALTER TABLE game_user_repo RENAME COLUMN purchase_price TO reference_price"))
        await conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_game_user_repo_sync_external_id "
            "ON game_user_repo (sync_external_id)"
        ))
        await conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_game_user_repo_platform_sync_external_id "
            "ON game_user_repo (platform, sync_external_id)"
        ))
        await conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_game_user_repo_sync_identity "
            "ON game_user_repo (platform, sync_external_id, entry_type) "
            "WHERE sync_external_id IS NOT NULL"
        ))

        # 旧模式把不同平台的 external ID 设为全局唯一，会阻止同 ID 的跨平台游戏入库。
        await conn.execute(text("DROP INDEX IF EXISTS ix_game_repo_source_id"))
        await conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_game_repo_source_id ON game_repo (source_id)"
        ))
        await conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_game_repo_source_source_id "
            "ON game_repo (source, source_id) WHERE source_id IS NOT NULL"
        ))
