from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Optional

from dotenv import dotenv_values

from app.common.enums import SyncPlatformEnum
from app.core.config import ENV_PATH, settings

KNOWN_PLATFORMS = {item.value for item in SyncPlatformEnum}

LEGACY_SESSION_FILES = {
    "STEAM": "steam_session.json",
    "PSN": "psn_session.json",
    "XBOX": "xbox_session.json",
    "NINTENDO": "nintendo_session.json",
}


def _text(value: Any) -> str:
    return str(value or "").strip()


def _read_json(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


class SyncSessionStore:
    def __init__(self, storage_dir: Path | None = None, env_path: Path | None = None):
        self.storage_dir = Path(storage_dir or settings.STORAGE_DIR)
        self.env_path = Path(env_path) if env_path is not None else ENV_PATH
        self.path = self.storage_dir / "sync_session.json"
        self._lock = threading.Lock()

    def get(self, platform: str) -> Optional[dict[str, Any]]:
        key = (platform or "").upper().strip()
        for row in self.all():
            if row.get("platform") == key:
                return row
        return None

    def all(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(row) for row in self._read_unlocked()]

    def upsert(
        self,
        platform: str,
        credentials: dict[str, Any],
        profile: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        key = (platform or "").upper().strip()
        entry = {
            "platform": key,
            "credentials": dict(credentials or {}),
            "profile": dict(profile or {}),
        }
        with self._lock:
            rows = self._read_unlocked()
            replaced = False
            for idx, row in enumerate(rows):
                if row.get("platform") == key:
                    rows[idx] = entry
                    replaced = True
                    break
            if not replaced:
                rows.append(entry)
            self._write_unlocked(rows)
        return dict(entry)

    def clear(self, platform: str) -> None:
        key = (platform or "").upper().strip()
        with self._lock:
            rows = [row for row in self._read_unlocked() if row.get("platform") != key]
            self._write_unlocked(rows)

    def migrate_if_needed(self) -> bool:
        with self._lock:
            if self.path.exists():
                return False
            env = dotenv_values(self.env_path) if self.env_path.exists() else {}
            rows: list[dict[str, Any]] = []
            steam = self._migrate_steam(env)
            if steam:
                rows.append(steam)
            psn = self._migrate_psn(env)
            if psn:
                rows.append(psn)
            xbox = self._migrate_xbox(env)
            if xbox:
                rows.append(xbox)
            nintendo = self._migrate_nintendo()
            if nintendo:
                rows.append(nintendo)
            epic = self._migrate_epic()
            if epic:
                rows.append(epic)
            self._write_unlocked(rows)
            for name in LEGACY_SESSION_FILES.values():
                legacy = self.storage_dir / name
                if legacy.exists():
                    legacy.unlink()
            return True

    def _migrate_steam(self, env: dict) -> Optional[dict[str, Any]]:
        api_key = _text(env.get("STEAM_WEB_API_KEY"))
        data = _read_json(self.storage_dir / "steam_session.json")
        data = data if isinstance(data, dict) else {}
        steam_id = _text(data.get("steam_id")) or _text(env.get("STEAM_64_ID") or env.get("STEAM_ID64"))
        if not api_key or not steam_id:
            return None
        profile = data.get("profile") if isinstance(data.get("profile"), dict) else {}
        return {"platform": "STEAM", "credentials": {"steam_id": steam_id, "api_key": api_key}, "profile": profile}

    def _migrate_psn(self, env: dict) -> Optional[dict[str, Any]]:
        npsso = _text(env.get("PSN_NPSSO_TOKEN"))
        if not npsso:
            return None
        profile = _read_json(self.storage_dir / "psn_session.json")
        profile = profile if isinstance(profile, dict) else {}
        return {"platform": "PSN", "credentials": {"npsso": npsso}, "profile": profile}

    def _migrate_xbox(self, env: dict) -> Optional[dict[str, Any]]:
        api_key = _text(env.get("XBOX_API_KEY"))
        if not api_key:
            return None
        profile = _read_json(self.storage_dir / "xbox_session.json")
        profile = profile if isinstance(profile, dict) else {}
        return {"platform": "XBOX", "credentials": {"api_key": api_key}, "profile": profile}

    def _migrate_nintendo(self) -> Optional[dict[str, Any]]:
        data = _read_json(self.storage_dir / "nintendo_session.json")
        data = data if isinstance(data, dict) else {}
        token = _text(data.get("session_token"))
        if not token:
            return None
        profile = data.get("profile") if isinstance(data.get("profile"), dict) else {}
        return {"platform": "NINTENDO", "credentials": {"session_token": token}, "profile": profile}

    def _migrate_epic(self) -> Optional[dict[str, Any]]:
        user = _read_json(self.storage_dir / "epic" / "legendary" / "user.json")
        user = user if isinstance(user, dict) else {}
        account = _text(user.get("displayName") or user.get("account_id"))
        if not account:
            return None
        games_available = 0
        assets = _read_json(self.storage_dir / "epic" / "legendary" / "assets.json")
        if isinstance(assets, list):
            games_available = len(assets)
        elif isinstance(assets, dict):
            games_available = sum(len(v) for v in assets.values() if isinstance(v, list))
        return {
            "platform": "EPIC",
            "credentials": {},
            "profile": {
                "account_id": _text(user.get("account_id") or account),
                "nickname": account,
                "games_available": games_available,
            },
        }

    def _read_unlocked(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return []
        if not isinstance(raw, list):
            return []
        rows = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            platform = str(item.get("platform") or "").upper().strip()
            if platform not in KNOWN_PLATFORMS:
                continue
            creds = item.get("credentials") if isinstance(item.get("credentials"), dict) else {}
            profile = item.get("profile") if isinstance(item.get("profile"), dict) else {}
            rows.append({"platform": platform, "credentials": dict(creds), "profile": dict(profile)})
        return rows

    def _write_unlocked(self, rows: list[dict[str, Any]]) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


sync_session_store = SyncSessionStore()
