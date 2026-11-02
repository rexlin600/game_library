import re
from typing import Optional

_TRADEMARK_CHARS_RE = re.compile(r"[™®©]")
_WHITESPACE_RE = re.compile(r"\s+")


class TextUtil:
    @staticmethod
    def has_text(value: Optional[str]) -> bool:
        return bool(value and str(value).strip())

    @staticmethod
    def normalize_title_key(value: Optional[str]) -> str:
        """生成同名游戏归组用的标题规范键：去掉商标符号、忽略大小写与多余空白。

        不同 SKU（PS+ 会员库条目 / Steam 版本 AppID / Epic 多 offer）在各自平台
        返回的名称通常一致，只有符号与空白差异；规范后即可判定为同一款游戏。
        """
        text = (value or "").strip()
        if not text:
            return ""
        cleaned = _TRADEMARK_CHARS_RE.sub("", text).casefold()
        return _WHITESPACE_RE.sub(" ", cleaned).strip()
