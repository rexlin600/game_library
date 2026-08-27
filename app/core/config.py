import os
from pathlib import Path
from typing import Any
from dotenv import dotenv_values
from pydantic_settings import BaseSettings

# 项目根目录 (game_library)
BASE_DIR = Path(__file__).resolve().parent.parent.parent
STATIC_DIR = BASE_DIR / "static"
STORAGE_DIR = BASE_DIR / "storage"
ENV_PATH = BASE_DIR / ".env"

class Settings(BaseSettings):
    PROJECT_NAME: str = "Game Library"
    API_V1_STR: str = "/api"
    
    # 路径配置
    BASE_DIR: Path = BASE_DIR
    STATIC_DIR: Path = STATIC_DIR
    STORAGE_DIR: Path = STORAGE_DIR
    
    COVERS_DIR: Path = STATIC_DIR / "covers"
    BANNERS_DIR: Path = STATIC_DIR / "banners"
    SCREENSHOTS_DIR: Path = STATIC_DIR / "screenshots"
    
    # 数据库配置 (使用 aiosqlite 异步 SQLite)
    DATABASE_URL: str = f"sqlite+aiosqlite:///{STORAGE_DIR}/game_vault.db"
    
    # IGDB (Twitch Developer) API 凭证
    TWITCH_CLIENT_ID: str = ""
    TWITCH_CLIENT_SECRET: str = ""
    
    # Steam Web API 官方凭证 (https://steamcommunity.com/dev/apikey)
    STEAM_WEB_API_KEY: str = ""
    STEAM_ID64: str = ""
    STEAM_64_ID: str = ""  # 兼容别名命名，支持在 .env 中直接配置 STEAM_64_ID
    
    # 通用网络代理配置 (供 Steam, PSN, Xbox, Nintendo, IGDB 同步使用，例如: http://127.0.0.1:7890 或 http://127.0.0.1:7897)
    PROXY_URL: str = ""
    STEAM_PROXY_URL: str = ""  # 兼容旧版配置项

    # PlayStation (PSN) 官方凭证 (64位 NPSSO 字符串: https://ca.account.sony.com/api/v1/ssocookie)
    PSN_NPSSO_TOKEN: str = ""

    # Xbox 官方 / OpenXBL 接口凭证 (https://xbl.io 或 Microsoft Live Token)
    XBOX_API_KEY: str = ""

    # 同步并发控制参数 (默认 5)
    SYNC_CONCURRENCY: int = 5
    
    # 跨域设置
    BACKEND_CORS_ORIGINS: list[str] = ["*"]

    _last_env_mtime: float = 0.0

    class Config:
        env_file = ".env"
        extra = "ignore"

    def reload_if_changed(self):
        """若 .env 文件发生修改，自动即时热重载所有配置参数"""
        if not ENV_PATH.exists():
            return
        try:
            current_mtime = os.path.getmtime(ENV_PATH)
            if current_mtime != self._last_env_mtime:
                self._last_env_mtime = current_mtime
                vals = dotenv_values(ENV_PATH)
                for k, v in vals.items():
                    if hasattr(self, k) and v is not None:
                        current_val = getattr(self, k)
                        field_type = type(current_val) if current_val is not None else str
                        try:
                            if field_type == int:
                                setattr(self, k, int(v))
                            elif field_type == float:
                                setattr(self, k, float(v))
                            elif field_type == bool:
                                setattr(self, k, str(v).strip().lower() in ("true", "1", "yes"))
                            else:
                                setattr(self, k, str(v))
                        except Exception:
                            setattr(self, k, v)
        except Exception:
            pass

    def __getattribute__(self, name: str) -> Any:
        if not name.startswith("_") and (name.isupper() or name.startswith("effective_")):
            try:
                object.__getattribute__(self, "reload_if_changed")()
            except Exception:
                pass
        return super().__getattribute__(name)

    @property
    def effective_sync_concurrency(self) -> int:
        self.reload_if_changed()
        try:
            val = int(self.SYNC_CONCURRENCY)
            return max(1, min(val, 20))
        except Exception:
            return 5

    @property
    def effective_proxy_url(self) -> str:
        self.reload_if_changed()
        return (self.PROXY_URL or self.STEAM_PROXY_URL or "").strip()

    @property
    def effective_steam_id64(self) -> str:
        self.reload_if_changed()
        return (self.STEAM_64_ID or self.STEAM_ID64 or "").strip()

settings = Settings()

# 确保存储目录存在
settings.STATIC_DIR.mkdir(parents=True, exist_ok=True)
settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
settings.COVERS_DIR.mkdir(parents=True, exist_ok=True)
settings.BANNERS_DIR.mkdir(parents=True, exist_ok=True)
settings.SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
