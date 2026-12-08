from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from poe_tool.application.task_manager import TaskManager
from poe_tool.domain.models import ExecutionStep, ReforgeTask
from poe_tool.infrastructure.config_repository import ConfigRepository


class FakeParser:
    log_enabled = True


class FakeWindow:
    @staticmethod
    def get_current_resolution_string() -> str:
        return "1920x1080"


class ReforgeTaskCatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.manager = TaskManager(
            FakeParser(),
            FakeWindow(),
            lambda _message: None,
            ConfigRepository(Path(self.temp_dir.name) / "configs"),
            input_backend=object(),
            clipboard_backend=object(),
        )

    def tearDown(self) -> None:
        self.manager.stop_all_tasks()
        self.temp_dir.cleanup()

    def test_creation_defaults_to_regular_and_can_create_subtask(self) -> None:
        regular_id = self.manager.add_reforge_task("子任务-只是名称", 1, 1.0, [])
        subtask_id = self.manager.add_reforge_task(
            "辅助动作",
            1,
            1.0,
            [],
            is_subtask=True,
        )

        regular = self.manager.reforge_tasks[regular_id]
        subtask = self.manager.reforge_tasks[subtask_id]
        self.assertFalse(regular.is_subtask)
        self.assertTrue(subtask.is_subtask)
        self.assertIsNot(regular.inventory_config, self.manager.default_inventory_config)
        self.assertEqual(regular.inventory_config.width, 12)
        self.assertEqual(regular.start_position, (0, 0))

    def test_referenced_subtask_cannot_be_demoted(self) -> None:
        child = self._task("2", "辅助动作", is_subtask=True)
        enabled_parent = self._task(
            "1",
            "主任务",
            steps=[self._reference_step("2", enabled=True)],
        )
        disabled_parent = self._task(
            "3",
            "备用任务",
            steps=[self._reference_step("2", enabled=False)],
        )
        self.manager.reforge_tasks = {
            enabled_parent.id: enabled_parent,
            child.id: child,
            disabled_parent.id: disabled_parent,
        }

        with self.assertRaisesRegex(ValueError, "主任务、备用任务"):
            self.manager.save_edited_reforge_task(replace(child, is_subtask=False))

        self.assertTrue(self.manager.reforge_tasks[child.id].is_subtask)

    def test_task_type_can_change_when_reference_rules_allow_it(self) -> None:
        task = self._task("1", "普通任务")
        self.manager.reforge_tasks = {task.id: task}

        for is_subtask in (True, False):
            with self.subTest(is_subtask=is_subtask):
                self.manager.save_edited_reforge_task(replace(task, is_subtask=is_subtask))
                self.assertIs(self.manager.reforge_tasks[task.id].is_subtask, is_subtask)

    def test_running_enabled_reference_chain_is_locked_for_editing(self) -> None:
        root = self._task("1", "主任务", steps=[
            self._reference_step("2", enabled=True),
            self._reference_step("4", enabled=False),
        ])
        child = self._task(
            "2",
            "子任务",
            is_subtask=True,
            steps=[self._reference_step("3", enabled=True)],
        )
        grandchild = self._task("3", "孙任务", is_subtask=True)
        disabled_child = self._task("4", "禁用分支", is_subtask=True)
        unrelated = self._task("5", "无关任务")
        self.manager.reforge_tasks = {
            task.id: task
            for task in (root, child, grandchild, disabled_child, unrelated)
        }
        self.manager.current_running_task = root.id

        for task_id in (root.id, child.id, grandchild.id):
            editable, reason = self.manager.can_edit_reforge_task(task_id)
            self.assertFalse(editable)
            self.assertIn("请先停止任务", reason)
        self.assertEqual(
            self.manager.can_edit_reforge_task(disabled_child.id),
            (True, None),
        )
        self.assertEqual(self.manager.can_edit_reforge_task(unrelated.id), (True, None))

        self.manager.current_running_task = None
        self.assertEqual(self.manager.can_edit_reforge_task(child.id), (True, None))

    @staticmethod
    def _task(
        task_id: str,
        name: str,
        *,
        is_subtask: bool = False,
        steps: list[ExecutionStep] | None = None,
    ) -> ReforgeTask:
        return ReforgeTask(
            id=task_id,
            name=name,
            loop_count=1,
            interval=0,
            is_subtask=is_subtask,
            execution_steps=steps or [],
        )

    @staticmethod
    def _reference_step(task_id: str, *, enabled: bool) -> ExecutionStep:
        return ExecutionStep(
            step=1,
            type="reference_task",
            params={"task_id": task_id},
            description="引用",
            enabled=enabled,
        )


if __name__ == "__main__":
    unittest.main()
