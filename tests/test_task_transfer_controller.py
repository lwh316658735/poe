from __future__ import annotations

import threading
import time
import unittest
from types import SimpleNamespace

from poe_tool.domain.models import AppSettings
from poe_tool.ui.task_transfer_controller import TaskTransferController


class FakeUi:
    @staticmethod
    def get_selected_reforge_task_name():
        return "测试任务"


class FakeTaskManager:
    def __init__(self):
        self.app_settings = AppSettings(task_startup_delay=200)
        self.current_running_task = None
        self.reforge_tasks = {"1": SimpleNamespace(name="测试任务")}
        self.log_level = 0
        self.start_calls = 0

    def start_reforge_task(self, task_id):
        del task_id
        self.start_calls += 1
        return True


class ControllerHarness(TaskTransferController):
    def __init__(self):
        self.task_manager = FakeTaskManager()
        self.ui = FakeUi()
        self.reforge_starting = False
        self.reforge_start_cancel_event = threading.Event()
        self.messages = []

    @staticmethod
    def check_hotkey_cooldown(_hotkey_type):
        return True

    def update_status(self, message):
        self.messages.append(message)


class TaskTransferControllerTests(unittest.TestCase):
    def test_second_hotkey_press_cancels_pending_start(self):
        controller = ControllerHarness()

        controller.on_reforge_hotkey_pressed(None)
        self.assertTrue(controller.reforge_starting)
        controller.on_reforge_hotkey_pressed(None)

        time.sleep(0.25)
        self.assertFalse(controller.reforge_starting)
        self.assertEqual(controller.task_manager.start_calls, 0)
        self.assertIn("已取消任务启动", controller.messages)


if __name__ == "__main__":
    unittest.main()
