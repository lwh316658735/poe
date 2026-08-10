# -*- coding: utf-8 -*-
"""TaskManager 提取服务。"""

import threading
import traceback

from poe_tool.application.manager_service import ManagerBoundService
from poe_tool.application.execution_control import TaskCancelled
from poe_tool.domain.models import TimingTask
from poe_tool.application.ports import ConfigError


class TimingTaskService(ManagerBoundService):
    def add_task(self, key: str, interval: int, active: bool = True) -> int:
        """添加新的定时任务"""
        if not key:
            raise ValueError("请输入要按的键")
            
        if interval < 50:
            raise ValueError("间隔时间不能小于50毫秒")
        
        # 创建新任务
        self.task_counter += 1
        task_id = self.task_counter
        
        self.tasks[task_id] = TimingTask(task_id, key, interval, active=active)
        self.save_tasks()
        return task_id
    
    def delete_task(self, task_id):
        """删除指定任务"""
        if task_id in self.tasks:
            task = self.tasks[task_id]
            
            # 停止任务
            if task.running:
                self.stop_task(task_id)
            
            # 删除任务
            del self.tasks[task_id]
            self.save_tasks()
            return True
        return False
    
    def clear_all_tasks(self):
        """清空所有任务"""
        # 停止所有运行中的任务
        for task in list(self.tasks.values()):
            if task.running:
                self.stop_task(task.id)
        
        self.tasks.clear()
        self.task_counter = 0
        self.save_tasks()
    
    def start_all_active_tasks(self):
        """启动所有激活的任务"""
        active_tasks = [task for task in self.tasks.values() if task.active and not task.running]
        started_count = 0
        
        for task in active_tasks:
            self.start_task(task.id)
            started_count += 1
        
        return started_count
    
    def stop_all_tasks(self):
        """停止所有运行中的任务"""
        # 停止普通任务
        running_tasks = [task for task in self.tasks.values() if task.running]
        stopped_count = 0
        
        for task in running_tasks:
            self.stop_task(task.id)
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
            self._notify_ui()
        
        return stopped_count
    
    def start_task(self, task_id):
        """启动指定任务"""
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        if task.running:
            return False
        
        task.running = True
        task.status = '运行中'
        stop_event = threading.Event()
        self._timing_stop_events[task_id] = stop_event
        thread = threading.Thread(target=self.task_worker, args=(task_id, stop_event))
        thread.daemon = True
        task.thread = thread
        thread.start()
        
        return True
    
    def stop_task(self, task_id):
        """停止指定任务"""
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        if not task.running:
            return False
        
        task.running = False
        task.status = '已停止'
        stop_event = self._timing_stop_events.get(task_id)
        if stop_event is not None:
            stop_event.set()
        
        # 触发UI更新
        self._notify_ui()
            
        return True
    
    def task_worker(self, task_id, stop_event: threading.Event):
        """任务工作线程"""
        task = self.tasks[task_id]
        key = task.key
        interval = task.interval / 1000.0
        self._execution_local.stop_event = stop_event
        
        try:
            while task.running and not stop_event.is_set():
                if self.app_settings.timing_task_requires_poe_foreground:
                    is_foreground, status = self.window_manager.is_poe_window_foreground()
                    if not is_foreground:
                        self.log_warning(f"⚠ POE窗口不在前台({status})，停止定时任务 {task_id}")
                        task.running = False
                        task.status = '已停止'
                        # 延迟触发UI更新，避免线程冲突
                        try:
                            self._notify_ui()
                        except Exception as ui_error:
                            self.log_debug(f"UI更新失败 (忽略): {str(ui_error)}")
                        break
                
                # 执行按键操作
                try:
                    self.input_backend.press(key)
                except Exception as press_error:
                    self.log_error(f"⚠ 任务 {task_id} 按键 '{key}' 执行失败: {str(press_error)}")
                    # 按键失败不中断任务，继续下一次循环
                
                self.wait_interruptibly(interval)
        except TaskCancelled:
            return
        except Exception as e:
            self.log_error(f"⚠ 任务 {task_id} 执行出错: {str(e)}")
            # 记录更详细的错误信息
            self.log_debug(f"详细错误信息: {traceback.format_exc()}")
        finally:
            task.running = False
            task.status = '已停止'
            self._timing_stop_events.pop(task_id, None)
            if hasattr(self._execution_local, "stop_event"):
                del self._execution_local.stop_event
            self._notify_ui()
    
    def toggle_task_active_state(self, task_id):
        """切换任务激活状态"""
        if task_id in self.tasks:
            task = self.tasks[task_id]
            task.active = not task.active
            self.save_tasks()
            return task.active
        return None
    
    def save_tasks(self):
        """保存定时任务到文件"""
        try:
            self.config_repository.save_timing_tasks(self.task_counter, self.tasks)
            return True
        except ConfigError as e:
            self.log_error(f"保存定时任务失败: {str(e)}")
            return False
    
    def load_tasks(self):
        """从文件加载定时任务"""
        try:
            self.task_counter, self.tasks = self.config_repository.load_timing_tasks()
            return len(self.tasks)
        except ConfigError as e:
            self.log_error(f"加载定时任务失败: {str(e)}")
            return 0
    
    # =========================== 洗练任务管理 ===========================
    
