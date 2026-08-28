import re
from typing import Optional


class PsnProfileUtil:
    """解析 PSN profile JSON 中的国家码与个人简介。"""

    @staticmethod
    def extract_country_code(data: Optional[dict]) -> str:
        if not isinstance(data, dict):
            return ""
        personal = data.get("personalDetail") or {}
        if not isinstance(personal, dict):
            personal = {}
        direct = (
            data.get("country")
            or data.get("region")
            or personal.get("country")
            or personal.get("region")
            or ""
        )
        if isinstance(direct, str) and len(direct.strip()) == 2 and direct.strip().isalpha():
            return direct.strip().upper()
        locales = data.get("languages") or data.get("locales") or data.get("locale") or []
        if isinstance(locales, str):
            locales = [locales]
        if not isinstance(locales, list):
            locales = []
        for loc in locales:
            parts = [p for p in re.split(r"[-_]", str(loc or "")) if p]
            if len(parts) >= 2 and len(parts[-1]) == 2 and parts[-1].isalpha():
                return parts[-1].upper()
        return ""

    @staticmethod
    def extract_about_me(data: Optional[dict]) -> str:
        if not isinstance(data, dict):
            return ""
        personal = data.get("personalDetail") or {}
        if not isinstance(personal, dict):
            personal = {}
        about = (
            data.get("aboutMe")
            or data.get("about_me")
            or personal.get("aboutMe")
            or personal.get("about_me")
            or ""
        )
        return str(about or "").strip()
