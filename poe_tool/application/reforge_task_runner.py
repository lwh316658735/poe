# -*- coding: utf-8 -*-
"""TaskManager 提取服务。"""

import threading

from poe_tool.application.manager_service import ManagerBoundService
from poe_tool.application.execution_control import StepOutcome, TaskCancelled


class ReforgeTaskRunner(ManagerBoundService):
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
            task.last_start_error = error_msg
            self.log_warning(f"⚠ {error_msg}")
            return False
        
        # 检查分辨率是否匹配
        compatible, error_msg = self.check_task_resolution_compatibility(task)
        if not compatible:
            # 将错误信息存储到任务对象中，供UI使用
            task.last_start_error = error_msg
            return False
        
        # 清除之前的错误信息
        task.last_start_error = None
        
        # 停止当前运行的任务
        if self.current_running_task:
            self.stop_reforge_task(self.current_running_task)
            previous_thread = self._reforge_thread
            if previous_thread and previous_thread.is_alive():
                previous_thread.join(timeout=0.5)
        
        task.is_running = True
        self.current_running_task = task_id
        stop_event = threading.Event()
        self._reforge_stop_event = stop_event
        thread = threading.Thread(target=self.reforge_task_worker, args=(task_id, stop_event))
        thread.daemon = True
        self._reforge_thread = thread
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
            if self.current_running_task == task_id and self._reforge_stop_event:
                self._reforge_stop_event.set()
            
            if self.current_running_task == task_id:
                self.current_running_task = None
                
                self.log_debug("任务已停止，正在释放输入状态...")
                self.release_all_pressed_keys()
            
            # 触发UI更新
            self._notify_ui()
            
            return True
        return False
    
    def reforge_task_worker(self, task_id, stop_event: threading.Event):
        """在线程内运行洗练任务，并保证所有退出路径释放输入。"""
        self._execution_local.stop_event = stop_event
        self._execution_local.reference_stack = [task_id]
        try:
            task = self.reforge_tasks[task_id]
            self._initialize_task_runtime(task)
            if self._reject_invalid_coordinates(task_id, task):
                return
            self._run_task_cycles(task, stop_event)
        except TaskCancelled:
            self.log_debug("任务收到停止信号")
        except Exception as exc:
            self.log_error(f"洗练任务执行出错: {exc}")
        finally:
            self._finish_task_runtime(task_id, stop_event)

    def _initialize_task_runtime(self, task):
        self._current_task = task
        if task.start_position:
            self.current_cell_row, self.current_cell_col = task.start_position
            position = f"第{self.current_cell_row + 1}行第{self.current_cell_col + 1}列"
        else:
            self.current_cell_row = 0
            self.current_cell_col = 0
            position = "第1行第1列 (默认)"
        self.log_info(f"开始执行洗练任务: {task.name}")
        self.log_debug(f"   → 初始化位置跟踪器: {position}")

    def _reject_invalid_coordinates(self, task_id, task):
        problems = self.validate_task_coordinates(task.execution_steps, task)
        if not problems:
            return False
        self.log_error("⚠ 坐标验证失败，任务停止执行")
        for problem in problems:
            self.log_error(f"  • {problem}")
        self.log_error("💡 请确认 POE 窗口、任务坐标和背包第一格配置")
        self.stop_reforge_task(task_id)
        return True

    def _run_task_cycles(self, task, stop_event):
        current_loop = 0
        while task.is_running and not stop_event.is_set():
            current_loop += 1
            if task.loop_count > 0 and current_loop > task.loop_count:
                break
            if not self._execution_window_ready():
                self.stop_all_tasks()
                break
            self._log_cycle(current_loop, task.loop_count)
            outcome = self.execute_steps_with_loops(task.execution_steps, task)
            if outcome is StepOutcome.STOP_TASK:
                break
            if not task.is_running:
                break
            if task.interval > 0:
                self.log_debug(f"循环间隔等待 {task.interval} 秒...")
                self.wait_interruptibly(task.interval)

    def _execution_window_ready(self):
        checks = (
            self.window_manager.is_poe_window_available,
            self.window_manager.is_poe_window_foreground,
            self.window_manager.is_mouse_in_poe_window,
        )
        labels = ("POE窗口不可用", "POE窗口不在前台", "鼠标移出POE窗口")
        for label, check in zip(labels, checks):
            valid, status = check()
            if not valid:
                self.log_warning(f"⚠ {label}({status})，停止所有任务")
                return False
        return True

    def _log_cycle(self, current_loop, loop_count):
        if loop_count > 0:
            self.log_info(f"========== 第 {current_loop}/{loop_count} 次循环 =========")
        else:
            self.log_info(f"========== 第 {current_loop} 次循环 (无限) =========")

    def _finish_task_runtime(self, task_id, stop_event):
        self._current_task = None
        task = self.reforge_tasks.get(task_id)
        if task is not None:
            task.is_running = False
        if self.current_running_task == task_id:
            self.current_running_task = None
        self.release_all_pressed_keys()
        self._notify_ui()
        if self._reforge_stop_event is stop_event:
            self._reforge_stop_event = None
        if self._reforge_thread is threading.current_thread():
            self._reforge_thread = None
        for attribute in ("stop_event", "reference_stack"):
            if hasattr(self._execution_local, attribute):
                delattr(self._execution_local, attribute)
