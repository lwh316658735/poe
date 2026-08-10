# -*- coding: utf-8 -*-
"""
主程序文件 - 重构后版本
流放之路工具，使用模块化架构
"""
import tkinter as tk
import threading
from pathlib import Path
from tkinter import ttk

# 导入自定义模块
from poe_tool.application.task_manager import TaskManager
from poe_tool.domain.item_parser import DataParser
from poe_tool.infrastructure.hotkey_manager import HotkeyManager
from poe_tool.infrastructure.automation import PyAutoGuiBackend, PyperclipBackend
from poe_tool.infrastructure.config_repository import ConfigRepository
from poe_tool.infrastructure.window_manager import WindowManager
from poe_tool.ui.components import UIComponents
from poe_tool.ui.automation_controller import AutomationController
from poe_tool.ui.coordinate_controller import CoordinateController
from poe_tool.ui.lifecycle_controller import LifecycleController
from poe_tool.ui.reforge_controller import ReforgeController
from poe_tool.ui.settings_controller import SettingsController
from poe_tool.ui.task_editor import TaskEditor
from poe_tool.ui.task_panel import TaskPanel
from poe_tool.ui.task_transfer_controller import TaskTransferController
from poe_tool.ui.window_controller import WindowController
from poe_tool.ui.window_display import show_window_when_ready


class MouseKeyboardSimulator(
    LifecycleController,
    SettingsController,
    AutomationController,
    ReforgeController,
    TaskTransferController,
    CoordinateController,
    WindowController,
):
    def __init__(
        self,
        root: tk.Tk,
        config_dir: Path | None = None,
        enable_global_hotkeys: bool = True,
    ):
        self.root = root
        self.enable_global_hotkeys = enable_global_hotkeys
        self._configure_root()
        self._initialize_services(config_dir)
        self._initialize_state()
        self._create_views()
        self._start_application()

    def _configure_root(self):
        self.root.title("流放之路工具")
        window_width = 880
        window_height = 900
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        center_x = int((screen_width - window_width) / 2)
        center_y = int((screen_height - window_height) / 2)
        self.root.geometry(f"{window_width}x{window_height}+{center_x}+{center_y}")
        self.root.minsize(880, 700)
        try:
            self.root.iconbitmap("game.ico")
        except Exception as e:
            print(f"加载图标失败: {e}")
        style = ttk.Style()
        style.theme_use('clam')

    def _initialize_services(self, config_dir):
        self.data_parser = DataParser()
        self.window_manager = WindowManager()
        self.config_repository = ConfigRepository(config_dir)
        self.task_manager = TaskManager(
            self.data_parser,
            self.window_manager,
            self.update_status,
            config_repository=self.config_repository,
            input_backend=PyAutoGuiBackend(),
            clipboard_backend=PyperclipBackend(),
        )
        self.task_manager.set_ui_update_callback(self.safe_refresh_ui)

    def _initialize_state(self):
        self.last_hotkey_time = {}
        self.hotkey_cooldown = 0.5
        self.continuous_left_clicking = False
        self.continuous_right_clicking = False
        self.left_click_stop_event = threading.Event()
        self.right_click_stop_event = threading.Event()
        self.reforge_start_cancel_event = threading.Event()
        self.left_hotkey_registered = False
        self.reforge_starting = False
        self.right_hotkey_registered = False
        self.current_left_hotkey = "f1"
        self.current_right_hotkey = "f2"
        self.task_control_hotkey_registered = False
        self.current_task_control_hotkey = ""
        self.reforge_hotkey_registered = False
        self.current_reforge_hotkey = ""
        self.collect_hotkey_registered = False
        self.current_collect_hotkey = ""
        self.selected_reforge_task_id = None
        self.execution_steps = []
        self.edit_window = None
        self.coordinate_timer = None
        self.panel_hotkeys_registered = False

    def _ui_callbacks(self):
        return {
            'add_task': self.add_task,
            'delete_selected_task': self.delete_selected_task,
            'clear_all_tasks': self.clear_all_tasks,
            'toggle_task_active_state': self.toggle_task_active_state,
            'add_reforge_task': self.add_reforge_task,
            'edit_selected_task': self.edit_selected_task,
            'start_selected_task': self.start_selected_task,
            'delete_selected_reforge_task': self.delete_selected_reforge_task,
            'copy_selected_reforge_task': self.copy_selected_reforge_task,
            'stop_current_task': self.stop_current_task,
            'item_tree_double_click': self.item_tree_double_click,
            'update_status': self.update_status,
            'edit_reforge_task_double_click': self.edit_reforge_task_double_click,
            'set_log_level': self.set_log_level_from_ui,
            'update_startup_delay': self.update_startup_delay,
            'toggle_timing_task_poe_guard': self.toggle_timing_task_poe_guard,
            'toggle_window_topmost': self.toggle_window_topmost,
            'apply_hotkey': self.apply_hotkey,
            'cancel_hotkey': self.cancel_hotkey,
            'export_reforge_task': self.export_reforge_task,
            'import_reforge_task': self.import_reforge_task,
            'add_item_coordinate': self.add_item_coordinate,
            'add_item_subitem': self.add_item_subitem,
            'delete_selected_item': self.delete_selected_item,
            'create_process': self.create_process,
            'toggle_task_panel': self.toggle_task_panel,
            'auto_save_bag_defaults': self.auto_save_bag_defaults,
            'sync_task_panel_selection': self.sync_task_panel_selection,
            'clear_task_panel_selection': self.clear_task_panel_selection,
        }

    def _create_views(self):
        self.ui_callbacks = self._ui_callbacks()
        self.ui = UIComponents(self.root, self.ui_callbacks)
        self.task_panel = TaskPanel(self.root, self.task_manager, self.ui, self.update_status)
        self.task_panel.sync_callback = self.sync_main_ui_selection
        self.panel_hotkeys_registered = False
        self.hotkey_manager = HotkeyManager(self)
        self.task_editor = TaskEditor(
            self.root,
            self.task_manager,
            self.update_status,
            self.refresh_all_lists,
        )
        self.process_editor = None

    def _start_application(self):
        self.start_coordinate_update()
        self.load_data()
        self.load_bag_defaults()
        self.start_window_monitoring()
        if self.enable_global_hotkeys:
            self.hotkey_manager.auto_register_hotkeys()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    


def run(
    config_dir: Path | None = None,
    *,
    auto_close_ms: int | None = None,
    enable_global_hotkeys: bool = True,
) -> None:
    """组装并运行应用；测试可注入隔离的配置目录。"""
    root = tk.Tk()
    root.withdraw()
    app = MouseKeyboardSimulator(
        root,
        config_dir=config_dir,
        enable_global_hotkeys=enable_global_hotkeys,
    )
    if auto_close_ms is not None:
        root.after(auto_close_ms, app.on_closing)
    show_window_when_ready(root)
    root.mainloop()
