# -*- coding: utf-8 -*-
"""UIComponents 进一步拆分的视图职责。"""

import tkinter as tk
from tkinter import ttk

from poe_tool.infrastructure.lazy_module import LazyModule
from poe_tool.version import get_version_info, get_version_string


keyboard = LazyModule("keyboard")


class SettingsTabLayoutsMixin:
    def create_settings_tab(self):
        """创建设置Tab页"""
        settings_frame = ttk.Frame(self.notebook, padding="15")
        self.notebook.add(settings_frame, text="设置")
        
        # 创建主容器，使用两列布局
        main_container = ttk.Frame(settings_frame)
        main_container.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 左列 - 应用设置
        left_column = ttk.Frame(main_container)
        left_column.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 10))
        
        # 应用设置区域
        app_frame = ttk.LabelFrame(left_column, text="🔧 应用设置", padding="15")
        app_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        
        # 程序状态
        status_frame = ttk.Frame(app_frame)
        status_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        ttk.Label(status_frame, text="程序状态:", font=("Microsoft YaHei", 9)).grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.app_status_var = tk.StringVar(value="已就绪")
        status_label = ttk.Label(status_frame, textvariable=self.app_status_var, foreground="green", font=("Microsoft YaHei", 9, "bold"))
        status_label.grid(row=0, column=1, sticky=tk.W)
        
        # 任务启动延迟设置
        delay_frame = ttk.Frame(app_frame)
        delay_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        ttk.Label(delay_frame, text="任务启动延迟:", font=("Microsoft YaHei", 9)).grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.task_startup_delay_var = tk.StringVar(value="500")
        self.task_startup_delay_spinbox = ttk.Spinbox(delay_frame, from_=0, to=5000, increment=100,
                                                     textvariable=self.task_startup_delay_var, width=10,
                                                     command=self.callbacks.get('update_startup_delay', lambda: None))
        self.task_startup_delay_spinbox.grid(row=0, column=1, padx=(0, 5))
        ttk.Label(delay_frame, text="毫秒", font=("Microsoft YaHei", 9)).grid(row=0, column=2, sticky=tk.W)
        self.task_startup_delay_var.trace_add('write', lambda *args: self.callbacks.get('update_startup_delay', lambda: None)())

        # 定时任务 POE 前台限制
        timing_guard_frame = ttk.Frame(app_frame)
        timing_guard_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        self.timing_task_requires_poe_foreground_var = tk.BooleanVar(value=True)
        self.timing_task_poe_guard_check = ttk.Checkbutton(
            timing_guard_frame,
            text="定时任务仅在 POE 窗口前台时运行",
            variable=self.timing_task_requires_poe_foreground_var,
            command=self.callbacks.get('toggle_timing_task_poe_guard', lambda: None),
        )
        self.timing_task_poe_guard_check.grid(row=0, column=0, sticky=tk.W)
        ttk.Label(
            timing_guard_frame,
            text="关闭后，定时任务会向当前前台程序发送按键，即使 POE 未启动。",
            foreground="#b36b00",
            font=("Microsoft YaHei", 8),
            wraplength=330,
            justify=tk.LEFT,
        ).grid(row=1, column=0, sticky=tk.W, padx=(20, 0), pady=(2, 0))
        
        # 窗口置顶设置
        topmost_frame = ttk.Frame(app_frame)
        topmost_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        self.window_topmost_var = tk.BooleanVar(value=False)
        self.window_topmost_check = ttk.Checkbutton(topmost_frame, text="保持窗口在最前", 
                                                   variable=self.window_topmost_var,
                                                   command=self.callbacks.get('toggle_window_topmost', lambda: None))
        self.window_topmost_check.grid(row=0, column=0, sticky=tk.W)
        
        # 任务窗口面板显示设置
        task_panel_frame = ttk.Frame(app_frame)
        task_panel_frame.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        self.show_task_panel_var = tk.BooleanVar(value=True)
        self.show_task_panel_check = ttk.Checkbutton(task_panel_frame, text="显示任务窗口面板", 
                                                    variable=self.show_task_panel_var,
                                                    command=self.callbacks.get('toggle_task_panel', lambda: None))
        self.show_task_panel_check.grid(row=0, column=0, sticky=tk.W)
        
        # 采集快捷键设置
        collect_frame = ttk.LabelFrame(left_column, text="⚡ 采集快捷键", padding="15")
        collect_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        
        # 采集快捷键设置
        collect_hotkey_container = ttk.Frame(collect_frame)
        collect_hotkey_container.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(collect_hotkey_container, text="快捷键:", font=("Microsoft YaHei", 9)).grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.collect_hotkey_var = tk.StringVar()
        self.collect_hotkey_entry = ttk.Entry(collect_hotkey_container, textvariable=self.collect_hotkey_var, 
                                            width=15, font=("Arial", 9), takefocus=False)
        self.collect_hotkey_entry.grid(row=0, column=1, padx=(0, 10))
        self.collect_hotkey_entry.bind('<FocusIn>', lambda e: self.on_hotkey_entry_focus_in(e, self.collect_hotkey_var, self.collect_hotkey_entry))
        self.collect_hotkey_entry.bind('<FocusOut>', lambda e: self.stop_hotkey_capture())
        self.collect_hotkey_entry.bind('<KeyPress>', lambda e: "break")
        self.collect_hotkey_entry.bind('<Escape>', lambda e: self.handle_entry_escape(self.collect_hotkey_entry))
        self.collect_hotkey_entry.bind('<Button-1>', lambda e: self.start_hotkey_capture(self.collect_hotkey_var, self.collect_hotkey_entry))
        
        # 采集快捷键状态显示
        ttk.Label(collect_hotkey_container, text="状态:", font=("Microsoft YaHei", 9)).grid(row=1, column=0, sticky=tk.W, padx=(0, 10), pady=(5, 0))
        self.collect_hotkey_status_var = tk.StringVar(value="未设置")
        ttk.Label(collect_hotkey_container, textvariable=self.collect_hotkey_status_var, 
                 foreground="green", font=("Microsoft YaHei", 9, "bold")).grid(row=1, column=1, sticky=tk.W, pady=(5, 0))
        
        # 功能说明
        ttk.Label(collect_hotkey_container, text="功能说明:", font=("Microsoft YaHei", 9, "bold")).grid(row=2, column=0, sticky=tk.W, padx=(0, 10), pady=(10, 0))
        ttk.Label(collect_hotkey_container, text="• 在位置设置页面：设置选中物品的坐标\n• 在任务编辑窗口：设置背包第一格坐标", 
                 font=("Microsoft YaHei", 9), foreground="blue", justify=tk.LEFT).grid(row=2, column=1, sticky=tk.W, pady=(10, 0))
        
        # 日志级别设置
        log_frame = ttk.LabelFrame(left_column, text="📋 日志设置", padding="15")
        log_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        
        # 日志级别下拉框
        log_level_container = ttk.Frame(log_frame)
        log_level_container.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(log_level_container, text="日志级别:", font=("Microsoft YaHei", 9)).grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        
        self.log_level_var = tk.StringVar(value="3 - 信息")
        self.log_level_combobox = ttk.Combobox(log_level_container, textvariable=self.log_level_var, 
                                              width=15, state="readonly", font=("Microsoft YaHei", 9))
        
        # 设置下拉框选项
        log_level_options = [
            "0 - 关闭",
            "1 - 错误", 
            "2 - 警告",
            "3 - 信息",
            "4 - 详细"
        ]
        self.log_level_combobox['values'] = log_level_options
        self.log_level_combobox.grid(row=0, column=1, sticky=tk.W)
        
        # 绑定选择变化事件
        self.log_level_combobox.bind('<<ComboboxSelected>>', self.on_log_level_changed)
        
        # 右列 - 版本信息
        right_column = ttk.Frame(main_container)
        right_column.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(10, 0))
        
        # 版本信息区域 - 美化设计
        version_frame = ttk.LabelFrame(right_column, text="ℹ️ 版本信息", padding="20")
        version_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 15))
        
        # 获取版本信息
        version_info = get_version_info()
        
        # 创建版本信息的网格布局
        info_items = [
            ("版本:", get_version_string(), "blue", True),
            ("构建日期:", version_info["build_date"], "black", False),
            ("作者:", version_info["author"], "black", False),
        ]
        
        for i, (label_text, value_text, color, bold) in enumerate(info_items):
            ttk.Label(version_frame, text=label_text, font=("Microsoft YaHei", 9)).grid(
                row=i, column=0, sticky=tk.W, padx=(0, 15), pady=8)
            
            font_style = ("Microsoft YaHei", 9, "bold") if bold else ("Microsoft YaHei", 9)
            ttk.Label(version_frame, text=value_text, font=font_style, foreground=color).grid(
                row=i, column=1, sticky=tk.W, pady=8)
        
        # 描述信息 - 单独一行
        ttk.Label(version_frame, text="描述:", font=("Microsoft YaHei", 9)).grid(
            row=3, column=0, sticky=tk.NW, padx=(0, 15), pady=8)
        desc_label = ttk.Label(version_frame, text=version_info["description"], 
                              wraplength=300, font=("Microsoft YaHei", 9), justify=tk.LEFT)
        desc_label.grid(row=3, column=1, sticky=tk.W, pady=8)
        
        # 配置网格权重
        main_container.columnconfigure(0, weight=1)
        main_container.columnconfigure(1, weight=1)
        main_container.rowconfigure(0, weight=1)
        settings_frame.columnconfigure(0, weight=1)
        settings_frame.rowconfigure(0, weight=1)
        left_column.columnconfigure(0, weight=1)
        right_column.columnconfigure(0, weight=1)
    
    def create_experimental_tab(self):
        """创建流程Tab页"""
        experimental_frame = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(experimental_frame, text="流程")
        
        
        # 流程管理区域
        process_management_frame = ttk.LabelFrame(experimental_frame, text="流程管理", padding="10")
        process_management_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 创建流程按钮
        ttk.Button(process_management_frame, text="创建流程", 
                  command=self.callbacks.get('create_process', lambda: None)).grid(row=0, column=0, padx=5)
        
        # 流程列表区域
        process_list_frame = ttk.LabelFrame(experimental_frame, text="流程列表", padding="10")
        process_list_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        # 创建Treeview显示流程列表
        columns = ('流程名称', '描述', '状态', '修改时间')
        self.process_tree = ttk.Treeview(process_list_frame, columns=columns, show='headings', height=12)
        
        # 设置列标题和宽度
        self.process_tree.heading('流程名称', text='流程名称', anchor='w')
        self.process_tree.heading('描述', text='描述', anchor='w')
        self.process_tree.heading('状态', text='状态', anchor='center')
        self.process_tree.heading('修改时间', text='修改时间', anchor='center')
        
        self.process_tree.column('流程名称', width=150, minwidth=100)
        self.process_tree.column('描述', width=200, minwidth=150)
        self.process_tree.column('状态', width=80, minwidth=60, anchor='center')
        self.process_tree.column('修改时间', width=150, minwidth=120, anchor='center')
        
        self.process_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 滚动条
        process_scrollbar = ttk.Scrollbar(process_list_frame, orient=tk.VERTICAL, command=self.process_tree.yview)
        process_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.process_tree.configure(yscrollcommand=process_scrollbar.set)
        
        # 配置网格权重
        process_list_frame.columnconfigure(0, weight=1)
        process_list_frame.rowconfigure(0, weight=1)
        
        # 配置网格权重
        experimental_frame.columnconfigure(0, weight=1)
        experimental_frame.rowconfigure(1, weight=1)
    
    
    def create_status_bar(self):
        """创建状态栏"""
        self.status_frame = ttk.Frame(self.root)
        self.status_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5, pady=(0, 5))
        
        # 创建状态信息区域
        status_info_frame = ttk.Frame(self.status_frame)
        status_info_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 5))
        
        # POE坐标显示（保留在顶部）
        self.poe_coord_var = tk.StringVar(value="POE坐标: X: -, Y: -")
        poe_coord_label = ttk.Label(status_info_frame, textvariable=self.poe_coord_var, foreground="green")
        poe_coord_label.grid(row=0, column=1, sticky=tk.E, padx=(10, 0))
        
        # 当前状态简要信息
        self.status_var = tk.StringVar(value="程序已启动")
        status_label = ttk.Label(status_info_frame, textvariable=self.status_var, foreground="blue")
        status_label.grid(row=0, column=0, sticky=tk.W)
        
        # 状态信息框权重配置
        status_info_frame.columnconfigure(0, weight=1)
        
        # 创建状态日志区域
        self.log_frame = ttk.LabelFrame(self.status_frame, text="状态日志", padding="5")
        self.log_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(5, 0))
        
        # 创建日志操作按钮框架
        log_buttons_frame = ttk.Frame(self.log_frame)
        log_buttons_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 5))
        
        # 清空日志按钮
        clear_log_btn = ttk.Button(log_buttons_frame, text="清空日志 (Ctrl+L)", command=self.clear_status_log)
        clear_log_btn.grid(row=0, column=0, padx=(0, 5))
        
        # 保存日志按钮
        save_log_btn = ttk.Button(log_buttons_frame, text="保存日志 (Ctrl+S)", command=self.save_status_log)
        save_log_btn.grid(row=0, column=1, padx=(5, 0))
        
        # 创建Text组件用于显示详细日志 
        self.status_text = tk.Text(self.log_frame, height=6, wrap=tk.WORD, font=("Microsoft YaHei", 9), 
                                 bg="#f8f9fa", fg="#212529", selectbackground="#007bff")
        scrollbar = ttk.Scrollbar(self.log_frame, orient="vertical", command=self.status_text.yview)
        self.status_text.configure(yscrollcommand=scrollbar.set)
        
        # 设置文本为只读
        self.status_text.configure(state='disabled')
        
        # 绑定快捷键
        self.status_text.bind('<Control-s>', lambda e: self.save_status_log())
        self.status_text.bind('<Control-l>', lambda e: self.clear_status_log())
        
        self.status_text.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=1, column=1, sticky=(tk.N, tk.S))
        
        # 配置日志区域网格权重
        self.log_frame.columnconfigure(0, weight=1)
        self.log_frame.rowconfigure(1, weight=1)  # 文本区域可伸缩
        
        # 配置状态栏网格权重
        self.status_frame.columnconfigure(0, weight=1)
        self.status_frame.rowconfigure(1, weight=1)
        
        # 配置根窗口的网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=3)  # 主内容区域权重为3
        self.root.rowconfigure(1, weight=1)  # 状态栏区域权重为1
        
        # 添加初始日志
        self.append_status_log("程序已启动")
    
