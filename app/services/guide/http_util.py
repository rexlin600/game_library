"""攻略刮削用的 HTTP 客户端选项：走 PROXY_URL，失败再直连。"""

from typing import Any, Optional

import httpx

from app.core.config import settings

BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


def http_client_options() -> list[dict]:
    options: list[dict] = []
    proxy = settings.effective_proxy_url
    if proxy:
        options.append({"proxy": proxy, "trust_env": False})
    options.extend(({"trust_env": True}, {"trust_env": False}))
    deduped: list[dict] = []
    seen: set[tuple] = set()
    for opt in options:
        key = tuple(sorted(opt.items()))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(opt)
    return deduped


async def request_json(
    method: str,
    url: str,
    *,
    params: Optional[dict] = None,
    data: Any = None,
    headers: Optional[dict] = None,
    timeout: float = 8.0,
) -> Optional[Any]:
    merged = {
        "User-Agent": BROWSER_UA,
        "Accept": "application/json, text/plain, */*",
        **(headers or {}),
    }
    last_error: Optional[Exception] = None
    for opt in http_client_options():
        try:
            async with httpx.AsyncClient(timeout=timeout, headers=merged, follow_redirects=True, **opt) as client:
                response = await client.request(method, url, params=params, data=data)
            if response.status_code >= 400:
                continue
            return response.json()
        except Exception as exc:
            last_error = exc
            continue
    if last_error:
        print(f"[guide-http] {method} {url} 失败: {last_error}")
    return None


async def request_bytes(
    url: str,
    *,
    headers: Optional[dict] = None,
    timeout: float = 10.0,
) -> Optional[tuple[bytes, str]]:
    merged = {
        "User-Agent": BROWSER_UA,
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        **(headers or {}),
    }
    for opt in http_client_options():
        try:
            async with httpx.AsyncClient(timeout=timeout, headers=merged, follow_redirects=True, **opt) as client:
                response = await client.get(url)
            if response.status_code >= 400 or not response.content:
                continue
            content_type = (response.headers.get("content-type") or "image/jpeg").split(";")[0].strip()
            if not content_type.startswith("image/"):
                content_type = "image/jpeg"
            return response.content, content_type
        except Exception:
            continue
    return None


async def request_text(
    method: str,
    url: str,
    *,
    params: Optional[dict] = None,
    headers: Optional[dict] = None,
    timeout: float = 8.0,
) -> Optional[str]:
    merged = {
        "User-Agent": BROWSER_UA,
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        **(headers or {}),
    }
    for opt in http_client_options():
        try:
            async with httpx.AsyncClient(timeout=timeout, headers=merged, follow_redirects=True, **opt) as client:
                response = await client.request(method, url, params=params)
            if response.status_code >= 400:
                continue
            return response.text
        except Exception:
            continue
    return None
