# -*- coding: utf-8 -*-
"""TaskManager 提取服务。"""

from poe_tool.application.manager_service import ManagerBoundService
from poe_tool.domain.models import (
    ExecutionStep,
    InventoryConfig,
    ReforgeTask,
    StepType,
    create_reforge_task,
    execution_step_from_dict,
)
from poe_tool.application.ports import ConfigError


class ReforgeTaskCatalog(ManagerBoundService):
    def add_reforge_task(
        self,
        name: str,
        loop_count: int,
        interval: float,
        execution_steps: list[dict],
        description: str = "",
        is_subtask: bool = False,
    ) -> str:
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
        
        # 创建任务对象
        task = create_reforge_task(
            task_id=task_id,
            name=name.strip(),
            description=description.strip(),
            loop_count=loop_count,
            interval=interval,
            execution_steps=steps,
            resolution=current_resolution,
            inventory_config=self._copy_default_inventory(),
            is_subtask=is_subtask,
        )
        
        self.reforge_tasks[task_id] = task
        self.save_reforge_tasks()
        return task_id

    def _copy_default_inventory(self) -> InventoryConfig:
        default = self.default_inventory_config
        return InventoryConfig(
            cell_size=default.cell_size,
            width=default.width,
            height=default.height,
            first_slot_x=default.first_slot_x,
            first_slot_y=default.first_slot_y,
            extra_fields=dict(default.extra_fields),
        )

    def save_edited_reforge_task(self, task: ReforgeTask) -> None:
        """在配置写入成功后发布编辑结果。"""
        editable, reason = self.can_edit_reforge_task(task.id)
        if not editable:
            raise ValueError(reason)
        current_task = self.reforge_tasks[task.id]
        if current_task.is_subtask and not task.is_subtask:
            referring_names = self._find_referring_task_names(task.id)
            if referring_names:
                names = "、".join(referring_names)
                raise ValueError(f"该子任务仍被以下任务引用：{names}")
        self._write_reforge_tasks(self.reforge_tasks | {task.id: task})
        self.reforge_tasks[task.id] = task

    def can_edit_reforge_task(self, task_id: str) -> tuple[bool, str | None]:
        """运行期间禁止编辑主任务及其启用的递归引用链。"""
        task_id = str(task_id)
        if task_id not in self.reforge_tasks:
            return False, "任务不存在"
        running_id = self.current_running_task
        if running_id is None:
            return True, None
        running_id = str(running_id)
        if task_id not in self._collect_active_reference_chain(running_id):
            return True, None
        running_name = self.reforge_tasks.get(running_id)
        display_name = running_name.name if running_name else running_id
        if task_id == running_id:
            return False, f"任务“{display_name}”正在运行，请先停止任务后再编辑"
        return False, f"该任务位于运行任务“{display_name}”的引用链中，请先停止任务后再编辑"

    def _find_referring_task_names(self, target_id: str) -> list[str]:
        referring_names = []
        for task in self.reforge_tasks.values():
            if any(self._step_references_task(step, target_id) for step in task.execution_steps):
                referring_names.append(task.name)
        return referring_names

    def _collect_active_reference_chain(self, root_id: str) -> set[str]:
        reachable = set()
        pending = [root_id]
        while pending:
            task_id = pending.pop()
            if task_id in reachable:
                continue
            reachable.add(task_id)
            task = self.reforge_tasks.get(task_id)
            if task is None:
                continue
            pending.extend(
                str(step.params.get("task_id"))
                for step in task.execution_steps
                if step.enabled
                and step.type == StepType.REFERENCE_TASK.value
                and str(step.params.get("task_id", "")) in self.reforge_tasks
            )
        return reachable

    @staticmethod
    def _step_references_task(step: ExecutionStep, target_id: str) -> bool:
        return (
            step.type == StepType.REFERENCE_TASK.value
            and str(step.params.get("task_id", "")) == target_id
        )
    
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
    
    def save_reforge_tasks(self) -> bool:
        """保存洗练任务，并保留兼容字段。"""
        try:
            self._write_reforge_tasks(self.reforge_tasks)
            return True
        except ConfigError as e:
            self.log_error(f"保存洗练任务失败: {str(e)}")
            return False

    def _write_reforge_tasks(self, tasks: dict[str, ReforgeTask]) -> None:
        self.config_repository.save_reforge_tasks(self.reforge_task_counter, tasks)
    
    def load_reforge_tasks(self):
        """加载洗练任务，并为旧任务补充内存默认值。"""
        try:
            result = self.config_repository.load_reforge_tasks()
            counter = result.counter
            tasks = result.tasks
            for task in tasks.values():
                if task.inventory_config is None:
                    task.inventory_config = InventoryConfig(
                        cell_size=self.default_inventory_config.cell_size,
                        width=self.default_inventory_config.width,
                        height=self.default_inventory_config.height,
                    )
            self.reforge_task_counter = counter
            self.reforge_tasks = tasks
            if result.migrated_item_detection_count:
                self.log_info(
                    "已将 "
                    f"{result.migrated_item_detection_count} 个旧物品检测步骤"
                    "转换为空条件块"
                )
                if result.migration_backup_path:
                    self.log_info(f"原任务配置已备份到: {result.migration_backup_path}")
            return len(self.reforge_tasks)
        except ConfigError as e:
            self.log_error(f"加载洗练任务失败: {str(e)}")
            return 0
    
    # =========================== 任务执行相关 ===========================
    
