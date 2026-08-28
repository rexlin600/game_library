from datetime import date
from typing import Any

from app.utils.enum_util import EnumUtil


class PayloadUtil:
    """请求体字段规范化：展开枚举、解析日期字符串。"""

    _DATE_FIELDS = ("purchase_date", "release_date")

    @classmethod
    def normalize(cls, data: dict[str, Any]) -> dict[str, Any]:
        normalized: dict[str, Any] = {}
        for key, value in data.items():
            value = EnumUtil.unwrap(value)
            if key in cls._DATE_FIELDS:
                value = cls._parse_date(value)
            normalized[key] = value
        return normalized

    @staticmethod
    def _parse_date(value: Any) -> Any:
        if not isinstance(value, str):
            return value
        text = value.strip()
        if not text:
            return None
        try:
            return date.fromisoformat(text[:10])
        except Exception:
            return None
