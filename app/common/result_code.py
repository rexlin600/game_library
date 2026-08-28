"""统一业务结果码。"""

from __future__ import annotations

from enum import IntEnum


class ResultCode(IntEnum):
    """整数值用于程序判断，message 为默认中文说明。"""

    SUCCESS = (1, "成功")
    DEFAULT_ERROR = (0, "默认失败")
    PARAM_NOT_VALID = (4000, "请求参数无效")
    METHOD_NOT_VALID = (4001, "请求方法无效")
    RESOURCE_NOT_FOUND = (4040, "请求资源不存在")
    PATH_NOT_FOUND = (4042, "请求路径不存在")
    SYSTEM_ERROR = (-1, "系统错误")

    message: str

    def __new__(cls, code: int, message: str):
        obj = int.__new__(cls, code)
        obj._value_ = code
        obj.message = message
        return obj
