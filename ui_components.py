# -*- coding: utf-8 -*-
"""
UI组件模块
负责创建和管理用户界面组件
"""
import tkinter as tk
from tkinter import ttk, messagebox
import keyboard
from version import get_version_info, get_version_string, SHOW_FLOW_TAB


class UIComponents:
    """UI组件类，负责创建各种界面组件"""
    
    def __init__(self, root, callbacks):
        self.root = root
        self.callbacks = callbacks
        
        # 快捷键捕获相关
        self.capturing_hotkey = False
        self.current_capture_var = None
        self.current_capture_entry = None
        self.captured_keys = set()
        self.capture_hook = None
        self.original_hotkey_value = None
        
        # 当前运行任务变量
        self.current_running_task_var = tk.StringVar(value="无")
        
        # 创建主界面
        self.create_main_widgets()
    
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
    
    def create_item_reforge_tab(self):
        """创建任务子Tab页"""
        item_frame = ttk.Frame(self.reforge_notebook, padding="10")
        self.reforge_notebook.add(item_frame, text="任务")
        
        
        # 任务列表区域 - 增强填充效果
        list_frame = ttk.LabelFrame(item_frame, text="📋 任务列表", padding="12")
        list_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        # 配置列表框架的网格权重，使其能够填充空间
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        
        # 创建Treeview显示任务列表 - 美化设计并增加高度
        columns = ('任务名称', '描述', '循环次数', '间隔', '分辨率', '状态')
        self.reforge_task_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=16)
        
        # 设置美化的列标题和宽度
        self.reforge_task_tree.heading('任务名称', text='任务名称', anchor='w')
        self.reforge_task_tree.heading('描述', text='描述', anchor='w')
        self.reforge_task_tree.heading('循环次数', text='循环次数', anchor='center')
        self.reforge_task_tree.heading('间隔', text='间隔(秒)', anchor='center')
        self.reforge_task_tree.heading('分辨率', text='分辨率', anchor='center')
        self.reforge_task_tree.heading('状态', text='状态', anchor='center')
        
        # 优化列宽度分配，增加总宽度利用率
        self.reforge_task_tree.column('任务名称', width=180, minwidth=120)
        self.reforge_task_tree.column('描述', width=200, minwidth=100)
        self.reforge_task_tree.column('循环次数', width=80, minwidth=70, anchor='center')
        self.reforge_task_tree.column('间隔', width=80, minwidth=70, anchor='center')
        self.reforge_task_tree.column('分辨率', width=120, minwidth=100, anchor='center')
        self.reforge_task_tree.column('状态', width=80, minwidth=70, anchor='center')
        
        self.reforge_task_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 绑定双击编辑事件
        self.reforge_task_tree.bind('<Double-1>', self.callbacks['edit_reforge_task_double_click'])
        
        # 绑定右键菜单事件
        self.reforge_task_tree.bind('<Button-3>', self.show_reforge_task_context_menu)
        
        # 绑定左键点击事件，用于取消选中
        self.reforge_task_tree.bind('<Button-1>', self.on_reforge_task_tree_click)
        
        # 绑定选择变化事件，用于同步任务面板
        self.reforge_task_tree.bind('<<TreeviewSelect>>', self.on_reforge_task_selection_changed)
        
        # 滚动条
        reforge_scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.reforge_task_tree.yview)
        reforge_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.reforge_task_tree.configure(yscrollcommand=reforge_scrollbar.set)
        
        # 任务快捷键控制区域 - 紧凑布局
        reforge_hotkey_frame = ttk.LabelFrame(item_frame, text="⌨️ 快捷键控制", padding="10")
        reforge_hotkey_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(8, 0))
        
        # 紧凑的水平布局
        ttk.Label(reforge_hotkey_frame, text="快捷键:", font=("Microsoft YaHei", 9)).grid(row=0, column=0, sticky=tk.W, padx=(0, 8))
        self.reforge_hotkey_var = tk.StringVar()
        self.reforge_hotkey_entry = ttk.Entry(reforge_hotkey_frame, textvariable=self.reforge_hotkey_var, 
                                            width=12, font=("Arial", 9), takefocus=False)
        self.reforge_hotkey_entry.grid(row=0, column=1, padx=(0, 10))
        self.reforge_hotkey_entry.bind('<FocusIn>', lambda e: self.on_hotkey_entry_focus_in(e, self.reforge_hotkey_var, self.reforge_hotkey_entry))
        self.reforge_hotkey_entry.bind('<FocusOut>', lambda e: self.stop_hotkey_capture())
        self.reforge_hotkey_entry.bind('<KeyPress>', lambda e: "break")
        self.reforge_hotkey_entry.bind('<Escape>', lambda e: self.handle_entry_escape(self.reforge_hotkey_entry))
        self.reforge_hotkey_entry.bind('<Button-1>', lambda e: self.start_hotkey_capture(self.reforge_hotkey_var, self.reforge_hotkey_entry))
        
        
        # 紧凑的状态显示
        ttk.Label(reforge_hotkey_frame, text="状态:", font=("Microsoft YaHei", 9)).grid(row=0, column=2, sticky=tk.W, padx=(10, 5))
        self.reforge_hotkey_status_var = tk.StringVar(value="未设置")
        ttk.Label(reforge_hotkey_frame, textvariable=self.reforge_hotkey_status_var, 
                 foreground="green", font=("Microsoft YaHei", 9, "bold")).grid(row=0, column=3, sticky=tk.W)
        
        # 当前运行任务显示
        ttk.Label(reforge_hotkey_frame, text="当前运行:", font=("Microsoft YaHei", 9)).grid(row=0, column=4, sticky=tk.W, padx=(15, 5))
        ttk.Label(reforge_hotkey_frame, textvariable=self.current_running_task_var, 
                 foreground="blue", font=("Microsoft YaHei", 9, "bold")).grid(row=0, column=5, sticky=tk.W)
        
        # 配置网格权重
        item_frame.columnconfigure(0, weight=1)
        item_frame.rowconfigure(1, weight=1)
    
    def create_currency_settings_tab(self):
        """创建位置设置子Tab页"""
        currency_frame = ttk.Frame(self.reforge_notebook, padding="10")
        self.reforge_notebook.add(currency_frame, text="位置设置")
        
        # 物品坐标设置区域
        coord_frame = ttk.LabelFrame(currency_frame, text="物品坐标设置", padding="10")
        coord_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 物品选择
        ttk.Label(coord_frame, text="选择物品:").grid(row=0, column=0, sticky=tk.W, padx=(0, 3))
        self.item_var = tk.StringVar()
        self.item_combobox = ttk.Combobox(coord_frame, textvariable=self.item_var, width=12, state="readonly")
        self.item_combobox.grid(row=0, column=1, padx=(0, 5))
        
        
        # 使用说明
        ttk.Label(coord_frame, text="使用说明:", font=("Microsoft YaHei", 9, "bold")).grid(row=1, column=0, sticky=tk.W, padx=(0, 5), pady=(5, 0))
        ttk.Label(coord_frame, text="在设置页面配置采集快捷键，然后在游戏中按快捷键设置坐标", 
                 font=("Microsoft YaHei", 9), foreground="blue").grid(row=1, column=1, columnspan=3, sticky=tk.W, pady=(5, 0))
        
        # 背包默认配置区域 - 美化版本
        bag_config_frame = ttk.LabelFrame(currency_frame, text="🎒 背包默认配置", padding="15")
        bag_config_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 15))
        bag_config_frame.columnconfigure(0, weight=1)
        bag_config_frame.columnconfigure(1, weight=1)
        
        # 左侧：背包尺寸设置
        size_frame = ttk.LabelFrame(bag_config_frame, text="📏 背包尺寸", padding="12")
        size_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 8))
        
        # 每格大小
        cell_size_frame = ttk.Frame(size_frame)
        cell_size_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        cell_size_frame.columnconfigure(1, weight=1)
        
        ttk.Label(cell_size_frame, text="每格大小:", font=("Microsoft YaHei", 9, "bold")).grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.default_cell_size_var = tk.StringVar(value="30")
        self.default_cell_size_spinbox = ttk.Spinbox(cell_size_frame, from_=20, to=100, increment=5,
                                                    textvariable=self.default_cell_size_var, width=12,
                                                    font=("Arial", 10))
        self.default_cell_size_spinbox.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 5))
        ttk.Label(cell_size_frame, text="像素", font=("Microsoft YaHei", 9), foreground="#666666").grid(row=0, column=2, sticky=tk.W)
        
        # 横向格子数
        width_frame = ttk.Frame(size_frame)
        width_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        width_frame.columnconfigure(1, weight=1)
        
        ttk.Label(width_frame, text="横向格子数:", font=("Microsoft YaHei", 9, "bold")).grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.default_bag_width_var = tk.StringVar(value="12")
        self.default_bag_width_spinbox = ttk.Spinbox(width_frame, from_=1, to=20, increment=1,
                                                    textvariable=self.default_bag_width_var, width=12,
                                                    font=("Arial", 10))
        self.default_bag_width_spinbox.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 5))
        ttk.Label(width_frame, text="格", font=("Microsoft YaHei", 9), foreground="#666666").grid(row=0, column=2, sticky=tk.W)
        
        # 竖向格子数
        height_frame = ttk.Frame(size_frame)
        height_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E))
        height_frame.columnconfigure(1, weight=1)
        
        ttk.Label(height_frame, text="竖向格子数:", font=("Microsoft YaHei", 9, "bold")).grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.default_bag_height_var = tk.StringVar(value="5")
        self.default_bag_height_spinbox = ttk.Spinbox(height_frame, from_=1, to=20, increment=1,
                                                     textvariable=self.default_bag_height_var, width=12,
                                                     font=("Arial", 10))
        self.default_bag_height_spinbox.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 5))
        ttk.Label(height_frame, text="格", font=("Microsoft YaHei", 9), foreground="#666666").grid(row=0, column=2, sticky=tk.W)
        
        # 右侧：坐标设置
        coord_frame = ttk.LabelFrame(bag_config_frame, text="📍 背包第一格坐标", padding="12")
        coord_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(8, 0))
        
        # X坐标
        x_coord_frame = ttk.Frame(coord_frame)
        x_coord_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        x_coord_frame.columnconfigure(1, weight=1)
        
        ttk.Label(x_coord_frame, text="X坐标:", font=("Microsoft YaHei", 9, "bold")).grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.default_first_slot_x_var = tk.StringVar(value="-1")
        self.default_first_slot_x_entry = ttk.Entry(x_coord_frame, textvariable=self.default_first_slot_x_var, 
                                                   width=12, font=("Arial", 10), justify='center')
        self.default_first_slot_x_entry.grid(row=0, column=1, sticky=(tk.W, tk.E))
        
        # Y坐标
        y_coord_frame = ttk.Frame(coord_frame)
        y_coord_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        y_coord_frame.columnconfigure(1, weight=1)
        
        ttk.Label(y_coord_frame, text="Y坐标:", font=("Microsoft YaHei", 9, "bold")).grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.default_first_slot_y_var = tk.StringVar(value="-1")
        self.default_first_slot_y_entry = ttk.Entry(y_coord_frame, textvariable=self.default_first_slot_y_var, 
                                                   width=12, font=("Arial", 10), justify='center')
        self.default_first_slot_y_entry.grid(row=0, column=1, sticky=(tk.W, tk.E))
        
        # 坐标状态显示
        coord_status_frame = ttk.Frame(coord_frame)
        coord_status_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E))
        
        self.coord_status_var = tk.StringVar(value="未设置坐标")
        coord_status_label = ttk.Label(coord_status_frame, textvariable=self.coord_status_var, 
                                      font=("Microsoft YaHei", 8), foreground="#666666")
        coord_status_label.grid(row=0, column=0, sticky=tk.W)
        
        # 底部说明
        info_frame = ttk.Frame(bag_config_frame)
        info_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(15, 0))
        
        ttk.Label(info_frame, text="💡 修改后自动保存，这些默认值将应用于新创建的任务", 
                 font=("Microsoft YaHei", 9), foreground="#2E86AB").grid(row=0, column=0, sticky=tk.W)
        
        # 绑定自动保存事件
        self.default_cell_size_var.trace('w', lambda *args: self.callbacks.get('auto_save_bag_defaults', lambda: None)())
        self.default_bag_width_var.trace('w', lambda *args: self.callbacks.get('auto_save_bag_defaults', lambda: None)())
        self.default_bag_height_var.trace('w', lambda *args: self.callbacks.get('auto_save_bag_defaults', lambda: None)())
        self.default_first_slot_x_var.trace('w', lambda *args: self.callbacks.get('auto_save_bag_defaults', lambda: None)())
        self.default_first_slot_y_var.trace('w', lambda *args: self.callbacks.get('auto_save_bag_defaults', lambda: None)())
        
        # 物品列表显示区域 - 增强填充效果
        list_frame = ttk.LabelFrame(currency_frame, text="📋 物品坐标列表", padding="12")
        list_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        # 配置列表框架的网格权重，使其能够填充空间
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        
        # 创建Treeview显示物品列表 - 增加高度和美化
        columns = ('物品名称', 'X坐标', 'Y坐标')
        self.item_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=15)
        
        # 设置美化的列标题和更好的宽度分配
        self.item_tree.heading('物品名称', text='📦 物品名称', anchor='w')
        self.item_tree.heading('X坐标', text='📍 X坐标', anchor='center')
        self.item_tree.heading('Y坐标', text='📍 Y坐标', anchor='center')
        
        # 优化列宽度分配，让物品名称列更宽，坐标列适中
        self.item_tree.column('物品名称', width=280, minwidth=200)
        self.item_tree.column('X坐标', width=120, minwidth=80, anchor='center')
        self.item_tree.column('Y坐标', width=120, minwidth=80, anchor='center')
        
        self.item_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 绑定单击事件（选中物品）
        self.item_tree.bind('<Button-1>', self.on_item_tree_single_click)
        
        # 绑定右键菜单事件
        self.item_tree.bind('<Button-3>', self.show_item_context_menu)
        
        # 配置项目样式
        self.item_tree.tag_configure('parent_item', foreground='#2E86AB', font=('Microsoft YaHei', 9, 'bold'))
        self.item_tree.tag_configure('child_item', foreground='#666666', font=('Microsoft YaHei', 9))
        
        # 滚动条
        item_scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.item_tree.yview)
        item_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.item_tree.configure(yscrollcommand=item_scrollbar.set)
        
        # 配置网格权重
        currency_frame.columnconfigure(0, weight=1)
        currency_frame.rowconfigure(2, weight=1)
    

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
        self.task_startup_delay_var.trace('w', lambda *args: self.callbacks.get('update_startup_delay', lambda: None)())
        
        # 窗口置顶设置
        topmost_frame = ttk.Frame(app_frame)
        topmost_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        self.window_topmost_var = tk.BooleanVar(value=False)
        self.window_topmost_check = ttk.Checkbutton(topmost_frame, text="保持窗口在最前", 
                                                   variable=self.window_topmost_var,
                                                   command=self.callbacks.get('toggle_window_topmost', lambda: None))
        self.window_topmost_check.grid(row=0, column=0, sticky=tk.W)
        
        # 任务窗口面板显示设置
        task_panel_frame = ttk.Frame(app_frame)
        task_panel_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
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
    
    def append_status_log(self, message):
        """添加状态日志到文本区域"""
        import datetime
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        log_message = f"[{timestamp}] {message}\n"
        
        # 临时启用编辑模式
        self.status_text.configure(state='normal')
        
        self.status_text.insert(tk.END, log_message)
        self.status_text.see(tk.END)  # 自动滚动到最新内容
        
        # 限制日志行数，避免内存占用过多
        lines = self.status_text.get("1.0", tk.END).count('\n')
        if lines > 1000:  # 保留最新1000行
            self.status_text.delete("1.0", "100.0")  # 删除前100行
        
        # 重新设置为只读模式
        self.status_text.configure(state='disabled')
    
    def clear_status_log(self):
        """清空状态日志"""
        import tkinter.messagebox as messagebox
        
        # 确认对话框
        result = messagebox.askyesno(
            "确认清空", 
            "确定要清空所有状态日志吗？\n此操作不可撤销。",
            icon='warning'
        )
        
        if result:
            # 临时启用编辑模式
            self.status_text.configure(state='normal')
            
            # 清空所有内容
            self.status_text.delete("1.0", tk.END)
            
            # 添加清空日志的记录
            import datetime
            timestamp = datetime.datetime.now().strftime("%H:%M:%S")
            self.status_text.insert(tk.END, f"[{timestamp}] 日志已清空\n")
            
            # 重新设置为只读模式
            self.status_text.configure(state='disabled')
    
    def save_status_log(self):
        """保存状态日志到本地文件"""
        try:
            import tkinter.filedialog as filedialog
            import datetime
            
            # 获取当前日志内容
            log_content = self.status_text.get("1.0", tk.END)
            
            if not log_content.strip():
                import tkinter.messagebox as messagebox
                messagebox.showinfo("提示", "日志为空，无需保存")
                return
            
            # 生成默认文件名（包含时间戳）
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            default_filename = f"状态日志_{timestamp}.txt"
            
            # 打开保存对话框
            file_path = filedialog.asksaveasfilename(
                title="保存状态日志",
                defaultextension=".txt",
                filetypes=[
                    ("文本文件", "*.txt"), 
                    ("日志文件", "*.log"),
                    ("所有文件", "*.*")
                ],
                initialname=default_filename
            )
            
            if file_path:
                # 保存日志到文件
                with open(file_path, 'w', encoding='utf-8') as f:
                    # 写入文件头
                    f.write("# POE自动化工具 - 状态日志\n")
                    f.write(f"# 导出时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"# 文件路径: {file_path}\n")
                    f.write(f"# 总行数: {log_content.count(chr(10))}\n")
                    f.write("#" + "="*60 + "\n\n")
                    
                    # 写入日志内容
                    f.write(log_content)
                    
                    # 写入文件尾
                    f.write("\n" + "#" + "="*60 + "\n")
                    f.write("# 日志文件结束\n")
                
                # 添加保存成功的日志记录
                self.append_status_log(f"日志已保存到: {file_path}")
                
                import tkinter.messagebox as messagebox
                messagebox.showinfo("成功", f"日志已成功保存到:\n{file_path}")
                
        except Exception as e:
            import tkinter.messagebox as messagebox
            messagebox.showerror("错误", f"保存日志失败: {str(e)}")
            
            # 添加失败记录
            self.append_status_log(f"保存日志失败: {str(e)}")
    
    # =========================== 快捷键捕获相关 ===========================
    
    def on_hotkey_entry_focus_in(self, event, target_var, target_entry):
        """处理快捷键输入框获得焦点事件，防止在切换tab时自动开始捕获"""
        # 不自动开始捕获，只有当用户点击输入框时才开始捕获
        pass
    
    def start_hotkey_capture(self, target_var, target_entry):
        """开始捕获快捷键"""
        if self.capturing_hotkey:
            return
            
        self.capturing_hotkey = True
        self.current_capture_var = target_var
        self.current_capture_entry = target_entry
        self.captured_keys.clear()
        
        # 保存原始值，用于取消时还原
        self.original_hotkey_value = target_var.get()
        
        # 清空当前输入框内容并禁用输入框
        target_var.set("按下快捷键...")
        target_entry.config(state='readonly')
        
        # 设置键盘监听，使用suppress参数阻止事件传播
        try:
            self.capture_hook = keyboard.hook(self.on_key_event, suppress=True)
        except Exception as e:
            if hasattr(self.callbacks, 'update_status'):
                self.callbacks['update_status'](f"快捷键捕获启动失败: {str(e)}")
            self.capturing_hotkey = False
            target_entry.config(state='normal')
    
    def stop_hotkey_capture(self):
        """停止捕获快捷键"""
        if not self.capturing_hotkey:
            return
            
        self.capturing_hotkey = False
        
        # 移除键盘监听
        if self.capture_hook:
            try:
                keyboard.unhook(self.capture_hook)
                self.capture_hook = None
            except:
                pass
        
        # 恢复输入框状态
        if self.current_capture_entry:
            self.current_capture_entry.config(state='normal')
        
        # 如果捕获到快捷键，自动保存并生效
        if self.captured_keys and self.current_capture_var:
            hotkey_string = self.current_capture_var.get()
            if hotkey_string and hotkey_string != "按下快捷键..." and hotkey_string != "已取消":
                self.auto_apply_hotkey()
                # 设置完成后让输入框失去焦点
                if self.current_capture_entry:
                    self.current_capture_entry.master.focus_set()
        
        # 如果没有捕获到按键，恢复原值
        if not self.captured_keys and self.current_capture_var:
            # 还原之前保存的原始值
            if hasattr(self, 'original_hotkey_value'):
                self.current_capture_var.set(self.original_hotkey_value)
                self.original_hotkey_value = None
            else:
                self.current_capture_var.set("")
        
        self.current_capture_var = None
        self.current_capture_entry = None
        self.captured_keys.clear()
    
    def on_key_event(self, event):
        """处理按键事件"""
        if not self.capturing_hotkey or not self.current_capture_var:
            return
        
        # 只处理按下事件
        if event.event_type == keyboard.KEY_DOWN:
            key_name = event.name.lower()
            
            # 检查是否按下ESC取消快捷键绑定
            if key_name in ['escape', 'esc']:
                # ESC取消时应该清空输入框
                if self.current_capture_var:
                    self.current_capture_var.set("")
                
                # 清空捕获的按键
                self.captured_keys.clear()
                
                # 取消快捷键绑定并更新状态
                self.cancel_hotkey_binding()
                
                # 停止捕获并让输入框失去焦点
                self.capturing_hotkey = False
                
                # 移除键盘监听
                if self.capture_hook:
                    try:
                        keyboard.unhook(self.capture_hook)
                        self.capture_hook = None
                    except:
                        pass
                
                # 恢复输入框状态并让其失去焦点
                if self.current_capture_entry:
                    self.current_capture_entry.config(state='normal')
                    self.current_capture_entry.master.focus_set()  # 让输入框失去焦点
                
                # 清理状态
                self.current_capture_var = None
                self.current_capture_entry = None
                self.original_hotkey_value = None
                return
            
            # 处理特殊键名映射
            key_mapping = {
                'ctrl': 'ctrl',
                'alt': 'alt', 
                'shift': 'shift',
                'cmd': 'cmd',
                'win': 'win',
                'windows': 'win',
                # 右边修饰键映射到左边修饰键
                'right ctrl': 'ctrl',
                'right alt': 'alt',
                'right shift': 'shift',
                'rctrl': 'ctrl',
                'ralt': 'alt', 
                'rshift': 'shift',
                'left ctrl': 'ctrl',
                'left alt': 'alt',
                'left shift': 'shift',
                'lctrl': 'ctrl',
                'lalt': 'alt',
                'lshift': 'shift',
                'space': 'space',
                'enter': 'enter',
                'tab': 'tab',
                'backspace': 'backspace',
                'delete': 'delete',
                'escape': 'escape',
                'esc': 'escape'
            }
            
            mapped_key = key_mapping.get(key_name, key_name)
            
            # 添加到捕获的按键集合
            self.captured_keys.add(mapped_key)
            
            # 立即更新显示（单键捕获）
            if len(self.captured_keys) == 1 and mapped_key not in ['ctrl', 'alt', 'shift', 'win', 'cmd']:
                # 单个普通按键，直接设置并停止捕获（显示大写）
                self.current_capture_var.set(mapped_key.upper())
                self.stop_hotkey_capture()
            elif len(self.captured_keys) >= 2:
                # 多个按键组合，设置组合键并停止捕获
                keys = sorted(list(self.captured_keys))
                if 'ctrl' in keys:
                    keys.remove('ctrl')
                    keys.insert(0, 'ctrl')
                if 'alt' in keys:
                    keys.remove('alt')
                    keys.insert(-1 if 'ctrl' in self.captured_keys else 0, 'alt')
                if 'shift' in keys:
                    keys.remove('shift')
                    keys.insert(-1, 'shift')
                
                # 将所有按键转换为大写显示
                keys_upper = [key.upper() for key in keys]
                key_combination = '+'.join(keys_upper)
                self.current_capture_var.set(key_combination)
                self.stop_hotkey_capture()
    
    def auto_apply_hotkey(self):
        """自动应用捕获的快捷键"""
        if not hasattr(self, 'callbacks') or not self.current_capture_var:
            return
            
        # 确定快捷键类型
        hotkey_type = None
        if self.current_capture_var == self.left_hotkey_var:
            hotkey_type = 'left'
        elif self.current_capture_var == self.right_hotkey_var:
            hotkey_type = 'right'
        elif self.current_capture_var == self.task_control_hotkey_var:
            hotkey_type = 'task_control'
        elif self.current_capture_var == self.reforge_hotkey_var:
            hotkey_type = 'reforge'
        elif self.current_capture_var == self.collect_hotkey_var:
            hotkey_type = 'collect'
        
        if hotkey_type and hasattr(self.callbacks, 'get') and 'apply_hotkey' in self.callbacks:
            self.callbacks['apply_hotkey'](hotkey_type)
    
    def cancel_hotkey_binding(self):
        """取消快捷键绑定"""
        if not hasattr(self, 'callbacks') or not self.current_capture_var:
            return
            
        # 确定快捷键类型
        hotkey_type = None
        if self.current_capture_var == self.left_hotkey_var:
            hotkey_type = 'left'
        elif self.current_capture_var == self.right_hotkey_var:
            hotkey_type = 'right'
        elif self.current_capture_var == self.task_control_hotkey_var:
            hotkey_type = 'task_control'
        elif self.current_capture_var == self.reforge_hotkey_var:
            hotkey_type = 'reforge'
        elif self.current_capture_var == self.collect_hotkey_var:
            hotkey_type = 'collect'
        
        if hotkey_type and hasattr(self.callbacks, 'get') and 'cancel_hotkey' in self.callbacks:
            self.callbacks['cancel_hotkey'](hotkey_type)
    
    def handle_entry_escape(self, entry):
        """处理输入框ESC按键"""
        # 让输入框失去焦点
        entry.master.focus_set()
    
    def on_tab_changed(self, event):
        """处理tab切换事件，防止快捷键输入框自动获得焦点"""
        # 延迟执行，让tab切换完成
        def fix_focus():
            try:
                # 将焦点设置到notebook本身，而不是其中的输入框
                self.notebook.focus_set()
            except:
                pass
        
        # 延迟执行以确保tab切换完成
        self.root.after(10, fix_focus)
    
    def on_root_click(self, event):
        """处理根窗口点击事件，让快捷键输入框失去焦点"""
        # 检查是否正在录制快捷键
        if self.capturing_hotkey and self.current_capture_entry:
            # 检查点击的不是当前正在录制的输入框
            if event.widget != self.current_capture_entry:
                # 让当前输入框失去焦点，这会触发FocusOut事件
                self.root.focus_set()
    
    def bind_click_events_to_all_widgets(self):
        """给所有容器控件添加点击事件"""
        def bind_recursive(widget):
            # 跳过Entry控件，避免影响正常输入
            if isinstance(widget, tk.Entry) or isinstance(widget, ttk.Entry):
                return
            
            # 给当前控件绑定点击事件
            try:
                widget.bind('<Button-1>', self.on_root_click, add=True)
            except:
                pass
            
            # 递归处理子控件
            for child in widget.winfo_children():
                bind_recursive(child)
        
        # 从根窗口开始递归绑定
        bind_recursive(self.root)
    
    def on_log_level_changed(self, event=None):
        """处理日志级别下拉框选择变化"""
        try:
            # 调用回调函数更新日志级别
            if 'set_log_level' in self.callbacks:
                self.callbacks['set_log_level']()
        except Exception as e:
            print(f"处理日志级别变化失败: {e}")
    
    # =========================== 辅助方法 ===========================
    
    def refresh_task_list(self, tasks):
        """刷新定时任务列表显示"""
        # 保存当前选中的任务ID
        selected_task_id = self.get_selected_task_id()
        
        # 清空现有项
        try:
            for item in self.task_tree.get_children():
                try:
                    self.task_tree.delete(item)
                except Exception as e:
                    # 忽略删除不存在项目的错误
                    print(f"删除TreeView项目时出错 (忽略): {e}")
        except Exception as e:
            # 如果获取children失败，清空整个TreeView
            print(f"获取TreeView children时出错: {e}")
            try:
                # 尝试删除所有项目
                self.task_tree.delete(*self.task_tree.get_children())
            except:
                pass
        
        # 添加所有任务，并恢复选中状态
        for task_id, task in tasks.items():
            active_text = "是" if task.get('active', True) else "否"
            item_id = self.task_tree.insert('', 'end', values=(
                task_id,
                task.get('key', ''),
                task.get('interval', 0),
                active_text,
                task.get('status', '已停止')
            ))
            
            # 如果是之前选中的任务，重新选中它
            if selected_task_id and task_id == selected_task_id:
                self.task_tree.selection_set(item_id)
                self.task_tree.focus(item_id)
    
    def refresh_reforge_task_list(self, tasks, window_manager=None):
        """刷新任务列表显示"""
        # 保存当前选中的任务名称
        selected_task_name = self.get_selected_reforge_task_name()
        
        # 获取当前分辨率用于比较
        current_resolution = None
        if window_manager:
            current_resolution = window_manager.get_current_resolution_string()
        
        # 清空现有项
        for item in self.reforge_task_tree.get_children():
            self.reforge_task_tree.delete(item)
        
        # 添加所有任务，并恢复选中状态
        for task_id, task in tasks.items():
            loop_text = "无限" if task.loop_count == 0 else str(task.loop_count)
            # 根据is_running状态显示任务状态
            status = '运行中' if task.is_running else '已停止'
            # 获取任务描述，如果没有则显示空字符串
            description = getattr(task, 'description', '')
            # 获取分辨率，如果没有则显示"未知"
            task_resolution = getattr(task, 'resolution', None) or '未知'
            
            # 检查分辨率是否匹配
            resolution_display = task_resolution
            if (current_resolution and current_resolution != '未知' and 
                task_resolution != '未知' and task_resolution != current_resolution):
                resolution_display = f"{task_resolution} ⚠️"  # 添加警告标记
            
            # 检查是否为子任务（确保任务名称是字符串）
            task_name_str = str(task.name)
            is_subtask = task_name_str.startswith("子任务-")
            display_name = f"🔗 {task_name_str}" if is_subtask else task_name_str
            
            item_id = self.reforge_task_tree.insert('', 'end', values=(
                display_name,
                description,
                loop_text,
                task.interval,
                resolution_display,
                status
            ))
            
            # 设置标签用于样式
            tags = []
            
            # 如果分辨率不匹配，设置不同的颜色
            if (current_resolution and current_resolution != '未知' and 
                task_resolution != '未知' and task_resolution != current_resolution):
                self.reforge_task_tree.set(item_id, '分辨率', resolution_display)
                tags.append('resolution_mismatch')
            
            # 如果是子任务，添加子任务标签
            if is_subtask:
                tags.append('subtask')
            
            if tags:
                self.reforge_task_tree.item(item_id, tags=tuple(tags))
            
            # 如果是之前选中的任务，重新选中它
            if selected_task_name and str(task.name) == str(selected_task_name):
                self.reforge_task_tree.selection_set(item_id)
                self.reforge_task_tree.focus(item_id)
        
        # 配置不匹配分辨率的样式
        self.reforge_task_tree.tag_configure('resolution_mismatch', foreground='red')
        # 配置子任务的样式
        self.reforge_task_tree.tag_configure('subtask', foreground='gray')
    
    def refresh_item_list(self, items):
        """刷新物品坐标列表显示 - 增量更新，无闪烁"""
        # 更新下拉框选项
        item_names = list(items.keys())
        self.item_combobox['values'] = item_names
        
        # 分类和排序物品
        parent_items = {}  # 父项字典
        child_items = {}   # 子项字典，key为父项名称，value为子项列表
        
        for item_name, (x, y) in items.items():
            if '-' in item_name and item_name.split('-')[-1].isdigit():
                # 这是一个子项
                parent_name = '-'.join(item_name.split('-')[:-1])
                if parent_name not in child_items:
                    child_items[parent_name] = []
                child_items[parent_name].append((item_name, x, y))
            else:
                # 这是一个父项
                parent_items[item_name] = (x, y)
        
        # 对子项进行排序（按数字索引排序）
        for parent_name in child_items:
            child_items[parent_name].sort(key=lambda item: int(item[0].split('-')[-1]))
        
        # 获取当前树中的所有项目
        current_tree_items = {}  # 格式: {real_name: tree_item_id}
        current_tree_structure = {}  # 格式: {parent_name: [child_names]}
        
        for item_id in self.item_tree.get_children():
            try:
                display_name = self.item_tree.item(item_id)['values'][0]
                real_name = self.extract_real_item_name(display_name)
                current_tree_items[real_name] = item_id
                
                # 检查子项
                children = self.item_tree.get_children(item_id)
                if children:
                    current_tree_structure[real_name] = []
                    for child_id in children:
                        child_display = self.item_tree.item(child_id)['values'][0]
                        child_real_name = self.extract_real_item_name(child_display)
                        current_tree_structure[real_name].append(child_real_name)
                        current_tree_items[child_real_name] = child_id
            except:
                continue
        
        # 按名称排序父项
        sorted_parents = sorted(parent_items.keys())
        
        # 增量更新每个父项
        for parent_name in sorted_parents:
            x, y = parent_items[parent_name]
            has_children = parent_name in child_items
            
            # 父项显示名称
            if has_children:
                display_name = f"📁 {parent_name}"
            else:
                display_name = f"📄 {parent_name}"
            
            # 检查父项是否存在
            if parent_name in current_tree_items:
                parent_id = current_tree_items[parent_name]
                # 更新父项数据
                current_values = self.item_tree.item(parent_id)['values']
                if current_values != (display_name, x, y):
                    self.item_tree.item(parent_id, values=(display_name, x, y))
            else:
                # 添加新的父项
                parent_id = self.item_tree.insert('', 'end', values=(display_name, x, y), tags=('parent_item',))
                current_tree_items[parent_name] = parent_id
            
            # 处理子项
            if has_children:
                current_children = current_tree_structure.get(parent_name, [])
                new_children = [item[0] for item in child_items[parent_name]]
                
                # 删除不存在的子项
                for child_name in current_children:
                    if child_name not in new_children:
                        if child_name in current_tree_items:
                            self.item_tree.delete(current_tree_items[child_name])
                            del current_tree_items[child_name]
                
                # 更新或添加子项
                for child_name, child_x, child_y in child_items[parent_name]:
                    child_index = child_name.split('-')[-1]
                    child_display_name = f"    └── 📋 {parent_name}-{child_index}"
                    
                    if child_name in current_tree_items:
                        # 更新现有子项
                        child_id = current_tree_items[child_name]
                        current_values = self.item_tree.item(child_id)['values']
                        if current_values != (child_display_name, child_x, child_y):
                            self.item_tree.item(child_id, values=(child_display_name, child_x, child_y))
                    else:
                        # 添加新子项
                        child_id = self.item_tree.insert(parent_id, 'end', values=(child_display_name, child_x, child_y), tags=('child_item',))
                        current_tree_items[child_name] = child_id
            else:
                # 如果父项不应该有子项，删除所有现有子项
                current_children = current_tree_structure.get(parent_name, [])
                for child_name in current_children:
                    if child_name in current_tree_items:
                        self.item_tree.delete(current_tree_items[child_name])
                        del current_tree_items[child_name]
        
        # 删除不再存在的父项
        for real_name, item_id in list(current_tree_items.items()):
            if real_name not in parent_items and not any(real_name in child_items.get(p, []) for p in parent_items):
                # 检查这是否是一个父项（没有"-数字"后缀）
                if '-' not in real_name or not real_name.split('-')[-1].isdigit():
                    if real_name not in parent_items:
                        self.item_tree.delete(item_id)
    
    def extract_real_item_name(self, display_name):
        """从显示名称中提取真实的物品名称"""
        if display_name.startswith('📁 ') or display_name.startswith('📄 '):
            # 父项
            return display_name[2:]  # 去掉图标和空格
        elif display_name.startswith('    └── 📋 '):
            # 子项
            return display_name[10:]  # 去掉缩进、图标和空格
        else:
            # 如果没有特殊格式，直接返回
            return display_name
    
    def get_selected_task_id(self):
        """获取选中的定时任务ID"""
        selection = self.task_tree.selection()
        if not selection:
            return None
        item = selection[0]
        return int(self.task_tree.item(item)['values'][0])
    
    def get_selected_reforge_task_name(self):
        """获取选中的任务名称"""
        selection = self.reforge_task_tree.selection()
        if not selection:
            return None
        item = selection[0]
        display_name = self.reforge_task_tree.item(item)['values'][0]
        
        # 确保display_name是字符串类型
        display_name_str = str(display_name)
        
        # 如果是子任务（带🔗前缀），去掉前缀返回原始名称
        if display_name_str.startswith("🔗 "):
            return display_name_str[2:]  # 去掉"🔗 "前缀
        return display_name_str
    
    def on_task_tree_click(self, event):
        """处理定时任务列表点击事件"""
        # 检查点击的是否是空白区域
        item = self.task_tree.identify_row(event.y)
        if not item:
            # 点击空白处，取消所有选中
            self.task_tree.selection_remove(self.task_tree.selection())
    
    def on_reforge_task_tree_click(self, event):
        """处理任务列表点击事件"""
        # 检查点击的是否是空白区域
        item = self.reforge_task_tree.identify_row(event.y)
        if not item:
            # 点击空白处，取消所有选中
            self.reforge_task_tree.selection_remove(self.reforge_task_tree.selection())
            # 通知主程序清除任务面板选择
            if 'clear_task_panel_selection' in self.callbacks:
                self.callbacks['clear_task_panel_selection']()
    
    def on_reforge_task_selection_changed(self, event):
        """处理任务列表选择变化事件"""
        try:
            # 获取当前选中的任务
            selection = self.reforge_task_tree.selection()
            if selection:
                # 获取选中项的值
                item_values = self.reforge_task_tree.item(selection[0], 'values')
                if item_values:
                    task_name = str(item_values[0])  # 任务名称在第一列
                    # 通知主程序同步任务面板
                    if 'sync_task_panel_selection' in self.callbacks:
                        self.callbacks['sync_task_panel_selection'](task_name)
        except Exception as e:
            print(f"任务选择变化事件处理失败: {e}")
    
    def on_item_tree_single_click(self, event):
        """处理物品列表单击事件"""
        # 检查点击的是否是项目
        item = self.item_tree.identify_row(event.y)
        if item:
            # 点击了项目，选中并触发选择事件
            self.item_tree.selection_set(item)
            # 调用原来的双击回调函数来选择物品
            if 'item_tree_double_click' in self.callbacks:
                self.callbacks['item_tree_double_click'](event)
        else:
            # 点击空白处，取消所有选中
            self.item_tree.selection_remove(self.item_tree.selection())
    
    def show_reforge_task_context_menu(self, event):
        """显示任务右键菜单"""
        # 选中点击的项目
        item = self.reforge_task_tree.identify_row(event.y)
        if item:
            self.reforge_task_tree.selection_set(item)
            
            # 创建右键菜单
            context_menu = tk.Menu(self.root, tearoff=0)
            context_menu.add_command(
                label="➕ 添加任务", 
                command=self.callbacks['add_reforge_task']
            )
            context_menu.add_separator()
            context_menu.add_command(
                label="📋 复制任务", 
                command=self.callbacks['copy_selected_reforge_task']
            )
            context_menu.add_command(
                label="🗑 删除任务", 
                command=self.callbacks['delete_selected_reforge_task']
            )
            context_menu.add_separator()
            context_menu.add_command(
                label="📤 导出任务", 
                command=self.callbacks['export_reforge_task']
            )
            context_menu.add_command(
                label="📥 导入任务", 
                command=self.callbacks['import_reforge_task']
            )
            
            # 显示菜单
            try:
                context_menu.post(event.x_root, event.y_root)
            finally:
                # 确保菜单在使用后被销毁
                context_menu.bind('<FocusOut>', lambda e: context_menu.destroy())
        else:
            # 如果没有点击在任务项上，显示添加和导入选项
            context_menu = tk.Menu(self.root, tearoff=0)
            context_menu.add_command(
                label="➕ 添加任务", 
                command=self.callbacks['add_reforge_task']
            )
            context_menu.add_separator()
            context_menu.add_command(
                label="📥 导入任务", 
                command=self.callbacks['import_reforge_task']
            )
            
            # 显示菜单
            try:
                context_menu.post(event.x_root, event.y_root)
            finally:
                # 确保菜单在使用后被销毁
                context_menu.bind('<FocusOut>', lambda e: context_menu.destroy())
    
    def show_item_context_menu(self, event):
        """显示物品坐标列表右键菜单"""
        # 选中点击的项目
        item = self.item_tree.identify_row(event.y)
        if item:
            self.item_tree.selection_set(item)
            
            # 获取选中项的显示名称
            display_name = self.item_tree.item(item)['values'][0]
            real_item_name = self.extract_real_item_name(display_name)
            
            # 判断是否为子项
            is_child_item = '-' in real_item_name and real_item_name.split('-')[-1].isdigit()
            
            # 创建右键菜单
            context_menu = tk.Menu(self.root, tearoff=0)
            context_menu.add_command(
                label="➕ 添加物品", 
                command=self.callbacks['add_item_coordinate']
            )
            
            # 只有父项才显示"添加子项"选项
            if not is_child_item:
                context_menu.add_command(
                    label="🔗 添加子项", 
                    command=self.callbacks['add_item_subitem']
                )
            
            context_menu.add_separator()
            context_menu.add_command(
                label="🗑 删除物品", 
                command=self.callbacks['delete_selected_item']
            )
            
            # 显示菜单
            try:
                context_menu.post(event.x_root, event.y_root)
            finally:
                # 确保菜单在使用后被销毁
                context_menu.bind('<FocusOut>', lambda e: context_menu.destroy())
        else:
            # 如果没有点击在物品项上，显示添加选项
            context_menu = tk.Menu(self.root, tearoff=0)
            context_menu.add_command(
                label="➕ 添加物品", 
                command=self.callbacks['add_item_coordinate']
            )
            
            # 显示菜单
            try:
                context_menu.post(event.x_root, event.y_root)
            finally:
                # 确保菜单在使用后被销毁
                context_menu.bind('<FocusOut>', lambda e: context_menu.destroy())
    
    def toggle_log_frame_display(self, show):
        """根据日志级别控制状态日志区域的显示/隐藏"""
        try:
            if hasattr(self, 'log_frame'):
                if show:
                    # 显示日志区域
                    self.log_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(5, 0))
                else:
                    # 隐藏日志区域
                    self.log_frame.grid_remove()
        except Exception as e:
            print(f"控制日志区域显示失败: {e}")