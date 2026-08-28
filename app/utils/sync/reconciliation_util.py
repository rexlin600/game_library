"""同步对账规则：索引身份、实体保护、回填字段。不访问数据库。"""

from typing import Dict, Iterable, Optional, Tuple

from app.common.consts import PHYSICAL_MEDIA_TYPES
from app.common.enums import PlayStatusEnum
from app.models.game import GameUserRepo


class SyncReconciliationUtil:
    """数字版同步对账的纯规则。写库操作见 ``services.sync.reconciliation``。"""

    @staticmethod
    def index_sync_collections(
        collections: Iterable[GameUserRepo],
    ) -> Dict[Tuple[str, str], GameUserRepo]:
        """按 (platform, sync_external_id) 索引同步藏品，与介质无关。

        唯一约束不含 media_type。用户把同步记录改成实体卡带/光盘后，该键仍被占用；
        后续同步必须复用这条记录回填价格和时长，而不能再插一条数字版。
        """
        indexed: Dict[Tuple[str, str], GameUserRepo] = {}
        for collection in collections:
            sync_id = (collection.sync_external_id or "").strip()
            platform = (collection.platform or "").strip()
            if sync_id and platform:
                indexed[(platform, sync_id)] = collection
        return indexed

    @staticmethod
    def is_physical_media_type(media_type: Optional[str]) -> bool:
        """实体光盘 / 卡带 / 典藏限定：自动同步不得删除，也不得改价格与时长以外的字段。"""
        text = (media_type or "").strip()
        if not text:
            return False
        if text in PHYSICAL_MEDIA_TYPES:
            return True
        return "光盘" in text or "卡带" in text or "典藏" in text

    @staticmethod
    def revive_deleted_sync_collection(collection: GameUserRepo, game_repo_id: int) -> bool:
        """仅恢复被逻辑删除的自动同步数字版；实体版保持用户删除结果。"""
        if not collection.is_deleted:
            return False
        if SyncReconciliationUtil.is_physical_media_type(collection.media_type):
            return False
        collection.is_deleted = 0
        collection.game_repo_id = game_repo_id
        return True

    @staticmethod
    def apply_sync_live_fields(
        collection: GameUserRepo,
        *,
        play_hours: Optional[float] = None,
        reference_price: Optional[float] = None,
        digital_status: Optional[str] = None,
    ) -> bool:
        """把平台同步的实时数据写回已有藏品。

        实体版只允许更新 ``reference_price`` 与 ``play_hours``；
        数字版在时长增加时还可更新游玩状态。封面、标题、介质、区服、
        入手渠道、备注等一律不在这里改，留给用户手工维护。
        """
        changed = False
        physical = SyncReconciliationUtil.is_physical_media_type(collection.media_type)

        if reference_price is not None:
            collection.reference_price = reference_price
            changed = True

        hours_increased = False
        if play_hours is not None and play_hours > 0:
            current_hours = collection.play_hours or 0
            if play_hours > current_hours:
                collection.play_hours = play_hours
                hours_increased = True
                changed = True

        if physical or not hours_increased:
            return changed

        if digital_status:
            if collection.status != digital_status:
                collection.status = digital_status
                changed = True
        elif collection.status == PlayStatusEnum.UNPLAYED.value:
            collection.status = PlayStatusEnum.PLAYING.value
            changed = True
        return changed
