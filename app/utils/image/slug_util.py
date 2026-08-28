import hashlib
import re
import unicodedata
from typing import Optional


class SlugUtil:
    """把标题 / 平台名转成可做目录名的纯英文 slug。"""

    @staticmethod
    def slugify_text(text: Optional[str], default: str = "item") -> str:
        if not text:
            return default
        text = unicodedata.normalize("NFKD", text)
        text = re.sub(r"[\s\-:：\/\\\.#\'\"’“”™®]+", "_", text.strip())
        slug = re.sub(r"[^a-zA-Z0-9_]", "", text).lower()
        slug = re.sub(r"_+", "_", slug).strip("_")
        if not slug:
            digest = hashlib.md5(text.encode("utf-8")).hexdigest()[:8]
            return f"{default}_{digest}"
        return slug[:64]

    @classmethod
    def slugify_platform(cls, platform: Optional[str]) -> str:
        if not platform:
            return "general"
        value = platform.lower()
        if "ps5" in value or "playstation 5" in value:
            return "ps5"
        if "ps4" in value or "playstation 4" in value or "playstation" in value:
            return "ps4"
        if "xbox" in value:
            return "xbox"
        if "steam" in value or "pc" in value:
            return "steam"
        if "switch" in value or "nintendo" in value:
            return "switch"
        if "hardware" in value:
            return "hardware"
        return cls.slugify_text(platform, default="general")

    @staticmethod
    def slugify_game(title: Optional[str] = "", original_title: Optional[str] = "") -> str:
        for candidate in [original_title, title]:
            if candidate:
                text = unicodedata.normalize("NFKD", candidate)
                text = re.sub(r"[\s\-:：\/\\\.#\'\"’“”™®]+", "_", text.strip())
                slug = re.sub(r"[^a-zA-Z0-9_]", "", text).lower()
                slug = re.sub(r"_+", "_", slug).strip("_")
                if slug and not slug.startswith("game_"):
                    return slug[:64]
        seed = (original_title or title or "game").strip()
        digest = hashlib.md5(seed.encode("utf-8")).hexdigest()[:8]
        return f"game_{digest}"
