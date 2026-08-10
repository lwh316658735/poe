"""不依赖 tkinter 的任务步骤列表规则。"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Iterable

from poe_tool.domain.models import ExecutionStep


StepLike = ExecutionStep | dict[str, Any]
BLOCK_END_BY_START = {
    "loop_start": "loop_end",
    "item_detection": "item_detection_end",
}
BLOCK_START_BY_END = {end: start for start, end in BLOCK_END_BY_START.items()}
ATOMIC_BLOCK_START_TYPES = {"item_detection"}


def _normalized_indexes(step_count: int, positions: Iterable[int]) -> list[int]:
    return sorted({
        position
        for position in positions
        if isinstance(position, int) and 0 <= position < step_count
    })


def _move_indexes(
    steps: list[StepLike],
    indexes: list[int],
    insertion_index: int,
) -> tuple[list[StepLike], list[int]] | None:
    insertion_index = max(0, min(insertion_index, len(steps)))
    selected = set(indexes)
    if insertion_index > 0 and {
        insertion_index - 1, insertion_index
    }.issubset(selected):
        return None
    moving = [steps[index] for index in indexes]
    remaining = [
        step for index, step in enumerate(steps) if index not in selected
    ]
    insert_at = insertion_index - sum(
        index < insertion_index for index in indexes
    )
    reordered = remaining[:insert_at] + moving + remaining[insert_at:]
    if [id(step) for step in reordered] == [id(step) for step in steps]:
        return None
    return reordered, list(range(insert_at, insert_at + len(moving)))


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

    def block_levels(self) -> dict[int, int]:
        levels: dict[int, int] = {}
        expected_ends: list[str] = []
        for index, step in enumerate(self.steps):
            step_type = self.info(step)["type"]
            if step_type in BLOCK_END_BY_START:
                levels[index] = len(expected_ends)
                expected_ends.append(BLOCK_END_BY_START[step_type])
            elif step_type in BLOCK_START_BY_END:
                if expected_ends and expected_ends[-1] == step_type:
                    expected_ends.pop()
                levels[index] = len(expected_ends)
            else:
                levels[index] = len(expected_ends)
        return levels

    def loop_levels(self) -> dict[int, int]:
        """兼容旧调用方，返回所有可嵌套步骤块的层级。"""
        return self.block_levels()

    def visible_steps(self) -> dict[int, bool]:
        hidden: set[int] = set()
        for start, collapsed in self.collapsed_states.items():
            if not collapsed or start >= len(self.steps):
                continue
            end = self.find_matching_end(start)
            if end >= 0:
                hidden.update(range(start + 1, end + 1))
        return {index: index not in hidden for index in range(len(self.steps))}

    def find_matching_end(self, start_index: int) -> int:
        if not 0 <= start_index < len(self.steps):
            return -1
        start_type = self.info(self.steps[start_index])["type"]
        expected_end = BLOCK_END_BY_START.get(start_type)
        if expected_end is None:
            return -1
        expected_ends = [expected_end]
        for index in range(start_index + 1, len(self.steps)):
            step_type = self.info(self.steps[index])["type"]
            nested_end = BLOCK_END_BY_START.get(step_type)
            if nested_end is not None:
                expected_ends.append(nested_end)
                continue
            if step_type not in BLOCK_START_BY_END:
                continue
            if step_type != expected_ends[-1]:
                return -1
            expected_ends.pop()
            if not expected_ends:
                return index
        return -1

    def find_matching_start(self, end_index: int) -> int:
        if not 0 <= end_index < len(self.steps):
            return -1
        end_type = self.info(self.steps[end_index])["type"]
        expected_start = BLOCK_START_BY_END.get(end_type)
        if expected_start is None:
            return -1
        expected_starts = [expected_start]
        for index in range(end_index - 1, -1, -1):
            step_type = self.info(self.steps[index])["type"]
            nested_start = BLOCK_START_BY_END.get(step_type)
            if nested_start is not None:
                expected_starts.append(nested_start)
                continue
            if step_type not in BLOCK_END_BY_START:
                continue
            if step_type != expected_starts[-1]:
                return -1
            expected_starts.pop()
            if not expected_starts:
                return index
        return -1

    def find_loop_end(self, loop_start_index: int) -> int:
        if not 0 <= loop_start_index < len(self.steps):
            return -1
        if self.info(self.steps[loop_start_index])["type"] != "loop_start":
            return -1
        return self.find_matching_end(loop_start_index)

    def find_loop_start(self, loop_end_index: int) -> int:
        if not 0 <= loop_end_index < len(self.steps):
            return -1
        if self.info(self.steps[loop_end_index])["type"] != "loop_end":
            return -1
        return self.find_matching_start(loop_end_index)

    def insert(self, position: int, new_steps: list[StepLike]) -> int:
        position = max(0, min(position, len(self.steps)))
        self.shift_collapsed_for_insert(position, len(new_steps))
        self.steps[position:position] = new_steps
        self.renumber()
        return position

    def delete(self, position: int) -> list[StepLike]:
        return self.delete_selection([position])

    def delete_selection(self, positions: Iterable[int]) -> list[StepLike]:
        """按既有边界删除规则一次删除多个选择。"""
        indexes: set[int] = set()
        for position in self.normalized_indexes(positions):
            start, end = self.step_range(position)
            step_type = self.info(self.steps[position])["type"]
            if step_type in {"item_detection", "item_detection_end"} and start != end:
                indexes.update(range(start, end + 1))
                continue
            paired = self._paired_boundary_index(position)
            indexes.update({position, paired} if paired >= 0 else {position})

        ordered_indexes = sorted(indexes)
        removed = [self.steps[index] for index in ordered_indexes]
        for index in reversed(ordered_indexes):
            self.steps.pop(index)
        self._rebuild_collapsed_after_delete(indexes)
        self.renumber()
        return removed

    def copy(self, position: int) -> StepLike | None:
        if not 0 <= position < len(self.steps):
            return None
        return copy.deepcopy(self.steps[position])

    def copy_group(self, position: int) -> list[StepLike]:
        return self.copy_selection([position])

    def copy_selection(self, positions: Iterable[int]) -> list[StepLike]:
        """复制选择；结构边界会自动扩展为完整块。"""
        indexes = self.structural_selection_indexes(positions)
        return copy.deepcopy([self.steps[index] for index in indexes])

    def paste(self, position: int, step: StepLike) -> int:
        return self.insert(position, [copy.deepcopy(step)])

    def paste_group(self, position: int, steps: list[StepLike]) -> int:
        return self.insert(position, copy.deepcopy(steps))

    def move_group(self, position: int, target: int) -> int:
        if not 0 <= position < len(self.steps) or not 0 <= target < len(self.steps):
            return position
        indexes = self.structural_selection_indexes([position])
        if not indexes:
            return position
        insertion_index = target if target < indexes[0] else target + 1
        moved_indexes = self.move_selection(indexes, insertion_index)
        return moved_indexes[0] if moved_indexes else indexes[0]

    def move_selection(
        self,
        positions: Iterable[int],
        insertion_index: int,
    ) -> list[int]:
        """将选择移动到插入边界，返回移动后的连续索引。"""
        indexes = self.structural_selection_indexes(positions)
        if not indexes:
            return []
        move_result = _move_indexes(self.steps, indexes, insertion_index)
        if move_result is None:
            return []
        collapsed_steps = self._collapsed_step_ids()
        reordered, moved_indexes = move_result
        self.steps[:] = reordered
        self.renumber()
        self._restore_collapsed_steps(collapsed_steps)
        return moved_indexes

    def normalized_indexes(self, positions: Iterable[int]) -> list[int]:
        """返回有效、去重且按列表顺序排列的索引。"""
        return _normalized_indexes(len(self.steps), positions)

    def structural_selection_indexes(self, positions: Iterable[int]) -> list[int]:
        """展开选择中的完整循环块或物品检测块。"""
        indexes: set[int] = set()
        for position in self.normalized_indexes(positions):
            step_type = self.info(self.steps[position])["type"]
            if step_type not in BLOCK_END_BY_START and step_type not in BLOCK_START_BY_END:
                indexes.add(position)
                continue
            paired = self._paired_boundary_index(position)
            if paired >= 0:
                indexes.update(range(min(position, paired), max(position, paired) + 1))
        return sorted(indexes)

    def toggle_enabled(self, position: int) -> tuple[bool, list[int]]:
        if not 0 <= position < len(self.steps):
            raise IndexError(position)
        current = bool(self.info(self.steps[position])["enabled"])
        paired = self._paired_boundary_index(position)
        indexes = [position] if paired < 0 else sorted({position, paired})
        for index in indexes:
            self.update(self.steps[index], enabled=not current)
        return not current, indexes

    def renumber(self) -> None:
        for index, step in enumerate(self.steps, start=1):
            self.update(step, step_num=index)

    def step_range(self, position: int) -> tuple[int, int]:
        if not 0 <= position < len(self.steps):
            return position, position
        step_type = self.info(self.steps[position])["type"]
        if step_type not in ATOMIC_BLOCK_START_TYPES and step_type not in {
            BLOCK_END_BY_START[start] for start in ATOMIC_BLOCK_START_TYPES
        }:
            return position, position
        paired = self._paired_boundary_index(position)
        if paired < 0:
            return position, position
        return min(position, paired), max(position, paired)

    def _paired_boundary_index(self, position: int) -> int:
        step_type = self.info(self.steps[position])["type"]
        if step_type in BLOCK_END_BY_START:
            return self.find_matching_end(position)
        if step_type in BLOCK_START_BY_END:
            return self.find_matching_start(position)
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

    def _collapsed_step_ids(self) -> set[int]:
        return {
            id(self.steps[index])
            for index, collapsed in self.collapsed_states.items()
            if collapsed and 0 <= index < len(self.steps)
        }

    def _restore_collapsed_steps(self, collapsed_steps: set[int]) -> None:
        self.collapsed_states = {
            index: True
            for index, step in enumerate(self.steps)
            if id(step) in collapsed_steps
        }
