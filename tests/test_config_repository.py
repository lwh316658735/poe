from __future__ import annotations

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from poe_tool.domain.models import (
    AppSettings,
    ExecutionStep,
    InventoryConfig,
    ReforgeTask,
)
from poe_tool.infrastructure.config_repository import (
    ConfigReadError,
    ConfigRepository,
    COORDINATES_FILE,
    DEFAULT_INVENTORY_FILE,
    REFORGE_TASKS_FILE,
    SETTINGS_FILE,
    resolve_config_dir,
)


class ConfigRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config_dir = Path(self.temp_dir.name) / "configs"
        self.repository = ConfigRepository(self.config_dir)

    def tearDown(self) -> None:
        if self.config_dir.exists():
            for backup in self.config_dir.glob("*.bak.json"):
                os.chmod(backup, stat.S_IWRITE)
        self.temp_dir.cleanup()

    def test_reforge_round_trip_preserves_disabled_and_unknown_fields(self) -> None:
        task = ReforgeTask(
            id="7",
            name="兼容任务",
            loop_count=2,
            interval=0.5,
            is_subtask=True,
            execution_steps=[
                ExecutionStep(
                    step=1,
                    type="reference_task",
                    params={"task_id": "8", "task_name": "子任务-测试"},
                    description="引用子任务",
                    enabled=False,
                    extra_fields={"future_step": "保留"},
                )
            ],
            inventory_config=InventoryConfig(first_slot_x=10, first_slot_y=20),
            extra_fields={"future_task": {"value": 1}},
        )
        self.repository._reforge_extras = {"future_root": True}

        self.repository.save_reforge_tasks(7, {"7": task})
        result = self.repository.load_reforge_tasks()
        self.repository.save_reforge_tasks(result.counter, result.tasks)

        document = self._read(REFORGE_TASKS_FILE)
        saved_task = document["tasks"]["7"]
        saved_step = saved_task["execution_steps"][0]
        self.assertEqual(result.counter, 7)
        self.assertFalse(saved_step["enabled"])
        self.assertEqual(saved_step["type"], "reference_task")
        self.assertEqual(saved_step["future_step"], "保留")
        self.assertEqual(saved_task["future_task"], {"value": 1})
        self.assertTrue(saved_task["is_subtask"])
        self.assertTrue(result.tasks["7"].is_subtask)
        self.assertEqual(saved_task["start_position"], [0, 0])
        self.assertTrue(document["future_root"])

    def test_legacy_task_defaults_enabled_to_true(self) -> None:
        self._write(REFORGE_TASKS_FILE, {
            "task_counter": 1,
            "tasks": {
                "1": {
                    "id": "1",
                    "name": "旧任务",
                    "loop_count": 1,
                    "interval": 0,
                    "execution_steps": [{
                        "step": 1,
                        "type": "delay",
                        "params": {"delay_ms": 10},
                        "description": "延迟",
                    }],
                }
            },
        })

        tasks = self.repository.load_reforge_tasks().tasks

        self.assertTrue(tasks["1"].execution_steps[0].enabled)
        self.assertIsNone(tasks["1"].inventory_config)
        self.assertEqual(tasks["1"].start_position, (0, 0))
        self.assertFalse(tasks["1"].is_subtask)

    def test_reforge_positions_normalize_null_and_preserve_valid_value(self) -> None:
        self._write(REFORGE_TASKS_FILE, {
            "task_counter": 2,
            "tasks": {
                "1": {"id": "1", "start_position": None},
                "2": {"id": "2", "start_position": [2, 3]},
            },
        })

        result = self.repository.load_reforge_tasks()
        self.repository.save_reforge_tasks(result.counter, result.tasks)

        saved = self._read(REFORGE_TASKS_FILE)["tasks"]
        self.assertEqual(result.tasks["1"].start_position, (0, 0))
        self.assertEqual(result.tasks["2"].start_position, (2, 3))
        self.assertEqual(saved["1"]["start_position"], [0, 0])
        self.assertEqual(saved["2"]["start_position"], [2, 3])

    def test_legacy_name_prefix_does_not_imply_subtask(self) -> None:
        self._write(REFORGE_TASKS_FILE, {
            "task_counter": 1,
            "tasks": {
                "1": {
                    "id": "1",
                    "name": "子任务-旧名称",
                    "loop_count": 1,
                    "interval": 0,
                    "execution_steps": [],
                }
            },
        })

        tasks = self.repository.load_reforge_tasks().tasks

        self.assertFalse(tasks["1"].is_subtask)

    def test_legacy_detection_migrates_to_empty_block_with_backup(self) -> None:
        self._write(REFORGE_TASKS_FILE, {
            "task_counter": 1,
            "tasks": {
                "1": {
                    "id": "1",
                    "name": "旧检测任务",
                    "loop_count": 1,
                    "interval": 0,
                    "execution_steps": [
                        {
                            "step": 1,
                            "type": "item_detection",
                            "params": {"future_param": 42},
                            "description": "旧物品检测",
                            "future_step": "保留",
                        },
                        {
                            "step": 2,
                            "type": "click",
                            "params": {},
                            "description": "后续点击",
                        },
                    ],
                }
            },
        })
        original = (self.config_dir / REFORGE_TASKS_FILE).read_bytes()

        result = self.repository.load_reforge_tasks()

        task = result.tasks["1"]
        self.assertEqual(result.migrated_item_detection_count, 1)
        self.assertEqual(
            [step.type for step in task.execution_steps],
            ["item_detection", "item_detection_end", "click"],
        )
        self.assertEqual([step.step for step in task.execution_steps], [1, 2, 3])
        self.assertEqual(task.execution_steps[0].params["future_param"], 42)
        self.assertEqual(task.execution_steps[0].extra_fields["future_step"], "保留")
        backup = Path(result.migration_backup_path)
        self.assertEqual(backup.read_bytes(), original)
        self.assertFalse(backup.stat().st_mode & stat.S_IWRITE)

        self.repository.save_reforge_tasks(result.counter, result.tasks)
        reloaded = self.repository.load_reforge_tasks()
        self.assertEqual(reloaded.migrated_item_detection_count, 0)
        self.assertIsNone(reloaded.migration_backup_path)

    def test_import_migrates_detection_without_modifying_source(self) -> None:
        source = Path(self.temp_dir.name) / "legacy-task.json"
        document = {
            "id": "imported",
            "name": "导入旧检测",
            "loop_count": 1,
            "interval": 0,
            "execution_steps": [{
                "step": 1,
                "type": "item_detection",
                "params": {},
                "description": "旧检测",
            }],
        }
        source.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
        original = source.read_bytes()

        task = self.repository.import_reforge_task(source)

        self.assertEqual(
            [step.type for step in task.execution_steps],
            ["item_detection", "item_detection_end"],
        )
        self.assertEqual(source.read_bytes(), original)

    def test_damaged_json_is_reported_and_not_overwritten(self) -> None:
        self.config_dir.mkdir(parents=True)
        path = self.config_dir / SETTINGS_FILE
        original = "{broken"
        path.write_text(original, encoding="utf-8")

        with self.assertRaises(ConfigReadError):
            self.repository.load_settings()

        self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_settings_unknown_fields_survive_save(self) -> None:
        self._write(SETTINGS_FILE, {"log_level": 4, "plugin_setting": "keep"})

        settings = self.repository.load_settings()
        settings.window_topmost = True
        self.repository.save_settings(settings)

        saved = self._read(SETTINGS_FILE)
        self.assertEqual(saved["plugin_setting"], "keep")
        self.assertTrue(saved["window_topmost"])

    def test_timing_task_poe_guard_defaults_enabled_and_round_trips(self) -> None:
        self._write(SETTINGS_FILE, {"log_level": 3})

        settings = self.repository.load_settings()
        self.assertTrue(settings.timing_task_requires_poe_foreground)

        settings.timing_task_requires_poe_foreground = False
        self.repository.save_settings(settings)

        reloaded = self.repository.load_settings()
        self.assertFalse(reloaded.timing_task_requires_poe_foreground)
        self.assertFalse(
            self._read(SETTINGS_FILE)["timing_task_requires_poe_foreground"]
        )

    def test_coordinate_unknown_entries_survive_save(self) -> None:
        self._write(COORDINATES_FILE, {
            "1920x1080": {
                "通货": [10, 20],
                "future_metadata": {"origin": "external"},
            },
            "future_resolution": {"opaque": True},
        })

        coordinates = self.repository.load_coordinates("1920x1080")
        coordinates["通货"].x = 30
        self.repository.save_coordinates("1920x1080", coordinates)

        saved = self._read(COORDINATES_FILE)
        self.assertEqual(saved["1920x1080"]["通货"], [30, 20])
        self.assertEqual(
            saved["1920x1080"]["future_metadata"],
            {"origin": "external"},
        )
        self.assertEqual(saved["future_resolution"], {"opaque": True})

    def test_task_export_and_import_share_same_codec(self) -> None:
        task = ReforgeTask(
            id="2",
            name="导出任务",
            loop_count=1,
            interval=0,
            is_subtask=True,
            execution_steps=[ExecutionStep(1, "delay", {"delay_ms": 5}, "延迟", False)],
        )
        export_path = Path(self.temp_dir.name) / "task.json"

        self.repository.export_reforge_task(export_path, task)
        imported = self.repository.import_reforge_task(export_path)

        self.assertEqual(imported.name, task.name)
        self.assertTrue(imported.is_subtask)
        self.assertFalse(imported.execution_steps[0].enabled)

    def test_atomic_save_leaves_no_temporary_file(self) -> None:
        self.repository.save_settings(AppSettings())

        leftovers = list(self.config_dir.glob("*.tmp"))
        self.assertEqual(leftovers, [])

    def test_default_inventory_preserves_unknown_fields(self) -> None:
        self._write(DEFAULT_INVENTORY_FILE, {
            "cell_size": 40,
            "width": 10,
            "height": 4,
            "first_slot_x": 11,
            "first_slot_y": 12,
            "future_inventory": "keep",
        })

        config = self.repository.load_default_inventory(InventoryConfig())
        config.width = 12
        self.repository.save_default_inventory(config)

        saved = self._read(DEFAULT_INVENTORY_FILE)
        self.assertEqual(saved["width"], 12)
        self.assertEqual(saved["future_inventory"], "keep")

    def _write(self, filename: str, data: dict) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        (self.config_dir / filename).write_text(
            json.dumps(data, ensure_ascii=False),
            encoding="utf-8",
        )

    def _read(self, filename: str) -> dict:
        return json.loads((self.config_dir / filename).read_text(encoding="utf-8"))


