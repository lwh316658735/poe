"""按步骤类型路由到职责单一的处理器。"""

from __future__ import annotations

from typing import Any

from poe_tool.application.basic_step_handlers import BasicStepHandlers
from poe_tool.application.detection_step_handler import DetectionStepHandler
from poe_tool.application.execution_control import StepOutcome
from poe_tool.application.inventory_step_handlers import InventoryStepHandlers
from poe_tool.application.reforge_step_handler import ReforgeStepHandler


class StepHandlerRegistry:
    def __init__(self, manager: Any) -> None:
        self.manager = manager
        handlers = [
            BasicStepHandlers(manager),
            DetectionStepHandler(manager),
            InventoryStepHandlers(manager),
            ReforgeStepHandler(manager),
        ]
        self._handlers = {
            step_type: handler
            for handler in handlers
            for step_type in handler.STEP_TYPES
        }

    def execute(
        self,
        step_type: str,
        params: dict[str, Any],
        in_loop: bool,
    ) -> StepOutcome:
        if step_type == "reference_task":
            stopped = self.manager.execute_reference_task(params)
            return StepOutcome.STOP_TASK if stopped else StepOutcome.CONTINUE
        handler = self._handlers.get(step_type)
        if handler is None:
            self.manager.log_warning(f"   ⚠ 未知步骤类型: {step_type}")
            return StepOutcome.STOP_TASK
        if step_type in {"reforge_item", "item_detection"}:
            return handler.execute(step_type, params, in_loop)
        return handler.execute(step_type, params)
