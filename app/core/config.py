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
    
    # MySQL 连接配置（也可用 DATABASE_URL 整串覆盖）
    MYSQL_HOST: str = "127.0.0.1"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "game_library"
    MYSQL_PASSWORD: str = "game_library"
    MYSQL_DATABASE: str = "game_library"
    DATABASE_URL: str = ""
    
    # IGDB (Twitch Developer) API 凭证
    TWITCH_CLIENT_ID: str = ""
    TWITCH_CLIENT_SECRET: str = ""
    
    # 通用网络代理配置 (供 Steam, PSN, Xbox, Nintendo, IGDB 同步使用，例如: http://127.0.0.1:7890 或 http://127.0.0.1:7897)
    PROXY_URL: str = ""
    STEAM_PROXY_URL: str = ""  # 兼容旧版配置项

    # 同步并发控制参数 (默认 5)
    SYNC_CONCURRENCY: int = 5
    
    # 跨域设置
    BACKEND_CORS_ORIGINS: list[str] = ["*"]

    # Web 前端与 API 监听端口（本地 uvicorn / python -m 与 Docker 宿主机映射共用）
    GAME_LIBRARY_PORT: int = 8080
    GAME_LIBRARY_HOST: str = "0.0.0.0"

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

    @staticmethod
    def _require_mysql_async_url(url: str) -> str:
        if url.lower().startswith("mysql+asyncmy://"):
            return url
        raise ValueError("仅支持 MySQL 异步连接（mysql+asyncmy://...）")

    @property
    def sqlalchemy_database_url(self) -> str:
        """组装 SQLAlchemy 异步 MySQL 连接串。"""
        explicit = (self.DATABASE_URL or "").strip()
        if explicit:
            return self._require_mysql_async_url(explicit)
        from urllib.parse import quote_plus
        user = quote_plus(self.MYSQL_USER or "")
        password = quote_plus(self.MYSQL_PASSWORD or "")
        host = (self.MYSQL_HOST or "127.0.0.1").strip()
        database = (self.MYSQL_DATABASE or "game_library").strip()
        port = int(self.MYSQL_PORT or 3306)
        return self._require_mysql_async_url(
            f"mysql+asyncmy://{user}:{password}@{host}:{port}/{database}"
            "?charset=utf8mb4"
        )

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
    def effective_game_library_host(self) -> str:
        self.reload_if_changed()
        return (self.GAME_LIBRARY_HOST or "0.0.0.0").strip() or "0.0.0.0"

    @property
    def effective_game_library_port(self) -> int:
        self.reload_if_changed()
        try:
            val = int(self.GAME_LIBRARY_PORT)
            return max(1, min(val, 65535))
        except Exception:
            return 8080

settings = Settings()

# 确保存储目录存在
settings.STATIC_DIR.mkdir(parents=True, exist_ok=True)
settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
