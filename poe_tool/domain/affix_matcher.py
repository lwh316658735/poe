"""POE 词缀与多条件匹配规则。"""

from __future__ import annotations

from typing import Any

from poe_tool.domain.affix_condition_matcher import AffixConditionMatcher
from poe_tool.domain.map_condition_matcher import MapConditionMatcher
from poe_tool.domain.multi_condition_matcher import MultiConditionMatcher
from poe_tool.domain.reforge_criteria_matcher import ReforgeCriteriaMatcher


class AffixMatcher:
    def __init__(self) -> None:
        self.multi_condition = MultiConditionMatcher(self)
        self.reforge_criteria = ReforgeCriteriaMatcher(self)
        self.map_condition = MapConditionMatcher()
        self.affix_condition = AffixConditionMatcher(self)

    def compare_with_multi_condition_criteria(self, data, params):
        return self.multi_condition.compare_with_multi_condition_criteria(data, params)

    def compare_with_reforge_criteria(
        self,
        data,
        include_affixes,
        exclude_affixes,
        total_affix_count=0,
        exclude_logic="or",
    ):
        return self.reforge_criteria.compare_with_reforge_criteria(
            data,
            include_affixes,
            exclude_affixes,
            total_affix_count,
            exclude_logic,
        )

    def check_affix_condition(
        self,
        data: dict[str, Any],
        condition: str,
        condition_type: str,
    ) -> dict[str, Any]:
        map_result = self.map_condition.check_condition(data, condition)
        if map_result is not None:
            return map_result
        return self.affix_condition.check_affix_condition(
            data,
            condition,
            condition_type,
        )
