from typing import Optional


class TextUtil:
    @staticmethod
    def has_text(value: Optional[str]) -> bool:
        return bool(value and str(value).strip())
