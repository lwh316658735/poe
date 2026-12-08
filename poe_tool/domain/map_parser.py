# -*- coding: utf-8 -*-
"""地图文本解析。"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from poe_tool.domain.models import ItemInfo, create_item_info
from poe_tool.domain.parser_component import ParserComponent


_MAP_DROP_BONUSES = {
    "more_maps": ("更多地图", "More Maps"),
    "more_scarabs": ("更多圣甲虫", "More Scarabs"),
    "more_currency": ("更多通货", "More Currency"),
    "more_threads": ("更多丝线", "More Threads"),
}
MAP_BONUS_FIELDS: dict[str, str] = {
    label: field_name
    for field_name, labels in {
        **_MAP_DROP_BONUSES,
        "item_quantity": ("物品数量", "Item Quantity"),
        "item_rarity": ("物品稀有度", "Item Rarity"),
    }.items()
    for label in labels
}
_MAP_PROPERTY_FIELDS = {
    **MAP_BONUS_FIELDS,
    "地图阶级": "tier",
    "Map Tier": "tier",
    "怪物群大小": "pack_size",
    "Monster Pack Size": "pack_size",
    "品质": "quality",
    "Quality": "quality",
}


@dataclass
class _MapAffixState:
    kind: str | None = None
    current: dict[str, Any] | None = None


class MapParser(ParserComponent):
    def parse_map_data(self, clipboard_data):
        if not clipboard_data:
            return None
        item = create_item_info(category="地图")
        state = _MapAffixState()
        try:
            for raw_line in clipboard_data.strip().splitlines():
                line = raw_line.strip()
                if line:
                    self._consume_line(line, item, state)
            self._flush_affix(item, state)
            return item.__dict__
        except (TypeError, ValueError, IndexError) as exc:
            if self.log_enabled:
                print(f"[地图解析] 解析失败: {exc}")
            return None

    def _consume_line(
        self,
        line: str,
        item: ItemInfo,
        state: _MapAffixState,
    ) -> None:
        if line == "--------":
            self._flush_affix(item, state)
        elif self._parse_affix_marker(line, item, state):
            return
        elif state.current and not line.startswith(("{", "（")):
            state.current["effects"].append(line)
        else:
            self._parse_property(line, item)

    def _parse_affix_marker(
        self,
        line: str,
        item: ItemInfo,
        state: _MapAffixState,
    ) -> bool:
        kind = None
        if line.startswith(("{ 前缀属性", "{ Prefix")):
            kind = "prefix"
        elif line.startswith(("{ 后缀属性", "{ Suffix")):
            kind = "suffix"
        if kind is None:
            return False
        self._flush_affix(item, state)
        name_match = re.search(r'"([^"]+)"', line)
        tier_match = re.search(r"等阶：([^\)]+)", line)
        state.kind = kind
        state.current = {
            "name": name_match.group(1) if name_match else kind,
            "effects": [],
        }
        if tier_match:
            state.current["tier"] = tier_match.group(1)
        return True

    def _parse_property(self, line: str, item: ItemInfo) -> bool:
        if line.startswith(("稀 有 度:", "Rarity:")):
            item.rarity = line.split(":", 1)[1].strip()
            return True
        if line in {"未鉴定", "Unidentified"}:
            item.identified = False
            return True
        label, separator, raw_value = line.replace("：", ":", 1).partition(":")
        field_name = _MAP_PROPERTY_FIELDS.get(label)
        if not separator or field_name is None:
            return False
        number = re.search(r"\d+", raw_value)
        if number:
            value = int(number.group())
            setattr(item, field_name, value)
            self._log_bonus(field_name, value)
        return True

    def _log_bonus(self, field_name: str, value: int) -> None:
        if self.log_enabled and field_name in _MAP_DROP_BONUSES:
            label = _MAP_DROP_BONUSES[field_name][0]
            print(f"[地图解析] {label}: {value}%")

    @staticmethod
    def _flush_affix(item: ItemInfo, state: _MapAffixState) -> None:
        if state.current and state.kind == "prefix":
            item.prefixes.append(state.current)
        elif state.current and state.kind == "suffix":
            item.suffixes.append(state.current)
        state.kind = None
        state.current = None
