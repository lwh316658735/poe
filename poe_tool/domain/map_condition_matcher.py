"""词缀匹配的内聚规则组件。"""

from __future__ import annotations

from poe_tool.domain.parser_component import ParserComponent


class MapConditionMatcher(ParserComponent):
    def _check_map_special_attributes(self, data, and_affixes, or_affixes):
        """检查地图特殊属性（更多地图、更多圣甲虫、更多通货、物品数量、物品稀有度）"""
        if data.get('category') != "地图":
            return True, True
            
        # 获取地图特殊属性值
        map_values = {
            "更多地图": self._safe_int(data.get('more_maps', 0)),
            "更多圣甲虫": self._safe_int(data.get('more_scarabs', 0)),
            "更多通货": self._safe_int(data.get('more_currency', 0)),
            "物品数量": self._safe_int(data.get('item_quantity', 0)),
            "物品稀有度": self._safe_int(data.get('item_rarity', 0))
        }
        
        # 检查AND条件
        and_result = self._check_map_conditions(and_affixes, map_values, logic_type="and")
        
        # 检查OR条件
        or_result = self._check_map_conditions(or_affixes, map_values, logic_type="or")
        
        return and_result, or_result
    
    def _check_map_conditions(self, conditions, map_values, logic_type="and"):
        """检查地图条件"""
        if not conditions:
            return True
            
        # 过滤出地图特殊属性条件
        map_conditions = [cond for cond in conditions if self._is_map_special_attribute(cond)]
        
        if not map_conditions:
            return True
            
        results = []
        for condition in map_conditions:
            try:
                parts = condition.split()
                if len(parts) < 3:
                    continue
                    
                attr_name = parts[0]
                operator = parts[1]
                target_value = int(parts[2])
                
                if attr_name not in map_values or target_value <= 0:
                    continue
                    
                current_value = map_values[attr_name]
                result = self._evaluate_condition(current_value, operator, target_value)
                results.append(result)
                
            except (ValueError, IndexError):
                continue
        
        if not results:
            return True
            
        # 根据逻辑类型返回结果
        if logic_type == "and":
            return all(results)
        else:  # or
            return any(results)
    
    def _evaluate_condition(self, current_value, operator, target_value):
        """评估条件表达式"""
        # 确保current_value不是None
        if current_value is None:
            return False
            
        operators = {
            ">": lambda x, y: x > y,
            "<": lambda x, y: x < y,
            "=": lambda x, y: x == y,
            "==": lambda x, y: x == y,
            "!=": lambda x, y: x != y,
            ">=": lambda x, y: x >= y,
            "<=": lambda x, y: x <= y
        }
        
        if operator in operators:
            try:
                return operators[operator](current_value, target_value)
            except (TypeError, ValueError):
                return False
        return False
    
    def _safe_int(self, value):
        """安全转换为整数"""
        try:
            return int(value) if value is not None else 0
        except (ValueError, TypeError):
            return 0
    
