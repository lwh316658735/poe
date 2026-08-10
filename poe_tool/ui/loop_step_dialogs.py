# -*- coding: utf-8 -*-
"""TaskEditor 的分组界面职责。"""

import tkinter as tk
from tkinter import ttk, messagebox

from poe_tool.domain.models import (
    KEYBOARD_ACTION_MAPPING, KEYBOARD_ACTION_REVERSE_MAPPING,
)
from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


class LoopStepDialogsMixin:
    def create_keyboard_dialog(self, current_params=None):
        """创建统一的键盘操作对话框，支持添加和编辑"""
        is_edit_mode = current_params is not None
        title = "编辑键盘操作" if is_edit_mode else "键盘操作设置"
        
        dialog = create_hidden_toplevel(self.edit_window)
        dialog.title(title)
        dialog.transient(self.edit_window)
        dialog.resizable(False, False)
        
        # 主框架 - 简洁设计
        main_frame = ttk.Frame(dialog, padding="25")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 配置主框架的网格权重
        main_frame.grid_columnconfigure(1, weight=1)
        
        # 标题 - 简洁居中
        title_label = ttk.Label(main_frame, text="键盘操作设置", font=("Microsoft YaHei", 12, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 25))
        
        # 获取当前参数
        current_action = "press"
        current_key = ""
        if current_params:
            current_action = current_params.get('action', 'press')
            current_key = current_params.get('key', '')
        
        # 操作类型设置 - 中文描述
        ttk.Label(main_frame, text="操作类型:", font=("Microsoft YaHei", 10)).grid(
            row=1, column=0, sticky=tk.W, pady=(0, 8))
        
        # 使用数据结构中定义的映射
        action_display_to_value = KEYBOARD_ACTION_MAPPING
        action_value_to_display = KEYBOARD_ACTION_REVERSE_MAPPING
        
        action_var = tk.StringVar(value=action_value_to_display.get(current_action, "完整按键 (按下+松开)"))
        action_combo = ttk.Combobox(main_frame, textvariable=action_var, 
                                   values=list(action_display_to_value.keys()),
                                   state="readonly", width=25, font=("Microsoft YaHei", 10))
        action_combo.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=(0, 15))
        
        # 按键设置 - 默认键盘监听
        ttk.Label(main_frame, text="按键:", font=("Microsoft YaHei", 10)).grid(
            row=2, column=0, sticky=tk.W, pady=(0, 8))
        
        key_var = tk.StringVar(value=current_key.upper())
        key_entry = ttk.Entry(main_frame, textvariable=key_var, width=20, font=("Arial", 11),
                             justify='center', state='readonly')
        key_entry.grid(row=2, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=(0, 8))
        
        # 状态显示
        status_var = tk.StringVar()
        status_label = ttk.Label(main_frame, textvariable=status_var, 
                               font=("Microsoft YaHei", 9), foreground="#666666")
        status_label.grid(row=3, column=0, columnspan=2, pady=(5, 20))
        
        # 键盘监听功能 - 默认开启
        is_listening = [True]  # 默认开启监听
        
        def update_status():
            if is_listening[0]:
                status_var.set("⌨️ 请按下要设置的按键...")
                key_entry.configure(state='readonly')
            else:
                status_var.set("✓ 按键已设置，可点击输入框重新录入")
                key_entry.configure(state='normal')
        
        def on_key_press(event):
            if is_listening[0]:
                # 获取按键名称
                key_name = event.keysym
                if key_name and key_name not in ['Escape']:  # 排除取消键，允许回车键
                    key_var.set(key_name.upper())
                    is_listening[0] = False
                    update_status()
                return "break"  # 阻止事件传播
        
        def on_key_entry_click(event):
            # 点击输入框重新开始监听
            if not is_listening[0]:
                is_listening[0] = True
                update_status()
                dialog.focus_set()
        
        # 绑定事件
        dialog.bind('<KeyPress>', on_key_press)
        key_entry.bind('<Button-1>', on_key_entry_click)
        
        # 初始化状态
        if not current_key:  # 如果没有当前按键，开启监听
            update_status()
            dialog.focus_set()
        else:  # 如果有当前按键，显示已设置状态
            is_listening[0] = False
            update_status()
        
        result = [None]
        
        def confirm():
            # 如果正在监听，停止监听但不关闭对话框
            if is_listening[0]:
                if not key_var.get().strip():
                    messagebox.showwarning("提示", "请先按下一个按键")
                    return
                is_listening[0] = False
                update_status()
                return
            
            action_display = action_var.get()
            action = action_display_to_value.get(action_display, 'press')
            key = key_var.get().strip().lower()
            
            if not key:
                messagebox.showerror("错误", "请设置按键")
                return
            
            description = self.format_keyboard_description(action, key)
            
            if is_edit_mode:
                result[0] = {
                    'params': {'action': action, 'key': key},
                    'description': description
                }
            else:
                result[0] = {
                    'step': self.step_counter,
                    'type': 'keyboard',
                    'params': {'action': action, 'key': key},
                    'description': description
                }
            dialog.destroy()
        
        # 按钮框架 - 简洁居中
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=4, column=0, columnspan=2, pady=(10, 0))
        
        confirm_btn = ttk.Button(button_frame, text="确定", command=confirm, width=12)
        cancel_btn = ttk.Button(button_frame, text="取消", command=dialog.destroy, width=12)
        
        confirm_btn.pack(side=tk.LEFT, padx=(0, 10))
        cancel_btn.pack(side=tk.LEFT)
        
        # 绑定快捷键 - 智能处理监听状态
        def on_return(e):
            if is_listening[0]:
                # 监听状态下，将Return键设置为按键并停止监听
                key_var.set("RETURN")
                is_listening[0] = False
                update_status()
                return "break"
            else:
                confirm()
            return "break"
        
        def on_escape(e):
            if is_listening[0]:
                # 监听状态下Esc取消监听
                is_listening[0] = False
                update_status()
            else:
                dialog.destroy()
            return "break"
        
        dialog.bind('<Return>', on_return)
        dialog.bind('<Escape>', on_escape)

        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 200
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 160
        show_window_when_ready(dialog, f"400x320+{x}+{y}")
        dialog.grab_set()

        dialog.wait_window()
        return result[0]
    
