# -*- coding: utf-8 -*-
"""
数据解析模块
负责解析物品数据、地图数据等功能
"""
from poe_tool.domain.affix_matcher import AffixMatcher
from poe_tool.domain.currency_parser import CurrencyParser
from poe_tool.domain.equipment_parser import EquipmentParser
from poe_tool.domain.map_parser import MapParser
from poe_tool.domain.parsing_reporter import ParsingReporter


EQUIPMENT_TYPES = {
    "爪", "匕首", "法杖", "单手剑", "细剑", "单手斧", "单手锤", "短杖", "符文匕首",
    "弓", "长杖", "双手剑", "双手斧", "双手锤", "战杖", "鱼竿", "箭袋", "盾",
    "手套", "鞋子", "胸甲", "头部", "项链", "戒指", "腰带", "饰品", "药剂",
    "生命药剂", "魔力药剂", "复合药剂", "功能药剂", "酊剂", "珠宝", "深渊珠宝",
    "星团珠宝", "永恒珠宝",
}


class DataParser:
    """数据解析器类，负责解析各种游戏数据"""
    
    def __init__(self, log_enabled=True):
        """初始化数据解析器
        
        Args:
            log_enabled (bool): 是否启用日志输出，默认为True
        """
        self.log_enabled = log_enabled
        self.affix_matcher = AffixMatcher()
        self.equipment_parser = EquipmentParser(self)
        self.map_parser = MapParser(self)
        self.currency_parser = CurrencyParser(self)
        self.reporter = ParsingReporter(self)
    
    def parse_item_data(self, clipboard_data, reforge_criteria=None):
        """识别物品类别并委托给专用解析器。"""
        if not clipboard_data:
            return None
        category = self._first_line(clipboard_data)
        if self.log_enabled:
            print(f"[物品解析] 发现物品类别: {category}")
        data = self._parse_by_category(category, clipboard_data)
        if data is None:
            return self._empty_item(category)
        if not reforge_criteria:
            return data
        return self._with_comparison(data, reforge_criteria)

    def _parse_by_category(self, category, clipboard_data):
        if "地图" in category or "Map" in category:
            return self.parse_map_data(clipboard_data)
        if "可堆叠通货" in category:
            return self.parse_currency_data(clipboard_data)
        if self._is_equipment_category(category):
            return self.parse_equipment_data(clipboard_data)
        return None

    def _with_comparison(self, data, criteria):
        result = self.compare_with_reforge_criteria(
            data,
            criteria.get("include_affixes", []),
            criteria.get("exclude_affixes", []),
            criteria.get("total_affix_count", 0),
            criteria.get("exclude_logic", "or"),
        )
        self.print_comparison_result(result, criteria.get("exclude_logic", "or"))
        output = data.__dict__.copy() if hasattr(data, "__dict__") else data.copy()
        output["comparison_result"] = result
        return output

    @staticmethod
    def _first_line(clipboard_data):
        return clipboard_data.strip().splitlines()[0].strip()

    @staticmethod
    def _is_equipment_category(category):
        value = category.split(":", 1)[-1].strip()
        return value in EQUIPMENT_TYPES

    @staticmethod
    def _empty_item(category):
        return {
            "category": category,
            "name": None,
            "rarity": None,
            "base_type": None,
            "properties": [],
            "requirements": {},
            "affixes": [],
        }


    def parse_equipment_data(self, clipboard_data):
        return self.equipment_parser.parse_equipment_data(clipboard_data)

    def parse_map_data(self, clipboard_data):
        return self.map_parser.parse_map_data(clipboard_data)

    def parse_currency_data(self, clipboard_data):
        return self.currency_parser.parse_currency_data(clipboard_data)

    def compare_with_multi_condition_criteria(self, data, multi_condition_params):
        return self.affix_matcher.compare_with_multi_condition_criteria(
            data,
            multi_condition_params,
        )

    def compare_with_reforge_criteria(
        self,
        data,
        include_affixes,
        exclude_affixes,
        total_affix_count=0,
        exclude_logic="or",
    ):
        return self.affix_matcher.compare_with_reforge_criteria(
            data,
            include_affixes,
            exclude_affixes,
            total_affix_count,
            exclude_logic,
        )

    def check_affix_condition(self, data, condition, condition_type):
        return self.affix_matcher.check_affix_condition(data, condition, condition_type)

    def print_comparison_result(self, comparison_result, exclude_logic="or"):
        return self.reporter.print_comparison_result(comparison_result, exclude_logic)

    def print_equipment_parsing_result(self, item_info):
        return self.reporter.print_equipment_parsing_result(item_info)
