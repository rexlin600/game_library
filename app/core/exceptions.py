"""统一业务异常与全局异常处理。

错误响应与正常响应统一为 ``retCode / msg / data / requestId``，HTTP 状态码
继续表达传输层结果。
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.common.result_code import ResultCode
from app.core.request_id import get_request_id

logger = logging.getLogger(__name__)

_ERROR_ENVELOPE_SCHEMA = {
    "type": "object",
    "title": "统一错误响应",
    "properties": {
        "retCode": {
            "type": "integer",
            "description": "业务结果码；1 表示成功，其他值表示失败",
        },
        "msg": {
            "type": "string",
            "description": "面向用户的结果说明，不应用于程序逻辑判断",
        },
        "data": {
            "nullable": True,
            "description": "当前接口的业务数据；失败时通常为 null",
        },
        "requestId": {
            "type": "string",
            "description": "请求链路 ID，与响应头 X-Request-ID 一致",
        },
    },
    "required": ["retCode", "msg", "requestId"],
}


def _http_result_code(status_code: int, detail: object) -> ResultCode:
    if status_code in {400, 422}:
        return ResultCode.PARAM_NOT_VALID
    if status_code == 405:
        return ResultCode.METHOD_NOT_VALID
    if status_code == 404:
        if detail == "Not Found":
            return ResultCode.PATH_NOT_FOUND
        return ResultCode.RESOURCE_NOT_FOUND
    if status_code >= 500:
        return ResultCode.SYSTEM_ERROR
    return ResultCode.DEFAULT_ERROR


def _error_response(status_code: int, result_code: ResultCode, msg: str) -> JSONResponse:
    request_id = get_request_id()
    response = JSONResponse(
        status_code=status_code,
        content={
            "retCode": result_code.value,
            "msg": msg,
            "data": None,
            "requestId": request_id,
        },
    )
    response.headers["X-Request-ID"] = request_id
    return response


def _rewrite_error_responses(schema: dict) -> None:
    components = schema.setdefault("components", {}).setdefault("schemas", {})
    components["ApiErrorResponse"] = _ERROR_ENVELOPE_SCHEMA
    error_ref = {"$ref": "#/components/schemas/ApiErrorResponse"}
    for path_item in schema.get("paths", {}).values():
        if not isinstance(path_item, dict):
            continue
        for operation in path_item.values():
            if not isinstance(operation, dict):
                continue
            responses = operation.setdefault("responses", {})
            if "422" in responses:
                responses["422"] = {
                    "description": "请求参数校验失败",
                    "content": {"application/json": {"schema": error_ref}},
                }
    components.pop("HTTPValidationError", None)
    components.pop("ValidationError", None)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    @app.exception_handler(StarletteHTTPException)
    async def _http_exception_handler(
        request: Request, exc: HTTPException | StarletteHTTPException
    ) -> JSONResponse:
        msg = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        logger.warning("HTTP 异常 code=%s msg=%s path=%s", exc.status_code, msg, request.url.path)
        response = _error_response(
            exc.status_code,
            _http_result_code(exc.status_code, exc.detail),
            msg,
        )
        response.headers.update(exc.headers or {})
        return response

    @app.exception_handler(RequestValidationError)
    async def _validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        messages = [str(error.get("msg", "")) for error in exc.errors()]
        msg = "；".join(message for message in messages if message) or "请求参数校验失败"
        logger.warning("请求参数校验失败 msg=%s path=%s", msg, request.url.path)
        return _error_response(422, ResultCode.PARAM_NOT_VALID, msg)

    @app.exception_handler(Exception)
    async def _unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("未处理异常 path=%s", request.url.path)
        return _error_response(500, ResultCode.SYSTEM_ERROR, ResultCode.SYSTEM_ERROR.message)

    original_openapi = app.openapi

    def _openapi() -> dict:
        schema = original_openapi()
        _rewrite_error_responses(schema)
        return schema

    app.openapi = _openapi
