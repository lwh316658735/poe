# -*- coding: utf-8 -*-
"""任务创建、编辑和保存表单。"""

import tkinter as tk
from copy import deepcopy
from tkinter import ttk, messagebox

from poe_tool.domain.models import DEFAULT_START_POSITION
from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


class TaskFormMixin:
    def open_task_create_window(self):
        """打开任务创建窗口"""
        # 创建美化的任务创建对话框
        dialog = create_hidden_toplevel(self.parent)
        size = "550x700"
        dialog.title("创建任务")
        dialog.transient(self.parent)
        dialog.resizable(False, False)
        
        # 主框架 - 美化设计
        main_frame = ttk.Frame(dialog, padding="25")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 配置网格权重
        main_frame.grid_columnconfigure(1, weight=1)
        
        # 标题 - 居中美化
        title_label = ttk.Label(main_frame, text="创建任务", font=("Microsoft YaHei", 14, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 25))
        
        # 基本设置框架
        basic_frame = ttk.LabelFrame(main_frame, text="基本设置", padding="15")
        basic_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 15))
        basic_frame.grid_columnconfigure(1, weight=1)
        
        # 任务名称
        ttk.Label(basic_frame, text="任务名称:", font=("Microsoft YaHei", 10)).grid(
            row=0, column=0, sticky=tk.W, padx=(0, 15), pady=(0, 10))
        task_name_var = tk.StringVar()
        task_name_entry = ttk.Entry(basic_frame, textvariable=task_name_var, width=25, font=("Arial", 10))
        task_name_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=(0, 10))
        task_name_entry.focus()
        
        # 任务描述
        ttk.Label(basic_frame, text="任务描述:", font=("Microsoft YaHei", 10)).grid(
            row=1, column=0, sticky=tk.NW, padx=(0, 15), pady=(0, 10))
        
        # 描述输入框容器
        desc_container = ttk.Frame(basic_frame)
        desc_container.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=(0, 10))
        desc_container.grid_columnconfigure(0, weight=1)
        desc_container.grid_rowconfigure(0, weight=1)
        
        # 多行文本输入框
        task_description_text = tk.Text(desc_container, height=3, width=40, 
                                       font=("Microsoft YaHei", 9), wrap=tk.WORD,
                                       relief='solid', borderwidth=1)
        task_description_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))
        
        # 滚动条
        desc_scrollbar = ttk.Scrollbar(desc_container, orient=tk.VERTICAL, 
                                      command=task_description_text.yview)
        desc_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        task_description_text.configure(yscrollcommand=desc_scrollbar.set)
        
        # 分辨率
        ttk.Label(basic_frame, text="分辨率:", font=("Microsoft YaHei", 10)).grid(
            row=2, column=0, sticky=tk.W, padx=(0, 15), pady=(0, 10))
        
        # 分辨率输入框和按钮的容器
        resolution_frame = ttk.Frame(basic_frame)
        resolution_frame.grid(row=2, column=1, sticky=(tk.W, tk.E), pady=(0, 10))
        resolution_frame.grid_columnconfigure(0, weight=1)
        
        # 获取当前分辨率作为默认值
        current_resolution = self.task_manager.window_manager.get_current_resolution_string()
        resolution_var = tk.StringVar(value=current_resolution)
        resolution_entry = ttk.Entry(resolution_frame, textvariable=resolution_var, width=20, font=("Arial", 10))
        resolution_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        
        # 获取当前分辨率按钮
        def get_current_resolution():
            current = self.task_manager.window_manager.get_current_resolution_string()
            resolution_var.set(current)
            
        ttk.Button(resolution_frame, text="获取当前", command=get_current_resolution, width=10).grid(row=0, column=1)

        # 任务类型
        is_subtask_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            basic_frame,
            text="设为子任务（只能通过“引用子任务”步骤执行）",
            variable=is_subtask_var,
        ).grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=(2, 0))
        
        # 执行设置框架
        exec_frame = ttk.LabelFrame(main_frame, text="⚙️ 执行设置", padding="15")
        exec_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 15))
        exec_frame.grid_columnconfigure(1, weight=1)
        
        # 循环次数
        ttk.Label(exec_frame, text="循环次数:", font=("Microsoft YaHei", 10)).grid(
            row=0, column=0, sticky=tk.W, padx=(0, 15), pady=(0, 8))
        loop_count_var = tk.StringVar(value="1")
        loop_count_spinbox = ttk.Spinbox(exec_frame, from_=1, to=9999, textvariable=loop_count_var, 
                                        width=20, font=("Arial", 10))
        loop_count_spinbox.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=(0, 8))
        
        # 间隔时间
        ttk.Label(exec_frame, text="间隔时间(毫秒):", font=("Microsoft YaHei", 10)).grid(
            row=1, column=0, sticky=tk.W, padx=(0, 15), pady=(0, 8))
        interval_var = tk.StringVar(value="1000")
        interval_spinbox = ttk.Spinbox(exec_frame, from_=1, to=60000, increment=1, 
                                      textvariable=interval_var, width=20, font=("Arial", 10))
        interval_spinbox.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=(0, 8))
        
        # 提示说明
        ttk.Label(exec_frame, text="💡 间隔时间为每次完整任务循环后的等待时间", 
                 font=("Microsoft YaHei", 8), foreground="#666666").grid(
                 row=2, column=0, columnspan=2, pady=(5, 0))
        

        # 使用说明框架
        info_frame = ttk.LabelFrame(main_frame, text="📖 使用说明", padding="15")
        info_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 20))
        info_frame.grid_columnconfigure(0, weight=1)
        
        # 说明文本 - 美化版本
        info_text = tk.Text(info_frame, height=5, wrap=tk.WORD, relief='flat', 
                           font=("Microsoft YaHei", 9), bg='#f8f9fa', fg='#495057')
        info_text.grid(row=0, column=0, sticky=(tk.W, tk.E))
        
        info_content = """✨ 创建任务后，双击任务列表中的任务可以编辑具体的执行步骤

🔧 可添加的执行步骤包括：
  • 延迟操作 - 控制执行节奏
  • 鼠标移动和点击 - 定位和交互
  • 键盘操作 - 按键控制
  • 循环控制 - 重复执行部分步骤
  • 洗练物品操作 - 检查物品词缀条件

🔗 子任务由创建选项决定，与任务名称无关"""
        
        info_text.insert(tk.END, info_content)
        info_text.config(state=tk.DISABLED)
        
        # 按钮框架 - 美化居中
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=5, column=0, columnspan=2, pady=(15, 0))
        
        def create_task():
            task_name = task_name_var.get().strip()
            if not task_name:
                messagebox.showerror("错误", "请输入任务名称")
                return
            
            # 检查名称是否重复
            for task in self.task_manager.reforge_tasks.values():
                if task.name == task_name:
                    messagebox.showerror("错误", "任务名称已存在")
                    return
            
            try:
                loop_count = int(loop_count_var.get())
                if loop_count < 1:
                    messagebox.showerror("错误", "循环次数必须大于0")
                    return
            except ValueError:
                messagebox.showerror("错误", "请输入有效的循环次数")
                return
            
            try:
                interval_ms = int(interval_var.get())
                if interval_ms <= 0:
                    messagebox.showerror("错误", "间隔时间必须大于0")
                    return
                # 将毫秒转换为秒
                interval = interval_ms / 1000.0
            except ValueError:
                messagebox.showerror("错误", "请输入有效的间隔时间")
                return
            

            
            # 获取分辨率
            resolution = resolution_var.get().strip()
            if not resolution:
                resolution = "未知"
            
            # 获取任务描述（从Text组件获取）
            task_description = task_description_text.get(1.0, tk.END).strip()
            
            # 创建任务
            task_id = self.task_manager.add_reforge_task(
                task_name,
                loop_count,
                interval,
                [],
                task_description,
                is_subtask=is_subtask_var.get(),
            )
            
            # 更新任务的分辨率
            if task_id in self.task_manager.reforge_tasks:
                self.task_manager.reforge_tasks[task_id].resolution = resolution
            self.update_status(f"任务 {task_name} 创建成功")
            
            # 刷新任务列表
            if self.refresh_callback:
                self.refresh_callback()
                
            dialog.destroy()
        
        # 美化按钮
        style = ttk.Style()
        style.configure('Accent.TButton', font=('Microsoft YaHei', 10))
        
        create_btn = ttk.Button(button_frame, text="🚀 创建任务", command=create_task, 
                               style='Accent.TButton', width=15)
        cancel_btn = ttk.Button(button_frame, text="❌ 取消", command=dialog.destroy, width=15)
        
        create_btn.pack(side=tk.LEFT, padx=(0, 15))
        cancel_btn.pack(side=tk.LEFT)
        
        # 绑定快捷键
        dialog.bind('<Return>', lambda e: create_task())
        dialog.bind('<Escape>', lambda e: dialog.destroy())

        x = (dialog.winfo_screenwidth() // 2) - (480 // 2)
        y = (dialog.winfo_screenheight() // 2) - 420
        show_window_when_ready(dialog, f"{size}+{x}+{y}")
        dialog.grab_set()
        task_name_entry.focus_set()
    
    def open_task_edit_window(self, task_id: str) -> None:
        """打开任务编辑窗口"""
        if task_id not in self.task_manager.reforge_tasks:
            messagebox.showerror("错误", "任务不存在")
            return
        
        # 检查是否已经打开了编辑窗口
        if self.edit_window:
            try:
                if self.edit_window.winfo_exists():
                    self.edit_window.lift()  # 将窗口置于前台
                    return
            except tk.TclError:
                # 窗口已被销毁，继续创建新窗口
                self.edit_window = None
        
        # 编辑步骤和背包设置时保持已保存任务独立，直到写入成功。
        self.current_edit_task = deepcopy(self.task_manager.reforge_tasks[task_id])
        
        # 创建新的编辑窗口
        self.edit_window = create_hidden_toplevel(self.parent)
        self.edit_window.title(f"编辑任务 - {self.current_edit_task.name}")
        size = "1280x1080"
        self.edit_window.transient(self.parent)
        
        # 旧任务未保存起始位置时也统一从背包第1格开始。
        self.selected_start_position = (
            getattr(self.current_edit_task, "start_position", None)
            or DEFAULT_START_POSITION
        )
        
        # 创建编辑窗口内容
        self.create_edit_window_content()

        x = (self.edit_window.winfo_screenwidth() // 2) - (1280 // 2)
        y = (self.edit_window.winfo_screenheight() // 2) - (1080 // 2)
        show_window_when_ready(self.edit_window, f"{size}+{x}+{y}")
        self.edit_window.grab_set()
    
