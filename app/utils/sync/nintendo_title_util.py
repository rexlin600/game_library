import re
import unicodedata
from typing import Optional


class NintendoTitleUtil:
    """Nintendo 活动记录标题匹配键。"""

    @staticmethod
    def match_key(value: Optional[str]) -> str:
        raw_value = re.sub(r"[™®©]", "", str(value or ""))
        normalized = unicodedata.normalize("NFKC", raw_value).lower()
        return re.sub(r"[^\w\u4e00-\u9fff]+", "", normalized)
