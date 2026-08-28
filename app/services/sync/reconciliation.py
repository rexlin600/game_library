"""同步对账：失效数字版清理。"""

from typing import Dict, Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import EntryTypeEnum, MediaTypeEnum
from app.models.game import GameUserRepo
from app.utils.sync.reconciliation_util import SyncReconciliationUtil


async def remove_stale_synced_digital_collections(
    db: AsyncSession, *, remote_ids_by_platform: Dict[str, Iterable[str]], inventory_complete: bool = False
) -> int:
    """删除远端完整清单已不存在的自动同步数字版记录。

    严格规则：
    1. 仅影响 entry_type == 'sync' 且 media_type == '数字版' 的藏品记录；
    2. entry_type == 'manual' 的手工藏品、实体卡带、实体光盘、典藏限定等绝对不受任何影响；
    3. 对账身份只取藏品自身的 ``sync_external_id``，绝不取 game_repo 的来源 ID 或标题；
    4. 只有调用方显式传入 ``inventory_complete=True`` 才允许删除。
    5. 实体介质的同步记录可以回填价格和时长，但不会被本函数当作失效数字版删除。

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
            GameUserRepo.entry_type == EntryTypeEnum.SYNC.value,
            GameUserRepo.media_type == MediaTypeEnum.DIGITAL.value,
            GameUserRepo.is_deleted == 0,
        )
        synced_rows = (await db.execute(stmt)).scalars().all()

        for col in synced_rows:
            if SyncReconciliationUtil.is_physical_media_type(col.media_type):
                continue
            external_id = (col.sync_external_id or "").strip()
            # 旧记录没有可靠的平台外部 ID，不能推断它已失效，必须保留。
            if external_id and external_id not in remote_ids:
                col.is_deleted = 1
                removed += 1

    await db.flush()
    return removed
