# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

import tkinter as tk
from tkinter import ttk

from poe_tool.domain.models import DEFAULT_CLICK_TYPES
from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


class ClickStepDialogMixin:
    def create_click_dialog(self, current_params=None):
        """创建统一的鼠标点击对话框，支持添加和编辑"""
        is_edit_mode = current_params is not None
        title = "编辑鼠标点击" if is_edit_mode else "鼠标点击设置"
        
        dialog = create_hidden_toplevel(self.edit_window)
        dialog.title(title)
        dialog.transient(self.edit_window)
        dialog.resizable(False, False)
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="25")
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.grid_columnconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(main_frame, text="鼠标点击设置", font=("Microsoft YaHei", 12, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 25))
        
        # 获取当前参数
        current_click_type = "左键点击"
        current_check_item = False
        if current_params:
            current_click_type = current_params.get('click_type', '左键点击')
            current_check_item = current_params.get('check_item_picked', False)
        
        # 点击类型选择
        ttk.Label(main_frame, text="点击类型:", font=("Microsoft YaHei", 10)).grid(
            row=1, column=0, sticky=tk.W, pady=(0, 8))
        
        click_type_var = tk.StringVar(value=current_click_type)
        click_type_combo = ttk.Combobox(main_frame, textvariable=click_type_var, 
                                       values=DEFAULT_CLICK_TYPES,
                                       state="readonly", width=20, font=("Microsoft YaHei", 10))
        click_type_combo.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=(0, 8))
        
        # 说明文字
        info_label = ttk.Label(main_frame, text="选择要执行的鼠标点击类型", 
                              font=("Microsoft YaHei", 9), foreground="#666666")
        info_label.grid(row=2, column=0, columnspan=2, pady=(5, 15))
        
        # 检查物品复选框（仅左键点击时显示）
        check_item_var = tk.BooleanVar(value=current_check_item)
        check_item_cb = ttk.Checkbutton(main_frame, 
                                       text="点击后检查物品是否被拾取",
                                       variable=check_item_var)
        check_item_cb.grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=(0, 5))
        
        # 复选框说明
        check_info = ttk.Label(main_frame, 
                             text="勾选后会在点击后复制物品信息，\n最多重试5次确保物品被拾取",
                             font=("Microsoft YaHei", 9), 
                             foreground="#666666")
        check_info.grid(row=4, column=0, columnspan=2, pady=(0, 20))
        
        # 根据点击类型显示/隐藏复选框
        def update_checkbox_visibility(*args):
            if click_type_var.get() == "左键点击":
                check_item_cb.grid()
                check_info.grid()
            else:
                check_item_cb.grid_remove()
                check_info.grid_remove()
                check_item_var.set(False)
        
        click_type_var.trace_add('write', update_checkbox_visibility)
        update_checkbox_visibility()
        
        result = [None]
        
        def confirm():
            click_type = click_type_var.get()
            check_item = check_item_var.get() if click_type == "左键点击" else False
            
            if is_edit_mode:
                result[0] = {
                    'params': {
                        'click_type': click_type,
                        'check_item_picked': check_item
                    },
                    'description': f"{click_type}{'(检查物品)' if check_item else ''}"
                }
            else:
                result[0] = {
                    'step': self.step_counter,
                    'type': 'click',
                    'params': {
                        'click_type': click_type,
                        'check_item_picked': check_item
                    },
                    'description': f"{click_type}{'(检查物品)' if check_item else ''}"
                }
            dialog.destroy()
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=5, column=0, columnspan=2, pady=(10, 0))
        
        confirm_btn = ttk.Button(button_frame, text="确定", command=confirm, width=12)
        cancel_btn = ttk.Button(button_frame, text="取消", command=dialog.destroy, width=12)
        
        confirm_btn.pack(side=tk.LEFT, padx=(0, 10))
        cancel_btn.pack(side=tk.LEFT)
        
        # 绑定快捷键
        dialog.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())

        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 175
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 160
        show_window_when_ready(dialog, f"350x320+{x}+{y}")
        dialog.grab_set()

        # 设置焦点
        click_type_combo.focus()
        
        dialog.wait_window()
        return result[0]
    
