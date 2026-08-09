# -*- coding: utf-8 -*-
"""
任务管理模块
负责定时任务和洗练任务的管理、执行等功能
"""
import threading
from typing import Callable

from poe_tool.domain.models import (
    AppSettings,
    InventoryConfig,
    PoeCoordinate,
    ReforgeTask,
    TimingTask,
)
from poe_tool.application.ports import ConfigRepositoryProtocol
from poe_tool.application.execution_control import interruptible_wait
from poe_tool.application.sequence_executor import StepSequenceExecutor
from poe_tool.application.step_handler_registry import StepHandlerRegistry
from poe_tool.application.item_quantity_service import ItemQuantityService
from poe_tool.application.execution_runtime import ExecutionRuntime
from poe_tool.application.reforge_task_catalog import ReforgeTaskCatalog
from poe_tool.application.reforge_task_runner import ReforgeTaskRunner
from poe_tool.application.task_configuration_service import TaskConfigurationService
from poe_tool.application.timing_task_service import TimingTaskService


class TaskManager:
    """任务管理器类，负责任务的创建、执行、保存等"""
    
    def __init__(
        self,
        data_parser,
        window_manager,
        update_status_callback: Callable[[str], None],
        config_repository: ConfigRepositoryProtocol,
        input_backend,
        clipboard_backend,
    ):
        self.data_parser = data_parser
        self.window_manager = window_manager
        self.update_status = update_status_callback
        self.config_repository = config_repository
        self.input_backend = input_backend
        self.clipboard_backend = clipboard_backend
        self._initialize_execution_services()
        self._initialize_runtime_state()
        self.load_app_settings()

    def _initialize_execution_services(self):
        self._execution_local = threading.local()
        self._timing_stop_events: dict[int, threading.Event] = {}
        self._reforge_stop_event: threading.Event | None = None
        self._reforge_thread: threading.Thread | None = None
        self._ui_update_callback: Callable[[], None] | None = None
        self.sequence_executor = StepSequenceExecutor(
            log_info=self.log_info,
            log_debug=self.log_debug,
            log_warning=self.log_warning,
            wait=self.wait_interruptibly,
        )
        self.step_handlers = StepHandlerRegistry(self)
        self.configuration_service = TaskConfigurationService(self)
        self.timing_service = TimingTaskService(self)
        self.reforge_catalog = ReforgeTaskCatalog(self)
        self.reforge_runner = ReforgeTaskRunner(self)
        self.item_quantity_service = ItemQuantityService(self)
        self.execution_runtime = ExecutionRuntime(self)

    def _initialize_runtime_state(self):
        self.log_level = 3
        self.data_parser.log_enabled = True
        self.app_settings = AppSettings()
        self.tasks: dict[int, TimingTask] = {}
        self.task_counter = 0
        self.running_tasks: dict[int, threading.Thread] = {}
        self.reforge_tasks: dict[str, ReforgeTask] = {}
        self.reforge_task_counter = 0
        self.current_running_task: str | None = None
        self.pressed_keys: set[str] = set()
        self.item_coordinates: dict[str, PoeCoordinate] = {}
        self.current_resolution: str | None = None
        self.default_inventory_config = InventoryConfig()
        self.current_cell_row = 0
        self.current_cell_col = 0
        
    def log(self, message, level=3):
        """智能日志输出"""
        if self.log_level >= level:
            self.update_status(message)
    
    def log_error(self, message):
        """错误日志 (级别1)"""
        self.log(message, 1)
    
    def log_warning(self, message):
        """警告日志 (级别2)"""
        self.log(message, 2)
    
    def log_info(self, message):
        """信息日志 (级别3)"""
        self.log(message, 3)
    
    def log_debug(self, message):
        """调试日志 (级别4)"""
        self.log(message, 4)

    def set_ui_update_callback(self, callback: Callable[[], None] | None) -> None:
        self._ui_update_callback = callback

    def _notify_ui(self) -> None:
        if self._ui_update_callback is not None:
            self._ui_update_callback()

    def wait_interruptibly(self, seconds: float) -> None:
        stop_event = getattr(self._execution_local, "stop_event", None)
        if stop_event is None:
            stop_event = threading.Event()
        interruptible_wait(stop_event, seconds)
    
    def set_log_level(self, level):
        return self.configuration_service.set_log_level(level)

    def save_app_settings(self):
        return self.configuration_service.save_app_settings()

    def load_app_settings(self):
        return self.configuration_service.load_app_settings()

    def load_item_coordinates(self):
        return self.configuration_service.load_item_coordinates()

    def initialize_default_items_for_resolution(self, resolution):
        return self.configuration_service.initialize_default_items_for_resolution(resolution)

    def save_item_coordinates(self):
        return self.configuration_service.save_item_coordinates()
    def add_task(self, key, interval, active=True):
        return self.timing_service.add_task(key, interval, active)

    def delete_task(self, task_id):
        return self.timing_service.delete_task(task_id)

    def clear_all_tasks(self):
        return self.timing_service.clear_all_tasks()

    def start_all_active_tasks(self):
        return self.timing_service.start_all_active_tasks()

    def stop_all_tasks(self):
        return self.timing_service.stop_all_tasks()

    def start_task(self, task_id):
        return self.timing_service.start_task(task_id)

    def stop_task(self, task_id):
        return self.timing_service.stop_task(task_id)

    def task_worker(self, task_id):
        return self.timing_service.task_worker(task_id)

    def toggle_task_active_state(self, task_id):
        return self.timing_service.toggle_task_active_state(task_id)

    def save_tasks(self):
        return self.timing_service.save_tasks()

    def load_tasks(self):
        return self.timing_service.load_tasks()
    def add_reforge_task(
        self,
        name: str,
        loop_count: int,
        interval: float,
        execution_steps: list[dict],
        description: str = "",
        is_subtask: bool = False,
    ) -> str:
        return self.reforge_catalog.add_reforge_task(
            name,
            loop_count,
            interval,
            execution_steps,
            description,
            is_subtask,
        )

    def set_reforge_task_subtask(self, task_id: str, is_subtask: bool) -> bool:
        return self.reforge_catalog.set_reforge_task_subtask(task_id, is_subtask)

    def can_edit_reforge_task(self, task_id: str) -> tuple[bool, str | None]:
        return self.reforge_catalog.can_edit_reforge_task(task_id)

    def delete_reforge_task(self, task_id):
        return self.reforge_catalog.delete_reforge_task(task_id)

    def generate_task_id(self):
        return self.reforge_catalog.generate_task_id()
    def start_reforge_task(self, task_id):
        return self.reforge_runner.start_reforge_task(task_id)

    def check_task_resolution_compatibility(self, task):
        return self.reforge_runner.check_task_resolution_compatibility(task)

    def stop_reforge_task(self, task_id):
        return self.reforge_runner.stop_reforge_task(task_id)

    def reforge_task_worker(self, task_id, stop_event):
        return self.reforge_runner.reforge_task_worker(task_id, stop_event)
    def save_reforge_tasks(self):
        return self.reforge_catalog.save_reforge_tasks()

    def load_reforge_tasks(self):
        return self.reforge_catalog.load_reforge_tasks()
    def check_poe_window_before_execution(self, check_mouse_position=True):
        return self.execution_runtime.check_poe_window_before_execution(
            check_mouse_position
        )
    def validate_task_coordinates(self, execution_steps, task=None):
        return self.configuration_service.validate_task_coordinates(execution_steps, task)
    def execute_step(self, step_type, params, in_loop=False):
        return self.execution_runtime.execute_step(step_type, params, in_loop)

    def execute_reference_task(self, params):
        return self.execution_runtime.execute_reference_task(params)

    def calculate_backpack_position(self, grid_position):
        return self.execution_runtime.calculate_backpack_position(grid_position)

    def normalize_key_name(self, key):
        return self.execution_runtime.normalize_key_name(key)

    def release_all_pressed_keys(self):
        return self.execution_runtime.release_all_pressed_keys()

    def execute_steps_with_loops(self, execution_steps, task):
        return self.execution_runtime.execute_steps_with_loops(execution_steps, task)

    def check_item_quantity_with_subitems(self, item_name):
        return self.item_quantity_service.check_item_quantity_with_subitems(item_name)

    def get_item_subitems(self, parent_item_name):
        return self.item_quantity_service.get_item_subitems(parent_item_name)

    def update_item_coordinates(self, item_name, new_x, new_y):
        return self.item_quantity_service.update_item_coordinates(item_name, new_x, new_y)

    def check_item_quantity(self):
        return self.item_quantity_service.check_item_quantity()

    def parse_item_quantity(self, clipboard_data):
        return self.item_quantity_service.parse_item_quantity(clipboard_data)
