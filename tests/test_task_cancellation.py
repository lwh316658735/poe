from __future__ import annotations

import tempfile
import threading
import time
import unittest
from pathlib import Path

from poe_tool.domain.models import ExecutionStep, InventoryConfig, ReforgeTask
from poe_tool.infrastructure.config_repository import ConfigRepository
from poe_tool.application.task_manager import TaskManager


class FakeParser:
    log_enabled = True


class FakeWindow:
    def get_poe_resolution(self):
        return 1920, 1080

    def get_current_resolution_string(self):
        return "1920x1080"

    def is_poe_window_foreground(self):
        return True, "前台"

    def is_poe_window_available(self):
        return True, "可用"

    def is_mouse_in_poe_window(self):
        return True, "窗口内"


class UnavailableWindow(FakeWindow):
    def is_poe_window_available(self):
        return False, "未找到"


class BackgroundWindow(FakeWindow):
    def is_poe_window_foreground(self):
        return False, "未找到POE进程"


class FakeClipboard:
    value = ""

    def copy(self, value):
        self.value = value

    def paste(self):
        return self.value


class FakeInput:
    def __init__(self):
        self.pressed: set[str] = set()
        self.press_event = threading.Event()
        self.release_calls = 0

    def move_to(self, x, y):
        pass

    def click(self, button="left"):
        pass

    def press(self, key):
        self.press_event.set()

    def key_down(self, key):
        self.pressed.add(key)
        self.press_event.set()

    def key_up(self, key):
        self.pressed.discard(key)

    def hotkey(self, *keys):
        pass

    def position(self):
        return 0, 0

    def release_all(self):
        self.release_calls += 1
        self.pressed.clear()


class RaisingInput(FakeInput):
    def press(self, key):
        raise RuntimeError(f"无法发送按键: {key}")


class TaskCancellationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.input = FakeInput()
        self.messages = []
        self.manager = TaskManager(
            FakeParser(),
            FakeWindow(),
            self.messages.append,
            ConfigRepository(Path(self.temp_dir.name) / "configs"),
            input_backend=self.input,
            clipboard_backend=FakeClipboard(),
        )

    def tearDown(self):
        self.manager.stop_all_tasks()
        self.temp_dir.cleanup()

    def test_timing_task_stop_interrupts_long_interval(self):
        task_id = self.manager.add_task("a", 5000)
        self.manager.start_task(task_id)
        self.assertTrue(self.input.press_event.wait(1))

        started = time.monotonic()
        self.manager.stop_task(task_id)
        thread = self.manager.tasks[task_id].thread
        thread.join(timeout=1)

        self.assertFalse(thread.is_alive())
        self.assertLess(time.monotonic() - started, 1)

    def test_timing_task_guard_stops_before_sending_input(self):
        self.manager.window_manager = BackgroundWindow()
        task_id = self.manager.add_task("a", 50)

        self.manager.start_task(task_id)
        thread = self.manager.tasks[task_id].thread
        thread.join(timeout=1)

        self.assertFalse(thread.is_alive())
        self.assertFalse(self.input.press_event.is_set())
        self.assertTrue(any("POE窗口不在前台" in message for message in self.messages))

    def test_timing_task_can_run_without_poe_when_guard_is_disabled(self):
        self.manager.window_manager = BackgroundWindow()
        self.manager.app_settings.timing_task_requires_poe_foreground = False
        task_id = self.manager.add_task("a", 50)

        self.manager.start_task(task_id)
        self.assertTrue(self.input.press_event.wait(1))
        self.assertTrue(self.manager.tasks[task_id].running)

        self.manager.stop_task(task_id)
        thread = self.manager.tasks[task_id].thread
        thread.join(timeout=1)
        self.assertFalse(thread.is_alive())

    def test_enabling_timing_task_guard_stops_running_task(self):
        self.manager.window_manager = BackgroundWindow()
        self.manager.app_settings.timing_task_requires_poe_foreground = False
        task_id = self.manager.add_task("a", 50)
        self.manager.start_task(task_id)
        self.assertTrue(self.input.press_event.wait(1))

        self.manager.app_settings.timing_task_requires_poe_foreground = True
        thread = self.manager.tasks[task_id].thread
        thread.join(timeout=1)

        self.assertFalse(thread.is_alive())
        self.assertFalse(self.manager.tasks[task_id].running)

    def test_item_quantity_parser_supports_grouped_digits(self):
        value = self.manager.parse_item_quantity("堆叠数量: 1,234 / 5,000")

        self.assertEqual(value, 1234)

    def test_reforge_stop_releases_held_key_and_interrupts_delay(self):
        task = ReforgeTask(
            id="1",
            name="测试",
            loop_count=1,
            interval=0,
            resolution="1920x1080",
            execution_steps=[
                ExecutionStep(1, "keyboard", {"action": "keydown", "key": "ctrl"}, "按住"),
                ExecutionStep(2, "delay", {"delay_ms": 5000}, "等待"),
            ],
        )
        self.manager.reforge_tasks[task.id] = task

        self.assertTrue(self.manager.start_reforge_task(task.id))
        self.assertTrue(self.input.press_event.wait(1))
        self.manager.stop_reforge_task(task.id)
        thread = self.manager._reforge_thread
        if thread is not None:
            thread.join(timeout=1)

        self.assertEqual(self.input.pressed, set())
        self.assertGreaterEqual(self.input.release_calls, 1)
        self.assertFalse(task.is_running)

    def test_unavailable_window_stops_before_sending_input(self):
        self.manager.window_manager = UnavailableWindow()
        task = ReforgeTask(
            id="1",
            name="窗口失效",
            loop_count=1,
            interval=0,
            resolution="未知",
            execution_steps=[ExecutionStep(1, "keyboard", {"key": "a"}, "按键")],
        )
        self.manager.reforge_tasks[task.id] = task

        self.assertTrue(self.manager.start_reforge_task(task.id))
        thread = self.manager._reforge_thread
        if thread is not None:
            thread.join(timeout=1)

        self.assertFalse(self.input.press_event.is_set())
        self.assertGreaterEqual(self.input.release_calls, 1)
        self.assertFalse(task.is_running)
        self.assertTrue(any("POE窗口不可用" in message for message in self.messages))

    def test_execution_exception_stops_and_releases_input(self):
        raising_input = RaisingInput()
        self.manager.input_backend = raising_input
        task = ReforgeTask(
            id="1",
            name="输入异常",
            loop_count=1,
            interval=0,
            resolution="1920x1080",
            execution_steps=[ExecutionStep(1, "keyboard", {"key": "a"}, "按键")],
        )
        self.manager.reforge_tasks[task.id] = task

        self.assertTrue(self.manager.start_reforge_task(task.id))
        thread = self.manager._reforge_thread
        if thread is not None:
            thread.join(timeout=1)

        self.assertGreaterEqual(raising_input.release_calls, 1)
        self.assertFalse(task.is_running)
        self.assertTrue(any("步骤执行失败" in message for message in self.messages))

    def test_explicit_subtask_cannot_start_directly(self):
        task = ReforgeTask(
            id="1",
            name="辅助动作",
            loop_count=1,
            interval=0,
            is_subtask=True,
            execution_steps=[],
        )
        self.manager.reforge_tasks[task.id] = task

        self.assertFalse(self.manager.start_reforge_task(task.id))
        self.assertIn("不能直接启动", task.last_start_error)

    def test_name_prefix_does_not_block_regular_task(self):
        task = ReforgeTask(
            id="1",
            name="子任务-只是名称",
            loop_count=1,
            interval=0,
            execution_steps=[],
        )
        self.manager.reforge_tasks[task.id] = task

        self.assertTrue(self.manager.start_reforge_task(task.id))
        thread = self.manager._reforge_thread
        if thread is not None:
            thread.join(timeout=1)

        self.assertIsNone(task.last_start_error)

    def test_reference_step_rejects_regular_task_target(self):
        regular_target = ReforgeTask(
            id="2",
            name="普通目标",
            loop_count=1,
            interval=0,
            execution_steps=[ExecutionStep(1, "keyboard", {"key": "a"}, "按键")],
        )
        parent = ReforgeTask(
            id="1",
            name="父任务",
            loop_count=1,
            interval=0,
            execution_steps=[ExecutionStep(
                1,
                "reference_task",
                {"task_id": regular_target.id},
                "引用",
            )],
        )
        self.manager.reforge_tasks = {parent.id: parent, regular_target.id: regular_target}

        self.assertTrue(self.manager.start_reforge_task(parent.id))
        thread = self.manager._reforge_thread
        if thread is not None:
            thread.join(timeout=1)

        self.assertFalse(self.input.press_event.is_set())
        self.assertTrue(any("引用目标不是子任务" in message for message in self.messages))

    def test_reference_task_does_not_mutate_saved_child_state(self):
        parent_inventory = InventoryConfig(first_slot_x=1, first_slot_y=2)
        child_inventory = InventoryConfig(first_slot_x=10, first_slot_y=20)
        child = ReforgeTask(
            id="2",
            name="子任务-测试",
            loop_count=1,
            interval=0,
            is_subtask=True,
            resolution="1920x1080",
            inventory_config=child_inventory,
            execution_steps=[ExecutionStep(1, "keyboard", {"action": "press", "key": "a"}, "按键")],
        )
        parent = ReforgeTask(
            id="1",
            name="父任务",
            loop_count=1,
            interval=0,
            resolution="1920x1080",
            inventory_config=parent_inventory,
            execution_steps=[ExecutionStep(
                1,
                "reference_task",
                {"task_id": "2", "task_name": child.name},
                "引用",
            )],
        )
        self.manager.reforge_tasks = {"1": parent, "2": child}

        self.manager.start_reforge_task("1")
        thread = self.manager._reforge_thread
        if thread is not None:
            thread.join(timeout=1)

        self.assertIs(child.inventory_config, child_inventory)
        self.assertFalse(child.is_running)

    def test_reference_cycle_is_detected_and_stops_safely(self):
        parent = ReforgeTask(
            id="1",
            name="父任务",
            loop_count=1,
            interval=0,
            resolution="1920x1080",
            execution_steps=[ExecutionStep(1, "reference_task", {"task_id": "2"}, "引用2")],
        )
        child = ReforgeTask(
            id="2",
            name="子任务-循环",
            loop_count=1,
            interval=0,
            is_subtask=True,
            resolution="1920x1080",
            execution_steps=[ExecutionStep(1, "reference_task", {"task_id": "1"}, "引用1")],
        )
        self.manager.reforge_tasks = {"1": parent, "2": child}

        self.manager.start_reforge_task("1")
        thread = self.manager._reforge_thread
        if thread is not None:
            thread.join(timeout=1)

        self.assertFalse(parent.is_running)
        self.assertTrue(any("循环引用" in message for message in self.messages))


if __name__ == "__main__":
    unittest.main()
