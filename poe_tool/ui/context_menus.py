# -*- coding: utf-8 -*-
"""UIComponents 提取的界面职责。"""

import tkinter as tk

from poe_tool.infrastructure.lazy_module import LazyModule


keyboard = LazyModule("keyboard")


class ContextMenusMixin:
    def show_reforge_task_context_menu(self, event):
        """显示任务右键菜单"""
        # 选中点击的项目
        item = self.reforge_task_tree.identify_row(event.y)
        if item:
            self.reforge_task_tree.selection_set(item)
            
            # 创建右键菜单
            context_menu = tk.Menu(self.root, tearoff=0)
            context_menu.add_command(
                label="➕ 添加任务", 
                command=self.callbacks['add_reforge_task']
            )
            context_menu.add_separator()
            context_menu.add_command(
                label="📋 复制任务", 
                command=self.callbacks['copy_selected_reforge_task']
            )
            context_menu.add_command(
                label="🗑 删除任务", 
                command=self.callbacks['delete_selected_reforge_task']
            )
            context_menu.add_separator()
            context_menu.add_command(
                label="📤 导出任务", 
                command=self.callbacks['export_reforge_task']
            )
            context_menu.add_command(
                label="📥 导入任务", 
                command=self.callbacks['import_reforge_task']
            )
            
            # 显示菜单
            try:
                context_menu.post(event.x_root, event.y_root)
            finally:
                # 确保菜单在使用后被销毁
                context_menu.bind('<FocusOut>', lambda e: context_menu.destroy())
        else:
            # 如果没有点击在任务项上，显示添加和导入选项
            context_menu = tk.Menu(self.root, tearoff=0)
            context_menu.add_command(
                label="➕ 添加任务", 
                command=self.callbacks['add_reforge_task']
            )
            context_menu.add_separator()
            context_menu.add_command(
                label="📥 导入任务", 
                command=self.callbacks['import_reforge_task']
            )
            
            # 显示菜单
            try:
                context_menu.post(event.x_root, event.y_root)
            finally:
                # 确保菜单在使用后被销毁
                context_menu.bind('<FocusOut>', lambda e: context_menu.destroy())
    
    def show_item_context_menu(self, event):
        """显示物品坐标列表右键菜单"""
        # 选中点击的项目
        item = self.item_tree.identify_row(event.y)
        if item:
            self.item_tree.selection_set(item)
            
            # 获取选中项的显示名称
            display_name = self.item_tree.item(item)['values'][0]
            real_item_name = self.extract_real_item_name(display_name)
            
            # 判断是否为子项
            is_child_item = '-' in real_item_name and real_item_name.split('-')[-1].isdigit()
            
            # 创建右键菜单
            context_menu = tk.Menu(self.root, tearoff=0)
            context_menu.add_command(
                label="➕ 添加物品", 
                command=self.callbacks['add_item_coordinate']
            )
            
            # 只有父项才显示"添加子项"选项
            if not is_child_item:
                context_menu.add_command(
                    label="🔗 添加子项", 
                    command=self.callbacks['add_item_subitem']
                )
            
            context_menu.add_separator()
            context_menu.add_command(
                label="🗑 删除物品", 
                command=self.callbacks['delete_selected_item']
            )
            
            # 显示菜单
            try:
                context_menu.post(event.x_root, event.y_root)
            finally:
                # 确保菜单在使用后被销毁
                context_menu.bind('<FocusOut>', lambda e: context_menu.destroy())
        else:
            # 如果没有点击在物品项上，显示添加选项
            context_menu = tk.Menu(self.root, tearoff=0)
            context_menu.add_command(
                label="➕ 添加物品", 
                command=self.callbacks['add_item_coordinate']
            )
            
            # 显示菜单
            try:
                context_menu.post(event.x_root, event.y_root)
            finally:
                # 确保菜单在使用后被销毁
                context_menu.bind('<FocusOut>', lambda e: context_menu.destroy())
    
    def toggle_log_frame_display(self, show):
        """根据日志级别控制状态日志区域的显示/隐藏"""
        try:
            if hasattr(self, 'log_frame'):
                if show:
                    # 显示日志区域
                    self.log_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(5, 0))
                else:
                    # 隐藏日志区域
                    self.log_frame.grid_remove()
        except Exception as e:
            print(f"控制日志区域显示失败: {e}")
