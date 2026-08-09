"""任务结果和可中断等待。"""

from __future__ import annotations

from enum import Enum, auto
from threading import Event


class StepOutcome(Enum):
    CONTINUE = auto()
    SKIP_BLOCK = auto()
    BREAK_LOOP = auto()
    NEXT_LOOP = auto()
    NEXT_TASK_CYCLE = auto()
    STOP_TASK = auto()


class TaskCancelled(BaseException):
    """任务收到停止信号。"""


def interruptible_wait(stop_event: Event, seconds: float) -> None:
    if seconds <= 0:
        return
    if stop_event.wait(seconds):
        raise TaskCancelled
