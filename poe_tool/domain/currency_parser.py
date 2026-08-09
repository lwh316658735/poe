# -*- coding: utf-8 -*-
"""可堆叠通货文本解析。"""

from poe_tool.domain.parser_component import ParserComponent


class CurrencyParser(ParserComponent):
    def parse_currency_data(self, clipboard_data):
        info = {
            "category": None,
            "rarity": None,
            "name": None,
            "stack_count": None,
            "max_stack": None,
            "description": None,
        }
        try:
            for index, raw_line in enumerate(clipboard_data.strip().splitlines()):
                line = raw_line.strip()
                if line and line != "--------":
                    self._consume_line(index, line, info)
            self._log_result(info)
            return info
        except (TypeError, ValueError, IndexError) as exc:
            if self.log_enabled:
                print(f"[通货解析] 解析失败: {exc}")
            return None

    @staticmethod
    def _consume_line(index, line, info):
        if index == 0:
            info["category"] = line
        elif "稀 有 度:" in line:
            info["rarity"] = line.split(":", 1)[1].strip()
        elif line in {"通货", "普通", "魔法", "稀有", "传奇"}:
            info["rarity"] = line
        elif "堆叠数量:" in line:
            CurrencyParser._parse_stack(line, info)
        elif info["rarity"] and not info["name"] and not CurrencyParser._is_hint(line):
            info["name"] = line
        elif info["name"] and not info["description"] and not CurrencyParser._is_hint(line):
            info["description"] = line

    @staticmethod
    def _parse_stack(line, info):
        current, maximum = line.split(":", 1)[1].strip().split("/", 1)
        info["stack_count"] = int(current.strip().replace(",", ""))
        info["max_stack"] = int(maximum.strip().replace(",", ""))

    @staticmethod
    def _is_hint(line):
        return "Shift" in line or "右键" in line

    def _log_result(self, info):
        if not self.log_enabled:
            return
        print(f"[通货解析] 通货名称: {info['name']}")
        print(f"[通货解析] 堆叠数量: {info['stack_count']}/{info['max_stack']}")
        print(f"[通货解析] 描述: {info['description']}")
