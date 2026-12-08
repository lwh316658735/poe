# -*- coding: utf-8 -*-
"""集中、可测试且不会静默覆盖损坏文件的 JSON 配置仓库。"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

from poe_tool.application.ports import ConfigError
from poe_tool.domain.models import (
    AppSettings,
    InventoryConfig,
    PoeCoordinate,
    ReforgeTask,
    ReforgeTasksLoadResult,
    TimingTask,
    app_settings_from_dict,
    app_settings_to_dict,
    inventory_config_from_dict,
    inventory_config_to_dict,
    normalize_item_detection_blocks,
    reforge_task_from_dict,
    reforge_task_to_dict,
    timing_task_from_dict,
    timing_task_to_dict,
    validate_reforge_task,
)


SETTINGS_FILE = "应用设置.json"
COORDINATES_FILE = "物品坐标.json"
TIMING_TASKS_FILE = "定时任务.json"
REFORGE_TASKS_FILE = "洗练任务.json"
DEFAULT_INVENTORY_FILE = "背包默认配置.json"


class ConfigReadError(ConfigError):
    """配置存在但无法安全读取。"""


class ConfigWriteError(ConfigError):
    """配置无法原子写入。"""


def resolve_config_dir(config_dir: Path | str | None = None) -> Path:
    """选择稳定配置目录，并兼容从其他工作目录启动的旧版本。"""
    if config_dir is not None:
        return Path(config_dir).expanduser().resolve()

    app_root = _application_root()
    primary = app_root / "configs"
    legacy = Path.cwd().resolve() / "configs"
    if primary.exists() or not legacy.exists() or primary == legacy:
        return primary
    return legacy


def _application_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


class ConfigRepository:
    """应用所有 JSON 配置的唯一读写边界。"""

    def __init__(self, config_dir: Path | str | None = None):
        self.config_dir = resolve_config_dir(config_dir)
        self._coordinate_document: dict[str, Any] | None = None
        self._timing_extras: dict[str, Any] = {}
        self._reforge_extras: dict[str, Any] = {}

    def load_settings(self) -> AppSettings:
        data = self._read_json(SETTINGS_FILE, dict)
        return app_settings_from_dict(data)

    def save_settings(self, settings: AppSettings) -> None:
        self._write_json(SETTINGS_FILE, app_settings_to_dict(settings))

    def load_coordinates(self, resolution: str) -> dict[str, PoeCoordinate] | None:
        document = self._get_coordinate_document()
        raw_coordinates = document.get(resolution)
        if not isinstance(raw_coordinates, dict):
            return None
        coordinates: dict[str, PoeCoordinate] = {}
        for name, value in raw_coordinates.items():
            coordinate = self._parse_coordinate(value)
            if coordinate is not None:
                coordinates[str(name)] = coordinate
        return coordinates

    def save_coordinates(
        self,
        resolution: str,
        coordinates: dict[str, PoeCoordinate],
    ) -> None:
        document = self._get_coordinate_document()
        current = document.get(resolution, {})
        preserved = {
            name: value
            for name, value in current.items()
            if self._parse_coordinate(value) is None
        } if isinstance(current, dict) else {}
        preserved.update({
            name: [coordinate.x, coordinate.y]
            for name, coordinate in coordinates.items()
        })
        document[resolution] = preserved
        self._write_json(COORDINATES_FILE, document)

    def load_timing_tasks(self) -> tuple[int, dict[int, TimingTask]]:
        data = self._read_json(TIMING_TASKS_FILE, dict)
        self._timing_extras = {
            key: value for key, value in data.items()
            if key not in {"task_counter", "tasks"}
        }
        tasks: dict[int, TimingTask] = {}
        raw_tasks = data.get("tasks", {})
        if not isinstance(raw_tasks, dict):
            raise ConfigReadError(f"{TIMING_TASKS_FILE} 的 tasks 必须是对象")
        for raw_id, raw_task in raw_tasks.items():
            if not isinstance(raw_task, dict):
                continue
            try:
                task_id = int(raw_id)
            except (TypeError, ValueError):
                continue
            tasks[task_id] = timing_task_from_dict(raw_task, task_id)
        return _safe_counter(data.get("task_counter")), tasks

    def save_timing_tasks(self, counter: int, tasks: dict[int, TimingTask]) -> None:
        data = dict(self._timing_extras)
        data.update({
            "task_counter": counter,
            "tasks": {
                str(task_id): timing_task_to_dict(task)
                for task_id, task in tasks.items()
            },
        })
        self._write_json(TIMING_TASKS_FILE, data)

    def load_reforge_tasks(self) -> ReforgeTasksLoadResult:
        data = self._read_json(REFORGE_TASKS_FILE, dict)
        self._reforge_extras = {
            key: value for key, value in data.items()
            if key not in {"task_counter", "tasks"}
        }
        raw_tasks = data.get("tasks", {})
        if not isinstance(raw_tasks, dict):
            raise ConfigReadError(f"{REFORGE_TASKS_FILE} 的 tasks 必须是对象")
        tasks: dict[str, ReforgeTask] = {}
        migrated_count = 0
        for task_id, raw_task in raw_tasks.items():
            if not isinstance(raw_task, dict):
                continue
            task = reforge_task_from_dict(raw_task, str(task_id))
            migrated_count += normalize_item_detection_blocks(task)
            tasks[str(task_id)] = task
        backup_path = None
        if migrated_count:
            backup_path = self._backup_for_migration(REFORGE_TASKS_FILE)
        return ReforgeTasksLoadResult(
            counter=_safe_counter(data.get("task_counter")),
            tasks=tasks,
            migrated_item_detection_count=migrated_count,
            migration_backup_path=backup_path,
        )

    def save_reforge_tasks(self, counter: int, tasks: dict[str, ReforgeTask]) -> None:
        data = dict(self._reforge_extras)
        data.update({
            "task_counter": counter,
            "tasks": {
                str(task_id): reforge_task_to_dict(task)
                for task_id, task in tasks.items()
            },
        })
        self._write_json(REFORGE_TASKS_FILE, data)

    def load_default_inventory(self, default: InventoryConfig) -> InventoryConfig:
        data = self._read_json(DEFAULT_INVENTORY_FILE, dict)
        return inventory_config_from_dict(data) or default

    def save_default_inventory(self, config: InventoryConfig) -> None:
        self._write_json(DEFAULT_INVENTORY_FILE, inventory_config_to_dict(config))

    def export_reforge_task(self, path: Path | str, task: ReforgeTask) -> None:
        self._write_path(Path(path), reforge_task_to_dict(task))

    def import_reforge_task(self, path: Path | str) -> ReforgeTask:
        source = Path(path)
        data = self._read_path(source)
        if not validate_reforge_task(data):
            raise ConfigReadError(f"{source.name} 不是有效的洗练任务文件")
        task = reforge_task_from_dict(data, str(data.get("id", "imported")))
        normalize_item_detection_blocks(task)
        return task

    def _backup_for_migration(self, filename: str) -> str:
        source = self.config_dir / filename
        try:
            payload = source.read_bytes()
            digest = hashlib.sha256(payload).hexdigest()[:12]
            backup = source.with_name(
                f"{source.stem}.物品检测块迁移前.{digest}.bak{source.suffix}"
            )
            if not backup.exists():
                with backup.open("xb") as handle:
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.chmod(backup, stat.S_IREAD)
            return str(backup)
        except OSError as exc:
            raise ConfigReadError(f"创建迁移备份失败 {source}: {exc}") from exc

    def _get_coordinate_document(self) -> dict[str, Any]:
        if self._coordinate_document is None:
            self._coordinate_document = self._read_json(COORDINATES_FILE, dict)
        return self._coordinate_document

    def _read_json(
        self,
        filename: str,
        default_factory: Callable[[], dict[str, Any]],
    ) -> dict[str, Any]:
        path = self.config_dir / filename
        if not path.exists():
            return default_factory()
        return self._read_path(path)

    def _read_path(self, path: Path) -> dict[str, Any]:
        try:
            with path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ConfigReadError(f"读取配置失败 {path}: {exc}") from exc
        if not isinstance(data, dict):
            raise ConfigReadError(f"配置根节点必须是对象: {path}")
        return data

    def _write_json(self, filename: str, data: dict[str, Any]) -> None:
        self._write_path(self.config_dir / filename, data)

    def _write_path(self, path: Path, data: dict[str, Any]) -> None:
        temp_path: Path | None = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                newline="\n",
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temp_path = Path(handle.name)
                json.dump(data, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, path)
        except (OSError, TypeError, ValueError) as exc:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
            raise ConfigWriteError(f"写入配置失败 {path}: {exc}") from exc

    @staticmethod
    def _parse_coordinate(value: Any) -> PoeCoordinate | None:
        if not isinstance(value, (list, tuple)) or len(value) != 2:
            return None
        try:
            return PoeCoordinate(int(value[0]), int(value[1]))
        except (TypeError, ValueError):
            return None


def _safe_counter(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0