class ConfigDirectoryResolutionTests(unittest.TestCase):
    def test_application_directory_wins_when_it_exists(self) -> None:
        with tempfile.TemporaryDirectory() as root_dir, tempfile.TemporaryDirectory() as cwd_dir:
            primary = Path(root_dir) / "configs"
            primary.mkdir()
            (Path(cwd_dir) / "configs").mkdir()
            previous = Path.cwd()
            try:
                os.chdir(cwd_dir)
                with patch(
                    "poe_tool.infrastructure.config_repository._application_root",
                    return_value=Path(root_dir),
                ):
                    selected = resolve_config_dir()
            finally:
                os.chdir(previous)

        self.assertEqual(selected, primary.resolve())

    def test_legacy_working_directory_is_used_when_primary_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as root_dir, tempfile.TemporaryDirectory() as cwd_dir:
            app_root = Path(root_dir)
            legacy = Path(cwd_dir) / "configs"
            legacy.mkdir()
            previous = Path.cwd()
            try:
                os.chdir(cwd_dir)
                with patch(
                    "poe_tool.infrastructure.config_repository._application_root",
                    return_value=app_root,
                ):
                    selected = resolve_config_dir()
            finally:
                os.chdir(previous)

        self.assertEqual(selected, legacy.resolve())


if __name__ == "__main__":
    unittest.main()
