"""同步任务的统一日志记录与敏感信息脱敏。"""

import logging
import re
from typing import Any, Optional


LOGGER_NAME = "game_library.sync"


def configure_application_logging() -> None:
    """配置应用日志，避免依赖 Python 默认日志行为而丢失诊断信息。"""
    logger = logging.getLogger("game_library")
    if logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def _redact(value: Any) -> str:
    """日志保留诊断上下文，但不记录 Authorization、token 或授权码明文。"""
    text = str(value)
    text = re.sub(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s,'\"]+", r"\1***", text)
    text = re.sub(r"(?i)((?:refresh_)?token\s*[:=]\s*)[^\s,'\"]+", r"\1***", text)
    text = re.sub(r"(?i)(authorizationcode\s*[:=]\s*)[^\s,'\"]+", r"\1***", text)
    return text


def log_sync_failure(platform: str, stage: str, error: Any, *, exc_info: bool = False) -> None:
    """记录平台同步失败；`exc_info=True` 时附上完整 Python 调用栈。"""
    logger = logging.getLogger(LOGGER_NAME)
    message = "[%s] %s failed: %s"
    args = (platform, stage, _redact(error))
    if exc_info:
        logger.error(message, *args, exc_info=True)
    else:
        logger.warning(message, *args)
