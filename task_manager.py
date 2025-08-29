# -*- coding: utf-8 -*-
"""
任务管理模块
负责定时任务和洗练任务的管理、执行等功能
"""
import threading
import time
import json
import os
import pyautogui
import pyperclip
from tkinter import messagebox
from typing import Dict, List, Optional
from data_structures import (
    ReforgeTask, ExecutionStep, TimingTask, ItemCoordinate,
    create_reforge_task, create_execution_step,
    validate_reforge_task, validate_execution_step
)


class TaskManager:
    """任务管理器类，负责任务的创建、执行、保存等"""
    
    def __init__(self, data_parser, window_manager, update_status_callback):
        self.data_parser = data_parser
        self.window_manager = window_manager
        self.update_status = update_status_callback
        
        # 日志级别控制 (0=关闭, 1=错误, 2=警告, 3=信息, 4=详细)
        self.log_level = 3  # 默认信息级别
        # 初始化DataParser的日志设置
        self.data_parser.log_enabled = (self.log_level > 0)
        
        # 应用设置
        self.app_settings = {
            'log_level': 3,
            'window_topmost': False,
            'left_hotkey': 'f1',
            'right_hotkey': 'f2',
            'task_control_hotkey': '',
            'reforge_hotkey': '',
            'coord_hotkey': '',
            'show_task_panel': True,
            'task_panel_x': 10,
            'task_panel_y': 10
        }
        
        # 加载应用设置
        self.load_app_settings()
        
        # 定时任务相关
        self.tasks: Dict[str, TimingTask] = {}  # 存储所有定时任务
        self.task_counter: int = 0  # 任务ID计数器
        self.running_tasks: Dict[str, threading.Thread] = {}  # 正在运行的任务
        
        # 洗练任务相关
        self.reforge_tasks: Dict[str, ReforgeTask] = {}  # 存储洗练任务
        self.reforge_task_counter: int = 0
        self.current_running_task: Optional[threading.Thread] = None
        
        # 按键状态跟踪
        self.pressed_keys: set = set()
        
        # 物品坐标数据
        self.item_coordinates: Dict[str, ItemCoordinate] = {}
        self.current_resolution: Optional[tuple] = None  # 当前分辨率
        
        # 默认背包配置（用于新任务）
        self.default_inventory_config = {
            'cell_size': 30,
            'width': 12,
            'height': 5,
            'first_slot_x': -1,
            'first_slot_y': -1
        }
        
        # 移动单元格位置跟踪器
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
    
    def set_log_level(self, level):
        """设置日志级别"""
        self.log_level = level
        # 同时更新DataParser的日志设置
        self.data_parser.log_enabled = (level > 0)
        self.save_app_settings()  # 保存设置到配置文件
        if level > 0:  # 只有级别大于0时才输出设置确认信息
            self.log_info(f"日志级别已设置为: {level} ({'错误' if level == 1 else '警告' if level == 2 else '信息' if level == 3 else '详细'})")
        
    def get_app_settings_file_path(self):
        """获取应用设置配置文件路径"""
        config_dir = "configs"
        if not os.path.exists(config_dir):
            os.makedirs(config_dir)
        return os.path.join(config_dir, "应用设置.json")
    
    def save_app_settings(self):
        """保存应用设置到配置文件"""
        try:
            # 更新app_settings中的log_level
            self.app_settings['log_level'] = self.log_level
            
            file_path = self.get_app_settings_file_path()
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(self.app_settings, f, ensure_ascii=False, indent=2)
            
            return True  # 保存成功
            
        except Exception as e:
            # 这里不能使用 log_error，因为可能在初始化时调用
            print(f"保存应用设置失败: {str(e)}")
            return False  # 保存失败
    
    def load_app_settings(self):
        """从配置文件加载应用设置"""
        try:
            file_path = self.get_app_settings_file_path()
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    settings_data = json.load(f)
                
                # 更新app_settings
                self.app_settings.update(settings_data)
                
                # 加载日志级别设置
                if "log_level" in settings_data:
                    self.log_level = settings_data["log_level"]
                    # 同时更新DataParser的日志设置
                    self.data_parser.log_enabled = (self.log_level > 0)
                
        except Exception as e:
            # 这里不能使用 log_error，因为在初始化时调用
            print(f"加载应用设置失败: {str(e)}")
        
    def get_item_coordinates_file_path(self):
        """获取物品坐标配置文件路径"""
        # 确保配置目录存在
        config_dir = "configs"
        if not os.path.exists(config_dir):
            os.makedirs(config_dir)
        
        return os.path.join(config_dir, "物品坐标.json")
    
    def load_item_coordinates(self):
        """加载物品坐标数据"""
        try:
            file_path = self.get_item_coordinates_file_path()
            
            # 获取当前分辨率
            width, height = self.window_manager.get_poe_resolution()
            if width and height:
                self.current_resolution = f"{width}x{height}"
            else:
                self.current_resolution = "default"
            
            self.item_coordinates = {}
            
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                    # 获取当前分辨率的坐标数据
                    if self.current_resolution in data:
                        resolution_data = data[self.current_resolution]
                        for item_name, coords in resolution_data.items():
                            if isinstance(coords, list) and len(coords) == 2:
                                self.item_coordinates[item_name] = (coords[0], coords[1])
                    else:
                        # 当前分辨率没有数据，初始化默认物品
                        self.initialize_default_items_for_resolution()
            else:
                # 文件不存在，创建新文件并初始化
                self.initialize_default_items_for_resolution()
                
            self.log_info(f"物品坐标已加载 ({self.current_resolution})")
                
        except Exception as e:
            self.log_error(f"加载物品坐标失败: {str(e)}")
            # 出错时初始化默认物品
            self.initialize_default_items_for_resolution()
    
    def initialize_default_items_for_resolution(self):
        """为当前分辨率初始化默认物品列表"""
        item_names = [
            "通货框",
            "重铸石", 
            "点金石", 
            "混沌石",
            "改造石", 
            "富豪石",
            "制图钉",
            "蜕变石",        
            "剥离石", 
            "机会石", 
            "崇高石", 
            "祝福石", 
            "增幅石", 
            "神圣石", 
            "远古石" , 
            "瓦尔宝珠",
            "背包第一格"
        ]
        
        # 初始化内存中的坐标数据
        for item_name in item_names:
            self.item_coordinates[item_name] = (0, 0)
        
        # 保存到文件
        self.save_item_coordinates()
    
    def save_item_coordinates(self):
        """保存物品坐标数据"""
        try:
            file_path = self.get_item_coordinates_file_path()
            
            # 加载现有数据
            data = {}
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            
            # 更新当前分辨率的数据
            if not hasattr(self, 'current_resolution') or not self.current_resolution:
                width, height = self.window_manager.get_poe_resolution()
                self.current_resolution = f"{width}x{height}" if width and height else "default"
            
            data[self.current_resolution] = {}
            for item_name, coords in self.item_coordinates.items():
                data[self.current_resolution][item_name] = [coords[0], coords[1]]
            
            # 保存到文件
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            self.log_info(f"物品坐标已保存 ({self.current_resolution})")
            return True
            
        except Exception as e:
            self.log_error(f"保存物品坐标失败: {str(e)}")
            return False
    
    def get_inventory_config_file_path(self):
        """获取背包配置文件路径"""
        # 确保配置目录存在
        config_dir = "configs"
        if not os.path.exists(config_dir):
            os.makedirs(config_dir)
        
        return os.path.join(config_dir, "背包配置.json")
    
    def save_inventory_config(self):
        """保存背包配置"""
        try:
            # 验证当前配置数据的有效性
            if not self.inventory_config or not isinstance(self.inventory_config, dict):
                self.log_warning("背包配置数据无效，跳过保存")
                return False
            
            # 验证必需的字段
            required_fields = ['cell_size', 'width', 'height']
            for field in required_fields:
                if field not in self.inventory_config:
                    self.log_warning(f"背包配置缺少必需字段 {field}，跳过保存")
                    return False
                
                # 验证数值有效性
                value = self.inventory_config[field]
                if not isinstance(value, (int, float)) or value <= 0:
                    self.log_warning(f"背包配置字段 {field} 的值无效 ({value})，跳过保存")
                    return False
            
            file_path = self.get_inventory_config_file_path()
            
            # 加载现有数据
            data = {}
            if os.path.exists(file_path):
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                except json.JSONDecodeError:
                    self.log_warning("配置文件损坏，将重新创建")
                    data = {}
            
            # 获取当前分辨率
            width, height = self.window_manager.get_poe_resolution()
            current_resolution = f"{width}x{height}" if width and height else "default"
            
            # 更新当前分辨率的数据
            data[current_resolution] = self.inventory_config.copy()  # 使用副本避免引用问题
            
            # 保存到文件
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            self.log_info(f"背包配置已保存 ({current_resolution})")
            return True
        except Exception as e:
            self.log_error(f"保存背包配置失败: {str(e)}")
            return False
    
    def load_inventory_config(self):
        """加载背包配置数据"""
        try:
            file_path = self.get_inventory_config_file_path()
            
            # 获取当前分辨率
            width, height = self.window_manager.get_poe_resolution()
            current_resolution = f"{width}x{height}" if width and height else "default"
            
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                    # 获取当前分辨率的配置数据
                    if current_resolution in data:
                        loaded_config = data[current_resolution]
                        # 验证配置数据的完整性
                        if all(key in loaded_config for key in ['cell_size', 'width', 'height']):
                            self.inventory_config = loaded_config
                        else:
                            # 配置不完整，使用默认值并补充缺失项
                            for key, default_value in {'cell_size': 30, 'width': 12, 'height': 5}.items():
                                if key not in loaded_config:
                                    loaded_config[key] = default_value
                            self.inventory_config = loaded_config
                            # 只在用户明确操作时才保存，避免自动覆盖
                            self.log_info("背包配置不完整，已补充默认值（需手动保存）")
                    else:
                        # 当前分辨率没有配置，使用默认配置（不自动保存）
                        self.inventory_config = {'cell_size': 30, 'width': 12, 'height': 5}
                        self.log_info(f"分辨率 {current_resolution} 没有配置，使用默认值（需手动保存）")
            else:
                # 文件不存在，使用默认配置（不自动保存）
                self.inventory_config = {'cell_size': 30, 'width': 12, 'height': 5}
                self.log_info("配置文件不存在，使用默认配置（需手动保存）")
            
            self.log_info(f"背包配置已加载 ({current_resolution})")
            return True
        except Exception as e:
            self.log_error(f"加载背包配置失败: {str(e)}")
            return False
    
    # =========================== 定时任务管理 ===========================
    
    def add_task(self, key, interval, active=True):
        """添加新的定时任务"""
        if not key:
            raise ValueError("请输入要按的键")
            
        if interval < 50:
            raise ValueError("间隔时间不能小于50毫秒")
        
        # 创建新任务
        self.task_counter += 1
        task_id = self.task_counter
        
        task = {
            'id': task_id,
            'key': key,
            'interval': interval,
            'active': active,
            'status': '已停止',
            'thread': None,
            'running': False
        }
        
        self.tasks[task_id] = task
        self.save_tasks()
        return task_id
    
    def delete_task(self, task_id):
        """删除指定任务"""
        if task_id in self.tasks:
            task = self.tasks[task_id]
            
            # 停止任务
            if task['running']:
                task['running'] = False
            
            # 删除任务
            del self.tasks[task_id]
            self.save_tasks()
            return True
        return False
    
    def clear_all_tasks(self):
        """清空所有任务"""
        # 停止所有运行中的任务
        for task_id, task in self.tasks.items():
            if task['running']:
                task['running'] = False
        
        self.tasks.clear()
        self.task_counter = 0
        self.save_tasks()
    
    def start_all_active_tasks(self):
        """启动所有激活的任务"""
        active_tasks = [task for task in self.tasks.values() if task.get('active', True) and not task['running']]
        started_count = 0
        
        for task in active_tasks:
            self.start_task(task['id'])
            started_count += 1
        
        return started_count
    
    def stop_all_tasks(self):
        """停止所有运行中的任务"""
        # 停止普通任务
        running_tasks = [task for task in self.tasks.values() if task['running']]
        stopped_count = 0
        
        for task in running_tasks:
            self.stop_task(task['id'])
            stopped_count += 1
        
        # 停止洗练任务
        running_reforge_tasks = [task for task in self.reforge_tasks.values() if task.is_running]
        for task in running_reforge_tasks:
            self.stop_reforge_task(task.id)
            stopped_count += 1
        
        # 触发UI更新
        if stopped_count > 0:
            self.log_info(f"已停止 {stopped_count} 个运行中的任务")
            # 通知UI更新任务列表状态
            if hasattr(self, '_ui_update_callback'):
                self._ui_update_callback()
        
        return stopped_count
    
    def start_task(self, task_id):
        """启动指定任务"""
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        if task['running']:
            return False
        
        task['running'] = True
        task['status'] = '运行中'
        
        # 创建并启动线程
        thread = threading.Thread(target=self.task_worker, args=(task_id,))
        thread.daemon = True
        task['thread'] = thread
        thread.start()
        
        return True
    
    def stop_task(self, task_id):
        """停止指定任务"""
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        if not task['running']:
            return False
        
        task['running'] = False
        task['status'] = '已停止'
        
        # 触发UI更新
        if hasattr(self, '_ui_update_callback'):
            self._ui_update_callback()
            
        return True
    
    def task_worker(self, task_id):
        """任务工作线程"""
        task = self.tasks[task_id]
        key = task['key']
        interval = task['interval'] / 1000.0  # 转换为秒
        
        try:
            while task['running']:
                # 检查POE窗口是否在前台
                is_foreground, status = self.window_manager.is_poe_window_foreground()
                if not is_foreground:
                    self.log_warning(f"⚠ POE窗口不在前台({status})，停止定时任务 {task_id}")
                    task['running'] = False
                    task['status'] = '已停止'
                    # 延迟触发UI更新，避免线程冲突
                    if hasattr(self, '_ui_update_callback'):
                        try:
                            self._ui_update_callback()
                        except Exception as ui_error:
                            self.log_debug(f"UI更新失败 (忽略): {str(ui_error)}")
                    break
                
                # 执行按键操作
                try:
                    pyautogui.press(key)
                except Exception as press_error:
                    self.log_error(f"⚠ 任务 {task_id} 按键 '{key}' 执行失败: {str(press_error)}")
                    # 按键失败不中断任务，继续下一次循环
                
                time.sleep(interval)
        except Exception as e:
            self.log_error(f"⚠ 任务 {task_id} 执行出错: {str(e)}")
            # 记录更详细的错误信息
            import traceback
            self.log_debug(f"详细错误信息: {traceback.format_exc()}")
        finally:
            task['running'] = False
            task['status'] = '已停止'
    
    def toggle_task_active_state(self, task_id):
        """切换任务激活状态"""
        if task_id in self.tasks:
            task = self.tasks[task_id]
            task['active'] = not task.get('active', True)
            self.save_tasks()
            return task['active']
        return None
    
    def save_tasks(self):
        """保存定时任务到文件"""
        try:
            # 准备要保存的数据
            tasks_data = {
                'task_counter': self.task_counter,
                'tasks': {}
            }
            
            # 转换任务数据为可序列化的格式
            for task_id, task in self.tasks.items():
                tasks_data['tasks'][str(task_id)] = {
                    'id': task['id'],
                    'key': task['key'],
                    'interval': task['interval'],
                    'active': task.get('active', True),
                    'status': '已停止',  # 保存时不保存运行状态
                    'running': False
                }
            
            # 写入文件
            with open("./configs/定时任务.json", "w", encoding="utf-8") as f:
                json.dump(tasks_data, f, ensure_ascii=False, indent=2)
            
            return True  # 保存成功
                
        except Exception as e:
            self.log_error(f"保存定时任务失败: {str(e)}")
            return False  # 保存失败
    
    def load_tasks(self):
        """从文件加载定时任务"""
        try:
            if not os.path.exists("./configs/定时任务.json"):
                return 0
                
            with open("./configs/定时任务.json", "r", encoding="utf-8") as f:
                tasks_data = json.load(f)
            
            # 清空现有任务
            self.tasks.clear()
            
            # 恢复任务计数器
            self.task_counter = tasks_data.get('task_counter', 0)
            
            # 加载任务数据
            for task_id_str, task_data in tasks_data.get('tasks', {}).items():
                task_id = int(task_id_str)
                task = {
                    'id': task_data['id'],
                    'key': task_data['key'],
                    'interval': task_data['interval'],
                    'active': task_data.get('active', True),
                    'status': '已停止',  # 启动时所有任务都是停止状态
                    'running': False,
                    'thread': None
                }
                
                self.tasks[task_id] = task
            
            return len(self.tasks)
            
        except Exception as e:
            self.log_error(f"加载定时任务失败: {str(e)}")
            return 0
    
    # =========================== 洗练任务管理 ===========================
    
    def add_reforge_task(self, name: str, loop_count: int, interval: float, execution_steps: List[dict], description: str = "") -> str:
        """添加洗练任务"""
        if not name.strip():
            raise ValueError("任务名称不能为空")
        
        # 检查名称是否重复
        for task in self.reforge_tasks.values():
            if task.name == name.strip():
                raise ValueError("任务名称已存在")
        
        # 创建新任务
        self.reforge_task_counter += 1
        task_id = str(self.reforge_task_counter)
        
        # 获取当前分辨率
        current_resolution = self.window_manager.get_current_resolution_string()
        
        # 转换执行步骤为新格式
        steps = []
        for step_data in execution_steps:
            if isinstance(step_data, dict):
                step = ExecutionStep(
                    step=step_data.get('step', 0),
                    type=step_data.get('type', ''),
                    params=step_data.get('params', {}),
                    description=step_data.get('description', '')
                )
                steps.append(step)
        
        # 创建默认背包配置
        from data_structures import InventoryConfig
        default_inventory = InventoryConfig(
            cell_size=self.default_inventory_config['cell_size'],
            width=self.default_inventory_config['width'],
            height=self.default_inventory_config['height'],
            first_slot_x=self.default_inventory_config['first_slot_x'],
            first_slot_y=self.default_inventory_config['first_slot_y']
        )
        
        # 创建任务对象
        task = create_reforge_task(
            task_id=task_id,
            name=name.strip(),
            description=description.strip(),
            loop_count=loop_count,
            interval=interval,
            execution_steps=steps,
            resolution=current_resolution,
            inventory_config=default_inventory
        )
        
        self.reforge_tasks[task_id] = task
        self.save_reforge_tasks()
        return task_id
    
    def delete_reforge_task(self, task_id):
        """删除洗练任务"""
        if task_id in self.reforge_tasks:
            task = self.reforge_tasks[task_id]
            
            # 停止任务
            if task.is_running:
                task.is_running = False
                if self.current_running_task == task_id:
                    self.current_running_task = None
            
            # 删除任务
            del self.reforge_tasks[task_id]
            self.save_reforge_tasks()
            
            # 触发UI更新
            if hasattr(self, '_ui_update_callback'):
                self._ui_update_callback()
            
            return True
        return False
    
    def generate_task_id(self):
        """生成新的任务ID"""
        self.reforge_task_counter += 1
        return str(self.reforge_task_counter)
    
    def start_reforge_task(self, task_id):
        """启动洗练任务"""
        if task_id not in self.reforge_tasks:
            return False
        
        task = self.reforge_tasks[task_id]
        if task.is_running:
            return False
        
        # 检查是否为子任务（以"子任务-"开头的任务不能直接启动）
        task_name_str = str(task.name)
        if task_name_str.startswith("子任务-"):
            error_msg = f"子任务 '{task_name_str}' 不能直接启动，只能通过引用任务功能调用"
            task._last_start_error = error_msg
            self.log_warning(f"⚠ {error_msg}")
            return False
        
        # 检查分辨率是否匹配
        compatible, error_msg = self.check_task_resolution_compatibility(task)
        if not compatible:
            # 将错误信息存储到任务对象中，供UI使用
            task._last_start_error = error_msg
            return False
        
        # 清除之前的错误信息
        if hasattr(task, '_last_start_error'):
            delattr(task, '_last_start_error')
        
        # 停止当前运行的任务
        if self.current_running_task:
            self.stop_reforge_task(self.current_running_task)
        
        task.is_running = True
        self.current_running_task = task_id
        
        # 创建并启动线程
        thread = threading.Thread(target=self.reforge_task_worker, args=(task_id,))
        thread.daemon = True
        thread.start()
        
        return True
    
    def check_task_resolution_compatibility(self, task):
        """检查任务分辨率与当前游戏窗口分辨率是否兼容"""
        try:
            # 获取任务的分辨率
            task_resolution = getattr(task, 'resolution', None)
            if not task_resolution or task_resolution == '未知':
                self.log_warning(f"⚠ 任务 '{task.name}' 没有设置分辨率信息，建议重新编辑任务设置分辨率")
                return True, None  # 对于没有分辨率信息的旧任务，允许启动但给出警告
            
            # 获取当前游戏窗口分辨率
            current_resolution = self.window_manager.get_current_resolution_string()
            if current_resolution == '未知':
                error_msg = "无法获取当前游戏窗口分辨率，请确保POE游戏已启动并且窗口可见。"
                self.log_error(f"✗ {error_msg}")
                return False, error_msg
            
            # 比较分辨率
            if task_resolution != current_resolution:
                error_msg = f"分辨率不匹配！\n\n任务分辨率: {task_resolution}\n当前分辨率: {current_resolution}\n\n解决方案：\n1. 调整游戏窗口分辨率至 {task_resolution}\n2. 或编辑任务，修改分辨率设置为 {current_resolution}"
                self.log_error(f"✗ 分辨率不匹配！")
                self.log_error(f"   任务分辨率: {task_resolution}")
                self.log_error(f"   当前分辨率: {current_resolution}")
                self.log_error(f"   请调整游戏窗口分辨率或编辑任务分辨率设置")
                return False, error_msg
            
            self.log_info(f"✓ 分辨率检查通过: {current_resolution}")
            return True, None
            
        except Exception as e:
            error_msg = f"分辨率检查失败: {str(e)}"
            self.log_error(f"✗ {error_msg}")
            return False, error_msg
    
    def stop_reforge_task(self, task_id):
        """停止洗练任务"""
        if task_id in self.reforge_tasks:
            task = self.reforge_tasks[task_id]
            task.is_running = False
            
            if self.current_running_task == task_id:
                self.current_running_task = None
                
                # 停止任务时释放所有按下的按键
                if self.pressed_keys:
                    self.log_debug("任务已停止，正在释放按下的按键...")
                    self.release_all_pressed_keys()
            
            # 触发UI更新
            if hasattr(self, '_ui_update_callback'):
                self._ui_update_callback()
            
            return True
        return False
    
    def reforge_task_worker(self, task_id):
        """洗练任务工作线程"""
        try:
            task = self.reforge_tasks[task_id]
            task_name = task.name
            loop_count = task.loop_count
            interval = task.interval
            execution_steps = task.execution_steps
            
            # 设置当前任务引用，供背包配置方法使用
            self._current_task = task
            
            # 初始化移动单元格位置跟踪器（每次任务开始时重置）
            # 检查是否有设置的起始位置
            if hasattr(task, 'start_position') and task.start_position:
                self.current_cell_row = task.start_position[0]  # 使用设置的起始行
                self.current_cell_col = task.start_position[1]  # 使用设置的起始列
                start_pos_display = f"第{self.current_cell_row+1}行第{self.current_cell_col+1}列"
            else:
                self.current_cell_row = 0  # 默认从第0行开始（0-based）
                self.current_cell_col = 0  # 默认从第0列开始（0-based）
                start_pos_display = "第1行第1列 (默认)"
            
            self.log_info(f"开始执行洗练任务: {task_name}")
            self.log_debug(f"   → 初始化位置跟踪器: {start_pos_display}")

            
            # 验证任务坐标配置
            problematic_steps = self.validate_task_coordinates(execution_steps, task)
            if problematic_steps:
                self.log_error("⚠ 坐标验证失败，任务停止执行")
                self.log_error("发现的问题:")
                for step_info in problematic_steps:
                    self.log_error(f"  • {step_info}")
                
                self.log_error("")  # 空行分隔
                self.log_error("💡 解决方案:")
                self.log_error("1. 检查POE窗口: 确保游戏已启动且窗口可见")
                self.log_error("2. 重新设置坐标: 物品坐标设置→设置坐标→保存")
                self.log_error("3. 检查配置: 确认坐标参数和物品名称正确")
                self.log_error("4. 重启应用: 如问题持续请重启应用重新配置")
                self.log_error("")  # 空行分隔
                
                self.stop_reforge_task(task_id)
                return
            
            # 执行任务循环
            current_loop = 0
            while task.is_running:
                current_loop += 1
                
                # 检查POE窗口状态
                window_available, window_status = self.window_manager.is_poe_window_available()
                if not window_available:
                    self.log_warning(f"⚠ POE窗口不可用({window_status})，停止所有任务")
                    self.stop_all_tasks()
                    break
                
                # 检查POE窗口是否在前台
                is_foreground, foreground_status = self.window_manager.is_poe_window_foreground()
                if not is_foreground:
                    self.log_warning(f"⚠ POE窗口不在前台({foreground_status})，停止所有任务")
                    self.stop_all_tasks()
                    break
                
                # 检查鼠标是否在POE窗口内
                mouse_in_window, mouse_status = self.window_manager.is_mouse_in_poe_window()
                if not mouse_in_window:
                    self.log_warning(f"⚠ 鼠标移出POE窗口({mouse_status})，停止所有任务")
                    self.stop_all_tasks()
                    break
                
                if loop_count > 0:
                    if current_loop > loop_count:
                        break
                    self.log_info(f"========== 第 {current_loop}/{loop_count} 次循环 =========")
                else:
                    self.log_info(f"========== 第 {current_loop} 次循环 (无限) =========")
                
                # 不重置背包位置和标记，让它们在整个任务期间保持状态
                
                # 执行步骤序列
                self.execute_steps_with_loops(execution_steps, task)
                
                if not task.is_running:
                    break
                

                
                # 循环间隔
                if interval > 0:
                    self.log_debug(f"循环间隔等待 {interval} 秒...")
                    time.sleep(interval)
                    
        except Exception as e:
            self.log_error(f"洗练任务执行出错: {str(e)}")
        finally:
            # 清除当前任务引用
            self._current_task = None
            
            if task_id in self.reforge_tasks:
                task = self.reforge_tasks[task_id]
                task.is_running = False
                
                if self.current_running_task == task_id:
                    self.current_running_task = None
                
                # 任务结束时释放所有按下的按键
                if self.pressed_keys:
                    self.log_debug("任务执行完成，正在释放按下的按键...")
                    self.release_all_pressed_keys()
                
                # 触发UI更新
                if hasattr(self, '_ui_update_callback'):
                    self._ui_update_callback()
    
    def save_reforge_tasks(self):
        """保存洗练任务到文件"""
        try:
            # 准备要保存的数据
            tasks_data = {
                'task_counter': self.reforge_task_counter,
                'tasks': {}
            }
            
            # 转换任务数据为可序列化的格式
            for task_id, task in self.reforge_tasks.items():
                # 转换执行步骤为字典格式
                execution_steps = []
                for step in task.execution_steps:
                    if hasattr(step, 'step'):
                        # ExecutionStep对象转为字典
                        step_dict = {
                            'step': step.step,
                            'type': step.type,
                            'params': step.params if isinstance(step.params, dict) else step.params.__dict__,
                            'description': step.description
                        }
                    else:
                        # 已经是字典格式
                        step_dict = step
                    execution_steps.append(step_dict)
                
                # 处理背包配置
                inventory_config = None
                if hasattr(task, 'inventory_config') and task.inventory_config:
                    # 确保保存的值都在合理范围内
                    cell_size = task.inventory_config.cell_size if (20 <= task.inventory_config.cell_size <= 100) else 30
                    width = task.inventory_config.width if (1 <= task.inventory_config.width <= 20) else 12
                    height = task.inventory_config.height if (1 <= task.inventory_config.height <= 20) else 5
                    
                    inventory_config = {
                        'cell_size': cell_size,
                        'width': width,
                        'height': height,
                        'first_slot_x': getattr(task.inventory_config, 'first_slot_x', 0),
                        'first_slot_y': getattr(task.inventory_config, 'first_slot_y', 0)
                    }
                
                tasks_data['tasks'][str(task_id)] = {
                    'id': task.id,
                    'name': task.name,
                    'description': getattr(task, 'description', ''),
                    'loop_count': task.loop_count,
                    'interval': task.interval,
                    'status': '已停止',  # 保存时不保存运行状态
                    'running': False,
                    'execution_steps': execution_steps,
                    'resolution': getattr(task, 'resolution', None),
                    'inventory_config': inventory_config,
                    'start_position': getattr(task, 'start_position', None)  # 保存起始位置
                }
            
            # 写入文件
            with open("./configs/洗练任务.json", "w", encoding="utf-8") as f:
                json.dump(tasks_data, f, ensure_ascii=False, indent=2)
            
            return True  # 保存成功
                
        except Exception as e:
            self.log_error(f"保存洗练任务失败: {str(e)}")
            return False  # 保存失败
    
    def load_reforge_tasks(self):
        """从文件加载洗练任务"""
        try:
            if not os.path.exists("./configs/洗练任务.json"):
                return 0
                
            with open("./configs/洗练任务.json", "r", encoding="utf-8") as f:
                tasks_data = json.load(f)
            
            # 清空现有任务
            self.reforge_tasks.clear()
            
            # 恢复任务计数器
            self.reforge_task_counter = tasks_data.get('task_counter', 0)
            
            # 加载任务数据 - 使用新格式
            for task_id_str, task_data in tasks_data.get('tasks', {}).items():
                task_id = task_id_str  # 使用字符串ID
                
                # 转换执行步骤为新格式
                steps = []
                for step_data in task_data.get('execution_steps', []):
                    if isinstance(step_data, dict):
                        step = ExecutionStep(
                            step=step_data.get('step', 0),
                            type=step_data.get('type', ''),
                            params=step_data.get('params', {}),
                            description=step_data.get('description', '')
                        )
                        steps.append(step)
                
                # 处理背包配置
                inventory_config = None
                if 'inventory_config' in task_data and task_data['inventory_config']:
                    from data_structures import InventoryConfig
                    config_data = task_data['inventory_config']
                    # 验证并修正配置数据
                    cell_size = config_data.get('cell_size', 30)
                    width = config_data.get('width', 12)
                    height = config_data.get('height', 5)
                    first_slot_x = config_data.get('first_slot_x', -1)
                    first_slot_y = config_data.get('first_slot_y', -1)
                    
                    # 确保数值在合理范围内
                    if cell_size <= 0 or cell_size > 100:
                        cell_size = 30
                    if width <= 0 or width > 20:
                        width = 12
                    if height <= 0 or height > 20:
                        height = 5
                    
                    inventory_config = InventoryConfig(
                        cell_size=cell_size,
                        width=width,
                        height=height,
                        first_slot_x=first_slot_x,
                        first_slot_y=first_slot_y
                    )
                else:
                    # 为旧任务创建默认背包配置
                    from data_structures import InventoryConfig
                    inventory_config = InventoryConfig(
                        cell_size=self.default_inventory_config['cell_size'],
                        width=self.default_inventory_config['width'],
                        height=self.default_inventory_config['height'],
                        first_slot_x=-1,
                        first_slot_y=-1
                    )
                
                # 创建ReforgeTask对象
                task = create_reforge_task(
                    task_id=task_data.get('id', task_id),
                    name=task_data['name'],
                    description=task_data.get('description', ''),
                    loop_count=task_data['loop_count'],
                    interval=task_data['interval'],
                    execution_steps=steps,
                    resolution=task_data.get('resolution', None),
                    inventory_config=inventory_config
                )
                
                # 加载起始位置信息
                if 'start_position' in task_data and task_data['start_position']:
                    task.start_position = tuple(task_data['start_position'])  # 转换为元组
                
                self.reforge_tasks[task_id] = task
            
            return len(self.reforge_tasks)
            
        except Exception as e:
            self.log_error(f"加载洗练任务失败: {str(e)}")
            return 0
    
    # =========================== 任务执行相关 ===========================
    
    def check_poe_window_before_execution(self, check_mouse_position=True):
        """在执行步骤前检查POE窗口状态和鼠标位置"""
        # 检查POE窗口状态
        window_available, window_status = self.window_manager.is_poe_window_available()
        if not window_available:
            self.log_warning(f"   ⚠ POE窗口不可用({window_status})，停止所有任务")
            self.stop_all_tasks()
            return False
        
        # 检查鼠标是否在POE窗口内（对于鼠标移动步骤跳过此检查）
        if check_mouse_position:
            mouse_in_window, mouse_status = self.window_manager.is_mouse_in_poe_window()
            if not mouse_in_window:
                self.log_warning(f"   ⚠ 鼠标移出POE窗口({mouse_status})，停止所有任务")
                self.stop_all_tasks()
                return False
            
        return True
    
    def validate_task_coordinates(self, execution_steps, task=None):
        """验证任务中的坐标配置，检查是否有会导致鼠标移动到(0,0)的配置"""
        problematic_steps = []
        
        # 首先检查POE窗口是否可用
        window_available, window_status = self.window_manager.is_poe_window_available()
        if not window_available:
            problematic_steps.append(f"POE窗口不可用({window_status}) - 请确保POE游戏已启动且窗口可见")
            return problematic_steps
        
        for step in execution_steps:
            # 兼容对象和字典格式
            if hasattr(step, 'type'):
                step_type = step.type
                params = step.params
            else:
                step_type = step.get('type', '')
                params = step.get('params', {})
            
            if step_type == "mouse_move":
                if params.get('type') == 'coordinate':
                    poe_x, poe_y = params.get('x', 0), params.get('y', 0)
                    # 检查POE坐标本身是否为(0,0)
                    if poe_x == 0 and poe_y == 0:
                        problematic_steps.append(f"鼠标移动步骤：POE坐标为(0,0) - 请检查任务配置中的坐标参数")
                        continue
                    # 将POE坐标转换为屏幕坐标
                    screen_x, screen_y = self.window_manager.poe_to_screen_coordinates(poe_x, poe_y)
                    if screen_x is not None and screen_y is not None and screen_x == 0 and screen_y == 0:
                        problematic_steps.append(f"鼠标移动步骤：POE坐标({poe_x}, {poe_y})转换后为(0,0) - 坐标可能超出窗口范围")
                elif params.get('type') == 'item':
                    item_name = params.get('item_name')
                    if item_name:
                        if item_name not in self.item_coordinates:
                            problematic_steps.append(f"物品移动步骤：物品'{item_name}'未配置坐标 - 请在物品坐标设置中添加该物品")
                            continue
                        
                        poe_x, poe_y = self.item_coordinates[item_name]
                        # 检查物品坐标本身是否为(0,0)
                        if poe_x == 0 and poe_y == 0:
                            problematic_steps.append(f"物品移动步骤：物品'{item_name}'POE坐标为(0,0) - 请重新设置该物品的坐标")
                            continue
                        screen_x, screen_y = self.window_manager.poe_to_screen_coordinates(poe_x, poe_y)
                        if screen_x is not None and screen_y is not None and screen_x == 0 and screen_y == 0:
                            problematic_steps.append(f"物品移动步骤：物品'{item_name}'坐标({poe_x}, {poe_y})转换后为(0,0) - 坐标可能已失效，请重新设置")
            
            elif step_type == "backpack_position":
                # 背包位置检查任务配置中的背包第一格坐标
                if task is None:
                    problematic_steps.append("背包位置步骤：无法获取任务信息 - 请重新启动任务")
                    continue
                    
                if not hasattr(task, 'inventory_config') or not task.inventory_config:
                    problematic_steps.append("背包位置步骤：任务未配置背包设置 - 请在任务编辑中配置背包参数")
                    continue
                
                first_slot_x = getattr(task.inventory_config, 'first_slot_x', -1)
                first_slot_y = getattr(task.inventory_config, 'first_slot_y', -1)
                    
                if first_slot_x == -1 or first_slot_y == -1:
                    problematic_steps.append("背包位置步骤：背包第一格坐标未设置 - 请在任务编辑中设置背包第一格的正确位置")
            
            elif step_type == "move_cell":
                # 移动单元格检查参数
                rows = params.get('rows')
                cols = params.get('cols')
                if rows is None or cols is None:
                    problematic_steps.append("移动单元格步骤：缺少行数或列数参数")
                # 允许行数和列数同时为0，表示移动到上一次背包位置
            
            elif step_type == "move_to_bag_index":
                # 移动到背包索引位置不需要参数检查
                pass
        
        return problematic_steps
    
    def execute_step(self, step_type, params):
        """执行任务步骤"""
        try:
            if step_type == "mouse_move":
                # 检查POE窗口状态（跳过鼠标位置检查，因为这个步骤本身就是移动鼠标）
                if not self.check_poe_window_before_execution(check_mouse_position=False):
                    return True  # 返回True停止任务
                
                # 鼠标移动
                if params['type'] == 'coordinate':
                    poe_x, poe_y = params['x'], params['y']
                    # 将POE坐标转换为屏幕坐标
                    screen_x, screen_y = self.window_manager.poe_to_screen_coordinates(poe_x, poe_y)
                    
                    if screen_x is not None and screen_y is not None:
                        pyautogui.moveTo(screen_x, screen_y)
                        self.log_debug(f"   ✓ 鼠标移动到POE坐标 ({poe_x}, {poe_y}) -> 屏幕坐标 ({screen_x}, {screen_y})")
                    else:
                        self.log_warning(f"   ⚠ 警告：POE坐标 ({poe_x}, {poe_y}) 无效或POE窗口未找到")
                elif params['type'] == 'item':
                    item_name = params['item_name']
                    check_quantity = params.get('check_quantity', False)
                    
                    if item_name in self.item_coordinates:
                        poe_x, poe_y = self.item_coordinates[item_name]
                        # 将POE坐标转换为屏幕坐标
                        screen_x, screen_y = self.window_manager.poe_to_screen_coordinates(poe_x, poe_y)
                        
                        if screen_x is not None and screen_y is not None:
                            pyautogui.moveTo(screen_x, screen_y)
                            self.log_debug(f"   ✓ 鼠标移动到物品 {item_name} POE坐标 ({poe_x}, {poe_y}) -> 屏幕坐标 ({screen_x}, {screen_y})")
                            
                            # 如果需要检测物品数量
                            if check_quantity:
                                self.log_debug(f"   → 开始检测物品数量")
                                quantity_result = self.check_item_quantity_with_subitems(item_name)
                                if quantity_result is None:
                                    self.log_error("   ✗ 所有位置都没有检测到物品数量，停止任务")
                                    return True  # 停止任务
                                else:
                                    found_item, quantity = quantity_result
                                    if found_item != item_name:
                                        self.log_info(f"   ✓ 在子项 {found_item} 检测到物品数量: {quantity}")
                                    else:
                                        self.log_info(f"   ✓ 检测到物品数量: {quantity}")
                        else:
                            self.log_warning(f"   ⚠ 警告：物品 {item_name} POE坐标 ({poe_x}, {poe_y}) 无效或POE窗口未找到")
                    else:
                        self.log_warning(f"   ⚠ 警告：物品 {item_name} 坐标未设置")
                        
            elif step_type == "delay":
                # 延迟
                delay_ms = params['delay_ms']
                time.sleep(delay_ms / 1000.0)
                self.log_debug(f"   ✓ 延迟 {delay_ms} 毫秒")
                
            elif step_type == "click":
                # 检查POE窗口状态和鼠标位置
                if not self.check_poe_window_before_execution():
                    return True  # 返回True停止任务
                
                # 点击
                click_type = params['click_type']
                check_item_picked = params.get('check_item_picked', False)
                
                if click_type == "左键点击":
                    if check_item_picked:
                        # 需要检查物品是否被拾取
                        self.log_debug(f"   → 执行左键点击（检查物品拾取）")
                        max_retries = 5
                        for retry in range(max_retries):
                            # 清空剪贴板
                            pyperclip.copy("")
                            #time.sleep(0.05)
                            
                            # 执行左键点击
                            pyautogui.click()
                            time.sleep(0.03)  # 等待物品被拾取，增加延迟
                            
                            # 复制物品信息（Ctrl+C）
                            pyautogui.hotkey('ctrl', 'c')
                            time.sleep(0.05)  # 等待复制完成，增加延迟
                            
                            # 检查剪贴板是否有内容
                            clipboard_content = pyperclip.paste()
                            if clipboard_content and clipboard_content.strip():
                                self.log_debug(f"   ✓ 物品已被拾取（第{retry+1}次尝试）")
                                # 打印剪贴板内容的前100个字符
                                content_preview = clipboard_content[:100] + "..." if len(clipboard_content) > 100 else clipboard_content
                                self.log_info(f"   → 检测到物品信息：{content_preview.replace(chr(10), ' ')}")
                                break
                            else:
                                if retry < max_retries - 1:
                                    self.log_debug(f"   → 物品未被拾取，剪贴板为空，重试（{retry+1}/{max_retries}）")
                                else:
                                    self.log_warning(f"   ⚠ 物品拾取失败，已尝试{max_retries}次，剪贴板仍为空")
                                    break  # 跳出最近的循环
                    else:
                        # 普通左键点击
                        pyautogui.click()
                        self.log_debug(f"   ✓ 执行左键点击")
                elif click_type == "右键点击":
                    pyautogui.rightClick()
                    self.log_debug(f"   ✓ 执行右键点击")
                    
            elif step_type == "keyboard":
                # 键盘操作
                action = params['action']
                key = params['key']
                
                if action == "press":
                    # 完整按键（按下+松开）
                    pyautogui.press(key)
                    self.log_debug(f"   ✓ 按键 {key.upper()}")
                elif action == "keydown":
                    # 按下并保持
                    normalized_key = self.normalize_key_name(key)
                    self.log_debug(f"   → 原始按键: {key}, 标准化后: {normalized_key}")
                    
                    pyautogui.keyDown(normalized_key)
                    self.pressed_keys.add(normalized_key.lower())  # 记录按下的按键
                    self.log_debug(f"   ✓ 按下 {normalized_key.upper()}")
                elif action == "keyup":
                    # 松开按键
                    normalized_key = self.normalize_key_name(key)
                    self.log_debug(f"   → 原始按键: {key}, 标准化后: {normalized_key}")
                    
                    pyautogui.keyUp(normalized_key)
                    self.pressed_keys.discard(normalized_key.lower())  # 移除松开的按键
                    self.log_debug(f"   ✓ 松开 {normalized_key.upper()}")
                    
            elif step_type == "reforge_item":
                # 检查POE窗口状态和鼠标位置
                if not self.check_poe_window_before_execution():
                    return True  # 返回True停止任务
                
                pyperclip.copy("")
                time.sleep(0.05)
                # 洗练物品流程：循环检查物品直到符合条件
                self.log_info(f"   → 开始洗练物品流程...")        
                # 获取物品信息：按住CTRL+ALT，按C，松开CTRL+ALT，读取剪切板
                # 按住 CTRL 和 ALT
                pyautogui.keyDown('ctrl')
                pyautogui.keyDown('alt')
                
                # 按 C 键
                pyautogui.press('c')
                
                # 松开 CTRL 和 ALT
                pyautogui.keyUp('alt')
                pyautogui.keyUp('ctrl')
                
                # 等待 50 毫秒
                time.sleep(0.05)
                
                # 读取剪切板内容
                try:
                    clipboard_data = pyperclip.paste()
                    if clipboard_data:       
                        # 解析物品数据，传入洗练物品的词缀条件进行对比
                        include_affixes = params.get('include_affixes', [])
                        
                        # 检查是否为多条件组格式
                        if isinstance(include_affixes, dict) and 'condition_groups' in include_affixes:
                            # 多条件组格式：使用新的多条件组比较逻辑
                            self.log_info(f"   → 使用多条件组模式")
                            item_info = self.data_parser.parse_item_data(clipboard_data)
                            if item_info:
                                comparison_result = self.data_parser.compare_with_multi_condition_criteria(item_info, include_affixes)
                                item_info['comparison_result'] = comparison_result
                        else:
                            # 单条件组格式：已经是IncludeAffixesParams结构
                            reforge_criteria = {
                                'include_affixes': include_affixes,
                                'exclude_affixes': params.get('exclude_affixes', []),
                                'exclude_logic': params.get('exclude_logic', 'or'),
                                'total_affix_count': params.get('total_affix_count', 0)
                            }
                            item_info = self.data_parser.parse_item_data(clipboard_data, reforge_criteria)
                        
                        # 检查对比结果
                        if item_info and 'comparison_result' in item_info:
                            comparison_result = item_info['comparison_result']
                            if comparison_result.get('overall_match', False):
                                # 检查是否为多条件组结果
                                if 'group_results' in comparison_result:
                                    # 多条件组结果
                                    matched_groups = [group['group_name'] for group in comparison_result['group_results'] if group['match']]
                                    self.log_info(f"   ✓ 地图符合洗练条件！匹配条件组: {', '.join(matched_groups)}")
                                else:
                                    # 单条件组结果
                                    include_count = len(comparison_result.get('include_results', []))
                                    exclude_count = len(comparison_result.get('exclude_results', []))
                                    self.log_info(f"   ✓ 地图符合洗练条件！(包含:{include_count}个 排除:{exclude_count}个)")
                                
                                # 检查是否需要停止循环
                                stop_on_match = params.get('stop_on_match', True)  # 默认停止
                                if stop_on_match:
                                    # 检查是否在循环中
                                    if hasattr(self, 'current_loop_stack') and self.current_loop_stack:
                                        self.log_info(f"   → 符合条件，停止当前循环")
                                        # 这里需要向上层传递停止循环的信号
                                        # 我们通过设置一个特殊的标志来实现
                                        if not hasattr(self, 'stop_current_loop'):
                                            self.stop_current_loop = False
                                        self.stop_current_loop = True
                                        return False  # 继续执行，但会被循环检查捕获
                                    else:
                                        self.log_info(f"   → 符合条件，停止任务")
                                        return True  # 停止整个任务
                                else:
                                    self.log_info(f"   → 符合条件，但设置为继续执行")
                                    return False  # 继续执行
                            else:
                                # 检查是否为多条件组结果
                                if 'group_results' in comparison_result:
                                    # 多条件组结果：显示各组匹配情况
                                    group_status = []
                                    for group in comparison_result['group_results']:
                                        status = '✓' if group['match'] else '✗'
                                        group_status.append(f"{group['group_name']}:{status}")
                                    self.log_info(f"   → 地图不符合条件 ({' | '.join(group_status)})")
                                else:
                                    # 单条件组结果
                                    include_met = comparison_result.get('meet_include_criteria', True)
                                    exclude_met = comparison_result.get('meet_exclude_criteria', True)
                                    status_msg = f"包含条件:{'✓' if include_met else '✗'} 排除条件:{'✓' if exclude_met else '✗'}"
                                    self.log_info(f"   → 地图不符合条件 ({status_msg})")

                        else:
                            self.log_warning(f"   ⚠ 未获得有效的物品解析结果")

                    else:
                        self.log_warning(f"   ⚠ 剪切板为空，未获取到物品信息")
                            
                except ImportError:
                    self.log_error(f"   ✗ 缺少pyperclip模块，无法读取剪切板")
                except Exception as e:
                    self.log_error(f"   ✗ 读取剪切板失败: {str(e)}")
                         
            elif step_type == "place_item":
                # 检查POE窗口状态和鼠标位置
                if not self.check_poe_window_before_execution():
                    return True  # 返回True停止任务
                
                # 放置物品：按住Ctrl+Shift，点击鼠标左键，然后松开Ctrl+Shift
                self.log_info(f"   → 执行放置物品操作...")
                
                # 按住 Ctrl 和 Shift
                pyautogui.keyDown('ctrl')
                pyautogui.keyDown('shift')
                self.pressed_keys.add('ctrl')
                self.pressed_keys.add('shift')
                self.log_debug(f"   ✓ 按住 Ctrl+Shift")
                
                # 点击鼠标左键
                pyautogui.click()
                self.log_debug(f"   ✓ 点击鼠标左键")
                
                # 松开 Ctrl 和 Shift
                pyautogui.keyUp('shift')
                pyautogui.keyUp('ctrl')
                self.pressed_keys.discard('shift')
                self.pressed_keys.discard('ctrl')
                self.log_debug(f"   ✓ 松开 Ctrl+Shift")
                
            elif step_type == "backpack_position":
                # 检查POE窗口状态和鼠标位置
                if not self.check_poe_window_before_execution():
                    return True  # 返回True停止任务
                
                # 背包位置：基于当前单元格位置进行相对移动
                grid_position = params.get('position', params.get('grid_position', 1))
                
                self.log_info(f"   → 背包相对移动: +{grid_position-1}格 (第{grid_position}格参数)")
                
                # 获取背包配置
                if not hasattr(self, '_current_task') or not self._current_task or not hasattr(self._current_task, 'inventory_config') or not self._current_task.inventory_config:
                    self.log_warning("   ⚠ 任务未配置背包设置")
                    return False
                
                inventory_config = self._current_task.inventory_config
                cell_size = inventory_config.cell_size
                bag_width = inventory_config.width
                bag_height = inventory_config.height
                first_poe_x = getattr(inventory_config, 'first_slot_x', -1)
                first_poe_y = getattr(inventory_config, 'first_slot_y', -1)
                
                if first_poe_x == -1 or first_poe_y == -1:
                    self.log_warning("   ⚠ 背包第一格坐标未设置，请在任务编辑中配置")
                    return False
                
                # 初始化当前位置跟踪（如果不存在）
                if not hasattr(self, 'current_cell_row'):
                    self.current_cell_row = 0  # 从第0行开始（0-based）
                if not hasattr(self, 'current_cell_col'):
                    self.current_cell_col = 0  # 从第0列开始（0-based）
                
                # 将格子编号转换为相对偏移量（基于当前位置）
                # 格子编号1表示相对当前位置偏移0格，格子编号2表示偏移1格，以此类推
                relative_offset = grid_position - 1
                
                # 将偏移量转换为行列偏移
                offset_rows = relative_offset % bag_height
                offset_cols = relative_offset // bag_height
                
                # 计算新的目标位置
                new_row = self.current_cell_row + offset_rows
                new_col = self.current_cell_col + offset_cols
                
                # 处理行边界溢出
                while new_row >= bag_height:
                    new_row -= bag_height
                    new_col += 1
                
                # 检查列边界
                if new_col >= bag_width:
                    self.log_warning(f"   ⚠ 背包位置超出范围: 第{grid_position}格偏移后超出背包边界")
                    return False
                
                self.log_debug(f"   → 当前位置: 第{self.current_cell_row+1}行第{self.current_cell_col+1}列")
                self.log_debug(f"   → 相对偏移: +{relative_offset}格 (行+{offset_rows} 列+{offset_cols})")
                self.log_debug(f"   → 目标位置: 第{new_row+1}行第{new_col+1}列")
                
                # 更新当前位置跟踪器
                self.current_cell_row = new_row
                self.current_cell_col = new_col
                
                # 计算目标POE坐标
                target_poe_x = first_poe_x + new_col * cell_size
                target_poe_y = first_poe_y + new_row * cell_size
                
                # 将POE坐标转换为屏幕坐标
                screen_x, screen_y = self.window_manager.poe_to_screen_coordinates(target_poe_x, target_poe_y)
                
                if screen_x is not None and screen_y is not None:
                    self.log_debug(f"   ✓ 背包位置计算: 相对偏移+{relative_offset}格 POE坐标({target_poe_x}, {target_poe_y}) -> 屏幕坐标({screen_x}, {screen_y})")
                    
                    # 移动鼠标到目标位置
                    pyautogui.moveTo(screen_x, screen_y)
                    self.log_debug(f"   ✓ 鼠标移动到背包位置: ({screen_x}, {screen_y})")
                    
                    # 记录背包位置坐标，供其他功能使用
                    self._last_backpack_position = (screen_x, screen_y)
                    self._last_backpack_row = new_row
                    self._last_backpack_col = new_col
                    
                    self.log_debug(f"   ✓ 记录背包位置行列: 第{new_row+1}行第{new_col+1}列，更新当前位置跟踪器")
                else:
                    self.log_warning(f"   ⚠ POE坐标({target_poe_x}, {target_poe_y})转换失败，请确保POE窗口已打开")
                    return False
                
            elif step_type == "item_detection":
                # 物品检测：检查鼠标当前位置是否有物品
                self.log_info(f"   → 开始物品检测...")
                
                # 1. 清空剪切板
                pyperclip.copy("")
                #time.sleep(0.01)
                self.log_debug(f"   ✓ 清空剪切板")
                
                # 2. 按下 Ctrl+Alt+C 获取物品信息
                pyautogui.keyDown('ctrl')
                pyautogui.keyDown('alt')
                pyautogui.press('c')
                pyautogui.keyUp('alt')
                pyautogui.keyUp('ctrl')
                
                # 3. 等待一小段时间让游戏响应
                time.sleep(0.05)
                
                # 4. 检查剪切板是否有数据
                try:
                    clipboard_data = pyperclip.paste()
                    has_item = bool(clipboard_data and clipboard_data.strip())
                    
                    if has_item:
                        self.log_info(f"   ✓ 检测到物品，继续执行后续步骤")
                        return False  # 继续执行
                    else:
                        self.log_info(f"   ⏭ 未检测到物品，跳过当前步骤进入下一次循环")
                        # 设置跳过当前循环的标志
                        if hasattr(self, 'current_loop_stack') and self.current_loop_stack:
                            # 在内部循环中，设置跳过标志让循环跳到下一次
                            self.skip_to_next_loop = True
                            self.log_debug(f"   → 已设置跳过标志，准备跳转到下一次循环")
                        else:
                            # 没有内部循环，直接设置外层任务跳过标志
                            self.skip_to_next_task_loop = True
                            self.log_debug(f"   → 设置外层任务跳过标志，将跳过剩余步骤")
                        return False  # 继续执行但会被循环逻辑捕获
                            
                except Exception as e:
                    self.log_warning(f"   ⚠ 物品检测异常: {str(e)}，跳过当前步骤")
                    # 异常时也跳过当前步骤
                    if hasattr(self, 'current_loop_stack') and self.current_loop_stack:
                        self.skip_to_next_loop = True
                    return False
                
            elif step_type == "move_cell":
                # 移动单元格：只修改当前背包格子的索引，不执行实际鼠标移动
                rows = params.get('rows', 0)
                cols = params.get('cols', 0)
                
                # 获取背包配置
                if hasattr(self, '_current_task') and self._current_task and hasattr(self._current_task, 'inventory_config') and self._current_task.inventory_config:
                    max_rows = self._current_task.inventory_config.height
                    max_cols = self._current_task.inventory_config.width
                else:
                    max_rows = self.default_inventory_config.get('height', 5)
                    max_cols = self.default_inventory_config.get('width', 12)
                
                # 初始化当前位置跟踪（如果不存在）
                if not hasattr(self, 'current_cell_row'):
                    self.current_cell_row = 0  # 从第0行开始（0-based）
                if not hasattr(self, 'current_cell_col'):
                    self.current_cell_col = 0  # 从第0列开始（0-based）
                
                # 记录移动前的位置
                old_row = self.current_cell_row
                old_col = self.current_cell_col
                
                # 如果行和列都是0，表示不移动，保持当前位置
                if rows == 0 and cols == 0:
                    if old_row == -1:
                        self.log_info(f"   → 移动单元格: 行列都为0，保持当前虚拟位置(-1,{old_col})")
                    else:
                        self.log_info(f"   → 移动单元格: 行列都为0，保持当前位置第{old_row+1}行第{old_col+1}列")
                    return False  # 继续执行下一步
                
                self.log_info(f"   → 移动单元格: 行{rows:+d} 列{cols:+d}")
                
                # 计算新的行列位置
                new_row = self.current_cell_row + rows
                new_col = self.current_cell_col + cols
                
                # 检查行边界
                if new_row >= max_rows:
                    # 行数超过最大行数，移到下一列的第一行
                    new_col += 1
                    new_row = 0
                    self.log_info(f"   → 行数超过边界，移动到下一列: 第{new_col+1}列第{new_row+1}行")
                elif new_row < 0 and not (self.current_cell_row == -1 and new_row >= 0):
                    # 行数小于0，但排除从虚拟位置(-1)移动到有效位置的情况
                    new_col -= 1
                    new_row = max_rows - 1
                    self.log_info(f"   → 行数小于边界，移动到上一列: 第{new_col+1}列第{new_row+1}行")
                
                # 检查列边界
                if new_col >= max_cols:
                    self.log_info(f"   ✓ 列数超过最大列数({max_cols})，停止任务")
                    return True  # 返回True停止任务
                elif new_col < 0:
                    self.log_info(f"   ✓ 列数小于0，停止任务")
                    return True  # 返回True停止任务
                
                # 更新当前位置跟踪器
                self.current_cell_row = new_row
                self.current_cell_col = new_col
                
                # 显示位置变化
                if old_row == -1:
                    old_pos_str = f"虚拟位置(-1,{old_col})"
                else:
                    old_pos_str = f"第{old_row+1}行第{old_col+1}列"
                
                if new_row == -1:
                    new_pos_str = f"虚拟位置(-1,{new_col})"
                else:
                    new_pos_str = f"第{new_row+1}行第{new_col+1}列"
                
                self.log_debug(f"   ✓ 位置跟踪器更新: {old_pos_str} -> {new_pos_str}")
                
            elif step_type == "move_to_bag_index":
                # 移动到背包索引位置：移动鼠标到当前位置跟踪器指向的位置
                if not self.check_poe_window_before_execution():
                    return True  # 返回True停止任务
                
                self.log_info(f"   → 移动到背包索引位置")
                
                # 获取背包配置
                if not hasattr(self, '_current_task') or not self._current_task or not hasattr(self._current_task, 'inventory_config') or not self._current_task.inventory_config:
                    self.log_warning("   ⚠ 任务未配置背包设置")
                    return False
                
                inventory_config = self._current_task.inventory_config
                cell_size = inventory_config.cell_size
                first_poe_x = getattr(inventory_config, 'first_slot_x', -1)
                first_poe_y = getattr(inventory_config, 'first_slot_y', -1)
                
                if first_poe_x == -1 or first_poe_y == -1:
                    self.log_warning("   ⚠ 背包第一格坐标未设置，请在任务编辑中配置")
                    return False
                
                # 初始化当前位置跟踪（如果不存在）
                if not hasattr(self, 'current_cell_row'):
                    self.current_cell_row = 0
                if not hasattr(self, 'current_cell_col'):
                    self.current_cell_col = 0
                
                # 检查当前位置是否有效
                if self.current_cell_row < 0:
                    self.log_warning(f"   ⚠ 当前位置无效: 虚拟位置({self.current_cell_row},{self.current_cell_col})，无法移动")
                    return False
                
                # 计算当前位置的POE坐标
                target_poe_x = first_poe_x + self.current_cell_col * cell_size
                target_poe_y = first_poe_y + self.current_cell_row * cell_size
                
                # 将POE坐标转换为屏幕坐标
                screen_x, screen_y = self.window_manager.poe_to_screen_coordinates(target_poe_x, target_poe_y)
                
                if screen_x is not None and screen_y is not None:
                    # 移动鼠标到目标位置
                    pyautogui.moveTo(screen_x, screen_y)
                    
                    # 显示移动信息
                    position_str = f"第{self.current_cell_row+1}行第{self.current_cell_col+1}列"
                    self.log_debug(f"   ✓ 移动到背包索引位置: {position_str} POE坐标({target_poe_x}, {target_poe_y}) -> 屏幕坐标({screen_x}, {screen_y})")
                    self.log_debug(f"   ✓ 鼠标移动到背包索引位置: ({screen_x}, {screen_y})")
                else:
                    self.log_warning(f"   ⚠ POE坐标({target_poe_x}, {target_poe_y})转换失败，请确保POE窗口已打开")
                    return False
                
            elif step_type == "reference_task":
                # 引用子任务：执行指定的其他任务
                task_id = params.get('task_id')
                task_name = params.get('task_name', '未知任务')
                
                if not task_id:
                    self.log_warning(f"   ⚠ 引用任务步骤缺少任务ID")
                    return False
                
                if task_id not in self.reforge_tasks:
                    self.log_warning(f"   ⚠ 引用的任务不存在: {task_name} (ID: {task_id})")
                    return False
                
                referenced_task = self.reforge_tasks[task_id]
                
                # 检查分辨率是否一致
                current_task_resolution = getattr(self._current_task, 'resolution', None) if hasattr(self, '_current_task') and self._current_task else None
                referenced_task_resolution = getattr(referenced_task, 'resolution', None)
                
                if current_task_resolution and referenced_task_resolution:
                    if current_task_resolution != referenced_task_resolution:
                        self.log_warning(f"   ⚠ 引用任务分辨率不匹配: 当前任务 {current_task_resolution}, 引用任务 {referenced_task_resolution}")
                        return False
                
                self.log_info(f"   → 开始执行引用任务: {task_name}")
                
                # 保存被引用任务的原始状态和配置
                original_inventory_config = getattr(referenced_task, 'inventory_config', None)
                original_is_running = getattr(referenced_task, 'is_running', False)
                
                # 让被引用任务继承父任务的背包配置
                if hasattr(self, '_current_task') and self._current_task and hasattr(self._current_task, 'inventory_config'):
                    parent_inventory_config = self._current_task.inventory_config
                    referenced_task.inventory_config = parent_inventory_config
                    self.log_debug(f"   → 引用任务继承父任务的背包配置")
                
                # 将被引用任务标记为正在执行
                referenced_task.is_running = True
                self.log_debug(f"   → 引用任务 {task_name} 标记为正在执行")
                
                # 触发UI更新以显示引用任务的执行状态
                if self._ui_update_callback:
                    try:
                        self._ui_update_callback()
                    except Exception as ui_error:
                        self.log_debug(f"   → UI更新失败: {str(ui_error)}")
                
                # 保存当前任务上下文和循环状态
                original_current_task = getattr(self, '_current_task', None)
                original_loop_stack = getattr(self, 'current_loop_stack', None)
                original_stop_current_loop = getattr(self, 'stop_current_loop', False)
                original_skip_to_next_loop = getattr(self, 'skip_to_next_loop', False)
                original_skip_to_next_task_loop = getattr(self, 'skip_to_next_task_loop', False)
                
                # 临时切换到被引用任务的上下文
                self._current_task = referenced_task
                self.log_debug(f"   → 切换到引用任务上下文: {task_name}")
                
                # 初始化引用任务的循环状态
                self.current_loop_stack = []
                self.stop_current_loop = False
                self.skip_to_next_loop = False
                self.skip_to_next_task_loop = False
                
                # 执行引用任务的所有步骤（包括循环次数）
                try:
                    if referenced_task.execution_steps:
                        ref_loop_count = referenced_task.loop_count
                        ref_interval = referenced_task.interval
                        
                        self.log_debug(f"   → 开始执行引用任务: {len(referenced_task.execution_steps)}个步骤, 循环{ref_loop_count}次")
                        
                        # 打印引用任务的完整步骤列表
                        self.log_info(f"   → 引用任务 {task_name} 的步骤列表:")
                        for i, step in enumerate(referenced_task.execution_steps, 1):
                            step_info = step if isinstance(step, dict) else {
                                'step': step.step,
                                'type': step.type,
                                'params': step.params,
                                'description': step.description
                            }
                            self.log_info(f"     【步骤{i}】{step_info['description']}")
                        
                        # 执行引用任务的循环
                        current_ref_loop = 0
                        while referenced_task.is_running:
                            current_ref_loop += 1
                            
                            if ref_loop_count > 0:
                                if current_ref_loop > ref_loop_count:
                                    break
                                self.log_debug(f"     → 引用任务循环 {current_ref_loop}/{ref_loop_count}")
                            else:
                                self.log_debug(f"     → 引用任务循环 {current_ref_loop} (无限)")
                            
                            # 执行步骤序列
                            result = self.execute_steps_with_loops(referenced_task.execution_steps, referenced_task)
                            if result:  # 如果返回True，表示需要停止
                                self.log_info(f"   → 引用任务 {task_name} 执行中断")
                                break
                            
                            if not referenced_task.is_running:
                                break
                            
                            # 引用任务的循环间隔
                            if ref_interval > 0 and current_ref_loop < ref_loop_count:
                                self.log_debug(f"     → 引用任务循环间隔等待 {ref_interval} 秒...")
                                time.sleep(ref_interval)
                        
                        self.log_info(f"   ✓ 引用任务 {task_name} 执行完成")
                    else:
                        self.log_warning(f"   ⚠ 引用任务 {task_name} 没有执行步骤")
                        self.log_info(f"   ✓ 引用任务 {task_name} 执行完成（无步骤）")
                        
                except Exception as e:
                    self.log_error(f"   ✗ 引用任务 {task_name} 执行失败: {str(e)}")
                    
                finally:
                    # 恢复原始任务上下文和循环状态
                    self._current_task = original_current_task
                    if original_loop_stack is not None:
                        self.current_loop_stack = original_loop_stack
                    else:
                        if hasattr(self, 'current_loop_stack'):
                            delattr(self, 'current_loop_stack')
                    
                    self.stop_current_loop = original_stop_current_loop
                    self.skip_to_next_loop = original_skip_to_next_loop
                    self.skip_to_next_task_loop = original_skip_to_next_task_loop
                    self.log_debug(f"   → 恢复原始任务上下文和循环状态")
                    
                    # 恢复被引用任务的原始状态和配置
                    referenced_task.is_running = original_is_running
                    if original_inventory_config is not None:
                        referenced_task.inventory_config = original_inventory_config
                        self.log_debug(f"   → 已恢复引用任务的原始背包配置")
                    
                    self.log_debug(f"   → 引用任务 {task_name} 恢复为原始执行状态")
                    
                    # 再次触发UI更新以恢复引用任务的显示状态
                    if self._ui_update_callback:
                        try:
                            self._ui_update_callback()
                        except Exception as ui_error:
                            self.log_debug(f"   → UI更新失败: {str(ui_error)}")
                
            else:
                self.log_warning(f"   ⚠ 未知步骤类型: {step_type}")
                
        except Exception as e:
            self.log_error(f"   ✗ 步骤执行失败: {str(e)}")
        
        return False  # 默认返回False，表示正常执行
    
    def calculate_backpack_position(self, grid_position):
        """计算背包位置的屏幕坐标（通过POE坐标转换）"""
        try:
            # 获取背包配置和第一格位置（从任务配置中获取）
            if not hasattr(self, '_current_task') or not self._current_task or not hasattr(self._current_task, 'inventory_config') or not self._current_task.inventory_config:
                self.log_warning("   ⚠ 任务未配置背包设置")
                return None
            
            inventory_config = self._current_task.inventory_config
            cell_size = inventory_config.cell_size
            bag_width = inventory_config.width
            bag_height = inventory_config.height
            first_poe_x = getattr(inventory_config, 'first_slot_x', -1)
            first_poe_y = getattr(inventory_config, 'first_slot_y', -1)
            
            if first_poe_x == -1 or first_poe_y == -1:
                self.log_warning("   ⚠ 背包第一格坐标未设置，请在任务编辑中配置")
                return None
            
            # 将格子位置转换为行列坐标（先列后行的索引方式）
            col = (grid_position - 1) // bag_height
            row = (grid_position - 1) % bag_height
            
            # 检查是否超出背包范围
            if row >= bag_height or col >= bag_width:
                self.log_warning(f"   ⚠ 背包位置超出范围: 第{grid_position}格")
                return None
            
            # 计算POE相对坐标
            # 第一个位置是精准位置，其他位置基于第一个位置偏移
            target_poe_x = first_poe_x + col * cell_size
            target_poe_y = first_poe_y + row * cell_size
            
            # 将POE坐标转换为屏幕坐标
            screen_x, screen_y = self.window_manager.poe_to_screen_coordinates(target_poe_x, target_poe_y)
            
            if screen_x is not None and screen_y is not None:
                self.log_debug(f"   ✓ 背包位置计算: 第{grid_position}格 POE坐标({target_poe_x}, {target_poe_y}) -> 屏幕坐标({screen_x}, {screen_y})")
                return (screen_x, screen_y)
            else:
                self.log_warning(f"   ⚠ POE坐标({target_poe_x}, {target_poe_y})转换失败，请确保POE窗口已打开")
                return None
            
        except Exception as e:
            self.log_error(f"   ✗ 计算背包位置失败: {str(e)}")
            return None
    

    
    def normalize_key_name(self, key):
        """标准化按键名称"""
        # 按键名称映射表 - 统一不分左右
        key_mapping = {
            'CONTROL_L': 'ctrl',
            'CONTROL_R': 'ctrl',
            'control_l': 'ctrl',
            'control_r': 'ctrl',
            'CTRL_L': 'ctrl',
            'CTRL_R': 'ctrl',
            'ctrl_l': 'ctrl',
            'ctrl_r': 'ctrl',
            'ALT_L': 'alt',
            'ALT_R': 'alt',
            'alt_l': 'alt',
            'alt_r': 'alt',
            'SHIFT_L': 'shift',
            'SHIFT_R': 'shift',
            'shift_l': 'shift',
            'shift_r': 'shift',
            'WIN_L': 'win',
            'WIN_R': 'win',
            'win_l': 'win',
            'win_r': 'win',
            'COMMAND': 'cmd',
            'CMD': 'cmd',
            'command': 'cmd',
            'cmd': 'cmd',
        }
        
        # 直接使用原始按键名进行匹配（映射表已包含所有变体）
        if key in key_mapping:
            return key_mapping[key]
        
        # 如果没有找到精确匹配，尝试大小写转换
        key_upper = key.upper()
        key_lower = key.lower()
        
        if key_upper in key_mapping:
            return key_mapping[key_upper]
        if key_lower in key_mapping:
            return key_mapping[key_lower]
        
        # 否则返回小写的原始按键名
        return key.lower()
    
    def release_all_pressed_keys(self):
        """释放所有当前按下的按键"""
        if self.pressed_keys:
            self.log_debug(f"   → 正在释放按下的按键: {', '.join(key.upper() for key in self.pressed_keys)}")
            for key in list(self.pressed_keys):  # 使用list()复制，避免在迭代时修改set
                try:
                    pyautogui.keyUp(key)
                    self.log_debug(f"   ✓ 自动松开 {key.upper()}")
                except Exception as e:
                    self.log_warning(f"   ⚠ 松开 {key.upper()} 失败: {str(e)}")
            self.pressed_keys.clear()
        else:
            self.log_debug(f"   ✓ 没有需要释放的按键")
    
    def execute_steps_with_loops(self, execution_steps, task):
        """执行步骤序列，支持内部循环"""
        total_steps = len(execution_steps)
        step_index = 0
        loop_stack = []  # 循环栈，用于处理嵌套循环
        
        # 设置当前循环栈的引用，供其他方法使用
        self.current_loop_stack = loop_stack
        # 初始化停止循环标志
        self.stop_current_loop = False
        # 初始化跳过到下一次循环标志
        self.skip_to_next_loop = False
        # 初始化跳过到下一次任务循环标志
        self.skip_to_next_task_loop = False
        # 不重置移动单元格位置跟踪器，保持位置连续性
        
        while step_index < len(execution_steps):
            # 检查任务运行状态
            if not task.is_running:
                break
                
            # 检查是否需要跳过到下一次任务循环
            if hasattr(self, 'skip_to_next_task_loop') and self.skip_to_next_task_loop:
                self.skip_to_next_task_loop = False  # 重置标志
                remaining_steps = len(execution_steps) - step_index
                self.log_info(f"   ⏭ 跳过剩余{remaining_steps}个步骤，结束当前任务循环")
                break  # 结束当前步骤执行，回到外层任务循环
                
            step_info = execution_steps[step_index]
            
            # 获取步骤信息（兼容对象和字典格式）
            if hasattr(step_info, 'step'):
                # ExecutionStep对象格式
                step_num = step_info.step
                step_type = step_info.type
                params = step_info.params
                description = step_info.description
                enabled = getattr(step_info, 'enabled', True)
            else:
                # 字典格式
                step_num = step_info.get('step', 0)
                step_type = step_info.get('type', '')
                params = step_info.get('params', {})
                description = step_info.get('description', '')
                enabled = step_info.get('enabled', True)
            
            # 检查步骤是否激活
            if not enabled:
                self.log_info(f"【步骤{step_num}/{total_steps}】{description} - ⏭ 步骤已禁用，跳过")
                step_index += 1
                continue
            
            self.log_info(f"【步骤{step_num}/{total_steps}】{description}")
            
            if step_type == 'loop_start':
                # 开始循环
                loop_count = params.get('loop_count', 1)
                interval = params.get('interval', 0.0)
                
                # 查找对应的loop_end
                loop_end_index = self.find_matching_loop_end(execution_steps, step_index)
                if loop_end_index == -1:
                    self.log_warning(f"   ⚠ 警告：未找到匹配的'停止循环'，跳过此循环")
                    step_index += 1
                    continue
                
                # 将循环信息推入栈
                loop_info = {
                    'start_index': step_index,
                    'end_index': loop_end_index,
                    'current_count': 0,
                    'max_count': loop_count,
                    'interval': interval,
                    'is_infinite': loop_count == 0
                }
                loop_stack.append(loop_info)
                
                # 如果是无限循环或者还有次数，执行循环体
                if loop_info['is_infinite'] or loop_info['current_count'] < loop_info['max_count']:
                    loop_info['current_count'] += 1
                    count_desc = f"第{loop_info['current_count']}次" if not loop_info['is_infinite'] else f"第{loop_info['current_count']}次(∞)"
                    self.log_debug(f"   → 开始循环 {count_desc}")
                    step_index += 1  # 跳到循环体内第一个步骤
                else:
                    # 循环次数已满，跳过整个循环
                    loop_stack.pop()
                    step_index = loop_end_index + 1
                    
            elif step_type == 'loop_end':
                # 停止循环
                if not loop_stack:
                    self.log_warning(f"   ⚠ 警告：找到'停止循环'但没有对应的'开始循环'")
                    step_index += 1
                    continue
                
                loop_info = loop_stack[-1]
                
                # 检查是否到达背包最后位置
                should_stop_for_backpack = getattr(self, 'is_last_backpack_position_reached', False)
                
                # 检查是否需要继续循环
                if should_stop_for_backpack:
                    # 背包已到达最后位置，停止循环
                    self.log_info(f"   ✓ 背包已满，循环完成 (共{loop_info['current_count']}次)")
                    # 重置标记
                    self.is_last_backpack_position_reached = False
                    loop_stack.pop()
                    step_index += 1
                elif loop_info['is_infinite'] or loop_info['current_count'] < loop_info['max_count']:
                    # 等待循环间隔
                    if loop_info['interval'] > 0:
                        self.log_debug(f"   → 循环间隔等待 {loop_info['interval']}秒...")
                        time.sleep(loop_info['interval'])
                    
                    # 继续下一次循环
                    loop_info['current_count'] += 1
                    count_desc = f"第{loop_info['current_count']}次" if not loop_info['is_infinite'] else f"第{loop_info['current_count']}次(∞)"
                    self.log_debug(f"   → 开始循环 {count_desc}")
                    step_index = loop_info['start_index'] + 1  # 跳回循环体开始
                else:
                    # 循环结束
                    self.log_info(f"   ✓ 循环完成 (共{loop_info['current_count']}次)")
                    loop_stack.pop()
                    step_index += 1
                    
            else:
                # 普通步骤，直接执行
                result = self.execute_step(step_type, params)
                
                # 检查跳过到下一次循环的标志
                if hasattr(self, 'skip_to_next_loop') and self.skip_to_next_loop:
                    self.skip_to_next_loop = False  # 重置标志
                    if loop_stack:
                        # 有活动循环，跳过当前循环剩余步骤，直接进入下一次循环
                        loop_info = loop_stack[-1]
                        remaining_steps = loop_info['end_index'] - step_index
                        self.log_info(f"   ⏭ 跳过当前循环剩余步骤({remaining_steps}个)，进入下一次循环")
                        # 直接跳到loop_end处理下一次循环
                        step_index = loop_info['end_index']
                        continue
                    else:
                        # 没有循环，继续下一步
                        self.log_debug(f"   → 没有活动循环，继续下一步")
                        step_index += 1
                        continue
                
                # 检查停止循环标志
                if hasattr(self, 'stop_current_loop') and self.stop_current_loop:
                    self.stop_current_loop = False  # 重置标志
                    if loop_stack:
                        # 有活动循环，跳出当前循环
                        loop_info = loop_stack[-1]
                        self.log_info(f"   ✓ 符合条件，跳出循环")
                        loop_stack.pop()
                        step_index = loop_info['end_index'] + 1
                    else:
                        # 没有循环，停止任务
                        self.log_info(f"   ✓ 符合条件，停止任务")
                        task.is_running = False
                        break
                elif result is True:
                    # 如果execute_step返回True，跳出当前循环（保持原有逻辑）
                    if loop_stack:
                        # 有活动循环，跳出当前循环
                        loop_info = loop_stack[-1]
                        self.log_info(f"   ✓ 条件满足，跳出循环")
                        loop_stack.pop()
                        step_index = loop_info['end_index'] + 1
                    else:
                        # 没有循环，正常继续
                        task.is_running = False
                        break
                else:
                    step_index += 1
        
        # 任务执行结束，释放所有按下的按键
        if self.pressed_keys:
            self.log_debug("任务执行完成，正在释放按下的按键...")
            self.release_all_pressed_keys()
            
        # 清理循环相关的引用
        if hasattr(self, 'current_loop_stack'):
            delattr(self, 'current_loop_stack')
        if hasattr(self, 'stop_current_loop'):
            delattr(self, 'stop_current_loop')
    
    def find_matching_loop_end(self, execution_steps, loop_start_index):
        """查找与loop_start匹配的loop_end索引"""
        nested_level = 0
        for i in range(loop_start_index + 1, len(execution_steps)):
            step_info = execution_steps[i]
            
            # 获取步骤类型（兼容对象和字典格式）
            if hasattr(step_info, 'type'):
                step_type = step_info.type
            else:
                step_type = step_info.get('type', '')
            
            if step_type == 'loop_start':
                nested_level += 1
            elif step_type == 'loop_end':
                if nested_level == 0:
                    return i
                nested_level -= 1
        return -1  # 未找到匹配的loop_end
    
    def check_item_quantity_with_subitems(self, item_name):
        """检测物品数量，支持子项遍历
        
        Args:
            item_name: 主物品名称
            
        Returns:
            tuple: (找到物品的名称, 数量) 如果失败返回None
        """
        # 1. 先检测主物品位置
        self.log_debug(f"   → 检测主物品位置: {item_name}")
        quantity = self.check_item_quantity()
        if quantity is not None:
            return (item_name, quantity)
        
        # 2. 如果主物品位置没有物品，检测所有子项
        subitems = self.get_item_subitems(item_name)
        if not subitems:
            self.log_debug(f"   → 物品 {item_name} 没有子项")
            return None
        
        self.log_debug(f"   → 主物品位置无物品，开始检测 {len(subitems)} 个子项")
        
        for subitem_name in subitems:
            self.log_debug(f"   → 检测子项: {subitem_name}")
            
            # 移动到子项位置
            if subitem_name in self.item_coordinates:
                poe_x, poe_y = self.item_coordinates[subitem_name]
                screen_x, screen_y = self.window_manager.poe_to_screen_coordinates(poe_x, poe_y)
                
                if screen_x is not None and screen_y is not None:
                    pyautogui.moveTo(screen_x, screen_y)
                    time.sleep(0.05)  # 短暂延迟确保鼠标移动到位
                    
                    # 检测子项数量
                    quantity = self.check_item_quantity()
                    if quantity is not None:
                        # 找到有物品的子项，更新主物品坐标
                        self.update_item_coordinates(item_name, poe_x, poe_y)
                        self.log_info(f"   ✓ 更新 {item_name} 坐标为子项 {subitem_name} 的位置 ({poe_x}, {poe_y})")
                        return (subitem_name, quantity)
        
        # 所有位置都没有找到物品
        return None
    
    def get_item_subitems(self, parent_item_name):
        """获取指定物品的所有子项
        
        Args:
            parent_item_name: 父物品名称
            
        Returns:
            list: 子项名称列表，按数字索引排序
        """
        subitems = []
        for item_name in self.item_coordinates.keys():
            if item_name.startswith(f"{parent_item_name}-") and item_name != parent_item_name:
                # 检查是否为数字结尾的子项
                suffix = item_name[len(parent_item_name)+1:]
                if suffix.isdigit():
                    subitems.append((item_name, int(suffix)))
        
        # 按数字索引排序
        subitems.sort(key=lambda x: x[1])
        return [item[0] for item in subitems]
    
    def update_item_coordinates(self, item_name, new_x, new_y):
        """更新物品坐标
        
        Args:
            item_name: 物品名称
            new_x: 新的X坐标
            new_y: 新的Y坐标
        """
        self.item_coordinates[item_name] = (new_x, new_y)
        # 保存到文件
        self.save_item_coordinates()
    
    def check_item_quantity(self):
        """检测物品数量
        
        执行流程:
        1. 清空剪切板
        2. 执行Ctrl+C复制
        3. 获取剪切板数据
        4. 解析物品数量
        
        Returns:
            int: 物品数量，如果失败返回None
        """
        import pyperclip
        import time
        
        try:
            # 1. 清空剪切板
            pyperclip.copy("")
            time.sleep(0.05)  # 短暂延迟确保清空成功
            
            # 2. 执行Ctrl+C复制
            pyautogui.hotkey('ctrl', 'c')
            time.sleep(0.05)  # 等待复制完成
            
            # 3. 获取剪切板数据
            clipboard_data = pyperclip.paste()
            
            if not clipboard_data:
                self.log_debug("   → 剪切板为空，该位置可能没有物品")
                return None
            
            # 4. 解析物品数量
            quantity = self.parse_item_quantity(clipboard_data)
            return quantity
            
        except Exception as e:
            self.log_error(f"   ✗ 检测物品数量时发生错误: {str(e)}")
            return None
    
    def parse_item_quantity(self, clipboard_data):
        """解析物品数量信息
        
        Args:
            clipboard_data: 剪切板中的物品数据
            
        Returns:
            int: 解析出的物品数量，如果解析失败返回None
        """
        import re
        
        try:
            # 查找"堆叠数量: X / Y"或"堆叠数量: X,XXX / Y"格式
            # 支持数字中的逗号分隔符
            quantity_pattern = r'堆叠数量:\s*([\d,]+)\s*/\s*\d+'
            
            match = re.search(quantity_pattern, clipboard_data)
            if match:
                quantity_str = match.group(1)
                # 移除逗号分隔符并转换为整数
                quantity = int(quantity_str.replace(',', ''))
                self.log_debug(f"   → 解析物品数量: {quantity}")
                return quantity
            else:
                self.log_warning("   ⚠ 未找到物品数量信息")
                self.log_debug(f"   → 剪切板内容: {clipboard_data[:200]}...")  # 只显示前200个字符
                return None
                
        except Exception as e:
            self.log_error(f"   ✗ 解析物品数量时发生错误: {str(e)}")
            return None