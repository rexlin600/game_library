from datetime import datetime
from typing import Optional

from app.common.consts import country_flag, country_label


class SyncAccountUtil:
    """同步账号展示相关的纯函数。"""

    @staticmethod
    def format_sync_date(dt_str_or_none: Optional[str]) -> Optional[str]:
        """从未同步时返回 None，避免卡片把「今天」当成上次更新。"""
        if not dt_str_or_none:
            return None
        try:
            dt = datetime.fromisoformat(str(dt_str_or_none))
            return dt.strftime("%Y%m%d")
        except Exception:
            digits = "".join(filter(str.isdigit, str(dt_str_or_none)))
            if len(digits) >= 8:
                return digits[:8]
            return None

    @staticmethod
    def steam_short_id(steam_id: Optional[str]) -> str:
        if steam_id and steam_id.isdigit() and len(steam_id) == 17:
            return str(int(steam_id) - 76561197960265728)
        return steam_id or ""

    @staticmethod
    def account_age_years(timecreated) -> Optional[str]:
        if not timecreated:
            return None
        try:
            years = (datetime.now().timestamp() - int(timecreated)) / (86400 * 365.25)
            return str(round(years, 1))
        except Exception:
            return None

    @staticmethod
    def country_flag(code: Optional[str]) -> str:
        return country_flag(code)

    @staticmethod
    def country_label(code: Optional[str]) -> str:
        return country_label(code)
