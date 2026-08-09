"""单个词缀条件的匹配规则。"""

from __future__ import annotations

import re

from poe_tool.domain.parser_component import ParserComponent


class AffixConditionMatcher(ParserComponent):
    def check_affix_condition(self, data, condition, condition_type):
        del condition_type
        parsed = self._parse_condition(condition)
        if parsed is None:
            return {"matched": False, "message": f"无效的条件格式: {condition}"}
        affix_name, operator, target_value = parsed
        found = self._find_affix(data, affix_name)
        if found is None:
            return self._missing_result(condition, affix_name)
        affix, match_type, effect = found
        if operator is None or target_value is None:
            return self._presence_result(
                condition,
                affix_name,
                affix,
                match_type,
                effect,
            )
        values = self._affix_values(affix)
        if not values:
            return self._missing_value_result(condition, affix_name, affix)
        return self._numeric_result(
            condition,
            affix_name,
            affix,
            match_type,
            effect,
            operator,
            target_value,
            values[0],
        )

    @staticmethod
    def _parse_condition(condition):
        parts = condition.strip().split()
        if not parts:
            return None
        operator = parts[1] if len(parts) >= 2 else None
        if len(parts) < 3:
            return parts[0], operator, None
        try:
            return parts[0], operator, float(parts[2])
        except ValueError:
            return parts[0], operator, None

    @staticmethod
    def _find_affix(data, affix_name):
        for affix in data.get("prefixes", []) + data.get("suffixes", []):
            if affix_name in affix["name"] or affix["name"] in affix_name:
                return affix, "name", None
            for effect in affix.get("effects", []):
                if affix_name in effect or effect in affix_name:
                    return affix, "effect", effect
        return None

    @staticmethod
    def _affix_values(affix):
        values = []
        for effect in affix.get("effects", []):
            values.extend(
                float(value)
                for value in re.findall(r"[+\-]?\d+(?:\.\d+)?", effect)
            )
        return values

    @staticmethod
    def _presence_result(condition, affix_name, affix, match_type, effect):
        if match_type == "name":
            message = f"找到词缀: {affix['name']}"
        else:
            message = f"在词缀 {affix['name']} 的效果中找到: {effect}"
        return {
            "matched": True,
            "condition": condition,
            "message": message,
            "affix_name": affix_name,
            "found_affix": affix["name"],
            "match_type": match_type,
            "matched_effect": effect,
        }

    @staticmethod
    def _numeric_result(
        condition,
        affix_name,
        affix,
        match_type,
        effect,
        operator,
        target,
        actual,
    ):
        matched = AffixConditionMatcher._compare(actual, operator, target)
        label = f"词缀 {affix['name']}"
        if match_type == "effect":
            label += f" (效果: {effect})"
        return {
            "matched": matched,
            "condition": condition,
            "message": f"{label}: {actual} {operator} {target} = {matched}",
            "affix_name": affix_name,
            "found_affix": affix["name"],
            "affix_value": actual,
            "target_value": target,
            "operator": operator,
            "match_type": match_type,
            "matched_effect": effect,
        }

    @staticmethod
    def _compare(actual, operator, target):
        operations = {
            ">": actual > target,
            ">=": actual >= target,
            "=": abs(actual - target) < 0.01,
            "!=": abs(actual - target) >= 0.01,
            "<": actual < target,
            "<=": actual <= target,
        }
        return operations.get(operator, False)

    @staticmethod
    def _missing_result(condition, affix_name):
        return {
            "matched": False,
            "condition": condition,
            "message": f"未找到词缀: {affix_name}",
            "affix_name": affix_name,
        }

    @staticmethod
    def _missing_value_result(condition, affix_name, affix):
        return {
            "matched": False,
            "condition": condition,
            "message": f"词缀 {affix['name']} 中未找到数值",
            "affix_name": affix_name,
            "found_affix": affix["name"],
        }
