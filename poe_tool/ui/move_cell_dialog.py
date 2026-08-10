# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

import tkinter as tk
from tkinter import ttk, messagebox

from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


class MoveCellDialogMixin:
    def create_move_cell_dialog(self, current_params=None):
        """创建移动单元格设置对话框"""
        is_edit_mode = current_params is not None
        title = "编辑移动单元格" if is_edit_mode else "移动单元格设置"
        
        dialog = create_hidden_toplevel(self.edit_window)
        size = "450x440"
        dialog.title(title)
        dialog.transient(self.edit_window)
        dialog.resizable(False, False)
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.grid_columnconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(main_frame, text="移动单元格设置", font=("Microsoft YaHei", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 20))
        
        # 获取当前参数
        current_rows = 0
        current_cols = 0
        if current_params:
            current_rows = current_params.get('rows', 0)
            current_cols = current_params.get('cols', 0)
        
        # 移动行数设置
        ttk.Label(main_frame, text="移动行数:", font=("Microsoft YaHei", 11)).grid(
            row=1, column=0, sticky=tk.W, pady=(0, 8))
        
        rows_var = tk.IntVar(value=current_rows)
        rows_entry = ttk.Entry(main_frame, textvariable=rows_var, 
                              width=20, font=("Arial", 11))
        rows_entry.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=(0, 8))
        
        # 行数说明
        rows_info = ttk.Label(main_frame, text="(正数向下移动，负数向上移动)", 
                             font=("Microsoft YaHei", 9), foreground="#666666")
        rows_info.grid(row=2, column=0, columnspan=2, pady=(0, 15))
        
        # 移动列数设置
        ttk.Label(main_frame, text="移动列数:", font=("Microsoft YaHei", 11)).grid(
            row=3, column=0, sticky=tk.W, pady=(0, 8))
        
        cols_var = tk.IntVar(value=current_cols)
        cols_entry = ttk.Entry(main_frame, textvariable=cols_var, 
                              width=20, font=("Arial", 11))
        cols_entry.grid(row=3, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=(0, 8))
        
        # 列数说明
        cols_info = ttk.Label(main_frame, text="(正数向右移动，负数向左移动)", 
                             font=("Microsoft YaHei", 9), foreground="#666666")
        cols_info.grid(row=4, column=0, columnspan=2, pady=(0, 15))
        
        # 功能说明
        function_frame = ttk.LabelFrame(main_frame, text="💡 功能说明", padding="10")
        function_frame.grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 15))
        
        function_text = """• 移动单元格只修改位置跟踪器，不执行实际鼠标移动
• 实际的鼠标移动由"背包相对移动"步骤执行
• 行数和列数都为0时，保持当前位置不变
• 行数超过最大行数时，自动移到下一列的第一行
• 列数超过最大列数时，停止任务执行
• 配合背包起始位置设置，实现灵活的背包遍历"""
        
        function_label = ttk.Label(function_frame, text=function_text, 
                                  font=("Microsoft YaHei", 9), foreground="#0066CC")
        function_label.pack(anchor=tk.W)
        
        result = [None]
        
        def confirm():
            try:
                rows = rows_var.get()
                cols = cols_var.get()
                
                # 允许行数和列数都为0，表示移动到上一次背包位置
                
                # 生成描述
                if rows == 0 and cols == 0:
                    description = '移动单元格: 保持当前位置(行0 列0)'
                else:
                    description = f'移动单元格: 行{rows:+d} 列{cols:+d} (仅修改位置索引)'
                
                if is_edit_mode:
                    result[0] = {
                        'params': {
                            'rows': rows,
                            'cols': cols
                        },
                        'description': description
                    }
                else:
                    result[0] = {
                        'step': self.step_counter,
                        'type': 'move_cell',
                        'params': {
                            'rows': rows,
                            'cols': cols
                        },
                        'description': description
                    }
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数值")
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=6, column=0, columnspan=2, pady=(20, 0))
        
        confirm_btn = ttk.Button(button_frame, text="确定", command=confirm, width=12)
        cancel_btn = ttk.Button(button_frame, text="取消", command=dialog.destroy, width=12)
        
        confirm_btn.pack(side=tk.LEFT, padx=(0, 10))
        cancel_btn.pack(side=tk.LEFT)
        
        # 绑定快捷键
        dialog.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())

        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 225
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 220
        show_window_when_ready(dialog, f"{size}+{x}+{y}")
        dialog.grab_set()

        # 设置焦点
        rows_entry.focus()
        rows_entry.select_range(0, tk.END)
        
        dialog.wait_window()
        return result[0]
