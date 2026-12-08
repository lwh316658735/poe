# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

import tkinter as tk
from dataclasses import replace
from tkinter import messagebox

from poe_tool.application.ports import ConfigError
from poe_tool.domain.models import (
    ExecutionStep,
    InventoryConfig,
    ReforgeTask,
    execution_step_from_dict,
)


class TaskFormSaveMixin:
    def save_current_task(self) -> None:
        """保存当前任务"""
        editable, reason = self.task_manager.can_edit_reforge_task(
            self.current_edit_task.id
        )
        if not editable:
            messagebox.showwarning("无法编辑", reason)
            return
        task_name = self.edit_task_name_var.get().strip()
        if not task_name:
            messagebox.showerror("错误", "请输入任务名称")
            return
        loop_count = self._read_loop_count()
        interval = self._read_interval()
        inventory = self._read_inventory_config()
        if loop_count is None or interval is None or inventory is None:
            return
        resolution = self.edit_resolution_var.get().strip() or "未知"
        description = self.edit_task_description_text.get(1.0, tk.END).strip()
        try:
            task = self._build_edited_task(
                task_name,
                description,
                loop_count,
                interval,
                resolution,
                inventory,
            )
            self.task_manager.save_edited_reforge_task(task)
        except (ConfigError, ValueError) as exc:
            messagebox.showerror("保存失败", str(exc), parent=self.edit_window)
            return
        if self.refresh_callback:
            self.refresh_callback()
        messagebox.showinfo("成功", "任务保存成功", parent=self.edit_window)
        self.update_status(f"任务 {task_name} 保存成功")
        self.edit_window.destroy()

    def _read_loop_count(self):
        try:
            loop_count = int(self.edit_loop_count_var.get())
            if loop_count < 1:
                messagebox.showerror("错误", "循环次数必须大于0")
                return None
            return loop_count
        except ValueError:
            messagebox.showerror("错误", "请输入有效的循环次数")
            return None

    def _read_interval(self):
        try:
            interval_ms = int(self.edit_interval_var.get())
            if interval_ms <= 0:
                messagebox.showerror("错误", "间隔时间必须大于0")
                return None
            return interval_ms / 1000.0
        except ValueError:
            messagebox.showerror("错误", "请输入有效的间隔时间")
            return None

    def _read_inventory_config(self) -> InventoryConfig | None:
        try:
            cell_size = int(self.edit_cell_size_var.get())
            bag_width = int(self.edit_bag_width_var.get())
            bag_height = int(self.edit_bag_height_var.get())
            first_slot_x = int(self.edit_first_slot_x_var.get())
            first_slot_y = int(self.edit_first_slot_y_var.get())
            
            if not 20 <= cell_size <= 100:
                messagebox.showerror("错误", "每格大小必须在20-100像素之间")
                return None
            if not 1 <= bag_width <= 20:
                messagebox.showerror("错误", "横向格子数必须在1-20之间")
                return None
            if not 1 <= bag_height <= 20:
                messagebox.showerror("错误", "竖向格子数必须在1-20之间")
                return None
            if -1 in {first_slot_x, first_slot_y}:
                messagebox.showerror("保存失败", "背包第一格坐标未设置！\n\n请设置背包第一格的X和Y坐标后再保存任务。")
                return None
            return replace(
                self.current_edit_task.inventory_config or InventoryConfig(),
                cell_size=cell_size,
                width=bag_width,
                height=bag_height,
                first_slot_x=first_slot_x,
                first_slot_y=first_slot_y,
            )
        except ValueError:
            messagebox.showerror("错误", "背包配置参数必须是有效的数字")
            return None

    def _build_edited_task(
        self,
        task_name: str,
        task_description: str,
        loop_count: int,
        interval: float,
        resolution: str,
        inventory: InventoryConfig,
    ) -> ReforgeTask:
        steps = [
            step if isinstance(step, ExecutionStep) else execution_step_from_dict(step)
            for step in self.execution_steps
        ]
        return replace(
            self.current_edit_task,
            name=task_name,
            description=task_description,
            loop_count=loop_count,
            interval=interval,
            execution_steps=steps,
            resolution=resolution,
            inventory_config=inventory,
            is_subtask=self.edit_is_subtask_var.get(),
        )
    
