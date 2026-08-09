# -*- coding: utf-8 -*-
"""从主窗口提取的控制器职责。"""

import threading
import time
from poe_tool.infrastructure.lazy_module import LazyModule


keyboard = LazyModule("keyboard")
PANEL_HOTKEY_UP = "ctrl+up"
PANEL_HOTKEY_DOWN = "ctrl+down"


class AutomationController:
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
            self.left_click_stop_event.clear()
            thread = threading.Thread(target=self.left_continuous_click_worker)
            thread.daemon = True
            thread.start()
    
    def stop_left_continuous_click(self, e):
        """停止左键连续点击"""
        if self.continuous_left_clicking:
            self.continuous_left_clicking = False
            self.left_click_stop_event.set()
            self.update_status("🛑 左键连点已停止")
            try:
                self.task_manager.input_backend.key_up('ctrl')
            except Exception as exc:
                self.update_status(f"释放 Ctrl 键失败: {exc}")
    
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
            self.right_click_stop_event.clear()
            thread = threading.Thread(target=self.right_continuous_click_worker)
            thread.daemon = True
            thread.start()
    
    def stop_right_continuous_click(self, e):
        """停止右键连续点击"""
        if self.continuous_right_clicking:
            self.continuous_right_clicking = False
            self.right_click_stop_event.set()
            self.update_status("🛑 右键连点已停止")
    
    def left_continuous_click_worker(self):
        """左键连续点击工作线程"""
        try:
            # 按下Ctrl键并获取间隔
            interval = self.get_left_click_interval()
            self.task_manager.input_backend.key_down('ctrl')
            while self.continuous_left_clicking:
                # 检查POE窗口是否在前台
                is_foreground, message = self.window_manager.is_poe_window_foreground()
                if is_foreground:
                    self.task_manager.input_backend.click()
                if self.left_click_stop_event.wait(interval / 1000.0):
                    break
        except Exception as e:
            self.safe_update_status(f"左键连点出错: {str(e)}")
        finally:
            try:
                self.task_manager.input_backend.key_up('ctrl')
            except Exception as exc:
                self.safe_update_status(f"释放 Ctrl 键失败: {exc}")
            self.continuous_left_clicking = False
    
    def right_continuous_click_worker(self):
        """右键连续点击工作线程"""
        try:
            interval = self.get_right_click_interval()
            while self.continuous_right_clicking:
                # 检查POE窗口是否在前台
                is_foreground, message = self.window_manager.is_poe_window_foreground()
                if is_foreground:
                    self.task_manager.input_backend.click(button="right")
                if self.right_click_stop_event.wait(interval / 1000.0):
                    break
        except Exception as e:
            self.safe_update_status(f"右键连点出错: {str(e)}")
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
            running_tasks = [task for task in self.task_manager.tasks.values() if task.running]
            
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
            screen_x, screen_y = self.task_manager.input_backend.position()
            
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
    
