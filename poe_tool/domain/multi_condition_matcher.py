"""多条件组词缀匹配。"""

from __future__ import annotations

from poe_tool.domain.parser_component import ParserComponent


class MultiConditionMatcher(ParserComponent):
    def compare_with_multi_condition_criteria(self, data, params):
        if not data:
            return {"status": "no_map_data", "message": "没有地图数据"}
        groups = params.get("condition_groups", [])
        if not groups:
            return {"status": "no_conditions", "message": "没有条件组"}
        result = {
            "status": "success",
            "map_affixes": self._affix_names(data),
            "group_results": [
                self._evaluate_group(data, group, index)
                for index, group in enumerate(groups)
            ],
        }
        result["overall_match"] = any(group["match"] for group in result["group_results"])
        return result

    def _evaluate_group(self, data, group, index):
        include = {
            "and_affixes": group.get("and_affixes", []),
            "or_affixes": group.get("or_affixes", []),
            "or_min_count": group.get("or_min_count", 1),
        }
        result = self.compare_with_reforge_criteria(
            data,
            include,
            group.get("exclude_affixes", []),
            group.get("total_affix_count", 0),
            group.get("exclude_logic", "or"),
        )
        return {
            "group_name": group.get("name", f"条件组{index + 1}"),
            "group_index": index,
            "match": result["overall_match"],
            "include_results": result["include_results"],
            "exclude_results": result["exclude_results"],
            "affix_count_check": result.get("total_affix_count_check", {}),
        }

    @staticmethod
    def _affix_names(data):
        return [
            affix["name"]
            for affix in data.get("prefixes", []) + data.get("suffixes", [])
        ]
