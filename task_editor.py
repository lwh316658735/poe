# -*- coding: utf-8 -*-
"""
任务编辑器模块
负责任务的创建和编辑界面
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, List, Optional, Union
from data_structures import (
    ExecutionStep, ReforgeTask, StepType, ClickType,
    create_execution_step, DEFAULT_CLICK_TYPES,
    KEYBOARD_ACTION_MAPPING, KEYBOARD_ACTION_REVERSE_MAPPING
)


class TaskEditor:
    """任务编辑器类，负责任务的创建和编辑界面"""
    
    def __init__(self, parent, task_manager, update_status_callback, refresh_callback=None):
        self.parent = parent
        self.task_manager = task_manager
        self.update_status = update_status_callback
        self.refresh_callback = refresh_callback
        
        # 编辑相关变量
        self.edit_window: Optional[tk.Toplevel] = None
        self.current_edit_task: Optional[Union[ReforgeTask, dict]] = None
        self.execution_steps: List[Union[ExecutionStep, dict]] = []
        self.step_counter: int = 0
        
        # 剪贴板变量
        self.clipboard_step = None
        
        # 循环折叠状态管理 {loop_start_index: collapsed}
        self.loop_collapsed_states = {}
    
    def get_step_info(self, step):
        """获取步骤信息"""
        if hasattr(step, 'step'):
            # ExecutionStep 对象
            return {
                'step': step.step,
                'type': step.type,
                'params': step.params,
                'description': step.description
            }
        else:
            # 字典格式
            return {
                'step': step.get('step', 0),
                'type': step.get('type', ''),
                'params': step.get('params', {}),
                'description': step.get('description', '')
            }
    
    def update_step_info(self, step, step_num=None, step_type=None, params=None, description=None):
        """更新步骤信息"""
        if hasattr(step, 'step'):
            # ExecutionStep 对象
            if step_num is not None:
                step.step = step_num
            if step_type is not None:
                step.type = step_type
            if params is not None:
                step.params = params
            if description is not None:
                step.description = description
        else:
            # 字典格式
            if step_num is not None:
                step['step'] = step_num
            if step_type is not None:
                step['type'] = step_type
            if params is not None:
                step['params'] = params
            if description is not None:
                step['description'] = description
        
    def open_task_create_window(self):
        """打开任务创建窗口"""
        # 创建美化的任务创建对话框
        dialog = tk.Toplevel(self.parent)
        size = "550x700"
        dialog.title("创建任务")
        dialog.geometry(size)
        dialog.transient(self.parent)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (480 // 2)
        y = (dialog.winfo_screenheight() // 2) - (420)
        dialog.geometry(f"{size}+{x}+{y}")
        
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
  • 洗练物品操作 - 检查物品词缀条件"""
        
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
            task_id = self.task_manager.add_reforge_task(task_name, loop_count, interval, [], task_description)
            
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
    
    def open_task_edit_window(self, task_id):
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
                pass
        
        self.current_edit_task = self.task_manager.reforge_tasks[task_id]
        
        # 创建新的编辑窗口
        self.edit_window = tk.Toplevel(self.parent)
        self.edit_window.title(f"编辑任务 - {self.current_edit_task.name}")
        size = "1280x1080"
        self.edit_window.geometry(size)
        self.edit_window.transient(self.parent)
        self.edit_window.grab_set()
        
        # 居中显示窗口
        self.edit_window.update_idletasks()
        x = (self.edit_window.winfo_screenwidth() // 2) - (1280 // 2)
        y = (self.edit_window.winfo_screenheight() // 2) - (1080 // 2)
        self.edit_window.geometry(f"{size}+{x}+{y}")
        
        # 初始化背包起始位置选择
        self.selected_start_position = None  # 选中的起始位置 (row, col)
        
        # 如果任务已有起始位置，加载它
        if hasattr(self.current_edit_task, 'start_position') and self.current_edit_task.start_position:
            self.selected_start_position = self.current_edit_task.start_position
        
        # 创建编辑窗口内容
        self.create_edit_window_content()
    
    def create_edit_window_content(self):
        """创建编辑窗口内容"""
        # 主框架
        main_frame = ttk.Frame(self.edit_window, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置网格权重
        self.edit_window.columnconfigure(0, weight=1)
        self.edit_window.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=0)  # 左侧固定宽度
        main_frame.columnconfigure(1, weight=1)  # 右侧可扩展
        main_frame.rowconfigure(0, weight=0)     # 顶部任务信息固定高度
        main_frame.rowconfigure(1, weight=1)     # 底部执行列表可扩展
        
        # 左侧功能选择区域
        function_frame = ttk.LabelFrame(main_frame, text="🛠️ 功能选择", padding="10")
        function_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 10), rowspan=2)
        function_frame.configure(width=200)  # 设置固定宽度
        
        # 功能按钮
        ttk.Button(function_frame, text="延迟", command=lambda: self.add_function("delay")).grid(row=0, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="鼠标移动", command=lambda: self.add_function("mouse_move")).grid(row=1, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="鼠标点击", command=lambda: self.add_function("click")).grid(row=2, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="键盘操作", command=lambda: self.add_function("keyboard")).grid(row=3, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="循环块", command=lambda: self.add_function("loop")).grid(row=4, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="洗练物品", command=lambda: self.add_function("reforge_item")).grid(row=5, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="放置物品", command=lambda: self.add_function("place_item")).grid(row=6, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="引用子任务", command=lambda: self.add_function("reference_task")).grid(row=7, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="物品检测", command=lambda: self.add_function("item_detection")).grid(row=8, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="移动单元格", command=lambda: self.add_function("move_cell")).grid(row=9, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="移动到背包索引位置", command=lambda: self.add_function("move_to_bag_index")).grid(row=10, column=0, pady=2, sticky=(tk.W, tk.E))
        
        function_frame.columnconfigure(0, weight=1)
        
        # 右侧区域重新布局 - 分为上中下三部分
        right_frame = ttk.Frame(main_frame)
        right_frame.grid(row=0, column=1, rowspan=2, sticky=(tk.W, tk.E, tk.N, tk.S))
        right_frame.columnconfigure(0, weight=1)
        right_frame.columnconfigure(1, weight=1)
        right_frame.rowconfigure(0, weight=0)  # 顶部配置区域
        right_frame.rowconfigure(1, weight=1)  # 中部执行列表
        right_frame.rowconfigure(2, weight=0)  # 底部统计和工具区域
        
        # 顶部配置区域
        config_container = ttk.Frame(right_frame)
        config_container.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        config_container.columnconfigure(0, weight=1)
        config_container.columnconfigure(1, weight=1)
        
        # 左半部分：基本信息
        info_frame = ttk.LabelFrame(config_container, text="📋 基本信息", padding="10")
        info_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        
        # 任务名称
        ttk.Label(info_frame, text="任务名称:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.edit_task_name_var = tk.StringVar(value=self.current_edit_task.name)
        ttk.Entry(info_frame, textvariable=self.edit_task_name_var, width=20).grid(row=0, column=1, padx=(0, 20))
        
        # 循环次数
        ttk.Label(info_frame, text="循环次数:").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
        self.edit_loop_count_var = tk.StringVar(value=str(self.current_edit_task.loop_count))
        ttk.Spinbox(info_frame, from_=1, to=9999, textvariable=self.edit_loop_count_var, width=10).grid(row=0, column=3, padx=(0, 20))
        
        # 间隔时间
        ttk.Label(info_frame, text="间隔时间(毫秒):").grid(row=0, column=4, sticky=tk.W, padx=(0, 5))
        # 将秒转换为毫秒显示
        interval_ms = int(self.current_edit_task.interval * 1000)
        self.edit_interval_var = tk.StringVar(value=str(interval_ms))
        ttk.Spinbox(info_frame, from_=1, to=60000, increment=1, textvariable=self.edit_interval_var, width=10).grid(row=0, column=5)
        
        # 任务描述区域（独立的LabelFrame）
        description_frame = ttk.LabelFrame(info_frame, text="📝 任务描述", padding="10")
        description_frame.grid(row=1, column=0, columnspan=6, sticky=(tk.W, tk.E), pady=(10, 0))
        description_frame.grid_columnconfigure(0, weight=1)
        description_frame.grid_rowconfigure(0, weight=1)
        
        # 多行文本输入框
        self.edit_task_description_text = tk.Text(description_frame, height=3, width=60, 
                                                 font=("Microsoft YaHei", 9), wrap=tk.WORD,
                                                 relief='solid', borderwidth=1)
        self.edit_task_description_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), 
                                            padx=(0, 5), pady=(0, 5))
        
        # 滚动条
        desc_scrollbar = ttk.Scrollbar(description_frame, orient=tk.VERTICAL, 
                                      command=self.edit_task_description_text.yview)
        desc_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S), pady=(0, 5))
        self.edit_task_description_text.configure(yscrollcommand=desc_scrollbar.set)
        
        # 设置初始内容
        current_description = getattr(self.current_edit_task, 'description', '')
        if current_description:
            self.edit_task_description_text.insert(1.0, current_description)
        
        # 描述说明
        desc_info = ttk.Label(description_frame, 
                             text="💡 可输入多行描述，用于记录任务的用途、注意事项等信息", 
                             font=("Microsoft YaHei", 8), foreground="#666666")
        desc_info.grid(row=1, column=0, columnspan=2, pady=(5, 0), sticky=tk.W)
        
        # 分辨率配置区域（独立的LabelFrame）
        resolution_frame = ttk.LabelFrame(info_frame, text="📐 分辨率设置", padding="10")
        resolution_frame.grid(row=2, column=0, columnspan=6, sticky=(tk.W, tk.E), pady=(15, 0))
        resolution_frame.grid_columnconfigure(1, weight=1)
        
        # 分辨率标签和输入框
        ttk.Label(resolution_frame, text="任务分辨率:", font=("Microsoft YaHei", 9)).grid(
            row=0, column=0, sticky=tk.W, padx=(0, 10), pady=(0, 5))
        
        current_resolution = getattr(self.current_edit_task, 'resolution', None) or '未知'
        self.edit_resolution_var = tk.StringVar(value=current_resolution)
        
        # 分辨率输入框和按钮的容器
        resolution_input_frame = ttk.Frame(resolution_frame)
        resolution_input_frame.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=(0, 5))
        resolution_input_frame.grid_columnconfigure(0, weight=1)
        
        resolution_entry = ttk.Entry(resolution_input_frame, textvariable=self.edit_resolution_var, 
                                    width=15, font=("Arial", 9))
        resolution_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 10))
        
        # 获取当前分辨率按钮
        def get_current_resolution():
            current = self.task_manager.window_manager.get_current_resolution_string()
            self.edit_resolution_var.set(current)
            self.update_status(f"已获取当前分辨率: {current}")
            
        get_resolution_btn = ttk.Button(resolution_input_frame, text="获取当前分辨率", 
                                       command=get_current_resolution, width=15)
        get_resolution_btn.grid(row=0, column=1)
        
        # 分辨率说明
        resolution_info = ttk.Label(resolution_frame, 
                                   text="💡 分辨率不匹配时无法启动任务，请确保与游戏窗口分辨率一致", 
                                   font=("Microsoft YaHei", 8), foreground="#666666")
        resolution_info.grid(row=1, column=0, columnspan=2, pady=(8, 0), sticky=tk.W)
        
        # 背包配置区域（独立的LabelFrame）
        inventory_frame = ttk.LabelFrame(info_frame, text="🎒 背包配置", padding="10")
        inventory_frame.grid(row=3, column=0, columnspan=6, sticky=(tk.W, tk.E), pady=(10, 0))
        inventory_frame.grid_columnconfigure(1, weight=1)
        inventory_frame.grid_columnconfigure(3, weight=1)
        inventory_frame.grid_columnconfigure(5, weight=1)
        
        # 获取背包配置数据
        inventory_config = getattr(self.current_edit_task, 'inventory_config', None)
        if inventory_config:
            # 确保所有值都在合理范围内，如果不合理则使用默认值
            cell_size = inventory_config.cell_size if (20 <= inventory_config.cell_size <= 100) else 30
            width = inventory_config.width if (1 <= inventory_config.width <= 20) else 12
            height = inventory_config.height if (1 <= inventory_config.height <= 20) else 5
            first_slot_x = getattr(inventory_config, 'first_slot_x', -1)
            first_slot_y = getattr(inventory_config, 'first_slot_y', -1)
        else:
            cell_size, width, height = 30, 12, 5
            first_slot_x, first_slot_y = -1, -1
        
        # 每格大小
        ttk.Label(inventory_frame, text="每格大小(像素):", font=("Microsoft YaHei", 9)).grid(
            row=0, column=0, sticky=tk.W, padx=(0, 10), pady=(0, 5))
        self.edit_cell_size_var = tk.StringVar(value=str(cell_size))
        self.edit_cell_size_var.trace_add('write', lambda *args: (self.update_bag_preview(), self.update_start_position_label()))
        cell_size_spinbox = ttk.Spinbox(inventory_frame, from_=20, to=100, increment=5, 
                                       textvariable=self.edit_cell_size_var, width=10, 
                                       font=("Arial", 9))
        cell_size_spinbox.grid(row=0, column=1, sticky=tk.W, padx=(0, 20), pady=(0, 5))
        
        # 横向格子数
        ttk.Label(inventory_frame, text="横向格子数:", font=("Microsoft YaHei", 9)).grid(
            row=0, column=2, sticky=tk.W, padx=(0, 10), pady=(0, 5))
        self.edit_bag_width_var = tk.StringVar(value=str(width))
        self.edit_bag_width_var.trace_add('write', lambda *args: (self.update_bag_preview(), self.update_start_position_label()))
        width_spinbox = ttk.Spinbox(inventory_frame, from_=1, to=20, increment=1, 
                                   textvariable=self.edit_bag_width_var, width=10, 
                                   font=("Arial", 9))
        width_spinbox.grid(row=0, column=3, sticky=tk.W, padx=(0, 20), pady=(0, 5))
        
        # 竖向格子数
        ttk.Label(inventory_frame, text="竖向格子数:", font=("Microsoft YaHei", 9)).grid(
            row=0, column=4, sticky=tk.W, padx=(0, 10), pady=(0, 5))
        self.edit_bag_height_var = tk.StringVar(value=str(height))
        self.edit_bag_height_var.trace_add('write', lambda *args: (self.update_bag_preview(), self.update_start_position_label()))
        height_spinbox = ttk.Spinbox(inventory_frame, from_=1, to=20, increment=1, 
                                    textvariable=self.edit_bag_height_var, width=10, 
                                    font=("Arial", 9))
        height_spinbox.grid(row=0, column=5, sticky=tk.W, pady=(0, 5))
        
        # 背包第一格位置设置（美化版）
        coord_frame = ttk.LabelFrame(inventory_frame, text="📍 背包第一格坐标", padding="8")
        coord_frame.grid(row=1, column=0, columnspan=6, sticky=(tk.W, tk.E), pady=(8, 0))
        coord_frame.grid_columnconfigure(1, weight=1)
        coord_frame.grid_columnconfigure(3, weight=1)
        coord_frame.grid_columnconfigure(5, weight=1)
        
        # X坐标设置
        ttk.Label(coord_frame, text="X坐标:", font=("Microsoft YaHei", 9, "bold")).grid(
            row=0, column=0, sticky=tk.W, padx=(0, 8), pady=(0, 5))
        self.edit_first_slot_x_var = tk.StringVar(value=str(first_slot_x))
        first_slot_x_entry = ttk.Entry(coord_frame, textvariable=self.edit_first_slot_x_var, 
                                      width=12, font=("Arial", 10), justify='center')
        first_slot_x_entry.grid(row=0, column=1, sticky=tk.W, padx=(0, 15), pady=(0, 5))
        
        # Y坐标设置
        ttk.Label(coord_frame, text="Y坐标:", font=("Microsoft YaHei", 9, "bold")).grid(
            row=0, column=2, sticky=tk.W, padx=(0, 8), pady=(0, 5))
        self.edit_first_slot_y_var = tk.StringVar(value=str(first_slot_y))
        first_slot_y_entry = ttk.Entry(coord_frame, textvariable=self.edit_first_slot_y_var, 
                                      width=12, font=("Arial", 10), justify='center')
        first_slot_y_entry.grid(row=0, column=3, sticky=tk.W, padx=(0, 15), pady=(0, 5))
        
        # 当前鼠标坐标显示
        ttk.Label(coord_frame, text="当前鼠标:", font=("Microsoft YaHei", 9, "bold")).grid(
            row=0, column=4, sticky=tk.W, padx=(0, 8), pady=(0, 5))
        self.current_mouse_coord_var = tk.StringVar(value="(0, 0)")
        current_coord_label = ttk.Label(coord_frame, textvariable=self.current_mouse_coord_var, 
                                       font=("Arial", 10, "bold"), foreground="#2E86AB")
        current_coord_label.grid(row=0, column=5, sticky=tk.W, pady=(0, 5))
        
        # 快捷键提示
        hotkey_tip_frame = ttk.Frame(coord_frame)
        hotkey_tip_frame.grid(row=1, column=0, columnspan=6, sticky=(tk.W, tk.E), pady=(8, 0))
        
        # 获取当前设置的采集快捷键
        collect_hotkey = self.get_collect_hotkey_display()
        
        ttk.Label(hotkey_tip_frame, text="💡 快捷键提示:", font=("Microsoft YaHei", 9, "bold"), 
                 foreground="#FF6B35").grid(row=0, column=0, sticky=tk.W, padx=(0, 8))
        
        if collect_hotkey:
            tip_text = f"按 {collect_hotkey} 快速设置当前鼠标位置为背包第一格坐标"
        else:
            tip_text = "请先在设置页面配置采集快捷键，然后可快速设置坐标"
        
        ttk.Label(hotkey_tip_frame, text=tip_text, font=("Microsoft YaHei", 9), 
                 foreground="#2E86AB").grid(row=0, column=1, sticky=tk.W)
        
        # 启动鼠标坐标更新
        self.start_mouse_coordinate_update()
        

        
        # 背包配置说明
        config_info = ttk.Label(inventory_frame, 
                               text="💡 背包配置影响背包位置步骤的计算，第一格坐标为背包左上角格子的POE坐标", 
                               font=("Microsoft YaHei", 8), foreground="#666666")
        config_info.grid(row=2, column=0, columnspan=6, pady=(8, 0), sticky=tk.W)
        
        # 右半部分：快捷工具和预览
        tools_frame = ttk.LabelFrame(config_container, text="🔧 快捷工具", padding="10")
        tools_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(5, 0))
        tools_frame.columnconfigure(0, weight=1)
        tools_frame.columnconfigure(1, weight=1)
        

        
        # 背包预览区域
        preview_frame = ttk.LabelFrame(tools_frame, text="🎒 背包预览", padding="8")
        preview_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        preview_frame.columnconfigure(0, weight=1)
        
        # 背包预览画布
        self.bag_preview_canvas = tk.Canvas(preview_frame, width=240, height=100, 
                                           bg='white', relief='solid', borderwidth=1)
        self.bag_preview_canvas.grid(row=0, column=0, pady=(0, 5))
        
        # 预览说明
        preview_info = ttk.Label(preview_frame, 
                               text="💡 点击格子设置背包操作起始位置，选中的格子会高亮显示", 
                               font=("Microsoft YaHei", 8), foreground="#666666")
        preview_info.grid(row=1, column=0, sticky=tk.W)
        
        # 当前选中位置显示和重置按钮
        position_control_frame = ttk.Frame(preview_frame)
        position_control_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(5, 0))
        position_control_frame.columnconfigure(0, weight=1)
        
        self.start_position_label = ttk.Label(position_control_frame, 
                                            text="当前起始位置: 未设置", 
                                            font=("Microsoft YaHei", 9, "bold"), 
                                            foreground="#2E7D32")
        self.start_position_label.grid(row=0, column=0, sticky=tk.W)
        
        # 重置起始位置按钮
        reset_btn = ttk.Button(position_control_frame, text="重置", 
                              command=self.reset_start_position, width=8)
        reset_btn.grid(row=0, column=1, sticky=tk.E, padx=(10, 0))
        
        # 绑定画布点击事件
        self.bag_preview_canvas.bind('<Button-1>', self.on_bag_preview_click)
        
        # 任务统计区域
        stats_frame = ttk.LabelFrame(tools_frame, text="📊 任务统计", padding="8")
        stats_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))
        stats_frame.columnconfigure(0, weight=1)
        stats_frame.columnconfigure(1, weight=1)
        
        # 统计标签
        self.stats_steps_label = ttk.Label(stats_frame, text="总步骤: 0", font=("Microsoft YaHei", 9))
        self.stats_steps_label.grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        
        self.stats_delays_label = ttk.Label(stats_frame, text="延迟步骤: 0", font=("Microsoft YaHei", 9))
        self.stats_delays_label.grid(row=0, column=1, sticky=tk.W)
        
        self.stats_clicks_label = ttk.Label(stats_frame, text="点击步骤: 0", font=("Microsoft YaHei", 9))
        self.stats_clicks_label.grid(row=1, column=0, sticky=tk.W, padx=(0, 10))
        
        self.stats_loops_label = ttk.Label(stats_frame, text="循环步骤: 0", font=("Microsoft YaHei", 9))
        self.stats_loops_label.grid(row=1, column=1, sticky=tk.W)
        
        # 中部：执行列表
        exec_frame = ttk.LabelFrame(right_frame, text="📋 执行列表", padding="10")
        exec_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        exec_frame.columnconfigure(0, weight=1)
        exec_frame.rowconfigure(0, weight=1)
        
        # 创建Treeview显示执行列表
        exec_columns = ('激活', '步骤', '功能', '参数', '描述')
        self.exec_tree = ttk.Treeview(exec_frame, columns=exec_columns, show='headings', height=15)
        
        # 设置列标题和宽度
        self.exec_tree.heading('激活', text='激活')
        self.exec_tree.heading('步骤', text='步骤')
        self.exec_tree.heading('功能', text='功能')
        self.exec_tree.heading('参数', text='参数')
        self.exec_tree.heading('描述', text='描述')
        
        self.exec_tree.column('激活', width=50, minwidth=50, anchor='center')
        self.exec_tree.column('步骤', width=60, minwidth=60, anchor='center')
        self.exec_tree.column('功能', width=120, minwidth=100, anchor='center')
        self.exec_tree.column('参数', width=180, minwidth=150, anchor='center')
        self.exec_tree.column('描述', width=280, minwidth=200, anchor='center')
        
        self.exec_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置灰色样式标签
        self.exec_tree.tag_configure('disabled', foreground='gray')
        
        # 绑定双击编辑事件
        self.exec_tree.bind('<Double-1>', self.edit_execution_step)
        
        # 绑定右键菜单事件
        self.exec_tree.bind('<Button-3>', self.show_context_menu)
        
        # 绑定键盘快捷键
        self.exec_tree.bind('<Control-c>', self.on_copy_shortcut)
        self.exec_tree.bind('<Control-v>', self.on_paste_shortcut)
        
        # 绑定拖动排序事件
        self.setup_drag_and_drop()
        
        # 滚动条
        exec_scrollbar = ttk.Scrollbar(exec_frame, orient=tk.VERTICAL, command=self.exec_tree.yview)
        exec_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.exec_tree.configure(yscrollcommand=exec_scrollbar.set)
        
        # 底部：操作工具区域
        bottom_tools_frame = ttk.LabelFrame(right_frame, text="🛠️ 批量操作", padding="10")
        bottom_tools_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        bottom_tools_frame.columnconfigure(0, weight=1)
        bottom_tools_frame.columnconfigure(1, weight=1)
        
        # 左侧批量操作按钮
        batch_frame = ttk.Frame(bottom_tools_frame)
        batch_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 10))
        
        ttk.Button(batch_frame, text="清空列表", command=self.clear_function_list, width=12).grid(row=0, column=0, padx=2)
        ttk.Button(batch_frame, text="批量修改延迟", command=self.batch_edit_delays, width=12).grid(row=0, column=1, padx=2)
        ttk.Button(batch_frame, text="批量添加延迟", command=self.batch_add_delays, width=12).grid(row=0, column=2, padx=2)
        
        # 右侧保存和关闭按钮
        action_frame = ttk.Frame(bottom_tools_frame)
        action_frame.grid(row=0, column=1, sticky=(tk.E))
        
        ttk.Button(action_frame, text="💾 保存任务", command=self.save_current_task, width=12).grid(row=0, column=0, padx=5)
        ttk.Button(action_frame, text="❌ 关闭", command=self.edit_window.destroy, width=12).grid(row=0, column=1, padx=5)
        
        # 最底部按钮区域（保持原有的全局按钮）
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, columnspan=2, pady=(10, 0))
        
        # 初始化执行步骤列表
        self.execution_steps = self.current_edit_task.execution_steps.copy() if self.current_edit_task.execution_steps else []
        self.step_counter = len(self.execution_steps)
        
        # 加载现有的执行步骤
        self.refresh_execution_list()
        
        # 初始化背包预览
        self.update_bag_preview()
        
        # 更新起始位置标签显示
        self.update_start_position_label()
        
        # 更新统计信息
        self.update_task_statistics()
    
    def add_function(self, function_type):
        """添加功能到执行列表"""
        self.step_counter += 1
        
        if function_type == "delay":
            # 延迟功能 - 使用对话框设置
            dialog_result = self.create_delay_dialog()
            if dialog_result is None:
                self.step_counter -= 1
                return
            step = dialog_result
            
        elif function_type == "mouse_move":
            # 鼠标移动功能
            dialog = self.create_mouse_move_dialog()
            if dialog is None:
                self.step_counter -= 1
                return
            step = dialog
            
        elif function_type == "click":
            # 鼠标点击 - 使用对话框选择点击类型
            dialog = self.create_click_dialog()
            if dialog is None:
                self.step_counter -= 1
                return
            step = dialog
            
        elif function_type == "keyboard":
            # 键盘操作
            dialog = self.create_keyboard_dialog()
            if dialog is None:
                self.step_counter -= 1
                return
            step = dialog
            
        elif function_type == "loop":
            # 循环块 - 使用新的合并对话框
            dialog = self.create_loop_dialog()
            if dialog is None:
                self.step_counter -= 1
                return
            
            # 添加开始循环步骤
            loop_start_step = dialog['loop_start']
            loop_start_step['step'] = self.step_counter
            self.execution_steps.append(loop_start_step)
            self.step_counter += 1
            
            # 添加结束循环步骤
            loop_end_step = dialog['loop_end']
            loop_end_step['step'] = self.step_counter
            self.execution_steps.append(loop_end_step)
            
            # 刷新列表并显示状态
            self.refresh_execution_list()
            self.update_status(f"已添加循环块: {loop_start_step['description']}")
            return
            
        elif function_type == "loop_start":
            # 开始循环
            dialog = self.create_loop_start_dialog()
            if dialog is None:
                self.step_counter -= 1
                return
            step = dialog
            
        elif function_type == "loop_end":
            # 停止循环
            step = {
                'step': self.step_counter,
                'type': 'loop_end',
                'params': {},
                'description': '停止循环'
            }
            
        elif function_type == "reforge_item":
            # 洗物品
            dialog = self.create_reforge_dialog()
            if dialog is None:
                self.step_counter -= 1
                return
            step = dialog
            
        elif function_type == "place_item":
            # 放置物品
            step = {
                'step': self.step_counter,
                'type': 'place_item',
                'params': {},
                'description': '放置物品'
            }
            

            
        elif function_type == "item_detection":
            # 物品检测
            dialog = self.create_item_detection_dialog()
            if dialog is None:
                self.step_counter -= 1
                return
            step = dialog
            
        elif function_type == "move_cell":
            # 移动单元格
            dialog = self.create_move_cell_dialog()
            if dialog is None:
                self.step_counter -= 1
                return
            step = dialog
            
        elif function_type == "move_to_bag_index":
            # 移动到背包索引位置 - 不需要参数的简单步骤
            step = create_execution_step(
                step_num=self.step_counter,
                step_type='move_to_bag_index',
                params={},
                description='移动到背包索引位置'
            )
            
        elif function_type == "reference_task":
            # 引用子任务
            dialog = self.create_reference_task_dialog()
            if dialog is None:
                self.step_counter -= 1
                return
            step = dialog
            
        else:
            self.step_counter -= 1
            return
        
        self.execution_steps.append(step)
        self.refresh_execution_list()
        step_info = self.get_step_info(step)
        self.update_status(f"已添加功能: {step_info['description']}")
    
    def create_mouse_move_dialog(self, current_params=None):
        """创建统一的鼠标移动对话框"""
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("🖱️ 鼠标移动设置")
        dialog.geometry("520x400")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 260
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 200
        dialog.geometry(f"520x400+{x}+{y}")
        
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
        
        dialog.wait_window()
        return result[0]
    
    def create_click_dialog(self, current_params=None):
        """创建统一的鼠标点击对话框，支持添加和编辑"""
        is_edit_mode = current_params is not None
        title = "编辑鼠标点击" if is_edit_mode else "鼠标点击设置"
        
        dialog = tk.Toplevel(self.edit_window)
        dialog.title(title)
        dialog.geometry("350x320")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 175
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 160
        dialog.geometry(f"350x320+{x}+{y}")
        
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
        
        # 设置焦点
        click_type_combo.focus()
        
        dialog.wait_window()
        return result[0]
    
    def create_keyboard_dialog(self, current_params=None):
        """创建统一的键盘操作对话框，支持添加和编辑"""
        is_edit_mode = current_params is not None
        title = "编辑键盘操作" if is_edit_mode else "键盘操作设置"
        
        dialog = tk.Toplevel(self.edit_window)
        dialog.title(title)
        dialog.geometry("400x320")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 200
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 160
        dialog.geometry(f"400x320+{x}+{y}")
        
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
            
            action_desc_map = {"press": "按键", "keydown": "按下", "keyup": "松开"}
            
            if is_edit_mode:
                result[0] = {
                    'params': {'action': action, 'key': key},
                    'description': f'{action_desc_map[action]} {key.upper()}'
                }
            else:
                result[0] = {
                    'step': self.step_counter,
                    'type': 'keyboard',
                    'params': {'action': action, 'key': key},
                    'description': f'{action_desc_map[action]} {key.upper()}'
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
        
        dialog.wait_window()
        return result[0]
    
    def create_loop_start_dialog(self, current_params=None):
        """创建统一的循环开始对话框，支持添加和编辑"""
        is_edit_mode = current_params is not None
        title = "编辑循环设置" if is_edit_mode else "循环设置"
        
        dialog = tk.Toplevel(self.edit_window)
        dialog.title(title)
        dialog.geometry("380x280")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 190
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 140
        dialog.geometry(f"380x280+{x}+{y}")
        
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
        
        # 设置焦点到第一个输入框
        loop_count_spinbox.focus()
        loop_count_spinbox.select_range(0, tk.END)
        
        dialog.wait_window()
        return result[0]
    
    def create_loop_dialog(self, current_loop_start_params=None, current_loop_end_params=None):
        """创建合并的循环编辑对话框，支持添加和编辑循环块"""
        is_edit_mode = current_loop_start_params is not None
        title = "编辑循环块" if is_edit_mode else "添加循环块"
        
        dialog = tk.Toplevel(self.edit_window)
        dialog.title(title)
        dialog.geometry("450x600")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 225
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 300
        dialog.geometry(f"450x600+{x}+{y}")
        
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
            except:
                pass
        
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
        
        # 设置焦点
        loop_count_spinbox.focus()
        loop_count_spinbox.select_range(0, tk.END)
        
        dialog.wait_window()
        return result[0]
    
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
    
    def create_multi_condition_dialog(self, current_params=None):
        """创建多条件组洗物品对话框"""
        is_edit_mode = current_params is not None
        title = "编辑洗物品设置" if is_edit_mode else "洗物品设置"
        
        dialog = tk.Toplevel(self.edit_window)
        dialog.title(title)
        size = "800x830"
        dialog.geometry(size)
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(True, True)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 400
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 415
        dialog.geometry(f"{size}+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_rowconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(main_frame, text="洗物品设置", font=("Microsoft YaHei", 12, "bold"))
        title_label.grid(row=0, column=0, pady=(0, 10))
        
        # 创建Notebook（标签页）
        notebook = ttk.Notebook(main_frame)
        notebook.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        # 存储条件组数据
        condition_groups = []
        
        # 初始化条件组数据
        if is_edit_mode and isinstance(current_params.get('include_affixes'), dict) and 'condition_groups' in current_params['include_affixes']:
            # 新格式：MultiConditionParams
            existing_groups = current_params['include_affixes']['condition_groups']
            for group in existing_groups:
                condition_groups.append({
                    'name': group.get('name', f'条件组{len(condition_groups)+1}'),
                    'and_affixes': group.get('and_affixes', []),
                    'or_affixes': group.get('or_affixes', []),
                    'or_min_count': group.get('or_min_count', 1),
                    'exclude_affixes': group.get('exclude_affixes', []),
                    'exclude_logic': group.get('exclude_logic', 'or'),
                    'total_affix_count': group.get('total_affix_count', 0)
                })
        else:
            # 默认创建一个条件组
            condition_groups.append({
                'name': '条件组1',
                'and_affixes': [],
                'or_affixes': [],
                'or_min_count': 1,
                'exclude_affixes': [],
                'exclude_logic': 'or',
                'total_affix_count': 0
            })
        
        # 创建条件组标签页
        tab_widgets = []
        
        def create_condition_tab(group_data, group_index):
            """创建单个条件组标签页"""
            tab_frame = ttk.Frame(notebook)
            notebook.add(tab_frame, text=group_data['name'])
            
            # 配置tab_frame的网格权重
            tab_frame.grid_columnconfigure(0, weight=1)
            tab_frame.grid_rowconfigure(0, weight=1)
            
            # 滚动框架
            canvas = tk.Canvas(tab_frame, highlightthickness=0)
            scrollbar = ttk.Scrollbar(tab_frame, orient="vertical", command=canvas.yview)
            scrollable_frame = ttk.Frame(canvas)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            # 响应式宽度调整
            def configure_scroll_region(event):
                canvas.configure(scrollregion=canvas.bbox("all"))
                # 调整内容框架宽度以匹配画布宽度
                canvas_width = event.width
                canvas.itemconfig(canvas_window, width=canvas_width)
            
            canvas.bind('<Configure>', configure_scroll_region)
            
            # 鼠标滚轮支持
            def on_mousewheel(event):
                canvas.yview_scroll(int(-1*(event.delta/120)), "units")
            
            canvas.bind("<MouseWheel>", on_mousewheel)
            
            # 使用grid布局而非pack
            canvas.grid(row=0, column=0, sticky="nsew")
            scrollbar.grid(row=0, column=1, sticky="ns")
            
            # 主内容框架
            content_frame = ttk.Frame(scrollable_frame, padding="10")
            content_frame.pack(fill=tk.BOTH, expand=True)
            content_frame.grid_columnconfigure(0, weight=1)
            
            # 条件组名称设置
            name_frame = ttk.LabelFrame(content_frame, text="条件组名称", padding="10")
            name_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
            
            name_var = tk.StringVar(value=group_data['name'])
            name_entry = ttk.Entry(name_frame, textvariable=name_var, width=30)
            name_entry.pack()
            
            # 包含词缀框架
            include_frame = ttk.LabelFrame(content_frame, text="包含词缀设置", padding="10")
            include_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
            include_frame.grid_columnconfigure(0, weight=1)
            include_frame.grid_columnconfigure(1, weight=1)
            include_frame.grid_rowconfigure(1, weight=1)
            
            # AND词缀
            and_label = ttk.Label(include_frame, text="AND词缀 (所有必须满足, 一行一个)", font=('Microsoft YaHei', 9))
            and_label.grid(row=0, column=0, sticky=(tk.W,), padx=(0, 5))
            
            and_text_frame = ttk.Frame(include_frame)
            and_text_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
            and_text_frame.grid_columnconfigure(0, weight=1)
            and_text_frame.grid_rowconfigure(0, weight=1)
            
            and_text = tk.Text(and_text_frame, width=30, height=6, font=("Consolas", 10), wrap=tk.NONE)
            and_v_scrollbar = ttk.Scrollbar(and_text_frame, orient=tk.VERTICAL, command=and_text.yview)
            and_h_scrollbar = ttk.Scrollbar(and_text_frame, orient=tk.HORIZONTAL, command=and_text.xview)
            and_text.configure(yscrollcommand=and_v_scrollbar.set, xscrollcommand=and_h_scrollbar.set)
            
            and_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            and_v_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
            and_h_scrollbar.grid(row=1, column=0, sticky=(tk.W, tk.E))
            
            if group_data['and_affixes']:
                and_text.insert(tk.END, '\n'.join(group_data['and_affixes']))
            
            # OR词缀
            or_header_frame = ttk.Frame(include_frame)
            or_header_frame.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 0))
            
            or_label = ttk.Label(or_header_frame, text="OR词缀 (一行一个)", font=('Microsoft YaHei', 9))
            or_label.pack(side=tk.LEFT)
            
            or_count_frame = ttk.Frame(or_header_frame)
            or_count_frame.pack(side=tk.RIGHT)
            
            ttk.Label(or_count_frame, text="需满足:", font=('Microsoft YaHei', 8)).pack(side=tk.LEFT)
            or_min_count_var = tk.IntVar(value=group_data['or_min_count'])
            or_count_spinbox = ttk.Spinbox(or_count_frame, from_=1, to=20, width=5, textvariable=or_min_count_var)
            or_count_spinbox.pack(side=tk.LEFT, padx=(2, 2))
            ttk.Label(or_count_frame, text="个", font=('Microsoft YaHei', 8)).pack(side=tk.LEFT)
            
            or_text_frame = ttk.Frame(include_frame)
            or_text_frame.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(5, 0))
            or_text_frame.grid_columnconfigure(0, weight=1)
            or_text_frame.grid_rowconfigure(0, weight=1)
            
            or_text = tk.Text(or_text_frame, width=30, height=6, font=("Consolas", 10), wrap=tk.NONE)
            or_v_scrollbar = ttk.Scrollbar(or_text_frame, orient=tk.VERTICAL, command=or_text.yview)
            or_h_scrollbar = ttk.Scrollbar(or_text_frame, orient=tk.HORIZONTAL, command=or_text.xview)
            or_text.configure(yscrollcommand=or_v_scrollbar.set, xscrollcommand=or_h_scrollbar.set)
            
            or_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            or_v_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
            or_h_scrollbar.grid(row=1, column=0, sticky=(tk.W, tk.E))
            
            if group_data['or_affixes']:
                or_text.insert(tk.END, '\n'.join(group_data['or_affixes']))
            
            # 格式说明
            format_label = ttk.Label(include_frame, text="格式: 词缀名 操作符 数值 (例: 更多通货 >= 170, 物品数量 >= 120, 物品稀有度 >= 80)", 
                                    font=('Microsoft YaHei', 8), foreground='gray')
            format_label.grid(row=2, column=0, columnspan=2, sticky=(tk.W,), pady=(5, 0))
            
            # 排除词缀框架
            exclude_frame = ttk.LabelFrame(content_frame, text="排除词缀 (一行一个)", padding="10")
            exclude_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
            exclude_frame.grid_columnconfigure(0, weight=1)
            exclude_frame.grid_rowconfigure(1, weight=1)
            
            # 排除词缀逻辑选择
            exclude_logic_frame = ttk.Frame(exclude_frame)
            exclude_logic_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 5))
            
            ttk.Label(exclude_logic_frame, text="排除逻辑:", font=('Microsoft YaHei', 9)).pack(side=tk.LEFT)
            
            exclude_logic_var = tk.StringVar(value=group_data.get('exclude_logic', 'or'))
            exclude_or_radio = ttk.Radiobutton(exclude_logic_frame, text="或 (任一匹配即排除)", 
                                             variable=exclude_logic_var, value="or")
            exclude_or_radio.pack(side=tk.LEFT, padx=(10, 0))
            
            exclude_and_radio = ttk.Radiobutton(exclude_logic_frame, text="且 (全部匹配才排除)", 
                                              variable=exclude_logic_var, value="and")
            exclude_and_radio.pack(side=tk.LEFT, padx=(10, 0))
            
            exclude_text_frame = ttk.Frame(exclude_frame)
            exclude_text_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            exclude_text_frame.grid_columnconfigure(0, weight=1)
            exclude_text_frame.grid_rowconfigure(0, weight=1)
            
            exclude_text = tk.Text(exclude_text_frame, height=4, width=60, font=("Consolas", 10), wrap=tk.NONE)
            exclude_v_scrollbar = ttk.Scrollbar(exclude_text_frame, orient=tk.VERTICAL, command=exclude_text.yview)
            exclude_h_scrollbar = ttk.Scrollbar(exclude_text_frame, orient=tk.HORIZONTAL, command=exclude_text.xview)
            exclude_text.configure(yscrollcommand=exclude_v_scrollbar.set, xscrollcommand=exclude_h_scrollbar.set)
            
            exclude_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            exclude_v_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
            exclude_h_scrollbar.grid(row=1, column=0, sticky=(tk.W, tk.E))
            
            if group_data['exclude_affixes']:
                exclude_text.insert(tk.END, '\n'.join(group_data['exclude_affixes']))
            
            # 词缀数量总和设置框架
            affix_count_frame = ttk.LabelFrame(content_frame, text="词缀数量总和限制", padding="10")
            affix_count_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
            
            count_desc_frame = ttk.Frame(affix_count_frame)
            count_desc_frame.pack(fill=tk.X, pady=(0, 5))
            
            ttk.Label(count_desc_frame, text="前缀和后缀数量总和:", font=('Microsoft YaHei', 9)).pack(side=tk.LEFT)
            
            count_input_frame = ttk.Frame(affix_count_frame)
            count_input_frame.pack(fill=tk.X)
            
            total_affix_count_var = tk.IntVar(value=group_data['total_affix_count'])
            count_spinbox = ttk.Spinbox(count_input_frame, from_=0, to=20, width=8, textvariable=total_affix_count_var)
            count_spinbox.pack(side=tk.LEFT, padx=(0, 10))
            
            ttk.Label(count_input_frame, text="个 (0表示不限制数量，大于0时必须精确等于此值)", 
                     font=('Microsoft YaHei', 8), foreground='gray').pack(side=tk.LEFT)
            
            return {
                'frame': tab_frame,
                'name_var': name_var,
                'and_text': and_text,
                'or_text': or_text,
                'or_min_count_var': or_min_count_var,
                'exclude_text': exclude_text,
                'exclude_logic_var': exclude_logic_var,
                'total_affix_count_var': total_affix_count_var
            }
        
        # 创建初始标签页
        for i, group in enumerate(condition_groups):
            tab_widget = create_condition_tab(group, i)
            
            # 绑定名称变化事件来更新标签页标题
            def create_name_updater(tab_index, widget):
                def update_tab_name(event=None):
                    new_name = widget['name_var'].get().strip()
                    if new_name:
                        notebook.tab(tab_index, text=new_name)
                return update_tab_name
            
            tab_widget['name_var'].trace_add('write', lambda *args, idx=i, w=tab_widget: create_name_updater(idx, w)())
            tab_widgets.append(tab_widget)
        
        # 标签页管理按钮框架
        tab_control_frame = ttk.Frame(main_frame)
        tab_control_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        def add_condition_group():
            """添加新的条件组"""
            new_group = {
                'name': f'条件组{len(condition_groups)+1}',
                'and_affixes': [],
                'or_affixes': [],
                'or_min_count': 1,
                'exclude_affixes': [],
                'exclude_logic': 'or',
                'total_affix_count': 0
            }
            condition_groups.append(new_group)
            tab_widget = create_condition_tab(new_group, len(tab_widgets))
            
            # 绑定名称变化事件来更新标签页标题
            def update_tab_name(event=None):
                current_tab_index = len(tab_widgets)
                new_name = tab_widget['name_var'].get().strip()
                if new_name:
                    notebook.tab(current_tab_index, text=new_name)
            
            tab_widget['name_var'].trace_add('write', lambda *args: update_tab_name())
            tab_widgets.append(tab_widget)
            # 选中新添加的标签页
            notebook.select(len(tab_widgets) - 1)
        
        def remove_condition_group():
            """删除当前选中的条件组"""
            if len(condition_groups) <= 1:
                return  # 至少保留一个条件组
            
            current_tab = notebook.index(notebook.select())
            
            # 删除标签页
            notebook.forget(current_tab)
            
            # 删除数据
            condition_groups.pop(current_tab)
            tab_widgets.pop(current_tab)
        
        ttk.Button(tab_control_frame, text="添加条件组", command=add_condition_group).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(tab_control_frame, text="删除当前组", command=remove_condition_group).pack(side=tk.LEFT)
        ttk.Label(tab_control_frame, text="各条件组之间为OR关系（满足任一组即可）", 
                 font=('Microsoft YaHei', 9), foreground='blue').pack(side=tk.LEFT, padx=(20, 0))
        
        # 全局设置框架
        global_frame = ttk.LabelFrame(main_frame, text="全局设置", padding="10")
        global_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        stop_on_match_var = tk.BooleanVar(value=True)
        if is_edit_mode:
            stop_on_match_var.set(current_params.get('stop_on_match', True))
        
        stop_checkbox = ttk.Checkbutton(
            global_frame, 
            text="符合条件时停止循环（如在镶嵌循环中则停止循环，否则停止整个任务）", 
            variable=stop_on_match_var
        )
        stop_checkbox.pack(anchor=tk.W)
        
        result = [None]
        
        def confirm():
            """确认并收集所有条件组数据"""
            collected_groups = []
            
            for i, tab_widget in enumerate(tab_widgets):
                # 获取条件组名称
                name = tab_widget['name_var'].get().strip()
                if not name:
                    name = f'条件组{i+1}'
                
                # 获取AND词缀
                and_lines = tab_widget['and_text'].get("1.0", tk.END).strip().split('\n')
                and_affixes = [line.strip() for line in and_lines if line.strip()]
                
                # 获取OR词缀
                or_lines = tab_widget['or_text'].get("1.0", tk.END).strip().split('\n')
                or_affixes = [line.strip() for line in or_lines if line.strip()]
                or_min_count = tab_widget['or_min_count_var'].get()
                
                # 获取排除词缀
                exclude_lines = tab_widget['exclude_text'].get("1.0", tk.END).strip().split('\n')
                exclude_affixes = [line.strip() for line in exclude_lines if line.strip()]
                exclude_logic = tab_widget['exclude_logic_var'].get()
                
                # 获取词缀数量总和
                total_affix_count = tab_widget['total_affix_count_var'].get()
                
                # 检查条件组是否有内容
                if and_affixes or or_affixes:
                    collected_groups.append({
                        'name': name,
                        'and_affixes': and_affixes,
                        'or_affixes': or_affixes,
                        'or_min_count': or_min_count,
                        'exclude_affixes': exclude_affixes,
                        'exclude_logic': exclude_logic,
                        'total_affix_count': total_affix_count
                    })
            
            if not collected_groups:
                return  # 没有有效的条件组
            
            # 生成描述
            group_descriptions = []
            for group in collected_groups:
                and_count = len(group['and_affixes'])
                or_count = len(group['or_affixes'])
                exclude_count = len(group['exclude_affixes'])
                
                or_desc = f"OR:{or_count}" if group['or_min_count'] == 1 else f"OR:{or_count}需{group['or_min_count']}个"
                count_desc = f"总数:{group['total_affix_count']}" if group['total_affix_count'] > 0 else "总数:不限"
                
                group_desc = f"{group['name']}(AND:{and_count} {or_desc} 排除:{exclude_count} {count_desc})"
                group_descriptions.append(group_desc)
            
            stop_text = "停止" if stop_on_match_var.get() else "继续"
            description = f'洗物品[多组] ({" OR ".join(group_descriptions)} 符合时:{stop_text})'
            
            # 创建MultiConditionParams结构
            multi_condition_params = {
                'condition_groups': collected_groups
            }
            
            if is_edit_mode:
                result[0] = {
                    'params': {
                        'include_affixes': multi_condition_params,
                        'stop_on_match': stop_on_match_var.get()
                    },
                    'description': description
                }
            else:
                result[0] = {
                    'step': self.step_counter,
                    'type': 'reforge_item',
                    'params': {
                        'include_affixes': multi_condition_params,
                        'stop_on_match': stop_on_match_var.get()
                    },
                    'description': description
                }
            dialog.destroy()
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=4, column=0, pady=(10, 0))
        
        confirm_btn = ttk.Button(button_frame, text="确定 (Ctrl+Enter)", command=confirm, width=15)
        cancel_btn = ttk.Button(button_frame, text="取消 (Esc)", command=dialog.destroy, width=15)
        
        confirm_btn.pack(side=tk.LEFT, padx=(0, 10))
        cancel_btn.pack(side=tk.LEFT)
        
        # 绑定快捷键
        dialog.bind('<Control-Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())
        
        dialog.wait_window()
        return result[0]

    def create_reforge_dialog(self, current_params=None):
        """创建洗物品对话框，直接使用多条件组模式"""
        return self.create_multi_condition_dialog(current_params)
    
    def truncate_text(self, text, max_length=30):
        """截断过长的文本并添加省略号"""
        if len(text) <= max_length:
            return text
        return text[:max_length-3] + "..."
    
    def refresh_execution_list(self):
        """刷新执行列表显示"""
        # 清空现有项
        for item in self.exec_tree.get_children():
            self.exec_tree.delete(item)
        
        # 计算每个步骤的循环层级和可见性
        loop_levels = self.calculate_loop_levels()
        visible_steps = self.calculate_visible_steps()
        
        # 添加可见的步骤
        for i, step in enumerate(self.execution_steps):
            # 跳过被折叠隐藏的步骤
            if not visible_steps[i]:
                continue
            params_str = ""
            
            # 获取步骤信息
            step_info = self.get_step_info(step)
            step_type = step_info['type']
            params = step_info['params']
            step_num = step_info['step']
            description = step_info['description']
            
            # 获取激活状态
            enabled = getattr(step, 'enabled', True) if hasattr(step, 'enabled') else step.get('enabled', True)
            
            # 获取当前步骤的循环层级
            loop_level = loop_levels.get(i, 0)
            
            # 根据步骤类型生成参数描述
            if step_type == 'delay':
                params_str = f"{params.get('delay_ms', 0)}ms"
            elif step_type == 'mouse_move':
                if params.get('type') == 'coordinate':
                    params_str = f"({params.get('x', 0)}, {params.get('y', 0)})"
                else:
                    item_name = params.get('item_name', '')
                    params_str = self.truncate_text(item_name, 15)
            elif step_type == 'click':
                params_str = params.get('click_type', '')
            elif step_type == 'keyboard':
                action = params.get('action', '')
                key = params.get('key', '')
                params_str = f"{action}: {key.upper()}"
            elif step_type == 'loop_start':
                loop_count = params.get('loop_count', 0)
                interval = params.get('interval', 0)
                count_desc = "无限次" if loop_count == 0 else f"{loop_count}次"
                params_str = f"{count_desc}, {interval}秒"
            elif step_type == 'loop_end':
                params_str = ""
            elif step_type == 'reforge_item':
                include_affixes = params.get('include_affixes', [])
                exclude_count = len(params.get('exclude_affixes', []))
                
                if isinstance(include_affixes, dict) and 'condition_groups' in include_affixes:
                    # 多条件组格式
                    group_count = len(include_affixes.get('condition_groups', []))
                    params_str = f"多条件组({group_count}组)"
                elif isinstance(include_affixes, dict):
                    # 单条件组新格式：IncludeAffixesParams结构
                    and_count = len(include_affixes.get('and_affixes', []))
                    or_count = len(include_affixes.get('or_affixes', []))
                    params_str = f"AND:{and_count} OR:{or_count} 排除:{exclude_count}"
                else:
                    # 简单列表格式
                    include_count = len(include_affixes) if isinstance(include_affixes, list) else 0
                    params_str = f"包含:{include_count} 排除:{exclude_count}"
            elif step_type == 'backpack_position':
                grid_position = params.get('grid_position', params.get('position', 1))
                params_str = f"+{grid_position-1}格 (第{grid_position}格参数)"
            elif step_type == 'move_cell':
                rows = params.get('rows', 0)
                cols = params.get('cols', 0)
                if rows == 0 and cols == 0:
                    params_str = "移动到上次背包位置(行0 列0)"
                else:
                    params_str = f"行{rows:+d} 列{cols:+d}"
            elif step_type == 'move_to_bag_index':
                params_str = "移动到当前索引位置"
            else:
                params_str = ""
            
            # 截断描述文本以防止换行
            description = self.truncate_text(description, 40)
            
            # 生成层级缩进和视觉效果
            display_type = self.format_step_display(step_type, loop_level, i)
            
            # 确定激活状态显示文本
            enabled_text = "✓" if enabled else "✗"
            
            # 插入条目到树形控件
            item_id = self.exec_tree.insert('', 'end', values=(
                enabled_text,
                step_num,
                display_type,
                params_str,
                description
            ))
            
            # 为未激活的步骤设置灰色显示
            if not enabled:
                self.exec_tree.set(item_id, '激活', '✗')
                # 使用tag设置灰色样式
                self.exec_tree.item(item_id, tags=('disabled',))
        
        # 更新统计信息
        if hasattr(self, 'update_task_statistics'):
            self.update_task_statistics()
        
        # 更新背包预览
        if hasattr(self, 'update_bag_preview'):
            self.update_bag_preview()
    
    def calculate_loop_levels(self):
        """计算每个步骤的循环嵌套层级"""
        levels = {}
        current_level = 0
        
        for i, step in enumerate(self.execution_steps):
            step_info = self.get_step_info(step)
            step_type = step_info['type']
            
            if step_type == 'loop_start':
                levels[i] = current_level
                current_level += 1
            elif step_type == 'loop_end':
                # 循环结束应该与对应的循环开始在同一层级
                current_level = max(0, current_level - 1)
                levels[i] = current_level
            else:
                levels[i] = current_level
                
        return levels
    
    def calculate_visible_steps(self):
        """计算哪些步骤应该显示（考虑折叠状态）"""
        visible = {}
        collapsed_ranges = set()
        
        # 找到所有被折叠的循环范围
        for loop_start_index, is_collapsed in self.loop_collapsed_states.items():
            if is_collapsed and loop_start_index < len(self.execution_steps):
                loop_end_index = self.find_matching_loop_end_index(loop_start_index)
                if loop_end_index != -1:
                    # 添加被折叠的步骤范围（不包括loop_start，但包括loop_end）
                    for j in range(loop_start_index + 1, loop_end_index + 1):
                        collapsed_ranges.add(j)
        
        # 设置所有步骤的可见性
        for i in range(len(self.execution_steps)):
            visible[i] = i not in collapsed_ranges
            
        return visible
    
    def toggle_loop_collapse(self, loop_start_index):
        """切换循环块的折叠状态"""
        current_state = self.loop_collapsed_states.get(loop_start_index, False)
        self.loop_collapsed_states[loop_start_index] = not current_state
        self.refresh_execution_list()
        
        # 显示状态信息
        state_text = "折叠" if not current_state else "展开"
        step_info = self.get_step_info(self.execution_steps[loop_start_index])
        self.update_status(f"已{state_text}循环: {step_info['description']}")
    
    def format_step_display(self, step_type, loop_level, step_index):
        """格式化步骤显示文本"""
        if step_type == 'loop_start':
            # 循环开始：生成前缀连接线
            prefix = self.generate_loop_prefix(loop_level, True)
            
            # 检查是否有匹配的循环结束，如果有则显示折叠状态
            loop_end_index = self.find_matching_loop_end_index(step_index)
            if loop_end_index != -1:
                # 有完整循环块，显示折叠指示符
                is_collapsed = self.loop_collapsed_states.get(step_index, False)
                fold_indicator = "[-]" if is_collapsed else "[+]"
                return f"{prefix}┌─{fold_indicator}循环开始"
            else:
                # 不完整的循环，不显示折叠指示符
                return f"{prefix}┌─循环开始"
                
        elif step_type == 'loop_end':
            # 循环结束：生成前缀连接线
            prefix = self.generate_loop_prefix(loop_level, False)
            return f"{prefix}└─循环结束"
            
        else:
            # 普通步骤：在循环内显示连接线
            if loop_level > 0:
                prefix = self.generate_loop_prefix(loop_level, False, is_content=True)
                return f"{prefix}{step_type}"
            else:
                # 顶层步骤：无前缀
                return step_type
    
    def generate_loop_prefix(self, level, is_loop_start, is_content=False):
        """生成循环前缀连接线"""
        if level == 0:
            return ""
            
        prefix_parts = []
        
        # 为每一层添加连接线
        for i in range(level):
            if i < level - 1:
                # 非最后一层：始终显示垂直连接线
                prefix_parts.append("│ ")
            else:
                # 最后一层：根据类型显示不同连接线
                if is_content:
                    prefix_parts.append("│ ")
                else:
                    # loop_start 和 loop_end 不需要额外前缀，在后面处理
                    pass
        
        return "".join(prefix_parts)
    
    def handle_collapse_click(self, item, click_x):
        """处理折叠指示符点击"""
        try:
            # 获取步骤编号和对应的步骤索引
            step_num = int(self.exec_tree.item(item)['values'][1])  # 步骤编号现在在第2列
            step_index = None
            for i, step in enumerate(self.execution_steps):
                step_info = self.get_step_info(step)
                if step_info['step'] == step_num:
                    step_index = i
                    break
            
            if step_index is None:
                return False
                
            step_info = self.get_step_info(self.execution_steps[step_index])
            
            # 只有循环开始步骤才能折叠
            if step_info['type'] == 'loop_start':
                # 检查是否有匹配的循环结束
                loop_end_index = self.find_matching_loop_end_index(step_index)
                if loop_end_index != -1:
                    # 获取功能列的内容，检查是否包含折叠指示符
                    function_text = str(self.exec_tree.item(item)['values'][2])  # 功能列现在是第3列，确保是字符串
                    
                    # 检查点击位置是否在折叠指示符区域
                    # 这是一个粗略的检查，实际实现可能需要更精确的位置计算
                    if '[' in function_text and ']' in function_text:
                        # 找到折叠指示符的大致位置
                        indicator_start = function_text.find('[')
                        indicator_end = function_text.find(']') + 1
                        
                        # 简化处理：如果点击在功能列的前部，认为点击了折叠指示符
                        # 由于添加了激活列(50px)，需要调整点击区域检测
                        # 激活列(50px) + 步骤列(60px) + 功能列前部区域
                        if 110 < click_x < 210:  # 在功能列的折叠指示符区域点击
                            self.toggle_loop_collapse(step_index)
                            return True
                            
        except (ValueError, IndexError, KeyError, TypeError) as e:
            # 添加 TypeError 以处理类型错误
            pass
            
        return False
    
    def toggle_step_enabled(self, item):
        """切换步骤的激活状态"""
        values = self.exec_tree.item(item)['values']
        step_num = int(values[1])  # 步骤列现在是第2列
        
        # 找到对应的步骤
        step_index = None
        for i, step in enumerate(self.execution_steps):
            step_info = self.get_step_info(step)
            if step_info['step'] == step_num:
                step_index = i
                break
        
        if step_index is not None:
            step = self.execution_steps[step_index]
            step_info = self.get_step_info(step)
            step_type = step_info['type']
            
            # 获取当前激活状态
            current_enabled = getattr(step, 'enabled', True) if hasattr(step, 'enabled') else step.get('enabled', True)
            
            # 切换激活状态
            new_enabled = not current_enabled
            
            # 检查是否为循环块，需要成对处理
            steps_to_update = [step_index]
            status_desc = step_info['description']
            
            if step_type == 'loop_start':
                # 找到对应的loop_end
                loop_end_index = self.find_matching_loop_end_index(step_index)
                if loop_end_index != -1:
                    steps_to_update.append(loop_end_index)
                    status_desc = f"循环块({step_info['description']})"
            elif step_type == 'loop_end':
                # 找到对应的loop_start
                loop_start_index = self.find_matching_loop_start_index(step_index)
                if loop_start_index != -1:
                    steps_to_update.insert(0, loop_start_index)  # 添加到前面
                    loop_start_info = self.get_step_info(self.execution_steps[loop_start_index])
                    status_desc = f"循环块({loop_start_info['description']})"
            
            # 更新所有相关步骤的激活状态
            for idx in steps_to_update:
                target_step = self.execution_steps[idx]
                if hasattr(target_step, 'enabled'):
                    target_step.enabled = new_enabled
                else:
                    target_step['enabled'] = new_enabled
            
            # 刷新显示
            self.refresh_execution_list()
            
            # 更新状态信息
            status_text = "激活" if new_enabled else "禁用"
            self.update_status(f"已{status_text}步骤: {status_desc}")
    
    def find_matching_loop_start_index(self, loop_end_index):
        """查找与loop_end匹配的loop_start索引"""
        nested_level = 0
        for i in range(loop_end_index - 1, -1, -1):
            step = self.execution_steps[i]
            step_info = self.get_step_info(step)
            if step_info['type'] == 'loop_end':
                nested_level += 1
            elif step_info['type'] == 'loop_start':
                if nested_level == 0:
                    return i
                nested_level -= 1
        return -1
    
    def edit_execution_step(self, event):
        """编辑执行步骤"""
        selection = self.exec_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        values = self.exec_tree.item(item)['values']
        
        # 检查是否点击了激活列
        if event and hasattr(event, 'x'):
            # 获取点击的列
            column = self.exec_tree.identify_column(event.x)
            if column == '#1':  # 激活列
                self.toggle_step_enabled(item)
                return
        
        step_num = int(values[1])  # 步骤列现在是第2列
        
        # 找到对应的步骤
        step_index = None
        for i, step in enumerate(self.execution_steps):
            step_info = self.get_step_info(step)
            if step_info['step'] == step_num:
                step_index = i
                break
        
        if step_index is None:
            return
        
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        step_type = step_info['type']
        
        # 根据步骤类型打开对应的编辑对话框
        if step_type == 'delay':
            self.edit_delay_step(step_index)
        elif step_type == 'mouse_move':
            self.edit_mouse_move_step(step_index)
        elif step_type == 'click':
            self.edit_click_step(step_index)
        elif step_type == 'reforge_item':
            self.edit_reforge_item_step(step_index)
        elif step_type == 'loop_start':
            self.edit_loop_start_step(step_index)
        elif step_type == 'keyboard':
            self.edit_keyboard_step(step_index)
        elif step_type == 'backpack_position':
            self.edit_backpack_position_step(step_index)
        elif step_type == 'move_cell':
            self.edit_move_cell_step(step_index)
        elif step_type == 'move_to_bag_index':
            # 移动到背包索引位置不需要编辑，显示提示
            messagebox.showinfo("提示", "移动到背包索引位置功能无需配置参数")
        elif step_type == 'reference_task':
            self.edit_reference_task_step(step_index)
        else:
            messagebox.showinfo("提示", f"步骤类型 '{step_type}' 暂不支持编辑")
    
    def edit_delay_step(self, step_index):
        """编辑延迟步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_delay = step_info['params']['delay_ms']
        
        # 使用统一的延迟对话框
        dialog_result = self.create_delay_dialog(current_delay)
        if dialog_result is not None:
            # 更新步骤
            self.update_step_info(step, 
                                params=dialog_result['params'], 
                                description=dialog_result['description'])
            
            # 刷新显示
            self.refresh_execution_list()
            self.update_status(f"已修改延迟为 {dialog_result['params']['delay_ms']} 毫秒")
    
    def edit_click_step(self, step_index):
        """编辑点击步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用统一的点击对话框
        result = self.create_click_dialog(current_params)
        
        if result:
            # 更新步骤 - 使用统一的更新方法
            self.update_step_info(self.execution_steps[step_index], 
                                params=result['params'], 
                                description=result['description'])
            self.refresh_execution_list()
            
            click_type = result['params']['click_type']
            self.update_status(f"已修改点击类型为 {click_type}")
            return True
        
        return False
    
    def edit_loop_start_step(self, step_index):
        """编辑循环开始步骤 - 提供两种编辑方式"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 查找对应的loop_end
        loop_end_index = self.find_matching_loop_end_index(step_index)
        
        if loop_end_index != -1:
            # 找到了匹配的loop_end，使用合并的循环块编辑
            result = self.edit_loop_block(step_index, loop_end_index)
            return result
        else:
            # 没有找到匹配的loop_end，使用传统的单独编辑
            result = self.create_loop_start_dialog(current_params)
            
            if result:
                # 更新步骤
                step = self.execution_steps[step_index]
                self.update_step_info(step, params=result['params'], description=result['description'])
                
                self.refresh_execution_list()
                
                count = result['params']['loop_count']
                interval = result['params']['interval']
                count_desc = "无限次" if count == 0 else f"{count}次"
                self.update_status(f"已修改循环设置为 {count_desc}, 间隔 {interval}秒")
                return True
            
            return False
    
    def find_matching_loop_end_index(self, loop_start_index):
        """查找与loop_start匹配的loop_end索引"""
        nested_level = 0
        for i in range(loop_start_index + 1, len(self.execution_steps)):
            step = self.execution_steps[i]
            step_info = self.get_step_info(step)
            if step_info['type'] == 'loop_start':
                nested_level += 1
            elif step_info['type'] == 'loop_end':
                if nested_level == 0:
                    return i
                nested_level -= 1
        return -1
    
    def find_matching_loop_start_index(self, loop_end_index):
        """查找与loop_end匹配的loop_start索引"""
        nested_level = 0
        for i in range(loop_end_index - 1, -1, -1):
            step = self.execution_steps[i]
            step_info = self.get_step_info(step)
            if step_info['type'] == 'loop_end':
                nested_level += 1
            elif step_info['type'] == 'loop_start':
                if nested_level == 0:
                    return i
                nested_level -= 1
        return -1
    
    def edit_loop_block(self, loop_start_index, loop_end_index):
        """编辑整个循环块"""
        loop_start_step = self.execution_steps[loop_start_index]
        loop_start_info = self.get_step_info(loop_start_step)
        current_params = loop_start_info['params']
        
        # 使用合并的循环对话框进行编辑
        result = self.create_loop_dialog(current_params)
        
        if result:
            # 更新开始循环步骤
            loop_start_params = result['loop_start']['params']
            loop_start_description = result['loop_start']['description']
            
            # 检查是否为ExecutionStep对象还是字典
            loop_start_step = self.execution_steps[loop_start_index]
            if hasattr(loop_start_step, 'params'):
                # ExecutionStep对象，直接修改属性
                loop_start_step.params = loop_start_params
                loop_start_step.description = loop_start_description
            else:
                # 字典格式，使用字典赋值
                self.execution_steps[loop_start_index]['params'] = loop_start_params
                self.execution_steps[loop_start_index]['description'] = loop_start_description
            
            # 更新结束循环步骤描述
            loop_end_step = self.execution_steps[loop_end_index]
            if hasattr(loop_end_step, 'description'):
                # ExecutionStep对象
                loop_end_step.description = result['loop_end']['description']
            else:
                # 字典格式
                self.execution_steps[loop_end_index]['description'] = result['loop_end']['description']
            
            self.refresh_execution_list()
            
            count = loop_start_params['loop_count']
            interval = loop_start_params['interval']
            count_desc = "无限次" if count == 0 else f"{count}次"
            self.update_status(f"已修改循环块设置为 {count_desc}, 间隔 {interval}秒")
            return True
        
        return False
    
    def edit_backpack_position_step(self, step_index):
        """编辑背包位置步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用背包位置对话框进行编辑
        result = self.create_backpack_position_dialog(current_params)
        
        if result:
            # 更新步骤
            if hasattr(step, 'params'):
                # ExecutionStep对象
                step.params = result['params']
                step.description = result['description']
            else:
                # 字典格式
                self.execution_steps[step_index]['params'] = result['params']
                self.execution_steps[step_index]['description'] = result['description']
            
            self.refresh_execution_list()
            
            grid_pos = result['params'].get('grid_position', result['params'].get('position', 1))
            self.update_status(f"已修改背包位置为第{grid_pos}格")
            return True
        
        return False
    
    def edit_move_cell_step(self, step_index):
        """编辑移动单元格步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用移动单元格对话框进行编辑
        result = self.create_move_cell_dialog(current_params)
        
        if result:
            # 更新步骤
            if hasattr(step, 'params'):
                # ExecutionStep对象
                step.params = result['params']
                step.description = result['description']
            else:
                # 字典格式
                self.execution_steps[step_index]['params'] = result['params']
                self.execution_steps[step_index]['description'] = result['description']
            
            self.refresh_execution_list()
            
            rows = result['params']['rows']
            cols = result['params']['cols']
            self.update_status(f"已修改移动单元格为 行{rows:+d} 列{cols:+d}")
            return True
        
        return False
    
    def edit_keyboard_step(self, step_index):
        """编辑键盘操作步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用统一的键盘对话框
        result = self.create_keyboard_dialog(current_params)
        
        if result:
            # 更新步骤 - 使用统一的更新方法
            self.update_step_info(self.execution_steps[step_index], 
                                params=result['params'], 
                                description=result['description'])
            self.refresh_execution_list()
            
            action = result['params']['action']
            key = result['params']['key']
            action_desc_map = {"press": "按键", "keydown": "按下", "keyup": "松开"}
            self.update_status(f"已修改键盘操作为 {action_desc_map[action]} {key.upper()}")
            return True
        
        return False
    
    def edit_reference_task_step(self, step_index):
        """编辑引用任务步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用引用任务对话框进行编辑
        result = self.create_reference_task_dialog(current_params)
        
        if result:
            # 更新步骤
            self.update_step_info(self.execution_steps[step_index], 
                                params=result['params'], 
                                description=result['description'])
            self.refresh_execution_list()
            
            task_name = result['params']['task_name']
            self.update_status(f"已修改引用任务为 {task_name}")
            return True
        
        return False
    
    def batch_edit_delays(self):
        """批量修改所有延迟参数"""
        # 找到所有delay步骤
        delay_steps = [step for step in self.execution_steps if self.get_step_info(step)['type'] == 'delay']
        
        if not delay_steps:
            messagebox.showinfo("提示", "当前执行列表中没有延迟步骤")
            return
        
        # 创建批量编辑对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("批量修改延迟")
        dialog.geometry("450x350")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 225
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 175
        dialog.geometry(f"450x350+{x}+{y}")
        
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
        
        def confirm():
            try:
                operation = operation_var.get()
                value = float(value_var.get())
                
                modified_count = 0
                for step in delay_steps:
                    step_info = self.get_step_info(step)
                    current_delay = step_info['params']['delay_ms']
                    
                    if operation == "set":
                        new_delay = int(value)
                    elif operation == "add":
                        new_delay = current_delay + int(value)
                    elif operation == "multiply":
                        new_delay = int(current_delay * value)
                    
                    # 确保新延迟不小于1
                    new_delay = max(1, new_delay)
                    
                    # 更新步骤
                    self.update_step_info(step, 
                                        params={'delay_ms': new_delay},
                                        description=f"延迟 {new_delay} 毫秒")
                    modified_count += 1
                
                # 刷新执行列表
                self.refresh_execution_list()
                
                # 显示成功信息
                messagebox.showinfo("成功", f"已修改 {modified_count} 个延迟步骤")
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数值")
        
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(10, 0))
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT)
    
    def batch_add_delays(self):
        """批量添加延迟：在除了延迟以外的其他功能后面添加延迟"""
        # 找到所有非延迟步骤
        non_delay_steps = []
        for i, step in enumerate(self.execution_steps):
            step_info = self.get_step_info(step)
            if step_info['type'] != 'delay':
                non_delay_steps.append((i, step_info))
        
        if not non_delay_steps:
            messagebox.showinfo("提示", "当前执行列表中没有可以添加延迟的步骤")
            return
        
        # 创建批量添加延迟对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("批量添加延迟")
        dialog.geometry("500x600")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 250
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 200
        dialog.geometry(f"500x600+{x}+{y}")
        
        main_frame = ttk.Frame(dialog, padding="20")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 标题
        title_label = ttk.Label(main_frame, text="批量添加延迟", font=("Microsoft YaHei", 14, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 20))
        
        # 说明文字
        info_text = f"将在 {len(non_delay_steps)} 个非延迟步骤后面添加延迟步骤："
        info_label = ttk.Label(main_frame, text=info_text, font=("Microsoft YaHei", 10))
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
        
        # 填充步骤列表
        for index, step_info in non_delay_steps:
            step_text = f"步骤{step_info['step']}: {step_info['type']} - {step_info['description'][:30]}..."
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
        
        skip_consecutive_var = tk.BooleanVar(value=True)
        skip_checkbox = ttk.Checkbutton(options_frame, text="跳过连续的相同类型步骤", variable=skip_consecutive_var)
        skip_checkbox.grid(row=0, column=0, sticky=tk.W)
        
        # 按钮区域
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=5, column=0, columnspan=2, pady=(10, 0))
        
        def confirm_add():
            try:
                delay_ms = int(delay_var.get())
                if delay_ms < 1:
                    messagebox.showerror("错误", "延迟时间必须大于0毫秒")
                    return
                
                skip_consecutive = skip_consecutive_var.get()
                added_count = 0
                
                # 从后往前遍历，避免索引变化问题
                indices_to_add = []
                for i, (index, step_info) in enumerate(reversed(non_delay_steps)):
                    original_index = len(non_delay_steps) - 1 - i
                    
                    # 如果启用了跳过连续相同类型，检查下一个步骤
                    if skip_consecutive and original_index < len(non_delay_steps) - 1:
                        next_step_info = non_delay_steps[original_index + 1][1]
                        if step_info['type'] == next_step_info['type']:
                            continue  # 跳过这个步骤
                    
                    indices_to_add.append(index)
                
                # 添加延迟步骤（从高索引到低索引，避免索引变化问题）
                # indices_to_add已经是从高到低的顺序，直接使用
                for index in indices_to_add:
                    # 创建延迟步骤
                    delay_step = {
                        'step': 0,  # 临时步骤号，后面会重新编号
                        'type': 'delay',
                        'params': {'delay_ms': delay_ms},
                        'description': f'延迟 {delay_ms} 毫秒'
                    }
                    
                    # 在指定位置后插入延迟步骤
                    insert_position = index + 1
                    self.execution_steps.insert(insert_position, delay_step)
                    added_count += 1
                
                # 重新编号所有步骤
                for i, step in enumerate(self.execution_steps):
                    self.update_step_info(step, step_num=i + 1)
                
                self.step_counter = len(self.execution_steps)
                
                # 刷新执行列表
                self.refresh_execution_list()
                
                messagebox.showinfo("成功", f"已添加 {added_count} 个延迟步骤")
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的延迟时间")
            except Exception as e:
                messagebox.showerror("错误", f"批量添加延迟失败: {str(e)}")
        
        def cancel_add():
            dialog.destroy()
        
        ttk.Button(button_frame, text="添加延迟", command=confirm_add).grid(row=0, column=0, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=cancel_add).grid(row=0, column=1)
        
        # 配置网格权重
        main_frame.grid_rowconfigure(2, weight=1)
        main_frame.grid_columnconfigure(0, weight=1)
        dialog.grid_rowconfigure(0, weight=1)
        dialog.grid_columnconfigure(0, weight=1)
    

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
    


    def save_current_task(self):
        """保存当前任务"""
        # 验证任务信息
        task_name = self.edit_task_name_var.get().strip()
        if not task_name:
            messagebox.showerror("错误", "请输入任务名称")
            return
        
        try:
            loop_count = int(self.edit_loop_count_var.get())
            if loop_count < 1:
                messagebox.showerror("错误", "循环次数必须大于0")
                return
        except ValueError:
            messagebox.showerror("错误", "请输入有效的循环次数")
            return
        
        try:
            interval_ms = int(self.edit_interval_var.get())
            if interval_ms <= 0:
                messagebox.showerror("错误", "间隔时间必须大于0")
                return
            # 将毫秒转换为秒
            interval = interval_ms / 1000.0
        except ValueError:
            messagebox.showerror("错误", "请输入有效的间隔时间")
            return
        
        # 获取背包配置
        try:
            cell_size = int(self.edit_cell_size_var.get())
            bag_width = int(self.edit_bag_width_var.get())
            bag_height = int(self.edit_bag_height_var.get())
            first_slot_x = int(self.edit_first_slot_x_var.get())
            first_slot_y = int(self.edit_first_slot_y_var.get())
            
            # 验证数值范围
            if cell_size < 20 or cell_size > 100:
                messagebox.showerror("错误", "每格大小必须在20-100像素之间")
                return
            if bag_width < 1 or bag_width > 20:
                messagebox.showerror("错误", "横向格子数必须在1-20之间")
                return
            if bag_height < 1 or bag_height > 20:
                messagebox.showerror("错误", "竖向格子数必须在1-20之间")
                return
            
            # 验证背包第一格坐标
            if first_slot_x == -1 or first_slot_y == -1:
                messagebox.showerror("保存失败", "背包第一格坐标未设置！\n\n请设置背包第一格的X和Y坐标后再保存任务。")
                return
                
        except ValueError:
            messagebox.showerror("错误", "背包配置参数必须是有效的数字")
            return
        
        # 获取分辨率
        resolution = self.edit_resolution_var.get().strip()
        if not resolution:
            resolution = "未知"
        
        # 获取任务描述（从Text组件获取）
        task_description = self.edit_task_description_text.get(1.0, tk.END).strip()
        
        # 更新任务数据
        self.current_edit_task.name = task_name
        self.current_edit_task.description = task_description
        self.current_edit_task.loop_count = loop_count
        self.current_edit_task.interval = interval
        self.current_edit_task.execution_steps = self.execution_steps.copy()
        self.current_edit_task.resolution = resolution
        
        # 更新背包配置
        from data_structures import InventoryConfig
        self.current_edit_task.inventory_config = InventoryConfig(
            cell_size=cell_size,
            width=bag_width,
            height=bag_height,
            first_slot_x=first_slot_x,
            first_slot_y=first_slot_y
        )
        
        # 保存到文件
        self.task_manager.save_reforge_tasks()
        
        # 刷新任务列表
        if self.refresh_callback:
            self.refresh_callback()
        
        messagebox.showinfo("成功", "任务保存成功")
        self.update_status(f"任务 {task_name} 保存成功")
        
        # 关闭编辑窗口
        self.edit_window.destroy()
    
    def setup_drag_and_drop(self):
        """设置拖动排序功能"""
        self.drag_data = {
            'source': None, 
            'target': None, 
            'start_x': 0, 
            'start_y': 0, 
            'is_dragging': False,
            'min_drag_distance': 5  # 最小拖动距离
        }
        
        # 绑定鼠标事件
        self.exec_tree.bind('<Button-1>', self.on_drag_start)
        self.exec_tree.bind('<B1-Motion>', self.on_drag_motion)
        self.exec_tree.bind('<ButtonRelease-1>', self.on_drag_release)
    
    def on_drag_start(self, event):
        """开始拖动或处理折叠点击"""
        # 获取点击的项目
        item = self.exec_tree.identify_row(event.y)
        if item:
            # 检查是否点击了折叠指示符
            if self.handle_collapse_click(item, event.x):
                return  # 处理了折叠点击，不执行拖拽
                
            self.drag_data['source'] = item
            self.drag_data['start_x'] = event.x
            self.drag_data['start_y'] = event.y
            self.drag_data['is_dragging'] = False
    
    def on_drag_motion(self, event):
        """拖动过程中"""
        if self.drag_data['source']:
            # 计算移动距离
            dx = abs(event.x - self.drag_data['start_x'])
            dy = abs(event.y - self.drag_data['start_y'])
            
            # 只有移动距离超过最小值才开始真正的拖动
            if not self.drag_data['is_dragging'] and (dx > self.drag_data['min_drag_distance'] or dy > self.drag_data['min_drag_distance']):
                self.drag_data['is_dragging'] = True
                self.exec_tree.configure(cursor="hand2")
            
            if self.drag_data['is_dragging']:
                # 获取当前悬停的项目
                item = self.exec_tree.identify_row(event.y)
                if item and item != self.drag_data['source']:
                    self.drag_data['target'] = item
    
    def on_drag_release(self, event):
        """释放拖动"""
        try:
            if self.drag_data['source'] and self.drag_data['target']:
                source_item = self.drag_data['source']
                target_item = self.drag_data['target']
                
                # 获取源和目标的步骤编号
                source_step_num = int(self.exec_tree.item(source_item)['values'][1])  # 步骤列现在是第2列
                target_step_num = int(self.exec_tree.item(target_item)['values'][1])  # 步骤列现在是第2列
                
                # 找到对应的步骤索引
                source_index = None
                target_index = None
                
                for i, step in enumerate(self.execution_steps):
                    step_info = self.get_step_info(step)
                    if step_info['step'] == source_step_num:
                        source_index = i
                    if step_info['step'] == target_step_num:
                        target_index = i
                
                if source_index is not None and target_index is not None and source_index != target_index:
                    # 执行移动操作
                    self.move_step(source_index, target_index)
                    
        except (ValueError, IndexError, KeyError):
            # 如果发生错误，忽略本次拖动
            pass
        finally:
            # 重置拖动状态
            self.drag_data = {
                'source': None, 
                'target': None, 
                'start_x': 0, 
                'start_y': 0, 
                'is_dragging': False,
                'min_drag_distance': 5
            }
            self.exec_tree.configure(cursor="")
    
    def move_step(self, from_index, to_index):
        """移动步骤"""
        if from_index == to_index:
            return
        
        # 获取要移动的步骤
        step_to_move = self.execution_steps.pop(from_index)
        
        # 插入到新位置
        self.execution_steps.insert(to_index, step_to_move)
        
        # 重新编号所有步骤
        for i, step in enumerate(self.execution_steps):
            self.update_step_info(step, step_num=i + 1)
        
        # 刷新显示
        self.refresh_execution_list()
        
        # 选中移动后的项目
        try:
            # 找到移动后的步骤在Treeview中的位置
            for item in self.exec_tree.get_children():
                if int(self.exec_tree.item(item)['values'][0]) == to_index + 1:
                    self.exec_tree.selection_set(item)
                    self.exec_tree.focus(item)
                    break
        except:
            pass
            
        self.update_status(f"已移动步骤到位置 {to_index + 1}")
    
    def show_context_menu(self, event):
        """显示右键菜单"""
        # 获取点击位置的项目
        item = self.exec_tree.identify_row(event.y)
        
        # 创建右键菜单
        context_menu = tk.Menu(self.edit_window, tearoff=0)
        
        if item:
            # 选中右键点击的项目
            self.exec_tree.selection_set(item)
            self.exec_tree.focus(item)
            
            # 获取步骤信息
            step_num = int(self.exec_tree.item(item)['values'][1])  # 步骤列现在是第2列
            step_index = None
            for i, step in enumerate(self.execution_steps):
                step_info = self.get_step_info(step)
                if step_info['step'] == step_num:
                    step_index = i
                    break
            
            if step_index is not None:
                # 添加编辑菜单项
                context_menu.add_command(label="✏ 编辑步骤", 
                                       command=lambda: self.edit_execution_step(None))
                context_menu.add_separator()
                
                # 添加复制粘贴菜单项
                context_menu.add_command(label="📋 复制步骤 (Ctrl+C)", 
                                       command=lambda: self.copy_step(step_index))
                
                # 粘贴菜单项（只有剪贴板有内容时才启用）
                paste_state = "normal" if self.clipboard_step is not None else "disabled"
                paste_label = "📄 在此前粘贴步骤 (Ctrl+V)" if self.clipboard_step else "📄 在此前粘贴步骤 (剪贴板为空)"
                context_menu.add_command(label=paste_label, 
                                       state=paste_state,
                                       command=lambda: self.paste_step(step_index))
                
                # 清空剪贴板选项
                if self.clipboard_step is not None:
                    context_menu.add_command(label="🗑 清空剪贴板", 
                                           command=self.clear_clipboard)
                
                context_menu.add_separator()
                
                # 添加插入步骤菜单项
                insert_menu = tk.Menu(context_menu, tearoff=0)
                insert_menu.add_command(label="延迟", 
                                      command=lambda: self.insert_step_at_position(step_index, "delay"))
                insert_menu.add_command(label="鼠标移动", 
                                      command=lambda: self.insert_step_at_position(step_index, "mouse_move"))
                insert_menu.add_command(label="鼠标点击", 
                                      command=lambda: self.insert_step_at_position(step_index, "click"))
                insert_menu.add_command(label="键盘操作", 
                                      command=lambda: self.insert_step_at_position(step_index, "keyboard"))
                insert_menu.add_command(label="循环块", 
                                      command=lambda: self.insert_step_at_position(step_index, "loop"))
                insert_menu.add_command(label="洗物品", 
                                      command=lambda: self.insert_step_at_position(step_index, "reforge_item"))
                insert_menu.add_command(label="放置物品", 
                                      command=lambda: self.insert_step_at_position(step_index, "place_item"))
                insert_menu.add_command(label="物品检测", 
                                      command=lambda: self.insert_step_at_position(step_index, "item_detection"))
                insert_menu.add_command(label="移动单元格", 
                                      command=lambda: self.insert_step_at_position(step_index, "move_cell"))
                insert_menu.add_command(label="移动到背包索引位置", 
                                      command=lambda: self.insert_step_at_position(step_index, "move_to_bag_index"))
                
                context_menu.add_cascade(label="+ 在此前插入步骤", menu=insert_menu)
                
                # 添加删除菜单项  
                context_menu.add_separator()
                context_menu.add_command(label="× 删除步骤", 
                                       command=lambda: self.delete_step_at_position(step_index))
        else:
            # 在空白处点击，显示添加菜单
            
            # 粘贴菜单项（在列表末尾粘贴）
            if self.clipboard_step is not None:
                context_menu.add_command(label="📄 粘贴步骤 (Ctrl+V)", 
                                       command=lambda: self.paste_step(len(self.execution_steps)))
                context_menu.add_separator()
            
            context_menu.add_command(label="添加延迟", 
                                   command=lambda: self.add_function("delay"))
            context_menu.add_command(label="添加鼠标移动", 
                                   command=lambda: self.add_function("mouse_move"))
            context_menu.add_command(label="添加鼠标点击", 
                                   command=lambda: self.add_function("click"))
            context_menu.add_command(label="添加键盘操作", 
                                   command=lambda: self.add_function("keyboard"))
            context_menu.add_command(label="添加循环块", 
                                   command=lambda: self.add_function("loop"))
            context_menu.add_command(label="添加洗物品", 
                                   command=lambda: self.add_function("reforge_item"))
            context_menu.add_command(label="添加放置物品", 
                                   command=lambda: self.add_function("place_item"))

            context_menu.add_command(label="添加物品检测", 
                                   command=lambda: self.add_function("item_detection"))
            context_menu.add_command(label="添加移动单元格", 
                                   command=lambda: self.add_function("move_cell"))
            context_menu.add_command(label="添加移动到背包索引位置", 
                                   command=lambda: self.add_function("move_to_bag_index"))

        
        # 显示菜单
        try:
            context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            context_menu.grab_release()
    
    def insert_step_at_position(self, position, function_type):
        """在指定位置插入步骤"""
        # 保存当前的 step_counter
        original_counter = self.step_counter
        
        # 临时设置 step_counter 为插入位置
        self.step_counter = position + 1
        
        # 根据功能类型创建步骤
        step = None
        if function_type == "delay":
            dialog_result = self.create_delay_dialog()
            if dialog_result is None:
                self.step_counter = original_counter
                return
            step = dialog_result
            
        elif function_type == "mouse_move":
            dialog = self.create_mouse_move_dialog()
            if dialog is None:
                self.step_counter = original_counter
                return
            step = dialog
            
        elif function_type == "click":
            dialog = self.create_click_dialog()
            if dialog is None:
                self.step_counter = original_counter
                return
            step = dialog
            
        elif function_type == "keyboard":
            dialog = self.create_keyboard_dialog()
            if dialog is None:
                self.step_counter = original_counter
                return
            step = dialog
            
        elif function_type == "loop":
            dialog = self.create_loop_dialog()
            if dialog is None:
                self.step_counter = original_counter
                return
            
            # 插入循环开始步骤
            loop_start_step = dialog['loop_start']
            loop_start_step['step'] = position + 1
            self.execution_steps.insert(position, loop_start_step)
            
            # 插入循环结束步骤
            loop_end_step = dialog['loop_end']
            loop_end_step['step'] = position + 2
            self.execution_steps.insert(position + 1, loop_end_step)
            
            # 重新编号所有步骤
            self.renumber_all_steps()
            
            # 刷新列表并显示状态
            self.refresh_execution_list()
            self.update_status(f"已在位置 {position + 1} 插入循环块")
            return
            
        elif function_type == "reforge_item":
            dialog = self.create_reforge_dialog()
            if dialog is None:
                self.step_counter = original_counter
                return
            step = dialog
            
        elif function_type == "place_item":
            step = {
                'step': position + 1,
                'type': 'place_item',
                'params': {},
                'description': '放置物品到指定位置'
            }
            
        elif function_type == "backpack_position":
            dialog = self.create_backpack_position_dialog()
            if dialog is None:
                self.step_counter = original_counter
                return
            step = dialog
            
        elif function_type == "item_detection":
            dialog = self.create_item_detection_dialog()
            if dialog is None:
                self.step_counter = original_counter
                return
            step = dialog
            
        elif function_type == "move_cell":
            dialog = self.create_move_cell_dialog()
            if dialog is None:
                self.step_counter = original_counter
                return
            step = dialog
            
        elif function_type == "move_to_bag_index":
            # 移动到背包索引位置 - 不需要参数的简单步骤
            self.step_counter += 1
            step = create_execution_step(
                step_num=self.step_counter,
                step_type='move_to_bag_index',
                params={},
                description='移动到背包索引位置'
            )
        
        if step:
            # 设置步骤编号
            if hasattr(step, 'step'):
                # ExecutionStep 对象
                step.step = position + 1
            else:
                # 字典格式
                step['step'] = position + 1
            
            # 在指定位置插入步骤
            self.execution_steps.insert(position, step)
            
            # 重新编号所有步骤
            self.renumber_all_steps()
            
            # 刷新列表
            self.refresh_execution_list()
            
            # 显示状态
            step_info = self.get_step_info(step)
            self.update_status(f"已在位置 {position + 1} 插入: {step_info['description']}")
    
    def delete_step_at_position(self, position):
        """删除指定位置的步骤"""
        if 0 <= position < len(self.execution_steps):
            step_info = self.get_step_info(self.execution_steps[position])
            step_type = step_info['type']
            step_desc = step_info['description']
            
            # 检查是否是循环步骤，如果是则成对删除
            if step_type == 'loop_start':
                # 删除循环开始，同时删除对应的循环结束
                loop_end_index = self.find_matching_loop_end_index(position)
                if loop_end_index != -1:
                    # 找到匹配的循环结束，成对删除
                    loop_end_desc = self.get_step_info(self.execution_steps[loop_end_index])['description']
                    
                    # 先删除后面的（索引大的）
                    self.execution_steps.pop(loop_end_index)
                    # 再删除前面的（索引小的）  
                    self.execution_steps.pop(position)
                    
                    # 重新编号所有步骤
                    self.renumber_all_steps()
                    
                    # 刷新列表
                    self.refresh_execution_list()
                    
                    # 显示状态
                    self.update_status(f"已删除循环块: {step_desc} 和 {loop_end_desc}")
                    return
                else:
                    # 没有找到匹配的循环结束，单独删除
                    self.execution_steps.pop(position)
                    self.update_status(f"已删除步骤: {step_desc} (警告: 未找到匹配的循环结束)")
                    
            elif step_type == 'loop_end':
                # 删除循环结束，同时删除对应的循环开始
                loop_start_index = self.find_matching_loop_start_index(position)
                if loop_start_index != -1:
                    # 找到匹配的循环开始，成对删除
                    loop_start_desc = self.get_step_info(self.execution_steps[loop_start_index])['description']
                    
                    # 先删除后面的（索引大的）
                    self.execution_steps.pop(position)
                    # 再删除前面的（索引小的）
                    self.execution_steps.pop(loop_start_index)
                    
                    # 重新编号所有步骤
                    self.renumber_all_steps()
                    
                    # 刷新列表
                    self.refresh_execution_list()
                    
                    # 显示状态
                    self.update_status(f"已删除循环块: {loop_start_desc} 和 {step_desc}")
                    return
                else:
                    # 没有找到匹配的循环开始，单独删除
                    self.execution_steps.pop(position)
                    self.update_status(f"已删除步骤: {step_desc} (警告: 未找到匹配的循环开始)")
                    
            else:
                # 非循环步骤，正常删除
                self.execution_steps.pop(position)
                self.update_status(f"已删除步骤: {step_desc}")
            
            # 重新编号所有步骤
            self.renumber_all_steps()
            
            # 刷新列表
            self.refresh_execution_list()
    
    def copy_step(self, step_index):
        """复制步骤到剪贴板"""
        if 0 <= step_index < len(self.execution_steps):
            step = self.execution_steps[step_index]
            # 深度复制步骤数据
            import copy
            self.clipboard_step = copy.deepcopy(step)
            
            # 获取步骤信息显示状态
            step_info = self.get_step_info(step)
            self.update_status(f"已复制步骤: {step_info['description']}")
    
    def paste_step(self, position):
        """在指定位置粘贴步骤"""
        if self.clipboard_step is None:
            self.update_status("剪贴板为空，无法粘贴")
            return
        
        # 深度复制剪贴板中的步骤
        import copy
        new_step = copy.deepcopy(self.clipboard_step)
        
        # 在指定位置插入步骤
        self.execution_steps.insert(position, new_step)
        
        # 重新编号所有步骤
        self.renumber_all_steps()
        
        # 刷新列表
        self.refresh_execution_list()
        
        # 显示状态
        step_info = self.get_step_info(new_step)
        self.update_status(f"已在位置 {position + 1} 粘贴: {step_info['description']}")
    
    def clear_clipboard(self):
        """清空剪贴板"""
        if self.clipboard_step is not None:
            step_info = self.get_step_info(self.clipboard_step)
            self.clipboard_step = None
            self.update_status(f"已清空剪贴板: {step_info['description']}")
        else:
            self.update_status("剪贴板已经是空的")
    
    def on_copy_shortcut(self, event):
        """处理Ctrl+C快捷键复制"""
        selection = self.exec_tree.selection()
        if selection:
            item = selection[0]
            step_num = int(self.exec_tree.item(item)['values'][1])  # 步骤列现在是第2列
            
            # 找到对应的步骤索引
            for i, step in enumerate(self.execution_steps):
                step_info = self.get_step_info(step)
                if step_info['step'] == step_num:
                    self.copy_step(i)
                    break
    
    def on_paste_shortcut(self, event):
        """处理Ctrl+V快捷键粘贴"""
        selection = self.exec_tree.selection()
        if selection:
            # 粘贴到选中项目之前
            item = selection[0]
            step_num = int(self.exec_tree.item(item)['values'][1])  # 步骤列现在是第2列
            
            # 找到对应的步骤索引
            for i, step in enumerate(self.execution_steps):
                step_info = self.get_step_info(step)
                if step_info['step'] == step_num:
                    self.paste_step(i)
                    break
        else:
            # 如果没有选中任何项目，粘贴到列表末尾
            self.paste_step(len(self.execution_steps))
    
    def renumber_all_steps(self):
        """重新编号所有步骤"""
        for i, step in enumerate(self.execution_steps):
            self.update_step_info(step, step_num=i + 1)
        
        # 更新计数器
        self.step_counter = len(self.execution_steps)
    
    def create_item_detection_dialog(self, current_params=None):
        """创建物品检测对话框"""
        is_edit_mode = current_params is not None
        title = "编辑物品检测" if is_edit_mode else "物品检测设置"
        
        dialog = tk.Toplevel(self.edit_window)
        dialog.title(f"🔍 {title}")
        dialog.geometry("500x500")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 250
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 250
        dialog.geometry(f"500x500+{x}+{y}")
        
        # 标题
        title_label = tk.Label(dialog, text="🔍 物品检测设置", 
                              font=("Microsoft YaHei", 16, "bold"),
                              bg="#f0f0f0", fg="#2c3e50")
        title_label.pack(pady=(20, 10))
        
        subtitle_label = tk.Label(dialog, text="检测鼠标位置是否存在物品",
                                 font=("Microsoft YaHei", 10),
                                 bg="#f0f0f0", fg="#7f8c8d")
        subtitle_label.pack(pady=(0, 20))
        
        # 功能说明
        desc_frame = tk.LabelFrame(dialog, text="📋 功能说明", 
                                  font=("Microsoft YaHei", 10, "bold"),
                                  bg="#f0f0f0", padx=20, pady=10)
        desc_frame.pack(fill=tk.X, padx=20, pady=(0, 15))
        
        desc_text = """① 清空系统剪切板
② 按下 Ctrl+Alt+C 获取物品信息
③ 检查剪切板是否有物品数据
④ 根据检测结果执行相应操作"""
        
        desc_label = tk.Label(desc_frame, text=desc_text, 
                             font=("Microsoft YaHei", 10),
                             bg="#f0f0f0", fg="#34495e",
                             justify=tk.LEFT)
        desc_label.pack(anchor=tk.W, pady=5)
        
        # 执行逻辑
        logic_frame = tk.LabelFrame(dialog, text="执行逻辑", 
                                   font=("Microsoft YaHei", 10, "bold"),
                                   bg="#f0f0f0", padx=20, pady=10)
        logic_frame.pack(fill=tk.X, padx=20, pady=(0, 15))
        
        logic_text = """✓ 检测到物品：继续执行后续步骤
⏭ 未检测到物品：跳过当前步骤，进入下一次循环

💡 物品检测用于自动跳过空位置，提高任务执行效率"""
        
        logic_label = tk.Label(logic_frame, text=logic_text, 
                              font=("Microsoft YaHei", 10),
                              bg="#f0f0f0", fg="#34495e",
                              justify=tk.LEFT)
        logic_label.pack(anchor=tk.W, pady=5)
        
        result = [None]
        
        def confirm():
            if is_edit_mode:
                result[0] = {
                    'params': {},
                    'description': '物品检测 (无物品时跳过当前步骤)'
                }
            else:
                result[0] = {
                    'step': self.step_counter,
                    'type': 'item_detection',
                    'params': {},
                    'description': '物品检测 (无物品时跳过当前步骤)'
                }
            dialog.destroy()
        
        # 按钮区域 - 使用最简单的方式
        button_frame = tk.Frame(dialog, bg="#f0f0f0")
        button_frame.pack(fill=tk.X, pady=30, padx=20)
        
        # 确定按钮
        confirm_btn = tk.Button(button_frame, 
                               text="✓ 确定", 
                               command=confirm,
                               font=('Microsoft YaHei', 10, 'bold'),
                               bg="#3498db", fg="white",
                               width=12, height=2,
                               relief=tk.RAISED)
        confirm_btn.pack(side=tk.RIGHT, padx=(10, 0))
        
        # 取消按钮
        cancel_btn = tk.Button(button_frame, 
                              text="✕ 取消", 
                              command=dialog.destroy,
                              font=('Microsoft YaHei', 10),
                              bg="#95a5a6", fg="white", 
                              width=12, height=2,
                              relief=tk.RAISED)
        cancel_btn.pack(side=tk.RIGHT, padx=(0, 10))
        
        # 绑定快捷键
        dialog.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())
        
        # 焦点设置
        confirm_btn.focus_set()
        
        dialog.wait_window()
        return result[0]
    
    def create_move_cell_dialog(self, current_params=None):
        """创建移动单元格设置对话框"""
        is_edit_mode = current_params is not None
        title = "编辑移动单元格" if is_edit_mode else "移动单元格设置"
        
        dialog = tk.Toplevel(self.edit_window)
        size = "450x440"
        dialog.title(title)
        dialog.geometry(size)
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 225
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 220
        dialog.geometry(f"{size}+{x}+{y}")
        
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
        
        # 设置焦点
        rows_entry.focus()
        rows_entry.select_range(0, tk.END)
        
        dialog.wait_window()
        return result[0]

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
    
    def update_bag_preview(self):
        """更新背包预览"""
        if not hasattr(self, 'bag_preview_canvas'):
            return
            
        # 清空画布
        self.bag_preview_canvas.delete("all")
        
        # 获取背包配置
        try:
            cell_size = int(self.edit_cell_size_var.get())
            width = int(self.edit_bag_width_var.get())
            height = int(self.edit_bag_height_var.get())
        except (ValueError, AttributeError):
            cell_size, width, height = 30, 12, 5
        
        # 计算预览缩放比例
        canvas_width = 240
        canvas_height = 100
        
        # 计算实际背包大小
        bag_width = width * cell_size
        bag_height = height * cell_size
        
        # 计算缩放比例
        scale_x = canvas_width / bag_width if bag_width > 0 else 1
        scale_y = canvas_height / bag_height if bag_height > 0 else 1
        scale = min(scale_x, scale_y, 1.0)  # 不放大，只缩小
        
        # 计算预览格子大小
        preview_cell_size = max(int(cell_size * scale), 8)  # 最小8像素
        
        # 计算起始位置（居中）
        total_width = width * preview_cell_size
        total_height = height * preview_cell_size
        start_x = (canvas_width - total_width) // 2
        start_y = (canvas_height - total_height) // 2
        
        # 绘制网格
        for row in range(height):
            for col in range(width):
                x1 = start_x + col * preview_cell_size
                y1 = start_y + row * preview_cell_size
                x2 = x1 + preview_cell_size
                y2 = y1 + preview_cell_size
                
                # 检查是否为选中的起始位置
                is_selected = (hasattr(self, 'selected_start_position') and 
                             self.selected_start_position and 
                             self.selected_start_position[0] == row and 
                             self.selected_start_position[1] == col)
                
                # 绘制格子
                fill_color = "#4CAF50" if is_selected else "#f8f9fa"  # 选中时为绿色
                outline_color = "#2E7D32" if is_selected else "#cccccc"  # 选中时为深绿色边框
                
                self.bag_preview_canvas.create_rectangle(
                    x1, y1, x2, y2,
                    outline=outline_color,
                    fill=fill_color,
                    width=2 if is_selected else 1,
                    tags=f"cell_{row}_{col}"
                )
                
                # 添加格子编号（如果格子足够大）
                if preview_cell_size >= 16:
                    cell_num = col * height + row + 1
                    text_color = "#FFFFFF" if is_selected else "#666666"  # 选中时文字为白色
                    font_weight = "bold" if is_selected else "normal"
                    
                    self.bag_preview_canvas.create_text(
                        x1 + preview_cell_size // 2,
                        y1 + preview_cell_size // 2,
                        text=str(cell_num),
                        font=("Arial", max(8, preview_cell_size // 3), font_weight),
                        fill=text_color
                    )
        
        # 存储预览参数供点击事件使用
        self.preview_params = {
            'start_x': start_x,
            'start_y': start_y,
            'cell_size': preview_cell_size,
            'width': width,
            'height': height
        }
    
    def on_bag_preview_click(self, event):
        """背包预览点击事件 - 设置背包操作起始位置"""
        if not hasattr(self, 'preview_params'):
            return
        
        params = self.preview_params
        
        # 计算点击的格子位置
        rel_x = event.x - params['start_x']
        rel_y = event.y - params['start_y']
        
        if rel_x < 0 or rel_y < 0:
            return
        
        col = rel_x // params['cell_size']
        row = rel_y // params['cell_size']
        
        if col >= params['width'] or row >= params['height']:
            return
        
        # 计算背包位置编号
        position = col * params['height'] + row + 1
        
        # 设置选中的起始位置
        self.selected_start_position = (row, col)
        
        # 更新背包预览显示
        self.update_bag_preview()
        
        # 更新任务的背包起始位置配置
        if hasattr(self, 'current_edit_task') and self.current_edit_task:
            # 更新任务的背包起始位置
            self.current_edit_task.start_position = (row, col)
            
            # 更新起始位置标签显示
            if hasattr(self, 'start_position_label'):
                self.start_position_label.config(text=f"当前起始位置: 第{position}格 (第{row+1}行第{col+1}列)")
            
            self.update_status(f"已设置背包操作起始位置: 第{position}格 (第{row+1}行第{col+1}列)")
        else:
            self.update_status("⚠ 当前没有编辑中的任务")
    
    def update_start_position_label(self):
        """更新起始位置标签显示"""
        if not hasattr(self, 'start_position_label'):
            return
            
        if self.selected_start_position:
            row, col = self.selected_start_position
            try:
                height = int(self.edit_bag_height_var.get())
                position = col * height + row + 1
                self.start_position_label.config(text=f"当前起始位置: 第{position}格 (第{row+1}行第{col+1}列)")
            except (ValueError, AttributeError):
                self.start_position_label.config(text=f"当前起始位置: 第{row+1}行第{col+1}列")
        else:
            self.start_position_label.config(text="当前起始位置: 未设置")
    
    def reset_start_position(self):
        """重置起始位置"""
        self.selected_start_position = None
        
        # 更新任务的起始位置
        if hasattr(self, 'current_edit_task') and self.current_edit_task:
            self.current_edit_task.start_position = None
        
        # 更新显示
        self.update_bag_preview()
        self.update_start_position_label()
        self.update_status("已重置背包操作起始位置")
    
    def update_task_statistics(self):
        """更新任务统计信息"""
        if not hasattr(self, 'stats_steps_label'):
            return
        
        total_steps = len(self.execution_steps)
        delay_steps = 0
        click_steps = 0
        loop_steps = 0
        
        for step in self.execution_steps:
            step_info = self.get_step_info(step)
            step_type = step_info.get('type', '')
            
            if step_type == 'delay':
                delay_steps += 1
            elif step_type in ['click', 'mouse_move']:
                click_steps += 1
            elif step_type in ['loop_start', 'loop_end']:
                loop_steps += 1
        
        # 更新统计标签
        self.stats_steps_label.config(text=f"总步骤: {total_steps}")
        self.stats_delays_label.config(text=f"延迟步骤: {delay_steps}")
        self.stats_clicks_label.config(text=f"点击步骤: {click_steps}")
        self.stats_loops_label.config(text=f"循环步骤: {loop_steps}")
    
    
    def format_params_for_display(self, step_type, params):
        """格式化参数用于显示"""
        if step_type == 'delay':
            delay_ms = params.get('delay_ms', params.get('delay', 0) * 1000)
            return f"{int(delay_ms)}ms"
        elif step_type == 'mouse_move':
            if params.get('type') == 'coordinate':
                return f"({params.get('x', 0)}, {params.get('y', 0)})"
            else:
                item_name = params.get('item_name', '')
                return self.truncate_text(item_name, 15)
        elif step_type == 'click':
            return params.get('click_type', '')
        elif step_type == 'keyboard':
            action = params.get('action', '')
            key = params.get('key', '')
            return f"{action}: {key.upper()}"
        elif step_type == 'loop_start':
            loop_count = params.get('loop_count', 0)
            interval = params.get('interval', 0)
            count_desc = "无限次" if loop_count == 0 else f"{loop_count}次"
            return f"{count_desc}, {interval}秒"
        elif step_type == 'loop_end':
            return ""
        elif step_type == 'reforge_item':
            include_affixes = params.get('include_affixes', [])
            exclude_count = len(params.get('exclude_affixes', []))
            
            if isinstance(include_affixes, dict) and 'condition_groups' in include_affixes:
                # 多条件组格式
                group_count = len(include_affixes.get('condition_groups', []))
                return f"多条件组({group_count}组)"
            elif isinstance(include_affixes, dict):
                # 单条件组新格式：IncludeAffixesParams结构
                and_count = len(include_affixes.get('and_affixes', []))
                or_count = len(include_affixes.get('or_affixes', []))
                return f"AND:{and_count} OR:{or_count} 排除:{exclude_count}"
            else:
                # 简单列表格式
                include_count = len(include_affixes) if isinstance(include_affixes, list) else 0
                return f"包含:{include_count} 排除:{exclude_count}"
        elif step_type == 'backpack_position':
            position = params.get('position', params.get('grid_position', 1))
            row = params.get('row')
            col = params.get('col')
            poe_x = params.get('poe_x')
            poe_y = params.get('poe_y')
            
            if row is not None and col is not None:
                coord_info = f"({row+1},{col+1})"
                if poe_x is not None and poe_y is not None:
                    coord_info += f" POE({poe_x},{poe_y})"
                return f"+{position-1}格 {coord_info} (第{position}格参数)"
            else:
                return f"+{position-1}格 (第{position}格参数)"
        elif step_type == 'item_detection':
            return "检测物品存在"
        elif step_type == 'move_cell':
            rows = params.get('rows', 0)
            cols = params.get('cols', 0)
            if rows == 0 and cols == 0:
                return "移动到上次背包位置(行0 列0)"
            return f"行{rows:+d} 列{cols:+d}"
        elif step_type == 'move_to_bag_index':
            return "移动到当前索引位置"
        else:
            return ""
    
    def calculate_bag_position_coordinates(self, position, row, col):
        """计算背包位置的POE坐标"""
        try:
            # 获取背包配置
            cell_size = int(self.edit_cell_size_var.get())
            
            # 检查是否有背包第一格坐标配置
            if not hasattr(self.task_manager, 'item_coordinates') or "背包第一格" not in self.task_manager.item_coordinates:
                return None
            
            first_pos = self.task_manager.item_coordinates["背包第一格"]
            first_poe_x = first_pos.get('poe_x')
            first_poe_y = first_pos.get('poe_y')
            
            if first_poe_x is None or first_poe_y is None:
                return None
            
            # 计算POE坐标（基于第一格的精准位置）
            poe_x = first_poe_x + col * cell_size
            poe_y = first_poe_y + row * cell_size
            
            return {
                'poe_x': poe_x,
                'poe_y': poe_y
            }
        except (ValueError, AttributeError):
            return None
    
    def delete_backpack_positions(self):
        """删除所有背包位置步骤"""
        if not self.execution_steps:
            self.update_status("执行列表为空")
            return
        
        # 统计背包位置步骤数量
        backpack_steps = []
        for i, step in enumerate(self.execution_steps):
            step_info = self.get_step_info(step)
            if step_info.get('type') == 'backpack_position':
                backpack_steps.append(i)
        
        if not backpack_steps:
            self.update_status("没有找到背包位置步骤")
            return
        
        # 确认删除
        from tkinter import messagebox
        result = messagebox.askyesno(
            "确认删除", 
            f"确定要删除所有 {len(backpack_steps)} 个背包位置步骤吗？",
            parent=self.edit_window
        )
        
        if not result:
            return
        
        # 从后往前删除，避免索引变化
        for i in reversed(backpack_steps):
            del self.execution_steps[i]
        
        # 重新编号步骤
        for i, step in enumerate(self.execution_steps):
            self.update_step_info(step, step_num=i + 1)
        
        # 更新计数器
        self.step_counter = len(self.execution_steps)
        
        # 刷新显示
        self.refresh_execution_list()
        self.update_status(f"已删除 {len(backpack_steps)} 个背包位置步骤")
    
    def delete_selected_backpack_positions(self):
        """删除选中的背包位置步骤"""
        selection = self.exec_tree.selection()
        if not selection:
            self.update_status("请先选择要删除的步骤")
            return
        
        # 获取选中步骤的索引
        selected_indices = []
        backpack_indices = []
        
        for item in selection:
            step_num = int(self.exec_tree.item(item)['values'][1])  # 步骤列现在是第2列
            # 找到对应的步骤索引
            for i, step in enumerate(self.execution_steps):
                step_info = self.get_step_info(step)
                if step_info['step'] == step_num:
                    selected_indices.append(i)
                    if step_info.get('type') == 'backpack_position':
                        backpack_indices.append(i)
                    break
        
        if not backpack_indices:
            self.update_status("选中的步骤中没有背包位置步骤")
            return
        
        # 确认删除
        from tkinter import messagebox
        result = messagebox.askyesno(
            "确认删除", 
            f"确定要删除选中的 {len(backpack_indices)} 个背包位置步骤吗？",
            parent=self.edit_window
        )
        
        if not result:
            return
        
        # 从后往前删除，避免索引变化
        for i in reversed(sorted(backpack_indices)):
            del self.execution_steps[i]
        
        # 重新编号步骤
        for i, step in enumerate(self.execution_steps):
            self.update_step_info(step, step_num=i + 1)
        
        # 更新计数器
        self.step_counter = len(self.execution_steps)
        
        # 刷新显示
        self.refresh_execution_list()
        self.update_status(f"已删除 {len(backpack_indices)} 个背包位置步骤")
    
    def get_collect_hotkey_display(self):
        """获取采集快捷键的显示文本"""
        try:
            # 从主程序的应用设置中获取采集快捷键
            if hasattr(self, 'task_manager') and hasattr(self.task_manager, 'app_settings'):
                collect_hotkey = self.task_manager.app_settings.get('collect_hotkey', '')
                if collect_hotkey:
                    return collect_hotkey.upper()
            return None
        except Exception as e:
            return None
    
    def start_mouse_coordinate_update(self):
        """启动鼠标坐标实时更新"""
        # 延迟100毫秒后开始更新，确保窗口完全加载
        if hasattr(self, 'edit_window'):
            self.edit_window.after(100, self.update_mouse_coordinates)
    
    def update_mouse_coordinates(self):
        """更新当前鼠标坐标显示（相对于游戏窗口客户区）"""
        try:
            # 检查必要的属性是否存在
            if not hasattr(self, 'current_mouse_coord_var'):
                return
                
            # 获取鼠标位置
            import pyautogui
            screen_x, screen_y = pyautogui.position()
            
            coord_text = "(无窗口)"
            
            if (hasattr(self, 'task_manager') and 
                hasattr(self.task_manager, 'window_manager') and 
                self.task_manager.window_manager):
                
                window_manager = self.task_manager.window_manager
                
                # 确保找到POE窗口
                if not window_manager.poe_hwnd:
                    window_manager.find_poe_window()
                
                if window_manager.poe_hwnd:
                    try:
                        # 获取窗口客户区位置（与主页面相同的方法）
                        client_rect = window_manager.get_client_rect(window_manager.poe_hwnd)
                        if client_rect:
                            client_x, client_y, client_width, client_height = client_rect
                            
                            # 计算相对于客户区的坐标
                            relative_x = screen_x - client_x
                            relative_y = screen_y - client_y
                            
                            coord_text = f"({relative_x}, {relative_y})"
                        else:
                            coord_text = "(客户区错误)"
                    except Exception:
                        coord_text = "(计算失败)"
                else:
                    coord_text = "(未找到POE)"
                    
            self.current_mouse_coord_var.set(coord_text)
                
        except Exception:
            if hasattr(self, 'current_mouse_coord_var'):
                self.current_mouse_coord_var.set("(获取失败)")
        
        # 每100毫秒更新一次
        try:
            if hasattr(self, 'edit_window') and self.edit_window and self.edit_window.winfo_exists():
                self.edit_window.after(100, self.update_mouse_coordinates)
        except Exception:
            pass  # 窗口已关闭，停止更新
    
