# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

import tkinter as tk
from tkinter import ttk, messagebox

from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


class LoopStartDialogMixin:
    def create_loop_start_dialog(self, current_params=None):
        """创建统一的循环开始对话框，支持添加和编辑"""
        is_edit_mode = current_params is not None
        title = "编辑循环设置" if is_edit_mode else "循环设置"
        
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
        title_label = ttk.Label(main_frame, text="循环设置", font=("Microsoft YaHei", 14, "bold"))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 25))
        
        # 获取当前参数
        current_count = 1
        current_interval = 0.1
        if current_params:
            current_count = current_params.get('loop_count', 1)
            current_interval = current_params.get('interval', 0.1)
        
        # 循环次数设置 - 简洁布局
        ttk.Label(main_frame, text="循环次数:", font=("Microsoft YaHei", 10)).grid(
            row=1, column=0, sticky=tk.W, pady=(0, 8))
        
        loop_count_var = tk.StringVar(value=str(current_count))
        loop_count_spinbox = ttk.Spinbox(main_frame, from_=0, to=9999, textvariable=loop_count_var, 
                                        width=15, font=("Arial", 10))
        loop_count_spinbox.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=(0, 8))
        
        # 简洁提示
        info_label = ttk.Label(main_frame, text="(0 表示无限循环)", 
                              font=("Microsoft YaHei", 8), foreground="#888888")
        info_label.grid(row=2, column=0, columnspan=2, pady=(0, 15))
        
        # 间隔时间设置 - 简洁布局
        ttk.Label(main_frame, text="间隔时间(毫秒):", font=("Microsoft YaHei", 10)).grid(
            row=3, column=0, sticky=tk.W, pady=(0, 8))
        
        # 将秒转换为毫秒显示
        current_interval_ms = int(current_interval * 1000)
        interval_var = tk.StringVar(value=str(current_interval_ms))
        interval_spinbox = ttk.Spinbox(main_frame, from_=1, to=60000, increment=1, 
                                      textvariable=interval_var, width=15, font=("Arial", 10))
        interval_spinbox.grid(row=3, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=(0, 8))
        
        # 间隔说明
        interval_info = ttk.Label(main_frame, text="(每次循环间的等待时间)", 
                                 font=("Microsoft YaHei", 8), foreground="#888888")
        interval_info.grid(row=4, column=0, columnspan=2, pady=(0, 20))
        
        result = [None]
        
        def confirm():
            try:
                loop_count = int(loop_count_var.get())
                interval_ms = int(interval_var.get())
                
                if loop_count < 0:
                    messagebox.showerror("错误", "循环次数不能为负数")
                    return
                
                if interval_ms <= 0:
                    messagebox.showerror("错误", "间隔时间必须大于0")
                    return
                
                # 将毫秒转换为秒存储
                interval = interval_ms / 1000.0
                
                count_desc = "无限次" if loop_count == 0 else f"{loop_count}次"
                
                if is_edit_mode:
                    result[0] = {
                        'params': {'loop_count': loop_count, 'interval': interval},
                        'description': f'开始循环 ({count_desc}, 间隔:{interval_ms}毫秒)'
                    }
                else:
                    result[0] = {
                        'step': self.step_counter,
                        'type': 'loop_start',
                        'params': {'loop_count': loop_count, 'interval': interval},
                        'description': f'开始循环 ({count_desc}, 间隔:{interval_ms}毫秒)'
                    }
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数值")
        
        # 按钮框架 - 简洁居中
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=5, column=0, columnspan=2, pady=(10, 0))
        
        confirm_btn = ttk.Button(button_frame, text="确定", command=confirm, width=12)
        cancel_btn = ttk.Button(button_frame, text="取消", command=dialog.destroy, width=12)
        
        confirm_btn.pack(side=tk.LEFT, padx=(0, 10))
        cancel_btn.pack(side=tk.LEFT)
        
        # 绑定快捷键
        dialog.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())

        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 190
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 140
        show_window_when_ready(dialog, f"380x280+{x}+{y}")
        dialog.grab_set()

        # 设置焦点到第一个输入框
        loop_count_spinbox.focus()
        loop_count_spinbox.select_range(0, tk.END)
        
        dialog.wait_window()
        return result[0]
    
