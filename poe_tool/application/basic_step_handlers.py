"""鼠标、按键、延迟等基础步骤处理器。"""

from __future__ import annotations

from typing import Any

from poe_tool.application.execution_control import StepOutcome


class BasicStepHandlers:
    STEP_TYPES = {"mouse_move", "delay", "click", "keyboard", "place_item"}

    def __init__(self, manager: Any) -> None:
        self.manager = manager

    def execute(self, step_type: str, params: dict[str, Any]) -> StepOutcome:
        handlers = {
            "mouse_move": self._mouse_move,
            "delay": self._delay,
            "click": self._click,
            "keyboard": self._keyboard,
            "place_item": self._place_item,
        }
        return handlers[step_type](params)

    def _mouse_move(self, params: dict[str, Any]) -> StepOutcome:
        if not self.manager.check_poe_window_before_execution(False):
            return StepOutcome.STOP_TASK
        if params.get("type") == "coordinate":
            self._move_to_poe_coordinate(params["x"], params["y"])
            return StepOutcome.CONTINUE
        item_name = params.get("item_name", "")
        coordinate = self.manager.item_coordinates.get(item_name)
        if coordinate is None:
            self.manager.log_warning(f"   ⚠ 警告：物品 {item_name} 坐标未设置")
            return StepOutcome.CONTINUE
        if not self._move_to_poe_coordinate(*coordinate, item_name=item_name):
            return StepOutcome.CONTINUE
        if params.get("check_quantity"):
            return self._check_item_quantity(item_name)
        return StepOutcome.CONTINUE

    def _move_to_poe_coordinate(
        self,
        poe_x: int,
        poe_y: int,
        item_name: str | None = None,
    ) -> bool:
        screen_x, screen_y = self.manager.window_manager.poe_to_screen_coordinates(
            poe_x,
            poe_y,
        )
        if screen_x is None or screen_y is None:
            label = f"物品 {item_name} " if item_name else ""
            self.manager.log_warning(
                f"   ⚠ 警告：{label}POE坐标 ({poe_x}, {poe_y}) 无效或POE窗口未找到"
            )
            return False
        self.manager.input_backend.move_to(screen_x, screen_y)
        label = f"物品 {item_name} " if item_name else ""
        self.manager.log_debug(
            f"   ✓ 鼠标移动到{label}POE坐标 ({poe_x}, {poe_y}) -> "
            f"屏幕坐标 ({screen_x}, {screen_y})"
        )
        return True

    def _check_item_quantity(self, item_name: str) -> StepOutcome:
        self.manager.log_debug("   → 开始检测物品数量")
        quantity_result = self.manager.check_item_quantity_with_subitems(item_name)
        if quantity_result is None:
            self.manager.log_error("   ✗ 所有位置都没有检测到物品数量，停止任务")
            return StepOutcome.STOP_TASK
        found_item, quantity = quantity_result
        if found_item == item_name:
            self.manager.log_info(f"   ✓ 检测到物品数量: {quantity}")
        else:
            self.manager.log_info(f"   ✓ 在子项 {found_item} 检测到物品数量: {quantity}")
        return StepOutcome.CONTINUE

    def _delay(self, params: dict[str, Any]) -> StepOutcome:
        delay_ms = params["delay_ms"]
        self.manager.wait_interruptibly(delay_ms / 1000.0)
        self.manager.log_debug(f"   ✓ 延迟 {delay_ms} 毫秒")
        return StepOutcome.CONTINUE

    def _click(self, params: dict[str, Any]) -> StepOutcome:
        if not self.manager.check_poe_window_before_execution():
            return StepOutcome.STOP_TASK
        click_type = params["click_type"]
        if click_type == "右键点击":
            self.manager.input_backend.click(button="right")
            self.manager.log_debug("   ✓ 执行右键点击")
        elif params.get("check_item_picked"):
            self._click_until_item_picked()
        else:
            self.manager.input_backend.click()
            self.manager.log_debug("   ✓ 执行左键点击")
        return StepOutcome.CONTINUE

    def _click_until_item_picked(self) -> None:
        self.manager.log_debug("   → 执行左键点击（检查物品拾取）")
        for retry in range(5):
            self.manager.clipboard_backend.copy("")
            self.manager.input_backend.click()
            self.manager.wait_interruptibly(0.03)
            self.manager.input_backend.hotkey("ctrl", "c")
            self.manager.wait_interruptibly(0.05)
            content = self.manager.clipboard_backend.paste()
            if content and content.strip():
                preview = content[:100] + "..." if len(content) > 100 else content
                self.manager.log_debug(f"   ✓ 物品已被拾取（第{retry + 1}次尝试）")
                self.manager.log_info(
                    f"   → 检测到物品信息：{preview.replace(chr(10), ' ')}"
                )
                return
            self.manager.log_debug(f"   → 物品未被拾取，重试（{retry + 1}/5）")
        self.manager.log_warning("   ⚠ 物品拾取失败，已尝试5次，剪贴板仍为空")

    def _keyboard(self, params: dict[str, Any]) -> StepOutcome:
        action = params["action"]
        key = params["key"]
        if action == "press":
            self.manager.input_backend.press(key)
            self.manager.log_debug(f"   ✓ 按键 {key.upper()}")
            return StepOutcome.CONTINUE
        normalized_key = self.manager.normalize_key_name(key)
        if action == "keydown":
            self.manager.input_backend.key_down(normalized_key)
            self.manager.pressed_keys.add(normalized_key.lower())
            self.manager.log_debug(f"   ✓ 按下 {normalized_key.upper()}")
        elif action == "keyup":
            self.manager.input_backend.key_up(normalized_key)
            self.manager.pressed_keys.discard(normalized_key.lower())
            self.manager.log_debug(f"   ✓ 松开 {normalized_key.upper()}")
        return StepOutcome.CONTINUE

    def _place_item(self, params: dict[str, Any]) -> StepOutcome:
        del params
        if not self.manager.check_poe_window_before_execution():
            return StepOutcome.STOP_TASK
        self.manager.log_info("   → 执行放置物品操作...")
        self.manager.input_backend.key_down("ctrl")
        self.manager.input_backend.key_down("shift")
        self.manager.pressed_keys.update({"ctrl", "shift"})
        try:
            self.manager.input_backend.click()
        finally:
            self.manager.input_backend.key_up("shift")
            self.manager.input_backend.key_up("ctrl")
            self.manager.pressed_keys.difference_update({"ctrl", "shift"})
        self.manager.log_debug("   ✓ 放置物品并松开 Ctrl+Shift")
        return StepOutcome.CONTINUE
