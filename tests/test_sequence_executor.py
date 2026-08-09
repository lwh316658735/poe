import unittest

from poe_tool.application.execution_control import StepOutcome
from poe_tool.application.sequence_executor import StepSequenceExecutor


class Task:
    is_running = True


def step(number, step_type, params=None, enabled=True):
    return {
        "step": number,
        "type": step_type,
        "params": params or {},
        "description": step_type,
        "enabled": enabled,
    }


class SequenceExecutorTests(unittest.TestCase):
    def setUp(self):
        self.waits = []
        self.executor = StepSequenceExecutor(
            log_info=lambda _message: None,
            log_debug=lambda _message: None,
            log_warning=lambda _message: None,
            wait=self.waits.append,
        )

    def test_finite_nested_loop_counts(self):
        visited = []
        steps = [
            step(1, "loop_start", {"loop_count": 2}),
            step(2, "loop_start", {"loop_count": 2}),
            step(3, "click"),
            step(4, "loop_end"),
            step(5, "loop_end"),
        ]

        self.executor.execute(
            steps,
            Task(),
            lambda kind, _params, _in_loop: visited.append(kind) or StepOutcome.CONTINUE,
        )

        self.assertEqual(visited, ["click"] * 4)

    def test_break_loop_skips_remaining_body(self):
        visited = []
        steps = [
            step(1, "loop_start", {"loop_count": 3}),
            step(2, "match"),
            step(3, "click"),
            step(4, "loop_end"),
            step(5, "after"),
        ]

        def handle(kind, _params, _in_loop):
            visited.append(kind)
            return StepOutcome.BREAK_LOOP if kind == "match" else StepOutcome.CONTINUE

        self.executor.execute(steps, Task(), handle)

        self.assertEqual(visited, ["match", "after"])

    def test_next_task_cycle_returns_without_stopping_task(self):
        task = Task()

        outcome = self.executor.execute(
            [step(1, "detect"), step(2, "click")],
            task,
            lambda *_args: StepOutcome.NEXT_TASK_CYCLE,
        )

        self.assertIs(outcome, StepOutcome.NEXT_TASK_CYCLE)
        self.assertTrue(task.is_running)

    def test_stop_task_marks_task_stopped(self):
        task = Task()

        outcome = self.executor.execute(
            [step(1, "bad")],
            task,
            lambda *_args: StepOutcome.STOP_TASK,
        )

        self.assertIs(outcome, StepOutcome.STOP_TASK)
        self.assertFalse(task.is_running)


if __name__ == "__main__":
    unittest.main()
