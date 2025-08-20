# -*- coding: utf-8 -*-
"""
主程序文件 - 重构后版本
流放之路工具，使用模块化架构
"""
import tkinter as tk
from tkinter import ttk, messagebox
import pyautogui
import threading
import time
import os
import keyboard
import ctypes
from ctypes import wintypes

# 设置pyautogui参数以提高点击速度
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0  # 取消自动延时，使用我们自己的间隔控制

# 任务面板快捷键相关
PANEL_HOTKEY_UP = 'ctrl+up'
PANEL_HOTKEY_DOWN = 'ctrl+down'

# 导入自定义模块
from data_parser import DataParser
from window_manager import WindowManager
from task_manager import TaskManager
from ui_components import UIComponents
from task_editor import TaskEditor
from data_structures import ReforgeTask, ExecutionStep
from hotkey_manager import HotkeyManager
from process_editor import ProcessEditor
from task_panel import TaskPanel


class MouseKeyboardSimulator:
    def __init__(self, root):
        self.root = root
        self.root.title("流放之路工具")
        
        # 设置窗口大小
        window_width = 880
        window_height = 900
        
        # 获取屏幕尺寸
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        
        # 计算窗口居中位置
        center_x = int((screen_width - window_width) / 2)
        center_y = int((screen_height - window_height) / 2)
        
        # 设置窗口大小和位置（居中显示）
        self.root.geometry(f"{window_width}x{window_height}+{center_x}+{center_y}")
        self.root.minsize(880, 700)
        
        # 设置窗口图标
        try:
            self.root.iconbitmap("game.ico")
        except Exception as e:
            print(f"加载图标失败: {e}")
        
        # 设置界面风格
        style = ttk.Style()
        style.theme_use('clam')
        
        # 初始化各个模块
        self.data_parser = DataParser()
        self.window_manager = WindowManager()
        self.task_manager = TaskManager(
            self.data_parser,
            self.window_manager,
            self.update_status
        )
        
        # 设置UI更新回调
        self.task_manager._ui_update_callback = self.safe_refresh_ui
        
        # 快捷键防抖动机制
        self.last_hotkey_time = {}  # 记录每个快捷键最后按下的时间
        self.hotkey_cooldown = 0.5  # 快捷键冷却时间（秒）
        
        # 连续点击控制变量
        self.continuous_left_clicking = False
        self.continuous_right_clicking = False
        self.left_hotkey_registered = False
        self.reforge_starting = False  # 任务启动状态
        self.right_hotkey_registered = False
        self.current_left_hotkey = "f1"
        self.current_right_hotkey = "f2"
        
        # 快捷键相关
        self.task_control_hotkey_registered = False
        self.current_task_control_hotkey = ""

        self.reforge_hotkey_registered = False
        self.current_reforge_hotkey = ""
        self.collect_hotkey_registered = False
        self.current_collect_hotkey = ""
        
        # 任务相关
        self.selected_reforge_task_id = None
        self.execution_steps = []  # 当前编辑的执行步骤
        self.edit_window = None  # 任务编辑窗口
        
        # 鼠标坐标更新定时器
        self.coordinate_timer = None
        self.panel_hotkeys_registered = False
        
        
        # 创建UI界面回调函数字典
        self.ui_callbacks = {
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
            # 已移除全局背包配置相关回调
            # 'save_inventory_config': self.save_inventory_config,
            # 'load_inventory_config': self.load_inventory_config,
            'set_log_level': self.set_log_level_from_ui,
            'update_startup_delay': self.update_startup_delay,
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
        
        # 创建UI组件
        self.ui = UIComponents(root, self.ui_callbacks)
        
        # 创建任务面板
        self.task_panel = TaskPanel(self.root, self.task_manager, self.ui, self.update_status)
        
        # 设置任务面板的同步回调
        self.task_panel.sync_callback = self.sync_main_ui_selection
        
        # 任务面板快捷键状态
        self.panel_hotkeys_registered = False
        
        # 创建快捷键管理器
        self.hotkey_manager = HotkeyManager(self)
        
        # 创建任务编辑器
        self.task_editor = TaskEditor(root, self.task_manager, self.update_status, self.refresh_all_lists)
        
        # 创建流程编辑器
        self.process_editor = ProcessEditor(root)
        
        # 启动坐标更新
        self.start_coordinate_update()
        
        # 加载数据
        self.load_data()
        
        # 加载背包默认配置
        self.load_bag_defaults()
        
        # 启动窗口监控
        self.start_window_monitoring()
        
        # 自动注册所有已配置的快捷键（包括左键）
        self.hotkey_manager.auto_register_hotkeys()
        
        # 设置程序退出处理
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def load_data(self):
        """加载所有数据"""
        # 加载物品坐标
        self.task_manager.load_item_coordinates()
        
        # 已移除全局背包配置加载
        # self.task_manager.load_inventory_config()
        
        # 加载任务数据
        task_count = self.task_manager.load_tasks()
        reforge_task_count = self.task_manager.load_reforge_tasks()
        
        # 刷新UI显示
        self.refresh_all_lists()
        
        # 加载物品列表到UI
        self.load_item_list()
        
        # 已移除全局背包配置UI加载
        # self.load_inventory_config_to_ui()
        
        # 加载日志级别到UI
        self.load_log_level_to_ui()
        
        # 加载窗口设置到UI
        self.load_window_settings_to_ui()
        
        # 加载快捷键配置
        self.hotkey_manager.load_hotkeys_from_config()
        
        if task_count > 0:
            self.update_status(f"已加载 {task_count} 个定时任务")
        if reforge_task_count > 0:
            self.update_status(f"已加载 {reforge_task_count} 个任务")
    
    def refresh_all_lists(self):
        """刷新所有列表显示"""
        try:
            self.ui.refresh_task_list(self.task_manager.tasks)
            self.ui.refresh_reforge_task_list(self.task_manager.reforge_tasks, self.task_manager.window_manager)
            self.ui.refresh_item_list(self.task_manager.item_coordinates)
            # 更新任务面板列表
            self.task_panel.update_panel_task_list()
        except Exception as e:
            print(f"刷新UI列表时出错: {e}")
            # 尝试单独刷新每个列表
            try:
                self.ui.refresh_task_list(self.task_manager.tasks)
            except Exception as task_error:
                print(f"刷新任务列表失败: {task_error}")
            
            try:
                self.ui.refresh_reforge_task_list(self.task_manager.reforge_tasks, self.task_manager.window_manager)
            except Exception as reforge_error:
                print(f"刷新任务列表失败: {reforge_error}")
            
            try:
                self.ui.refresh_item_list(self.task_manager.item_coordinates)
            except Exception as item_error:
                print(f"刷新物品列表失败: {item_error}")
            
            try:
                self.task_panel.update_panel_task_list()
            except Exception as panel_error:
                print(f"刷新任务面板列表失败: {panel_error}")
    
    def register_panel_hotkeys(self):
        """注册任务面板全局快捷键"""
        try:
            if self.panel_hotkeys_registered:
                print("📝 快捷键已经注册，跳过")
                return
            
            print("🚀 开始注册任务面板全局快捷键...")
            
            # 使用keyboard库注册全局快捷键
            keyboard.add_hotkey(PANEL_HOTKEY_UP, self.on_global_panel_up, suppress=False)
            print(f"✅ 已注册 {PANEL_HOTKEY_UP}")
            
            keyboard.add_hotkey(PANEL_HOTKEY_DOWN, self.on_global_panel_down, suppress=False)
            print(f"✅ 已注册 {PANEL_HOTKEY_DOWN}")
            
            self.panel_hotkeys_registered = True
            print("🎉 任务面板全局快捷键注册完成！")
            self.update_status("任务面板全局快捷键已启用 (Ctrl+↑/↓)")
            
        except Exception as e:
            print(f"❌ 注册任务面板快捷键失败: {e}")
            self.update_status(f"注册任务面板快捷键失败: {e}")
    
    def unregister_panel_hotkeys(self):
        """取消注册任务面板全局快捷键"""
        try:
            if hasattr(self, 'panel_hotkeys_registered') and self.panel_hotkeys_registered:
                print("🛑 开始取消注册任务面板快捷键...")
                
                # 使用keyboard库取消注册
                keyboard.remove_hotkey(PANEL_HOTKEY_UP)
                print(f"❌ 已取消注册 {PANEL_HOTKEY_UP}")
                
                keyboard.remove_hotkey(PANEL_HOTKEY_DOWN)
                print(f"❌ 已取消注册 {PANEL_HOTKEY_DOWN}")
                
                self.panel_hotkeys_registered = False
                print("✅ 任务面板全局快捷键已全部取消注册")
                self.update_status("任务面板全局快捷键已禁用")
                
        except Exception as e:
            print(f"❌ 取消注册任务面板快捷键失败: {e}")
    
    
    def on_global_panel_up(self):
        """全局上键事件 - 任务面板向上选择"""


        try:
            # 检查任务面板是否存在且可见
            if (hasattr(self, 'task_panel') and 
                self.task_panel.task_panel_window is not None and 
                self.task_panel.task_panel_window.winfo_exists() and
                self.task_panel.task_panel_window.winfo_viewable()):
                
                print("✅ 任务面板可见，执行向上选择")
                self.task_panel.on_panel_task_up()
            else:
                print("❌ 任务面板不可见，忽略上键操作")
        except Exception as e:
            print(f"全局上键事件处理失败: {e}")
    
    def on_global_panel_down(self):
        """全局下键事件 - 任务面板向下选择"""
        try:
            # 检查任务面板是否存在且可见
            if (hasattr(self, 'task_panel') and 
                self.task_panel.task_panel_window is not None and 
                self.task_panel.task_panel_window.winfo_exists() and
                self.task_panel.task_panel_window.winfo_viewable()):
                
                print("✅ 任务面板可见，执行向下选择")
                self.task_panel.on_panel_task_down()
            else:
                print("❌ 任务面板不可见，忽略下键操作")
        except Exception as e:
            print(f"全局下键事件处理失败: {e}")
    
    def sync_main_ui_selection(self):
        """同步主界面的任务选择"""
        try:
            if (hasattr(self, 'task_panel') and 
                hasattr(self.task_panel, 'panel_selected_index') and
                hasattr(self.task_panel, 'panel_task_listbox')):
                
                # 检查是否有选中的任务
                selected_index = self.task_panel.panel_selected_index
                if selected_index == -1:
                    # 没有选中任务，清除主界面选择
                    self.ui.reforge_task_tree.selection_remove(self.ui.reforge_task_tree.selection())
                    print("🔄 已清除主界面选择")
                    return
                
                # 获取任务面板当前选中的任务名称
                if (self.task_panel.panel_task_listbox.size() > 0 and 
                    0 <= selected_index < self.task_panel.panel_task_listbox.size()):
                    
                    task_text = self.task_panel.panel_task_listbox.get(selected_index)
                    
                    # 去掉状态标识
                    task_name = task_text.replace(" [运行中]", "")
                    
                    # 在主界面的任务列表中选中对应的任务
                    self.select_task_in_main_ui(task_name)
                    print(f"🔄 已同步主界面选择: {task_name}")
                        
        except Exception as e:
            print(f"同步主界面选择失败: {e}")
    
    def select_task_in_main_ui(self, task_name):
        """在主界面的任务列表中选中指定任务"""
        try:
            # 清除当前选择
            self.ui.reforge_task_tree.selection_remove(self.ui.reforge_task_tree.selection())
            
            # 遍历任务列表，找到匹配的任务并选中
            for item in self.ui.reforge_task_tree.get_children():
                item_values = self.ui.reforge_task_tree.item(item, 'values')
                if item_values and str(item_values[0]) == str(task_name):  # 任务名称在第一列
                    self.ui.reforge_task_tree.selection_set(item)
                    self.ui.reforge_task_tree.focus(item)
                    self.ui.reforge_task_tree.see(item)
                    break
                    
        except Exception as e:
            print(f"在主界面选中任务失败: {e}")
    
    def sync_task_panel_selection(self, task_name):
        """同步任务面板的选择（从主界面到任务面板）"""
        try:
            if hasattr(self, 'task_panel') and self.task_panel:
                self.task_panel.select_task_by_name(task_name)
        except Exception as e:
            print(f"同步任务面板选择失败: {e}")
    
    def clear_task_panel_selection(self):
        """清除任务面板的选择"""
        try:
            if hasattr(self, 'task_panel') and self.task_panel:
                self.task_panel.clear_selection()
        except Exception as e:
            print(f"清除任务面板选择失败: {e}")
    
    def safe_refresh_ui(self):
        """线程安全的UI刷新方法"""
        def update_ui():
            # 检查当前运行任务状态
            if self.task_manager.current_running_task is None:
                # 没有运行中的任务，清除UI状态
                self.ui.current_running_task_var.set("无")
                self.update_status("任务执行完成")
            
            # 刷新所有列表
            self.refresh_all_lists()
            
            # 同步任务面板状态
            if hasattr(self, 'task_panel') and self.task_panel:
                self.task_panel.sync_task_panel_status()
        
        # 使用after方法在主线程中执行UI更新
        try:
            if hasattr(self, 'root') and self.root:
                self.root.after(0, update_ui)
        except Exception as e:
            print(f"安全UI刷新失败: {e}")
    
    def toggle_log_level(self):
        """切换日志级别"""
        current_level = self.task_manager.log_level
        # 循环切换: 3(信息) -> 2(警告) -> 1(错误) -> 4(详细) -> 3(信息)
        next_level = {3: 2, 2: 1, 1: 4, 4: 3}.get(current_level, 3)
        self.task_manager.set_log_level(next_level)
    
    def set_log_level(self, level):
        """设置日志级别的快捷方法"""
        self.task_manager.set_log_level(level)
    
    def set_log_level_from_ui(self):
        """从UI设置日志级别"""
        try:
            # 从下拉框文本中提取数字级别
            selected_text = self.ui.log_level_var.get()
            if selected_text and ' - ' in selected_text:
                level = int(selected_text.split(' - ')[0])
            else:
                # 兼容旧的纯数字格式
                level = int(selected_text) if selected_text.isdigit() else 3
            
            self.task_manager.set_log_level(level)
            
            # 根据日志级别控制日志区域显示
            if level == 0:
                # 关闭级别：隐藏日志区域
                self.ui.toggle_log_frame_display(False)
            else:
                # 其他级别：显示日志区域
                self.ui.toggle_log_frame_display(True)
        except Exception as e:
            self.update_status(f"设置日志级别失败: {e}")
    
    def update_startup_delay(self):
        """更新任务启动延迟设置"""
        try:
            delay = int(self.ui.task_startup_delay_var.get())
            # 保存到配置
            self.task_manager.app_settings['task_startup_delay'] = delay
            self.task_manager.save_app_settings()
            self.update_status(f"任务启动延迟已设置为 {delay} 毫秒")
        except Exception as e:
            self.update_status(f"设置启动延迟失败: {e}")
    
    def load_item_list(self):
        """加载物品列表"""
        # 更新UI显示
        self.ui.refresh_item_list(self.task_manager.item_coordinates)
    
    # 已移除load_inventory_config_to_ui方法，因为不再使用全局背包配置
    def load_log_level_to_ui(self):
        """加载日志级别到UI"""
        try:
            current_level = self.task_manager.log_level
            
            # 设置下拉框显示对应的文本
            level_text_map = {
                0: "0 - 关闭",
                1: "1 - 错误", 
                2: "2 - 警告",
                3: "3 - 信息",
                4: "4 - 详细"
            }
            
            display_text = level_text_map.get(current_level, "3 - 信息")
            self.ui.log_level_var.set(display_text)
            
            # 根据当前日志级别设置日志区域显示状态
            if current_level == 0:
                self.ui.toggle_log_frame_display(False)
            else:
                self.ui.toggle_log_frame_display(True)
        except Exception as e:
            print(f"加载日志级别到UI失败: {e}")
    
    def load_window_settings_to_ui(self):
        """加载窗口设置到UI"""
        try:
            # 从TaskManager的app_settings中获取窗口置顶设置
            is_topmost = getattr(self.task_manager, 'app_settings', {}).get('window_topmost', False)
            self.ui.window_topmost_var.set(is_topmost)
            
            # 从TaskManager的app_settings中获取启动延迟设置
            startup_delay = getattr(self.task_manager, 'app_settings', {}).get('task_startup_delay', 500)
            self.ui.task_startup_delay_var.set(str(startup_delay))
            
            # 从TaskManager的app_settings中获取任务面板显示设置
            show_task_panel = getattr(self.task_manager, 'app_settings', {}).get('show_task_panel', True)
            self.ui.show_task_panel_var.set(show_task_panel)
            
            # 应用窗口置顶设置
            self.root.attributes('-topmost', is_topmost)
            
            # 根据设置显示任务面板
            if show_task_panel:
                # 延迟显示任务面板，确保主窗口已完全加载
                def show_panel_and_register_hotkeys():
                    self.task_panel.show_task_panel()
                    # 注册全局快捷键
                    self.register_panel_hotkeys()
                
                self.root.after(1000, show_panel_and_register_hotkeys)
            
        except Exception as e:
            print(f"加载窗口设置到UI失败: {e}")
    
    def start_coordinate_update(self):
        """启动坐标更新定时器"""
        def update_coordinates():
            try:
                # 获取鼠标坐标
                x, y = pyautogui.position()
                
                # 更新POE坐标到状态栏
                self.window_manager.update_poe_coordinates(x, y, self.ui.poe_coord_var)
                
            except Exception as e:
                pass
            
            # 继续定时更新
            self.coordinate_timer = self.root.after(100, update_coordinates)
        
        update_coordinates()
    
    def stop_coordinate_update(self):
        """停止坐标更新定时器"""
        if self.coordinate_timer:
            self.root.after_cancel(self.coordinate_timer)
            self.coordinate_timer = None
    
    def start_window_monitoring(self):
        """启动POE窗口监控"""
        # 注册窗口变化回调函数
        self.window_manager.register_window_change_callback(self.on_window_changed)
        
        # 启动定时检查窗口状态
        self.window_monitor_timer = None
        self.start_window_monitor_timer()
        
        self.update_status("已启动POE窗口监控")
    
    def start_window_monitor_timer(self):
        """启动窗口监控定时器"""
        def check_window():
            try:
                # 检查窗口变化
                self.window_manager.check_window_changes()
            except Exception as e:
                print(f"窗口监控检查出错: {e}")
            
            # 每2秒检查一次窗口状态
            self.window_monitor_timer = self.root.after(2000, check_window)
        
        check_window()
    
    def stop_window_monitoring(self):
        """停止窗口监控"""
        if hasattr(self, 'window_monitor_timer') and self.window_monitor_timer:
            self.root.after_cancel(self.window_monitor_timer)
            self.window_monitor_timer = None
        
        # 取消注册回调函数
        self.window_manager.unregister_window_change_callback(self.on_window_changed)
    
    def on_window_changed(self, change_info):
        """POE窗口变化回调函数"""
        try:
            change_type = change_info.get('type', '')
            message = change_info.get('message', '')
            
            # 显示窗口变化信息
            self.update_status(f"🔄 {message}")
            
            # 根据变化类型执行相应操作
            if change_type in ['window_found', 'size_changed', 'window_changed']:
                # 窗口找到或大小改变时，自动刷新位置设置
                self.refresh_position_settings()
                # 刷新任务列表以更新分辨率匹配状态
                self.refresh_all_lists()
            elif change_type == 'window_lost':
                # 窗口丢失时显示提示
                self.update_status("⚠️ POE窗口已丢失，请检查游戏是否正在运行")
                # 也需要刷新任务列表，因为分辨率可能变为"未知"
                self.refresh_all_lists()
                
        except Exception as e:
            print(f"窗口变化回调函数出错: {e}")
    
    def refresh_position_settings(self):
        """刷新位置设置信息"""
        try:
            # 重新加载适合当前分辨率的物品坐标文件
            self.task_manager.load_item_coordinates()
            
            # 已移除全局背包配置重新加载
            # self.task_manager.load_inventory_config()
            
            # 刷新UI中的物品列表显示
            self.load_item_list()
            
            # 已移除全局背包配置UI刷新
            # self.load_inventory_config_to_ui()
            
            # 获取当前分辨率信息
            width, height = self.window_manager.get_poe_resolution()
            if width and height:
                self.update_status(f"📋 已自动切换到 {width}x{height} 分辨率配置")
            else:
                self.update_status("📋 位置设置已刷新")
                
        except Exception as e:
            print(f"刷新位置设置出错: {e}")
            self.update_status("刷新位置设置时发生错误")
    
    def update_status(self, message):
        """更新状态栏消息"""
        # 更新简要状态（显示最新的一条消息）
        self.ui.status_var.set(message)
        
        # 添加到详细日志区域
        self.ui.append_status_log(message)
        
        #print(f"[状态] {message}")  # 同时输出到控制台
    
    def safe_update_status(self, message):
        """线程安全的状态更新方法"""
        def update():
            self.update_status(message)
        self.root.after(0, update)
    
    def show_topmost_messagebox(self, msg_type, title, message):
        """显示置顶的消息框"""
        # 临时设置主窗口置顶
        was_topmost = self.root.attributes('-topmost')
        self.root.attributes('-topmost', True)
        
        try:
            if msg_type == 'error':
                result = messagebox.showerror(title, message, parent=self.root)
            elif msg_type == 'warning':
                result = messagebox.showwarning(title, message, parent=self.root)
            elif msg_type == 'info':
                result = messagebox.showinfo(title, message, parent=self.root)
            elif msg_type == 'yesno':
                result = messagebox.askyesno(title, message, parent=self.root)
            else:
                result = messagebox.showinfo(title, message, parent=self.root)
        finally:
            # 恢复原来的置顶状态
            self.root.attributes('-topmost', was_topmost)
        
        return result
    
    # =========================== 连续点击功能 ===========================
    
    def get_left_click_interval(self):
        """获取左键点击间隔"""
        try:
            return int(self.ui.left_click_interval_var.get())
        except ValueError:
            return 20
    
    def get_right_click_interval(self):
        """获取右键点击间隔"""
        try:
            return int(self.ui.right_click_interval_var.get())
        except ValueError:
            return 20
    
    
    def start_left_continuous_click(self, e):
        """开始左键连续点击"""
        if not self.continuous_left_clicking:
            # 检查快捷键冷却期（较短的冷却时间，避免误触）
            if not self.check_hotkey_cooldown('left_click'):
                return
            
            # 检查POE窗口状态并提供用户反馈
            is_foreground, message = self.window_manager.is_poe_window_foreground()
            if is_foreground:
                self.update_status("🖱️ 左键连点已启动 (POE窗口在前台)")
            else:
                self.update_status(f"🖱️ 左键连点已启动 (等待POE窗口前台: {message})")
                
            self.continuous_left_clicking = True
            thread = threading.Thread(target=self.left_continuous_click_worker)
            thread.daemon = True
            thread.start()
    
    def stop_left_continuous_click(self, e):
        """停止左键连续点击"""
        if self.continuous_left_clicking:
            self.continuous_left_clicking = False
            self.update_status("🛑 左键连点已停止")
            # 释放Ctrl键
            try:
                pyautogui.keyUp('ctrl')
            except:
                pass
    
    def start_right_continuous_click(self, e):
        """开始右键连续点击"""
        if not self.continuous_right_clicking:
            # 检查快捷键冷却期（较短的冷却时间，避免误触）
            if not self.check_hotkey_cooldown('right_click'):
                return
            
            # 检查POE窗口状态并提供用户反馈
            is_foreground, message = self.window_manager.is_poe_window_foreground()
            if is_foreground:
                self.update_status("🖱️ 右键连点已启动 (POE窗口在前台)")
            else:
                self.update_status(f"🖱️ 右键连点已启动 (等待POE窗口前台: {message})")
                
            self.continuous_right_clicking = True
            thread = threading.Thread(target=self.right_continuous_click_worker)
            thread.daemon = True
            thread.start()
    
    def stop_right_continuous_click(self, e):
        """停止右键连续点击"""
        if self.continuous_right_clicking:
            self.continuous_right_clicking = False
            self.update_status("🛑 右键连点已停止")
    
    def left_continuous_click_worker(self):
        """左键连续点击工作线程"""
        try:
            # 按下Ctrl键并获取间隔
            interval = self.get_left_click_interval()
            pyautogui.keyDown('ctrl')       
            while self.continuous_left_clicking:
                # 检查POE窗口是否在前台
                is_foreground, message = self.window_manager.is_poe_window_foreground()
                if is_foreground:
                    pyautogui.click()
                else:
                    # POE窗口不在前台时，暂停点击但继续循环
                    pass
                time.sleep(interval / 1000.0)
        except Exception as e:
            self.update_status(f"左键连点出错: {str(e)}")
        finally:
            # 确保释放Ctrl键
            try:
                pyautogui.keyUp('ctrl')
            except:
                pass
            self.continuous_left_clicking = False
    
    def right_continuous_click_worker(self):
        """右键连续点击工作线程"""
        try:
            interval = self.get_right_click_interval()
            while self.continuous_right_clicking:
                # 检查POE窗口是否在前台
                is_foreground, message = self.window_manager.is_poe_window_foreground()
                if is_foreground:
                    pyautogui.rightClick()
                else:
                    # POE窗口不在前台时，暂停点击但继续循环
                    pass
                time.sleep(interval / 1000.0)
        except Exception as e:
            self.update_status(f"右键连点出错: {str(e)}")
        finally:
            self.continuous_right_clicking = False
    
    # =========================== 定时任务功能 ===========================
    
    def add_task(self):
        """添加新的定时任务"""
        key = self.ui.task_key_var.get().strip()
        interval_str = self.ui.task_interval_var.get().strip()
        active = self.ui.task_active_var.get()
        
        try:
            interval = int(interval_str)
            task_id = self.task_manager.add_task(key, interval, active)
            self.update_status(f"任务 {task_id} 添加成功")
            
            # 更新UI显示
            self.refresh_all_lists()
            
            # 清空输入框
            self.ui.task_key_var.set("")
            self.ui.task_active_var.set(True)
            
        except ValueError as e:
            self.show_topmost_messagebox("error", "错误", str(e))
    
    def delete_selected_task(self):
        """删除选中的任务"""
        task_id = self.ui.get_selected_task_id()
        if not task_id:
            self.show_topmost_messagebox("warning", "警告", "请先选择要删除的任务")
            return
        
        if self.task_manager.delete_task(task_id):
            self.update_status(f"任务 {task_id} 已删除")
            self.refresh_all_lists()
    
    def clear_all_tasks(self):
        """清空所有任务"""
        if not self.task_manager.tasks:
            self.show_topmost_messagebox("info", "提示", "没有任务需要清空")
            return
        
        if self.show_topmost_messagebox("yesno", "确认", "确定要清空所有任务吗？"):
            self.task_manager.clear_all_tasks()
            self.update_status("所有任务已清空")
            self.refresh_all_lists()
    
    def toggle_task_active_state(self, event):
        """双击切换任务激活状态"""
        task_id = self.ui.get_selected_task_id()
        if not task_id:
            return
        
        active = self.task_manager.toggle_task_active_state(task_id)
        if active is not None:
            active_text = "已激活" if active else "已禁用"
            self.update_status(f"任务 {task_id} {active_text}")
            self.refresh_all_lists()
    
    
    def on_task_control_hotkey_pressed(self, e):
        """处理定时任务控制快捷键按下事件"""
        try:
            # 检查快捷键冷却期
            if not self.check_hotkey_cooldown('task_control'):
                return  # 在冷却期内，忽略此次按键
            
            # 检查当前是否有任务在运行
            running_tasks = [task for task in self.task_manager.tasks.values() if task.get('running', False)]
            
            if running_tasks:
                # 有任务在运行，停止所有任务
                stopped_count = self.task_manager.stop_all_tasks()
                self.update_status(f"已停止 {stopped_count} 个任务")
            else:
                # 没有任务在运行，启动所有激活的任务
                started_count = self.task_manager.start_all_active_tasks()
                if started_count > 0:
                    self.update_status(f"已启动 {started_count} 个激活任务")
                else:
                    self.update_status("没有可启动的激活任务")
            
            self.refresh_all_lists()
                
        except Exception as e:
            self.update_status(f"定时任务控制快捷键执行失败: {str(e)}")
    
    def on_collect_hotkey_pressed(self, e):
        """处理采集快捷键按下事件 - 用于设置物品坐标或背包第一格坐标"""
        try:
            # 检查快捷键冷却期
            if not self.check_hotkey_cooldown('collect'):
                return  # 在冷却期内，忽略此次按键
            
            # 检查是否在任务编辑窗口中
            if self.task_editor.edit_window and self.task_editor.edit_window.winfo_exists():
                # 在任务编辑窗口中，设置背包第一格坐标
                self.set_first_slot_coordinate()
            else:
                # 在主界面中，设置物品坐标
                if self.get_selected_item_name():
                    self.set_item_coordinate()
                else:
                    self.update_status("⚠️ 请先在物品坐标列表中选择一个物品")
            
        except Exception as e:
            self.update_status(f"采集快捷键执行失败: {str(e)}")
    
    def set_first_slot_coordinate(self):
        """设置背包第一格坐标（在任务编辑窗口中使用）"""
        try:
            # 获取POE窗口分辨率并检查有效性
            width, height = self.window_manager.get_poe_resolution()
            if not self.window_manager.is_valid_resolution(width, height):
                self.show_topmost_messagebox("error", "错误", 
                    f"POE窗口分辨率无效 ({width}x{height})\n"
                    "请确保POE窗口大小在合理范围内 (800x600 - 7680x4320)")
                return
            
            # 获取当前鼠标位置（POE相对坐标）
            screen_x, screen_y = pyautogui.position()
            
            # 获取POE窗口信息
            if not self.window_manager.poe_hwnd:
                if not self.window_manager.find_poe_window():
                    self.show_topmost_messagebox("error", "错误", "未找到POE窗口")
                    return
            
            client_rect = self.window_manager.get_client_rect(self.window_manager.poe_hwnd)
            if not client_rect:
                self.show_topmost_messagebox("error", "错误", "获取POE窗口客户区失败")
                return
            
            client_x, client_y, client_width, client_height = client_rect
            
            # 计算POE相对坐标
            poe_x = screen_x - client_x
            poe_y = screen_y - client_y
            
            # 检查坐标是否在客户区内
            if 0 <= poe_x <= client_width and 0 <= poe_y <= client_height:
                # 更新任务编辑器中的背包第一格坐标输入框
                if hasattr(self.task_editor, 'edit_first_slot_x_var') and hasattr(self.task_editor, 'edit_first_slot_y_var'):
                    self.task_editor.edit_first_slot_x_var.set(str(poe_x))
                    self.task_editor.edit_first_slot_y_var.set(str(poe_y))
                    self.update_status(f"✅ 已设置背包第一格坐标: ({poe_x}, {poe_y}) [分辨率: {width}x{height}]")
                else:
                    self.update_status("⚠️ 无法找到背包第一格坐标输入框")
            else:
                self.show_topmost_messagebox("warning", "警告", "鼠标位置不在POE客户区内")
                
        except Exception as e:
            self.show_topmost_messagebox("error", "错误", f"设置背包第一格坐标失败: {str(e)}")
    
    def check_hotkey_cooldown(self, hotkey_name):
        """检查快捷键是否在冷却期内"""
        import time
        current_time = time.time()
        last_time = self.last_hotkey_time.get(hotkey_name, 0)
        
        # 为不同类型的快捷键设置不同的冷却时间
        cooldown_time = self.hotkey_cooldown
        if hotkey_name in ['left_click', 'right_click']:
            cooldown_time = 0.1  # 连续点击使用更短的冷却时间
        
        if current_time - last_time < cooldown_time:
            return False  # 仍在冷却期内
        
        self.last_hotkey_time[hotkey_name] = current_time
        return True  # 可以执行
    
    # =========================== 任务功能 ===========================
    
    def add_reforge_task(self):
        """添加任务"""
        # 这里需要打开任务创建窗口
        self.open_task_create_window()
    
    def edit_selected_task(self):
        """编辑选中的任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            self.show_topmost_messagebox("warning", "警告", "请先选择要编辑的任务")
            return
        
        # 找到对应的任务ID - 修复数字任务名称问题
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            self.open_task_edit_window(task_id)
    
    def start_selected_task(self):
        """启动选中的任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            self.show_topmost_messagebox("warning", "警告", "请先选择要启动的任务")
            return
        
        # 找到对应的任务ID - 修复数字任务名称问题
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            if self.task_manager.start_reforge_task(task_id):
                self.update_status(f"已启动任务: {task_name}")
                self.ui.current_running_task_var.set(task_name)
                self.task_panel.sync_task_panel_status()
                self.refresh_all_lists()
            else:
                # 获取任务信息用于错误提示
                task = self.task_manager.reforge_tasks.get(task_id)
                if task and hasattr(task, '_last_start_error') and task._last_start_error:
                    # 显示详细的错误信息弹窗
                    self.show_topmost_messagebox("error", "任务启动失败", task._last_start_error)
                else:
                    # 通用错误提示
                    self.show_topmost_messagebox("warning", "警告", "任务启动失败，请查看日志了解详细信息")
    
    def delete_selected_reforge_task(self):
        """删除选中的任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            self.show_topmost_messagebox("warning", "警告", "请先选择要删除的任务")
            return
        
        # 找到对应的任务ID - 修复数字任务名称问题
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            if self.show_topmost_messagebox("yesno", "确认", f"确定要删除任务 '{task_name}' 吗？"):
                if self.task_manager.delete_reforge_task(task_id):
                    self.update_status(f"任务 '{task_name}' 已删除")
                    if self.task_manager.current_running_task == task_id:
                        self.ui.current_running_task_var.set("无")
                        self.task_panel.sync_task_panel_status()
                    self.refresh_all_lists()
    
    def copy_selected_reforge_task(self):
        """复制选中的任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            self.show_topmost_messagebox("warning", "警告", "请先选择要复制的任务")
            return
        
        # 找到对应的任务ID
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            try:
                # 获取原任务
                original_task = self.task_manager.reforge_tasks[task_id]
                
                # 生成新的任务名称
                new_task_name = self.generate_copy_task_name(task_name)
                
                # 创建新任务ID
                new_task_id = self.task_manager.generate_task_id()
                
                # 深度复制任务数据
                import copy
                new_task = copy.deepcopy(original_task)
                new_task.id = new_task_id
                new_task.name = new_task_name
                
                # 添加到任务管理器
                self.task_manager.reforge_tasks[new_task_id] = new_task
                
                # 保存任务
                if self.task_manager.save_reforge_tasks():
                    self.update_status(f"任务 '{task_name}' 已复制为 '{new_task_name}'")
                    self.refresh_all_lists()
                    
                    # 选中新复制的任务
                    self.select_task_by_name(new_task_name)
                else:
                    self.update_status(f"复制任务失败：保存失败")
                    
            except Exception as e:
                self.show_topmost_messagebox("error", "错误", f"复制任务失败: {str(e)}")
                self.update_status(f"复制任务失败: {str(e)}")
    
    def stop_current_task(self):
        """停止当前正在运行的任务"""
        if self.task_manager.current_running_task:
            task_id = self.task_manager.current_running_task
            if self.task_manager.stop_reforge_task(task_id):
                self.ui.current_running_task_var.set("无")
                self.task_panel.sync_task_panel_status()
                self.refresh_all_lists()
        else:
            self.show_topmost_messagebox("info", "提示", "没有正在运行的任务")
    
    def generate_copy_task_name(self, original_name):
        """生成复制任务的名称"""
        # 检查是否已经是复制的任务
        if " - 副本" in original_name:
            # 如果已经是副本，提取基础名称
            base_name = original_name.split(" - 副本")[0]
        else:
            base_name = original_name
        
        # 查找合适的副本编号
        copy_number = 1
        while True:
            if copy_number == 1:
                new_name = f"{base_name} - 副本"
            else:
                new_name = f"{base_name} - 副本{copy_number}"
            
            # 检查名称是否已存在
            name_exists = False
            for task in self.task_manager.reforge_tasks.values():
                if str(task.name) == new_name:
                    name_exists = True
                    break
            
            if not name_exists:
                return new_name
            
            copy_number += 1
            
            # 防止无限循环
            if copy_number > 100:
                import time
                return f"{base_name} - 副本{int(time.time())}"
    
    def select_task_by_name(self, task_name):
        """根据任务名称选中任务"""
        try:
            # 遍历任务列表找到对应的项目
            for item in self.ui.reforge_task_tree.get_children():
                item_values = self.ui.reforge_task_tree.item(item)['values']
                if item_values and str(item_values[0]) == str(task_name):
                    # 选中该项目
                    self.ui.reforge_task_tree.selection_set(item)
                    self.ui.reforge_task_tree.focus(item)
                    # 确保该项目可见
                    self.ui.reforge_task_tree.see(item)
                    break
        except Exception as e:
            print(f"选中任务失败: {e}")
    
    def open_task_create_window(self):
        """打开任务创建窗口"""
        self.task_editor.open_task_create_window()
    
    def open_task_edit_window(self, task_id):
        """打开任务编辑窗口"""
        self.task_editor.open_task_edit_window(task_id)
    
    def edit_reforge_task_double_click(self, event):
        """双击编辑任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            return
        
        # 找到对应的任务ID - 修复数字任务名称问题
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            self.open_task_edit_window(task_id)
    
    def export_reforge_task(self):
        """导出选中的任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            self.update_status("请先选择要导出的任务")
            return
        
        try:
            from tkinter import filedialog
            import json
            import os
            
            # 读取现有的任务配置文件
            config_file = "./configs/洗练任务.json"
            
            if not os.path.exists(config_file):
                self.update_status("任务配置文件不存在")
                return
            
            # 读取所有任务数据
            with open(config_file, 'r', encoding='utf-8') as f:
                all_tasks_data = json.load(f)
            
            # 找到要导出的任务
            task_to_export = None
            if 'tasks' in all_tasks_data:
                for task_id, task_data in all_tasks_data['tasks'].items():
                    if str(task_data.get('name', '')) == str(task_name):
                        task_to_export = task_data
                        break
            
            if not task_to_export:
                self.update_status("未找到选中的任务数据")
                return
            
            # 默认文件名使用任务名称
            default_filename = f"任务_{task_name}.json"
            # 移除文件名中的非法字符
            default_filename = "".join(c for c in default_filename if c.isalnum() or c in (' ', '-', '_', '.', '(', ')')).rstrip()
            
            file_path = filedialog.asksaveasfilename(
                title="导出任务",
                defaultextension=".json",
                initialfile=default_filename,
                filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")]
            )
            
            if file_path:
                # 保存任务数据到文件
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(task_to_export, f, ensure_ascii=False, indent=2)
                
                self.update_status(f"任务 '{task_name}' 已导出到: {os.path.basename(file_path)}")
        
        except Exception as e:
            self.update_status(f"导出任务失败: {str(e)}")
    
    def import_reforge_task(self):
        """导入任务"""
        try:
            from tkinter import filedialog, messagebox
            import json
            import os
            
            # 打开文件选择对话框
            file_path = filedialog.askopenfilename(
                title="导入任务",
                filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")]
            )
            
            if not file_path:
                return
            
            # 读取任务数据
            with open(file_path, 'r', encoding='utf-8') as f:
                task_data = json.load(f)
            
            # 验证任务数据格式
            if 'name' not in task_data:
                self.show_topmost_messagebox("error", "导入错误", "文件格式不正确，缺少任务名称字段")
                return
            
            # 检查任务名称是否已存在，如果存在则重命名
            original_name = task_data['name']
            task_name = original_name
            counter = 1
            
            # 读取现有任务配置文件检查重名
            config_file = "./configs/洗练任务.json"
            existing_names = set()
            
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
                    if 'tasks' in existing_data:
                        for task_id, existing_task in existing_data['tasks'].items():
                            existing_names.add(str(existing_task.get('name', '')))
            
            while task_name in existing_names:
                task_name = f"{original_name}_{counter}"
                counter += 1
            
            if task_name != original_name:
                task_data['name'] = task_name
                self.show_topmost_messagebox("info", "任务名称", f"任务名称已存在，自动重命名为: {task_name}")
            
            # 读取现有配置文件
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    all_data = json.load(f)
            else:
                all_data = {'task_counter': 0, 'tasks': {}}
            
            # 确保tasks字段存在
            if 'tasks' not in all_data:
                all_data['tasks'] = {}
            
            # 确保task_counter字段存在
            if 'task_counter' not in all_data:
                all_data['task_counter'] = 0
            
            # 增加任务计数器并分配新的任务ID
            all_data['task_counter'] += 1
            new_task_id = str(all_data['task_counter'])
            task_data['id'] = new_task_id
            
            # 添加新任务到配置文件
            all_data['tasks'][new_task_id] = task_data
            
            # 保存更新的配置文件
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(all_data, f, ensure_ascii=False, indent=2)
            
            # 重新加载任务管理器的任务
            self.task_manager.load_reforge_tasks()
            
            # 刷新UI
            self.ui.refresh_reforge_task_list(self.task_manager.reforge_tasks, self.task_manager.window_manager)
            
            self.update_status(f"成功导入任务: {task_name}")
        
        except FileNotFoundError:
            self.update_status("文件未找到")
        except json.JSONDecodeError:
            self.show_topmost_messagebox("error", "导入错误", "文件格式错误，不是有效的JSON文件")
        except Exception as e:
            self.update_status(f"导入任务失败: {str(e)}")
    
    def on_reforge_hotkey_pressed(self, e):
        """处理任务快捷键按下事件"""
        try:
            # 检查快捷键冷却期
            if not self.check_hotkey_cooldown('reforge'):
                return  # 在冷却期内，忽略此次按键
                
            task_name = self.ui.get_selected_reforge_task_name()
            if not task_name:
                self.update_status("请先选择任务")
                return
            
            # 找到对应的任务ID - 修复数字任务名称问题
            task_id = None
            for tid, task in self.task_manager.reforge_tasks.items():
                if str(task.name) == str(task_name):
                    task_id = tid
                    break
            
            if task_id:
                # 检查任务是否正在运行
                if self.task_manager.current_running_task == task_id:
                    # 正在运行，停止任务
                    if self.task_manager.stop_reforge_task(task_id):
                        self.ui.current_running_task_var.set("无")
                        self.task_panel.sync_task_panel_status()
                        self.update_status(f"已停止任务: {task_name}")
                        self.refresh_all_lists()
                else:
                    # 未运行，启动任务 - 添加延迟启动
                    self.reforge_starting = True
                    self.update_status(f"任务启动中，请稍候...")
                    
                    def delayed_start():
                        try:
                            # 获取启动延迟设置
                            delay_ms = int(self.task_manager.app_settings.get('task_startup_delay', 500))
                            
                            import time
                            time.sleep(delay_ms / 1000.0)  # 转换为秒
                            
                            # 检查是否在等待期间被取消
                            if not self.reforge_starting:
                                if self.task_manager.log_level >= 3:
                                    print(f"[调试] 启动被取消，不执行启动")
                                return
                                
                            if self.task_manager.start_reforge_task(task_id):
                                self.reforge_starting = False  # 重置启动标志
                                # 使用线程安全的方式更新UI
                                self.safe_update_status(f"已启动任务: {task_name}")
                                def update_ui():
                                    self.ui.current_running_task_var.set(task_name)
                                    self.task_panel.sync_task_panel_status()
                                    self.refresh_all_lists()
                                self.root.after(0, update_ui)
                            else:
                                self.reforge_starting = False
                                # 获取任务信息用于错误提示
                                task = self.task_manager.reforge_tasks.get(task_id)
                                if task and hasattr(task, '_last_start_error') and task._last_start_error:
                                    # 显示详细的错误信息
                                    self.safe_update_status("任务启动失败：" + task._last_start_error.split('\n')[0])
                                    # 在主线程中显示弹窗
                                    def show_error_dialog():
                                        self.show_topmost_messagebox("error", "任务启动失败", task._last_start_error)
                                    self.root.after(0, show_error_dialog)
                                else:
                                    self.safe_update_status("任务启动失败，请查看日志")
                        except Exception as e:
                            self.reforge_starting = False
                            self.safe_update_status(f"任务启动失败: {e}")
                    
                    # 在新线程中执行延迟启动
                    import threading
                    threading.Thread(target=delayed_start, daemon=True).start()
                
        except Exception as e:
            self.update_status(f"任务快捷键执行失败: {str(e)}")
    
    # =========================== 物品坐标功能 ===========================
    
    def get_selected_item_name(self):
        """获取当前选中的物品名称"""
        try:
            selection = self.ui.item_tree.selection()
            if not selection:
                return None
            
            item = selection[0]
            display_name = self.ui.item_tree.item(item)['values'][0]
            return self.ui.extract_real_item_name(display_name)
        except Exception:
            return None
    
    def set_item_coordinate(self):
        """设置物品坐标"""
        item_name = self.get_selected_item_name()
        if not item_name:
            self.show_topmost_messagebox("warning", "警告", "请先在物品坐标列表中选择一个物品")
            return
        
        try:
            # 获取POE窗口分辨率并检查有效性
            width, height = self.window_manager.get_poe_resolution()
            if not self.window_manager.is_valid_resolution(width, height):
                self.show_topmost_messagebox("error", "错误", 
                    f"POE窗口分辨率无效 ({width}x{height})\n"
                    "请确保POE窗口大小在合理范围内 (800x600 - 7680x4320)")
                return
            
            # 获取当前鼠标位置（POE相对坐标）
            screen_x, screen_y = pyautogui.position()
            
            # 获取POE窗口信息
            if not self.window_manager.poe_hwnd:
                if not self.window_manager.find_poe_window():
                    self.show_topmost_messagebox("error", "错误", "未找到POE窗口")
                    return
            
            client_rect = self.window_manager.get_client_rect(self.window_manager.poe_hwnd)
            if not client_rect:
                self.show_topmost_messagebox("error", "错误", "获取POE窗口客户区失败")
                return
            
            client_x, client_y, client_width, client_height = client_rect
            
            # 计算POE相对坐标
            poe_x = screen_x - client_x
            poe_y = screen_y - client_y
            
            # 检查坐标是否在客户区内
            if 0 <= poe_x <= client_width and 0 <= poe_y <= client_height:
                self.task_manager.item_coordinates[item_name] = (poe_x, poe_y)
                # 自动保存坐标
                if self.task_manager.save_item_coordinates():
                    self.update_status(f"已设置并保存 {item_name} 坐标: ({poe_x}, {poe_y}) [分辨率: {width}x{height}]")
                else:
                    self.update_status(f"已设置 {item_name} 坐标: ({poe_x}, {poe_y}) [分辨率: {width}x{height}] (保存失败)")
                self.refresh_all_lists()
            else:
                self.show_topmost_messagebox("warning", "警告", "鼠标位置不在POE客户区内")
                
        except Exception as e:
            self.show_topmost_messagebox("error", "错误", f"设置坐标失败: {str(e)}")
    
    
    def on_coord_hotkey_pressed(self, e):
        """处理坐标快捷键按下事件"""
        try:
            if self.get_selected_item_name():
                self.set_item_coordinate()
            else:
                self.update_status("请先在物品坐标列表中选择一个物品")
        except Exception as e:
            self.update_status(f"坐标快捷键执行失败: {str(e)}")
    
    def item_tree_double_click(self, event):
        """双击物品列表项选择物品"""
        try:
            # 获取选中的物品
            selection = self.ui.item_tree.selection()
            if not selection:
                return
            
            item = selection[0]
            display_name = self.ui.item_tree.item(item)['values'][0]
            item_name = self.ui.extract_real_item_name(display_name)
            
            self.update_status(f"已选择物品: {item_name}")
            
        except Exception as e:
            self.update_status(f"双击选择物品失败: {str(e)}")
    
    def add_item_coordinate(self):
        """添加新物品坐标"""
        try:
            # 弹出对话框让用户输入物品名称
            from tkinter import simpledialog
            item_name = simpledialog.askstring("添加物品", "请输入物品名称:", parent=self.root)
            
            if not item_name:
                return
                
            item_name = item_name.strip()
            if not item_name:
                self.update_status("物品名称不能为空")
                return
                
            # 检查物品是否已存在
            if item_name in self.task_manager.item_coordinates:
                self.update_status(f"物品 '{item_name}' 已存在")
                return
            
            # 添加物品到坐标列表，初始坐标为(0, 0)
            self.task_manager.item_coordinates[item_name] = (0, 0)
            
            # 保存坐标数据
            self.task_manager.save_item_coordinates()
            
            # 刷新物品列表
            self.load_item_list()
            
            self.update_status(f"已添加物品: {item_name}")
            
        except Exception as e:
            self.update_status(f"添加物品失败: {str(e)}")
    
    def add_item_subitem(self):
        """为选中的物品添加子项"""
        try:
            # 获取选中的物品
            selection = self.ui.item_tree.selection()
            if not selection:
                self.update_status("请先选择要添加子项的物品")
                return
            
            item = selection[0]
            display_name = self.ui.item_tree.item(item)['values'][0]
            selected_item_name = self.ui.extract_real_item_name(display_name)
            
            # 如果选中的是子项，提取其父项名称
            if '-' in selected_item_name and selected_item_name.split('-')[-1].isdigit():
                parent_item_name = '-'.join(selected_item_name.split('-')[:-1])
            else:
                parent_item_name = selected_item_name
            
            # 查找当前父项下已有的子项数量
            subitem_count = 0
            for item_name in self.task_manager.item_coordinates.keys():
                if item_name.startswith(f"{parent_item_name}-") and item_name != parent_item_name:
                    # 检查是否为数字结尾的子项
                    suffix = item_name[len(parent_item_name)+1:]
                    if suffix.isdigit():
                        subitem_count = max(subitem_count, int(suffix))
            
            # 生成新的子项名称
            new_subitem_name = f"{parent_item_name}-{subitem_count + 1}"
            
            # 检查新子项名称是否已存在（理论上不应该存在）
            if new_subitem_name in self.task_manager.item_coordinates:
                self.update_status(f"子项 '{new_subitem_name}' 已存在")
                return
            
            # 添加子项到坐标列表，初始坐标为(0, 0)
            self.task_manager.item_coordinates[new_subitem_name] = (0, 0)
            
            # 保存坐标数据
            self.task_manager.save_item_coordinates()
            
            # 刷新物品列表
            self.load_item_list()
            
            self.update_status(f"已为 '{parent_item_name}' 添加子项: {new_subitem_name}")
            
        except Exception as e:
            self.update_status(f"添加子项失败: {str(e)}")
    
    def delete_selected_item(self):
        """删除选中的物品坐标"""
        try:
            # 获取选中的物品
            selection = self.ui.item_tree.selection()
            if not selection:
                self.update_status("请先选择要删除的物品")
                return
            
            item = selection[0]
            display_name = self.ui.item_tree.item(item)['values'][0]
            item_name = self.ui.extract_real_item_name(display_name)
            
            # 确认删除
            result = self.show_topmost_messagebox(
                "yesno",
                "确认删除", 
                f"确定要删除物品 '{item_name}' 吗？\n此操作不可撤销。"
            )
            
            if not result:
                return
            
            # 从坐标字典中删除物品
            if item_name in self.task_manager.item_coordinates:
                del self.task_manager.item_coordinates[item_name]
                
                # 保存坐标数据
                self.task_manager.save_item_coordinates()
                
                # 刷新物品列表
                self.load_item_list()
                
                self.update_status(f"已删除物品: {item_name}")
            else:
                self.update_status(f"未找到物品: {item_name}")
                
        except Exception as e:
            self.update_status(f"删除物品失败: {str(e)}")
    
    # 删除了背包配置功能，改为每个任务独立配置
    # =========================== 窗口设置功能 ===========================
    
    def toggle_window_topmost(self):
        """切换窗口置顶状态"""
        try:
            is_topmost = self.ui.window_topmost_var.get()
            self.root.attributes('-topmost', is_topmost)
            
            # 保存设置到配置
            self.task_manager.app_settings['window_topmost'] = is_topmost
            self.task_manager.save_app_settings()
            
            status_text = "已启用" if is_topmost else "已禁用"
            self.update_status(f"窗口置顶 {status_text}")
            
        except Exception as e:
            self.update_status(f"设置窗口置顶失败: {str(e)}")
    
    def toggle_task_panel(self):
        """切换任务窗口面板显示状态"""
        try:
            show_panel = self.ui.show_task_panel_var.get()
            
            if show_panel:
                # 显示任务面板
                self.task_panel.show_task_panel()
                # 注册全局快捷键
                self.register_panel_hotkeys()
            else:
                # 隐藏任务面板
                self.task_panel.hide_task_panel()
                # 取消注册全局快捷键
                self.unregister_panel_hotkeys()
            
            # 保存设置到配置
            self.task_manager.app_settings['show_task_panel'] = show_panel
            self.task_manager.save_app_settings()
            
            status_text = "已显示" if show_panel else "已隐藏"
            self.update_status(f"任务窗口面板 {status_text}")
            
        except Exception as e:
            self.update_status(f"设置任务窗口面板显示状态失败: {str(e)}")
    
    def create_task_panel(self):
        """创建任务面板窗口"""
        if self.task_panel_window is not None:
            return
        
        # 创建无边框的置顶窗口
        self.task_panel_window = tk.Toplevel(self.root)
        self.task_panel_window.title("任务面板")
        self.task_panel_window.overrideredirect(True)  # 无边框
        self.task_panel_window.attributes('-topmost', True)  # 置顶
        self.task_panel_window.attributes('-alpha', 0.9)  # 半透明
        
        # 设置窗口大小和位置（左上角）
        panel_width = 300
        panel_height = 200
        self.task_panel_window.geometry(f"{panel_width}x{panel_height}+10+10")
        
        # 设置背景色
        self.task_panel_window.configure(bg='#2b2b2b')
        
        # 创建主框架
        main_frame = tk.Frame(self.task_panel_window, bg='#2b2b2b', padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题栏（可拖拽）
        title_frame = tk.Frame(main_frame, bg='#404040', height=30)
        title_frame.pack(fill=tk.X, pady=(0, 10))
        title_frame.pack_propagate(False)
        
        # 标题文本
        title_label = tk.Label(title_frame, text="任务面板", bg='#404040', fg='white', 
                              font=('Microsoft YaHei', 10, 'bold'))
        title_label.pack(side=tk.LEFT, padx=10, pady=5)
        
        # 关闭按钮
        close_btn = tk.Button(title_frame, text="×", bg='#ff4444', fg='white', 
                             font=('Arial', 12, 'bold'), width=3, height=1,
                             command=self.close_task_panel, relief=tk.FLAT)
        close_btn.pack(side=tk.RIGHT, padx=2, pady=2)
        
        # 最小化按钮
        minimize_btn = tk.Button(title_frame, text="−", bg='#666666', fg='white',
                               font=('Arial', 12, 'bold'), width=3, height=1,
                               command=self.minimize_task_panel, relief=tk.FLAT)
        minimize_btn.pack(side=tk.RIGHT, padx=2, pady=2)
        
        # 绑定拖拽事件
        title_frame.bind('<Button-1>', self.start_drag_task_panel)
        title_frame.bind('<B1-Motion>', self.drag_task_panel)
        title_label.bind('<Button-1>', self.start_drag_task_panel)
        title_label.bind('<B1-Motion>', self.drag_task_panel)
        
        # 内容区域
        content_frame = tk.Frame(main_frame, bg='#2b2b2b')
        content_frame.pack(fill=tk.BOTH, expand=True)
        
        # 当前运行任务显示
        current_task_frame = tk.Frame(content_frame, bg='#2b2b2b')
        current_task_frame.pack(fill=tk.X, pady=(0, 10))
        
        tk.Label(current_task_frame, text="当前任务:", bg='#2b2b2b', fg='white', 
                font=('Microsoft YaHei', 9)).pack(side=tk.LEFT)
        
        self.panel_current_task_var = tk.StringVar(value="无")
        tk.Label(current_task_frame, textvariable=self.panel_current_task_var, 
                bg='#2b2b2b', fg='#00ff00', font=('Microsoft YaHei', 9, 'bold')).pack(side=tk.LEFT, padx=(10, 0))
        
        # 任务列表区域
        task_list_frame = tk.Frame(content_frame, bg='#2b2b2b')
        task_list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        tk.Label(task_list_frame, text="任务列表:", bg='#2b2b2b', fg='white', 
                font=('Microsoft YaHei', 9)).pack(anchor=tk.W, pady=(0, 5))
        
        # 创建列表框容器
        listbox_container = tk.Frame(task_list_frame, bg='#2b2b2b')
        listbox_container.pack(fill=tk.BOTH, expand=True)
        
        # 创建任务列表框（无边框）
        self.panel_task_listbox = tk.Listbox(listbox_container, bg='#3b3b3b', fg='white',
                                           selectbackground='#0078d4', selectforeground='white',
                                           font=('Microsoft YaHei', 9), height=6,
                                           activestyle='none', relief=tk.FLAT,
                                           bd=0, highlightthickness=0)
        self.panel_task_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 添加滚动条
        panel_scrollbar = tk.Scrollbar(listbox_container, orient=tk.VERTICAL, 
                                     command=self.panel_task_listbox.yview,
                                     bg='#3b3b3b', troughcolor='#2b2b2b',
                                     activebackground='#555555')
        panel_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.panel_task_listbox.configure(yscrollcommand=panel_scrollbar.set)
        
        # 绑定双击和回车事件（移除键盘事件，改为全局快捷键）
        self.panel_task_listbox.bind('<Return>', self.on_panel_task_enter)
        self.panel_task_listbox.bind('<Double-Button-1>', self.on_panel_task_double_click)
        
        # 让列表框获得焦点
        self.panel_task_listbox.focus_set()
        
        # 初始化选中索引
        self.panel_selected_index = 0
        
        # 操作提示
        hint_frame = tk.Frame(content_frame, bg='#2b2b2b')
        hint_frame.pack(fill=tk.X, pady=(5, 0))
        
        tk.Label(hint_frame, text="↑↓键选择 | 回车启动/停止", bg='#2b2b2b', fg='#888888', 
                font=('Microsoft YaHei', 8)).pack(anchor=tk.W)
        
        # 初始化拖拽变量
        self.drag_start_x = 0
        self.drag_start_y = 0
        
        # 同步当前运行任务状态和任务列表
        self.sync_task_panel_status()
    
    def show_task_panel(self):
        """显示任务面板"""
        if self.task_panel_window is None:
            self.create_task_panel()
        else:
            self.task_panel_window.deiconify()
        
        # 注册全局上下键快捷键
        self.register_panel_hotkeys()
    
    def hide_task_panel(self):
        """隐藏任务面板"""
        if self.task_panel_window is not None:
            self.task_panel_window.withdraw()
        
        # 取消注册全局上下键快捷键
        self.unregister_panel_hotkeys()
    
    def close_task_panel(self):
        """关闭任务面板并取消勾选"""
        self.hide_task_panel()
        self.ui.show_task_panel_var.set(False)
        self.task_manager.app_settings['show_task_panel'] = False
        self.task_manager.save_app_settings()
        self.update_status("任务窗口面板已关闭")
    
    def minimize_task_panel(self):
        """最小化任务面板"""
        self.hide_task_panel()
        self.ui.show_task_panel_var.set(False)
        self.task_manager.app_settings['show_task_panel'] = False
        self.task_manager.save_app_settings()
        self.update_status("任务窗口面板已最小化")
    
    def start_drag_task_panel(self, event):
        """开始拖拽任务面板"""
        self.drag_start_x = event.x_root
        self.drag_start_y = event.y_root
    
    def drag_task_panel(self, event):
        """拖拽任务面板"""
        if self.task_panel_window is not None:
            x = self.task_panel_window.winfo_x() + (event.x_root - self.drag_start_x)
            y = self.task_panel_window.winfo_y() + (event.y_root - self.drag_start_y)
            self.task_panel_window.geometry(f"+{x}+{y}")
            self.drag_start_x = event.x_root
            self.drag_start_y = event.y_root
    
    def on_panel_task_up(self, e=None):
        """任务面板上键事件（全局快捷键）"""
        try:
            # 只有当任务面板显示时才响应
            if self.task_panel_window is None or not self.task_panel_window.winfo_viewable():
                return
            
            if not hasattr(self, 'panel_selected_index'):
                self.panel_selected_index = 0
            
            if self.panel_task_listbox.size() > 0:
                if self.panel_selected_index > 0:
                    self.panel_selected_index -= 1
                else:
                    self.panel_selected_index = self.panel_task_listbox.size() - 1  # 循环到最后一项
                
                # 更新选中状态
                self.panel_task_listbox.selection_clear(0, tk.END)
                self.panel_task_listbox.selection_set(self.panel_selected_index)
                self.panel_task_listbox.activate(self.panel_selected_index)
                
                # 自动滑动到可见区域
                self.panel_task_listbox.see(self.panel_selected_index)
                
        except Exception as e:
            print(f"任务面板上键事件处理失败: {e}")
    
    def on_panel_task_down(self, e=None):
        """任务面板下键事件（全局快捷键）"""
        try:
            # 只有当任务面板显示时才响应
            if self.task_panel_window is None or not self.task_panel_window.winfo_viewable():
                return
            
            if not hasattr(self, 'panel_selected_index'):
                self.panel_selected_index = 0
            
            if self.panel_task_listbox.size() > 0:
                if self.panel_selected_index < self.panel_task_listbox.size() - 1:
                    self.panel_selected_index += 1
                else:
                    self.panel_selected_index = 0  # 循环到第一项
                
                # 更新选中状态
                self.panel_task_listbox.selection_clear(0, tk.END)
                self.panel_task_listbox.selection_set(self.panel_selected_index)
                self.panel_task_listbox.activate(self.panel_selected_index)
                
                # 自动滑动到可见区域
                self.panel_task_listbox.see(self.panel_selected_index)
                
        except Exception as e:
            print(f"任务面板下键事件处理失败: {e}")
    
    def on_panel_task_enter(self, event=None):
        """任务面板回车键事件 - 启动或停止选中的任务（全局快捷键）"""
        try:
            # 只有当任务面板显示时才响应
            if self.task_panel_window is None or not self.task_panel_window.winfo_viewable():
                return
            
            self.toggle_selected_task_from_panel()
        except Exception as e:
            print(f"任务面板回车键事件处理失败: {e}")
        if event:
            return "break"
    
    def on_panel_task_double_click(self, event):
        """任务面板双击事件 - 启动或停止选中的任务"""
        try:
            self.toggle_selected_task_from_panel()
        except Exception as e:
            print(f"任务面板双击事件处理失败: {e}")
    
    def toggle_selected_task_from_panel(self):
        """从任务面板启动或停止选中的任务"""
        try:
            if not hasattr(self, 'panel_selected_index') or self.panel_task_listbox.size() == 0:
                return
            
            # 确保选中索引有效
            if self.panel_selected_index >= self.panel_task_listbox.size():
                self.panel_selected_index = 0
            
            task_text = self.panel_task_listbox.get(self.panel_selected_index)
            
            # 解析任务名称（去掉状态标识）
            if " [运行中]" in task_text:
                task_name = task_text.replace(" [运行中]", "")
                # 停止任务
                self.stop_task_by_name(task_name)
            else:
                task_name = task_text
                # 启动任务
                self.start_task_by_name(task_name)
                
        except Exception as e:
            self.update_status(f"切换任务状态失败: {str(e)}")
    
    def start_task_by_name(self, task_name):
        """根据任务名称启动任务"""
        try:
            # 找到对应的任务ID
            task_id = None
            for tid, task in self.task_manager.reforge_tasks.items():
                if str(task.name) == str(task_name):
                    task_id = tid
                    break
            
            if task_id:
                if self.task_manager.start_reforge_task(task_id):
                    self.update_status(f"已启动任务: {task_name}")
                    self.ui.current_running_task_var.set(task_name)
                    self.task_panel.sync_task_panel_status()
                    self.refresh_all_lists()
                    self.update_panel_task_list()
                else:
                    # 获取任务信息用于错误提示
                    task = self.task_manager.reforge_tasks.get(task_id)
                    if task and hasattr(task, '_last_start_error') and task._last_start_error:
                        self.update_status(f"任务启动失败: {task._last_start_error}")
                    else:
                        self.update_status("任务启动失败，请查看日志了解详细信息")
        except Exception as e:
            self.update_status(f"启动任务失败: {str(e)}")
    
    def stop_task_by_name(self, task_name):
        """根据任务名称停止任务"""
        try:
            # 停止当前运行的任务
            if self.task_manager.current_running_task:
                task_id = self.task_manager.current_running_task
                if self.task_manager.stop_reforge_task(task_id):
                    self.ui.current_running_task_var.set("无")
                    self.task_panel.sync_task_panel_status()
                    self.refresh_all_lists()
                    self.update_panel_task_list()
                    self.update_status(f"已停止任务: {task_name}")
        except Exception as e:
            self.update_status(f"停止任务失败: {str(e)}")
    
    def update_panel_task_list(self):
        """更新任务面板中的任务列表"""
        try:
            if self.task_panel_window is None or not hasattr(self, 'panel_task_listbox'):
                return
            
            # 清空列表
            self.panel_task_listbox.delete(0, tk.END)
            
            # 获取当前运行的任务名称
            current_running_task_name = self.ui.current_running_task_var.get()
            
            # 添加任务到列表
            for task_id, task in self.task_manager.reforge_tasks.items():
                task_name = str(task.name)
                if task_name == current_running_task_name:
                    display_name = f"{task_name} [运行中]"
                else:
                    display_name = task_name
                self.panel_task_listbox.insert(tk.END, display_name)
            
            # 如果列表不为空，默认选中第一项
            if self.panel_task_listbox.size() > 0:
                self.panel_task_listbox.selection_set(0)
                self.panel_task_listbox.activate(0)
                
        except Exception as e:
            print(f"更新任务面板列表失败: {e}")
    
    def apply_hotkey(self, hotkey_type):
        """应用快捷键设置"""
        try:
            if hotkey_type == 'left':
                self.hotkey_manager.register_hotkey('left', 
                                                   self.start_left_continuous_click,
                                                   self.start_left_continuous_click,
                                                   self.stop_left_continuous_click)
            elif hotkey_type == 'right':
                self.hotkey_manager.register_hotkey('right',
                                                   self.start_right_continuous_click,
                                                   self.start_right_continuous_click,
                                                   self.stop_right_continuous_click)
            elif hotkey_type == 'task_control':
                self.hotkey_manager.register_hotkey('task_control', self.on_task_control_hotkey_pressed)
            elif hotkey_type == 'reforge':
                self.hotkey_manager.register_hotkey('reforge', self.on_reforge_hotkey_pressed)

            elif hotkey_type == 'collect':
                self.hotkey_manager.register_hotkey('collect', self.on_collect_hotkey_pressed)
        except Exception as e:
            self.update_status(f"应用{hotkey_type}快捷键失败: {str(e)}")
    
    def cancel_hotkey(self, hotkey_type):
        """取消快捷键绑定"""
        try:
            self.hotkey_manager.unregister_hotkey(hotkey_type)
            # 更新状态显示
            config = self.hotkey_manager.get_hotkey_config(hotkey_type)
            if config:
                status_var = getattr(self.ui, config['status_var_name'])
                status_var.set("已取消")
                self.update_status(f"{config['name']}快捷键已取消")
                
                # 保存到配置
                self.task_manager.app_settings[f'{hotkey_type}_hotkey'] = ""
                self.task_manager.save_app_settings()
        except Exception as e:
            self.update_status(f"取消{hotkey_type}快捷键失败: {str(e)}")
    
    # =========================== 流程管理 ===========================
    
    def create_process(self):
        """创建新流程"""
        try:
            # 打开流程编辑器
            self.process_editor.open_editor()
            self.update_status("流程编辑器已打开")
        except Exception as e:
            self.update_status(f"打开流程编辑器失败: {str(e)}")
            self.show_topmost_messagebox("error", "错误", f"打开流程编辑器失败: {str(e)}")
    
    # =========================== 程序退出处理 ===========================
    
    def on_closing(self):
        """程序退出处理"""
        try:
            # 停止所有任务
            self.task_manager.stop_all_tasks()
            if self.task_manager.current_running_task:
                self.task_manager.stop_reforge_task(self.task_manager.current_running_task)
            
            # 释放所有按键
            self.task_manager.release_all_pressed_keys()
            
            # 停止窗口监控
            self.stop_window_monitoring()
            
            # 停止坐标更新
            self.stop_coordinate_update()
            
            # 取消注册任务面板快捷键
            self.unregister_panel_hotkeys()
            
            # 停止热键监听
            if hasattr(self, 'hotkey_listener_running'):
                self.hotkey_listener_running = False
            
            # 关闭任务面板窗口
            try:
                self.task_panel.destroy()
            except Exception as e:
                print(f"关闭任务面板窗口时出错: {e}")
            
            # 取消所有快捷键
            try:
                self.hotkey_manager.unregister_all()
            except Exception as e:
                print(f"取消快捷键时出错: {e}")
            
            # 关闭程序
            self.root.destroy()
            
        except Exception as e:
            print(f"程序退出时发生错误: {str(e)}")
            self.root.destroy()
    
    def auto_save_bag_defaults(self):
        """自动保存背包默认配置"""
        try:
            # 获取UI中的值
            cell_size = int(self.ui.default_cell_size_var.get())
            width = int(self.ui.default_bag_width_var.get())
            height = int(self.ui.default_bag_height_var.get())
            first_slot_x = int(self.ui.default_first_slot_x_var.get())
            first_slot_y = int(self.ui.default_first_slot_y_var.get())
            
            # 验证值的合理性（静默验证，不显示错误弹窗）
            if not (20 <= cell_size <= 100):
                return
            
            if not (1 <= width <= 20):
                return
            
            if not (1 <= height <= 20):
                return
            
            # 保存到任务管理器的默认配置
            self.task_manager.default_inventory_config = {
                'cell_size': cell_size,
                'width': width,
                'height': height,
                'first_slot_x': first_slot_x,
                'first_slot_y': first_slot_y
            }
            
            # 保存到配置文件
            import json
            import os
            
            config_dir = "./configs"
            if not os.path.exists(config_dir):
                os.makedirs(config_dir)
            
            config_file = os.path.join(config_dir, "背包默认配置.json")
            with open(config_file, "w", encoding="utf-8") as f:
                json.dump(self.task_manager.default_inventory_config, f, ensure_ascii=False, indent=2)
            
            # 更新坐标状态显示
            if hasattr(self.ui, 'coord_status_var'):
                if first_slot_x == -1 or first_slot_y == -1:
                    self.ui.coord_status_var.set("未设置坐标")
                else:
                    self.ui.coord_status_var.set(f"坐标: ({first_slot_x}, {first_slot_y})")
            
            # 静默保存，只在状态栏显示
            self.update_status("背包默认配置已自动保存")
            
        except ValueError:
            # 输入无效时不做任何操作
            pass
        except Exception as e:
            # 保存失败时在状态栏显示错误
            self.update_status(f"保存配置失败: {str(e)}")
    
    def load_bag_defaults(self):
        """加载背包默认配置"""
        try:
            import json
            import os
            
            config_file = "./configs/背包默认配置.json"
            if os.path.exists(config_file):
                with open(config_file, "r", encoding="utf-8") as f:
                    config = json.load(f)
                
                # 更新任务管理器的默认配置
                self.task_manager.default_inventory_config = config
                
                # 更新UI中的值
                self.ui.default_cell_size_var.set(str(config.get('cell_size', 30)))
                self.ui.default_bag_width_var.set(str(config.get('width', 12)))
                self.ui.default_bag_height_var.set(str(config.get('height', 5)))
                self.ui.default_first_slot_x_var.set(str(config.get('first_slot_x', -1)))
                self.ui.default_first_slot_y_var.set(str(config.get('first_slot_y', -1)))
                
                # 更新坐标状态显示
                if hasattr(self.ui, 'coord_status_var'):
                    first_slot_x = config.get('first_slot_x', -1)
                    first_slot_y = config.get('first_slot_y', -1)
                    if first_slot_x == -1 or first_slot_y == -1:
                        self.ui.coord_status_var.set("未设置坐标")
                    else:
                        self.ui.coord_status_var.set(f"坐标: ({first_slot_x}, {first_slot_y})")
                
                self.update_status("背包默认配置已加载")
            else:
                # 如果配置文件不存在，使用默认值
                self.ui.default_cell_size_var.set("30")
                self.ui.default_bag_width_var.set("12")
                self.ui.default_bag_height_var.set("5")
                self.ui.default_first_slot_x_var.set("-1")
                self.ui.default_first_slot_y_var.set("-1")
                
                # 更新坐标状态显示
                if hasattr(self.ui, 'coord_status_var'):
                    self.ui.coord_status_var.set("未设置坐标")
                
        except Exception as e:
            print(f"加载背包默认配置失败: {str(e)}")
            # 加载失败时使用默认值
            self.ui.default_cell_size_var.set("30")
            self.ui.default_bag_width_var.set("12")
            self.ui.default_bag_height_var.set("5")
            self.ui.default_first_slot_x_var.set("-1")
            self.ui.default_first_slot_y_var.set("-1")
            
            # 更新坐标状态显示
            if hasattr(self.ui, 'coord_status_var'):
                self.ui.coord_status_var.set("未设置坐标")


def main():
    """主函数"""
    root = tk.Tk()
    app = MouseKeyboardSimulator(root)
    root.mainloop()


if __name__ == "__main__":
    main()