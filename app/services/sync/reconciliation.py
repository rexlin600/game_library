"""同步对账：失效数字版清理与重复同步藏品合并。"""

from datetime import datetime
from typing import Dict, Iterable, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import EntryTypeEnum, MediaTypeEnum
from app.models.game import GameRepo, GameUserRepo
from app.utils.sync.reconciliation_util import SyncReconciliationUtil
from app.utils.text_util import TextUtil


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


async def merge_duplicate_sync_collections(
    db: AsyncSession, *, platforms: Optional[Iterable[str]] = None
) -> int:
    """合并同平台同名游戏的重复自动同步藏品。

    各平台都会返回“同一款游戏、多个平台侧 ID”的条目：PSN 把商店拥有与
    PS+ 会员库权益分成两个 titleId 下发，Steam 的版本/Deluxe AppID、Epic 的
    多 offer、Xbox 跨世代 titleId 同理。它们经刮削后落到同一个游戏主档标题上，
    会在库里渲染成多张重复卡片。

    规则：
    1. 只处理 entry_type == 'sync' 且未逻辑删除的藏品，手工录入绝不动；
    2. 实体介质（光盘/卡带/典藏）不参与合并，延续实体保护规则；
    3. 分组键为 (platform, 标题规范键)，标题取自 game_repo 主档；
    4. 每组保留最早创建的一条作为长期身份，其余逻辑删除；
       游玩时长累加到保留条（同一游戏时长分散在多个 SKU 上），
       参考价与备注仅在保留条为空时回填，其余字段不动；
    5. 被删藏品若不再被任何有效藏品引用，其 game_repo 主档一并逻辑删除。

    返回被合并掉的藏品条数。
    """
    normalized_platforms = [str(p).strip() for p in (platforms or ()) if str(p or "").strip()]
    if platforms is not None and not normalized_platforms:
        return 0

    stmt = select(GameUserRepo).where(
        GameUserRepo.entry_type == EntryTypeEnum.SYNC.value,
        GameUserRepo.is_deleted == 0,
    )
    if normalized_platforms:
        stmt = stmt.where(GameUserRepo.platform.in_(normalized_platforms))
    synced_rows = (await db.execute(stmt)).scalars().all()
    if not synced_rows:
        return 0

    game_ids = {row.game_repo_id for row in synced_rows if row.game_repo_id}
    games_by_id: Dict[int, GameRepo] = {}
    if game_ids:
        games_by_id = {
            game.id: game
            for game in (await db.execute(select(GameRepo).where(GameRepo.id.in_(game_ids)))).scalars().all()
        }

    groups: Dict[Tuple[str, str], List[GameUserRepo]] = {}
    for row in synced_rows:
        if SyncReconciliationUtil.is_physical_media_type(row.media_type):
            continue
        game = games_by_id.get(row.game_repo_id)
        if not game or game.is_deleted:
            continue
        title_key = TextUtil.normalize_title_key(game.title)
        if not title_key:
            continue
        groups.setdefault(((row.platform or "").strip(), title_key), []).append(row)

    removed = 0
    orphan_game_ids: set[int] = set()

    for rows in groups.values():
        if len(rows) < 2:
            continue
        rows.sort(key=lambda col: (col.created_at or datetime.max, col.id or 0))
        keeper, dropped = rows[0], rows[1:]

        total_hours = sum((col.play_hours or 0.0) for col in rows)
        if total_hours > (keeper.play_hours or 0.0):
            keeper.play_hours = round(total_hours, 1)
        if not (keeper.reference_price or 0.0):
            fallback_price = max((col.reference_price or 0.0) for col in dropped)
            if fallback_price:
                keeper.reference_price = fallback_price
        if not (keeper.notes or "").strip():
            fallback_notes = next(
                ((col.notes or "").strip() for col in dropped if (col.notes or "").strip()), ""
            )
            if fallback_notes:
                keeper.notes = fallback_notes

        for col in dropped:
            col.is_deleted = 1
            if col.game_repo_id:
                orphan_game_ids.add(col.game_repo_id)
            removed += 1

    if orphan_game_ids:
        await db.flush()
        still_referenced = set(
            (await db.execute(
                select(GameUserRepo.game_repo_id).where(
                    GameUserRepo.game_repo_id.in_(orphan_game_ids),
                    GameUserRepo.is_deleted == 0,
                )
            )).scalars().all()
        )
        for game_id in orphan_game_ids - still_referenced:
            game = games_by_id.get(game_id)
            if game and not game.is_deleted:
                game.is_deleted = 1

    await db.flush()
    return removed
