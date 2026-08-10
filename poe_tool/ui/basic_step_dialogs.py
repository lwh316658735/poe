# -*- coding: utf-8 -*-
"""基础步骤对话框。"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import List, Optional, Tuple, Union

from poe_tool.domain.models import ExecutionStep
from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


class BasicStepDialogsMixin:
    def add_function(self, function_type: str) -> None:
        """将功能添加到焦点步骤后；没有选择时追加到列表末尾。"""
        selected_steps, focused_step = self._capture_execution_selection()
        position = len(self.execution_steps)
        if focused_step is not None:
            for index, step in enumerate(self.execution_steps):
                if step is focused_step:
                    position = index + 1
                    break

        if self.insert_step_at_position(position, function_type):
            self._restore_execution_selection(selected_steps, focused_step)

    def _capture_execution_selection(
        self
    ) -> Tuple[List[Union[ExecutionStep, dict]], Optional[Union[ExecutionStep, dict]]]:
        """保存当前选择，并以焦点行作为插入位置基准。"""
        selected_items = self.exec_tree.selection()
        if not selected_items:
            return [], None

        focused_item = self.exec_tree.focus()
        if focused_item not in selected_items:
            focused_item = selected_items[0]

        selected_steps = []
        focused_step = None
        for item in selected_items:
            step = self._get_step_for_tree_item(item)
            if step is not None:
                selected_steps.append(step)
                if item == focused_item:
                    focused_step = step

        if focused_step is None and selected_steps:
            focused_step = selected_steps[0]
        return selected_steps, focused_step

    def _get_step_for_tree_item(
        self, item: str
    ) -> Optional[Union[ExecutionStep, dict]]:
        """取得执行列表条目对应的步骤对象。"""
        try:
            step_num = int(self.exec_tree.item(item)['values'][1])
        except (IndexError, KeyError, TypeError, ValueError, tk.TclError):
            return None

        for step in self.execution_steps:
            if self.get_step_info(step)['step'] == step_num:
                return step
        return None

    def _restore_execution_selection(
        self,
        selected_steps: List[Union[ExecutionStep, dict]],
        focused_step: Optional[Union[ExecutionStep, dict]]
    ) -> None:
        """刷新列表后按步骤对象恢复选择和焦点。"""
        selected_ids = {id(step) for step in selected_steps}
        focused_id = id(focused_step) if focused_step is not None else None
        selected_items = []
        focused_item = None

        for item in self.exec_tree.get_children():
            step = self._get_step_for_tree_item(item)
            if step is None:
                continue
            if id(step) in selected_ids:
                selected_items.append(item)
            if id(step) == focused_id:
                focused_item = item

        if selected_items:
            self.exec_tree.selection_set(*selected_items)
        if focused_item is not None:
            self.exec_tree.focus(focused_item)
            self.exec_tree.see(focused_item)
    
    def create_mouse_move_dialog(self, current_params=None):
        """创建统一的鼠标移动对话框"""
        dialog = create_hidden_toplevel(self.edit_window)
        dialog.title("🖱️ 鼠标移动设置")
        dialog.transient(self.edit_window)
        dialog.resizable(False, False)
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="25")
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.columnconfigure(0, weight=1)
        
        # 标题
        title_label = ttk.Label(main_frame, text="设置鼠标移动目标", font=("Microsoft YaHei", 14, "bold"))
        title_label.grid(row=0, column=0, pady=(0, 20))
        
        # 移动类型选择框架
        type_frame = ttk.LabelFrame(main_frame, text="🎯 移动类型", padding="15")
        type_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        type_frame.columnconfigure(0, weight=1)
        
        # 获取当前参数
        current_type = "item"
        current_item = ""
        current_x = 0
        current_y = 0
        current_check_quantity = False
        
        if current_params:
            current_type = current_params.get('type', 'item')
            current_item = current_params.get('item_name', '')
            current_x = current_params.get('x', 0)
            current_y = current_params.get('y', 0)
            current_check_quantity = current_params.get('check_quantity', False)
        
        move_type_var = tk.StringVar(value=current_type)
        
        # 单选按钮 - 美化样式
        item_radio_frame = ttk.Frame(type_frame)
        item_radio_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Radiobutton(item_radio_frame, text="📦 移动到物品位置", variable=move_type_var, 
                       value="item", style="TRadiobutton").pack(side=tk.LEFT)
        
        coord_radio_frame = ttk.Frame(type_frame)
        coord_radio_frame.grid(row=1, column=0, sticky=(tk.W, tk.E))
        
        ttk.Radiobutton(coord_radio_frame, text="🎯 移动到指定坐标", variable=move_type_var, 
                       value="coordinate", style="TRadiobutton").pack(side=tk.LEFT)
        
        # 物品选择框架
        item_frame = ttk.LabelFrame(main_frame, text="📦 物品选择", padding="15")
        item_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        item_frame.columnconfigure(1, weight=1)
        
        ttk.Label(item_frame, text="物品名称:", font=("Microsoft YaHei", 10)).grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        item_name_var = tk.StringVar(value=current_item)
        item_combobox = ttk.Combobox(item_frame, textvariable=item_name_var, width=30, font=("Arial", 10))
        
        # 过滤掉子物品（以"-数字"结尾的物品）
        all_items = list(self.task_manager.item_coordinates.keys())
        parent_items = []
        for item_name in all_items:
            # 检查是否为子物品
            if '-' in item_name and item_name.split('-')[-1].isdigit():
                continue  # 跳过子物品
            parent_items.append(item_name)
        
        item_combobox['values'] = sorted(parent_items)  # 按字母顺序排序
        item_combobox.grid(row=0, column=1, sticky=(tk.W, tk.E))
        
        # 添加检测物品数量选项
        check_quantity_var = tk.BooleanVar(value=current_check_quantity)
        
        quantity_check_frame = ttk.Frame(item_frame)
        quantity_check_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W,), pady=(10, 0))
        
        ttk.Checkbutton(quantity_check_frame, text="是否检测物品数量", 
                       variable=check_quantity_var, 
                       style="TCheckbutton").pack(side=tk.LEFT)
        
        # 坐标设置框架
        coord_frame = ttk.LabelFrame(main_frame, text="🎯 坐标设置", padding="15")
        coord_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 20))
        
        coord_input_frame = ttk.Frame(coord_frame)
        coord_input_frame.pack()
        
        ttk.Label(coord_input_frame, text="X坐标:", font=("Microsoft YaHei", 10)).grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        x_var = tk.StringVar(value=str(current_x))
        x_entry = ttk.Entry(coord_input_frame, textvariable=x_var, width=15, font=("Arial", 10), justify='center')
        x_entry.grid(row=0, column=1, padx=(0, 20))
        
        ttk.Label(coord_input_frame, text="Y坐标:", font=("Microsoft YaHei", 10)).grid(row=0, column=2, sticky=tk.W, padx=(0, 10))
        y_var = tk.StringVar(value=str(current_y))
        y_entry = ttk.Entry(coord_input_frame, textvariable=y_var, width=15, font=("Arial", 10), justify='center')
        y_entry.grid(row=0, column=3)
        
        # 动态显示/隐藏框架
        def on_type_change(*args):
            if move_type_var.get() == 'item':
                item_frame.grid()
                coord_frame.grid_remove()
            else:
                item_frame.grid_remove()
                coord_frame.grid()
        
        move_type_var.trace_add('write', on_type_change)
        on_type_change()  # 初始化显示
        
        result = [None]
        
        def confirm():
            move_type = move_type_var.get()
            if move_type == "item":
                item_name = item_name_var.get().strip()
                if not item_name:
                    messagebox.showerror("错误", "请选择物品名称")
                    return
                
                # 构建参数字典
                params = {'type': 'item', 'item_name': item_name}
                # 添加检测数量选项
                params['check_quantity'] = check_quantity_var.get()
                
                # 构建描述
                description = f'移动鼠标到物品 {item_name}'
                if check_quantity_var.get():
                    description += ' (检测数量)'
                
                result[0] = {
                    'step': self.step_counter,
                    'type': 'mouse_move',
                    'params': params,
                    'description': description
                }
            else:
                try:
                    x = int(x_var.get())
                    y = int(y_var.get())
                    result[0] = {
                        'step': self.step_counter,
                        'type': 'mouse_move',
                        'params': {'type': 'coordinate', 'x': x, 'y': y},
                        'description': f'移动鼠标到坐标 ({x}, {y})'
                    }
                except ValueError:
                    messagebox.showerror("错误", "请输入有效的坐标数值")
                    return
            
            dialog.destroy()
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=4, column=0, pady=(10, 0))
        
        ttk.Button(button_frame, text="✓ 确定", command=confirm, width=15).pack(side=tk.LEFT, padx=(0, 15))
        ttk.Button(button_frame, text="✕ 取消", command=dialog.destroy, width=15).pack(side=tk.LEFT)
        
        # 绑定键盘快捷键
        dialog.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())

        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 260
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 200
        show_window_when_ready(dialog, f"520x400+{x}+{y}")
        dialog.grab_set()

        dialog.wait_window()
        return result[0]
    
