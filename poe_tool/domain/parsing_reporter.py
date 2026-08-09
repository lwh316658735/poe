"""控制台解析报告，不参与业务判断。"""

from __future__ import annotations

from poe_tool.domain.parser_component import ParserComponent


class ParsingReporter(ParserComponent):
    def print_comparison_result(self, result, exclude_logic="or"):
        if not result or not self.log_enabled:
            return
        print("\n[词缀对比] ==================== 词缀对比结果 ====================")
        print(f"[词缀对比] 词缀: {', '.join(result.get('map_affixes', []))}")
        self._print_match_results("包含词缀检查", result.get("include_results", []), True)
        logic = "任一匹配即排除" if exclude_logic == "or" else "全部匹配才排除"
        self._print_match_results(
            f"排除词缀检查 ({logic})",
            result.get("exclude_results", []),
            False,
        )
        self._print_affix_count(result.get("total_affix_count_check"))
        status = "符合条件 ✓" if result.get("overall_match", False) else "不符合条件 ✗"
        print(f"[词缀对比] 总体匹配结果: {status}")
        print("[词缀对比] ================================================")

    @staticmethod
    def _print_match_results(title, results, positive):
        print(f"[词缀对比] {title}:")
        if not results:
            print("[词缀对比]   无词缀条件")
            return
        for result in results:
            matched = result["matched"] if positive else not result["matched"]
            status = "✓" if matched else "✗"
            print(f"[词缀对比]   {status} {result['message']}")

    @staticmethod
    def _print_affix_count(check):
        if not check:
            return
        required = check["required"]
        actual = check["actual"]
        prefix_count = check["prefix_count"]
        suffix_count = check["suffix_count"]
        status = "符合" if check["satisfied"] else "不符合"
        requirement = f"要求总数:{required}" if required > 0 else "无数量限制"
        print(
            f"[词缀对比] 词缀数量总和: {status} {requirement} 实际总数:{actual} "
            f"(前缀:{prefix_count} + 后缀:{suffix_count})"
        )

    def print_equipment_parsing_result(self, item):
        if not self.log_enabled:
            return
        print("\n[装备解析] ==================== 装备解析结果 ====================")
        self._print_scalar_fields(item)
        self._print_list("内在属性", item.implicits)
        self._print_list("附魔属性", item.enchants)
        self._print_affixes("前缀属性", item.prefixes)
        self._print_affixes("后缀属性", item.suffixes)
        print("[装备解析] ================================================")

    @staticmethod
    def _print_scalar_fields(item):
        fields = (
            ("物品类别", "category", ""),
            ("稀有度", "rarity", ""),
            ("物品名称", "name", ""),
            ("基底类型", "base_name", ""),
            ("武器类型", "weapon_type", ""),
            ("物品等级", "item_level", ""),
            ("品质", "quality", "%"),
            ("物理伤害", "physical_damage", ""),
            ("元素伤害", "elemental_damage", ""),
            ("每秒攻击次数", "attack_speed", ""),
            ("攻击暴击率", "critical_chance", "%"),
            ("护甲值", "armor", ""),
            ("闪避值", "evasion", ""),
            ("能量护盾", "energy_shield", ""),
            ("格挡几率", "block_chance", "%"),
            ("插槽配置", "sockets", ""),
            ("需求", "requirements", ""),
        )
        for label, field_name, suffix in fields:
            value = getattr(item, field_name, None)
            if value not in (None, "", [], {}):
                print(f"[装备解析] {label}: {value}{suffix}")

    @staticmethod
    def _print_list(label, values):
        if not values:
            return
        print(f"[装备解析] {label} ({len(values)}个):")
        for index, value in enumerate(values, 1):
            print(f"[装备解析]   {index}. {value}")

    @staticmethod
    def _print_affixes(label, affixes):
        if not affixes:
            return
        print(f"[装备解析] {label} ({len(affixes)}个):")
        for index, affix in enumerate(affixes, 1):
            tier = f" (等阶: {affix.get('tier')})" if affix.get("tier") else ""
            print(f"[装备解析]   {index}. {affix['name']}{tier}")
            for effect_index, effect in enumerate(affix.get("effects", []), 1):
                print(f"[装备解析]      {effect_index}) {effect}")
