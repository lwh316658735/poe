"""词缀匹配的内聚规则组件。"""

from __future__ import annotations

from poe_tool.domain.parser_component import ParserComponent


class ReforgeCriteriaMatcher(ParserComponent):
    def compare_with_reforge_criteria(
        self,
        data,
        include_affixes,
        exclude_affixes,
        total_affix_count=0,
        exclude_logic="or",
    ):
        if not data:
            return {"status": "no_map_data", "message": "没有地图数据"}
        include_affixes = include_affixes or {}
        result = self._initial_result(data)
        and_results, and_satisfied = self._check_regular_affixes(
            data,
            include_affixes.get("and_affixes", []),
            "include",
        )
        or_affixes = include_affixes.get("or_affixes", [])
        or_results, or_satisfied, _ = self._check_regular_affixes_or(
            data,
            or_affixes,
            "include",
            include_affixes.get("or_min_count", 1),
        )
        result["include_results"] = and_results + or_results
        result["meet_include_criteria"] = and_satisfied and (
            or_satisfied if or_affixes else True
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

    def _apply_exclude_result(self, result, data, affixes, logic):
        if logic == "or":
            checks, satisfied = self._check_regular_affixes(
                data,
                affixes,
                "exclude",
            )
        else:
            checks, satisfied = self._check_exclude_affixes_and(data, affixes)
        result["exclude_results"] = checks
        result["meet_exclude_criteria"] = satisfied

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

    def _check_regular_affixes(self, data, affixes, condition_type):
        """检查普通词缀条件（AND逻辑）"""
        results = []
        satisfied = True
        
        for condition in affixes:
            # 跳过地图特殊属性
            if self._is_map_special_attribute(condition):
                continue
                
            result = self.check_affix_condition(data, condition, condition_type)
            results.append(result)
            
            if condition_type == "include" and not result["matched"]:
                satisfied = False
            elif condition_type == "exclude" and result["matched"]:
                satisfied = False
        
        return results, satisfied
    
    def _check_exclude_affixes_and(self, data, affixes):
        """检查排除词缀条件（AND逻辑）- 所有排除词缀都匹配才不满足条件"""
        results = []
        satisfied = True
        
        if not affixes:
            return results, satisfied
        
        matched_count = 0
        
        for condition in affixes:
            # 跳过地图特殊属性
            if self._is_map_special_attribute(condition):
                continue
                
            result = self.check_affix_condition(data, condition, "exclude")
            results.append(result)
            
            if result["matched"]:
                matched_count += 1
        
        # AND逻辑：只有当所有排除词缀都匹配时，才不满足条件
        if matched_count == len([a for a in affixes if not self._is_map_special_attribute(a)]):
            satisfied = False
        
        return results, satisfied
    
    def _check_regular_affixes_or(
        self,
        data,
        affixes,
        condition_type,
        min_count=1,
    ):
        if not affixes:
            return [], True, True
        results = []
        map_only = True
        for condition in affixes:
            if self._is_map_special_attribute(condition):
                result = self._check_special_affix(data, condition)
            else:
                map_only = False
                result = self.check_affix_condition(data, condition, condition_type)
            if result is not None:
                results.append(result)
        matched_count = sum(result["matched"] for result in results)
        satisfied = matched_count >= min_count
        return results, satisfied, map_only

    def _check_special_affix(self, data, condition):
        parts = condition.split()
        if len(parts) < 3:
            return None
        attribute, operator, raw_target = parts[:3]
        values = {
            "更多地图": self._safe_int(data.get("more_maps", 0)),
            "更多圣甲虫": self._safe_int(data.get("more_scarabs", 0)),
            "更多通货": self._safe_int(data.get("more_currency", 0)),
            "物品数量": self._safe_int(data.get("item_quantity", 0)),
            "物品稀有度": self._safe_int(data.get("item_rarity", 0)),
        }
        if attribute not in values:
            return None
        try:
            target = int(raw_target)
        except ValueError:
            return None
        current = values[attribute]
        matched = self._evaluate_condition(current, operator, target)
        return {
            "matched": matched,
            "condition": condition,
            "message": (
                f"{attribute}: {current} {operator} {target} "
                f"→ {'✓' if matched else '✗'}"
            ),
            "affix_name": attribute,
        }

    def _is_map_special_attribute(self, condition):
        """判断是否为地图特殊属性"""
        map_attributes = ["更多地图", "更多圣甲虫", "更多通货", "物品数量", "物品稀有度"]
        return any(attr in condition for attr in map_attributes)
    
