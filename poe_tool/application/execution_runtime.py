# -*- coding: utf-8 -*-
"""单次任务执行上下文与引用任务协调。"""

from contextlib import contextmanager
from dataclasses import replace
import threading

from poe_tool.application.execution_control import StepOutcome, TaskCancelled
from poe_tool.application.manager_service import ManagerBoundService


class ExecutionRuntime(ManagerBoundService):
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
    
    def execute_step(self, step_type, params, in_loop=False):
        """兼容入口：由注册表返回明确的步骤结果。"""
        try:
            return self.step_handlers.execute(step_type, params, in_loop)
        except TaskCancelled:
            raise
        except Exception as exc:
            self.log_error(f"   ✗ 步骤执行失败: {exc}")
            return StepOutcome.STOP_TASK
    def execute_reference_task(self, params):
        task_id = str(params.get("task_id", ""))
        task_name = params.get("task_name", "未知任务")
        if not task_id or task_id not in self.reforge_tasks:
            self.log_error(f"   ✗ 引用任务不存在或缺少ID: {task_name}")
            return True
        stack = getattr(self._execution_local, "reference_stack", [])
        if task_id in stack:
            chain = " -> ".join([*stack, task_id])
            self.log_error(f"   ✗ 检测到任务循环引用: {chain}")
            return True
        referenced = self.reforge_tasks[task_id]
        if not referenced.is_subtask:
            self.log_error(f"   ✗ 引用目标不是子任务: {referenced.name}")
            return True
        if not self._reference_resolution_matches(referenced):
            return True
        runtime_task = self._create_reference_runtime(referenced)
        self.log_info(f"   → 开始执行引用任务: {task_name}")
        stack.append(task_id)
        self._execution_local.reference_stack = stack
        failed = False
        try:
            with self._reference_context(runtime_task):
                failed = self._run_reference_task(runtime_task)
        finally:
            stack.pop()
        if not failed:
            self.log_info(f"   ✓ 引用任务 {task_name} 执行完成")
        return failed

    def _reference_resolution_matches(self, referenced_task):
        current = getattr(getattr(self, "_current_task", None), "resolution", None)
        referenced = referenced_task.resolution
        if current and referenced and current != referenced:
            self.log_error(
                f"   ✗ 引用任务分辨率不匹配: 当前任务 {current}, 引用任务 {referenced}"
            )
            return False
        return True

    def _create_reference_runtime(self, referenced_task):
        parent = getattr(self, "_current_task", None)
        inventory = getattr(parent, "inventory_config", None)
        return replace(
            referenced_task,
            inventory_config=inventory or referenced_task.inventory_config,
            is_running=True,
            last_start_error=None,
        )

    def _run_reference_task(self, runtime_task):
        if not runtime_task.execution_steps:
            self.log_warning(f"   ⚠ 引用任务 {runtime_task.name} 没有执行步骤")
            return False
        current_loop = 0
        while runtime_task.is_running and not self._current_stop_event().is_set():
            current_loop += 1
            if runtime_task.loop_count > 0 and current_loop > runtime_task.loop_count:
                break
            outcome = self.execute_steps_with_loops(
                runtime_task.execution_steps,
                runtime_task,
            )
            if outcome is StepOutcome.STOP_TASK or not runtime_task.is_running:
                return True
            has_next = runtime_task.loop_count == 0 or current_loop < runtime_task.loop_count
            if has_next and runtime_task.interval > 0:
                self.wait_interruptibly(runtime_task.interval)
        return False

    @contextmanager
    def _reference_context(self, runtime_task):
        original_task = getattr(self, "_current_task", None)
        self._current_task = runtime_task
        try:
            yield
        finally:
            self._current_task = original_task

    def _current_stop_event(self):
        return getattr(self._execution_local, "stop_event", threading.Event())
    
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
                    self.input_backend.key_up(key)
                    self.log_debug(f"   ✓ 自动松开 {key.upper()}")
                except Exception as e:
                    self.log_warning(f"   ⚠ 松开 {key.upper()} 失败: {str(e)}")
            self.pressed_keys.clear()
        else:
            self.log_debug(f"   ✓ 没有需要释放的按键")
        try:
            self.input_backend.release_all()
        except Exception as e:
            self.log_warning(f"   ⚠ 释放输入状态失败: {str(e)}")
    
    def execute_steps_with_loops(self, execution_steps, task):
        """执行支持嵌套循环的步骤序列。"""
        return self.sequence_executor.execute(
            execution_steps,
            task,
            self._execute_step_with_outcome,
        )

    def _execute_step_with_outcome(self, step_type, params, in_loop):
        return self.execute_step(step_type, params, in_loop=in_loop)
