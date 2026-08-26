"""游戏平台数字版同步的安全对账工具。"""

from typing import Dict, Iterable

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.game import GameRepo, GameUserRepo


SYNC_RESET_PLATFORMS = frozenset({
    "PlayStation 4", "PlayStation 5", "Xbox Series X|S", "PC / Steam", "PC / Epic",
})


async def remove_stale_synced_digital_collections(
    db: AsyncSession, *, remote_ids_by_platform: Dict[str, Iterable[str]], inventory_complete: bool = False
) -> int:
    """删除远端完整清单已不存在的自动同步数字版记录。

    严格规则：
    1. 仅影响 entry_type == 'sync' 且 media_type == '数字版' 的藏品记录；
    2. entry_type == 'manual' 的手工藏品、实体卡带、实体光盘、典藏限定等绝对不受任何影响；
    3. 对账身份只取藏品自身的 ``sync_external_id``，绝不取 game_repo 的来源 ID 或标题；
    4. 只有调用方显式传入 ``inventory_complete=True`` 才允许删除。

    默认不执行删除。这是保守的 P0 保护：当前各平台拉取器尚未提供可审计的
    分页完整性证明，宁可保留已拥有记录，也不能因临时或部分响应丢游戏。
    """
    if not inventory_complete:
        return 0

    removed = 0

    for platform, raw_remote_ids in remote_ids_by_platform.items():
        normalized_platform = str(platform).strip()
        remote_ids = {str(value).strip() for value in raw_remote_ids if str(value).strip()}
        if not normalized_platform:
            continue

        stmt = select(GameUserRepo).where(
            GameUserRepo.platform == normalized_platform,
            GameUserRepo.entry_type == "sync",
            GameUserRepo.media_type == "数字版",
            GameUserRepo.is_deleted == 0,
        )
        synced_rows = (await db.execute(stmt)).scalars().all()

        for col in synced_rows:
            external_id = (col.sync_external_id or "").strip()
            # 旧记录没有可靠的平台外部 ID，不能推断它已失效，必须保留。
            if external_id and external_id not in remote_ids:
                col.is_deleted = 1
                removed += 1

    await db.flush()
    return removed


async def reset_synced_digital_collections(db: AsyncSession, platforms: Iterable[str] = SYNC_RESET_PLATFORMS) -> Dict[str, int]:
    """仅逻辑清理指定平台的自动同步数字版藏品，不触及主档、文件、手工/NS/硬件数据。"""
    normalized_platforms = {str(platform).strip() for platform in platforms if str(platform).strip()}
    allowed_platforms = normalized_platforms & SYNC_RESET_PLATFORMS
    if not allowed_platforms:
        return {}

    rows = (await db.execute(
        select(GameUserRepo).where(
            GameUserRepo.platform.in_(allowed_platforms),
            GameUserRepo.entry_type == "sync",
            GameUserRepo.media_type == "数字版",
            GameUserRepo.is_deleted == 0,
        )
    )).scalars().all()
    removed: Dict[str, int] = {}
    for row in rows:
        row.is_deleted = 1
        removed[row.platform] = removed.get(row.platform, 0) + 1
    await db.flush()
    return removed


async def clear_game_library_data(db: AsyncSession) -> Dict[str, int]:
    """物理清空游戏资料库及其游戏藏品；硬件表和文件系统完全不处理。"""
    collection_count = (await db.execute(select(GameUserRepo.id))).scalars().all()
    repo_count = (await db.execute(select(GameRepo.id))).scalars().all()
    # 显式先删关联，避免 SQLite 未启用外键级联时留下孤儿记录。
    await db.execute(delete(GameUserRepo))
    await db.execute(delete(GameRepo))
    await db.flush()
    return {"collections": len(collection_count), "game_repos": len(repo_count)}
