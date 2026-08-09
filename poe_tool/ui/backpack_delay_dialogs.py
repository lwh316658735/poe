# -*- coding: utf-8 -*-
"""TaskEditor 的分组界面职责。"""

import tkinter as tk
from tkinter import ttk, messagebox


class BackpackDelayDialogsMixin:
    def create_backpack_position_dialog(self, current_params=None):
        """创建背包位置设置对话框"""
        is_edit_mode = current_params is not None
        title = "编辑背包位置" if is_edit_mode else "背包位置设置"
        dialog = tk.Toplevel(self.edit_window)
        size = "450x320"
        dialog.title(title)
        dialog.geometry(size)
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 225
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 160
        dialog.geometry(f"{size}+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.grid_columnconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(main_frame, text="背包位置设置", font=("Microsoft YaHei", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 20))
        
        # 获取当前参数
        current_grid_position = 1
        if current_params:
            current_grid_position = current_params.get('grid_position', current_params.get('position', 1))
        
        # 背包位置设置
        ttk.Label(main_frame, text="背包位置:", font=("Microsoft YaHei", 11)).grid(
            row=1, column=0, sticky=tk.W, pady=(0, 8))
        
        grid_position_var = tk.IntVar(value=current_grid_position)
        position_entry = ttk.Entry(main_frame, textvariable=grid_position_var, 
                              width=20, font=("Arial", 11))
        position_entry.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=(0, 8))
        
        # 位置说明
        position_info = ttk.Label(main_frame, text="(输入格子编号作为偏移参数，第1格=偏移0格)", 
                             font=("Microsoft YaHei", 9), foreground="#666666")
        position_info.grid(row=2, column=0, columnspan=2, pady=(0, 8))
        
        # 功能说明
        feature_info = ttk.Label(main_frame, 
                               text="💡 相对移动模式：基于当前位置进行相对偏移\n" +
                                    "   • 第1格参数 = 相对偏移+0格（保持当前位置）\n" +
                                    "   • 第2格参数 = 相对偏移+1格\n" +
                                    "   • 第6格参数 = 相对偏移+5格\n" +
                                    "   • 移动单元格会改变当前位置基准", 
                               font=("Microsoft YaHei", 8), foreground="#0066CC",
                               justify=tk.LEFT)
        feature_info.grid(row=3, column=0, columnspan=2, pady=(0, 15))
        

        
        result = [None]
        
        def confirm():
            try:
                grid_pos = grid_position_var.get()
                
                # 检查位置是否有效
                if hasattr(self, 'current_edit_task') and self.current_edit_task and hasattr(self.current_edit_task, 'inventory_config') and self.current_edit_task.inventory_config:
                    # 从当前编辑的任务中获取背包配置
                    bag_width = self.current_edit_task.inventory_config.width
                    bag_height = self.current_edit_task.inventory_config.height
                else:
                    # 使用默认配置（创建新任务时）
                    bag_width = self.task_manager.default_inventory_config.get('width', 12)
                    bag_height = self.task_manager.default_inventory_config.get('height', 5)
                
                if grid_pos < 1 or grid_pos > bag_width * bag_height:
                    messagebox.showerror("错误", f"位置超出背包范围！\n\n有效范围: 1 到 {bag_width * bag_height}")
                    return
                
                if is_edit_mode:
                    result[0] = {
                        'params': {
                            'grid_position': grid_pos,
                            'position': grid_pos
                        },
                        'description': f'背包相对移动: +{grid_pos-1}格 (第{grid_pos}格参数)'
                    }
                else:
                    result[0] = {
                        'step': self.step_counter,
                        'type': 'backpack_position',
                        'params': {
                            'grid_position': grid_pos,
                            'position': grid_pos
                        },
                        'description': f'背包相对移动: +{grid_pos-1}格 (第{grid_pos}格参数)'
                    }
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数值")
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=4, column=0, columnspan=2, pady=(20, 0))
        
        confirm_btn = ttk.Button(button_frame, text="确定", command=confirm, width=12)
        cancel_btn = ttk.Button(button_frame, text="取消", command=dialog.destroy, width=12)
        
        confirm_btn.pack(side=tk.LEFT, padx=(0, 10))
        cancel_btn.pack(side=tk.LEFT)
        
        # 绑定快捷键
        dialog.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())
        
        # 设置焦点
        position_entry.focus()
        position_entry.select_range(0, tk.END)
        
        dialog.wait_window()
        return result[0]
    
    def create_delay_dialog(self, current_delay=100):
        """创建延迟设置对话框"""
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("延迟设置")
        size = "380x280"
        dialog.geometry(size)
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 190
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 125
        dialog.geometry(f"{size}+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="30")
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.columnconfigure(0, weight=1)
        
        # 标题 - 完全居中
        title_label = ttk.Label(main_frame, text="设置延迟时间", font=("Microsoft YaHei", 14, "bold"))
        title_label.grid(row=0, column=0, pady=(0, 25))
        
        # 输入区域框架
        input_frame = ttk.Frame(main_frame)
        input_frame.grid(row=1, column=0, pady=(0, 20))
        
        # 延迟时间输入 - 水平居中
        ttk.Label(input_frame, text="延迟时间(毫秒):", font=("Microsoft YaHei", 11)).pack(pady=(0, 8))
        delay_var = tk.StringVar(value=str(current_delay))
        delay_entry = ttk.Entry(input_frame, textvariable=delay_var, width=20, font=("Arial", 11), justify='center')
        delay_entry.pack()
        delay_entry.focus()
        delay_entry.select_range(0, tk.END)
        
        # 说明文字 - 居中
        info_label = ttk.Label(main_frame, text="建议范围: 50 - 5000 毫秒", font=("Microsoft YaHei", 9), foreground="#666666")
        info_label.grid(row=2, column=0, pady=(0, 25))
        
        result = [None]
        
        def confirm():
            try:
                delay_ms = int(delay_var.get())
                if delay_ms < 1:
                    messagebox.showerror("错误", "延迟时间必须大于0毫秒")
                    return
                if delay_ms > 60000:
                    messagebox.showerror("错误", "延迟时间不能超过60秒(60000毫秒)")
                    return
                
                result[0] = {
                    'step': self.step_counter,
                    'type': 'delay',
                    'params': {'delay_ms': delay_ms},
                    'description': f'延迟 {delay_ms} 毫秒'
                }
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数值")
        
        # 按钮框架 - 居中显示
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=3, column=0, pady=(15, 0))
        
        # 创建更美观的按钮样式
        style = ttk.Style()
        style.configure('Accent.TButton', font=('Microsoft YaHei', 10))
        
        confirm_btn = ttk.Button(button_frame, text="✓ 确定", command=confirm, 
                                style='Accent.TButton', width=15)
        cancel_btn = ttk.Button(button_frame, text="✕ 取消", command=dialog.destroy, 
                               width=15)
        
        confirm_btn.pack(side=tk.LEFT, padx=(0, 15), pady=5)
        cancel_btn.pack(side=tk.LEFT, pady=5)
        
        # 绑定回车键和ESC键
        delay_entry.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())
        
        dialog.wait_window()
        return result[0]
    
    def edit_mouse_move_step(self, step_index):
        """编辑鼠标移动步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用统一的鼠标移动对话框
        result = self.create_mouse_move_dialog(current_params)
        
        if result:
            # 更新步骤
            self.update_step_info(self.execution_steps[step_index], 
                                params=result['params'], 
                                description=result['description'])
            self.refresh_execution_list()
            return True
        
        return False
    
    def edit_reforge_item_step(self, step_index):
        """编辑洗物品步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用统一的洗物品对话框
        result = self.create_reforge_dialog(current_params)
        
        if result:
            # 更新步骤
            self.update_step_info(self.execution_steps[step_index], 
                                params=result['params'], 
                                description=result['description'])
            self.refresh_execution_list()
            return True
        
        return False
    
