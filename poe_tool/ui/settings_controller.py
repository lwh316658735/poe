# -*- coding: utf-8 -*-
"""从主窗口提取的控制器职责。"""

import tkinter as tk
from tkinter import messagebox

from poe_tool.infrastructure.lazy_module import LazyModule


keyboard = LazyModule("keyboard")
PANEL_HOTKEY_UP = "ctrl+up"
PANEL_HOTKEY_DOWN = "ctrl+down"


class SettingsController:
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

    def toggle_timing_task_poe_guard(self):
        """切换定时任务的 POE 前台窗口限制。"""
        try:
            required = self.ui.timing_task_requires_poe_foreground_var.get()
            self.task_manager.app_settings[
                'timing_task_requires_poe_foreground'
            ] = required
            if self.task_manager.save_app_settings():
                status = "已开启" if required else "已关闭"
                self.update_status(f"定时任务 POE 前台限制{status}")
            else:
                self.update_status("定时任务 POE 前台限制保存失败")
        except Exception as e:
            self.update_status(f"设置定时任务 POE 前台限制失败: {e}")
    
    def load_item_list(self):
        """加载物品列表"""
        # 更新UI显示
        self.ui.refresh_item_list(self.task_manager.item_coordinates)
    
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

            timing_task_requires_poe_foreground = getattr(
                self.task_manager,
                'app_settings',
                {},
            ).get('timing_task_requires_poe_foreground', True)
            self.ui.timing_task_requires_poe_foreground_var.set(
                bool(timing_task_requires_poe_foreground)
            )
            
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
                    if self.enable_global_hotkeys:
                        self.register_panel_hotkeys()
                
                self.root.after(1000, show_panel_and_register_hotkeys)
            
        except Exception as e:
            print(f"加载窗口设置到UI失败: {e}")
    
    def start_coordinate_update(self):
        """启动坐标更新定时器"""
        def update_coordinates():
            try:
                # 获取鼠标坐标
                x, y = self.task_manager.input_backend.position()
                
                # 更新POE坐标到状态栏
                self.window_manager.update_poe_coordinates(x, y, self.ui.poe_coord_var)
                
            except Exception as exc:
                try:
                    self.ui.poe_coord_var.set(f"POE坐标: X: -, Y: - ({exc})")
                except tk.TclError:
                    return
            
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
            
            # 刷新UI中的物品列表显示
            self.load_item_list()
            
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
    
