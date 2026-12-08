"""地图属性条件的匹配规则。"""

from __future__ import annotations

from operator import eq, ge, gt, le, lt, ne
from typing import Any

from poe_tool.domain.map_parser import MAP_BONUS_FIELDS


_COMPARISONS = {
    ">": gt,
    ">=": ge,
    "=": eq,
    "==": eq,
    "!=": ne,
    "<": lt,
    "<=": le,
}


class MapConditionMatcher:
    def check_condition(
        self,
        data: dict[str, Any],
        condition: str,
    ) -> dict[str, Any] | None:
        if data.get("category") != "地图":
            return None
        parts = condition.rsplit(maxsplit=2)
        if not parts:
            return None
        attribute = parts[0]
        field_name = MAP_BONUS_FIELDS.get(attribute)
        if field_name is None:
            return None

        result: dict[str, Any] = {
            "matched": False,
            "condition": condition,
            "affix_name": attribute,
        }
        try:
            _, operator, raw_target = parts
            compare = _COMPARISONS[operator]
            target = int(raw_target)
        except (KeyError, ValueError):
            result["message"] = f"地图属性条件格式无效（{condition}）"
            return result

        try:
            current = int(data.get(field_name) or 0)
        except (TypeError, ValueError, OverflowError):
            current = 0
        matched = compare(current, target)
        result.update(
            matched=matched,
            affix_value=current,
            target_value=target,
            operator=operator,
            message=f"{attribute}: {current} {operator} {target} → {'✓' if matched else '✗'}",
        )
        return result
