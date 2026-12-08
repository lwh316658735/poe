# -*- coding: utf-8 -*-
"""POE 工具的权威领域模型及 JSON 边界转换。"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class StepType(str, Enum):
    DELAY = "delay"
    MOUSE_MOVE = "mouse_move"
    CLICK = "click"
    KEYBOARD = "keyboard"
    LOOP_START = "loop_start"
    LOOP_END = "loop_end"
    REFORGE_ITEM = "reforge_item"
    PLACE_ITEM = "place_item"
    BACKPACK_POSITION = "backpack_position"
    ITEM_DETECTION = "item_detection"
    ITEM_DETECTION_END = "item_detection_end"
    MOVE_CELL = "move_cell"
    MOVE_TO_BAG_INDEX = "move_to_bag_index"
    REFERENCE_TASK = "reference_task"


class ClickType(str, Enum):
    LEFT = "左键点击"
    RIGHT = "右键点击"
    MIDDLE = "中键点击"


class KeyboardAction(str, Enum):
    PRESS = "press"
    KEY_DOWN = "keydown"
    KEY_UP = "keyup"


class MouseMoveType(str, Enum):
    ITEM = "item"
    COORDINATE = "coordinate"


DEFAULT_STEP_TYPES = [step_type.value for step_type in StepType]
DEFAULT_CLICK_TYPES = [click_type.value for click_type in ClickType]
DEFAULT_KEYBOARD_ACTIONS = ["完整按键 (按下+松开)", "按下并保持", "松开按键"]
KEYBOARD_ACTION_MAPPING = {
    "完整按键 (按下+松开)": KeyboardAction.PRESS.value,
    "按下并保持": KeyboardAction.KEY_DOWN.value,
    "松开按键": KeyboardAction.KEY_UP.value,
}
KEYBOARD_ACTION_REVERSE_MAPPING = {
    value: key for key, value in KEYBOARD_ACTION_MAPPING.items()
}
ITEM_DETECTION_BLOCK_VERSION_KEY = "item_detection_block_version"
ITEM_DETECTION_BLOCK_VERSION = 1
DEFAULT_START_POSITION = (0, 0)


@dataclass(slots=True)
class ExecutionStep:
    step: int
    type: str
    params: dict[str, Any]
    description: str
    enabled: bool = True
    extra_fields: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True)
class InventoryConfig:
    cell_size: int = 30
    width: int = 12
    height: int = 5
    first_slot_x: int = -1
    first_slot_y: int = -1
    extra_fields: dict[str, Any] = field(default_factory=dict, repr=False)

    def get(self, key: str, default: Any = None) -> Any:
        if key in INVENTORY_FIELDS:
            return getattr(self, key)
        return self.extra_fields.get(key, default)

    def __getitem__(self, key: str) -> Any:
        marker = object()
        value = self.get(key, marker)
        if value is marker:
            raise KeyError(key)
        return value

    def __setitem__(self, key: str, value: Any) -> None:
        if key in INVENTORY_FIELDS:
            setattr(self, key, value)
        else:
            self.extra_fields[key] = value


@dataclass(slots=True)
class ReforgeTask:
    id: str
    name: str
    loop_count: int
    interval: float
    execution_steps: list[ExecutionStep]
    description: str = ""
    created_time: str | None = None
    modified_time: str | None = None
    is_running: bool = False
    resolution: str | None = None
    inventory_config: InventoryConfig | None = None
    start_position: tuple[int, int] = DEFAULT_START_POSITION
    last_start_error: str | None = None
    is_subtask: bool = False
    extra_fields: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True)
class ReforgeTasksLoadResult:
    counter: int
    tasks: dict[str, ReforgeTask]
    migrated_item_detection_count: int = 0
    migration_backup_path: str | None = None


@dataclass(slots=True)
class PoeCoordinate:
    x: int
    y: int

    def __iter__(self):
        yield self.x
        yield self.y

    def __getitem__(self, index: int) -> int:
        return (self.x, self.y)[index]


ItemCoordinate = PoeCoordinate


@dataclass(slots=True)
class TimingTask:
    id: int
    key: str
    interval: int
    active: bool = True
    status: str = "已停止"
    running: bool = False
    thread: Any = field(default=None, repr=False, compare=False)
    extra_fields: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(slots=True)
class AppSettings:
    log_level: int = 3
    window_topmost: bool = False
    left_hotkey: str = "f1"
    right_hotkey: str = "f2"
    task_control_hotkey: str = ""
    reforge_hotkey: str = ""
    coord_hotkey: str = ""
    collect_hotkey: str = ""
    show_task_panel: bool = True
    task_panel_x: int = 10
    task_panel_y: int = 10
    task_startup_delay: int = 500
    timing_task_requires_poe_foreground: bool = True
    extra_fields: dict[str, Any] = field(default_factory=dict, repr=False)

    def get(self, key: str, default: Any = None) -> Any:
        if hasattr(self, key):
            return getattr(self, key)
        return self.extra_fields.get(key, default)

    def __getitem__(self, key: str) -> Any:
        marker = object()
        value = self.get(key, marker)
        if value is marker:
            raise KeyError(key)
        return value

    def __setitem__(self, key: str, value: Any) -> None:
        if key in APP_SETTINGS_FIELDS:
            setattr(self, key, value)
        else:
            self.extra_fields[key] = value

    def update(self, values: dict[str, Any]) -> None:
        for key, value in values.items():
            self[key] = value


@dataclass
class ItemInfo:
    category: str | None = None
    rarity: str | None = None
    name: str | None = None
    base_name: str | None = None
    item_level: int | None = None
    quality: int | None = None
    identified: bool = True
    corrupted: bool = False
    properties: list[str] = field(default_factory=list)
    requirements: dict[str, Any] = field(default_factory=dict)
    prefixes: list[dict[str, Any]] = field(default_factory=list)
    suffixes: list[dict[str, Any]] = field(default_factory=list)
    enchants: list[str] = field(default_factory=list)
    implicits: list[str] = field(default_factory=list)
    tier: int | None = None
    monster_level: int | None = None
    item_quantity: int | None = None
    item_rarity: int | None = None
    pack_size: int | None = None
    more_maps: int | None = None
    more_scarabs: int | None = None
    more_currency: int | None = None
    more_threads: int | None = None
    sockets: str | None = None
    links: int | None = None
    durability: int | None = None
    physical_damage: str | None = None
    elemental_damage: str | None = None
    fire_damage: str | None = None
    cold_damage: str | None = None
    lightning_damage: str | None = None
    chaos_damage: str | None = None
    attack_speed: float | None = None
    critical_chance: float | None = None
    weapon_range: int | None = None
    armor: int | None = None
    evasion: int | None = None
    energy_shield: int | None = None
    block_chance: int | None = None
    weapon_type: str | None = None
    stack_size: int | None = None


APP_SETTINGS_FIELDS = {
    "log_level",
    "window_topmost",
    "left_hotkey",
    "right_hotkey",
    "task_control_hotkey",
    "reforge_hotkey",
    "coord_hotkey",
    "collect_hotkey",
    "show_task_panel",
    "task_panel_x",
    "task_panel_y",
    "task_startup_delay",
    "timing_task_requires_poe_foreground",
}
STEP_FIELDS = {"step", "type", "params", "description", "enabled"}
INVENTORY_FIELDS = {
    "cell_size", "width", "height", "first_slot_x", "first_slot_y"
}
REFORGE_TASK_FIELDS = {
    "id", "name", "loop_count", "interval", "execution_steps", "description",
    "created_time", "modified_time", "status", "running", "resolution",
    "inventory_config", "start_position", "is_subtask",
}
TIMING_TASK_FIELDS = {"id", "key", "interval", "active", "status", "running"}


def _extras(data: dict[str, Any], known_fields: set[str]) -> dict[str, Any]:
    return {key: value for key, value in data.items() if key not in known_fields}


def create_execution_step(
    step_num: int,
    step_type: str,
    params: dict[str, Any],
    description: str,
    enabled: bool = True,
) -> ExecutionStep:
    return ExecutionStep(step_num, step_type, params, description, enabled)


def execution_step_from_dict(data: dict[str, Any]) -> ExecutionStep:
    return ExecutionStep(
        step=int(data.get("step", 0)),
        type=str(data.get("type", "")),
        params=dict(data.get("params") or {}),
        description=str(data.get("description", "")),
        enabled=bool(data.get("enabled", True)),
        extra_fields=_extras(data, STEP_FIELDS),
    )


def execution_step_to_dict(step: ExecutionStep) -> dict[str, Any]:
    data = dict(step.extra_fields)
    data.update({
        "step": step.step,
        "type": step.type,
        "params": dict(step.params),
        "description": step.description,
        "enabled": step.enabled,
    })
    return data


def inventory_config_from_dict(data: dict[str, Any] | None) -> InventoryConfig | None:
    if not data:
        return None
    return InventoryConfig(
        cell_size=_bounded_int(data.get("cell_size"), 30, 20, 100),
        width=_bounded_int(data.get("width"), 12, 1, 20),
        height=_bounded_int(data.get("height"), 5, 1, 20),
        first_slot_x=_safe_int(data.get("first_slot_x"), -1),
        first_slot_y=_safe_int(data.get("first_slot_y"), -1),
        extra_fields=_extras(data, INVENTORY_FIELDS),
    )


def inventory_config_to_dict(config: InventoryConfig) -> dict[str, Any]:
    data = dict(config.extra_fields)
    data.update({
        "cell_size": config.cell_size,
        "width": config.width,
        "height": config.height,
        "first_slot_x": config.first_slot_x,
        "first_slot_y": config.first_slot_y,
    })
    return data


def create_reforge_task(
    task_id: str,
    name: str,
    loop_count: int,
    interval: float,
    execution_steps: list[ExecutionStep] | None = None,
    description: str = "",
    resolution: str | None = None,
    inventory_config: InventoryConfig | None = None,
    is_subtask: bool = False,
) -> ReforgeTask:
    return ReforgeTask(
        id=task_id,
        name=name,
        loop_count=loop_count,
        interval=interval,
        execution_steps=execution_steps or [],
        description=description,
        is_subtask=is_subtask,
        resolution=resolution,
        inventory_config=inventory_config,
    )


def normalize_item_detection_blocks(task: ReforgeTask) -> int:
    """将旧单步物品检测转换为不包含子步骤的条件块。"""
    normalized: list[ExecutionStep] = []
    migrated_count = 0
    for step in task.execution_steps:
        normalized.append(step)
        if not _is_legacy_item_detection(step):
            continue
        step.params = dict(step.params)
        step.params[ITEM_DETECTION_BLOCK_VERSION_KEY] = ITEM_DETECTION_BLOCK_VERSION
        step.description = "物品检测（检测到物品时执行内部步骤）"
        normalized.append(ExecutionStep(
            step=0,
            type=StepType.ITEM_DETECTION_END.value,
            params={},
            description="结束物品检测",
            enabled=step.enabled,
        ))
        migrated_count += 1
    if migrated_count:
        task.execution_steps = normalized
        for step_number, step in enumerate(task.execution_steps, start=1):
            step.step = step_number
    return migrated_count


def _is_legacy_item_detection(step: ExecutionStep) -> bool:
    if step.type != StepType.ITEM_DETECTION.value:
        return False
    version = _safe_int(step.params.get(ITEM_DETECTION_BLOCK_VERSION_KEY), 0)
    return version < ITEM_DETECTION_BLOCK_VERSION


def reforge_task_from_dict(data: dict[str, Any], fallback_id: str) -> ReforgeTask:
    task_id = str(data.get("id", fallback_id))
    start_position = _start_position_from_value(data.get("start_position"))
    return ReforgeTask(
        id=task_id,
        name=str(data.get("name", "")),
        loop_count=_safe_int(data.get("loop_count"), 1),
        interval=_safe_float(data.get("interval"), 0.0),
        execution_steps=[
            execution_step_from_dict(step)
            for step in data.get("execution_steps", [])
            if isinstance(step, dict)
        ],
        description=str(data.get("description", "")),
        is_subtask=bool(data.get("is_subtask", False)),
        created_time=data.get("created_time"),
        modified_time=data.get("modified_time"),
        resolution=data.get("resolution"),
        inventory_config=inventory_config_from_dict(data.get("inventory_config")),
        start_position=start_position,
        extra_fields=_extras(data, REFORGE_TASK_FIELDS),
    )


def reforge_task_to_dict(task: ReforgeTask) -> dict[str, Any]:
    data = dict(task.extra_fields)
    data.update({
        "id": task.id,
        "name": task.name,
        "description": task.description,
        "is_subtask": task.is_subtask,
        "loop_count": task.loop_count,
        "interval": task.interval,
        "status": "已停止",
        "running": False,
        "execution_steps": [execution_step_to_dict(step) for step in task.execution_steps],
        "resolution": task.resolution,
        "inventory_config": (
            inventory_config_to_dict(task.inventory_config)
            if task.inventory_config else None
        ),
        "start_position": list(task.start_position or DEFAULT_START_POSITION),
    })
    if task.created_time is not None:
        data["created_time"] = task.created_time
    if task.modified_time is not None:
        data["modified_time"] = task.modified_time
    return data


def _start_position_from_value(value: Any) -> tuple[int, int]:
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        return DEFAULT_START_POSITION
    try:
        return int(value[0]), int(value[1])
    except (TypeError, ValueError):
        return DEFAULT_START_POSITION


def timing_task_from_dict(data: dict[str, Any], fallback_id: int) -> TimingTask:
    return TimingTask(
        id=_safe_int(data.get("id"), fallback_id),
        key=str(data.get("key", "")),
        interval=_safe_int(data.get("interval"), 50),
        active=bool(data.get("active", True)),
        extra_fields=_extras(data, TIMING_TASK_FIELDS),
    )


def timing_task_to_dict(task: TimingTask) -> dict[str, Any]:
    data = dict(task.extra_fields)
    data.update({
        "id": task.id,
        "key": task.key,
        "interval": task.interval,
        "active": task.active,
        "status": "已停止",
        "running": False,
    })
    return data


def app_settings_from_dict(data: dict[str, Any]) -> AppSettings:
    settings = AppSettings(extra_fields=_extras(data, APP_SETTINGS_FIELDS))
    for key in APP_SETTINGS_FIELDS:
        if key in data:
            setattr(settings, key, data[key])
    return settings


def app_settings_to_dict(settings: AppSettings) -> dict[str, Any]:
    data = dict(settings.extra_fields)
    data.update({key: getattr(settings, key) for key in APP_SETTINGS_FIELDS})
    return data


def create_item_info(category: str | None = None) -> ItemInfo:
    return ItemInfo(category=category)


def validate_execution_step(step_data: dict[str, Any]) -> bool:
    if not {"step", "type", "params", "description"}.issubset(step_data):
        return False
    if step_data["type"] not in DEFAULT_STEP_TYPES:
        return False
    return isinstance(step_data["params"], dict)


def validate_reforge_task(task_data: dict[str, Any]) -> bool:
    required = {"id", "name", "loop_count", "interval", "execution_steps"}
    if not required.issubset(task_data):
        return False
    return all(validate_execution_step(step) for step in task_data["execution_steps"])


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _bounded_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    parsed = _safe_int(value, default)
    return parsed if minimum <= parsed <= maximum else default
