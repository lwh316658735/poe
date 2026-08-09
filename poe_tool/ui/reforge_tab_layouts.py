# -*- coding: utf-8 -*-
"""UIComponents 进一步拆分的视图职责。"""

import tkinter as tk
from tkinter import ttk

from poe_tool.infrastructure.lazy_module import LazyModule


keyboard = LazyModule("keyboard")


class ReforgeTabLayoutsMixin:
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
        
        # 背包默认配置区域 - 美化版本
        bag_config_frame = ttk.LabelFrame(currency_frame, text="🎒 背包默认配置", padding="15")
        bag_config_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 15))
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
        self.default_cell_size_var.trace_add('write', lambda *args: self.callbacks.get('auto_save_bag_defaults', lambda: None)())
        self.default_bag_width_var.trace_add('write', lambda *args: self.callbacks.get('auto_save_bag_defaults', lambda: None)())
        self.default_bag_height_var.trace_add('write', lambda *args: self.callbacks.get('auto_save_bag_defaults', lambda: None)())
        self.default_first_slot_x_var.trace_add('write', lambda *args: self.callbacks.get('auto_save_bag_defaults', lambda: None)())
        self.default_first_slot_y_var.trace_add('write', lambda *args: self.callbacks.get('auto_save_bag_defaults', lambda: None)())
        
        # 物品列表显示区域 - 增强填充效果
        list_frame = ttk.LabelFrame(currency_frame, text="📋 物品坐标列表", padding="12")
        list_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        # 配置列表框架的网格权重，使其能够填充空间
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(1, weight=1)
        
        # 添加使用说明
        usage_frame = ttk.Frame(list_frame)
        usage_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 8))
        
        ttk.Label(usage_frame, text="💡 使用方法:", font=("Microsoft YaHei", 9, "bold")).grid(row=0, column=0, sticky=tk.W)
        ttk.Label(usage_frame, text="点击选中物品，然后在游戏中按采集快捷键设置坐标", 
                 font=("Microsoft YaHei", 9), foreground="#2E86AB").grid(row=0, column=1, sticky=tk.W, padx=(5, 0))
        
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
        
        self.item_tree.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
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
    
