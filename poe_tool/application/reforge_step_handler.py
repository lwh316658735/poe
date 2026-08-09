"""物品洗练步骤处理器。"""

from __future__ import annotations

from typing import Any

from poe_tool.application.execution_control import StepOutcome


class ReforgeStepHandler:
    STEP_TYPES = {"reforge_item"}

    def __init__(self, manager: Any) -> None:
        self.manager = manager

    def execute(
        self,
        step_type: str,
        params: dict[str, Any],
        in_loop: bool,
    ) -> StepOutcome:
        del step_type
        if not self.manager.check_poe_window_before_execution():
            return StepOutcome.STOP_TASK
        clipboard_data = self._copy_item_data()
        if not clipboard_data:
            self.manager.log_warning("   ⚠ 剪切板为空，未获取到物品信息")
            return StepOutcome.CONTINUE
        item_info = self._parse_item(clipboard_data, params)
        return self._evaluate_result(item_info, params, in_loop)

    def _copy_item_data(self) -> str:
        self.manager.clipboard_backend.copy("")
        self.manager.wait_interruptibly(0.05)
        self.manager.log_info("   → 开始洗练物品流程...")
        self.manager.input_backend.key_down("ctrl")
        self.manager.input_backend.key_down("alt")
        try:
            self.manager.input_backend.press("c")
        finally:
            self.manager.input_backend.key_up("alt")
            self.manager.input_backend.key_up("ctrl")
        self.manager.wait_interruptibly(0.05)
        return self.manager.clipboard_backend.paste()

    def _parse_item(
        self,
        clipboard_data: str,
        params: dict[str, Any],
    ) -> dict[str, Any] | None:
        include_affixes = params.get("include_affixes", [])
        if isinstance(include_affixes, dict) and "condition_groups" in include_affixes:
            self.manager.log_info("   → 使用多条件组模式")
            item_info = self.manager.data_parser.parse_item_data(clipboard_data)
            if item_info:
                item_info["comparison_result"] = (
                    self.manager.data_parser.compare_with_multi_condition_criteria(
                        item_info,
                        include_affixes,
                    )
                )
            return item_info
        criteria = {
            "include_affixes": include_affixes,
            "exclude_affixes": params.get("exclude_affixes", []),
            "exclude_logic": params.get("exclude_logic", "or"),
            "total_affix_count": params.get("total_affix_count", 0),
        }
        return self.manager.data_parser.parse_item_data(clipboard_data, criteria)

    def _evaluate_result(
        self,
        item_info: dict[str, Any] | None,
        params: dict[str, Any],
        in_loop: bool,
    ) -> StepOutcome:
        if not item_info or "comparison_result" not in item_info:
            self.manager.log_warning("   ⚠ 未获得有效的物品解析结果")
            return StepOutcome.CONTINUE
        result = item_info["comparison_result"]
        if not result.get("overall_match", False):
            self._log_mismatch(result)
            return StepOutcome.CONTINUE
        self._log_match(result)
        if not params.get("stop_on_match", True):
            self.manager.log_info("   → 符合条件，但设置为继续执行")
            return StepOutcome.CONTINUE
        if in_loop:
            self.manager.log_info("   → 符合条件，停止当前循环")
            return StepOutcome.BREAK_LOOP
        self.manager.log_info("   → 符合条件，停止任务")
        return StepOutcome.STOP_TASK

    def _log_match(self, result: dict[str, Any]) -> None:
        if "group_results" in result:
            matched_groups = [
                group["group_name"]
                for group in result["group_results"]
                if group["match"]
            ]
            self.manager.log_info(
                f"   ✓ 地图符合洗练条件！匹配条件组: {', '.join(matched_groups)}"
            )
            return
        include_count = len(result.get("include_results", []))
        exclude_count = len(result.get("exclude_results", []))
        self.manager.log_info(
            f"   ✓ 地图符合洗练条件！(包含:{include_count}个 排除:{exclude_count}个)"
        )

    def _log_mismatch(self, result: dict[str, Any]) -> None:
        if "group_results" in result:
            statuses = [
                f"{group['group_name']}:{'✓' if group['match'] else '✗'}"
                for group in result["group_results"]
            ]
            self.manager.log_info(f"   → 地图不符合条件 ({' | '.join(statuses)})")
            return
        include_met = result.get("meet_include_criteria", True)
        exclude_met = result.get("meet_exclude_criteria", True)
        self.manager.log_info(
            "   → 地图不符合条件 "
            f"(包含条件:{'✓' if include_met else '✗'} "
            f"排除条件:{'✓' if exclude_met else '✗'})"
        )
