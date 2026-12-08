import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from poe_tool.application.task_manager import TaskManager
from poe_tool.infrastructure.config_repository import ConfigRepository, REFORGE_TASKS_FILE
from poe_tool.ui.task_editor import TaskEditor


class TaskFormSaveTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = Path(self.enterContext(TemporaryDirectory()))
        self.config_file = directory / REFORGE_TASKS_FILE
        legacy_task = {
            "name": "原任务",
            "interval": 0.1,
            "inventory_config": {"future_inventory": True},
            "execution_steps": [{
                "step": 1,
                "type": "delay",
                "params": {"delay_ms": 10},
                "enabled": False,
                "future_step": True,
            }],
        }
        legacy = {"task_counter": 1, "tasks": {"1": legacy_task}}
        self.config_file.write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")
        self.manager = TaskManager(
            SimpleNamespace(log_enabled=False), object(), Mock(),
            ConfigRepository(directory), object(), object(),
        )
        self.manager.load_reforge_tasks()
        self.editor = TaskEditor(Mock(), self.manager, Mock(), Mock())
        window = Mock()
        window.winfo_screenwidth.return_value = 1920
        window.winfo_screenheight.return_value = 1080
        with (
            patch("poe_tool.ui.task_form.create_hidden_toplevel", return_value=window),
            patch("poe_tool.ui.task_form.show_window_when_ready"),
            patch.object(self.editor, "create_edit_window_content"),
        ):
            self.editor.open_task_edit_window("1")
        self.editor.execution_steps = self.editor.current_edit_task.execution_steps
        values = {
            "task_name": "修改后的任务",
            "loop_count": "1",
            "interval": "100",
            "resolution": "1920x1080",
            "is_subtask": True,
            "cell_size": "30",
            "bag_width": "12",
            "bag_height": "5",
            "first_slot_x": "100",
            "first_slot_y": "200",
        }
        for field, value in values.items():
            setattr(self.editor, f"edit_{field}_var", Mock(**{"get.return_value": value}))
        self.editor.edit_task_description_text = Mock(**{"get.return_value": "测试任务"})

    def test_inserted_move_cell_is_saved_on_retry_without_leaking_failed_edit(self) -> None:
        saved_task = self.manager.reforge_tasks["1"]
        saved_config = self.config_file.read_bytes()
        self.editor.execution_steps[0].params["delay_ms"] = 20
        step = {"type": "move_cell", "params": {"rows": 1, "cols": -1}}
        with (
            patch.object(self.editor, "create_move_cell_dialog", return_value=step),
            patch.object(self.editor, "refresh_execution_list"),
        ):
            self.assertTrue(self.editor.insert_step_at_position(1, "move_cell"))

        with patch("poe_tool.ui.task_form_save.messagebox") as dialogs:
            with patch(
                "poe_tool.infrastructure.config_repository.os.replace",
                side_effect=PermissionError("文件被占用"),
            ):
                self.editor.save_current_task()
            self.assertEqual(dialogs.showerror.call_args.args[0], "保存失败")
            self.assertIn("文件被占用", dialogs.showerror.call_args.args[1])
            dialogs.showinfo.assert_not_called()
            self.editor.edit_window.destroy.assert_not_called()
            self.assertIs(self.manager.reforge_tasks["1"], saved_task)
            self.assertEqual(saved_task.execution_steps[0].params, {"delay_ms": 10})
            self.assertEqual(self.config_file.read_bytes(), saved_config)

            self.editor.save_current_task()
            dialogs.showinfo.assert_called_once()
            self.editor.edit_window.destroy.assert_called_once()

        reloaded = ConfigRepository(self.config_file.parent).load_reforge_tasks().tasks["1"]
        delay, move = reloaded.execution_steps
        self.assertEqual(reloaded.name, "修改后的任务")
        self.assertTrue(reloaded.is_subtask)
        self.assertFalse(delay.enabled)
        self.assertEqual(delay.params, {"delay_ms": 20})
        self.assertEqual(delay.extra_fields, {"future_step": True})
        self.assertEqual(reloaded.inventory_config.extra_fields, {"future_inventory": True})
        self.assertEqual((move.step, move.type, move.params), (2, "move_cell", step["params"]))
