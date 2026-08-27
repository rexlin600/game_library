"""统一计算游戏条目的人民币参考价值。"""

from collections.abc import Iterable
from typing import Any

from app.common.consts import CURRENCY_EXCHANGE_RATES


def reference_value_to_cny(amount: float | None, currency: str | None) -> float:
    """按已配置汇率将一条游戏参考价换算为人民币。"""
    try:
        value = float(amount or 0.0)
    except (TypeError, ValueError):
        value = 0.0
    rate = CURRENCY_EXCHANGE_RATES.get(str(currency or "CNY").upper(), 1.0)
    return value * rate


def sum_reference_value_cny(items: Iterable[Any]) -> float:
    """汇总游戏条目的人民币参考价值；同步与手动条目具有相同权重。"""
    return round(
        sum(
            reference_value_to_cny(
                getattr(item, "reference_price", 0.0),
                getattr(item, "purchase_currency", "CNY"),
            )
            for item in items
        ),
        2,
    )
