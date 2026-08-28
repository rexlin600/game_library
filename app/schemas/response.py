"""统一出参包装。

响应结构：
    {
        "retCode":   1,
        "msg":       "success",
        "data":      { ... },
        "requestId": "abc123"
    }
"""
from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from app.common.result_code import ResultCode
from app.core.request_id import get_request_id

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    model_config = ConfigDict(title="统一响应", use_enum_values=True)

    retCode: ResultCode = Field(
        default=ResultCode.SUCCESS,
        description="业务结果码；1 表示成功，其他值表示失败",
    )
    msg: str = Field(
        default="success",
        description="面向用户的结果说明，不应用于程序逻辑判断",
    )
    data: T | None = Field(
        default=None,
        description="当前接口的业务数据；失败时通常为 null",
    )
    requestId: str = Field(
        default_factory=get_request_id,
        description="请求链路 ID，与响应头 X-Request-ID 一致",
    )

    @classmethod
    def ok(cls, data: T | None = None, msg: str = "success") -> ApiResponse[T]:
        return cls(retCode=ResultCode.SUCCESS, msg=msg, data=data)

    @classmethod
    def fail(
        cls,
        msg: str,
        *,
        result_code: ResultCode = ResultCode.DEFAULT_ERROR,
        data: T | None = None,
    ) -> ApiResponse[T]:
        return cls(retCode=result_code, msg=msg, data=data)
