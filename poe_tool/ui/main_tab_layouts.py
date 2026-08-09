# -*- coding: utf-8 -*-
"""UIComponents 提取的界面职责。"""

import tkinter as tk
from tkinter import ttk

from poe_tool.infrastructure.lazy_module import LazyModule
from poe_tool.version import SHOW_FLOW_TAB


keyboard = LazyModule("keyboard")


class MainTabLayoutsMixin:
    def create_main_widgets(self):
        """创建主要界面组件"""
        # 配置根窗口的网格权重，确保界面能正确填充
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        
        # 给根窗口添加点击事件，点击空白处时让快捷键输入框失去焦点
        self.root.bind('<Button-1>', self.on_root_click)
        
        # 创建Tab控件
        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5, pady=5)
        
        # 给notebook也添加点击事件
        self.notebook.bind('<Button-1>', self.on_root_click)
        
        # 绑定tab切换事件，防止自动聚焦到快捷键输入框
        self.notebook.bind('<<NotebookTabChanged>>', self.on_tab_changed)
        
        # 创建各个Tab页面
        self.create_automation_tab()
        self.create_reforge_tab()
        self.create_settings_tab()
        
        # 根据配置决定是否显示流程tab
        if SHOW_FLOW_TAB:
            self.create_experimental_tab()
        
        # 创建状态栏
        self.create_status_bar()
        
        # 给所有容器添加点击事件
        self.bind_click_events_to_all_widgets()
    
    def create_automation_tab(self):
        """创建主页Tab页"""
        automation_frame = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(automation_frame, text="主页")
        
        # 左键连续点击控制
        left_click_frame = ttk.LabelFrame(automation_frame, text="左键连点(Ctrl+左键)", padding="10")
        left_click_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 左键快捷键设置
        ttk.Label(left_click_frame, text="快捷键:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.left_hotkey_var = tk.StringVar(value="F1")
        self.left_hotkey_entry = ttk.Entry(left_click_frame, textvariable=self.left_hotkey_var, width=10, takefocus=False)
        self.left_hotkey_entry.grid(row=0, column=1, padx=(0, 10))
        self.left_hotkey_entry.bind('<FocusIn>', lambda e: self.on_hotkey_entry_focus_in(e, self.left_hotkey_var, self.left_hotkey_entry))
        self.left_hotkey_entry.bind('<FocusOut>', lambda e: self.stop_hotkey_capture())
        self.left_hotkey_entry.bind('<KeyPress>', lambda e: "break")  # 阻止正常键盘输入
        self.left_hotkey_entry.bind('<Escape>', lambda e: self.handle_entry_escape(self.left_hotkey_entry))
        self.left_hotkey_entry.bind('<Button-1>', lambda e: self.start_hotkey_capture(self.left_hotkey_var, self.left_hotkey_entry))
        
        
        # 左键点击间隔设置
        ttk.Label(left_click_frame, text="点击间隔(毫秒):").grid(row=0, column=2, sticky=tk.W, padx=(10, 5))
        self.left_click_interval_var = tk.StringVar(value="20")
        self.left_click_interval_spinbox = ttk.Spinbox(left_click_frame, from_=10, to=5000, increment=10,
                                                      textvariable=self.left_click_interval_var, width=8)
        self.left_click_interval_spinbox.grid(row=0, column=3, padx=(0, 10))
        
        # 左键状态显示
        ttk.Label(left_click_frame, text="状态:").grid(row=1, column=0, sticky=tk.W, pady=(10, 0))
        self.left_hotkey_status_var = tk.StringVar(value="未设置")
        ttk.Label(left_click_frame, textvariable=self.left_hotkey_status_var, foreground="blue").grid(row=1, column=1, columnspan=2, sticky=tk.W, pady=(10, 0))
        
        # 右键连续点击控制
        right_click_frame = ttk.LabelFrame(automation_frame, text="右键连点", padding="10")
        right_click_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 右键快捷键设置
        ttk.Label(right_click_frame, text="快捷键:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.right_hotkey_var = tk.StringVar(value="F2")
        self.right_hotkey_entry = ttk.Entry(right_click_frame, textvariable=self.right_hotkey_var, width=10, takefocus=False)
        self.right_hotkey_entry.grid(row=0, column=1, padx=(0, 10))
        self.right_hotkey_entry.bind('<FocusIn>', lambda e: self.on_hotkey_entry_focus_in(e, self.right_hotkey_var, self.right_hotkey_entry))
        self.right_hotkey_entry.bind('<FocusOut>', lambda e: self.stop_hotkey_capture())
        self.right_hotkey_entry.bind('<KeyPress>', lambda e: "break")
        self.right_hotkey_entry.bind('<Escape>', lambda e: self.handle_entry_escape(self.right_hotkey_entry))
        self.right_hotkey_entry.bind('<Button-1>', lambda e: self.start_hotkey_capture(self.right_hotkey_var, self.right_hotkey_entry))
        
        
        # 右键点击间隔设置
        ttk.Label(right_click_frame, text="点击间隔(毫秒):").grid(row=0, column=2, sticky=tk.W, padx=(10, 5))
        self.right_click_interval_var = tk.StringVar(value="20")
        self.right_click_interval_spinbox = ttk.Spinbox(right_click_frame, from_=10, to=5000, increment=10,
                                                       textvariable=self.right_click_interval_var, width=8)
        self.right_click_interval_spinbox.grid(row=0, column=3, padx=(0, 10))
        
        # 右键状态显示
        ttk.Label(right_click_frame, text="状态:").grid(row=1, column=0, sticky=tk.W, pady=(10, 0))
        self.right_hotkey_status_var = tk.StringVar(value="未设置")
        ttk.Label(right_click_frame, textvariable=self.right_hotkey_status_var, foreground="blue").grid(row=1, column=1, columnspan=2, sticky=tk.W, pady=(10, 0))
        
        # 定时任务控制
        self.create_task_control(automation_frame)
        
        # 配置网格权重
        automation_frame.columnconfigure(0, weight=1)
        automation_frame.columnconfigure(1, weight=1)
        automation_frame.rowconfigure(2, weight=1)  # 让定时任务框架能填充空间
    
    def create_task_control(self, parent):
        """创建定时任务控制界面"""
        task_frame = ttk.LabelFrame(parent, text="定时任务", padding="10")
        task_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10), ipady=5)
        
        # 任务创建区域
        create_frame = ttk.Frame(task_frame)
        create_frame.grid(row=0, column=0, columnspan=4, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(create_frame, text="按键:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.task_key_var = tk.StringVar()
        self.task_key_entry = ttk.Entry(create_frame, textvariable=self.task_key_var, width=15)
        self.task_key_entry.grid(row=0, column=1, padx=(0, 10))
        
        ttk.Label(create_frame, text="间隔(毫秒):").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
        self.task_interval_var = tk.StringVar(value="100")
        self.task_interval_entry = ttk.Entry(create_frame, textvariable=self.task_interval_var, width=10)
        self.task_interval_entry.grid(row=0, column=3, padx=(0, 10))
        
        ttk.Label(create_frame, text="默认激活:").grid(row=0, column=4, sticky=tk.W, padx=(0, 5))
        self.task_active_var = tk.BooleanVar(value=True)
        self.task_active_check = ttk.Checkbutton(create_frame, variable=self.task_active_var)
        self.task_active_check.grid(row=0, column=5, padx=(0, 10))
        
        ttk.Button(create_frame, text="添加任务", command=self.callbacks['add_task']).grid(row=0, column=6, padx=5)
        
        # 任务列表区域 - 增强填充效果
        list_frame = ttk.LabelFrame(task_frame, text="📋 定时任务列表", padding="12")
        list_frame.grid(row=1, column=0, columnspan=4, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 5))
        
        # 配置列表框架的网格权重，使其能够填充空间
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        
        # 创建Treeview显示任务列表 - 美化设计并增加高度
        columns = ('ID', '按键', '间隔', '激活', '状态')
        self.task_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=12)
        
        # 设置美化的列标题和宽度
        self.task_tree.heading('ID', text='🆔 ID', anchor='center')
        self.task_tree.heading('按键', text='⌨ 按键', anchor='center')
        self.task_tree.heading('间隔', text='⏱️ 间隔(ms)', anchor='center')
        self.task_tree.heading('激活', text='✅ 激活', anchor='center')
        self.task_tree.heading('状态', text='📊 状态', anchor='center')
        
        # 优化列宽度分配，增加总宽度利用率
        self.task_tree.column('ID', width=80, minwidth=50, anchor='center')
        self.task_tree.column('按键', width=120, minwidth=80, anchor='center')
        self.task_tree.column('间隔', width=120, minwidth=80, anchor='center')
        self.task_tree.column('激活', width=100, minwidth=60, anchor='center')
        self.task_tree.column('状态', width=120, minwidth=80, anchor='center')
        
        self.task_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 绑定双击事件
        self.task_tree.bind('<Double-1>', self.callbacks['toggle_task_active_state'])
        
        # 绑定左键点击事件，用于取消选中
        self.task_tree.bind('<Button-1>', self.on_task_tree_click)
        
        # 滚动条
        task_scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.task_tree.yview)
        task_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.task_tree.configure(yscrollcommand=task_scrollbar.set)
        
        # 任务操作按钮
        button_frame = ttk.Frame(task_frame)
        button_frame.grid(row=2, column=0, columnspan=4, pady=(5, 0))
        
        ttk.Button(button_frame, text="删除选中", command=self.callbacks['delete_selected_task']).grid(row=0, column=0, padx=5)
        ttk.Button(button_frame, text="清空所有", command=self.callbacks['clear_all_tasks']).grid(row=0, column=1, padx=5)
        
        # 快捷键控制区域 - 紧凑布局
        hotkey_control_frame = ttk.LabelFrame(task_frame, text="⌨️ 快捷键控制", padding="10")
        hotkey_control_frame.grid(row=3, column=0, columnspan=4, sticky=(tk.W, tk.E), pady=(8, 0))
        
        ttk.Label(hotkey_control_frame, text="快捷键:", font=("Microsoft YaHei", 9)).grid(row=0, column=0, sticky=tk.W, padx=(0, 8))
        self.task_control_hotkey_var = tk.StringVar()
        self.task_control_hotkey_entry = ttk.Entry(hotkey_control_frame, textvariable=self.task_control_hotkey_var, 
                                                  width=12, font=("Arial", 9), takefocus=False)
        self.task_control_hotkey_entry.grid(row=0, column=1, padx=(0, 10))
        self.task_control_hotkey_entry.bind('<FocusIn>', lambda e: self.on_hotkey_entry_focus_in(e, self.task_control_hotkey_var, self.task_control_hotkey_entry))
        self.task_control_hotkey_entry.bind('<FocusOut>', lambda e: self.stop_hotkey_capture())
        self.task_control_hotkey_entry.bind('<KeyPress>', lambda e: "break")
        self.task_control_hotkey_entry.bind('<Escape>', lambda e: self.handle_entry_escape(self.task_control_hotkey_entry))
        self.task_control_hotkey_entry.bind('<Button-1>', lambda e: self.start_hotkey_capture(self.task_control_hotkey_var, self.task_control_hotkey_entry))
        
        
        # 紧凑的状态显示
        ttk.Label(hotkey_control_frame, text="状态:", font=("Microsoft YaHei", 9)).grid(row=0, column=2, sticky=tk.W, padx=(10, 5))
        self.task_control_hotkey_status_var = tk.StringVar(value="未设置")
        ttk.Label(hotkey_control_frame, textvariable=self.task_control_hotkey_status_var, 
                 foreground="green", font=("Microsoft YaHei", 9, "bold")).grid(row=0, column=3, sticky=tk.W)
        
        # 配置定时任务框架的网格权重
        task_frame.columnconfigure(0, weight=1)
        task_frame.rowconfigure(1, weight=1)  # 让任务列表框架能填充空间
    
    def create_reforge_tab(self):
        """创建自动化功能Tab页"""
        reforge_frame = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(reforge_frame, text="自动化功能")
        
        # 创建子Tab控件
        self.reforge_notebook = ttk.Notebook(reforge_frame)
        self.reforge_notebook.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5, pady=5)
        
        # 创建子Tab页面
        self.create_item_reforge_tab()
        self.create_currency_settings_tab()
        
        # 配置网格权重
        reforge_frame.columnconfigure(0, weight=1)
        reforge_frame.rowconfigure(0, weight=1)
    
