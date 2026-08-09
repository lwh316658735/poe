"""物品检测步骤处理器。"""

from __future__ import annotations

from typing import Any

from poe_tool.application.execution_control import StepOutcome


class DetectionStepHandler:
    STEP_TYPES = {"item_detection"}

    def __init__(self, manager: Any) -> None:
        self.manager = manager

    def execute(
        self,
        step_type: str,
        params: dict[str, Any],
        in_loop: bool,
    ) -> StepOutcome:
        del step_type, params
        self.manager.log_info("   → 开始物品检测...")
        try:
            clipboard_data = self._copy_item_data()
        except Exception as exc:
            self.manager.log_warning(f"   ⚠ 物品检测异常: {exc}，跳过当前循环")
            return self._skip_outcome(in_loop)
        if clipboard_data and clipboard_data.strip():
            self.manager.log_info("   ✓ 检测到物品，继续执行后续步骤")
            return StepOutcome.CONTINUE
        self.manager.log_info("   ⏭ 未检测到物品，跳过当前循环")
        return self._skip_outcome(in_loop)

    def _copy_item_data(self) -> str:
        self.manager.clipboard_backend.copy("")
        self.manager.input_backend.key_down("ctrl")
        self.manager.input_backend.key_down("alt")
        try:
            self.manager.input_backend.press("c")
        finally:
            self.manager.input_backend.key_up("alt")
            self.manager.input_backend.key_up("ctrl")
        self.manager.wait_interruptibly(0.05)
        return self.manager.clipboard_backend.paste()

    @staticmethod
    def _skip_outcome(in_loop: bool) -> StepOutcome:
        if in_loop:
            return StepOutcome.NEXT_LOOP
        return StepOutcome.NEXT_TASK_CYCLE
