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
        self.info_logs = []
        self.warning_logs = []
        self.waits = []
        self.executor = StepSequenceExecutor(
            log_info=self.info_logs.append,
            log_debug=lambda _message: None,
            log_warning=self.warning_logs.append,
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

    def test_delay_only_loop_is_skipped_without_interval_wait(self):
        visited = []
        steps = [
            step(1, "loop_start", {"loop_count": 3, "interval": 0.5}),
            step(2, "delay", {"delay_ms": 100}),
            step(3, "loop_end"),
            step(4, "after"),
        ]

        self.executor.execute(
            steps,
            Task(),
            lambda kind, _params, _in_loop: visited.append(kind) or StepOutcome.CONTINUE,
        )

        self.assertEqual(visited, ["after"])
        self.assertEqual(self.waits, [])
        self.assertTrue(any("循环内没有有效步骤" in message for message in self.info_logs))

    def test_infinite_delay_only_loop_is_skipped(self):
        visited = []
        steps = [
            step(1, "loop_start", {"loop_count": 0}),
            step(2, "delay", {"delay_ms": 100}),
            step(3, "loop_end"),
            step(4, "after"),
        ]

        self.executor.execute(
            steps,
            Task(),
            lambda kind, _params, _in_loop: visited.append(kind) or StepOutcome.CONTINUE,
        )

        self.assertEqual(visited, ["after"])

    def test_disabled_actions_do_not_keep_loop_active(self):
        visited = []
        steps = [
            step(1, "loop_start", {"loop_count": 0}),
            step(2, "delay", {"delay_ms": 100}),
            step(3, "click", enabled=False),
            step(4, "loop_end"),
            step(5, "after"),
        ]

        self.executor.execute(
            steps,
            Task(),
            lambda kind, _params, _in_loop: visited.append(kind) or StepOutcome.CONTINUE,
        )

        self.assertEqual(visited, ["after"])

    def test_outer_loop_is_empty_when_nested_loop_has_only_delays(self):
        visited = []
        steps = [
            step(1, "loop_start", {"loop_count": 0}),
            step(2, "loop_start", {"loop_count": 2}),
            step(3, "delay", {"delay_ms": 100}),
            step(4, "loop_end"),
            step(5, "loop_end"),
            step(6, "after"),
        ]

        self.executor.execute(
            steps,
            Task(),
            lambda kind, _params, _in_loop: visited.append(kind) or StepOutcome.CONTINUE,
        )

        self.assertEqual(visited, ["after"])

    def test_delay_outside_skipped_loop_still_executes(self):
        visited = []
        steps = [
            step(1, "loop_start", {"loop_count": 2}),
            step(2, "delay", {"delay_ms": 100}),
            step(3, "loop_end"),
            step(4, "delay", {"delay_ms": 200}),
        ]

        self.executor.execute(
            steps,
            Task(),
            lambda kind, _params, _in_loop: visited.append(kind) or StepOutcome.CONTINUE,
        )

        self.assertEqual(visited, ["delay"])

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

    def test_unmatched_loop_keeps_existing_warning_behavior(self):
        visited = []

        self.executor.execute(
            [step(1, "loop_start", {"loop_count": 2}), step(2, "click")],
            Task(),
            lambda kind, _params, _in_loop: visited.append(kind) or StepOutcome.CONTINUE,
        )

        self.assertEqual(visited, ["click"])
        self.assertTrue(any("未找到匹配" in message for message in self.warning_logs))


if __name__ == "__main__":
    unittest.main()
