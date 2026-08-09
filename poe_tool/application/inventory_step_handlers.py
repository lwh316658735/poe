"""背包位置与格子索引步骤处理器。"""

from __future__ import annotations

from typing import Any

from poe_tool.application.execution_control import StepOutcome


class InventoryStepHandlers:
    STEP_TYPES = {"backpack_position", "move_cell", "move_to_bag_index"}

    def __init__(self, manager: Any) -> None:
        self.manager = manager

    def execute(self, step_type: str, params: dict[str, Any]) -> StepOutcome:
        handlers = {
            "backpack_position": self._backpack_position,
            "move_cell": self._move_cell,
            "move_to_bag_index": self._move_to_bag_index,
        }
        return handlers[step_type](params)

    def _backpack_position(self, params: dict[str, Any]) -> StepOutcome:
        if not self.manager.check_poe_window_before_execution():
            return StepOutcome.STOP_TASK
        config = self._inventory_config()
        if config is None or not self._has_origin(config):
            return StepOutcome.CONTINUE
        position = int(params.get("position", params.get("grid_position", 1)))
        new_row, new_col = self._offset_position(position, config.height)
        if new_col >= config.width:
            self.manager.log_warning(
                f"   ⚠ 背包位置超出范围: 第{position}格偏移后超出背包边界"
            )
            return StepOutcome.CONTINUE
        self.manager.current_cell_row = new_row
        self.manager.current_cell_col = new_col
        target = self._screen_coordinate(config, new_row, new_col)
        if target is None:
            return StepOutcome.CONTINUE
        screen_x, screen_y = target
        self.manager.input_backend.move_to(screen_x, screen_y)
        self.manager.log_debug(
            f"   ✓ 鼠标移动到背包位置: ({screen_x}, {screen_y})，"
            f"第{new_row + 1}行第{new_col + 1}列"
        )
        return StepOutcome.CONTINUE

    def _offset_position(self, position: int, height: int) -> tuple[int, int]:
        relative_offset = position - 1
        offset_rows = relative_offset % height
        offset_cols = relative_offset // height
        new_row = self.manager.current_cell_row + offset_rows
        new_col = self.manager.current_cell_col + offset_cols
        while new_row >= height:
            new_row -= height
            new_col += 1
        return new_row, new_col

    def _move_cell(self, params: dict[str, Any]) -> StepOutcome:
        rows = int(params.get("rows", 0))
        cols = int(params.get("cols", 0))
        config = self._inventory_config() or self.manager.default_inventory_config
        old_row = self.manager.current_cell_row
        old_col = self.manager.current_cell_col
        if rows == 0 and cols == 0:
            self.manager.log_info("   → 移动单元格: 行列都为0，保持当前位置")
            return StepOutcome.CONTINUE
        new_row, new_col = self._shift_cell(
            old_row,
            old_col,
            rows,
            cols,
            config.height,
        )
        if new_col < 0 or new_col >= config.width:
            self.manager.log_info("   ✓ 列数超出背包边界，停止任务")
            return StepOutcome.STOP_TASK
        self.manager.current_cell_row = new_row
        self.manager.current_cell_col = new_col
        self.manager.log_debug(
            f"   ✓ 位置跟踪器更新: ({old_row},{old_col}) -> ({new_row},{new_col})"
        )
        return StepOutcome.CONTINUE

    @staticmethod
    def _shift_cell(
        row: int,
        col: int,
        rows: int,
        cols: int,
        max_rows: int,
    ) -> tuple[int, int]:
        new_row = row + rows
        new_col = col + cols
        if new_row >= max_rows:
            new_col += 1
            new_row = 0
        elif new_row < 0 and not (row == -1 and new_row >= 0):
            new_col -= 1
            new_row = max_rows - 1
        return new_row, new_col

    def _move_to_bag_index(self, params: dict[str, Any]) -> StepOutcome:
        del params
        if not self.manager.check_poe_window_before_execution():
            return StepOutcome.STOP_TASK
        config = self._inventory_config()
        if config is None or not self._has_origin(config):
            return StepOutcome.CONTINUE
        if self.manager.current_cell_row < 0:
            self.manager.log_warning(
                f"   ⚠ 当前位置无效: 虚拟位置"
                f"({self.manager.current_cell_row},{self.manager.current_cell_col})"
            )
            return StepOutcome.CONTINUE
        target = self._screen_coordinate(
            config,
            self.manager.current_cell_row,
            self.manager.current_cell_col,
        )
        if target is None:
            return StepOutcome.CONTINUE
        self.manager.input_backend.move_to(*target)
        self.manager.log_debug(f"   ✓ 鼠标移动到背包索引位置: {target}")
        return StepOutcome.CONTINUE

    def _inventory_config(self):
        task = getattr(self.manager, "_current_task", None)
        config = getattr(task, "inventory_config", None)
        if config is None:
            self.manager.log_warning("   ⚠ 任务未配置背包设置")
        return config

    def _has_origin(self, config: Any) -> bool:
        if config.first_slot_x != -1 and config.first_slot_y != -1:
            return True
        self.manager.log_warning("   ⚠ 背包第一格坐标未设置，请在任务编辑中配置")
        return False

    def _screen_coordinate(
        self,
        config: Any,
        row: int,
        col: int,
    ) -> tuple[int, int] | None:
        poe_x = config.first_slot_x + col * config.cell_size
        poe_y = config.first_slot_y + row * config.cell_size
        screen_x, screen_y = self.manager.window_manager.poe_to_screen_coordinates(
            poe_x,
            poe_y,
        )
        if screen_x is None or screen_y is None:
            self.manager.log_warning(
                f"   ⚠ POE坐标({poe_x}, {poe_y})转换失败，请确保POE窗口已打开"
            )
            return None
        return screen_x, screen_y
