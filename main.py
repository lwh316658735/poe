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

# 设置pyautogui参数以提高点击速度
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0  # 取消自动延时，使用我们自己的间隔控制

# 导入自定义模块
from data_parser import DataParser
from window_manager import WindowManager
from task_manager import TaskManager
from ui_components import UIComponents
from task_editor import TaskEditor
from data_structures import ReforgeTask, ExecutionStep


class MouseKeyboardSimulator:
    def __init__(self, root):
        self.root = root
        self.root.title("流放之路工具")
        self.root.geometry("800x900")
        self.root.minsize(800, 700)
        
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
        
        # 连续点击控制变量
        self.continuous_left_clicking = False
        self.continuous_right_clicking = False
        self.left_hotkey_registered = False
        self.right_hotkey_registered = False
        self.current_left_hotkey = "f1"
        self.current_right_hotkey = "f2"
        
        # 快捷键相关
        self.task_control_hotkey_registered = False
        self.current_task_control_hotkey = ""
        self.coord_hotkey_registered = False
        self.current_coord_hotkey = ""
        self.reforge_hotkey_registered = False
        self.current_reforge_hotkey = ""
        
        # 洗练任务相关
        self.selected_reforge_task_id = None
        self.execution_steps = []  # 当前编辑的执行步骤
        self.edit_window = None  # 任务编辑窗口
        
        # 鼠标坐标更新定时器
        self.coordinate_timer = None
        
        # 创建UI界面回调函数字典
        self.ui_callbacks = {
            'set_left_hotkey': self.set_left_hotkey,
            'set_right_hotkey': self.set_right_hotkey,
            'add_task': self.add_task,
            'delete_selected_task': self.delete_selected_task,
            'clear_all_tasks': self.clear_all_tasks,
            'toggle_task_active_state': self.toggle_task_active_state,
            'set_task_control_hotkey': self.set_task_control_hotkey,
            'add_reforge_task': self.add_reforge_task,
            'edit_selected_task': self.edit_selected_task,
            'start_selected_task': self.start_selected_task,
            'delete_selected_reforge_task': self.delete_selected_reforge_task,
            'stop_current_task': self.stop_current_task,
            'set_coord_hotkey': self.set_coord_hotkey,
            'item_tree_double_click': self.item_tree_double_click,
            'print_all_processes': self.print_all_processes,
            'debug_find_poe': self.debug_find_poe,
            'update_status': self.update_status,
            'edit_reforge_task_double_click': self.edit_reforge_task_double_click,
            'set_reforge_hotkey': self.set_reforge_hotkey,
            'save_inventory_config': self.save_inventory_config,
            'load_inventory_config': self.load_inventory_config,
            'set_log_level': self.set_log_level_from_ui,
            'toggle_window_topmost': self.toggle_window_topmost
        }
        
        # 创建UI组件
        self.ui = UIComponents(root, self.ui_callbacks)
        
        # 创建任务编辑器
        self.task_editor = TaskEditor(root, self.task_manager, self.update_status, self.refresh_all_lists)
        
        # 启动坐标更新
        self.start_coordinate_update()
        
        # 加载数据
        self.load_data()
        
        # 启动窗口监控
        self.start_window_monitoring()
        
        # 自动设置左键连点快捷键F1
        self.set_left_hotkey()
        
        # 设置程序退出处理
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def load_data(self):
        """加载所有数据"""
        # 加载物品坐标
        self.task_manager.load_item_coordinates()
        
        # 加载背包配置
        self.task_manager.load_inventory_config()
        
        # 加载任务数据
        task_count = self.task_manager.load_tasks()
        reforge_task_count = self.task_manager.load_reforge_tasks()
        
        # 刷新UI显示
        self.refresh_all_lists()
        
        # 加载物品列表到UI
        self.load_item_list()
        
        # 加载背包配置到UI
        self.load_inventory_config_to_ui()
        
        # 加载日志级别到UI
        self.load_log_level_to_ui()
        
        # 加载窗口设置到UI
        self.load_window_settings_to_ui()
        
        if task_count > 0:
            self.update_status(f"已加载 {task_count} 个定时任务")
        if reforge_task_count > 0:
            self.update_status(f"已加载 {reforge_task_count} 个洗练任务")
    
    def refresh_all_lists(self):
        """刷新所有列表显示"""
        try:
            self.ui.refresh_task_list(self.task_manager.tasks)
            self.ui.refresh_reforge_task_list(self.task_manager.reforge_tasks)
            self.ui.refresh_item_list(self.task_manager.item_coordinates)
        except Exception as e:
            print(f"刷新UI列表时出错: {e}")
            # 尝试单独刷新每个列表
            try:
                self.ui.refresh_task_list(self.task_manager.tasks)
            except Exception as task_error:
                print(f"刷新任务列表失败: {task_error}")
            
            try:
                self.ui.refresh_reforge_task_list(self.task_manager.reforge_tasks)
            except Exception as reforge_error:
                print(f"刷新洗练任务列表失败: {reforge_error}")
            
            try:
                self.ui.refresh_item_list(self.task_manager.item_coordinates)
            except Exception as item_error:
                print(f"刷新物品列表失败: {item_error}")
    
    def safe_refresh_ui(self):
        """线程安全的UI刷新方法"""
        def update_ui():
            self.refresh_all_lists()
        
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
            level = int(self.ui.log_level_var.get())
            self.task_manager.set_log_level(level)
        except Exception as e:
            self.update_status(f"设置日志级别失败: {e}")
    
    def load_item_list(self):
        """加载物品列表"""
        # 更新UI显示
        self.ui.refresh_item_list(self.task_manager.item_coordinates)
    
    def load_inventory_config_to_ui(self):
        """加载背包配置到UI"""
        try:
            config = self.task_manager.inventory_config
            self.ui.inventory_cell_size_var.set(str(config['cell_size']))
            self.ui.inventory_width_var.set(str(config['width']))
            self.ui.inventory_height_var.set(str(config['height']))
        except Exception as e:
            print(f"加载背包配置到UI失败: {e}")
    
    def load_log_level_to_ui(self):
        """加载日志级别到UI"""
        try:
            current_level = self.task_manager.log_level
            self.ui.log_level_var.set(str(current_level))
        except Exception as e:
            print(f"加载日志级别到UI失败: {e}")
    
    def load_window_settings_to_ui(self):
        """加载窗口设置到UI"""
        try:
            # 从TaskManager的app_settings中获取窗口置顶设置
            is_topmost = getattr(self.task_manager, 'app_settings', {}).get('window_topmost', False)
            self.ui.window_topmost_var.set(is_topmost)
            
            # 应用窗口置顶设置
            self.root.attributes('-topmost', is_topmost)
            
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
            elif change_type == 'window_lost':
                # 窗口丢失时显示提示
                self.update_status("⚠️ POE窗口已丢失，请检查游戏是否正在运行")
                
        except Exception as e:
            print(f"窗口变化回调函数出错: {e}")
    
    def refresh_position_settings(self):
        """刷新位置设置信息"""
        try:
            # 重新加载适合当前分辨率的物品坐标文件
            self.task_manager.load_item_coordinates()
            
            # 重新加载适合当前分辨率的背包配置文件
            self.task_manager.load_inventory_config()
            
            # 刷新UI中的物品列表显示
            self.load_item_list()
            
            # 刷新UI中的背包配置显示
            self.load_inventory_config_to_ui()
            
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
    
    def set_left_hotkey(self):
        """设置左键快捷键"""
        new_hotkey = self.ui.left_hotkey_var.get().lower().strip()
        
        # 如果已有快捷键注册，先取消
        if self.left_hotkey_registered:
            try:
                keyboard.unhook_key(self.current_left_hotkey)
                self.left_hotkey_registered = False
            except:
                pass
        
        # 如果快捷键为空，只取消绑定
        if not new_hotkey:
            self.ui.left_hotkey_status_var.set("已取消")
            self.update_status("左键快捷键已取消")
            return
        
        try:
            # 注册新的快捷键
            keyboard.on_press_key(new_hotkey, self.start_left_continuous_click)
            keyboard.on_release_key(new_hotkey, self.stop_left_continuous_click)
            
            self.current_left_hotkey = new_hotkey
            self.left_hotkey_registered = True
            self.ui.left_hotkey_status_var.set(f"已设置: {new_hotkey.upper()}")
            self.update_status(f"左键快捷键 {new_hotkey.upper()} 设置成功")
            
        except Exception as e:
            messagebox.showerror("错误", f"左键快捷键设置失败: {str(e)}")
            self.ui.left_hotkey_status_var.set("设置失败")
    
    def set_right_hotkey(self):
        """设置右键快捷键"""
        new_hotkey = self.ui.right_hotkey_var.get().lower().strip()
        
        # 如果已有快捷键注册，先取消
        if self.right_hotkey_registered:
            try:
                keyboard.unhook_key(self.current_right_hotkey)
                self.right_hotkey_registered = False
            except:
                pass
        
        # 如果快捷键为空，只取消绑定
        if not new_hotkey:
            self.ui.right_hotkey_status_var.set("已取消")
            self.update_status("右键快捷键已取消")
            return
        
        try:
            # 注册新的快捷键
            keyboard.on_press_key(new_hotkey, self.start_right_continuous_click)
            keyboard.on_release_key(new_hotkey, self.stop_right_continuous_click)
            
            self.current_right_hotkey = new_hotkey
            self.right_hotkey_registered = True
            self.ui.right_hotkey_status_var.set(f"已设置: {new_hotkey.upper()}")
            self.update_status(f"右键快捷键 {new_hotkey.upper()} 设置成功")
            
        except Exception as e:
            messagebox.showerror("错误", f"右键快捷键设置失败: {str(e)}")
            self.ui.right_hotkey_status_var.set("设置失败")
    
    def start_left_continuous_click(self, e):
        """开始左键连续点击"""
        if not self.continuous_left_clicking:
            self.continuous_left_clicking = True
            thread = threading.Thread(target=self.left_continuous_click_worker)
            thread.daemon = True
            thread.start()
    
    def stop_left_continuous_click(self, e):
        """停止左键连续点击"""
        if self.continuous_left_clicking:
            self.continuous_left_clicking = False
            # 释放Ctrl键
            try:
                pyautogui.keyUp('ctrl')
            except:
                pass
    
    def start_right_continuous_click(self, e):
        """开始右键连续点击"""
        if not self.continuous_right_clicking:
            self.continuous_right_clicking = True
            thread = threading.Thread(target=self.right_continuous_click_worker)
            thread.daemon = True
            thread.start()
    
    def stop_right_continuous_click(self, e):
        """停止右键连续点击"""
        self.continuous_right_clicking = False
    
    def left_continuous_click_worker(self):
        """左键连续点击工作线程"""
        try:
            # 按下Ctrl键并获取间隔
            interval = self.get_left_click_interval()
            pyautogui.keyDown('ctrl')       
            while self.continuous_left_clicking:
                pyautogui.click()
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
                pyautogui.rightClick()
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
            messagebox.showerror("错误", str(e))
    
    def delete_selected_task(self):
        """删除选中的任务"""
        task_id = self.ui.get_selected_task_id()
        if not task_id:
            messagebox.showwarning("警告", "请先选择要删除的任务")
            return
        
        if self.task_manager.delete_task(task_id):
            self.update_status(f"任务 {task_id} 已删除")
            self.refresh_all_lists()
    
    def clear_all_tasks(self):
        """清空所有任务"""
        if not self.task_manager.tasks:
            messagebox.showinfo("提示", "没有任务需要清空")
            return
        
        if messagebox.askyesno("确认", "确定要清空所有任务吗？"):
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
    
    def set_task_control_hotkey(self):
        """设置定时任务控制快捷键"""
        new_hotkey = self.ui.task_control_hotkey_var.get().lower().strip()
        
        # 如果已有快捷键注册，先取消
        if self.task_control_hotkey_registered:
            try:
                keyboard.unhook_key(self.current_task_control_hotkey)
                self.task_control_hotkey_registered = False
            except:
                pass
        
        # 如果快捷键为空，只取消绑定
        if not new_hotkey:
            self.ui.task_control_hotkey_status_var.set("已取消")
            self.update_status("定时任务控制快捷键已取消")
            return
        
        try:
            # 注册新的快捷键
            keyboard.on_press_key(new_hotkey, self.on_task_control_hotkey_pressed)
            
            self.current_task_control_hotkey = new_hotkey
            self.task_control_hotkey_registered = True
            self.ui.task_control_hotkey_status_var.set(f"已设置: {new_hotkey.upper()}")
            self.update_status(f"定时任务控制快捷键 {new_hotkey.upper()} 设置成功")
            
        except Exception as e:
            messagebox.showerror("错误", f"定时任务控制快捷键设置失败: {str(e)}")
            self.ui.task_control_hotkey_status_var.set("设置失败")
    
    def on_task_control_hotkey_pressed(self, e):
        """处理定时任务控制快捷键按下事件"""
        try:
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
    
    # =========================== 洗练任务功能 ===========================
    
    def add_reforge_task(self):
        """添加洗练任务"""
        # 这里需要打开任务创建窗口
        self.open_task_create_window()
    
    def edit_selected_task(self):
        """编辑选中的任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            messagebox.showwarning("警告", "请先选择要编辑的任务")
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
            messagebox.showwarning("警告", "请先选择要启动的任务")
            return
        
        # 找到对应的任务ID - 修复数字任务名称问题
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            if self.task_manager.start_reforge_task(task_id):
                self.update_status(f"已启动洗练任务: {task_name}")
                self.ui.current_running_task_var.set(task_name)
                self.refresh_all_lists()
            else:
                messagebox.showwarning("警告", "任务启动失败")
    
    def delete_selected_reforge_task(self):
        """删除选中的洗练任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            messagebox.showwarning("警告", "请先选择要删除的任务")
            return
        
        # 找到对应的任务ID - 修复数字任务名称问题
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            if messagebox.askyesno("确认", f"确定要删除任务 '{task_name}' 吗？"):
                if self.task_manager.delete_reforge_task(task_id):
                    self.update_status(f"任务 '{task_name}' 已删除")
                    if self.task_manager.current_running_task == task_id:
                        self.ui.current_running_task_var.set("无")
                    self.refresh_all_lists()
    
    def stop_current_task(self):
        """停止当前正在运行的任务"""
        if self.task_manager.current_running_task:
            task_id = self.task_manager.current_running_task
            if self.task_manager.stop_reforge_task(task_id):
                self.ui.current_running_task_var.set("无")
                self.refresh_all_lists()
        else:
            messagebox.showinfo("提示", "没有正在运行的任务")
    
    def open_task_create_window(self):
        """打开任务创建窗口"""
        self.task_editor.open_task_create_window()
    
    def open_task_edit_window(self, task_id):
        """打开任务编辑窗口"""
        self.task_editor.open_task_edit_window(task_id)
    
    def edit_reforge_task_double_click(self, event):
        """双击编辑洗练任务"""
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
    
    def set_reforge_hotkey(self):
        """设置洗练任务快捷键"""
        new_hotkey = self.ui.reforge_hotkey_var.get().lower().strip()
        
        # 如果已有快捷键注册，先取消
        if self.reforge_hotkey_registered:
            try:
                keyboard.unhook_key(self.current_reforge_hotkey)
                self.reforge_hotkey_registered = False
            except:
                pass
        
        # 如果快捷键为空，只取消绑定
        if not new_hotkey:
            self.ui.reforge_hotkey_status_var.set("已取消")
            self.update_status("洗练任务快捷键已取消")
            return
        
        try:
            # 注册新的快捷键
            keyboard.on_press_key(new_hotkey, self.on_reforge_hotkey_pressed)
            
            self.current_reforge_hotkey = new_hotkey
            self.reforge_hotkey_registered = True
            self.ui.reforge_hotkey_status_var.set(f"已设置: {new_hotkey.upper()}")
            self.update_status(f"洗练任务快捷键 {new_hotkey.upper()} 设置成功")
            
        except Exception as e:
            messagebox.showerror("错误", f"洗练任务快捷键设置失败: {str(e)}")
            self.ui.reforge_hotkey_status_var.set("设置失败")
    
    def on_reforge_hotkey_pressed(self, e):
        """处理洗练任务快捷键按下事件"""
        try:
            task_name = self.ui.get_selected_reforge_task_name()
            if not task_name:
                self.update_status("请先选择洗练任务")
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
                        self.update_status(f"已停止洗练任务: {task_name}")
                        self.refresh_all_lists()
                else:
                    # 未运行，启动任务
                    if self.task_manager.start_reforge_task(task_id):
                        self.update_status(f"已启动洗练任务: {task_name}")
                        self.ui.current_running_task_var.set(task_name)
                        self.refresh_all_lists()
                    else:
                        messagebox.showwarning("警告", "任务启动失败")
                
        except Exception as e:
            self.update_status(f"洗练任务快捷键执行失败: {str(e)}")
    
    # =========================== 物品坐标功能 ===========================
    
    def set_item_coordinate(self):
        """设置物品坐标"""
        item_name = self.ui.item_var.get()
        if not item_name:
            messagebox.showwarning("警告", "请先选择物品")
            return
        
        try:
            # 获取POE窗口分辨率并检查有效性
            width, height = self.window_manager.get_poe_resolution()
            if not self.window_manager.is_valid_resolution(width, height):
                messagebox.showerror("错误", 
                    f"POE窗口分辨率无效 ({width}x{height})\n"
                    "请确保POE窗口大小在合理范围内 (800x600 - 7680x4320)")
                return
            
            # 获取当前鼠标位置（POE相对坐标）
            screen_x, screen_y = pyautogui.position()
            
            # 获取POE窗口信息
            if not self.window_manager.poe_hwnd:
                if not self.window_manager.find_poe_window():
                    messagebox.showerror("错误", "未找到POE窗口")
                    return
            
            client_rect = self.window_manager.get_client_rect(self.window_manager.poe_hwnd)
            if not client_rect:
                messagebox.showerror("错误", "获取POE窗口客户区失败")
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
                messagebox.showwarning("警告", "鼠标位置不在POE客户区内")
                
        except Exception as e:
            messagebox.showerror("错误", f"设置坐标失败: {str(e)}")
    
    def set_coord_hotkey(self):
        """设置坐标快捷键"""
        new_hotkey = self.ui.coord_hotkey_var.get().lower().strip()
        
        # 如果已有快捷键注册，先取消
        if self.coord_hotkey_registered:
            try:
                keyboard.unhook_key(self.current_coord_hotkey)
                self.coord_hotkey_registered = False
            except:
                pass
        
        # 如果快捷键为空，只取消绑定
        if not new_hotkey:
            self.ui.coord_hotkey_status_var.set("已取消")
            self.update_status("坐标快捷键已取消")
            return
        
        try:
            # 注册新的快捷键
            keyboard.on_press_key(new_hotkey, self.on_coord_hotkey_pressed)
            
            self.current_coord_hotkey = new_hotkey
            self.coord_hotkey_registered = True
            self.ui.coord_hotkey_status_var.set(f"已设置: {new_hotkey.upper()}")
            self.update_status(f"坐标快捷键 {new_hotkey.upper()} 设置成功")
            
        except Exception as e:
            messagebox.showerror("错误", f"坐标快捷键设置失败: {str(e)}")
            self.ui.coord_hotkey_status_var.set("设置失败")
    
    def on_coord_hotkey_pressed(self, e):
        """处理坐标快捷键按下事件"""
        try:
            if self.ui.item_var.get():
                self.set_item_coordinate()
            else:
                self.update_status("请先选择一个物品")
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
            item_name = self.ui.item_tree.item(item)['values'][0]
            
            # 选择物品到下拉框
            self.ui.item_var.set(item_name)
            
            self.update_status(f"已选择物品: {item_name}")
            
        except Exception as e:
            self.update_status(f"双击选择物品失败: {str(e)}")
    
    # =========================== 背包配置功能 ===========================
    
    def save_inventory_config(self):
        """保存背包配置"""
        try:
            # 从UI获取配置值
            cell_size = int(self.ui.inventory_cell_size_var.get())
            width = int(self.ui.inventory_width_var.get())
            height = int(self.ui.inventory_height_var.get())
            
            # 验证配置值的合理性
            if cell_size < 20 or cell_size > 100:
                messagebox.showerror("错误", "每格大小应在20-100像素之间")
                return
            
            if width < 1 or width > 20:
                messagebox.showerror("错误", "横向格子数应在1-20之间")
                return
                
            if height < 1 or height > 20:
                messagebox.showerror("错误", "竖向格子数应在1-20之间")
                return
            
            # 更新TaskManager中的配置
            self.task_manager.inventory_config = {
                'cell_size': cell_size,
                'width': width,
                'height': height
            }
            
            # 保存到文件
            if self.task_manager.save_inventory_config():
                messagebox.showinfo("成功", "背包配置已保存")
            else:
                messagebox.showerror("错误", "保存背包配置失败")
                
        except ValueError:
            messagebox.showerror("错误", "请输入有效的数字")
        except Exception as e:
            messagebox.showerror("错误", f"保存背包配置失败: {str(e)}")
    
    def load_inventory_config(self):
        """加载背包配置"""
        try:
            # 加载配置
            if self.task_manager.load_inventory_config():
                # 更新UI显示
                config = self.task_manager.inventory_config
                self.ui.inventory_cell_size_var.set(str(config['cell_size']))
                self.ui.inventory_width_var.set(str(config['width']))
                self.ui.inventory_height_var.set(str(config['height']))
                messagebox.showinfo("成功", "背包配置已加载")
            else:
                messagebox.showerror("错误", "加载背包配置失败")
                
        except Exception as e:
            messagebox.showerror("错误", f"加载背包配置失败: {str(e)}")
    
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
    
    # =========================== 调试功能 ===========================
    
    def print_all_processes(self):
        """打印所有进程信息"""
        self.window_manager.print_all_processes(self.ui.debug_text)
        self.update_status("已打印所有进程信息")
    
    def debug_find_poe(self):
        """调试查找POE进程"""
        self.window_manager.debug_find_poe(self.ui.debug_text)
    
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
            
            # 取消所有快捷键
            try:
                if self.left_hotkey_registered:
                    keyboard.unhook_key(self.current_left_hotkey)
                if self.right_hotkey_registered:
                    keyboard.unhook_key(self.current_right_hotkey)
                if self.task_control_hotkey_registered:
                    keyboard.unhook_key(self.current_task_control_hotkey)
                if self.coord_hotkey_registered:
                    keyboard.unhook_key(self.current_coord_hotkey)
                if self.reforge_hotkey_registered:
                    keyboard.unhook_key(self.current_reforge_hotkey)
            except:
                pass
            
            # 关闭程序
            self.root.destroy()
            
        except Exception as e:
            print(f"程序退出时发生错误: {str(e)}")
            self.root.destroy()


def main():
    """主函数"""
    root = tk.Tk()
    app = MouseKeyboardSimulator(root)
    root.mainloop()


if __name__ == "__main__":
    main()