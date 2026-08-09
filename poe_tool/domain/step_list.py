"""不依赖 tkinter 的任务步骤列表规则。"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

from poe_tool.domain.models import ExecutionStep


StepLike = ExecutionStep | dict[str, Any]


@dataclass(slots=True)
class StepListModel:
    steps: list[StepLike] = field(default_factory=list)
    collapsed_states: dict[int, bool] = field(default_factory=dict)

    def replace(self, steps: list[StepLike]) -> None:
        self.steps = list(steps)
        self.collapsed_states.clear()
        self.renumber()

    @staticmethod
    def info(step: StepLike) -> dict[str, Any]:
        if isinstance(step, ExecutionStep):
            return {
                "step": step.step,
                "type": step.type,
                "params": step.params,
                "description": step.description,
                "enabled": step.enabled,
            }
        return {
            "step": step.get("step", 0),
            "type": step.get("type", ""),
            "params": step.get("params", {}),
            "description": step.get("description", ""),
            "enabled": step.get("enabled", True),
        }

    @staticmethod
    def update(
        step: StepLike,
        *,
        step_num: int | None = None,
        step_type: str | None = None,
        params: dict[str, Any] | None = None,
        description: str | None = None,
        enabled: bool | None = None,
    ) -> None:
        values = {
            "step": step_num,
            "type": step_type,
            "params": params,
            "description": description,
            "enabled": enabled,
        }
        for name, value in values.items():
            if value is None:
                continue
            if isinstance(step, ExecutionStep):
                setattr(step, name, value)
            else:
                step[name] = value

    def loop_levels(self) -> dict[int, int]:
        levels: dict[int, int] = {}
        current_level = 0
        for index, step in enumerate(self.steps):
            step_type = self.info(step)["type"]
            if step_type == "loop_start":
                levels[index] = current_level
                current_level += 1
            elif step_type == "loop_end":
                current_level = max(0, current_level - 1)
                levels[index] = current_level
            else:
                levels[index] = current_level
        return levels

    def visible_steps(self) -> dict[int, bool]:
        hidden: set[int] = set()
        for start, collapsed in self.collapsed_states.items():
            if not collapsed or start >= len(self.steps):
                continue
            end = self.find_loop_end(start)
            if end >= 0:
                hidden.update(range(start + 1, end + 1))
        return {index: index not in hidden for index in range(len(self.steps))}

    def find_loop_end(self, loop_start_index: int) -> int:
        nested_level = 0
        for index in range(loop_start_index + 1, len(self.steps)):
            step_type = self.info(self.steps[index])["type"]
            if step_type == "loop_start":
                nested_level += 1
            elif step_type == "loop_end":
                if nested_level == 0:
                    return index
                nested_level -= 1
        return -1

    def find_loop_start(self, loop_end_index: int) -> int:
        nested_level = 0
        for index in range(loop_end_index - 1, -1, -1):
            step_type = self.info(self.steps[index])["type"]
            if step_type == "loop_end":
                nested_level += 1
            elif step_type == "loop_start":
                if nested_level == 0:
                    return index
                nested_level -= 1
        return -1

    def insert(self, position: int, new_steps: list[StepLike]) -> int:
        position = max(0, min(position, len(self.steps)))
        self.shift_collapsed_for_insert(position, len(new_steps))
        self.steps[position:position] = new_steps
        self.renumber()
        return position

    def delete(self, position: int) -> list[StepLike]:
        if not 0 <= position < len(self.steps):
            return []
        paired = self._paired_loop_index(position)
        indexes = sorted({position, paired} if paired >= 0 else {position}, reverse=True)
        removed = [self.steps[index] for index in reversed(indexes)]
        for index in indexes:
            self.steps.pop(index)
        self._rebuild_collapsed_after_delete(set(indexes))
        self.renumber()
        return removed

    def copy(self, position: int) -> StepLike | None:
        if not 0 <= position < len(self.steps):
            return None
        return copy.deepcopy(self.steps[position])

    def paste(self, position: int, step: StepLike) -> int:
        return self.insert(position, [copy.deepcopy(step)])

    def toggle_enabled(self, position: int) -> tuple[bool, list[int]]:
        if not 0 <= position < len(self.steps):
            raise IndexError(position)
        current = bool(self.info(self.steps[position])["enabled"])
        paired = self._paired_loop_index(position)
        indexes = [position] if paired < 0 else sorted({position, paired})
        for index in indexes:
            self.update(self.steps[index], enabled=not current)
        return not current, indexes

    def renumber(self) -> None:
        for index, step in enumerate(self.steps, start=1):
            self.update(step, step_num=index)

    def _paired_loop_index(self, position: int) -> int:
        step_type = self.info(self.steps[position])["type"]
        if step_type == "loop_start":
            return self.find_loop_end(position)
        if step_type == "loop_end":
            return self.find_loop_start(position)
        return -1

    def shift_collapsed_for_insert(self, position: int, count: int) -> None:
        self.collapsed_states = {
            index + count if index >= position else index: collapsed
            for index, collapsed in self.collapsed_states.items()
        }

    def _rebuild_collapsed_after_delete(self, deleted: set[int]) -> None:
        rebuilt: dict[int, bool] = {}
        for index, collapsed in self.collapsed_states.items():
            if index in deleted:
                continue
            shift = sum(1 for deleted_index in deleted if deleted_index < index)
            rebuilt[index - shift] = collapsed
        self.collapsed_states = rebuilt
