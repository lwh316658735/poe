# -*- coding: utf-8 -*-
"""TaskEditor 的分组界面职责。"""

import tkinter as tk
from tkinter import ttk, messagebox

from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


class BatchStepEditorMixin:
    def batch_edit_delays(self):
        """批量修改所有延迟参数"""
        # 找到所有delay步骤
        delay_steps = [step for step in self.execution_steps if self.get_step_info(step)['type'] == 'delay']
        
        if not delay_steps:
            messagebox.showinfo("提示", "当前执行列表中没有延迟步骤")
            return
        
        # 创建批量编辑对话框
        dialog = create_hidden_toplevel(self.edit_window)
        dialog.title("批量修改延迟")
        dialog.transient(self.edit_window)
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 信息显示
        info_text = f"找到 {len(delay_steps)} 个延迟步骤"
        ttk.Label(main_frame, text=info_text, font=("Arial", 10, "bold")).pack(pady=(0, 15))
        
        # 操作选择
        operation_frame = ttk.LabelFrame(main_frame, text="操作类型", padding="10")
        operation_frame.pack(fill=tk.X, pady=(0, 15))
        
        operation_var = tk.StringVar(value="set")
        ttk.Radiobutton(operation_frame, text="设置为指定值", variable=operation_var, value="set").pack(anchor=tk.W)
        ttk.Radiobutton(operation_frame, text="增加指定值", variable=operation_var, value="add").pack(anchor=tk.W)
        ttk.Radiobutton(operation_frame, text="乘以指定倍数", variable=operation_var, value="multiply").pack(anchor=tk.W)
        
        # 数值输入
        value_frame = ttk.Frame(main_frame)
        value_frame.pack(fill=tk.X, pady=(0, 15))
        
        ttk.Label(value_frame, text="数值:").pack(side=tk.LEFT, padx=(0, 10))
        value_var = tk.StringVar(value="100")
        value_entry = ttk.Entry(value_frame, textvariable=value_var, width=15)
        value_entry.pack(side=tk.LEFT, padx=(0, 10))
        value_entry.focus()
        
        # 根据操作类型显示不同的单位
        unit_label = ttk.Label(value_frame, text="毫秒")
        unit_label.pack(side=tk.LEFT)
        
        def update_unit_label():
            operation = operation_var.get()
            if operation == "set":
                unit_label.config(text="毫秒")
            elif operation == "add":
                unit_label.config(text="毫秒")
            elif operation == "multiply":
                unit_label.config(text="倍")
        
        # 绑定操作类型变化事件
        operation_var.trace_add('write', lambda *args: update_unit_label())
        
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(10, 0))
        
        ttk.Button(
            button_frame,
            text="确定",
            command=lambda: self._confirm_batch_delay_edit(
                delay_steps, operation_var, value_var, dialog
            ),
        ).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT)

        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 225
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 175
        show_window_when_ready(dialog, f"450x350+{x}+{y}")
        dialog.grab_set()
        value_entry.focus_set()

    def _confirm_batch_delay_edit(self, delay_steps, operation_var, value_var, dialog):
        try:
            operation = operation_var.get()
            value = float(value_var.get())
        except ValueError:
            messagebox.showerror("错误", "请输入有效的数值")
            return
        for step in delay_steps:
            info = self.get_step_info(step)
            current = info['params']['delay_ms']
            new_delay = self._calculate_delay(operation, current, value)
            self.update_step_info(
                step,
                params={'delay_ms': new_delay},
                description=f"延迟 {new_delay} 毫秒",
            )
        self.refresh_execution_list()
        messagebox.showinfo("成功", f"已修改 {len(delay_steps)} 个延迟步骤")
        dialog.destroy()

    @staticmethod
    def _calculate_delay(operation, current, value):
        if operation == "add":
            return max(1, current + int(value))
        if operation == "multiply":
            return max(1, int(current * value))
        return max(1, int(value))

    def delete_all_delays(self):
        """确认后删除当前编辑列表中的全部延迟步骤。"""
        delay_indexes = [
            index
            for index, step in enumerate(self.execution_steps)
            if self.get_step_info(step)['type'] == 'delay'
        ]
        if not delay_indexes:
            messagebox.showinfo(
                "提示",
                "当前执行列表中没有延迟步骤",
                parent=self.edit_window,
            )
            return

        confirmed = messagebox.askyesno(
            "确认删除",
            f"确定要删除所有 {len(delay_indexes)} 个延迟步骤吗？",
            parent=self.edit_window,
        )
        if not confirmed:
            return

        removed = self.step_model.delete_selection(delay_indexes)
        self.step_counter = len(self.execution_steps)
        self.refresh_execution_list()
        self.update_status(f"已删除 {len(removed)} 个延迟步骤")
    
    def batch_add_delays(self):
        """在尚未紧跟延迟的非延迟步骤后批量添加延迟。"""
        candidate_steps = self._batch_delay_candidates()
        
        if not candidate_steps:
            messagebox.showinfo("提示", "当前执行列表中没有可以添加延迟的步骤")
            return
        
        # 创建批量添加延迟对话框
        dialog = create_hidden_toplevel(self.edit_window)
        dialog.title("批量添加延迟")
        dialog.transient(self.edit_window)
        
        main_frame = ttk.Frame(dialog, padding="20")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 标题
        title_label = ttk.Label(main_frame, text="批量添加延迟", font=("Microsoft YaHei", 14, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 20))
        
        # 说明文字
        skip_consecutive_var = tk.BooleanVar(value=True)
        info_label = ttk.Label(main_frame, font=("Microsoft YaHei", 10))
        info_label.grid(row=1, column=0, columnspan=2, pady=(0, 10), sticky=(tk.W,))
        
        # 显示将要添加延迟的步骤列表
        list_frame = ttk.LabelFrame(main_frame, text="将要添加延迟的步骤", padding="10")
        list_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 15))
        
        # 创建列表框显示步骤
        steps_listbox = tk.Listbox(list_frame, height=8, font=("Consolas", 9))
        steps_listbox.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 添加滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=steps_listbox.yview)
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        steps_listbox.configure(yscrollcommand=scrollbar.set)
        
        def refresh_candidate_preview(*_args):
            targets = self._batch_delay_targets(
                candidate_steps,
                skip_consecutive_var.get(),
            )
            info_label.config(
                text=f"将在 {len(targets)} 个符合条件的步骤后面添加延迟："
            )
            steps_listbox.delete(0, tk.END)
            for _index, step_info in targets:
                step_text = (
                    f"步骤{step_info['step']}: {step_info['type']} - "
                    f"{step_info['description'][:30]}..."
                )
                steps_listbox.insert(tk.END, step_text)
        
        list_frame.grid_rowconfigure(0, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)
        
        # 延迟设置区域
        delay_frame = ttk.LabelFrame(main_frame, text="延迟设置", padding="10")
        delay_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 15))
        
        ttk.Label(delay_frame, text="延迟时间 (毫秒):", font=("Microsoft YaHei", 10)).grid(row=0, column=0, sticky=tk.W)
        delay_var = tk.StringVar(value="100")
        delay_spinbox = tk.Spinbox(delay_frame, from_=1, to=10000, width=10, textvariable=delay_var, font=("Consolas", 10))
        delay_spinbox.grid(row=0, column=1, padx=(10, 0))
        
        # 选项设置
        options_frame = ttk.LabelFrame(main_frame, text="添加选项", padding="10")
        options_frame.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 15))
        
        skip_checkbox = ttk.Checkbutton(options_frame, text="跳过连续的相同类型步骤", variable=skip_consecutive_var)
        skip_checkbox.grid(row=0, column=0, sticky=tk.W)
        skip_consecutive_var.trace_add('write', refresh_candidate_preview)
        refresh_candidate_preview()
        
        # 按钮区域
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=5, column=0, columnspan=2, pady=(10, 0))
        
        ttk.Button(
            button_frame,
            text="添加延迟",
            command=lambda: self._confirm_batch_delay_add(
                candidate_steps,
                delay_var,
                skip_consecutive_var,
                dialog,
            ),
        ).grid(row=0, column=0, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=dialog.destroy).grid(row=0, column=1)
        
        # 配置网格权重
        main_frame.grid_rowconfigure(2, weight=1)
        main_frame.grid_columnconfigure(0, weight=1)
        dialog.grid_rowconfigure(0, weight=1)
        dialog.grid_columnconfigure(0, weight=1)

        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 250
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 200
        show_window_when_ready(dialog, f"500x600+{x}+{y}")
        dialog.grab_set()
        delay_spinbox.focus_set()

    def _confirm_batch_delay_add(self, steps, delay_var, skip_var, dialog):
        try:
            delay_ms = int(delay_var.get())
            if delay_ms < 1:
                raise ValueError
            targets = self._batch_delay_targets(steps, skip_var.get())
            for index, _step_info in reversed(targets):
                self.step_model.insert(index + 1, [{
                    'step': 0,
                    'type': 'delay',
                    'params': {'delay_ms': delay_ms},
                    'description': f'延迟 {delay_ms} 毫秒',
                }])
            self.step_counter = len(self.execution_steps)
            self.refresh_execution_list()
            messagebox.showinfo("成功", f"已添加 {len(targets)} 个延迟步骤")
            dialog.destroy()
        except ValueError:
            messagebox.showerror("错误", "请输入有效的延迟时间")
        except Exception as exc:
            messagebox.showerror("错误", f"批量添加延迟失败: {exc}")

    def _batch_delay_candidates(self):
        candidates = []
        for index, step in enumerate(self.execution_steps):
            step_info = self.get_step_info(step)
            if step_info['type'] == 'delay':
                continue
            if index + 1 < len(self.execution_steps):
                next_info = self.get_step_info(self.execution_steps[index + 1])
                if next_info['type'] == 'delay':
                    continue
            candidates.append((index, step_info))
        return candidates

    @staticmethod
    def _batch_delay_targets(steps, skip_consecutive):
        targets = []
        for position, candidate in enumerate(steps):
            if skip_consecutive and position < len(steps) - 1:
                next_candidate = steps[position + 1]
                is_adjacent = candidate[0] + 1 == next_candidate[0]
                if is_adjacent and candidate[1]['type'] == next_candidate[1]['type']:
                    continue
            targets.append(candidate)
        return targets
    

    def clear_function_list(self):
        """清空功能列表"""
        if not self.execution_steps:
            messagebox.showinfo("提示", "执行列表已为空")
            return
        
        if messagebox.askyesno("确认", "确定要清空所有执行步骤吗？"):
            self.execution_steps.clear()
            self.step_counter = 0
            self.refresh_execution_list()
            self.update_status("已清空执行列表")
    
