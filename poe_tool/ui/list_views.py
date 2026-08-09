# -*- coding: utf-8 -*-
"""UIComponents 提取的界面职责。"""

import tkinter as tk

from poe_tool.infrastructure.lazy_module import LazyModule


keyboard = LazyModule("keyboard")


class ListViewsMixin:
    def refresh_task_list(self, tasks):
        """刷新定时任务列表显示"""
        # 保存当前选中的任务ID
        selected_task_id = self.get_selected_task_id()
        
        # 清空现有项
        try:
            for item in self.task_tree.get_children():
                try:
                    self.task_tree.delete(item)
                except Exception as e:
                    # 忽略删除不存在项目的错误
                    print(f"删除TreeView项目时出错 (忽略): {e}")
        except Exception as e:
            # 如果获取children失败，清空整个TreeView
            print(f"获取TreeView children时出错: {e}")
            try:
                # 尝试删除所有项目
                self.task_tree.delete(*self.task_tree.get_children())
            except tk.TclError as clear_error:
                print(f"清空TreeView失败: {clear_error}")
        
        # 添加所有任务，并恢复选中状态
        for task_id, task in tasks.items():
            active_text = "是" if task.active else "否"
            item_id = self.task_tree.insert('', 'end', values=(
                task_id,
                task.key,
                task.interval,
                active_text,
                task.status
            ))
            
            # 如果是之前选中的任务，重新选中它
            if selected_task_id and task_id == selected_task_id:
                self.task_tree.selection_set(item_id)
                self.task_tree.focus(item_id)
    
    def refresh_reforge_task_list(self, tasks, window_manager=None):
        """刷新任务列表显示"""
        # 保存当前选中的任务名称
        selected_task_name = self.get_selected_reforge_task_name()
        
        # 获取当前分辨率用于比较
        current_resolution = None
        if window_manager:
            current_resolution = window_manager.get_current_resolution_string()
        
        # 清空现有项
        for item in self.reforge_task_tree.get_children():
            self.reforge_task_tree.delete(item)
        
        # 添加所有任务，并恢复选中状态
        for task_id, task in tasks.items():
            loop_text = "无限" if task.loop_count == 0 else str(task.loop_count)
            # 根据is_running状态显示任务状态
            status = '运行中' if task.is_running else '已停止'
            # 获取任务描述，如果没有则显示空字符串
            description = getattr(task, 'description', '')
            # 获取分辨率，如果没有则显示"未知"
            task_resolution = getattr(task, 'resolution', None) or '未知'
            
            # 检查分辨率是否匹配
            resolution_display = task_resolution
            if (current_resolution and current_resolution != '未知' and 
                task_resolution != '未知' and task_resolution != current_resolution):
                resolution_display = f"{task_resolution} ⚠️"  # 添加警告标记
            
            # 检查是否为子任务（确保任务名称是字符串）
            task_name_str = str(task.name)
            is_subtask = task_name_str.startswith("子任务-")
            display_name = f"🔗 {task_name_str}" if is_subtask else task_name_str
            
            item_id = self.reforge_task_tree.insert('', 'end', values=(
                display_name,
                description,
                loop_text,
                task.interval,
                resolution_display,
                status
            ))
            
            # 设置标签用于样式
            tags = []
            
            # 如果分辨率不匹配，设置不同的颜色
            if (current_resolution and current_resolution != '未知' and 
                task_resolution != '未知' and task_resolution != current_resolution):
                self.reforge_task_tree.set(item_id, '分辨率', resolution_display)
                tags.append('resolution_mismatch')
            
            # 如果是子任务，添加子任务标签
            if is_subtask:
                tags.append('subtask')
            
            if tags:
                self.reforge_task_tree.item(item_id, tags=tuple(tags))
            
            # 如果是之前选中的任务，重新选中它
            if selected_task_name and str(task.name) == str(selected_task_name):
                self.reforge_task_tree.selection_set(item_id)
                self.reforge_task_tree.focus(item_id)
        
        # 配置不匹配分辨率的样式
        self.reforge_task_tree.tag_configure('resolution_mismatch', foreground='red')
        # 配置子任务的样式
        self.reforge_task_tree.tag_configure('subtask', foreground='gray')
    
