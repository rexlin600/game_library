from typing import Any, Iterable, Optional

_BLANK_STRINGS = ("[]", "{}", "null", "None")

# 创建后冻结：同步、校准、手工 PATCH 都不得改写原始名称。
LOCKED_GAME_ORIGINAL_FIELDS = ("original_title",)
LOCKED_HARDWARE_ORIGINAL_FIELDS = ("original_name",)

METADATA_FILL_FIELDS = (
    "summary",
    "original_title",
    "cover_url",
    "banner_url",
    "release_date",
    "developer",
    "publisher",
    "genres",
    "critic_rating",
    "director",
    "protagonist",
    "franchise",
    "story_duration",
    "completion_duration",
    "age_rating",
    "official_price",
    "screenshots",
)

# 只有这些核心空字段才触发外部刮削；制作人/时长等 lore 字段经常本来就空。
METADATA_FETCH_FIELDS = (
    "summary",
    "original_title",
    "cover_url",
    "banner_url",
    "release_date",
    "developer",
    "publisher",
    "genres",
    "critic_rating",
    "franchise",
    "age_rating",
    "official_price",
    "screenshots",
)


class GameMetadataUtil:
    """游戏公共资料空值判断与远程回填。"""

    @staticmethod
    def pair_from_source(source_name: Optional[str]) -> tuple[str, str]:
        """首次入库：显示名与原始名称写入同一条源名称。"""
        name = (source_name or "").strip()
        return name, name

    @classmethod
    def original_on_create(cls, display_name: Optional[str], original: Optional[str]) -> Optional[str]:
        """创建时若未带原始名称，则与显示名保持一致；已有原始名称原样保留。"""
        if not cls.is_blank(original):
            return original.strip() if isinstance(original, str) else original
        text = (display_name or "").strip()
        return text or None

    @staticmethod
    def drop_locked_fields(data: dict, *fields: str) -> dict:
        locked = set(fields)
        return {key: value for key, value in data.items() if key not in locked}

    @staticmethod
    def is_blank(value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, str) and not value.strip():
            return True
        if isinstance(value, str) and value.strip() in _BLANK_STRINGS:
            return True
        return False

    @classmethod
    def apply_remote_if_blank(
        cls,
        game: Any,
        metadata: Any,
        fields: Iterable[str] = METADATA_FILL_FIELDS,
    ) -> bool:
        """只回填本地空字段，不覆盖已校准或手工填写的资料。"""
        if not game or not metadata:
            return False
        changed = False
        for field in fields:
            incoming = getattr(metadata, field, None)
            if cls.is_blank(incoming):
                continue
            if cls.is_blank(getattr(game, field, None)):
                setattr(game, field, incoming)
                changed = True
        return changed
