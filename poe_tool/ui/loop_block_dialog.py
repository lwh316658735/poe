# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

import tkinter as tk
from tkinter import ttk, messagebox

from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


class LoopBlockDialogMixin:
    def create_loop_dialog(self, current_loop_start_params=None, current_loop_end_params=None):
        """创建合并的循环编辑对话框，支持添加和编辑循环块"""
        is_edit_mode = current_loop_start_params is not None
        title = "编辑循环块" if is_edit_mode else "添加循环块"
        
        dialog = create_hidden_toplevel(self.edit_window)
        dialog.title(title)
        dialog.transient(self.edit_window)
        dialog.resizable(False, False)
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="25")
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.grid_columnconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(main_frame, text="循环块设置", font=("Microsoft YaHei", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 25))
        
        # 获取当前参数
        current_count = 1
        current_interval = 0.1
        current_stop_on_condition = False
        if current_loop_start_params:
            current_count = current_loop_start_params.get('loop_count', 1)
            current_interval = current_loop_start_params.get('interval', 0.1)
            current_stop_on_condition = current_loop_start_params.get('stop_on_condition_met', False)
        
        # 循环次数设置
        ttk.Label(main_frame, text="循环次数:", font=("Microsoft YaHei", 11)).grid(
            row=1, column=0, sticky=tk.W, pady=(0, 8))
        
        loop_count_var = tk.StringVar(value=str(current_count))
        loop_count_spinbox = ttk.Spinbox(main_frame, from_=0, to=9999, textvariable=loop_count_var, 
                                        width=20, font=("Arial", 11))
        loop_count_spinbox.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=(0, 8))
        
        # 循环次数说明
        count_info = ttk.Label(main_frame, text="(0 表示无限循环)", 
                              font=("Microsoft YaHei", 9), foreground="#666666")
        count_info.grid(row=2, column=0, columnspan=2, pady=(0, 15))
        
        # 间隔时间设置
        ttk.Label(main_frame, text="间隔时间(毫秒):", font=("Microsoft YaHei", 11)).grid(
            row=3, column=0, sticky=tk.W, pady=(0, 8))
        
        # 将秒转换为毫秒显示
        current_interval_ms = int(current_interval * 1000)
        interval_var = tk.StringVar(value=str(current_interval_ms))
        interval_spinbox = ttk.Spinbox(main_frame, from_=1, to=60000, increment=1, 
                                      textvariable=interval_var, width=20, font=("Arial", 11))
        interval_spinbox.grid(row=3, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=(0, 8))
        
        # 间隔说明
        interval_info = ttk.Label(main_frame, text="(每次循环间的等待时间)", 
                                 font=("Microsoft YaHei", 9), foreground="#666666")
        interval_info.grid(row=4, column=0, columnspan=2, pady=(0, 20))
        
        # 高级选项标题
        advanced_title = ttk.Label(main_frame, text="高级选项", font=("Microsoft YaHei", 12, "bold"))
        advanced_title.grid(row=5, column=0, columnspan=2, pady=(10, 15))
        
        # 符合条件时停止循环选项
        stop_condition_var = tk.BooleanVar(value=current_stop_on_condition)
        stop_condition_cb = ttk.Checkbutton(main_frame, 
                                           text="符合条件时停止循环",
                                           variable=stop_condition_var)
        stop_condition_cb.grid(row=6, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        
        # 选项说明
        condition_info = ttk.Label(main_frame, 
                                  text="勾选后，当循环内的洗物品操作成功时会提前停止循环",
                                  font=("Microsoft YaHei", 9), 
                                  foreground="#666666",
                                  wraplength=380)
        condition_info.grid(row=7, column=0, columnspan=2, pady=(0, 20))
        
        # 预览区域
        preview_frame = ttk.LabelFrame(main_frame, text="预览", padding="10")
        preview_frame.grid(row=8, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 20))
        preview_frame.grid_columnconfigure(0, weight=1)
        
        preview_text = tk.Text(preview_frame, height=8, width=50, font=("Consolas", 9), 
                              state=tk.DISABLED, wrap=tk.WORD, bg="#f8f8f8")
        preview_text.grid(row=0, column=0, sticky=(tk.W, tk.E))
        
        def update_preview():
            try:
                count = int(loop_count_var.get())
                interval = float(interval_var.get())
                stop_on_condition = stop_condition_var.get()
                
                count_desc = "无限次" if count == 0 else f"{count}次"
                stop_desc = "符合条件时停止" if stop_on_condition else "执行完整循环"
                
                preview_content = f"""将添加以下步骤：

1. 开始循环
   - 循环次数: {count_desc}
   - 间隔时间: {interval}秒
   - 停止条件: {stop_desc}

2. [这里可以添加循环内的操作步骤]

3. 停止循环 (自动添加)

说明: 循环开始和结束将自动配对添加"""
                
                preview_text.config(state=tk.NORMAL)
                preview_text.delete(1.0, tk.END)
                preview_text.insert(1.0, preview_content)
                preview_text.config(state=tk.DISABLED)
            except (ValueError, tk.TclError):
                # 用户输入尚未形成完整数字时暂不刷新预览。
                return
        
        # 绑定预览更新
        loop_count_var.trace_add('write', lambda *args: update_preview())
        interval_var.trace_add('write', lambda *args: update_preview())
        stop_condition_var.trace_add('write', lambda *args: update_preview())
        
        # 初始更新预览
        update_preview()
        
        result = [None]
        
        def confirm():
            try:
                loop_count = int(loop_count_var.get())
                interval_ms = int(interval_var.get())
                stop_on_condition = stop_condition_var.get()
                
                if loop_count < 0:
                    messagebox.showerror("错误", "循环次数不能为负数")
                    return
                
                if interval_ms <= 0:
                    messagebox.showerror("错误", "间隔时间必须大于0")
                    return
                
                # 将毫秒转换为秒存储
                interval = interval_ms / 1000.0
                
                count_desc = "无限次" if loop_count == 0 else f"{loop_count}次"
                stop_desc = f", {('符合条件时停止' if stop_on_condition else '完整执行')}"
                
                result[0] = {
                    'loop_start': {
                        'step': self.step_counter,
                        'type': 'loop_start',
                        'params': {
                            'loop_count': loop_count, 
                            'interval': interval,
                            'stop_on_condition_met': stop_on_condition
                        },
                        'description': f'开始循环 ({count_desc}, 间隔:{interval_ms}毫秒{stop_desc})'
                    },
                    'loop_end': {
                        'step': self.step_counter + 1,
                        'type': 'loop_end',
                        'params': {},
                        'description': '停止循环'
                    }
                }
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数值")
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=9, column=0, columnspan=2, pady=(20, 0))
        
        confirm_btn = ttk.Button(button_frame, text="确定", command=confirm, width=12)
        cancel_btn = ttk.Button(button_frame, text="取消", command=dialog.destroy, width=12)
        
        confirm_btn.pack(side=tk.LEFT, padx=(0, 10))
        cancel_btn.pack(side=tk.LEFT)
        
        # 绑定快捷键
        dialog.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())

        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 225
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 300
        show_window_when_ready(dialog, f"450x600+{x}+{y}")
        dialog.grab_set()

        # 设置焦点
        loop_count_spinbox.focus()
        loop_count_spinbox.select_range(0, tk.END)
        
        dialog.wait_window()
        return result[0]
    
