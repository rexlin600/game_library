from typing import Any


class EnumUtil:
    """把枚举或原始值统一展开为可入库的标量。"""

    @staticmethod
    def unwrap(value: Any) -> Any:
        return getattr(value, "value", value)
