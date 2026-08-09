"""循环感知的步骤序列执行器。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Protocol

from poe_tool.application.execution_control import StepOutcome
from poe_tool.domain.models import (
    ITEM_DETECTION_BLOCK_VERSION,
    ITEM_DETECTION_BLOCK_VERSION_KEY,
)
from poe_tool.domain.step_list import StepLike, StepListModel


BLOCK_END_STEP_TYPES = {"loop_end", "item_detection_end"}


class RunningTask(Protocol):
    is_running: bool


@dataclass(slots=True)
class LoopFrame:
    start_index: int
    end_index: int
    current_count: int
    max_count: int
    interval: float

    @property
    def is_infinite(self) -> bool:
        return self.max_count == 0

    @property
    def has_next(self) -> bool:
        return self.is_infinite or self.current_count < self.max_count


class StepSequenceExecutor:
    def __init__(
        self,
        *,
        log_info: Callable[[str], None],
        log_debug: Callable[[str], None],
        log_warning: Callable[[str], None],
        wait: Callable[[float], None],
    ) -> None:
        self.log_info = log_info
        self.log_debug = log_debug
        self.log_warning = log_warning
        self.wait = wait

    def execute(
        self,
        steps: list[StepLike],
        task: RunningTask,
        handler: Callable[[str, dict[str, Any], bool], StepOutcome],
    ) -> StepOutcome:
        step_model = StepListModel(steps)
        loop_stack: list[LoopFrame] = []
        step_index = 0
        total_steps = len(steps)
        while step_index < total_steps and task.is_running:
            info = StepListModel.info(steps[step_index])
            step_index, terminal = self._execute_current_step(
                step_model,
                step_index,
                info,
                loop_stack,
                task,
                handler,
            )
            if terminal is not None:
                return terminal
        return StepOutcome.CONTINUE

    def _execute_current_step(
        self,
        step_model: StepListModel,
        index: int,
        info: dict[str, Any],
        stack: list[LoopFrame],
        task: RunningTask,
        handler: Callable[[str, dict[str, Any], bool], StepOutcome],
    ) -> tuple[int, StepOutcome | None]:
        if not info["enabled"]:
            if info["type"] == "item_detection":
                return self._skip_disabled_detection(step_model, index, info, task)
            self._log_disabled(info, len(step_model.steps))
            return index + 1, None
        self.log_info(
            f"【步骤{info['step']}/{len(step_model.steps)}】{info['description']}"
        )
        step_type = info["type"]
        if step_type == "loop_start":
            return self._start_loop(step_model, index, info, stack), None
        if step_type == "loop_end":
            return self._finish_loop(index, stack), None
        if step_type == "item_detection":
            return self._execute_detection_block(
                step_model, index, info, stack, task, handler
            )
        if step_type == "item_detection_end":
            if step_model.find_matching_start(index) < 0:
                self.log_warning("   ⚠ 找到物品检测结束边界，但没有对应的开始边界")
            return index + 1, None
        outcome = handler(step_type, info["params"], bool(stack))
        return self._apply_outcome(outcome, index, stack, task)

    def _start_loop(
        self,
        step_model: StepListModel,
        index: int,
        info: dict[str, Any],
        stack: list[LoopFrame],
    ) -> int:
        end_index = step_model.find_loop_end(index)
        if end_index < 0:
            self.log_warning("   ⚠ 警告：未找到匹配的'停止循环'，跳过此循环")
            return index + 1
        if not self._has_effective_loop_body(step_model, index, end_index):
            self.log_info("   ⏭ 循环内没有有效步骤，已跳过")
            return end_index + 1
        params = info["params"]
        frame = LoopFrame(
            start_index=index,
            end_index=end_index,
            current_count=1,
            max_count=int(params.get("loop_count", 1)),
            interval=float(params.get("interval", 0.0)),
        )
        stack.append(frame)
        self._log_loop_start(frame)
        return index + 1

    def _execute_detection_block(
        self,
        step_model: StepListModel,
        index: int,
        info: dict[str, Any],
        stack: list[LoopFrame],
        task: RunningTask,
        handler: Callable[[str, dict[str, Any], bool], StepOutcome],
    ) -> tuple[int, StepOutcome | None]:
        if not self._is_detection_block(info):
            self.log_info("   ⏭ 旧物品检测已转换为空条件块，跳过")
            return index + 1, None
        end_index = step_model.find_matching_end(index)
        if end_index < 0:
            self.log_warning("   ✗ 物品检测块缺少结束边界，任务已停止")
            task.is_running = False
            return index, StepOutcome.STOP_TASK
        if not self._has_effective_detection_body(step_model, index, end_index):
            self.log_info("   ⏭ 物品检测块没有有效子步骤，已跳过")
            return end_index + 1, None
        outcome = handler(info["type"], info["params"], bool(stack))
        if outcome is StepOutcome.SKIP_BLOCK:
            return end_index + 1, None
        return self._apply_outcome(outcome, index, stack, task)

    def _skip_disabled_detection(
        self,
        step_model: StepListModel,
        index: int,
        info: dict[str, Any],
        task: RunningTask,
    ) -> tuple[int, StepOutcome | None]:
        if not self._is_detection_block(info):
            self._log_disabled(info, len(step_model.steps))
            return index + 1, None
        end_index = step_model.find_matching_end(index)
        if end_index < 0:
            self.log_warning("   ✗ 已禁用的物品检测块缺少结束边界，任务已停止")
            task.is_running = False
            return index, StepOutcome.STOP_TASK
        self._log_disabled(info, len(step_model.steps))
        return end_index + 1, None

    def _finish_loop(
        self,
        index: int,
        stack: list[LoopFrame],
    ) -> int:
        if not stack:
            self.log_warning("   ⚠ 警告：找到'停止循环'但没有对应的'开始循环'")
            return index + 1
        frame = stack[-1]
        if frame.has_next:
            if frame.interval > 0:
                self.wait(frame.interval)
            frame.current_count += 1
            self._log_loop_start(frame)
            return frame.start_index + 1
        self.log_info(f"   ✓ 循环完成 (共{frame.current_count}次)")
        stack.pop()
        return index + 1

    def _apply_outcome(
        self,
        outcome: StepOutcome,
        index: int,
        stack: list[LoopFrame],
        task: RunningTask,
    ) -> tuple[int, StepOutcome | None]:
        if outcome is StepOutcome.CONTINUE:
            return index + 1, None
        if outcome is StepOutcome.NEXT_TASK_CYCLE:
            return index, outcome
        if outcome is StepOutcome.NEXT_LOOP:
            return (stack[-1].end_index if stack else index + 1), None
        if outcome is StepOutcome.BREAK_LOOP and stack:
            frame = stack.pop()
            self.log_info("   ✓ 条件满足，跳出循环")
            return frame.end_index + 1, None
        task.is_running = False
        return index, StepOutcome.STOP_TASK

    @staticmethod
    def find_loop_end(steps: list[StepLike], start_index: int) -> int:
        return StepListModel(steps).find_loop_end(start_index)

    def _has_effective_loop_body(
        self,
        step_model: StepListModel,
        start_index: int,
        end_index: int,
    ) -> bool:
        return self._range_has_effective_step(
            step_model, start_index + 1, end_index, ignore_delay=True
        )

    def _has_effective_detection_body(
        self,
        step_model: StepListModel,
        start_index: int,
        end_index: int,
    ) -> bool:
        return self._range_has_effective_step(
            step_model, start_index + 1, end_index, ignore_delay=False
        )

    def _range_has_effective_step(
        self,
        step_model: StepListModel,
        index: int,
        end_index: int,
        *,
        ignore_delay: bool,
    ) -> bool:
        while index < end_index:
            info = StepListModel.info(step_model.steps[index])
            step_type = info["type"]
            if step_type == "item_detection":
                matched_end = step_model.find_matching_end(index)
                if not info["enabled"] or not self._is_detection_block(info):
                    index = matched_end + 1 if matched_end >= 0 else index + 1
                    continue
                if matched_end < 0:
                    return True
                if self._has_effective_detection_body(step_model, index, matched_end):
                    return True
                index = matched_end + 1
                continue
            if step_type == "loop_start" and info["enabled"]:
                matched_end = step_model.find_matching_end(index)
                if matched_end < 0:
                    return True
                if self._has_effective_loop_body(step_model, index, matched_end):
                    return True
                index = matched_end + 1
                continue
            if info["enabled"] and step_type not in BLOCK_END_STEP_TYPES:
                if step_type != "loop_start" and not (ignore_delay and step_type == "delay"):
                    return True
            index += 1
        return False

    @staticmethod
    def _is_detection_block(info: dict[str, Any]) -> bool:
        try:
            version = int(info["params"].get(ITEM_DETECTION_BLOCK_VERSION_KEY, 0))
        except (TypeError, ValueError):
            return False
        return version >= ITEM_DETECTION_BLOCK_VERSION

    def _log_loop_start(self, frame: LoopFrame) -> None:
        suffix = "(∞)" if frame.is_infinite else ""
        self.log_debug(f"   → 开始循环 第{frame.current_count}次{suffix}")

    def _log_disabled(self, info: dict[str, Any], total_steps: int) -> None:
        self.log_info(
            f"【步骤{info['step']}/{total_steps}】{info['description']} - ⏭ 步骤已禁用，跳过"
        )
