from typing import Any, List, Optional, Tuple

_PRESENCE_LABELS = {
    "online": "在线",
    "away": "离开",
    "busy": "忙碌",
    "offline": "离线",
    "unknown": "离线",
}


class XboxPresenceUtil:
    """解析 Xbox presence / 好友排名。"""

    @staticmethod
    def presence_label(raw: Optional[str]) -> str:
        key = str(raw or "").strip().lower()
        if not key:
            return ""
        if key in ("在线", "离线", "离开", "忙碌") or key.startswith("正在玩"):
            return str(raw).strip()
        return _PRESENCE_LABELS.get(key, str(raw).strip())

    @classmethod
    def parse_presence_payload(cls, data: Any, xuid: Optional[str] = None) -> dict:
        items: List[Any] = []
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            for key in ("people", "users", "devices"):
                val = data.get(key)
                if isinstance(val, list) and val and key != "devices":
                    items = val
                    break
            if not items:
                items = [data]

        target = str(xuid or "").strip()
        chosen = None
        for item in items:
            if not isinstance(item, dict):
                continue
            item_xuid = str(item.get("xuid") or item.get("id") or "")
            if target and item_xuid and item_xuid != target:
                continue
            chosen = item
            if not target or item_xuid == target:
                break
        if not isinstance(chosen, dict):
            return {}

        state = (
            chosen.get("state")
            or chosen.get("presenceState")
            or chosen.get("online_status")
            or chosen.get("presence")
            or ""
        )
        title = None
        last_seen = chosen.get("lastSeen") or chosen.get("last_seen") or {}
        if isinstance(last_seen, dict):
            title = last_seen.get("titleName") or last_seen.get("title_name")
        devices = chosen.get("devices") or chosen.get("presenceDevices") or []
        if isinstance(devices, list):
            for device in devices:
                if not isinstance(device, dict):
                    continue
                titles = device.get("titles") or []
                if isinstance(titles, list):
                    for item in titles:
                        if isinstance(item, dict) and item.get("name"):
                            placement = str(item.get("placement") or "").lower()
                            if placement in ("", "active", "foreground", "full"):
                                title = item.get("name")
                                break
                if title:
                    break
        label = cls.presence_label(state)
        if title and (not label or label == "在线"):
            label = f"正在玩 {title}"
        if not label:
            return {}
        return {"presence": label, "online_status": label}

    @staticmethod
    def parse_friend_rank(data: Any, my_xuid: Optional[str], my_gamerscore: int) -> str:
        people: List[Any] = []
        if isinstance(data, list):
            people = data
        elif isinstance(data, dict):
            people = data.get("people") or data.get("friends") or []
            if isinstance(people, dict):
                people = people.get("people") or []
        if not isinstance(people, list) or not people:
            return ""

        scores: List[Tuple[str, int]] = []
        my_id = str(my_xuid or "").strip()
        seen_self = False
        for person in people:
            if not isinstance(person, dict):
                continue
            xuid = str(person.get("xuid") or person.get("id") or "")
            gs = person.get("gamerscore")
            if gs is None:
                for setting in person.get("settings") or []:
                    if isinstance(setting, dict) and setting.get("id") == "Gamerscore":
                        gs = setting.get("value")
                        break
            try:
                gs_int = int(gs or 0)
            except (TypeError, ValueError):
                gs_int = 0
            scores.append((xuid, gs_int))
            if my_id and xuid == my_id:
                seen_self = True
        if not seen_self:
            scores.append((my_id, int(my_gamerscore or 0)))
        scores.sort(key=lambda item: (-item[1], item[0]))
        rank = next((i for i, item in enumerate(scores, 1) if item[0] == my_id), 0)
        if not rank:
            return ""
        return f"{rank}/{len(scores)}"
