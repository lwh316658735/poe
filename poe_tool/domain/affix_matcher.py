"""POE 词缀与多条件匹配规则。"""

from __future__ import annotations

from poe_tool.domain.affix_condition_matcher import AffixConditionMatcher
from poe_tool.domain.map_condition_matcher import MapConditionMatcher
from poe_tool.domain.multi_condition_matcher import MultiConditionMatcher
from poe_tool.domain.reforge_criteria_matcher import ReforgeCriteriaMatcher


class AffixMatcher:
    def __init__(self) -> None:
        self.multi_condition = MultiConditionMatcher(self)
        self.reforge_criteria = ReforgeCriteriaMatcher(self)
        self.map_condition = MapConditionMatcher(self)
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

    def check_affix_condition(self, data, condition, condition_type):
        return self.affix_condition.check_affix_condition(
            data,
            condition,
            condition_type,
        )

    def _check_map_conditions(self, conditions, map_values, logic_type):
        return self.map_condition._check_map_conditions(
            conditions,
            map_values,
            logic_type,
        )

    def _is_map_special_attribute(self, condition):
        return self.reforge_criteria._is_map_special_attribute(condition)

    def _safe_int(self, value):
        return self.map_condition._safe_int(value)

    def _evaluate_condition(self, current_value, operator, target_value):
        return self.map_condition._evaluate_condition(
            current_value,
            operator,
            target_value,
        )
