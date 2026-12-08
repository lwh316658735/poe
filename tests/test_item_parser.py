import unittest

from poe_tool.domain.item_parser import DataParser


EQUIPMENT_TEXT = """物品类别: 胸甲
稀 有 度: 稀有
末日之壳
瓦尔法衣
--------
品质: +20%
能量护盾: 200
--------
物品等级: 86
--------
{ 前缀属性 "强健" (等阶：1) }
+100 最大生命
--------
{ 后缀属性 "火焰" (等阶：2) }
+35% 火焰抗性"""

MAP_TEXT = """物品类别: 地图
稀 有 度: 稀有
危城广场
广场地图
--------
地图阶级: 16
物品数量: +80%
物品稀有度: +40%
怪物群大小: +25%
--------
{ 前缀属性 "危险" }
怪物造成的伤害提高 30%"""

CURRENCY_TEXT = """物品类别: 可堆叠通货
稀 有 度: 通货
混沌石
--------
堆叠数量: 17/20"""


class ItemParserTests(unittest.TestCase):
    def setUp(self):
        self.parser = DataParser(log_enabled=False)

    def test_equipment_parser_extracts_core_fields_and_affixes(self):
        result = self.parser.parse_equipment_data(EQUIPMENT_TEXT)

        self.assertEqual(result["item_level"], 86)
        self.assertEqual(result["quality"], 20)
        self.assertEqual(result["energy_shield"], 200)
        self.assertEqual(result["prefixes"][0]["name"], "强健")
        self.assertEqual(result["suffixes"][0]["name"], "火焰")

    def test_map_parser_extracts_map_bonuses(self):
        result = self.parser.parse_map_data(MAP_TEXT)

        self.assertEqual(result["tier"], 16)
        self.assertEqual(result["item_quantity"], 80)
        self.assertEqual(result["item_rarity"], 40)
        self.assertEqual(result["pack_size"], 25)

    def test_map_threads_support_english_clipboard_label_and_condition(self):
        clipboard = MAP_TEXT.replace("怪物群大小: +25%", "More Threads: +31%")
        data = self.parser.parse_item_data(clipboard)

        result = self.parser.check_affix_condition(data, "More Threads >= 30", "include")

        self.assertTrue(result["matched"])
        self.assertEqual(result["affix_value"], 31)

    def test_map_bonuses_follow_group_include_and_exclude_rules(self):
        clipboard = MAP_TEXT.replace(
            "怪物群大小: +25%", "更多丝线：+30%\n更多圣甲虫: +50%"
        )
        data = self.parser.parse_item_data(clipboard)
        threads = "更多丝线 >= 30"
        scarabs = "更多圣甲虫 >= 50"
        unmet = "更多圣甲虫 > 50"
        groups = [
            {"and_affixes": [unmet]},
            {"or_affixes": [threads, unmet, scarabs], "or_min_count": 2},
            {"or_affixes": [threads, unmet, scarabs], "or_min_count": 3},
            {"and_affixes": [scarabs], "exclude_affixes": [threads, unmet]},
            {
                "and_affixes": [scarabs],
                "exclude_affixes": [threads, unmet],
                "exclude_logic": "and",
            },
            {
                "and_affixes": [scarabs],
                "exclude_affixes": [threads, scarabs],
                "exclude_logic": "and",
            },
        ]

        result = self.parser.compare_with_multi_condition_criteria(
            data, {"condition_groups": groups}
        )

        self.assertEqual(
            [group["match"] for group in result["group_results"]],
            [False, True, False, False, True, False],
        )

    def test_currency_parser_extracts_stack(self):
        result = self.parser.parse_currency_data(CURRENCY_TEXT)

        self.assertEqual(result["name"], "混沌石")
        self.assertEqual(result["stack_count"], 17)
        self.assertEqual(result["max_stack"], 20)

    def test_affix_matcher_handles_numeric_effect_condition(self):
        data = self.parser.parse_equipment_data(EQUIPMENT_TEXT)

        result = self.parser.check_affix_condition(data, "火焰抗性 >= 30", "include")

        self.assertTrue(result["matched"])
        self.assertEqual(result["affix_value"], 35)

    def test_item_dispatches_by_category(self):
        self.assertEqual(self.parser.parse_item_data(MAP_TEXT)["tier"], 16)
        self.assertEqual(self.parser.parse_item_data(CURRENCY_TEXT)["stack_count"], 17)

    def test_affix_and_or_and_exclude_logic(self):
        data = self.parser.parse_equipment_data(EQUIPMENT_TEXT)
        include = {
            "and_affixes": ["火焰抗性 >= 30"],
            "or_affixes": ["最大生命 >= 90", "冰霜抗性 >= 20"],
            "or_min_count": 1,
        }
        matched = self.parser.compare_with_reforge_criteria(data, include, [])
        excluded = self.parser.compare_with_reforge_criteria(
            data,
            include,
            ["火焰抗性 >= 30"],
            exclude_logic="or",
        )

        self.assertTrue(matched["overall_match"])
        self.assertFalse(excluded["overall_match"])

    def test_multi_condition_groups_use_or_logic(self):
        data = self.parser.parse_equipment_data(EQUIPMENT_TEXT)
        result = self.parser.compare_with_multi_condition_criteria(
            data,
            {
                "condition_groups": [
                    {"name": "不匹配", "and_affixes": ["冰霜抗性 >= 90"]},
                    {"name": "匹配", "and_affixes": ["火焰抗性 >= 30"]},
                ]
            },
        )

        self.assertTrue(result["overall_match"])
        self.assertEqual(result["group_results"][1]["group_name"], "匹配")


if __name__ == "__main__":
    unittest.main()
