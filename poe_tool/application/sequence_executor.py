"""循环感知的步骤序列执行器。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Protocol

from poe_tool.application.execution_control import StepOutcome
from poe_tool.domain.step_list import StepLike, StepListModel


IGNORED_LOOP_BODY_STEP_TYPES = {"delay", "loop_start", "loop_end"}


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
        loop_stack: list[LoopFrame] = []
        step_index = 0
        total_steps = len(steps)
        while step_index < total_steps and task.is_running:
            info = StepListModel.info(steps[step_index])
            if not info["enabled"]:
                self._log_disabled(info, total_steps)
                step_index += 1
                continue
            self.log_info(f"【步骤{info['step']}/{total_steps}】{info['description']}")
            step_type = info["type"]
            if step_type == "loop_start":
                step_index = self._start_loop(steps, step_index, info, loop_stack)
                continue
            if step_type == "loop_end":
                step_index = self._finish_loop(step_index, loop_stack)
                continue
            outcome = handler(step_type, info["params"], bool(loop_stack))
            step_index, terminal = self._apply_outcome(
                outcome,
                step_index,
                loop_stack,
                task,
            )
            if terminal is not None:
                return terminal
        return StepOutcome.CONTINUE

    def _start_loop(
        self,
        steps: list[StepLike],
        index: int,
        info: dict[str, Any],
        stack: list[LoopFrame],
    ) -> int:
        end_index = self.find_loop_end(steps, index)
        if end_index < 0:
            self.log_warning("   ⚠ 警告：未找到匹配的'停止循环'，跳过此循环")
            return index + 1
        if not self._has_effective_loop_body(steps, index, end_index):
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
        nested = 0
        for index in range(start_index + 1, len(steps)):
            step_type = StepListModel.info(steps[index])["type"]
            if step_type == "loop_start":
                nested += 1
            elif step_type == "loop_end":
                if nested == 0:
                    return index
                nested -= 1
        return -1

    @staticmethod
    def _has_effective_loop_body(
        steps: list[StepLike],
        start_index: int,
        end_index: int,
    ) -> bool:
        for index in range(start_index + 1, end_index):
            info = StepListModel.info(steps[index])
            if info["enabled"] and info["type"] not in IGNORED_LOOP_BODY_STEP_TYPES:
                return True
        return False

    def _log_loop_start(self, frame: LoopFrame) -> None:
        suffix = "(∞)" if frame.is_infinite else ""
        self.log_debug(f"   → 开始循环 第{frame.current_count}次{suffix}")

    def _log_disabled(self, info: dict[str, Any], total_steps: int) -> None:
        self.log_info(
            f"【步骤{info['step']}/{total_steps}】{info['description']} - ⏭ 步骤已禁用，跳过"
        )
