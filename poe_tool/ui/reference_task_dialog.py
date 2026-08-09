# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

import tkinter as tk
from tkinter import ttk, messagebox


class ReferenceTaskDialogMixin:
    def create_reference_task_dialog(self, current_params=None):
        """创建引用子任务对话框"""
        is_edit_mode = current_params is not None
        title = "编辑引用任务" if is_edit_mode else "引用子任务"
        
        dialog = tk.Toplevel(self.edit_window)
        size = "500x420"
        dialog.title(title)
        dialog.geometry(size)
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 250
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 210
        dialog.geometry(f"{size}+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_rowconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(main_frame, text="选择要引用的任务", font=("Microsoft YaHei", 16, "bold"))
        title_label.grid(row=0, column=0, pady=(0, 20))
        
        # 获取当前任务的分辨率信息
        current_task_id = None
        current_task_resolution = None
        if hasattr(self, 'current_edit_task') and self.current_edit_task:
            # 找到当前任务的ID和分辨率
            for task_id, task in self.task_manager.reforge_tasks.items():
                if task == self.current_edit_task:
                    current_task_id = task_id
                    current_task_resolution = getattr(task, 'resolution', None)
                    break
        
        # 分辨率提示
        if current_task_resolution:
            resolution_tip = ttk.Label(main_frame, 
                                     text=f"💡 只显示分辨率为 {current_task_resolution} 的子任务（以'子任务-'开头）", 
                                     font=("Microsoft YaHei", 9), foreground="#2E86AB")
            resolution_tip.grid(row=1, column=0, pady=(0, 10))
        
        # 任务列表框架
        list_frame = ttk.LabelFrame(main_frame, text="可用子任务列表", padding="10")
        list_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 20))
        list_frame.grid_columnconfigure(0, weight=1)
        list_frame.grid_rowconfigure(0, weight=1)
        
        # 创建任务列表
        columns = ('任务名称', '描述', '步骤数')
        task_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=10)
        
        # 设置列标题和宽度
        task_tree.heading('任务名称', text='任务名称', anchor='w')
        task_tree.heading('描述', text='描述', anchor='w')
        task_tree.heading('步骤数', text='步骤数', anchor='center')
        
        task_tree.column('任务名称', width=150, minwidth=100)
        task_tree.column('描述', width=200, minwidth=150)
        task_tree.column('步骤数', width=80, minwidth=60, anchor='center')
        
        task_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=task_tree.yview)
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        task_tree.configure(yscrollcommand=scrollbar.set)
        
        # 填充任务列表（排除当前正在编辑的任务，且分辨率必须一致，只显示子任务）
        available_tasks = []
        for task_id, task in self.task_manager.reforge_tasks.items():
            # 排除当前正在编辑的任务
            if task_id != current_task_id:
                # 检查是否为子任务（只显示以"子任务-"开头的任务）
                task_name_str = str(task.name)
                if task_name_str.startswith("子任务-"):
                    # 检查分辨率是否一致
                    task_resolution = getattr(task, 'resolution', None)
                    if current_task_resolution and task_resolution and current_task_resolution == task_resolution:
                        step_count = len(task.execution_steps) if hasattr(task, 'execution_steps') else 0
                        description = getattr(task, 'description', '') or '无描述'
                        # 限制描述长度
                        if len(description) > 30:
                            description = description[:30] + '...'
                        
                        task_tree.insert('', tk.END, values=(task.name, description, step_count))
                        available_tasks.append((task_id, task))
        
        if not available_tasks:
            # 如果没有可用任务，显示提示
            if current_task_resolution:
                tip_text = f"没有分辨率为 {current_task_resolution} 的可引用子任务\n\n只能引用分辨率相同且以'子任务-'开头的任务"
            else:
                tip_text = "当前任务未设置分辨率\n\n请先设置任务分辨率后再引用子任务"
            
            no_task_label = ttk.Label(list_frame, text=tip_text, 
                                     font=("Microsoft YaHei", 10), foreground="#666666",
                                     justify=tk.CENTER)
            no_task_label.grid(row=0, column=0, pady=50)
        
        # 获取当前选中的任务
        current_selected_task = None
        if current_params and 'task_id' in current_params:
            current_selected_task = current_params['task_id']
            # 在列表中选中对应的任务
            for i, (task_id, task) in enumerate(available_tasks):
                if task_id == current_selected_task:
                    task_tree.selection_set(task_tree.get_children()[i])
                    task_tree.focus(task_tree.get_children()[i])
                    break
        
        result = [None]
        
        def confirm():
            selection = task_tree.selection()
            if not selection:
                messagebox.showerror("错误", "请选择一个任务")
                return
            
            # 获取选中的任务
            item = selection[0]
            index = task_tree.index(item)
            selected_task_id, selected_task = available_tasks[index]
            
            description = f'引用任务: {selected_task.name}'
            
            if is_edit_mode:
                result[0] = {
                    'params': {
                        'task_id': selected_task_id,
                        'task_name': selected_task.name
                    },
                    'description': description
                }
            else:
                result[0] = {
                    'step': self.step_counter,
                    'type': 'reference_task',
                    'params': {
                        'task_id': selected_task_id,
                        'task_name': selected_task.name
                    },
                    'description': description
                }
            dialog.destroy()
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=3, column=0, pady=(10, 0))
        
        confirm_btn = ttk.Button(button_frame, text="确定", command=confirm, width=12)
        cancel_btn = ttk.Button(button_frame, text="取消", command=dialog.destroy, width=12)
        
        confirm_btn.pack(side=tk.LEFT, padx=(0, 10))
        cancel_btn.pack(side=tk.LEFT)
        
        # 绑定双击事件
        task_tree.bind('<Double-1>', lambda e: confirm())
        
        # 绑定快捷键
        dialog.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())
        
        dialog.wait_window()
        return result[0]
    
