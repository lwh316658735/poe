# -*- coding: utf-8 -*-
"""
UI组件模块
负责创建和管理用户界面组件
"""
import tkinter as tk
from poe_tool.infrastructure.lazy_module import LazyModule
from poe_tool.ui.context_menus import ContextMenusMixin
from poe_tool.ui.hotkey_capture_view import HotkeyCaptureViewMixin
from poe_tool.ui.item_list_view import ItemListViewMixin
from poe_tool.ui.list_views import ListViewsMixin
from poe_tool.ui.main_tab_layouts import MainTabLayoutsMixin
from poe_tool.ui.reforge_tab_layouts import ReforgeTabLayoutsMixin
from poe_tool.ui.settings_tab_layouts import SettingsTabLayoutsMixin
from poe_tool.ui.status_log_view import StatusLogViewMixin


keyboard = LazyModule("keyboard")


class UIComponents(
    MainTabLayoutsMixin,
    ReforgeTabLayoutsMixin,
    SettingsTabLayoutsMixin,
    StatusLogViewMixin,
    HotkeyCaptureViewMixin,
    ListViewsMixin,
    ItemListViewMixin,
    ContextMenusMixin,
):
    """UI组件类，负责创建各种界面组件"""
    
    def __init__(self, root, callbacks):
        self.root = root
        self.callbacks = callbacks
        
        # 快捷键捕获相关
        self.capturing_hotkey = False
        self.current_capture_var = None
        self.current_capture_entry = None
        self.captured_keys = set()
        self.capture_hook = None
        self.original_hotkey_value = None
        
        # 当前运行任务变量
        self.current_running_task_var = tk.StringVar(value="无")
        
        # 创建主界面
        self.create_main_widgets()
    
