"""洗练条件的组合规则。"""

from __future__ import annotations

from typing import Any

from poe_tool.domain.parser_component import ParserComponent


class ReforgeCriteriaMatcher(ParserComponent):
    def compare_with_reforge_criteria(
        self,
        data: dict[str, Any] | None,
        include_affixes: dict[str, Any] | list[str] | None,
        exclude_affixes: list[str] | None,
        total_affix_count: int = 0,
        exclude_logic: str = "or",
    ) -> dict[str, Any]:
        if not data:
            return {"status": "no_map_data", "message": "没有地图数据"}
        include_affixes = include_affixes or {}
        result = self._initial_result(data)
        and_results = self._check_conditions(
            data,
            include_affixes.get("and_affixes", []),
            "include",
        )
        or_results = self._check_conditions(
            data,
            include_affixes.get("or_affixes", []),
            "include",
        )
        or_matches = sum(check["matched"] for check in or_results)
        result["include_results"] = and_results + or_results
        and_satisfied = all(check["matched"] for check in and_results)
        result["meet_include_criteria"] = and_satisfied and (
            not or_results or or_matches >= include_affixes.get("or_min_count", 1)
        )
        self._apply_exclude_result(result, data, exclude_affixes, exclude_logic)
        count_satisfied = self._apply_affix_count(result, data, total_affix_count)
        result["overall_match"] = (
            result["meet_include_criteria"]
            and result["meet_exclude_criteria"]
            and count_satisfied
        )
        return result

    @staticmethod
    def _initial_result(data):
        affixes = [
            affix["name"]
            for affix in data.get("prefixes", []) + data.get("suffixes", [])
        ]
        return {
            "status": "success",
            "map_affixes": affixes,
            "include_results": [],
            "exclude_results": [],
            "meet_include_criteria": True,
            "meet_exclude_criteria": True,
            "overall_match": True,
        }

    def _apply_exclude_result(
        self,
        result: dict[str, Any],
        data: dict[str, Any],
        affixes: list[str] | None,
        logic: str,
    ) -> None:
        checks = self._check_conditions(data, affixes, "exclude")
        match_logic = any if logic == "or" else all
        result["exclude_results"] = checks
        result["meet_exclude_criteria"] = not checks or not match_logic(
            check["matched"] for check in checks
        )

    @staticmethod
    def _apply_affix_count(result, data, required):
        prefix_count = len(data.get("prefixes", []))
        suffix_count = len(data.get("suffixes", []))
        actual = prefix_count + suffix_count
        satisfied = required <= 0 or actual == required
        result["total_affix_count_check"] = {
            "required": required,
            "actual": actual,
            "prefix_count": prefix_count,
            "suffix_count": suffix_count,
            "satisfied": satisfied,
        }
        return satisfied

    def _check_conditions(
        self,
        data: dict[str, Any],
        affixes: list[str] | None,
        condition_type: str,
    ) -> list[dict[str, Any]]:
        return [
            self.check_affix_condition(data, condition, condition_type)
            for condition in affixes or ()
        ]
