# -*- coding: utf-8 -*-
"""装备文本解析。"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from poe_tool.domain.models import ItemInfo, create_item_info
from poe_tool.domain.parser_component import ParserComponent


WEAPON_TYPES = {
    "爪", "匕首", "法杖", "单手剑", "细剑", "单手斧", "单手锤", "短杖",
    "符文匕首", "弓", "长杖", "双手剑", "双手斧", "双手锤", "战杖",
    "鱼竿", "箭袋",
}


@dataclass
class _AffixState:
    kind: str | None = None
    current: dict[str, Any] | None = None


class EquipmentParser(ParserComponent):
    def parse_equipment_data(self, clipboard_data):
        """解析装备数据，返回与旧配置兼容的字典。"""
        if not clipboard_data:
            return None
        item = create_item_info(category="装备")
        state = _AffixState()
        lines = clipboard_data.strip().splitlines()
        try:
            for index, raw_line in enumerate(lines):
                line = raw_line.strip()
                if line:
                    self._consume_line(index, line, lines, item, state)
            self._flush_affix(item, state)
            self.print_equipment_parsing_result(item)
            return item.__dict__
        except (TypeError, ValueError, IndexError) as exc:
            if self.log_enabled:
                print(f"[装备解析] 解析失败: {exc}")
            return None

    def _consume_line(
        self,
        index: int,
        line: str,
        lines: list[str],
        item: ItemInfo,
        state: _AffixState,
    ) -> None:
        if line == "--------":
            self._flush_affix(item, state)
            return
        if self._parse_affix_marker(line, item, state):
            return
        if self._parse_affix_effect(line, item, state):
            return
        if self._parse_property(line, lines, index, item):
            return
        self._parse_identity(index, line, item)

    def _parse_affix_marker(
        self,
        line: str,
        item: ItemInfo,
        state: _AffixState,
    ) -> bool:
        markers = (
            ("prefix", ("{ 前缀属性", "{ Prefix")),
            ("suffix", ("{ 后缀属性", "{ Suffix")),
            ("implicit", ("{ 基底属性", "{ Implicit")),
        )
        for kind, prefixes in markers:
            if not line.startswith(prefixes):
                continue
            self._flush_affix(item, state)
            state.kind = kind
            name_match = re.search(r'"([^"]+)"', line)
            tier_match = re.search(r"等阶：([^\)]+)", line)
            state.current = {
                "name": name_match.group(1) if name_match else "基底属性",
                "effects": [],
            }
            if tier_match:
                state.current["tier"] = tier_match.group(1)
            return True
        return False

    def _parse_affix_effect(
        self,
        line: str,
        item: ItemInfo,
        state: _AffixState,
    ) -> bool:
        if "(enchant)" in line:
            item.enchants.append(line.replace("(enchant)", "").strip())
            return True
        if "(implicit)" in line:
            item.implicits.append(line.replace("(implicit)", "").strip())
            return True
        if state.current is None or line.startswith(("{", "（")):
            return False
        effect = line.strip()
        if state.kind == "implicit":
            item.implicits.append(effect)
        else:
            state.current["effects"].append(effect)
        return True

    def _parse_property(
        self,
        line: str,
        lines: list[str],
        index: int,
        item: ItemInfo,
    ) -> bool:
        text_properties = {
            ("物理伤害:", "Physical Damage:"): "physical_damage",
            ("火焰，冰霜，闪电伤害:", "Elemental Damage:"): "elemental_damage",
            ("插槽:", "Sockets:"): "sockets",
        }
        for labels, field_name in text_properties.items():
            if line.startswith(labels):
                setattr(item, field_name, line.split(":", 1)[1].strip())
                return True
        return self._parse_numeric_property(line, lines, index, item)

    def _parse_numeric_property(
        self,
        line: str,
        lines: list[str],
        index: int,
        item: ItemInfo,
    ) -> bool:
        properties = (
            (("品质:", "Quality:"), "quality", int),
            (("攻击暴击率:", "Critical Strike Chance:"), "critical_chance", float),
            (("每秒攻击次数:", "Attacks per Second:"), "attack_speed", float),
            (("护甲:", "Armour:"), "armor", int),
            (("闪避值:", "Evasion Rating:"), "evasion", int),
            (("能量护盾:", "Energy Shield:"), "energy_shield", int),
            (("格挡几率:", "Chance to Block:"), "block_chance", int),
            (("物品等级:", "Item Level:"), "item_level", int),
        )
        for labels, field_name, converter in properties:
            if line.startswith(labels):
                value = self._number_after_colon(line, converter)
                if value is not None:
                    setattr(item, field_name, value)
                return True
        if line.startswith("等级:") and index > 0 and "需求:" in lines[index - 1]:
            value = self._number_after_colon(line, int)
            if value is not None:
                item.requirements["level"] = value
            return True
        return False

    def _parse_identity(self, index: int, line: str, item: ItemInfo) -> None:
        if index == 0:
            item.category = line
        elif line.startswith(("稀 有 度:", "Rarity:")):
            item.rarity = line.split(":", 1)[1].strip()
        elif line in WEAPON_TYPES:
            item.weapon_type = line
        elif item.rarity and not item.name and not line.startswith(("-", "{")):
            item.name = line
        elif item.name and not item.base_name and not line.startswith(("-", "{")):
            item.base_name = line

    @staticmethod
    def _number_after_colon(line: str, converter):
        values = re.findall(r"\d+(?:\.\d+)?", line.split(":", 1)[1])
        return converter(values[0]) if values else None

    @staticmethod
    def _flush_affix(item: ItemInfo, state: _AffixState) -> None:
        if state.current and state.kind == "prefix":
            item.prefixes.append(state.current)
        elif state.current and state.kind == "suffix":
            item.suffixes.append(state.current)
        state.kind = None
        state.current = None
