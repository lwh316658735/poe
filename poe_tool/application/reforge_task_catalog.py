# -*- coding: utf-8 -*-
"""TaskManager 提取服务。"""

from poe_tool.application.manager_service import ManagerBoundService
from poe_tool.domain.models import (
    create_reforge_task,
    execution_step_from_dict,
)
from poe_tool.application.ports import ConfigError


class ReforgeTaskCatalog(ManagerBoundService):
    def add_reforge_task(self, name: str, loop_count: int, interval: float, execution_steps: list[dict], description: str = "") -> str:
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
        steps = [
            execution_step_from_dict(step_data)
            for step_data in execution_steps
            if isinstance(step_data, dict)
        ]
        
        # 创建默认背包配置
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
            self._notify_ui()
            
            return True
        return False
    
    def generate_task_id(self):
        """生成新的任务ID"""
        self.reforge_task_counter += 1
        return str(self.reforge_task_counter)
    
    def save_reforge_tasks(self):
        """保存洗练任务，并保留兼容字段。"""
        try:
            self.config_repository.save_reforge_tasks(
                self.reforge_task_counter,
                self.reforge_tasks,
            )
            return True
        except ConfigError as e:
            self.log_error(f"保存洗练任务失败: {str(e)}")
            return False
    
    def load_reforge_tasks(self):
        """加载洗练任务，并为旧任务补充内存默认值。"""
        try:
            counter, tasks = self.config_repository.load_reforge_tasks()
            for task in tasks.values():
                if task.inventory_config is None:
                    task.inventory_config = InventoryConfig(
                        cell_size=self.default_inventory_config.cell_size,
                        width=self.default_inventory_config.width,
                        height=self.default_inventory_config.height,
                    )
            self.reforge_task_counter = counter
            self.reforge_tasks = tasks
            return len(self.reforge_tasks)
        except ConfigError as e:
            self.log_error(f"加载洗练任务失败: {str(e)}")
            return 0
    
    # =========================== 任务执行相关 ===========================
    
