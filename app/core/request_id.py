"""请求链路 ID，与统一响应中的 requestId 对齐。"""

from __future__ import annotations

import uuid
from contextvars import ContextVar

from starlette.types import ASGIApp, Receive, Scope, Send

_request_id: ContextVar[str] = ContextVar("request_id", default="")


def new_request_id() -> str:
    return uuid.uuid4().hex


def get_request_id() -> str:
    return _request_id.get() or new_request_id()


def set_request_id(value: str) -> None:
    _request_id.set(value)


class RequestIdASGIMiddleware:
    """纯 ASGI 中间件，避免 BaseHTTPMiddleware 与 SQLAlchemy 异步连接池抢事件循环。"""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        request_id = incoming.get("x-request-id") or new_request_id()
        set_request_id(request_id)
        header_value = request_id.encode("latin-1")

        async def send_with_request_id(message: dict) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                headers.append((b"x-request-id", header_value))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_request_id)
