# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk, messagebox
import pyautogui
import threading
import time
import keyboard
import ctypes
from ctypes import wintypes
import psutil
import os
import json

class MouseKeyboardSimulator:
    def __init__(self, root):
        self.root = root
        self.root.title("流放之路工具")
        self.root.geometry("800x700")
        self.root.minsize(800, 700)
        # 设置界面风格
        style = ttk.Style()
        style.theme_use('clam')
        
        self.create_widgets()
        
        # 连续点击控制变量
        self.continuous_left_clicking = False
        self.continuous_right_clicking = False
        self.left_hotkey_registered = False
        self.right_hotkey_registered = False
        self.current_left_hotkey = "f1"
        self.current_right_hotkey = "f2"
        
        # 定时任务系统
        self.tasks = {}  # 存储所有任务
        self.task_counter = 0  # 任务ID计数器
        self.running_tasks = {}  # 正在运行的任务
        
        # 快捷键捕获系统
        self.capturing_hotkey = False
        self.current_capture_var = None
        self.current_capture_entry = None
        self.captured_keys = set()
        self.capture_hook = None
        
        # 鼠标坐标更新定时器
        self.coordinate_timer = None
        
        # PathOfExile 窗口相关
        self.target_process_name = "PathOfExile_x64.exe"
        self.poe_hwnd = None
        self.poe_rect = None
        
        # 物品坐标快捷键相关
        self.coord_hotkey_registered = False
        self.current_coord_hotkey = ""
        
        # 洗练任务选中状态跟踪
        self.selected_reforge_task_id = None
        
        # 按键状态跟踪
        self.pressed_keys = set()  # 跟踪当前按下的按键
        
        # 定时任务控制快捷键
        self.task_control_hotkey_registered = False
        self.current_task_control_hotkey = ""
        
        # 启动时加载定时任务
        self.load_tasks()
        
        # 自动设置左键连点快捷键F1
        self.set_left_hotkey()
        
    def create_widgets(self):
        # 创建Tab控件
        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5, pady=5)
        
        # 创建各个Tab页面
        self.create_automation_tab()
        self.create_reforge_tab()
        self.create_settings_tab()
        self.create_debug_tab()
    
    def create_automation_tab(self):
        """创建自动化功能Tab页"""
        automation_frame = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(automation_frame, text="自动化功能")
        
        # 左键连续点击控制
        left_click_frame = ttk.LabelFrame(automation_frame, text="左键连点(Ctrl+左键)", padding="10")
        left_click_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 左键快捷键设置
        ttk.Label(left_click_frame, text="快捷键:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.left_hotkey_var = tk.StringVar(value="f1")
        self.left_hotkey_entry = ttk.Entry(left_click_frame, textvariable=self.left_hotkey_var, width=10)
        self.left_hotkey_entry.grid(row=0, column=1, padx=(0, 10))
        self.left_hotkey_entry.bind('<FocusIn>', lambda e: self.start_hotkey_capture(self.left_hotkey_var, self.left_hotkey_entry))
        self.left_hotkey_entry.bind('<FocusOut>', lambda e: self.stop_hotkey_capture())
        self.left_hotkey_entry.bind('<KeyPress>', lambda e: "break")  # 阻止正常键盘输入
        
        ttk.Button(left_click_frame, text="设置快捷键", command=self.set_left_hotkey).grid(row=0, column=2, padx=5)
        
        # 左键点击间隔设置
        ttk.Label(left_click_frame, text="点击间隔(毫秒):").grid(row=0, column=3, sticky=tk.W, padx=(10, 5))
        self.left_click_interval_var = tk.StringVar(value="20")
        self.left_click_interval_spinbox = ttk.Spinbox(left_click_frame, from_=10, to=5000, increment=10,
                                                      textvariable=self.left_click_interval_var, width=8)
        self.left_click_interval_spinbox.grid(row=0, column=4, padx=(0, 10))
        
        # 左键状态显示
        ttk.Label(left_click_frame, text="状态:").grid(row=1, column=0, sticky=tk.W, pady=(10, 0))
        self.left_hotkey_status_var = tk.StringVar(value="未设置")
        ttk.Label(left_click_frame, textvariable=self.left_hotkey_status_var, foreground="blue").grid(row=1, column=1, columnspan=2, sticky=tk.W, pady=(10, 0))
        
        # 右键连续点击控制
        right_click_frame = ttk.LabelFrame(automation_frame, text="右键连点", padding="10")
        right_click_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 右键快捷键设置
        ttk.Label(right_click_frame, text="快捷键:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.right_hotkey_var = tk.StringVar(value="f2")
        self.right_hotkey_entry = ttk.Entry(right_click_frame, textvariable=self.right_hotkey_var, width=10)
        self.right_hotkey_entry.grid(row=0, column=1, padx=(0, 10))
        self.right_hotkey_entry.bind('<FocusIn>', lambda e: self.start_hotkey_capture(self.right_hotkey_var, self.right_hotkey_entry))
        self.right_hotkey_entry.bind('<FocusOut>', lambda e: self.stop_hotkey_capture())
        self.right_hotkey_entry.bind('<KeyPress>', lambda e: "break")  # 阻止正常键盘输入
        
        ttk.Button(right_click_frame, text="设置快捷键", command=self.set_right_hotkey).grid(row=0, column=2, padx=5)
        
        # 右键点击间隔设置
        ttk.Label(right_click_frame, text="点击间隔(毫秒):").grid(row=0, column=3, sticky=tk.W, padx=(10, 5))
        self.right_click_interval_var = tk.StringVar(value="20")
        self.right_click_interval_spinbox = ttk.Spinbox(right_click_frame, from_=10, to=5000, increment=10,
                                                       textvariable=self.right_click_interval_var, width=8)
        self.right_click_interval_spinbox.grid(row=0, column=4, padx=(0, 10))
        
        # 右键状态显示
        ttk.Label(right_click_frame, text="状态:").grid(row=1, column=0, sticky=tk.W, pady=(10, 0))
        self.right_hotkey_status_var = tk.StringVar(value="未设置")
        ttk.Label(right_click_frame, textvariable=self.right_hotkey_status_var, foreground="blue").grid(row=1, column=1, columnspan=2, sticky=tk.W, pady=(10, 0))
        
        # 定时任务控制
        task_frame = ttk.LabelFrame(automation_frame, text="定时任务", padding="10")
        task_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10), ipady=5)
        
        # 任务创建区域
        create_frame = ttk.Frame(task_frame)
        create_frame.grid(row=0, column=0, columnspan=4, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(create_frame, text="按键:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.task_key_var = tk.StringVar()
        self.task_key_entry = ttk.Entry(create_frame, textvariable=self.task_key_var, width=15)
        self.task_key_entry.grid(row=0, column=1, padx=(0, 10))
        
        ttk.Label(create_frame, text="间隔(毫秒):").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
        self.task_interval_var = tk.StringVar(value="1000")
        self.task_interval_entry = ttk.Entry(create_frame, textvariable=self.task_interval_var, width=10)
        self.task_interval_entry.grid(row=0, column=3, padx=(0, 10))
        
        ttk.Label(create_frame, text="默认激活:").grid(row=0, column=4, sticky=tk.W, padx=(0, 5))
        self.task_active_var = tk.BooleanVar(value=True)
        self.task_active_check = ttk.Checkbutton(create_frame, variable=self.task_active_var)
        self.task_active_check.grid(row=0, column=5, padx=(0, 10))
        
        ttk.Button(create_frame, text="添加任务", command=self.add_task).grid(row=0, column=6, padx=5)
        
        # 任务列表区域
        list_frame = ttk.Frame(task_frame)
        list_frame.grid(row=1, column=0, columnspan=4, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 5))
        
        # 创建Treeview显示任务列表
        columns = ('ID', '按键', '间隔', '激活', '状态')
        self.task_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=6)
        
        # 设置列标题和宽度
        self.task_tree.heading('ID', text='ID')
        self.task_tree.heading('按键', text='按键')
        self.task_tree.heading('间隔', text='间隔(ms)')
        self.task_tree.heading('激活', text='激活')
        self.task_tree.heading('状态', text='状态')
        
        self.task_tree.column('ID', width=50)
        self.task_tree.column('按键', width=80)
        self.task_tree.column('间隔', width=80)
        self.task_tree.column('激活', width=60)
        self.task_tree.column('状态', width=80)
        
        self.task_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 绑定双击事件
        self.task_tree.bind('<Double-1>', self.toggle_task_active_state)
        
        # 滚动条
        task_scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.task_tree.yview)
        task_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.task_tree.configure(yscrollcommand=task_scrollbar.set)
        
        # 任务操作按钮
        button_frame = ttk.Frame(task_frame)
        button_frame.grid(row=2, column=0, columnspan=4, pady=(5, 0))
        
        ttk.Button(button_frame, text="删除选中", command=self.delete_selected_task).grid(row=0, column=0, padx=5)
        ttk.Button(button_frame, text="清空所有", command=self.clear_all_tasks).grid(row=0, column=1, padx=5)
        
        # 快捷键控制区域
        hotkey_control_frame = ttk.LabelFrame(task_frame, text="快捷键控制", padding="10")
        hotkey_control_frame.grid(row=3, column=0, columnspan=4, sticky=(tk.W, tk.E), pady=(10, 0))
        
        ttk.Label(hotkey_control_frame, text="启动/停止快捷键:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.task_control_hotkey_var = tk.StringVar()
        self.task_control_hotkey_entry = ttk.Entry(hotkey_control_frame, textvariable=self.task_control_hotkey_var, width=15)
        self.task_control_hotkey_entry.grid(row=0, column=1, padx=(0, 10))
        self.task_control_hotkey_entry.bind('<FocusIn>', lambda e: self.start_hotkey_capture(self.task_control_hotkey_var, self.task_control_hotkey_entry))
        self.task_control_hotkey_entry.bind('<FocusOut>', lambda e: self.stop_hotkey_capture())
        self.task_control_hotkey_entry.bind('<KeyPress>', lambda e: "break")
        
        ttk.Button(hotkey_control_frame, text="设置快捷键", command=self.set_task_control_hotkey).grid(row=0, column=2, padx=5)
        
        # 快捷键状态显示
        ttk.Label(hotkey_control_frame, text="状态:").grid(row=0, column=3, sticky=tk.W, padx=(10, 5))
        self.task_control_hotkey_status_var = tk.StringVar(value="未设置")
        ttk.Label(hotkey_control_frame, textvariable=self.task_control_hotkey_status_var, foreground="blue").grid(row=0, column=4, padx=(0, 10))
        
        
        # 配置网格权重
        automation_frame.columnconfigure(0, weight=1)
        automation_frame.columnconfigure(1, weight=1)
    
    def create_debug_tab(self):
        """创建调试工具Tab页"""
        debug_frame = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(debug_frame, text="调试工具")
        
        # 进程调试工具
        process_frame = ttk.LabelFrame(debug_frame, text="进程调试工具", padding="10")
        process_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Button(process_frame, text="打印所有进程", command=self.print_all_processes).grid(row=0, column=0, padx=5)
        ttk.Button(process_frame, text="查找POE进程", command=self.debug_find_poe).grid(row=0, column=1, padx=5)
        
        # 功能测试工具
        function_test_frame = ttk.LabelFrame(debug_frame, text="功能测试工具", padding="10")
        function_test_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 第一行功能按钮
        ttk.Button(function_test_frame, text="测试延迟", command=lambda: self.test_function("delay")).grid(row=0, column=0, padx=5, pady=2)
        ttk.Button(function_test_frame, text="测试鼠标移动", command=lambda: self.test_function("mouse_move")).grid(row=0, column=1, padx=5, pady=2)
        ttk.Button(function_test_frame, text="测试左键点击", command=lambda: self.test_function("left_click")).grid(row=0, column=2, padx=5, pady=2)
        
        # 第二行功能按钮
        ttk.Button(function_test_frame, text="测试右键点击", command=lambda: self.test_function("right_click")).grid(row=1, column=0, padx=5, pady=2)
        ttk.Button(function_test_frame, text="测试获取物品信息", command=lambda: self.test_function("get_item_info")).grid(row=1, column=1, padx=5, pady=2)
        
        # 快捷键测试设置
        hotkey_test_frame = ttk.LabelFrame(debug_frame, text="快捷键测试", padding="10")
        hotkey_test_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(hotkey_test_frame, text="测试快捷键:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.debug_hotkey_var = tk.StringVar()
        self.debug_hotkey_entry = ttk.Entry(hotkey_test_frame, textvariable=self.debug_hotkey_var, width=15)
        self.debug_hotkey_entry.grid(row=0, column=1, padx=(0, 10))
        self.debug_hotkey_entry.bind('<FocusIn>', lambda e: self.start_hotkey_capture(self.debug_hotkey_var, self.debug_hotkey_entry))
        self.debug_hotkey_entry.bind('<FocusOut>', lambda e: self.stop_hotkey_capture())
        self.debug_hotkey_entry.bind('<KeyPress>', lambda e: "break")
        
        ttk.Button(hotkey_test_frame, text="设置快捷键", command=self.set_debug_hotkey).grid(row=0, column=2, padx=5)
        
        # 快捷键状态显示
        ttk.Label(hotkey_test_frame, text="状态:").grid(row=0, column=3, sticky=tk.W, padx=(10, 5))
        self.debug_hotkey_status_var = tk.StringVar(value="未设置")
        ttk.Label(hotkey_test_frame, textvariable=self.debug_hotkey_status_var, foreground="blue").grid(row=0, column=4, padx=(0, 10))
        
        # 测试功能选择
        ttk.Label(hotkey_test_frame, text="选择测试功能:").grid(row=1, column=0, sticky=tk.W, padx=(0, 5), pady=(5, 0))
        self.debug_function_var = tk.StringVar(value="delay")
        debug_function_combo = ttk.Combobox(hotkey_test_frame, textvariable=self.debug_function_var, state="readonly", width=12)
        debug_function_combo['values'] = ["delay", "mouse_move", "left_click", "right_click", "get_item_info"]
        debug_function_combo.grid(row=1, column=1, padx=(0, 10), pady=(5, 0))
        
        # 调试信息显示区域
        info_frame = ttk.LabelFrame(debug_frame, text="调试信息", padding="10")
        info_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        # 创建文本框显示调试信息
        self.debug_text = tk.Text(info_frame, width=80, height=15, wrap=tk.WORD)
        debug_scrollbar = ttk.Scrollbar(info_frame, orient=tk.VERTICAL, command=self.debug_text.yview)
        self.debug_text.configure(yscrollcommand=debug_scrollbar.set)
        
        self.debug_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        debug_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        info_frame.columnconfigure(0, weight=1)
        info_frame.rowconfigure(0, weight=1)
        
        debug_frame.columnconfigure(0, weight=1)
        debug_frame.rowconfigure(3, weight=1)
        
        # 初始化调试相关变量
        self.debug_hotkey_registered = False
        self.current_debug_hotkey = ""
    

    
    def create_reforge_tab(self):
        """创建物品洗练Tab页"""
        reforge_frame = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(reforge_frame, text="物品洗练")
        
        # 创建子Tab控件
        self.reforge_notebook = ttk.Notebook(reforge_frame)
        self.reforge_notebook.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5, pady=5)
        
        # 创建子Tab页面
        self.create_item_reforge_tab()
        self.create_currency_settings_tab()
        
        # 配置网格权重
        reforge_frame.columnconfigure(0, weight=1)
        reforge_frame.rowconfigure(0, weight=1)
        
        # 初始化物品数据
        self.item_coordinates = {}
        self.load_item_list()
    
    def create_currency_settings_tab(self):
        """创建位置设置子Tab页"""
        currency_frame = ttk.Frame(self.reforge_notebook, padding="10")
        self.reforge_notebook.add(currency_frame, text="位置设置")
        
        # 物品坐标设置区域
        coord_frame = ttk.LabelFrame(currency_frame, text="物品坐标设置", padding="10")
        coord_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 物品选择
        ttk.Label(coord_frame, text="选择物品:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.item_var = tk.StringVar()
        self.item_combobox = ttk.Combobox(coord_frame, textvariable=self.item_var, width=15, state="readonly")
        self.item_combobox.grid(row=0, column=1, padx=(0, 10))
        self.item_combobox.bind('<<ComboboxSelected>>', self.on_item_selected)
        
        # 当前坐标显示
        ttk.Label(coord_frame, text="当前坐标:").grid(row=0, column=2, sticky=tk.W, padx=(10, 5))
        self.current_item_coord_var = tk.StringVar(value="X: -, Y: -")
        ttk.Label(coord_frame, textvariable=self.current_item_coord_var, foreground="blue").grid(row=0, column=3, padx=(0, 10))
        
        # 设置坐标按钮
        ttk.Button(coord_frame, text="获取当前鼠标坐标", command=self.set_item_coordinate).grid(row=0, column=4, padx=5)
        ttk.Button(coord_frame, text="保存坐标", command=self.save_item_coordinates).grid(row=0, column=5, padx=5)
        
        # 快捷键设置区域 - 第二行
        ttk.Label(coord_frame, text="快捷键:").grid(row=1, column=0, sticky=tk.W, padx=(0, 5), pady=(5, 0))
        self.coord_hotkey_var = tk.StringVar()
        self.coord_hotkey_entry = ttk.Entry(coord_frame, textvariable=self.coord_hotkey_var, width=15)
        self.coord_hotkey_entry.grid(row=1, column=1, padx=(0, 10), pady=(5, 0))
        self.coord_hotkey_entry.bind('<FocusIn>', lambda e: self.start_hotkey_capture(self.coord_hotkey_var, self.coord_hotkey_entry))
        self.coord_hotkey_entry.bind('<FocusOut>', lambda e: self.stop_hotkey_capture())
        self.coord_hotkey_entry.bind('<KeyPress>', lambda e: "break")  # 阻止正常键盘输入
        
        ttk.Button(coord_frame, text="设置快捷键", command=self.set_coord_hotkey).grid(row=1, column=2, padx=5, pady=(5, 0))
        
        # 快捷键状态显示
        ttk.Label(coord_frame, text="状态:").grid(row=1, column=3, sticky=tk.W, padx=(10, 5), pady=(5, 0))
        self.coord_hotkey_status_var = tk.StringVar(value="未设置")
        ttk.Label(coord_frame, textvariable=self.coord_hotkey_status_var, foreground="blue").grid(row=1, column=4, columnspan=2, sticky=tk.W, pady=(5, 0))
        
        # 物品列表显示区域
        list_frame = ttk.LabelFrame(currency_frame, text="物品坐标列表", padding="10")
        list_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        # 创建Treeview显示物品列表
        columns = ('物品名称', 'X坐标', 'Y坐标')
        self.item_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=10)
        
        # 设置列标题和宽度
        self.item_tree.heading('物品名称', text='物品名称')
        self.item_tree.heading('X坐标', text='X坐标')
        self.item_tree.heading('Y坐标', text='Y坐标')
        
        self.item_tree.column('物品名称', width=150)
        self.item_tree.column('X坐标', width=100)
        self.item_tree.column('Y坐标', width=100)
        
        self.item_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 滚动条
        item_scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.item_tree.yview)
        item_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.item_tree.configure(yscrollcommand=item_scrollbar.set)
        
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        
        # 操作按钮区域
        button_frame = ttk.Frame(currency_frame)
        button_frame.grid(row=2, column=0, columnspan=2, pady=(5, 0))
        
        ttk.Button(button_frame, text="重新加载物品列表", command=self.load_item_list).grid(row=0, column=0, padx=5)
        ttk.Button(button_frame, text="重置所有坐标", command=self.reset_all_coordinates).grid(row=0, column=1, padx=5)
        
        # 配置网格权重
        currency_frame.columnconfigure(0, weight=1)
        currency_frame.rowconfigure(1, weight=1)
    
    def create_item_reforge_tab(self):
        """创建洗物品子Tab页"""
        reforge_item_frame = ttk.Frame(self.reforge_notebook, padding="10")
        self.reforge_notebook.add(reforge_item_frame, text="洗物品")
        
        # 任务创建区域
        create_task_frame = ttk.LabelFrame(reforge_item_frame, text="创建洗练任务", padding="10")
        create_task_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 任务名称
        ttk.Label(create_task_frame, text="任务名称:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.reforge_task_name_var = tk.StringVar()
        ttk.Entry(create_task_frame, textvariable=self.reforge_task_name_var, width=20).grid(row=0, column=1, padx=(0, 15))
        
        # 循环次数
        ttk.Label(create_task_frame, text="循环次数:").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
        self.reforge_loop_count_var = tk.StringVar(value="1")
        ttk.Spinbox(create_task_frame, from_=1, to=9999, textvariable=self.reforge_loop_count_var, width=12).grid(row=0, column=3, padx=(0, 15))
        
        # 间隔时间
        ttk.Label(create_task_frame, text="间隔时间(秒):").grid(row=0, column=4, sticky=tk.W, padx=(0, 5))
        self.reforge_interval_var = tk.StringVar(value="1.0")
        ttk.Spinbox(create_task_frame, from_=0.1, to=60.0, increment=0.1, textvariable=self.reforge_interval_var, width=10).grid(row=0, column=5, padx=(0, 15))
        
        # 添加任务按钮
        ttk.Button(create_task_frame, text="添加任务", command=self.add_reforge_task).grid(row=0, column=6, padx=(10, 0))
        
        # 任务列表区域
        task_list_frame = ttk.LabelFrame(reforge_item_frame, text="洗练任务列表", padding="10")
        task_list_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        # 创建Treeview显示任务列表
        reforge_columns = ('任务名称', '循环次数', '间隔时间', '状态')
        self.reforge_task_tree = ttk.Treeview(task_list_frame, columns=reforge_columns, show='headings', height=10)
        
        # 设置列标题和宽度
        self.reforge_task_tree.heading('任务名称', text='任务名称')
        self.reforge_task_tree.heading('循环次数', text='循环次数')
        self.reforge_task_tree.heading('间隔时间', text='间隔时间(秒)')
        self.reforge_task_tree.heading('状态', text='状态')
        
        self.reforge_task_tree.column('任务名称', width=200)
        self.reforge_task_tree.column('循环次数', width=100)
        self.reforge_task_tree.column('间隔时间', width=120)
        self.reforge_task_tree.column('状态', width=100)
        
        self.reforge_task_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 绑定双击事件
        self.reforge_task_tree.bind('<Double-1>', self.on_reforge_task_double_click)
        # 绑定选择变化事件
        self.reforge_task_tree.bind('<<TreeviewSelect>>', self.on_reforge_task_select)
        
        # 滚动条
        reforge_scrollbar = ttk.Scrollbar(task_list_frame, orient=tk.VERTICAL, command=self.reforge_task_tree.yview)
        reforge_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.reforge_task_tree.configure(yscrollcommand=reforge_scrollbar.set)
        
        task_list_frame.columnconfigure(0, weight=1)
        task_list_frame.rowconfigure(0, weight=1)
        
        # 任务操作按钮区域
        reforge_button_frame = ttk.Frame(reforge_item_frame)
        reforge_button_frame.grid(row=2, column=0, columnspan=2, pady=(5, 0))
        
        ttk.Button(reforge_button_frame, text="删除选中任务", command=self.delete_selected_reforge_task).grid(row=0, column=0, padx=5)
        ttk.Button(reforge_button_frame, text="清空所有任务", command=self.clear_all_reforge_tasks).grid(row=0, column=1, padx=5)
        
        # 快捷键控制区域
        control_frame = ttk.LabelFrame(reforge_item_frame, text="快捷键控制", padding="10")
        control_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))
        
        ttk.Label(control_frame, text="控制快捷键:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.reforge_control_hotkey_var = tk.StringVar()
        self.reforge_control_hotkey_entry = ttk.Entry(control_frame, textvariable=self.reforge_control_hotkey_var, width=15)
        self.reforge_control_hotkey_entry.grid(row=0, column=1, padx=(0, 10))
        self.reforge_control_hotkey_entry.bind('<FocusIn>', lambda e: self.start_hotkey_capture(self.reforge_control_hotkey_var, self.reforge_control_hotkey_entry))
        self.reforge_control_hotkey_entry.bind('<FocusOut>', lambda e: self.stop_hotkey_capture())
        self.reforge_control_hotkey_entry.bind('<KeyPress>', lambda e: "break")
        
        ttk.Button(control_frame, text="设置快捷键", command=self.set_reforge_control_hotkey).grid(row=0, column=2, padx=5)
        
        # 快捷键状态显示
        ttk.Label(control_frame, text="状态:").grid(row=0, column=3, sticky=tk.W, padx=(10, 5))
        self.reforge_control_hotkey_status_var = tk.StringVar(value="未设置")
        ttk.Label(control_frame, textvariable=self.reforge_control_hotkey_status_var, foreground="blue").grid(row=0, column=4, padx=(0, 10))
        
        # 当前运行任务显示
        ttk.Label(control_frame, text="运行任务:").grid(row=1, column=0, sticky=tk.W, padx=(0, 5), pady=(5, 0))
        self.current_running_task_var = tk.StringVar(value="无")
        ttk.Label(control_frame, textvariable=self.current_running_task_var, foreground="green").grid(row=1, column=1, columnspan=2, sticky=tk.W, pady=(5, 0))
        
        # 配置网格权重
        reforge_item_frame.columnconfigure(0, weight=1)
        reforge_item_frame.rowconfigure(1, weight=1)
        
        # 初始化洗练任务数据
        self.reforge_tasks = {}
        self.reforge_task_counter = 0
        self.current_running_task = None  # 当前运行的任务ID
        
        # 洗练任务控制快捷键
        self.reforge_control_hotkey_registered = False
        self.current_reforge_control_hotkey = ""
        
        # 加载任务文件
        self.load_reforge_tasks()
    
    def create_settings_tab(self):
        """创建设置Tab页"""
        settings_frame = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(settings_frame, text="设置")
        
        # 预留设置功能区域
        placeholder_label = ttk.Label(settings_frame, text="设置功能开发中...", font=("Arial", 12))
        placeholder_label.grid(row=0, column=0, pady=50)
        
        settings_frame.columnconfigure(0, weight=1)
        settings_frame.rowconfigure(0, weight=1)
        
        # 创建状态栏（在所有Tab页创建完成后）
        self.create_status_bar()
    
    def create_status_bar(self):
        """创建状态栏"""
        # 状态栏 - 显示鼠标坐标
        status_bar_frame = ttk.Frame(self.root)
        status_bar_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), padx=5, pady=(0, 5))
        
        # 状态栏内容
        ttk.Label(status_bar_frame, text="屏幕坐标:").grid(row=0, column=0, sticky=tk.W, padx=(5, 2))
        self.mouse_coord_var = tk.StringVar(value="X: 0, Y: 0")
        coord_label = ttk.Label(status_bar_frame, textvariable=self.mouse_coord_var, foreground="blue")
        coord_label.grid(row=0, column=1, sticky=tk.W, padx=(0, 10))
        
        # 添加分隔符
        ttk.Separator(status_bar_frame, orient='vertical').grid(row=0, column=2, sticky=(tk.N, tk.S), padx=2)
        
        # POE相对坐标
        ttk.Label(status_bar_frame, text="POE坐标:").grid(row=0, column=3, sticky=tk.W, padx=(5, 2))
        self.poe_coord_var = tk.StringVar(value="X: -, Y: -")
        poe_coord_label = ttk.Label(status_bar_frame, textvariable=self.poe_coord_var, foreground="orange")
        poe_coord_label.grid(row=0, column=4, sticky=tk.W, padx=(0, 10))
        
        # 添加分隔符
        ttk.Separator(status_bar_frame, orient='vertical').grid(row=0, column=5, sticky=(tk.N, tk.S), padx=2)
        
        # 程序状态显示
        ttk.Label(status_bar_frame, text="状态:").grid(row=0, column=6, sticky=tk.W, padx=(5, 2))
        self.program_status_var = tk.StringVar(value="就绪")
        ttk.Label(status_bar_frame, textvariable=self.program_status_var, foreground="green").grid(row=0, column=7, sticky=tk.W)
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        status_bar_frame.columnconfigure(7, weight=1)
        
        # 启动鼠标坐标更新
        self.start_coordinate_update()
        
    def update_status(self, message):
        """更新状态显示（非阻塞）"""
        # 添加时间戳
        import datetime
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        formatted_message = f"[{timestamp}] {message}"
        
        # 直接打印到控制台，避免GUI操作阻塞
       # print(formatted_message)
        
        # 非阻塞的GUI更新
        def update_gui():
            try:
                if hasattr(self, 'program_status_var'):
                    self.program_status_var.set(formatted_message)
                if hasattr(self, 'debug_text'):
                    self.debug_text.insert(tk.END, formatted_message + "\n")
                    self.debug_text.see(tk.END)
            except:
                pass
        
        # 仅当GUI可用时才尝试更新，不等待结果
        try:
            if hasattr(self, 'root') and self.root and self.root.winfo_exists():
                self.root.after_idle(update_gui)
        except:
            pass
    
    def parse_item_data(self, clipboard_data, reforge_criteria=None):
        """解析物品数据，提取物品类别等信息，可选择与洗物品条件对比"""
        if not clipboard_data:
            return None
        
        try:
            lines = clipboard_data.strip().split('\n')
            item_info = {
                'category': None,
                'name': None,
                'rarity': None,
                'base_type': None,
                'properties': [],
                'requirements': {},
                'affixes': []
            }
            
            # 解析物品基本信息
            for i, line in enumerate(lines):
                line = line.strip()
                if not line:
                    continue
                
                # 物品类别在第一行
                if i == 0:
                    item_info['category'] = line
                    print(f"[物品解析] 发现物品类别: {line}")
                    
                    # 如果是地图类别，调用专门的地图解析函数
                    if '地图' in line or 'Map' in line:
                        print(f"[物品解析] 检测到地图类型，调用地图解析函数")
                        map_data = self.parse_map_data(clipboard_data)
                        if map_data and reforge_criteria:
                            # 进行词缀对比
                            include_affixes = reforge_criteria.get('include_affixes', [])
                            exclude_affixes = reforge_criteria.get('exclude_affixes', [])
                            comparison_result = self.compare_with_reforge_criteria(map_data, include_affixes, exclude_affixes)              
                            # 打印对比结果
                            self.print_comparison_result(comparison_result)                 
                            map_data['comparison_result'] = comparison_result

                        if map_data:
                            return map_data
                    
                    break
            return item_info
            
        except Exception as e:
            print(f"[物品解析] 解析失败: {str(e)}")
            return None
    
    def parse_map_data(self, clipboard_data):
        """解析地图数据，提取地图具体信息"""
        if not clipboard_data:
            return None
        
        try:
            lines = clipboard_data.strip().split('\n')
            map_info = {
                'category': '地图',
                'rarity': None,
                'name': None,
                'base_name': None,
                'tier': None,
                'item_level': None,
                'monster_level': None,
                'item_quantity': None,
                'item_rarity': None,
                'pack_size': None,
                'quality': None,
                'more_maps': None,
                'more_scarabs': None,
                'more_currency': None,
                'identified': True,
                'prefixes': [],
                'suffixes': [],
                'enchants': [],
                'implicits': []
            }
            
            #print(f"[地图解析] 开始解析地图数据")
            
            in_prefix = False
            in_suffix = False
            current_affix = None
            
            for i, line in enumerate(lines):
                line = line.strip()
                if not line:
                    continue
                
                # 处理分隔符 - 如果在解析词缀时遇到分隔符，结束当前词缀
                if line == '--------':
                    if current_affix and (in_prefix or in_suffix):
                        if in_prefix:
                            map_info['prefixes'].append(current_affix)
                        else:
                            map_info['suffixes'].append(current_affix)
                        in_prefix = False
                        in_suffix = False
                        current_affix = None
                    continue
                
                # 稀有度 (第二行)
                if '稀 有 度:' in line or 'Rarity:' in line:
                    map_info['rarity'] = line.split(':')[1].strip()
                    #print(f"[地图解析] 稀有度: {map_info['rarity']}")
                
                # # 地图名称 (稀有度后的第一行)
                # elif map_info.get('rarity') and not map_info.get('name') and not ':' in line and not line.startswith('{'):
                #     if map_info.get('name'):  # 如果已有名称，这可能是基底名称
                #         map_info['base_name'] = line
                #         print(f"[地图解析] 基底名称: {line}")
                #     else:
                #         map_info['name'] = line
                #         print(f"[地图解析] 地图名称: {line}")
                
                # 地图阶级
                elif '地图阶级:' in line or 'Map Tier:' in line:
                    map_info['tier'] = int(line.split(':')[1].strip())
                    #print(f"[地图解析] 地图阶级: T{map_info['tier']}")
                
                # # 物品等级
                # elif '物品等级:' in line or 'Item Level:' in line:
                #     map_info['item_level'] = int(line.split(':')[1].strip())
                #     print(f"[地图解析] 物品等级: {map_info['item_level']}")
                
                # # 怪物等级
                # elif '怪物等级:' in line or 'Monster Level:' in line:
                #     map_info['monster_level'] = int(line.split(':')[1].strip())
                #     print(f"[地图解析] 怪物等级: {map_info['monster_level']}")
                
                # 物品数量
                elif '物品数量:' in line or 'Item Quantity:' in line:
                    quantity_text = line.split(':')[1].strip()
                    if '+' in quantity_text and '%' in quantity_text:
                        # 提取数字
                        import re
                        numbers = re.findall(r'\d+', quantity_text)
                        if numbers:
                            map_info['item_quantity'] = int(numbers[0])
                            #print(f"[地图解析] 物品数量: {map_info['item_quantity']}%")
                
                # 物品稀有度
                elif '物品稀有度:' in line or 'Item Rarity:' in line:
                    rarity_text = line.split(':')[1].strip()
                    if '+' in rarity_text and '%' in rarity_text:
                        # 提取数字
                        import re
                        numbers = re.findall(r'\d+', rarity_text)
                        if numbers:
                            map_info['item_rarity'] = int(numbers[0])
                            #print(f"[地图解析] 物品稀有度: {map_info['item_rarity']}%")
                
                # 怪物群大小
                elif '怪物群大小:' in line or 'Monster Pack Size:' in line:
                    pack_text = line.split(':')[1].strip()
                    if '+' in pack_text and '%' in pack_text:
                        # 提取数字
                        import re
                        numbers = re.findall(r'\d+', pack_text)
                        if numbers:
                            map_info['pack_size'] = int(numbers[0])
                            #print(f"[地图解析] 怪物群大小: {map_info['pack_size']}%")
                
                # 品质
                elif '品质:' in line or 'Quality:' in line:
                    quality_text = line.split(':')[1].strip()
                    if '+' in quality_text and '%' in quality_text:
                        # 提取数字
                        import re
                        numbers = re.findall(r'\d+', quality_text)
                        if numbers:
                            map_info['quality'] = int(numbers[0])
                            #print(f"[地图解析] 品质: {map_info['quality']}%")
                
                # 更多地图
                elif '更多地图:' in line or 'More Maps:' in line:
                    maps_text = line.split(':')[1].strip()
                    if '+' in maps_text and '%' in maps_text:
                        import re
                        numbers = re.findall(r'\d+', maps_text)
                        if numbers:
                            map_info['more_maps'] = int(numbers[0])
                            #print(f"[地图解析] 更多地图: {map_info['more_maps']}%")
                
                # 更多圣甲虫
                elif '更多圣甲虫:' in line or 'More Scarabs:' in line:
                    scarabs_text = line.split(':')[1].strip()
                    if '+' in scarabs_text and '%' in scarabs_text:
                        import re
                        numbers = re.findall(r'\d+', scarabs_text)
                        if numbers:
                            map_info['more_scarabs'] = int(numbers[0])
                            #print(f"[地图解析] 更多圣甲虫: {map_info['more_scarabs']}%")
                
                # 更多通货
                elif '更多通货:' in line or 'More Currency:' in line:
                    currency_text = line.split(':')[1].strip()
                    if '+' in currency_text and '%' in currency_text:
                        import re
                        numbers = re.findall(r'\d+', currency_text)
                        if numbers:
                            map_info['more_currency'] = int(numbers[0])
                            #print(f"[地图解析] 更多通货: {map_info['more_currency']}%")
                
                # 未鉴定状态
                elif line == '未鉴定' or line == 'Unidentified':
                    map_info['identified'] = False
                    #print(f"[地图解析] 状态: 未鉴定")
                
                # 前缀属性
                elif '{ 前缀属性' in line or '{ Prefix' in line:
                    # 如果当前已有词缀，先保存它
                    if current_affix:
                        if in_prefix:
                            map_info['prefixes'].append(current_affix)
                            #print(f"[地图解析] 前缀完成(遇到新前缀): {current_affix['name']}, 效果数: {len(current_affix['effects'])}")
                        elif in_suffix:
                            map_info['suffixes'].append(current_affix)
                            #print(f"[地图解析] 后缀完成(遇到新前缀): {current_affix['name']}, 效果数: {len(current_affix['effects'])}")
                    
                    in_prefix = True
                    in_suffix = False
                    # 提取前缀名称和等阶
                    if '"' in line:
                        prefix_name = line.split('"')[1]
                        if '等阶：' in line:
                            tier = line.split('等阶：')[1].split(')')[0]
                            current_affix = {'name': prefix_name, 'tier': tier, 'effects': []}
                        else:
                            current_affix = {'name': prefix_name, 'effects': []}
                        #print(f"[地图解析] 前缀属性: {prefix_name}")
                
                # 后缀属性
                elif '{ 后缀属性' in line or '{ Suffix' in line:
                    # 如果当前已有词缀，先保存它
                    if current_affix:
                        if in_prefix:
                            map_info['prefixes'].append(current_affix)
                            #print(f"[地图解析] 前缀完成(遇到后缀): {current_affix['name']}, 效果数: {len(current_affix['effects'])}")
                        elif in_suffix:
                            map_info['suffixes'].append(current_affix)
                            #print(f"[地图解析] 后缀完成(遇到新后缀): {current_affix['name']}, 效果数: {len(current_affix['effects'])}")
                    
                    in_prefix = False
                    in_suffix = True
                    # 提取后缀名称和等阶
                    if '"' in line:
                        suffix_name = line.split('"')[1]
                        if '等阶：' in line:
                            tier = line.split('等阶：')[1].split(')')[0]
                            current_affix = {'name': suffix_name, 'tier': tier, 'effects': []}
                        else:
                            current_affix = {'name': suffix_name, 'effects': []}
                        #print(f"[地图解析] 后缀属性: {suffix_name}")        
                # 词缀效果
                elif (in_prefix or in_suffix) and current_affix and not line.startswith('{') and not line.startswith('（'):
                    current_affix['effects'].append(line)
                    #print(f"[地图解析] {'前缀' if in_prefix else '后缀'}效果: {line}")
                
                # 基底属性效果
                elif current_affix and current_affix.get('name') == '基底属性' and not line.startswith('{'):
                    map_info['implicits'].append(line)
            
            # 处理最后一个词缀
            if current_affix:
                if in_prefix:
                    map_info['prefixes'].append(current_affix)
                elif in_suffix:
                    map_info['suffixes'].append(current_affix)
            
            # 打印解析摘要
            #print(f"[地图解析] 解析完成")
            #print(f"[地图解析] 前缀: {len(map_info['prefixes'])}个, 后缀: {len(map_info['suffixes'])}个")
            
            return map_info
            
        except Exception as e:
            print(f"[地图解析] 解析失败: {str(e)}")
            return None

    def compare_with_reforge_criteria(self, map_data, include_affixes, exclude_affixes):
        """对比解析结果与洗物品的包含/排除词缀条件"""
        if not map_data:
            return {"status": "no_map_data", "message": "没有地图数据"}
        
        # 收集所有词缀名称（前缀+后缀）
        all_affixes = []
        for prefix in map_data.get('prefixes', []):
            all_affixes.append(prefix['name'])
        for suffix in map_data.get('suffixes', []):
            all_affixes.append(suffix['name'])
        
        result = {
            "status": "success",
            "map_affixes": all_affixes,
            "include_results": [],
            "exclude_results": [],
            "meet_include_criteria": True,
            "meet_exclude_criteria": True,
            "more_maps": True,
            "more_scarabs": True,
            "more_currency": True,
            "overall_match": True
        }
        
        # 检查包含词缀条件
        for include_condition in include_affixes:
            if map_data.get('category') == "地图":
                if "更多地图" in include_condition or "更多圣甲虫" in include_condition or "更多通货" in include_condition:
                    continue
            include_result = self.check_affix_condition(map_data, include_condition, "include")
            result["include_results"].append(include_result)
            if not include_result["matched"]:
                result["meet_include_criteria"] = False
        
        # 检查排除词缀条件
        for exclude_condition in exclude_affixes:
            exclude_result = self.check_affix_condition(map_data, exclude_condition, "exclude")
            if map_data.get('category') == "地图":
                if "更多地图" in exclude_condition or "更多圣甲虫" in exclude_condition or "更多通货" in exclude_condition:
                    continue
            result["exclude_results"].append(exclude_result)
            if exclude_result["matched"]:  # 如果找到了排除的词缀，说明不符合条件
                result["meet_exclude_criteria"] = False
        
        if map_data.get('category') == "地图":
            moreMaps = map_data.get('more_maps', 0)
            moreScarabs = map_data.get('more_scarabs', 0)
            moreCurrency = map_data.get('more_currency', 0)
            if moreMaps is not None:
                moreMaps = int(moreMaps)
            else:
                moreMaps = 0
            if moreScarabs is not None:
                moreScarabs = int(moreScarabs)
            else:
                moreScarabs = 0
            if moreCurrency is not None:
                moreCurrency = int(moreCurrency)
            else:
                moreCurrency = 0
            for item in include_affixes:
                values = item.split(" ")
                if len(values) < 3:
                    continue
                name = values[0]
                operator = values[1]
                if operator == "":
                    continue
                value = int(values[2])
                if value <= 0:
                    continue
            
                if name == "更多地图":
                    if operator == ">":
                        if moreMaps > value:
                            result["more_maps"] = True
                        else:
                            result["more_maps"] = False
                    elif operator == "<":
                        if moreMaps < value:
                            result["more_maps"] = True
                        else:
                            result["more_maps"] = False
                    elif operator == "=":
                        if moreMaps == value:
                            result["more_maps"] = True
                        else:
                            result["more_maps"] = False
                    elif operator == "!=":
                        if moreMaps != value:
                            result["more_maps"] = True
                        else:
                            result["more_maps"] = False
                    elif operator == ">=":
                        if moreMaps >= value:
                            result["more_maps"] = True
                        else:
                            result["more_maps"] = False
                    elif operator == "<=":
                        if moreMaps <= value:
                            result["more_maps"] = True
                        else:
                            result["more_maps"] = False
                elif name == "更多圣甲虫":
                    if operator == ">":
                        if moreScarabs > value:
                            result["more_scarabs"] = True
                        else:
                            result["more_scarabs"] = False
                    elif operator == "<":
                        if moreScarabs < value:
                            result["more_scarabs"] = True
                        else:
                            result["more_scarabs"] = False
                    elif operator == "=":
                        if moreScarabs == value:
                            result["more_scarabs"] = True
                        else:
                            result["more_scarabs"] = False
                    elif operator == "!=":
                        if moreScarabs != value:
                            result["more_scarabs"] = True
                        else:
                            result["more_scarabs"] = False
                    elif operator == ">=":
                        if moreScarabs >= value:
                            result["more_scarabs"] = True
                        else:
                            result["more_scarabs"] = False
                    elif operator == "<=":
                        if moreScarabs <= value:
                            result["more_scarabs"] = True
                        else:
                            result["more_scarabs"] = False
                elif name == "更多通货":
                    if operator == ">":
                        if moreCurrency > value:
                            result["more_currency"] = True
                        else:
                            result["more_currency"] = False
                    elif operator == "<":
                        if moreCurrency < value:
                            result["more_currency"] = True
                        else:
                            result["more_currency"] = False
                    elif operator == "=":
                        if moreCurrency == value:
                            result["more_currency"] = True
                        else:
                            result["more_currency"] = False
                    elif operator == "!=":
                        if moreCurrency != value:
                            result["more_currency"] = True
                        else:
                            result["more_currency"] = False
                    elif operator == ">=":
                        if moreCurrency >= value:
                            result["more_currency"] = True
                        else:
                            result["more_currency"] = False
                    elif operator == "<=":
                        if moreCurrency <= value:
                            result["more_currency"] = True
                        else:
                            result["more_currency"] = False
        # 总体匹配结果
        result["overall_match"] = result["meet_include_criteria"] and result["meet_exclude_criteria"] and result["more_maps"] and result["more_scarabs"] and result["more_currency"]
        
        return result
    
    def check_affix_condition(self, map_data, condition, condition_type):
        """检查单个词缀条件"""
        # 解析条件字符串
        parts = condition.strip().split()
        if len(parts) == 1:
            # 只有词缀名称
            affix_name = parts[0]
            operator = None
            target_value = None
        elif len(parts) == 2:
            # 词缀名称 + 操作符
            affix_name = parts[0]
            operator = parts[1]
            target_value = None
        elif len(parts) >= 3:
            # 词缀名称 + 操作符 + 数值
            affix_name = parts[0]
            operator = parts[1]
            try:
                target_value = float(parts[2])
            except ValueError:
                target_value = None
        else:
            return {"matched": False, "message": f"无效的条件格式: {condition}"}
        
        # 在地图词缀中查找匹配的词缀（检查词缀名称和效果）
        matched_affix = None
        all_affixes = map_data.get('prefixes', []) + map_data.get('suffixes', [])
        match_type = None  # 记录匹配类型：'name' 或 'effect'
        matched_effect = None  # 记录匹配的效果
        
        for affix in all_affixes:
            # 首先检查词缀名称匹配
            if affix_name in affix['name'] or affix['name'] in affix_name:
                matched_affix = affix
                match_type = 'name'
                break
            
            # 如果词缀名称不匹配，检查词缀效果
            for effect in affix.get('effects', []):
                if affix_name in effect or effect in affix_name:
                    matched_affix = affix
                    match_type = 'effect'
                    matched_effect = effect
                    break
            
            if matched_affix:
                break
        
        if not matched_affix:
            return {
                "matched": False,
                "condition": condition,
                "message": f"未找到词缀: {affix_name}",
                "affix_name": affix_name
            }
        
        # 如果只是检查词缀存在性
        if not operator or not target_value:
            if match_type == 'name':
                message = f"找到词缀: {matched_affix['name']}"
            else:
                message = f"在词缀 {matched_affix['name']} 的效果中找到: {matched_effect}"
            
            return {
                "matched": True,
                "condition": condition,
                "message": message,
                "affix_name": affix_name,
                "found_affix": matched_affix['name'],
                "match_type": match_type,
                "matched_effect": matched_effect
            }
        
        # 如果需要检查数值条件，从词缀效果中提取数值
        affix_values = []
        for effect in matched_affix.get('effects', []):
            # 使用正则表达式提取数值
            import re
            numbers = re.findall(r'[\+\-]?\d+(?:\.\d+)?', effect)
            for num_str in numbers:
                try:
                    affix_values.append(float(num_str))
                except ValueError:
                    continue
        
        if not affix_values:
            return {
                "matched": False,
                "condition": condition,
                "message": f"词缀 {matched_affix['name']} 中未找到数值",
                "affix_name": affix_name,
                "found_affix": matched_affix['name']
            }
        
        # 检查数值条件（使用第一个找到的数值）
        affix_value = affix_values[0]
        condition_met = False
        
        if operator == ">":
            condition_met = affix_value > target_value
        elif operator == ">=":
            condition_met = affix_value >= target_value
        elif operator == "=":
            condition_met = abs(affix_value - target_value) < 0.01  # 浮点数比较
        elif operator == "!=":
            condition_met = abs(affix_value - target_value) >= 0.01
        elif operator == "<":
            condition_met = affix_value < target_value
        elif operator == "<=":
            condition_met = affix_value <= target_value
        
        # 构建消息，包含匹配类型信息
        if match_type == 'name':
            base_message = f"词缀 {matched_affix['name']}"
        else:
            base_message = f"词缀 {matched_affix['name']} (效果: {matched_effect})"
        
        return {
            "matched": condition_met,
            "condition": condition,
            "message": f"{base_message}: {affix_value} {operator} {target_value} = {condition_met}",
            "affix_name": affix_name,
            "found_affix": matched_affix['name'],
            "affix_value": affix_value,
            "target_value": target_value,
            "operator": operator,
            "match_type": match_type,
            "matched_effect": matched_effect
        }

    def print_comparison_result(self, comparison_result):
        """打印词缀对比结果"""
        if not comparison_result:
            return
        
        print(f"\n[词缀对比] ==================== 词缀对比结果 ====================")
        print(f"[词缀对比] 词缀: {', '.join(comparison_result.get('map_affixes', []))}")
        
        # 包含词缀检查结果
        print(f"[词缀对比] 包含词缀检查:")
        include_results = comparison_result.get('include_results', [])
        if not include_results:
            print(f"[词缀对比]   无包含词缀条件")
        else:
            for result in include_results:
                status = "✓" if result['matched'] else "✗"
                print(f"[词缀对比]   {status} {result['message']}")
        
        # 排除词缀检查结果
        print(f"[词缀对比] 排除词缀检查:")
        exclude_results = comparison_result.get('exclude_results', [])
        if not exclude_results:
            print(f"[词缀对比]   无排除词缀条件")
        else:
            for result in exclude_results:
                status = "✓" if not result['matched'] else "✗"  # 排除词缀没有匹配才是好的
                print(f"[词缀对比]   {status} {result['message']}")
        
        # 总体结果
        overall_status = "符合条件" if comparison_result.get('overall_match', False) else "不符合条件"
        print(f"[词缀对比] 总体结果: {overall_status}")
        print(f"[词缀对比] ================================================\n")


    def get_left_click_interval(self):
        """获取左键点击间隔(毫秒)"""
        try:
            return int(self.left_click_interval_var.get())
        except ValueError:
            return 20
    
    def get_right_click_interval(self):
        """获取右键点击间隔(毫秒)"""
        try:
            return int(self.right_click_interval_var.get())
        except ValueError:
            return 20
    
    def set_left_hotkey(self):
        """设置左键快捷键"""
        new_hotkey = self.left_hotkey_var.get().lower().strip()
        
        # 如果已有快捷键注册，先取消
        if self.left_hotkey_registered:
            try:
                keyboard.unhook_key(self.current_left_hotkey)
                self.left_hotkey_registered = False
            except:
                pass
        
        # 如果快捷键为空，只取消绑定
        if not new_hotkey:
            self.left_hotkey_status_var.set("已取消")
            self.update_status("左键快捷键已取消")
            return
        
        try:
            # 注册新的快捷键
            keyboard.on_press_key(new_hotkey, self.start_left_continuous_click)
            keyboard.on_release_key(new_hotkey, self.stop_left_continuous_click)
            
            self.current_left_hotkey = new_hotkey
            self.left_hotkey_registered = True
            self.left_hotkey_status_var.set(f"已设置: {new_hotkey.upper()}")
            self.update_status(f"左键快捷键 {new_hotkey.upper()} 设置成功")
            
        except Exception as e:
            messagebox.showerror("错误", f"左键快捷键设置失败: {str(e)}")
            self.left_hotkey_status_var.set("设置失败")
    
    def set_right_hotkey(self):
        """设置右键快捷键"""
        new_hotkey = self.right_hotkey_var.get().lower().strip()
        
        # 如果已有快捷键注册，先取消
        if self.right_hotkey_registered:
            try:
                keyboard.unhook_key(self.current_right_hotkey)
                self.right_hotkey_registered = False
            except:
                pass
        
        # 如果快捷键为空，只取消绑定
        if not new_hotkey:
            self.right_hotkey_status_var.set("已取消")
            self.update_status("右键快捷键已取消")
            return
        
        try:
            # 注册新的快捷键
            keyboard.on_press_key(new_hotkey, self.start_right_continuous_click)
            keyboard.on_release_key(new_hotkey, self.stop_right_continuous_click)
            
            self.current_right_hotkey = new_hotkey
            self.right_hotkey_registered = True
            self.right_hotkey_status_var.set(f"已设置: {new_hotkey.upper()}")
            self.update_status(f"右键快捷键 {new_hotkey.upper()} 设置成功")
            
        except Exception as e:
            messagebox.showerror("错误", f"右键快捷键设置失败: {str(e)}")
            self.right_hotkey_status_var.set("设置失败")
    
    def start_left_continuous_click(self, e):
        """开始左键连续点击"""
        if not self.continuous_left_clicking:
            self.continuous_left_clicking = True
            self.update_status(f"开始左键连续点击 (Ctrl+左键)")
            threading.Thread(target=self.left_continuous_click_worker, daemon=True).start()
    
    def stop_left_continuous_click(self, e):
        """停止左键连续点击"""
        if self.continuous_left_clicking:
            self.continuous_left_clicking = False
            # 释放Ctrl键
            try:
                pyautogui.keyUp('ctrl')
            except:
                pass
            self.update_status("停止左键连续点击")
    
    def start_right_continuous_click(self, e):
        """开始右键连续点击"""
        if not self.continuous_right_clicking:
            self.continuous_right_clicking = True
            self.update_status(f"开始右键连续点击")
            threading.Thread(target=self.right_continuous_click_worker, daemon=True).start()
    
    def stop_right_continuous_click(self, e):
        """停止右键连续点击"""
        if self.continuous_right_clicking:
            self.continuous_right_clicking = False
            self.update_status("停止右键连续点击")
    
    def left_continuous_click_worker(self):
        """左键连续点击工作线程"""
        interval = self.get_left_click_interval() / 1000.0  # 转换为秒
        
        # 按下Ctrl键
        try:
            pyautogui.keyDown('ctrl')
        except:
            pass
            
        while self.continuous_left_clicking:
            try:
                # 执行Ctrl+左键点击
                pyautogui.click()
                time.sleep(interval)
            except Exception as e:
                self.update_status(f"左键点击出错: {str(e)}")
                break
        
        # 确保释放Ctrl键
        try:
            pyautogui.keyUp('ctrl')
        except:
            pass
    
    def right_continuous_click_worker(self):
        """右键连续点击工作线程"""
        interval = self.get_right_click_interval() / 1000.0  # 转换为秒
            
        while self.continuous_right_clicking:
            try:
                # 执行右键点击
                pyautogui.rightClick()
                time.sleep(interval)
            except Exception as e:
                self.update_status(f"右键点击出错: {str(e)}")
                break
    
    def add_task(self):
        """添加新的定时任务"""
        key = self.task_key_var.get().strip()
        interval_str = self.task_interval_var.get().strip()
        active = self.task_active_var.get()
        
        if not key:
            messagebox.showerror("错误", "请输入要按的键")
            return
            
        try:
            interval = int(interval_str)
            if interval < 50:
                messagebox.showerror("错误", "间隔时间不能小于50毫秒")
                return
        except ValueError:
            messagebox.showerror("错误", "请输入有效的间隔时间")
            return
        
        # 创建新任务
        self.task_counter += 1
        task_id = self.task_counter
        
        task = {
            'id': task_id,
            'key': key,
            'interval': interval,
            'active': active,
            'status': '已停止',
            'thread': None,
            'running': False
        }
        
        self.tasks[task_id] = task
        self.update_status(f"任务 {task_id} 添加成功")
        
        # 更新任务列表显示
        self.refresh_task_list()
        
        # 保存定时任务到文件
        self.save_tasks()
        
        # 清空输入框
        self.task_key_var.set("")
        self.task_active_var.set(True)
    
    def delete_selected_task(self):
        """删除选中的任务"""
        selection = self.task_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要删除的任务")
            return
        
        item = selection[0]
        task_id = int(self.task_tree.item(item)['values'][0])
        
        if task_id in self.tasks:
            task = self.tasks[task_id]
            
            # 停止任务
            if task['running']:
                task['running'] = False
            
            # 删除任务
            del self.tasks[task_id]
            self.update_status(f"任务 {task_id} 已删除")
            self.refresh_task_list()
            
            # 保存任务到文件
            self.save_tasks()
    
    def clear_all_tasks(self):
        """清空所有任务"""
        if not self.tasks:
            messagebox.showinfo("提示", "没有任务需要清空")
            return
        
        if messagebox.askyesno("确认", "确定要清空所有任务吗？"):
            # 停止所有运行中的任务
            for task_id, task in self.tasks.items():
                if task['running']:
                    task['running'] = False
            
            self.tasks.clear()
            self.task_counter = 0
            self.update_status("所有任务已清空")
            self.refresh_task_list()
            
            # 保存任务到文件
            self.save_tasks()
    
    def start_all_active_tasks(self):
        """启动所有激活的任务"""
        active_tasks = [task for task in self.tasks.values() if task.get('active', True) and not task['running']]
        
        if not active_tasks:
            messagebox.showinfo("提示", "没有可启动的激活任务")
            return
        
        started_count = 0
        for task in active_tasks:
            self.start_task(task['id'])
            started_count += 1
        
        self.update_status(f"已启动 {started_count} 个激活任务")
    
    def stop_all_tasks(self):
        """停止所有运行中的任务"""
        running_tasks = [task for task in self.tasks.values() if task['running']]
        
        if not running_tasks:
            messagebox.showinfo("提示", "没有正在运行的任务")
            return
        
        stopped_count = 0
        for task in running_tasks:
            self.stop_task(task['id'])
            stopped_count += 1
        
        self.update_status(f"已停止 {stopped_count} 个任务")
    
    def start_task(self, task_id):
        """启动指定任务"""
        if task_id not in self.tasks:
            return
        
        task = self.tasks[task_id]
        if task['running']:
            return
        
        task['running'] = True
        task['status'] = '运行中'
        
        # 创建并启动线程
        thread = threading.Thread(target=self.task_worker, args=(task_id,))
        thread.daemon = True
        task['thread'] = thread
        thread.start()
        
        self.refresh_task_list()
    
    def stop_task(self, task_id):
        """停止指定任务"""
        if task_id not in self.tasks:
            return
        
        task = self.tasks[task_id]
        if not task['running']:
            return
        
        task['running'] = False
        task['status'] = '已停止'
        
        self.refresh_task_list()
    
    def task_worker(self, task_id):
        """任务工作线程"""
        task = self.tasks[task_id]
        key = task['key']
        interval = task['interval'] / 1000.0  # 转换为秒
        
        try:
            while task['running']:
                pyautogui.press(key)
                time.sleep(interval)
        except Exception as e:
            self.update_status(f"任务 {task_id} 执行出错: {str(e)}")
        finally:
            task['running'] = False
            task['status'] = '已停止'
            self.refresh_task_list()
    
    def refresh_task_list(self):
        """刷新任务列表显示"""
        # 清空现有项
        for item in self.task_tree.get_children():
            self.task_tree.delete(item)
        
        # 添加所有任务
        for task_id, task in self.tasks.items():
            active_text = "是" if task.get('active', True) else "否"
            self.task_tree.insert('', 'end', values=(
                task_id,
                task['key'],
                task['interval'],
                active_text,
                task['status']
            ))
    
    def toggle_task_active_state(self, event):
        """双击切换任务激活状态"""
        selection = self.task_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        task_id = int(self.task_tree.item(item)['values'][0])
        
        if task_id in self.tasks:
            task = self.tasks[task_id]
            # 切换激活状态
            task['active'] = not task.get('active', True)
            active_text = "已激活" if task['active'] else "已禁用"
            self.update_status(f"任务 {task_id} {active_text}")
            
            # 刷新显示
            self.refresh_task_list()
            
            # 保存到文件
            self.save_tasks()
    
    def set_task_control_hotkey(self):
        """设置定时任务控制快捷键"""
        new_hotkey = self.task_control_hotkey_var.get().lower().strip()
        
        # 如果已有快捷键注册，先取消
        if self.task_control_hotkey_registered:
            try:
                keyboard.unhook_key(self.current_task_control_hotkey)
                self.task_control_hotkey_registered = False
            except:
                pass
        
        # 如果快捷键为空，只取消绑定
        if not new_hotkey:
            self.task_control_hotkey_status_var.set("已取消")
            self.update_status("定时任务控制快捷键已取消")
            return
        
        try:
            # 注册新的快捷键
            keyboard.on_press_key(new_hotkey, self.on_task_control_hotkey_pressed)
            
            self.current_task_control_hotkey = new_hotkey
            self.task_control_hotkey_registered = True
            self.task_control_hotkey_status_var.set(f"已设置: {new_hotkey.upper()}")
            self.update_status(f"定时任务控制快捷键 {new_hotkey.upper()} 设置成功")
            
        except Exception as e:
            messagebox.showerror("错误", f"定时任务控制快捷键设置失败: {str(e)}")
            self.task_control_hotkey_status_var.set("设置失败")
    
    def on_task_control_hotkey_pressed(self, e):
        """处理定时任务控制快捷键按下事件"""
        try:
            # 检查当前是否有任务在运行
            running_tasks = [task for task in self.tasks.values() if task['running']]
            
            if running_tasks:
                # 有任务在运行，停止所有任务
                self.stop_all_tasks()
            else:
                # 没有任务在运行，启动所有激活的任务
                self.start_all_active_tasks()
                
        except Exception as e:
            self.update_status(f"定时任务控制快捷键执行失败: {str(e)}")
    
    def save_tasks(self):
        """保存定时任务到文件"""
        try:
            # 准备要保存的数据
            tasks_data = {
                'task_counter': self.task_counter,
                'tasks': {}
            }
            
            # 转换任务数据为可序列化的格式
            for task_id, task in self.tasks.items():
                tasks_data['tasks'][str(task_id)] = {
                    'id': task['id'],
                    'key': task['key'],
                    'interval': task['interval'],
                    'active': task.get('active', True),
                    'status': '已停止',  # 保存时不保存运行状态
                    'running': False
                }
            
            # 写入文件
            with open("定时任务.json", "w", encoding="utf-8") as f:
                json.dump(tasks_data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            self.update_status(f"保存定时任务失败: {str(e)}")
    
    def load_tasks(self):
        """从文件加载定时任务"""
        try:
            if not os.path.exists("定时任务.json"):
                return
                
            with open("定时任务.json", "r", encoding="utf-8") as f:
                tasks_data = json.load(f)
            
            # 清空现有任务
            self.tasks.clear()
            
            # 恢复任务计数器
            self.task_counter = tasks_data.get('task_counter', 0)
            
            # 加载任务数据
            for task_id_str, task_data in tasks_data.get('tasks', {}).items():
                task_id = int(task_id_str)
                task = {
                    'id': task_data['id'],
                    'key': task_data['key'],
                    'interval': task_data['interval'],
                    'active': task_data.get('active', True),
                    'status': '已停止',  # 启动时所有任务都是停止状态
                    'running': False,
                    'thread': None
                }
                
                self.tasks[task_id] = task
            
            # 刷新界面显示
            self.refresh_task_list()
            
            # 更新状态
            task_count = len(self.tasks)
            if task_count > 0:
                self.update_status(f"已加载 {task_count} 个定时任务")
            
        except Exception as e:
            self.update_status(f"加载定时任务失败: {str(e)}")
    
    def start_hotkey_capture(self, target_var, target_entry):
        """开始捕获快捷键"""
        if self.capturing_hotkey:
            return
            
        self.capturing_hotkey = True
        self.current_capture_var = target_var
        self.current_capture_entry = target_entry
        self.captured_keys.clear()
        
        # 清空当前输入框内容并禁用输入框
        target_var.set("按下快捷键...")
        target_entry.config(state='readonly')
        
        # 设置键盘监听，使用suppress参数阻止事件传播
        try:
            self.capture_hook = keyboard.hook(self.on_key_event, suppress=True)
        except Exception as e:
            self.update_status(f"快捷键捕获启动失败: {str(e)}")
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
        
        # 如果没有捕获到按键，恢复原值
        if not self.captured_keys and self.current_capture_var:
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
            
            # 处理特殊键名映射
            key_mapping = {
                'ctrl': 'ctrl',
                'alt': 'alt', 
                'shift': 'shift',
                'cmd': 'cmd',
                'win': 'win',
                'windows': 'win',
                'space': 'space',
                'enter': 'enter',
                'tab': 'tab',
                'backspace': 'backspace',
                'delete': 'delete',
                'escape': 'escape',
                'esc': 'escape',
                'up': 'up',
                'down': 'down',
                'left': 'left',
                'right': 'right',
                'home': 'home',
                'end': 'end',
                'page up': 'page_up',
                'page down': 'page_down',
                'insert': 'insert',
                'caps lock': 'caps_lock'
            }
            
            # 处理F键
            if key_name.startswith('f') and key_name[1:].isdigit():
                mapped_key = key_name
            else:
                mapped_key = key_mapping.get(key_name, key_name)
            
            self.captured_keys.add(mapped_key)
            
            # 构建快捷键字符串
            modifiers = []
            normal_keys = []
            
            # 分离修饰键和普通键
            for key in self.captured_keys:
                if key in ['ctrl', 'alt', 'shift', 'cmd', 'win']:
                    modifiers.append(key)
                else:
                    normal_keys.append(key)
            
            # 构建快捷键字符串
            if modifiers and normal_keys:
                # 有修饰键的组合键
                hotkey_str = '+'.join(sorted(modifiers) + normal_keys)
            elif len(normal_keys) == 1:
                # 单个普通键
                hotkey_str = normal_keys[0]
            elif len(modifiers) == 1 and not normal_keys:
                # 单个修饰键（暂时显示，等待更多按键）
                hotkey_str = modifiers[0] + "+..."
                self.current_capture_var.set(hotkey_str)
                return  # 不结束捕获，等待更多按键
            else:
                # 多个普通键，取最后一个
                hotkey_str = normal_keys[-1] if normal_keys else ""
            
            # 设置结果并结束捕获
            self.current_capture_var.set(hotkey_str)
            
            # 如果不是单独的修饰键，立即停止捕获避免重复输入
            if not (len(self.captured_keys) == 1 and list(self.captured_keys)[0] in ['ctrl', 'alt', 'shift', 'cmd', 'win']):
                # 使用定时器延迟停止捕获，确保界面更新完成
                self.root.after(50, self.stop_hotkey_capture)
            
            # 阻止事件继续传播到其他应用程序
            return True
    
    def start_coordinate_update(self):
        """启动鼠标坐标更新"""
        self.update_mouse_coordinates()
    
    def update_mouse_coordinates(self):
        """更新鼠标坐标显示"""
        try:
            # 获取屏幕坐标
            pos = pyautogui.position()
            self.mouse_coord_var.set(f"X: {pos.x}, Y: {pos.y}")
            
            # 更新POE窗口句柄和相对坐标
            self.update_poe_coordinates(pos.x, pos.y)
            
        except Exception as e:
            self.mouse_coord_var.set("X: -, Y: -")
            self.poe_coord_var.set("X: -, Y: -")
        
        # 每100毫秒更新一次坐标
        self.coordinate_timer = self.root.after(100, self.update_mouse_coordinates)
    
    def find_poe_window(self):
        """查找PathOfExile窗口句柄"""
        try:
            # 查找进程
            for proc in psutil.process_iter(['pid', 'name']):
                if proc.info['name'] == self.target_process_name:
                    pid = proc.info['pid']
                    
                    # 通过进程ID获取窗口句柄
                    found_hwnd = None
                    
                    def enum_windows_callback(hwnd, lparam):
                        nonlocal found_hwnd
                        try:
                            # 获取窗口对应的进程ID
                            window_pid = wintypes.DWORD()
                            ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
                            
                            if window_pid.value == pid:
                                # 检查窗口是否可见
                                if ctypes.windll.user32.IsWindowVisible(hwnd):
                                    # 获取窗口标题长度
                                    title_length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                                    if title_length > 0:
                                        found_hwnd = hwnd
                                        return False  # 停止枚举
                        except:
                            pass
                        return True
                    
                    # 枚举所有窗口找到对应进程的窗口
                    enum_func = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
                    ctypes.windll.user32.EnumWindows(enum_func(enum_windows_callback), 0)
                    
                    if found_hwnd:
                        self.poe_hwnd = found_hwnd
                        return True
            
            self.poe_hwnd = None
            return False
            
        except Exception as e:
            print(f"find_poe_window error: {e}")  # 调试用
            self.poe_hwnd = None
            return False
    
    def get_window_rect(self, hwnd):
        """获取窗口位置和大小"""
        try:
            rect = wintypes.RECT()
            ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
            return (rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)
        except Exception:
            return None
    
    def get_client_rect(self, hwnd):
        """获取窗口客户区位置和大小"""
        try:
            # 获取客户区矩形（相对于窗口）
            client_rect = wintypes.RECT()
            ctypes.windll.user32.GetClientRect(hwnd, ctypes.byref(client_rect))
            
            # 将客户区左上角转换为屏幕坐标
            client_point = wintypes.POINT()
            client_point.x = 0
            client_point.y = 0
            ctypes.windll.user32.ClientToScreen(hwnd, ctypes.byref(client_point))
            
            return (
                client_point.x,  # 客户区左上角X坐标（屏幕坐标）
                client_point.y,  # 客户区左上角Y坐标（屏幕坐标）
                client_rect.right - client_rect.left,  # 客户区宽度
                client_rect.bottom - client_rect.top   # 客户区高度
            )
        except Exception:
            return None
    
    def update_poe_coordinates(self, screen_x, screen_y):
        """更新POE窗口相对坐标"""
        # 每10次更新检查一次窗口句柄（减少性能开销）
        if not hasattr(self, '_poe_check_counter'):
            self._poe_check_counter = 0
        
        self._poe_check_counter += 1
        
        # 每1秒检查一次窗口状态
        if self._poe_check_counter >= 10 or not self.poe_hwnd:
            self._poe_check_counter = 0
            if not self.find_poe_window():
                self.poe_coord_var.set("X: -, Y: - (未找到POE)")
                return
        
        # 获取窗口客户区位置
        if self.poe_hwnd:
            client_rect = self.get_client_rect(self.poe_hwnd)
            if client_rect:
                client_x, client_y, client_width, client_height = client_rect
                
                # 计算相对于客户区的坐标
                relative_x = screen_x - client_x
                relative_y = screen_y - client_y
                
                # 检查鼠标是否在客户区内
                if 0 <= relative_x <= client_width and 0 <= relative_y <= client_height:
                    self.poe_coord_var.set(f"X: {relative_x}, Y: {relative_y}")
                else:
                    self.poe_coord_var.set(f"X: {relative_x}, Y: {relative_y} (客户区外)")
            else:
                self.poe_coord_var.set("X: -, Y: - (客户区错误)")
        else:
            self.poe_coord_var.set("X: -, Y: - (未找到POE)")
    
    def poe_to_screen_coordinates(self, poe_x, poe_y):
        """将POE相对坐标转换为屏幕绝对坐标"""
        if not self.poe_hwnd:
            # 没有找到POE窗口，尝试查找
            if not self.find_poe_window():
                return None, None
        
        # 获取窗口客户区位置
        client_rect = self.get_client_rect(self.poe_hwnd)
        if not client_rect:
            return None, None
            
        client_x, client_y, client_width, client_height = client_rect
        
        # 检查坐标是否在客户区范围内
        if 0 <= poe_x <= client_width and 0 <= poe_y <= client_height:
            screen_x = client_x + poe_x
            screen_y = client_y + poe_y
            return screen_x, screen_y
        else:
            # 坐标超出客户区范围，返回None表示无效
            return None, None
    
    def print_all_processes(self):
        """打印所有进程信息"""
        try:
            # 使用调试文本框或进程文本框
            text_widget = getattr(self, 'debug_text', getattr(self, 'process_text', None))
            if not text_widget:
                return
                
            text_widget.delete(1.0, tk.END)
            text_widget.insert(tk.END, "正在获取所有进程信息...\n\n")
            text_widget.update()
            
            processes_info = []
            
            for proc in psutil.process_iter(['pid', 'name', 'memory_info', 'cpu_percent']):
                try:
                    info = proc.info
                    processes_info.append({
                        'pid': info['pid'],
                        'name': info['name'],
                        'memory': info['memory_info'].rss / 1024 / 1024 if info['memory_info'] else 0,  # MB
                        'cpu': info['cpu_percent'] if info['cpu_percent'] is not None else 0
                    })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            # 按内存使用量排序
            processes_info.sort(key=lambda x: x['memory'], reverse=True)
            
            text_widget.delete(1.0, tk.END)
            text_widget.insert(tk.END, f"找到 {len(processes_info)} 个进程:\n")
            text_widget.insert(tk.END, "-" * 80 + "\n")
            text_widget.insert(tk.END, f"{'PID':<8} {'进程名':<30} {'内存(MB)':<12} {'CPU%':<8}\n")
            text_widget.insert(tk.END, "-" * 80 + "\n")
            
            for proc in processes_info:
                line = f"{proc['pid']:<8} {proc['name']:<30} {proc['memory']:<12.1f} {proc['cpu']:<8.1f}\n"
                text_widget.insert(tk.END, line)
                
                # 高亮显示包含POE相关的进程
                if 'poe' in proc['name'].lower() or 'pathofexile' in proc['name'].lower():
                    # 获取当前行的位置
                    current_line = text_widget.index(tk.INSERT).split('.')[0]
                    line_start = f"{current_line}.0"
                    line_end = f"{current_line}.end"
                    text_widget.tag_add("highlight", line_start, line_end)
                    text_widget.tag_config("highlight", background="yellow")
            
            text_widget.insert(tk.END, "\n注意: 黄色高亮显示的是可能与POE相关的进程")
            self.update_status("已打印所有进程信息")
            
        except Exception as e:
            text_widget = getattr(self, 'debug_text', getattr(self, 'process_text', None))
            if text_widget:
                text_widget.delete(1.0, tk.END)
                text_widget.insert(tk.END, f"获取进程信息失败: {str(e)}")
    
    def debug_find_poe(self):
        """调试查找POE进程"""
        try:
            text_widget = getattr(self, 'debug_text', getattr(self, 'process_text', None))
            if not text_widget:
                return
                
            text_widget.delete(1.0, tk.END)
            text_widget.insert(tk.END, f"正在查找进程: {self.target_process_name}\n\n")
            
            found_processes = []
            
            # 查找所有相关进程
            for proc in psutil.process_iter(['pid', 'name', 'exe', 'cmdline']):
                try:
                    info = proc.info
                    if (self.target_process_name.lower() in info['name'].lower() or 
                        'pathofexile' in info['name'].lower() or
                        'poe' in info['name'].lower()):
                        
                        found_processes.append({
                            'pid': info['pid'],
                            'name': info['name'],
                            'exe': info['exe'] if info['exe'] else 'N/A',
                            'cmdline': ' '.join(info['cmdline']) if info['cmdline'] else 'N/A'
                        })
                        
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            if found_processes:
                text_widget.insert(tk.END, f"找到 {len(found_processes)} 个相关进程:\n")
                text_widget.insert(tk.END, "-" * 80 + "\n")
                
                for i, proc in enumerate(found_processes, 1):
                    text_widget.insert(tk.END, f"进程 {i}:\n")
                    text_widget.insert(tk.END, f"  PID: {proc['pid']}\n")
                    text_widget.insert(tk.END, f"  名称: {proc['name']}\n")
                    text_widget.insert(tk.END, f"  路径: {proc['exe']}\n")
                    text_widget.insert(tk.END, f"  命令行: {proc['cmdline']}\n")
                    
                    # 尝试获取窗口信息
                    try:
                        pid = proc['pid']
                        
                        def enum_windows_callback(hwnd, lparam):
                            try:
                                # 获取窗口对应的进程ID
                                window_pid = wintypes.DWORD()
                                ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
                                
                                if window_pid.value == pid:
                                    if ctypes.windll.user32.IsWindowVisible(hwnd):
                                        # 获取窗口标题
                                        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                                        if length > 0:
                                            title = ctypes.create_unicode_buffer(length + 1)
                                            ctypes.windll.user32.GetWindowTextW(hwnd, title, length + 1)
                                            text_widget.insert(tk.END, f"  窗口句柄: {hwnd}\n")
                                            text_widget.insert(tk.END, f"  窗口标题: {title.value}\n")
                                            
                                            # 获取窗口位置
                                            rect = self.get_window_rect(hwnd)
                                            if rect:
                                                text_widget.insert(tk.END, f"  窗口位置: x={rect[0]}, y={rect[1]}, w={rect[2]}, h={rect[3]}\n")
                            except:
                                pass
                            return True
                        
                        enum_func = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
                        ctypes.windll.user32.EnumWindows(enum_func(enum_windows_callback), 0)
                        
                    except Exception as e:
                        text_widget.insert(tk.END, f"  窗口信息获取失败: {str(e)}\n")
                    
                    text_widget.insert(tk.END, "\n")
                    
            else:
                text_widget.insert(tk.END, "未找到相关进程\n")
                text_widget.insert(tk.END, "\n可能的原因:\n")
                text_widget.insert(tk.END, "1. PathOfExile_x64.exe 进程未运行\n")
                text_widget.insert(tk.END, "2. 进程名称可能不同\n")
                text_widget.insert(tk.END, "3. 权限不足无法访问进程信息\n")
            
            self.update_status("POE进程查找完成")
            
        except Exception as e:
            text_widget = getattr(self, 'debug_text', getattr(self, 'process_text', None))
            if text_widget:
                text_widget.insert(tk.END, f"查找POE进程失败: {str(e)}\n")
    
    def load_item_list(self):
        """加载物品列表"""
        # 检查必要的UI组件是否已创建
        if not hasattr(self, 'item_combobox'):
            return
            
        try:
            # 检查物品文件是否存在
            if not os.path.exists("物品.txt"):
                # 创建默认的物品文件
                self.create_default_item_file()
                return
            
            # 读取物品文件
            with open("物品.txt", "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            # 解析物品数据
            self.item_coordinates.clear()
            item_names = []
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                # 解析格式: 物品名称 x,y
                if ' ' in line:
                    parts = line.rsplit(' ', 1)  # 从右侧分割，只分割一次
                    if len(parts) == 2:
                        item_name = parts[0].strip()
                        coord_str = parts[1].strip()
                        
                        # 解析坐标
                        if ',' in coord_str:
                            try:
                                x_str, y_str = coord_str.split(',')
                                x = int(x_str.strip())
                                y = int(y_str.strip())
                                self.item_coordinates[item_name] = (x, y)
                                item_names.append(item_name)
                            except ValueError:
                                # 坐标格式错误，使用默认值
                                self.item_coordinates[item_name] = (0, 0)
                                item_names.append(item_name)
                        else:
                            # 没有坐标，使用默认值
                            self.item_coordinates[item_name] = (0, 0)
                            item_names.append(item_name)
                else:
                    # 只有物品名称，没有坐标
                    item_name = line
                    self.item_coordinates[item_name] = (0, 0)
                    item_names.append(item_name)
            
            # 更新下拉框
            self.item_combobox['values'] = item_names
            if item_names:
                self.item_combobox.set(item_names[0])
                self.on_item_selected(None)
            
            # 刷新物品列表显示
            self.refresh_item_list()
            self.update_status(f"已加载 {len(item_names)} 个物品")
            
        except Exception as e:
            # 启动时不显示错误对话框，只在状态栏显示
            self.update_status(f"加载物品列表失败: {str(e)}")
            # 创建空的物品数据
            self.item_coordinates = {}
            self.item_combobox['values'] = []
            self.refresh_item_list()
    
    def create_default_item_file(self):
        """创建默认的物品文件"""
        # 检查必要的UI组件是否已创建
        if not hasattr(self, 'item_combobox'):
            return
            
        try:
            default_items = [
                "物品框 0,0",
                "混沌石 0,0",             
                "改造石 0,0",
                "剥离石 0,0",
                "机会石 0,0",
                "崇高石 0,0",
                "富豪石 0,0",
                "点金石 0,0",
                "祝福石 0,0",
                "增幅石 0,0",
                "神圣石 0,0",
                "远古石 0,0",
                "重铸石 0,0",
                "瓦尔宝珠 0,0",
                "蜕变石 0,0"
            ]
            
            with open("物品.txt", "w", encoding="utf-8") as f:
                for item in default_items:
                    f.write(item + "\n")
            
            self.update_status("已创建默认物品文件")
            # 重新加载
            self.load_item_list()
            
        except Exception as e:
            self.update_status(f"创建默认物品文件失败: {str(e)}")
    
    def on_item_selected(self, event):
        """物品选择变化时更新坐标显示"""
        selected_item = self.item_var.get()
        if selected_item and selected_item in self.item_coordinates:
            x, y = self.item_coordinates[selected_item]
            self.current_item_coord_var.set(f"X: {x}, Y: {y}")
        else:
            self.current_item_coord_var.set("X: -, Y: -")
    
    def set_item_coordinate(self):
        """设置当前选中物品的坐标为鼠标当前位置"""
        selected_item = self.item_var.get()
        if not selected_item:
            messagebox.showwarning("警告", "请先选择一个物品")
            return
        
        # 获取当前鼠标的POE相对坐标
        try:
            pos = pyautogui.position()
            screen_x, screen_y = pos.x, pos.y
            
            # 如果找到POE窗口，使用相对坐标
            if self.poe_hwnd:
                client_rect = self.get_client_rect(self.poe_hwnd)
                if client_rect:
                    client_x, client_y, client_width, client_height = client_rect
                    relative_x = screen_x - client_x
                    relative_y = screen_y - client_y
                    
                    # 检查是否在POE窗口内
                    if 0 <= relative_x <= client_width and 0 <= relative_y <= client_height:
                        # 更新物品坐标
                        self.item_coordinates[selected_item] = (relative_x, relative_y)
                        self.current_item_coord_var.set(f"X: {relative_x}, Y: {relative_y}")
                        self.refresh_item_list()
                        self.update_status(f"已设置 {selected_item} 坐标: ({relative_x}, {relative_y})")
                    else:
                        messagebox.showwarning("警告", "鼠标不在POE窗口客户区内")
                else:
                    messagebox.showerror("错误", "无法获取POE窗口客户区信息")
            else:
                messagebox.showerror("错误", "未找到POE窗口")
                
        except Exception as e:
            messagebox.showerror("错误", f"获取坐标失败: {str(e)}")
    
    def save_item_coordinates(self):
        """保存物品坐标到文件"""
        try:
            with open("物品.txt", "w", encoding="utf-8") as f:
                for item_name, (x, y) in self.item_coordinates.items():
                    f.write(f"{item_name} {x},{y}\n")
            
            messagebox.showinfo("成功", "物品坐标已保存到 物品.txt")
            self.update_status("物品坐标已保存")
            
        except Exception as e:
            messagebox.showerror("错误", f"保存坐标失败: {str(e)}")
    
    def reset_all_coordinates(self):
        """重置所有物品坐标为默认值"""
        if messagebox.askyesno("确认", "确定要重置所有物品坐标为 (0, 0) 吗？"):
            for item_name in self.item_coordinates:
                self.item_coordinates[item_name] = (0, 0)
            
            # 更新当前显示
            self.on_item_selected(None)
            self.refresh_item_list()
            self.update_status("所有物品坐标已重置")
    
    def refresh_item_list(self):
        """刷新物品列表显示"""
        # 清空现有项
        for item in self.item_tree.get_children():
            self.item_tree.delete(item)
        
        # 添加所有物品
        for item_name, (x, y) in self.item_coordinates.items():
            self.item_tree.insert('', 'end', values=(item_name, x, y))
    
    def set_coord_hotkey(self):
        """设置物品坐标快捷键"""
        new_hotkey = self.coord_hotkey_var.get().lower().strip()
        
        # 如果已有快捷键注册，先取消
        if self.coord_hotkey_registered:
            try:
                keyboard.unhook_key(self.current_coord_hotkey)
                self.coord_hotkey_registered = False
            except:
                pass
        
        # 如果快捷键为空，只取消绑定
        if not new_hotkey:
            self.coord_hotkey_status_var.set("已取消")
            self.update_status("物品坐标快捷键已取消")
            return
        
        try:
            # 注册新的快捷键
            keyboard.on_press_key(new_hotkey, self.on_coord_hotkey_pressed)
            
            self.current_coord_hotkey = new_hotkey
            self.coord_hotkey_registered = True
            self.coord_hotkey_status_var.set(f"已设置: {new_hotkey.upper()}")
            self.update_status(f"物品坐标快捷键 {new_hotkey.upper()} 设置成功")
            
        except Exception as e:
            messagebox.showerror("错误", f"物品坐标快捷键设置失败: {str(e)}")
            self.coord_hotkey_status_var.set("设置失败")
    
    def on_coord_hotkey_pressed(self, e):
        """处理物品坐标快捷键按下事件"""
        try:
            # 检查是否有选中的物品
            selected_item = self.item_var.get() if hasattr(self, 'item_var') else None
            if not selected_item:
                self.update_status("请先选择一个物品")
                return
            
            # 获取当前鼠标的POE相对坐标
            pos = pyautogui.position()
            screen_x, screen_y = pos.x, pos.y
            
            # 如果找到POE窗口，使用相对坐标
            if self.poe_hwnd:
                client_rect = self.get_client_rect(self.poe_hwnd)
                if client_rect:
                    client_x, client_y, client_width, client_height = client_rect
                    relative_x = screen_x - client_x
                    relative_y = screen_y - client_y
                    
                    # 检查是否在POE窗口内
                    if 0 <= relative_x <= client_width and 0 <= relative_y <= client_height:
                        # 更新物品坐标
                        self.item_coordinates[selected_item] = (relative_x, relative_y)
                        if hasattr(self, 'current_item_coord_var'):
                            self.current_item_coord_var.set(f"X: {relative_x}, Y: {relative_y}")
                        if hasattr(self, 'item_tree'):
                            self.refresh_item_list()
                        self.update_status(f"快捷键设置 {selected_item} 坐标: ({relative_x}, {relative_y})")
                    else:
                        self.update_status("鼠标不在POE窗口客户区内")
                else:
                    self.update_status("无法获取POE窗口客户区信息")
            else:
                self.update_status("未找到POE窗口")
                
        except Exception as e:
            self.update_status(f"快捷键获取坐标失败: {str(e)}")
    
    def refresh_currency_list(self):
        """刷新通货列表"""
        if hasattr(self, 'reforge_currency_combobox') and hasattr(self, 'item_coordinates'):
            currency_names = list(self.item_coordinates.keys())
            self.reforge_currency_combobox['values'] = currency_names
    
    def add_reforge_task(self):
        """添加洗练任务"""
        task_name = self.reforge_task_name_var.get().strip()
        loop_count_str = self.reforge_loop_count_var.get().strip()
        interval_str = self.reforge_interval_var.get().strip()
        
        # 验证输入
        if not task_name:
            messagebox.showerror("错误", "请输入任务名称")
            return
        
        try:
            loop_count = int(loop_count_str)
            if loop_count < 1:
                messagebox.showerror("错误", "循环次数必须大于0")
                return
        except ValueError:
            messagebox.showerror("错误", "请输入有效的循环次数")
            return
        
        try:
            interval = float(interval_str)
            if interval < 0.1:
                messagebox.showerror("错误", "间隔时间不能小于0.1秒")
                return
        except ValueError:
            messagebox.showerror("错误", "请输入有效的间隔时间")
            return
        
        # 创建新任务
        self.reforge_task_counter += 1
        task_id = self.reforge_task_counter
        
        task = {
            'id': task_id,
            'name': task_name,
            'loop_count': loop_count,
            'interval': interval,
            'status': '已停止',
            'running': False,
            'execution_steps': []  # 初始化执行步骤
        }
        
        self.reforge_tasks[task_id] = task
        
        # 保存任务到文件
        self.save_reforge_tasks()
        
        # 更新任务列表显示
        self.refresh_reforge_task_list()
        
        # 清空输入框
        self.reforge_task_name_var.set("")
        self.reforge_loop_count_var.set("1")
        self.reforge_interval_var.set("1.0")
        
        self.update_status(f"洗练任务 {task_name} 添加成功")
    
    def toggle_reforge_task(self, task_id):
        """切换洗练任务运行状态"""
        if task_id not in self.reforge_tasks:
            return
        
        task = self.reforge_tasks[task_id]
        
        if task['running']:
            # 停止任务
            task['running'] = False
            task['status'] = '已停止'
            self.current_running_task = None
            if hasattr(self, 'current_running_task_var'):
                self.current_running_task_var.set("无")
            
            # 停止任务时释放所有按下的按键
            if self.pressed_keys:
                self.update_status("洗练任务已停止，正在释放按下的按键...")
                self.release_all_pressed_keys()
            else:
                self.update_status(f"洗练任务 {task['name']} 已停止")
        else:
            # 检查是否有其他任务正在运行
            if self.current_running_task is not None:
                running_task = self.reforge_tasks.get(self.current_running_task)
                if running_task and running_task['running']:
                    self.update_status(f"任务 {running_task['name']} 正在运行，请先停止")
                    return
            
            # 启动任务
            task['running'] = True
            task['status'] = '运行中'
            self.current_running_task = task_id
            if hasattr(self, 'current_running_task_var'):
                self.current_running_task_var.set(task['name'])
            threading.Thread(target=self.reforge_task_worker, args=(task_id,), daemon=True).start()
            self.update_status(f"洗练任务 {task['name']} 已启动")
        
        self.refresh_reforge_task_list()
    
    def reforge_task_worker(self, task_id):
        """洗练任务工作线程"""
        task = self.reforge_tasks[task_id]
        loop_count = 0
        
        self.update_status(f"【任务开始】{task['name']} - 准备执行洗练操作")
        while task['running'] and loop_count < task['loop_count']:
            try:
                loop_count += 1
                self.update_status(f"【第{loop_count}轮】开始执行洗练任务: {task['name']}")
                
                # 执行任务中定义的步骤（支持内部循环）
                if 'execution_steps' in task:
                    self.execute_steps_with_loops(task['execution_steps'], task)
    
                
                # 等待下次循环
                if task['running'] and loop_count < task['loop_count']:
                    interval_ms = float(task['interval']) * 1000
                    self.update_status(f"【第{loop_count}轮完成】等待 {interval_ms:.0f}ms 后执行下一轮")
                    time.sleep(task['interval'])
                
            except Exception as e:
                self.update_status(f"【错误】洗练任务 {task['name']} 第{loop_count}轮执行出错: {str(e)}")
                break
        # 任务结束时更新状态
        if task_id in self.reforge_tasks:
            self.reforge_tasks[task_id]['status'] = '已停止'
            self.reforge_tasks[task_id]['running'] = False
            if self.current_running_task == task_id:
                self.current_running_task = None
                if hasattr(self, 'current_running_task_var'):
                    self.current_running_task_var.set("无")
            self.update_status(f"【任务结束】{task['name']} 已停止，共执行了 {loop_count} 轮洗练")
            self.refresh_reforge_task_list()
    
    def execute_step(self, step_type, params):
        """执行任务步骤"""
        try:
            if step_type == "mouse_move":
                # 鼠标移动
                if params['type'] == 'coordinate':
                    poe_x, poe_y = params['x'], params['y']
                    # 将POE坐标转换为屏幕坐标
                    screen_x, screen_y = self.poe_to_screen_coordinates(poe_x, poe_y)
                    
                    if screen_x is not None and screen_y is not None:
                        pyautogui.moveTo(screen_x, screen_y)
                        self.update_status(f"   ✓ 鼠标移动到POE坐标 ({poe_x}, {poe_y}) -> 屏幕坐标 ({screen_x}, {screen_y})")
                    else:
                        self.update_status(f"   ⚠ 警告：POE坐标 ({poe_x}, {poe_y}) 无效或POE窗口未找到")
                elif params['type'] == 'item':
                    item_name = params['item_name']
                    if hasattr(self, 'item_coordinates') and item_name in self.item_coordinates:
                        poe_x, poe_y = self.item_coordinates[item_name]
                        # 将POE坐标转换为屏幕坐标
                        screen_x, screen_y = self.poe_to_screen_coordinates(poe_x, poe_y)
                        
                        if screen_x is not None and screen_y is not None:
                            pyautogui.moveTo(screen_x, screen_y)
                            self.update_status(f"   ✓ 鼠标移动到物品 {item_name} POE坐标 ({poe_x}, {poe_y}) -> 屏幕坐标 ({screen_x}, {screen_y})")
                        else:
                            self.update_status(f"   ⚠ 警告：物品 {item_name} POE坐标 ({poe_x}, {poe_y}) 无效或POE窗口未找到")
                    else:
                        self.update_status(f"   ⚠ 警告：物品 {item_name} 坐标未设置")
                    
            elif step_type == "delay":
                # 延迟
                delay_ms = params['delay_ms']
                time.sleep(delay_ms / 1000.0)
                self.update_status(f"   ✓ 延迟 {delay_ms} 毫秒")
                
            elif step_type == "click":
                # 点击
                click_type = params['click_type']
                if click_type == "左键点击":
                    pyautogui.click()
                    self.update_status(f"   ✓ 执行左键点击")
                elif click_type == "右键点击":
                    pyautogui.rightClick()
                    self.update_status(f"   ✓ 执行右键点击")
                    
            elif step_type == "keyboard":
                # 键盘操作
                action = params['action']
                key = params['key']
                
                if action == "press":
                    # 完整按键（按下+松开）
                    pyautogui.press(key)
                    self.update_status(f"   ✓ 按键 {key.upper()}")
                elif action == "keydown":
                    # 按下并保持
                    pyautogui.keyDown(key)
                    self.pressed_keys.add(key.lower())  # 记录按下的按键
                    self.update_status(f"   ✓ 按下 {key.upper()}")
                elif action == "keyup":
                    # 松开按键
                    pyautogui.keyUp(key)
                    self.pressed_keys.discard(key.lower())  # 移除松开的按键
                    self.update_status(f"   ✓ 松开 {key.upper()}")
                    
            elif step_type == "reforge_item":
                # 洗物品流程：循环检查物品直到符合条件
                self.update_status(f"   → 开始洗物品流程...")        
                # 获取物品信息：按住CTRL+ALT，按C，松开CTRL+ALT，读取剪切板
                # 按住 CTRL 和 ALT
                pyautogui.keyDown('ctrl')
                pyautogui.keyDown('alt')
                
                # 按 C 键
                pyautogui.press('c')
                
                # 松开 CTRL 和 ALT
                pyautogui.keyUp('alt')
                pyautogui.keyUp('ctrl')
                
                # 等待 50 毫秒
                time.sleep(0.05)
                
                # 读取剪切板内容
                try:
                    import pyperclip
                    clipboard_data = pyperclip.paste()
                    if clipboard_data:       
                        # 解析物品数据，传入洗物品的词缀条件进行对比
                        reforge_criteria = {
                            'include_affixes': params.get('include_affixes', []),
                            'exclude_affixes': params.get('exclude_affixes', [])
                        }
                        item_info = self.parse_item_data(clipboard_data, reforge_criteria)
                        
                        # 检查对比结果
                        if item_info and 'comparison_result' in item_info:
                            comparison_result = item_info['comparison_result']
                            if comparison_result.get('overall_match', False):
                                include_count = len(comparison_result.get('include_results', []))
                                exclude_count = len(comparison_result.get('exclude_results', []))
                                self.update_status(f"   ✓ 地图符合洗练条件！(包含:{include_count}个 排除:{exclude_count}个)")
                                return True  # 符合条件，完成当前步骤
                            else:
                                include_met = comparison_result.get('meet_include_criteria', True)
                                exclude_met = comparison_result.get('meet_exclude_criteria', True)
                                status_msg = f"包含条件:{'✓' if include_met else '✗'} 排除条件:{'✓' if exclude_met else '✗'}"
                                self.update_status(f"   → 地图不符合条件 ({status_msg})")

                        else:
                            self.update_status(f"   ⚠ 未获得有效的物品解析结果")

                    else:
                        self.update_status(f"   ⚠ 剪切板为空，未获取到物品信息")
                            
                except ImportError:
                    self.update_status(f"   ✗ 缺少pyperclip模块，无法读取剪切板")
                except Exception as e:
                    self.update_status(f"   ✗ 读取剪切板失败: {str(e)}")
                         
            else:
                self.update_status(f"   ⚠ 未知步骤类型: {step_type}")
                
        except Exception as e:
            self.update_status(f"   ✗ 步骤执行失败: {str(e)}")
        
        return False  # 默认返回False，表示正常执行
    
    def release_all_pressed_keys(self):
        """释放所有当前按下的按键"""
        if self.pressed_keys:
            self.update_status(f"   → 正在释放按下的按键: {', '.join(key.upper() for key in self.pressed_keys)}")
            for key in list(self.pressed_keys):  # 使用list()复制，避免在迭代时修改set
                try:
                    pyautogui.keyUp(key)
                    self.update_status(f"   ✓ 自动松开 {key.upper()}")
                except Exception as e:
                    self.update_status(f"   ⚠ 松开 {key.upper()} 失败: {str(e)}")
            self.pressed_keys.clear()
        else:
            self.update_status(f"   ✓ 没有需要释放的按键")
    
    def execute_steps_with_loops(self, execution_steps, task):
        """执行步骤序列，支持内部循环"""
        total_steps = len(execution_steps)
        step_index = 0
        loop_stack = []  # 循环栈，用于处理嵌套循环
        
        while step_index < len(execution_steps):
            if not task['running']:  # 检查任务是否被停止
                break         
            step_info = execution_steps[step_index]
            step_num = step_info['step']
            step_type = step_info['type']
            params = step_info['params']
            description = step_info['description']
            
            self.update_status(f"【步骤{step_num}/{total_steps}】{description}")
            
            if step_type == 'loop_start':
                # 开始循环
                loop_count = params.get('loop_count', 1)
                interval = params.get('interval', 0.0)
                
                # 查找对应的loop_end
                loop_end_index = self.find_matching_loop_end(execution_steps, step_index)
                if loop_end_index == -1:
                    self.update_status(f"   ⚠ 警告：未找到匹配的'停止循环'，跳过此循环")
                    step_index += 1
                    continue
                
                # 将循环信息推入栈
                loop_info = {
                    'start_index': step_index,
                    'end_index': loop_end_index,
                    'current_count': 0,
                    'max_count': loop_count,
                    'interval': interval,
                    'is_infinite': loop_count == 0
                }
                loop_stack.append(loop_info)
                
                # 如果是无限循环或者还有次数，执行循环体
                if loop_info['is_infinite'] or loop_info['current_count'] < loop_info['max_count']:
                    loop_info['current_count'] += 1
                    count_desc = f"第{loop_info['current_count']}次" if not loop_info['is_infinite'] else f"第{loop_info['current_count']}次(∞)"
                    self.update_status(f"   → 开始循环 {count_desc}")
                    step_index += 1  # 跳到循环体内第一个步骤
                else:
                    # 循环次数已满，跳过整个循环
                    loop_stack.pop()
                    step_index = loop_end_index + 1
                    
            elif step_type == 'loop_end':
                # 停止循环
                if not loop_stack:
                    self.update_status(f"   ⚠ 警告：找到'停止循环'但没有对应的'开始循环'")
                    step_index += 1
                    continue
                
                loop_info = loop_stack[-1]
                
                # 检查是否需要继续循环
                if loop_info['is_infinite'] or loop_info['current_count'] < loop_info['max_count']:
                    # 等待循环间隔
                    if loop_info['interval'] > 0:
                        self.update_status(f"   → 循环间隔等待 {loop_info['interval']}秒...")
                        time.sleep(loop_info['interval'])
                    
                    # 继续下一次循环
                    loop_info['current_count'] += 1
                    count_desc = f"第{loop_info['current_count']}次" if not loop_info['is_infinite'] else f"第{loop_info['current_count']}次(∞)"
                    self.update_status(f"   → 开始循环 {count_desc}")
                    step_index = loop_info['start_index'] + 1  # 跳回循环体开始
                else:
                    # 循环结束
                    self.update_status(f"   ✓ 循环完成 (共{loop_info['current_count']}次)")
                    loop_stack.pop()
                    step_index += 1
                    
            else:
                # 普通步骤，直接执行
                result = self.execute_step(step_type, params)
                if result is True:
                    # 如果execute_step返回True，跳出当前循环
                    if loop_stack:
                        # 有活动循环，跳出当前循环
                        loop_info = loop_stack[-1]
                        self.update_status(f"   ✓ 条件满足，跳出循环")
                        loop_stack.pop()
                        step_index = loop_info['end_index'] + 1
                    else:
                        # 没有循环，正常继续
                        task['running'] = False
                        break
                else:
                    step_index += 1
        
        # 任务执行结束，释放所有按下的按键
        if self.pressed_keys:
            self.update_status("任务执行完成，正在释放按下的按键...")
            self.release_all_pressed_keys()
    
    def find_matching_loop_end(self, execution_steps, loop_start_index):
        """查找与loop_start匹配的loop_end索引"""
        nested_level = 0
        for i in range(loop_start_index + 1, len(execution_steps)):
            if execution_steps[i]['type'] == 'loop_start':
                nested_level += 1
            elif execution_steps[i]['type'] == 'loop_end':
                if nested_level == 0:
                    return i
                nested_level -= 1
        return -1  # 未找到匹配的loop_end
    
    def stop_current_task(self):
        """停止当前正在运行的任务"""
        if self.current_running_task and self.current_running_task in self.reforge_tasks:
            task = self.reforge_tasks[self.current_running_task]
            task['running'] = False
            task['status'] = '已停止'
            self.current_running_task = None
            
            # 更新UI状态
            if hasattr(self, 'current_running_task_var'):
                self.current_running_task_var.set("无")
            
            # 刷新任务列表显示
            self.refresh_reforge_task_list()
            
            # 停止任务时释放所有按下的按键
            if self.pressed_keys:
                self.update_status("任务已停止，正在释放按下的按键...")
                self.release_all_pressed_keys()
            else:
                self.update_status(f"任务已停止")
    
    def delete_selected_reforge_task(self):
        """删除选中的洗练任务"""
        selection = self.reforge_task_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要删除的任务")
            return
        
        item = selection[0]
        task_name = self.reforge_task_tree.item(item)['values'][0]
        
        # 找到对应的任务ID
        task_id = None
        for tid, task in self.reforge_tasks.items():
            if task['name'] == task_name:
                task_id = tid
                break
        
        if task_id and task_id in self.reforge_tasks:
            task = self.reforge_tasks[task_id]
            
            # 停止任务
            if task['running']:
                task['running'] = False
            
            # 删除任务
            del self.reforge_tasks[task_id]
            
            # 保存任务到文件
            self.save_reforge_tasks()
            
            self.update_status(f"洗练任务 {task_name} 已删除")
            self.refresh_reforge_task_list()
    
    def clear_all_reforge_tasks(self):
        """清空所有洗练任务"""
        if not self.reforge_tasks:
            messagebox.showinfo("提示", "没有任务需要清空")
            return
        
        if messagebox.askyesno("确认", "确定要清空所有洗练任务吗？"):
            # 停止所有运行中的任务
            for task_id, task in self.reforge_tasks.items():
                if task['running']:
                    task['running'] = False
            
            self.reforge_tasks.clear()
            self.reforge_task_counter = 0
            
            # 保存任务到文件
            self.save_reforge_tasks()
            
            self.update_status("所有洗练任务已清空")
            self.refresh_reforge_task_list()
    
    def refresh_reforge_task_list(self):
        """刷新洗练任务列表显示（保持选中状态）"""
        if not hasattr(self, 'reforge_task_tree'):
            return
            
        # 确保在主线程中执行GUI更新
        def update_gui():
            try:
                # 使用保存的选中任务ID
                selected_task_id = self.selected_reforge_task_id
                
                # 清空现有项
                for item in self.reforge_task_tree.get_children():
                    self.reforge_task_tree.delete(item)
                
                # 添加所有任务并记录项目ID
                item_to_select = None
                for index, (task_id, task) in enumerate(self.reforge_tasks.items()):
                    item_id = self.reforge_task_tree.insert('', 'end', values=(
                        task['name'],
                        task['loop_count'],
                        task['interval'],
                        task['status']
                    ))
                    
                    # 如果这是之前选中的任务，记录新的item_id
                    if selected_task_id and task_id == selected_task_id:
                        item_to_select = item_id
                
                # 恢复选中状态
                if item_to_select:
                    self.reforge_task_tree.selection_set(item_to_select)
                    self.reforge_task_tree.focus(item_to_select)
                    
            except tk.TclError:
                # 忽略GUI组件已销毁或不可用的错误
                pass
        
        # 使用after方法确保在主线程中执行
        self.root.after(0, update_gui)
    
    def on_reforge_task_select(self, event):
        """处理洗练任务选择变化事件"""
        try:
            selection = self.reforge_task_tree.selection()
            if selection:
                # 获取选中项在树中的索引
                selected_index = self.reforge_task_tree.index(selection[0])
                # 根据索引找到对应的任务ID
                task_ids = list(self.reforge_tasks.keys())
                if 0 <= selected_index < len(task_ids):
                    self.selected_reforge_task_id = task_ids[selected_index]
                else:
                    self.selected_reforge_task_id = None
            else:
                self.selected_reforge_task_id = None
        except (IndexError, tk.TclError, ValueError):
            self.selected_reforge_task_id = None
    
    def on_reforge_task_double_click(self, event):
        """处理洗练任务双击事件"""
        print("双击事件被触发")  # 调试信息
        self.update_status("双击事件被触发")  # 在状态栏显示
        
        selection = self.reforge_task_tree.selection()
        if not selection:
            print("没有选中的项")
            self.update_status("没有选中的项")
            return
        
        item = selection[0]
        task_name = str(self.reforge_task_tree.item(item)['values'][0])  # 确保转换为字符串
        print(f"选中的任务: {task_name} (类型: {type(task_name)})")
        self.update_status(f"选中的任务: {task_name}")
        
        # 调试：打印所有任务
        print(f"当前所有任务: {list(self.reforge_tasks.keys())}")
        for task_id, task in self.reforge_tasks.items():
            print(f"任务ID {task_id}: {task}")
        
        # 找到对应的任务
        task = None
        for task_id, t in self.reforge_tasks.items():
            print(f"比较任务名称: '{t['name']}' (类型: {type(t['name'])}) vs '{task_name}' (类型: {type(task_name)})")
            if str(t['name']) == str(task_name):  # 确保都转换为字符串进行比较
                task = t
                break
        
        if task:
            print(f"找到任务，准备打开编辑窗口: {task}")
            self.update_status(f"打开编辑窗口: {task['name']}")
            self.open_task_edit_window(task)
        else:
            print("未找到对应的任务")
            print(f"搜索的任务名称: '{task_name}' (长度: {len(task_name)})")
            self.update_status("未找到对应的任务")
    
    def open_task_edit_window(self, task):
        """打开任务编辑窗口"""
        # 检查是否已经打开了编辑窗口
        if hasattr(self, 'edit_window'):
            try:
                if self.edit_window.winfo_exists():
                    self.edit_window.lift()  # 将窗口置于前台
                    return
            except tk.TclError:
                # 窗口已被销毁，继续创建新窗口
                pass
        
        # 创建新的编辑窗口
        self.edit_window = tk.Toplevel(self.root)
        self.edit_window.title(f"编辑任务 - {task['name']}")
        self.edit_window.geometry("1280x800")
        self.edit_window.transient(self.root)  # 设置为主窗口的子窗口
        self.edit_window.grab_set()  # 模态窗口
        
        # 居中显示窗口
        self.edit_window.update_idletasks()
        x = (self.edit_window.winfo_screenwidth() // 2) - (1280 // 2)
        y = (self.edit_window.winfo_screenheight() // 2) - (800 // 2)
        self.edit_window.geometry(f"1280x800+{x}+{y}")
        
        # 存储当前编辑的任务
        self.current_edit_task = task
        
        # 创建编辑窗口内容
        self.create_edit_window_content()
    
    def save_reforge_tasks(self):
        """保存洗练任务到文件"""
        try:
            # 准备要保存的数据
            tasks_data = {
                'task_counter': self.reforge_task_counter,
                'tasks': {}
            }
            
            # 转换任务数据为可序列化的格式
            for task_id, task in self.reforge_tasks.items():
                tasks_data['tasks'][str(task_id)] = {
                    'id': task['id'],
                    'name': task['name'],
                    'loop_count': task['loop_count'],
                    'interval': task['interval'],
                    'status': task['status'],
                    'running': False,  # 保存时不保存运行状态
                    'execution_steps': task.get('execution_steps', [])  # 保存执行步骤
                }
            
            # 保存到文件
            with open("洗练任务.json", "w", encoding="utf-8") as f:
                json.dump(tasks_data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            self.update_status(f"保存洗练任务失败: {str(e)}")
    
    def load_reforge_tasks(self):
        """从文件加载洗练任务"""
        try:
            if not os.path.exists("洗练任务.json"):
                return
                
            with open("洗练任务.json", "r", encoding="utf-8") as f:
                tasks_data = json.load(f)
            
            # 恢复任务计数器
            self.reforge_task_counter = tasks_data.get('task_counter', 0)
            
            # 恢复任务数据
            self.reforge_tasks.clear()
            for task_id_str, task_data in tasks_data.get('tasks', {}).items():
                task_id = int(task_id_str)
                task = {
                    'id': task_data['id'],
                    'name': task_data['name'],
                    'loop_count': task_data['loop_count'],
                    'interval': task_data['interval'],
                    'status': '已停止',  # 启动时所有任务都是停止状态
                    'running': False,
                    'execution_steps': task_data.get('execution_steps', [])  # 加载执行步骤
                }
                self.reforge_tasks[task_id] = task
            
            # 刷新任务列表显示
            self.refresh_reforge_task_list()
            
            if self.reforge_tasks:
                self.update_status(f"已加载 {len(self.reforge_tasks)} 个洗练任务")
            
        except Exception as e:
            self.update_status(f"加载洗练任务失败: {str(e)}")
    
    def create_edit_window_content(self):
        """创建编辑窗口内容"""
        # 主框架
        main_frame = ttk.Frame(self.edit_window, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置网格权重
        self.edit_window.columnconfigure(0, weight=1)
        self.edit_window.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(1, weight=1)
        
        # 左侧功能选择区域
        function_frame = ttk.LabelFrame(main_frame, text="功能选择", padding="10")
        function_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 10), rowspan=2)
        
        # 功能按钮
        ttk.Button(function_frame, text="延迟", command=lambda: self.add_function("delay")).grid(row=0, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="鼠标移动", command=lambda: self.add_function("mouse_move")).grid(row=1, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="左键点击", command=lambda: self.add_function("left_click")).grid(row=2, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="右键点击", command=lambda: self.add_function("right_click")).grid(row=3, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="键盘操作", command=lambda: self.add_function("keyboard")).grid(row=4, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="开始循环", command=lambda: self.add_function("loop_start")).grid(row=5, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="停止循环", command=lambda: self.add_function("loop_end")).grid(row=6, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="洗物品", command=lambda: self.add_function("reforge_item")).grid(row=7, column=0, pady=2, sticky=(tk.W, tk.E))
        
        function_frame.columnconfigure(0, weight=1)
        
        # 右上：任务信息
        info_frame = ttk.LabelFrame(main_frame, text="任务信息", padding="10")
        info_frame.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 任务名称
        ttk.Label(info_frame, text="任务名称:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.edit_task_name_var = tk.StringVar(value=self.current_edit_task['name'])
        ttk.Entry(info_frame, textvariable=self.edit_task_name_var, width=20).grid(row=0, column=1, padx=(0, 20))
        
        # 循环次数
        ttk.Label(info_frame, text="循环次数:").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
        self.edit_loop_count_var = tk.StringVar(value=str(self.current_edit_task['loop_count']))
        ttk.Spinbox(info_frame, from_=1, to=9999, textvariable=self.edit_loop_count_var, width=10).grid(row=0, column=3, padx=(0, 20))
        
        # 间隔时间
        ttk.Label(info_frame, text="间隔时间(秒):").grid(row=0, column=4, sticky=tk.W, padx=(0, 5))
        self.edit_interval_var = tk.StringVar(value=str(self.current_edit_task['interval']))
        ttk.Spinbox(info_frame, from_=0.1, to=60.0, increment=0.1, textvariable=self.edit_interval_var, width=10).grid(row=0, column=5)
        
        # 右下：执行列表
        exec_frame = ttk.LabelFrame(main_frame, text="执行列表", padding="10")
        exec_frame.grid(row=1, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
        exec_frame.columnconfigure(0, weight=1)
        exec_frame.rowconfigure(0, weight=1)
        
        # 创建Treeview显示执行列表
        exec_columns = ('步骤', '功能', '参数', '描述')
        self.exec_tree = ttk.Treeview(exec_frame, columns=exec_columns, show='headings', height=15)
        
        # 设置列标题和宽度
        self.exec_tree.heading('步骤', text='步骤')
        self.exec_tree.heading('功能', text='功能')
        self.exec_tree.heading('参数', text='参数')
        self.exec_tree.heading('描述', text='描述')
        
        self.exec_tree.column('步骤', width=60)
        self.exec_tree.column('功能', width=100)
        self.exec_tree.column('参数', width=200)
        self.exec_tree.column('描述', width=300)
        
        self.exec_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 绑定双击编辑事件
        self.exec_tree.bind('<Double-1>', self.edit_execution_step)
        
        # 滚动条
        exec_scrollbar = ttk.Scrollbar(exec_frame, orient=tk.VERTICAL, command=self.exec_tree.yview)
        exec_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.exec_tree.configure(yscrollcommand=exec_scrollbar.set)
        
        # 底部按钮区域
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, columnspan=2, pady=(10, 0))
        
        ttk.Button(button_frame, text="删除选中", command=self.delete_selected_function).grid(row=0, column=0, padx=5)
        ttk.Button(button_frame, text="清空列表", command=self.clear_function_list).grid(row=0, column=1, padx=5)
        ttk.Button(button_frame, text="上移", command=self.move_function_up).grid(row=0, column=2, padx=5)
        ttk.Button(button_frame, text="下移", command=self.move_function_down).grid(row=0, column=3, padx=5)
        ttk.Button(button_frame, text="批量修改延迟", command=self.batch_edit_delays).grid(row=0, column=4, padx=5)
        ttk.Button(button_frame, text="保存任务", command=self.save_current_task).grid(row=0, column=5, padx=20)
        ttk.Button(button_frame, text="关闭", command=self.edit_window.destroy).grid(row=0, column=6, padx=5)
        
        # 初始化执行步骤列表
        self.execution_steps = self.current_edit_task.get('execution_steps', []).copy()
        self.step_counter = len(self.execution_steps)
        
        # 加载现有的执行步骤
        self.refresh_execution_list()
    
    def add_function(self, function_type):
        """添加功能到执行列表"""
        if function_type == "delay":
            self.add_delay_function()
        elif function_type == "mouse_move":
            self.add_mouse_move_function()
        elif function_type == "left_click":
            self.add_click_function("左键点击")
        elif function_type == "right_click":
            self.add_click_function("右键点击")
        elif function_type == "keyboard":
            self.add_keyboard_function()
        elif function_type == "loop_start":
            self.add_loop_start_function()
        elif function_type == "loop_end":
            self.add_loop_end_function()
        elif function_type == "reforge_item":
            self.add_reforge_item_function()
    
    def add_delay_function(self):
        """添加延迟功能"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("设置延迟时间")
        dialog.geometry("300x150")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 150
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 75
        dialog.geometry(f"300x150+{x}+{y}")
        
        # 输入框
        ttk.Label(dialog, text="延迟时间(毫秒):").pack(pady=10)
        delay_var = tk.StringVar(value="100")
        delay_entry = ttk.Entry(dialog, textvariable=delay_var, width=15)
        delay_entry.pack(pady=5)
        delay_entry.focus()
        
        # 按钮
        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)
        
        def confirm():
            try:
                delay_ms = int(delay_var.get())
                if delay_ms < 1:
                    messagebox.showerror("错误", "延迟时间必须大于0毫秒")
                    return
                
                self.step_counter += 1
                step = {
                    'step': self.step_counter,
                    'type': 'delay',
                    'params': {'delay_ms': delay_ms},
                    'description': f"延迟 {delay_ms} 毫秒"
                }
                self.execution_steps.append(step)
                self.refresh_execution_list()
                dialog.destroy()
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数字")
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
    
    def add_mouse_move_function(self):
        """添加鼠标移动功能"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("设置鼠标移动")
        dialog.geometry("450x400")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 225
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 175
        dialog.geometry(f"450x400+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 选择移动方式
        ttk.Label(main_frame, text="移动方式:").pack(pady=(0, 10))
        move_type_var = tk.StringVar(value="coordinate")
        
        # 坐标输入框架
        coord_frame = ttk.LabelFrame(main_frame, text="指定POE坐标", padding="10")
        coord_frame.pack(fill=tk.X, pady=5)
        
        coord_radio = ttk.Radiobutton(coord_frame, text="使用指定POE坐标", variable=move_type_var, value="coordinate")
        coord_radio.pack(anchor=tk.W)
        
        # 添加说明文字
        note_label = ttk.Label(coord_frame, text="注意：使用POE客户区相对坐标(0,0为客户区左上角)", foreground="gray")
        note_label.pack(anchor=tk.W, pady=(2, 5))
        
        coord_input_frame = ttk.Frame(coord_frame)
        coord_input_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(coord_input_frame, text="X坐标:").grid(row=0, column=0, padx=(0, 5))
        x_var = tk.StringVar(value="0")
        x_entry = ttk.Entry(coord_input_frame, textvariable=x_var, width=10)
        x_entry.grid(row=0, column=1, padx=(0, 15))
        ttk.Label(coord_input_frame, text="Y坐标:").grid(row=0, column=2, padx=(0, 5))
        y_var = tk.StringVar(value="0")
        y_entry = ttk.Entry(coord_input_frame, textvariable=y_var, width=10)
        y_entry.grid(row=0, column=3)
        
        # 物品选择框架
        item_frame = ttk.LabelFrame(main_frame, text="物品位置", padding="10")
        item_frame.pack(fill=tk.X, pady=5)
        
        item_radio = ttk.Radiobutton(item_frame, text="使用物品位置", variable=move_type_var, value="item")
        item_radio.pack(anchor=tk.W)
        
        item_select_frame = ttk.Frame(item_frame)
        item_select_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(item_select_frame, text="选择物品:").pack(anchor=tk.W)
        item_var = tk.StringVar()
        item_combo = ttk.Combobox(item_select_frame, textvariable=item_var, state="readonly", width=25)
        if hasattr(self, 'item_coordinates'):
            item_combo['values'] = list(self.item_coordinates.keys())
        item_combo.pack(fill=tk.X, pady=(5, 0))
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(20, 0))
        
        def update_visibility():
            """根据选择的方式更新界面显示"""
            if move_type_var.get() == "coordinate":
                # 显示坐标输入，隐藏物品选择
                for widget in coord_input_frame.winfo_children():
                    widget.configure(state='normal')
                for widget in item_select_frame.winfo_children():
                    if isinstance(widget, ttk.Combobox):
                        widget.configure(state='disabled')
                    else:
                        widget.configure(state='disabled')
            else:
                # 显示物品选择，隐藏坐标输入
                for widget in coord_input_frame.winfo_children():
                    widget.configure(state='disabled')
                for widget in item_select_frame.winfo_children():
                    if isinstance(widget, ttk.Combobox):
                        widget.configure(state='readonly')
                    else:
                        widget.configure(state='normal')
        
        # 绑定单选按钮事件
        coord_radio.configure(command=update_visibility)
        item_radio.configure(command=update_visibility)
        
        # 初始状态设置
        update_visibility()
        
        def confirm():
            try:
                if move_type_var.get() == "coordinate":
                    x = int(x_var.get())
                    y = int(y_var.get())
                    params = {'type': 'coordinate', 'x': x, 'y': y}
                    desc = f"移动鼠标到POE坐标 ({x}, {y})"
                else:
                    item_name = item_var.get()
                    if not item_name:
                        messagebox.showerror("错误", "请选择一个物品")
                        return
                    params = {'type': 'item', 'item_name': item_name}
                    desc = f"移动鼠标到物品 {item_name}"
                
                self.step_counter += 1
                step = {
                    'step': self.step_counter,
                    'type': 'mouse_move',
                    'params': params,
                    'description': desc
                }
                self.execution_steps.append(step)
                self.refresh_execution_list()
                dialog.destroy()
            except ValueError:
                messagebox.showerror("错误", "请输入有效的坐标")
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
    
    def add_click_function(self, click_type):
        """添加鼠标点击功能"""
        self.step_counter += 1
        step = {
            'step': self.step_counter,
            'type': 'click',
            'params': {'click_type': click_type},
            'description': click_type
        }
        self.execution_steps.append(step)
        self.refresh_execution_list()
    
    def add_keyboard_function(self):
        """添加键盘操作功能"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("设置键盘操作")
        dialog.geometry("400x300")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 200
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 150
        dialog.geometry(f"400x300+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 操作类型选择
        ttk.Label(main_frame, text="操作类型:").pack(anchor=tk.W, pady=(0, 5))
        action_type_var = tk.StringVar(value="press")
        
        # 单选按钮
        actions_frame = ttk.Frame(main_frame)
        actions_frame.pack(fill=tk.X, pady=(0, 15))
        ttk.Radiobutton(actions_frame, text="完整按键 (按下+松开)", variable=action_type_var, value="press").pack(anchor=tk.W)
        ttk.Radiobutton(actions_frame, text="按下并保持", variable=action_type_var, value="keydown").pack(anchor=tk.W)
        ttk.Radiobutton(actions_frame, text="松开按键", variable=action_type_var, value="keyup").pack(anchor=tk.W)
        
        # 按键选择
        ttk.Label(main_frame, text="选择按键:").pack(anchor=tk.W, pady=(0, 5))
        key_var = tk.StringVar()
        key_combo = ttk.Combobox(main_frame, textvariable=key_var, width=30)
        
        # 常用按键列表
        common_keys = [
            'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 
            'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z',
            '0', '1', '2', '3', '4', '5', '6', '7', '8', '9',
            'space', 'enter', 'tab', 'shift', 'ctrl', 'alt', 'esc',
            'f1', 'f2', 'f3', 'f4', 'f5', 'f6', 'f7', 'f8', 'f9', 'f10', 'f11', 'f12',
            'up', 'down', 'left', 'right', 'home', 'end', 'pageup', 'pagedown',
            'insert', 'delete', 'backspace'
        ]
        key_combo['values'] = common_keys
        key_combo.pack(fill=tk.X, pady=(0, 15))
        
        # 自定义按键输入
        ttk.Label(main_frame, text="或输入自定义按键:").pack(anchor=tk.W, pady=(0, 5))
        custom_key_var = tk.StringVar()
        ttk.Entry(main_frame, textvariable=custom_key_var, width=30).pack(fill=tk.X, pady=(0, 15))
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(10, 0))
        
        def confirm():
            # 获取按键
            key = key_var.get().strip() or custom_key_var.get().strip()
            if not key:
                messagebox.showerror("错误", "请选择或输入按键")
                return
            
            # 获取操作类型
            action_type = action_type_var.get()
            
            # 生成描述
            action_desc = {
                "press": "完整按键",
                "keydown": "按下",
                "keyup": "松开"
            }
            description = f"{action_desc[action_type]} {key.upper()}"
            
            # 创建步骤
            self.step_counter += 1
            step = {
                'step': self.step_counter,
                'type': 'keyboard',
                'params': {
                    'action': action_type,
                    'key': key.lower()
                },
                'description': description
            }
            self.execution_steps.append(step)
            self.refresh_execution_list()
            dialog.destroy()
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT)
    
    def add_loop_start_function(self):
        """添加开始循环功能"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("设置循环")
        dialog.geometry("350x250")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 175
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 125
        dialog.geometry(f"350x250+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 循环次数设置
        ttk.Label(main_frame, text="循环次数:").pack(anchor=tk.W, pady=(0, 5))
        loop_count_var = tk.StringVar(value="10")
        count_frame = ttk.Frame(main_frame)
        count_frame.pack(fill=tk.X, pady=(0, 15))
        ttk.Entry(count_frame, textvariable=loop_count_var, width=15).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(count_frame, text="次 (0表示无限循环)").pack(side=tk.LEFT)
        
        # 循环间隔设置
        ttk.Label(main_frame, text="循环间隔:").pack(anchor=tk.W, pady=(0, 5))
        interval_var = tk.StringVar(value="1.0")
        interval_frame = ttk.Frame(main_frame)
        interval_frame.pack(fill=tk.X, pady=(0, 15))
        ttk.Entry(interval_frame, textvariable=interval_var, width=15).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(interval_frame, text="秒 (每次循环结束后的等待时间)").pack(side=tk.LEFT)
        
        # 说明文字
        info_label = ttk.Label(main_frame, text="注意：循环功能需要与'停止循环'配套使用，\n循环会执行两者之间的所有步骤。", 
                              foreground="blue", font=("TkDefaultFont", 9))
        info_label.pack(pady=(10, 15))
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(0, 0))
        
        def confirm():
            try:
                # 获取循环次数
                loop_count = int(loop_count_var.get())
                if loop_count < 0:
                    loop_count = 0
                elif loop_count > 10000:
                    messagebox.showwarning("警告", "循环次数过大，已限制为10000")
                    loop_count = 10000
                
                # 获取循环间隔
                interval = float(interval_var.get())
                if interval < 0:
                    interval = 0.0
                elif interval > 3600:
                    messagebox.showwarning("警告", "循环间隔过大，已限制为3600秒")
                    interval = 3600.0
                
                # 生成描述
                count_desc = "无限次" if loop_count == 0 else f"{loop_count}次"
                description = f"开始循环 ({count_desc}, 间隔:{interval}秒)"
                
                # 创建步骤
                self.step_counter += 1
                step = {
                    'step': self.step_counter,
                    'type': 'loop_start',
                    'params': {
                        'loop_count': loop_count,
                        'interval': interval
                    },
                    'description': description
                }
                self.execution_steps.append(step)
                self.refresh_execution_list()
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数字")
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT)
    
    def add_loop_end_function(self):
        """添加停止循环功能"""
        self.step_counter += 1
        step = {
            'step': self.step_counter,
            'type': 'loop_end',
            'params': {},
            'description': '停止循环'
        }
        self.execution_steps.append(step)
        self.refresh_execution_list()
    
    def add_get_item_info_function(self):
        """添加获取物品信息功能"""
        self.step_counter += 1
        step = {
            'step': self.step_counter,
            'type': 'get_item_info',
            'params': {'hotkey': '无'},
            'description': '获取物品信息'
        }
        self.execution_steps.append(step)
        self.refresh_execution_list()
    
    def add_reforge_item_function(self):
        """添加洗物品功能"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("设置洗物品")
        dialog.geometry("600x700")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 225
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 200
        dialog.geometry(f"600x700+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 包含词缀设置
        include_frame = ttk.LabelFrame(main_frame, text="包含词缀 (需要满足的条件)", padding="10")
        include_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # 包含词缀输入区域
        include_input_frame = ttk.Frame(include_frame)
        include_input_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(include_input_frame, text="词缀名称:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        include_text_var = tk.StringVar()
        ttk.Entry(include_input_frame, textvariable=include_text_var, width=15).grid(row=0, column=1, padx=(0, 10))
        
        ttk.Label(include_input_frame, text="操作符:").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
        include_op_var = tk.StringVar(value="")
        ttk.Combobox(include_input_frame, textvariable=include_op_var, values=["", ">", ">=", "=", "!=", "<", "<="], width=5).grid(row=0, column=3, padx=(0, 10))
        
        ttk.Label(include_input_frame, text="数值:").grid(row=0, column=4, sticky=tk.W, padx=(0, 5))
        include_value_var = tk.StringVar()
        ttk.Entry(include_input_frame, textvariable=include_value_var, width=10).grid(row=0, column=5, padx=(0, 10))
        
        def add_include():
            text = include_text_var.get().strip()
            if not text:
                messagebox.showerror("错误", "请输入词缀名称")
                return
            
            # 操作符和数值可以为空
            operator = include_op_var.get().strip()
            value_str = include_value_var.get().strip()
            
            # 构建显示文本
            if operator and value_str:
                # 验证数值格式
                try:
                    float(value_str)
                except ValueError:
                    messagebox.showerror("错误", "请输入有效的数值")
                    return
                item_text = f"{text} {operator} {value_str}"
            elif operator and not value_str:
                item_text = f"{text} {operator}"
            else:
                item_text = text
            
            include_listbox.insert(tk.END, item_text)
            include_text_var.set("")
            include_value_var.set("")
        
        ttk.Button(include_input_frame, text="添加", command=add_include).grid(row=0, column=6, padx=(10, 0))
        
        # 包含词缀列表
        include_listbox = tk.Listbox(include_frame, height=6)
        include_listbox.pack(fill=tk.BOTH, expand=True, pady=(0, 5))
        
        def delete_include():
            selection = include_listbox.curselection()
            if selection:
                include_listbox.delete(selection[0])
        
        ttk.Button(include_frame, text="删除选中", command=delete_include).pack()
        
        # 排除词缀设置
        exclude_frame = ttk.LabelFrame(main_frame, text="排除词缀 (不能包含的词缀)", padding="10")
        exclude_frame.pack(fill=tk.BOTH, expand=True)
        
        # 排除词缀输入区域
        exclude_input_frame = ttk.Frame(exclude_frame)
        exclude_input_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(exclude_input_frame, text="词缀名称:").pack(side=tk.LEFT, padx=(0, 5))
        exclude_text_var = tk.StringVar()
        exclude_entry = ttk.Entry(exclude_input_frame, textvariable=exclude_text_var, width=25)
        exclude_entry.pack(side=tk.LEFT, padx=(0, 10))
        
        def add_exclude():
            text = exclude_text_var.get().strip()
            if not text:
                messagebox.showerror("错误", "请输入词缀名称")
                return
            exclude_listbox.insert(tk.END, text)
            exclude_text_var.set("")
        
        ttk.Button(exclude_input_frame, text="添加", command=add_exclude).pack(side=tk.LEFT)
        
        # 排除词缀列表
        exclude_listbox = tk.Listbox(exclude_frame, height=6)
        exclude_listbox.pack(fill=tk.BOTH, expand=True, pady=(0, 5))
        
        def delete_exclude():
            selection = exclude_listbox.curselection()
            if selection:
                exclude_listbox.delete(selection[0])
        
        ttk.Button(exclude_frame, text="删除选中", command=delete_exclude).pack()
        
     

        # 底部按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(10, 0))
        
        def confirm():
            # 收集包含词缀
            include_affixes = []
            for i in range(include_listbox.size()):
                include_affixes.append(include_listbox.get(i))
            
            # 收集排除词缀
            exclude_affixes = []
            for i in range(exclude_listbox.size()):
                exclude_affixes.append(exclude_listbox.get(i))
            

            
            # 创建步骤
            self.step_counter += 1
            step = {
                'step': self.step_counter,
                'type': 'reforge_item',
                'params': {
                    'include_affixes': include_affixes,
                    'exclude_affixes': exclude_affixes,

                },
                'description': f'洗物品 (包含:{len(include_affixes)} 排除:{len(exclude_affixes)})'
            }
            self.execution_steps.append(step)
            self.refresh_execution_list()
            dialog.destroy()
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT)
    
    def edit_execution_step(self, event):
        """编辑执行步骤"""
        selection = self.exec_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        values = self.exec_tree.item(item)['values']
        step_num = int(values[0])
        step_type = values[1]
        
        # 找到对应的步骤数据
        current_step = None
        for step in self.execution_steps:
            if step['step'] == step_num:
                current_step = step
                break
        
        if not current_step:
            return
        
        # 根据步骤类型进行编辑
        if step_type == 'reforge_item':
            self.edit_reforge_item_step(current_step)
        elif step_type == 'keyboard':
            self.edit_keyboard_step(current_step)
        elif step_type == 'loop_start':
            self.edit_loop_start_step(current_step)
        elif step_type == 'mouse_move':
            self.edit_mouse_move_step(current_step)
        elif step_type == 'delay':
            self.edit_delay_step(current_step)
        else:
            messagebox.showinfo("提示", "该功能类型暂不支持编辑")
    
    def edit_reforge_item_step(self, step):
        """编辑洗物品步骤"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("编辑洗物品")
        dialog.geometry("600x700")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 225
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 200
        dialog.geometry(f"600x700+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 包含词缀设置
        include_frame = ttk.LabelFrame(main_frame, text="包含词缀 (需要满足的条件)", padding="10")
        include_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # 包含词缀输入区域
        include_input_frame = ttk.Frame(include_frame)
        include_input_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(include_input_frame, text="词缀名称:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        include_text_var = tk.StringVar()
        ttk.Entry(include_input_frame, textvariable=include_text_var, width=15).grid(row=0, column=1, padx=(0, 10))
        
        ttk.Label(include_input_frame, text="操作符:").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
        include_op_var = tk.StringVar(value="")
        ttk.Combobox(include_input_frame, textvariable=include_op_var, values=["", ">", ">=", "=", "!=", "<", "<="], width=5).grid(row=0, column=3, padx=(0, 10))
        
        ttk.Label(include_input_frame, text="数值:").grid(row=0, column=4, sticky=tk.W, padx=(0, 5))
        include_value_var = tk.StringVar()
        ttk.Entry(include_input_frame, textvariable=include_value_var, width=10).grid(row=0, column=5, padx=(0, 10))
        
        def add_include():
            text = include_text_var.get().strip()
            if not text:
                messagebox.showerror("错误", "请输入词缀名称")
                return
            
            # 操作符和数值可以为空
            operator = include_op_var.get().strip()
            value_str = include_value_var.get().strip()
            
            # 构建显示文本
            if operator and value_str:
                # 验证数值格式
                try:
                    float(value_str)
                except ValueError:
                    messagebox.showerror("错误", "请输入有效的数值")
                    return
                item_text = f"{text} {operator} {value_str}"
            elif operator and not value_str:
                item_text = f"{text} {operator}"
            else:
                item_text = text
            
            include_listbox.insert(tk.END, item_text)
            include_text_var.set("")
            include_value_var.set("")
        
        ttk.Button(include_input_frame, text="添加", command=add_include).grid(row=0, column=6, padx=(10, 0))
        
        # 包含词缀列表
        include_listbox = tk.Listbox(include_frame, height=6)
        include_listbox.pack(fill=tk.BOTH, expand=True, pady=(0, 5))
        
        # 加载现有包含词缀
        for affix in step['params'].get('include_affixes', []):
            include_listbox.insert(tk.END, affix)
        
        def delete_include():
            selection = include_listbox.curselection()
            if selection:
                include_listbox.delete(selection[0])
        
        ttk.Button(include_frame, text="删除选中", command=delete_include).pack()
        
        # 排除词缀设置
        exclude_frame = ttk.LabelFrame(main_frame, text="排除词缀 (不能包含的词缀)", padding="10")
        exclude_frame.pack(fill=tk.BOTH, expand=True)
        
        # 排除词缀输入区域
        exclude_input_frame = ttk.Frame(exclude_frame)
        exclude_input_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(exclude_input_frame, text="词缀名称:").pack(side=tk.LEFT, padx=(0, 5))
        exclude_text_var = tk.StringVar()
        exclude_entry = ttk.Entry(exclude_input_frame, textvariable=exclude_text_var, width=50)
        exclude_entry.pack(side=tk.LEFT, padx=(0, 10))
        
        def add_exclude():
            text = exclude_text_var.get().strip()
            if not text:
                messagebox.showerror("错误", "请输入词缀名称")
                return
            exclude_listbox.insert(tk.END, text)
            exclude_text_var.set("")
        
        ttk.Button(exclude_input_frame, text="添加", command=add_exclude).pack(side=tk.LEFT)
        
        # 排除词缀列表
        exclude_listbox = tk.Listbox(exclude_frame, height=6)
        exclude_listbox.pack(fill=tk.BOTH, expand=True, pady=(0, 5))
        
        # 加载现有排除词缀
        for affix in step['params'].get('exclude_affixes', []):
            exclude_listbox.insert(tk.END, affix)
        
        def delete_exclude():
            selection = exclude_listbox.curselection()
            if selection:
                exclude_listbox.delete(selection[0])
        
        ttk.Button(exclude_frame, text="删除选中", command=delete_exclude).pack()

        # 底部按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(10, 0))
        
        def confirm():
            # 收集包含词缀
            include_affixes = []
            for i in range(include_listbox.size()):
                include_affixes.append(include_listbox.get(i))
            
            # 收集排除词缀
            exclude_affixes = []
            for i in range(exclude_listbox.size()):
                exclude_affixes.append(exclude_listbox.get(i))          
            # 更新步骤数据
            step['params'] = {
                'include_affixes': include_affixes,
                'exclude_affixes': exclude_affixes,

            }
            step['description'] = f'洗物品 (包含:{len(include_affixes)} 排除:{len(exclude_affixes)})'
            
            self.refresh_execution_list()
            dialog.destroy()
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT)
    
    def edit_keyboard_step(self, step):
        """编辑键盘操作步骤"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("编辑键盘操作")
        dialog.geometry("400x300")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 200
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 150
        dialog.geometry(f"400x300+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 操作类型选择
        ttk.Label(main_frame, text="操作类型:").pack(anchor=tk.W, pady=(0, 5))
        action_type_var = tk.StringVar(value=step['params'].get('action', 'press'))
        
        # 单选按钮
        actions_frame = ttk.Frame(main_frame)
        actions_frame.pack(fill=tk.X, pady=(0, 15))
        ttk.Radiobutton(actions_frame, text="完整按键 (按下+松开)", variable=action_type_var, value="press").pack(anchor=tk.W)
        ttk.Radiobutton(actions_frame, text="按下并保持", variable=action_type_var, value="keydown").pack(anchor=tk.W)
        ttk.Radiobutton(actions_frame, text="松开按键", variable=action_type_var, value="keyup").pack(anchor=tk.W)
        
        # 按键选择
        ttk.Label(main_frame, text="选择按键:").pack(anchor=tk.W, pady=(0, 5))
        key_var = tk.StringVar(value=step['params'].get('key', ''))
        key_combo = ttk.Combobox(main_frame, textvariable=key_var, width=30)
        
        # 常用按键列表
        common_keys = [
            'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 
            'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z',
            '0', '1', '2', '3', '4', '5', '6', '7', '8', '9',
            'space', 'enter', 'tab', 'shift', 'ctrl', 'alt', 'esc',
            'f1', 'f2', 'f3', 'f4', 'f5', 'f6', 'f7', 'f8', 'f9', 'f10', 'f11', 'f12',
            'up', 'down', 'left', 'right', 'home', 'end', 'pageup', 'pagedown',
            'insert', 'delete', 'backspace'
        ]
        key_combo['values'] = common_keys
        key_combo.pack(fill=tk.X, pady=(0, 15))
        
        # 自定义按键输入
        ttk.Label(main_frame, text="或输入自定义按键:").pack(anchor=tk.W, pady=(0, 5))
        custom_key_var = tk.StringVar()
        ttk.Entry(main_frame, textvariable=custom_key_var, width=30).pack(fill=tk.X, pady=(0, 15))
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(10, 0))
        
        def confirm():
            # 获取按键
            key = key_var.get().strip() or custom_key_var.get().strip()
            if not key:
                messagebox.showerror("错误", "请选择或输入按键")
                return
            
            # 获取操作类型
            action_type = action_type_var.get()
            
            # 生成描述
            action_desc = {
                "press": "完整按键",
                "keydown": "按下",
                "keyup": "松开"
            }
            description = f"{action_desc[action_type]} {key.upper()}"
            
            # 更新步骤数据
            step['params'] = {
                'action': action_type,
                'key': key.lower()
            }
            step['description'] = description
            
            self.refresh_execution_list()
            dialog.destroy()
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT)
    
    def edit_loop_start_step(self, step):
        """编辑开始循环步骤"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("编辑循环")
        dialog.geometry("350x250")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 175
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 125
        dialog.geometry(f"350x250+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 循环次数设置
        ttk.Label(main_frame, text="循环次数:").pack(anchor=tk.W, pady=(0, 5))
        loop_count_var = tk.StringVar(value=str(step['params'].get('loop_count', 10)))
        count_frame = ttk.Frame(main_frame)
        count_frame.pack(fill=tk.X, pady=(0, 15))
        ttk.Entry(count_frame, textvariable=loop_count_var, width=15).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(count_frame, text="次 (0表示无限循环)").pack(side=tk.LEFT)
        
        # 循环间隔设置
        ttk.Label(main_frame, text="循环间隔:").pack(anchor=tk.W, pady=(0, 5))
        interval_var = tk.StringVar(value=str(step['params'].get('interval', 1.0)))
        interval_frame = ttk.Frame(main_frame)
        interval_frame.pack(fill=tk.X, pady=(0, 15))
        ttk.Entry(interval_frame, textvariable=interval_var, width=15).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(interval_frame, text="秒 (每次循环结束后的等待时间)").pack(side=tk.LEFT)
        
        # 说明文字
        info_label = ttk.Label(main_frame, text="注意：循环功能需要与'停止循环'配套使用，\n循环会执行两者之间的所有步骤。", 
                              foreground="blue", font=("TkDefaultFont", 9))
        info_label.pack(pady=(10, 15))
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(0, 0))
        
        def confirm():
            try:
                # 获取循环次数
                loop_count = int(loop_count_var.get())
                if loop_count < 0:
                    loop_count = 0
                elif loop_count > 10000:
                    messagebox.showwarning("警告", "循环次数过大，已限制为10000")
                    loop_count = 10000
                
                # 获取循环间隔
                interval = float(interval_var.get())
                if interval < 0:
                    interval = 0.0
                elif interval > 3600:
                    messagebox.showwarning("警告", "循环间隔过大，已限制为3600秒")
                    interval = 3600.0
                
                # 生成描述
                count_desc = "无限次" if loop_count == 0 else f"{loop_count}次"
                description = f"开始循环 ({count_desc}, 间隔:{interval}秒)"
                
                # 更新步骤数据
                step['params'] = {
                    'loop_count': loop_count,
                    'interval': interval
                }
                step['description'] = description
                
                self.refresh_execution_list()
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数字")
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT)

    def edit_mouse_move_step(self, step):
        """编辑鼠标移动步骤"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("编辑鼠标移动")
        dialog.geometry("450x400")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 225
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 175
        dialog.geometry(f"450x400+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 获取当前参数
        current_params = step['params']
        current_type = current_params.get('type', 'coordinate')
        
        # 选择移动方式
        ttk.Label(main_frame, text="移动方式:").pack(pady=(0, 10))
        move_type_var = tk.StringVar(value=current_type)
        
        # 坐标输入框架
        coord_frame = ttk.LabelFrame(main_frame, text="指定POE坐标", padding="10")
        coord_frame.pack(fill=tk.X, pady=5)
        
        coord_radio = ttk.Radiobutton(coord_frame, text="使用指定POE坐标", variable=move_type_var, value="coordinate")
        coord_radio.pack(anchor=tk.W)
        
        # 添加说明文字
        note_label = ttk.Label(coord_frame, text="注意：使用POE客户区相对坐标(0,0为客户区左上角)", foreground="gray")
        note_label.pack(anchor=tk.W, pady=(2, 5))
        
        coord_input_frame = ttk.Frame(coord_frame)
        coord_input_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(coord_input_frame, text="X坐标:").grid(row=0, column=0, padx=(0, 5))
        x_var = tk.StringVar(value=str(current_params.get('x', 0)))
        x_entry = ttk.Entry(coord_input_frame, textvariable=x_var, width=10)
        x_entry.grid(row=0, column=1, padx=(0, 15))
        ttk.Label(coord_input_frame, text="Y坐标:").grid(row=0, column=2, padx=(0, 5))
        y_var = tk.StringVar(value=str(current_params.get('y', 0)))
        y_entry = ttk.Entry(coord_input_frame, textvariable=y_var, width=10)
        y_entry.grid(row=0, column=3)
        
        # 物品选择框架
        item_frame = ttk.LabelFrame(main_frame, text="物品位置", padding="10")
        item_frame.pack(fill=tk.X, pady=5)
        
        item_radio = ttk.Radiobutton(item_frame, text="使用物品位置", variable=move_type_var, value="item")
        item_radio.pack(anchor=tk.W)
        
        item_select_frame = ttk.Frame(item_frame)
        item_select_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(item_select_frame, text="选择物品:").pack(anchor=tk.W)
        item_var = tk.StringVar(value=current_params.get('item_name', ''))
        item_combo = ttk.Combobox(item_select_frame, textvariable=item_var, state="readonly", width=25)
        if hasattr(self, 'item_coordinates'):
            item_combo['values'] = list(self.item_coordinates.keys())
        item_combo.pack(fill=tk.X, pady=(5, 0))
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(20, 0))
        
        def update_visibility():
            """根据选择的方式更新界面显示"""
            if move_type_var.get() == "coordinate":
                for widget in coord_input_frame.winfo_children():
                    widget.configure(state='normal')
                for widget in item_select_frame.winfo_children():
                    if isinstance(widget, ttk.Combobox):
                        widget.configure(state='disabled')
            else:
                for widget in coord_input_frame.winfo_children():
                    if isinstance(widget, ttk.Entry):
                        widget.configure(state='disabled')
                for widget in item_select_frame.winfo_children():
                    if isinstance(widget, ttk.Combobox):
                        widget.configure(state='readonly')
        
        # 绑定变量变化事件
        move_type_var.trace('w', lambda *args: update_visibility())
        
        # 初始化界面显示
        update_visibility()
        
        def confirm():
            try:
                if move_type_var.get() == "coordinate":
                    x = int(x_var.get())
                    y = int(y_var.get())
                    params = {'type': 'coordinate', 'x': x, 'y': y}
                    desc = f"移动鼠标到POE坐标 ({x}, {y})"
                else:
                    item_name = item_var.get()
                    if not item_name:
                        messagebox.showerror("错误", "请选择一个物品")
                        return
                    params = {'type': 'item', 'item_name': item_name}
                    desc = f"移动鼠标到物品 {item_name}"
                
                # 更新步骤
                step['params'] = params
                step['description'] = desc
                self.refresh_execution_list()
                dialog.destroy()
            except ValueError:
                messagebox.showerror("错误", "请输入有效的坐标")
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT, padx=5)

    def edit_delay_step(self, step):
        """编辑延迟步骤"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("编辑延迟")
        dialog.geometry("350x200")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 175
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 100
        dialog.geometry(f"350x200+{x}+{y}")
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 获取当前延迟时间
        current_delay = step['params'].get('delay_ms', 1000)
        
        # 延迟时间输入
        ttk.Label(main_frame, text="延迟时间(毫秒):").pack(pady=(0, 10))
        delay_var = tk.StringVar(value=str(current_delay))
        delay_entry = ttk.Entry(main_frame, textvariable=delay_var, width=20, font=("Arial", 12))
        delay_entry.pack(pady=(0, 20))
        delay_entry.focus()
        delay_entry.select_range(0, tk.END)
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(10, 0))
        
        def confirm():
            try:
                delay_ms = int(delay_var.get())
                if delay_ms < 1:
                    messagebox.showerror("错误", "延迟时间必须大于0毫秒")
                    return
                
                # 更新步骤参数
                step['params']['delay_ms'] = delay_ms
                step['description'] = f"延迟 {delay_ms} 毫秒"
                
                # 刷新执行列表
                self.refresh_execution_list()
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数字")
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT)

    def batch_edit_delays(self):
        """批量修改所有延迟参数"""
        # 找到所有delay步骤
        delay_steps = [step for step in self.execution_steps if step['type'] == 'delay']
        
        if not delay_steps:
            messagebox.showinfo("提示", "当前执行列表中没有延迟步骤")
            return
        
        # 创建批量编辑对话框
        dialog = tk.Toplevel(self.edit_window)
        dialog.title("批量修改延迟")
        dialog.geometry("400x700")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 200
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 150
        dialog.geometry(f"400x700+{x}+{y}")
        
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
        operation_var.trace('w', lambda *args: update_unit_label())
        
        # 预览区域
        preview_frame = ttk.LabelFrame(main_frame, text="修改预览", padding="10")
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 15))
        
        # 创建预览列表
        preview_tree = ttk.Treeview(preview_frame, columns=('step', 'current', 'new'), show='headings', height=6)
        preview_tree.heading('step', text='步骤')
        preview_tree.heading('current', text='当前延迟')
        preview_tree.heading('new', text='新延迟')
        
        preview_tree.column('step', width=60)
        preview_tree.column('current', width=80)
        preview_tree.column('new', width=80)
        
        preview_tree.pack(fill=tk.BOTH, expand=True)
        
        def update_preview():
            # 清空预览
            for item in preview_tree.get_children():
                preview_tree.delete(item)
            
            try:
                operation = operation_var.get()
                value = float(value_var.get())
                
                for step in delay_steps:
                    current_delay = step['params']['delay_ms']
                    
                    if operation == "set":
                        new_delay = int(value)
                    elif operation == "add":
                        new_delay = current_delay + int(value)
                    elif operation == "multiply":
                        new_delay = int(current_delay * value)
                    
                    # 确保新延迟不小于1
                    new_delay = max(1, new_delay)
                    
                    preview_tree.insert('', 'end', values=(
                        f"步骤{step['step']}",
                        f"{current_delay}ms",
                        f"{new_delay}ms"
                    ))
            except ValueError:
                pass
        
        # 绑定数值变化事件
        value_var.trace('w', lambda *args: update_preview())
        operation_var.trace('w', lambda *args: update_preview())
        
        # 初始化预览
        update_preview()
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(10, 0))
        
        def confirm():
            try:
                operation = operation_var.get()
                value = float(value_var.get())
                
                modified_count = 0
                for step in delay_steps:
                    current_delay = step['params']['delay_ms']
                    
                    if operation == "set":
                        new_delay = int(value)
                    elif operation == "add":
                        new_delay = current_delay + int(value)
                    elif operation == "multiply":
                        new_delay = int(current_delay * value)
                    
                    # 确保新延迟不小于1
                    new_delay = max(1, new_delay)
                    
                    # 更新步骤
                    step['params']['delay_ms'] = new_delay
                    step['description'] = f"延迟 {new_delay} 毫秒"
                    modified_count += 1
                
                # 刷新执行列表
                self.refresh_execution_list()
                
                # 显示成功信息
                messagebox.showinfo("成功", f"已修改 {modified_count} 个延迟步骤")
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数值")
        
        ttk.Button(button_frame, text="确定", command=confirm).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=dialog.destroy).pack(side=tk.LEFT)

    def refresh_execution_list(self):
        """刷新执行列表显示"""
        # 清空现有项
        for item in self.exec_tree.get_children():
            self.exec_tree.delete(item)
        
        # 添加所有步骤
        for step in self.execution_steps:
            params_str = ""
            if step['type'] == 'delay':
                params_str = f"{step['params']['delay_ms']}ms"
            elif step['type'] == 'mouse_move':
                if step['params']['type'] == 'coordinate':
                    params_str = f"({step['params']['x']}, {step['params']['y']})"
                else:
                    params_str = step['params']['item_name']
            elif step['type'] == 'click':
                params_str = step['params']['click_type']
            elif step['type'] == 'keyboard':
                action = step['params']['action']
                key = step['params']['key']
                params_str = f"{action}: {key.upper()}"
            elif step['type'] == 'loop_start':
                loop_count = step['params']['loop_count']
                interval = step['params']['interval']
                count_desc = "无限次" if loop_count == 0 else f"{loop_count}次"
                params_str = f"{count_desc}, {interval}秒"
            elif step['type'] == 'loop_end':
                params_str = ""
            elif step['type'] == 'get_item_info':
                params_str = step['params']['hotkey']
            elif step['type'] == 'reforge_item':
                include_count = len(step['params'].get('include_affixes', []))
                exclude_count = len(step['params'].get('exclude_affixes', []))
                params_str = f"包含:{include_count} 排除:{exclude_count}"
            
            self.exec_tree.insert('', 'end', values=(
                step['step'],
                step['type'],
                params_str,
                step['description']
            ))
    
    def delete_selected_function(self):
        """删除选中的功能"""
        selection = self.exec_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要删除的步骤")
            return
        
        item = selection[0]
        step_num = int(self.exec_tree.item(item)['values'][0])
        
        # 找到并删除对应步骤
        self.execution_steps = [step for step in self.execution_steps if step['step'] != step_num]
        
        # 重新编号步骤
        for i, step in enumerate(self.execution_steps):
            step['step'] = i + 1
        self.step_counter = len(self.execution_steps)
        
        self.refresh_execution_list()
    
    def clear_function_list(self):
        """清空功能列表"""
        if messagebox.askyesno("确认", "确定要清空所有执行步骤吗？"):
            self.execution_steps.clear()
            self.step_counter = 0
            self.refresh_execution_list()
    
    def move_function_up(self):
        """上移选中的功能"""
        selection = self.exec_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要移动的步骤")
            return
        
        item = selection[0]
        step_num = int(self.exec_tree.item(item)['values'][0])
        
        if step_num > 1:
            # 找到要交换的两个步骤
            for i, step in enumerate(self.execution_steps):
                if step['step'] == step_num:
                    # 与前一个交换
                    self.execution_steps[i], self.execution_steps[i-1] = self.execution_steps[i-1], self.execution_steps[i]
                    # 重新编号
                    for j, s in enumerate(self.execution_steps):
                        s['step'] = j + 1
                    break
            self.refresh_execution_list()
    
    def move_function_down(self):
        """下移选中的功能"""
        selection = self.exec_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要移动的步骤")
            return
        
        item = selection[0]
        step_num = int(self.exec_tree.item(item)['values'][0])
        
        if step_num < len(self.execution_steps):
            # 找到要交换的两个步骤
            for i, step in enumerate(self.execution_steps):
                if step['step'] == step_num:
                    # 与后一个交换
                    self.execution_steps[i], self.execution_steps[i+1] = self.execution_steps[i+1], self.execution_steps[i]
                    # 重新编号
                    for j, s in enumerate(self.execution_steps):
                        s['step'] = j + 1
                    break
            self.refresh_execution_list()
    
    def save_current_task(self):
        """保存当前编辑的任务"""
        try:
            # 验证输入
            task_name = self.edit_task_name_var.get().strip()
            if not task_name:
                messagebox.showerror("错误", "请输入任务名称")
                return
            
            loop_count = int(self.edit_loop_count_var.get())
            interval = float(self.edit_interval_var.get())
            
            # 更新任务数据
            self.current_edit_task['name'] = task_name
            self.current_edit_task['loop_count'] = loop_count
            self.current_edit_task['interval'] = interval
            self.current_edit_task['execution_steps'] = self.execution_steps.copy()
            
            # 保存到文件
            self.save_reforge_tasks()
            
            # 刷新主界面任务列表
            self.refresh_reforge_task_list()
            
            messagebox.showinfo("成功", "任务保存成功")
            
        except ValueError:
            messagebox.showerror("错误", "请输入有效的数值")
    
    def set_reforge_control_hotkey(self):
        """设置洗练任务控制快捷键"""
        new_hotkey = self.reforge_control_hotkey_var.get().lower().strip()
        
        # 如果已有快捷键注册，先取消
        if self.reforge_control_hotkey_registered:
            try:
                keyboard.unhook_key(self.current_reforge_control_hotkey)
                self.reforge_control_hotkey_registered = False
            except:
                pass
        
        # 如果快捷键为空，只取消绑定
        if not new_hotkey:
            self.reforge_control_hotkey_status_var.set("已取消")
            self.update_status("洗练任务控制快捷键已取消")
            return
        
        try:
            # 注册新的快捷键
            keyboard.on_press_key(new_hotkey, self.on_reforge_control_hotkey_pressed)
            
            self.current_reforge_control_hotkey = new_hotkey
            self.reforge_control_hotkey_registered = True
            self.reforge_control_hotkey_status_var.set(f"已设置: {new_hotkey.upper()}")
            self.update_status(f"洗练任务控制快捷键 {new_hotkey.upper()} 设置成功")
            
        except Exception as e:
            messagebox.showerror("错误", f"洗练任务控制快捷键设置失败: {str(e)}")
            self.reforge_control_hotkey_status_var.set("设置失败")
    
    def on_reforge_control_hotkey_pressed(self, e):
        """处理洗练任务控制快捷键按下事件"""
        try:
            if self.current_running_task is not None:
                # 有任务正在运行，停止它
                running_task = self.reforge_tasks.get(self.current_running_task)
                if running_task and running_task['running']:
                    self.toggle_reforge_task(self.current_running_task)
                    return
            
            # 没有任务运行，检查是否有选中的任务
            if hasattr(self, 'reforge_task_tree'):
                selection = self.reforge_task_tree.selection()
                if selection:
                    # 获取选中任务的名称
                    item = selection[0]
                    task_name = str(self.reforge_task_tree.item(item)['values'][0])
                    
                    # 找到对应的任务ID
                    selected_task_id = None
                    for task_id, task in self.reforge_tasks.items():
                        if str(task['name']) == task_name:
                            selected_task_id = task_id
                            break
                    
                    if selected_task_id:
                        self.toggle_reforge_task(selected_task_id)
                        return
            
            # 没有选中任务，启动第一个任务（如果有的话）
            if self.reforge_tasks:
                # 启动第一个任务
                first_task_id = list(self.reforge_tasks.keys())[0]
                self.toggle_reforge_task(first_task_id)
            else:
                self.update_status("没有可用的洗练任务")
                
        except Exception as e:
            self.update_status(f"洗练任务控制失败: {str(e)}")
    
    def test_function(self, function_type):
        """测试单个功能"""
        try:
            if hasattr(self, 'debug_text'):
                self.debug_text.insert(tk.END, f"\n=== 测试 {function_type} 功能 ===\n")
                self.debug_text.see(tk.END)
            
            if function_type == "delay":
                self.debug_text.insert(tk.END, "执行延迟 1000 毫秒...\n")
                time.sleep(1.0)
                self.debug_text.insert(tk.END, "延迟完成\n")
            
            elif function_type == "mouse_move":
                pos = pyautogui.position()
                self.debug_text.insert(tk.END, f"当前鼠标位置: ({pos.x}, {pos.y})\n")
                # 移动鼠标到稍微不同的位置作为测试
                new_x = pos.x + 10
                new_y = pos.y + 10
                pyautogui.moveTo(new_x, new_y)
                self.debug_text.insert(tk.END, f"鼠标移动到: ({new_x}, {new_y})\n")

            
            elif function_type == "left_click":
                pos = pyautogui.position()
                self.debug_text.insert(tk.END, f"在位置 ({pos.x}, {pos.y}) 执行左键点击\n")
                pyautogui.click()
                self.debug_text.insert(tk.END, "左键点击完成\n")
            
            elif function_type == "right_click":
                pos = pyautogui.position()
                self.debug_text.insert(tk.END, f"在位置 ({pos.x}, {pos.y}) 执行右键点击\n")
                pyautogui.rightClick()
                self.debug_text.insert(tk.END, "右键点击完成\n")
            
            elif function_type == "get_item_info":
                self.debug_text.insert(tk.END, "执行获取物品信息快捷键 Ctrl+Alt+C\n")
                pyautogui.hotkey('ctrl', 'alt', 'c')
                self.debug_text.insert(tk.END, "快捷键执行完成\n")
            
            self.debug_text.insert(tk.END, "=== 测试完成 ===\n\n")
            self.debug_text.see(tk.END)
            self.update_status(f"{function_type} 功能测试完成")
            
        except Exception as e:
            if hasattr(self, 'debug_text'):
                self.debug_text.insert(tk.END, f"{function_type} 功能测试失败: {str(e)}\n\n")
                self.debug_text.see(tk.END)
            self.update_status(f"{function_type} 功能测试失败")
    
    def set_debug_hotkey(self):
        """设置调试测试快捷键"""
        new_hotkey = self.debug_hotkey_var.get().lower().strip()
        
        # 如果已有快捷键注册，先取消
        if self.debug_hotkey_registered:
            try:
                keyboard.unhook_key(self.current_debug_hotkey)
                self.debug_hotkey_registered = False
            except:
                pass
        
        # 如果快捷键为空，只取消绑定
        if not new_hotkey:
            self.debug_hotkey_status_var.set("已取消")
            self.update_status("调试测试快捷键已取消")
            return
        
        try:
            # 注册新的快捷键
            keyboard.on_press_key(new_hotkey, self.on_debug_hotkey_pressed)
            
            self.current_debug_hotkey = new_hotkey
            self.debug_hotkey_registered = True
            self.debug_hotkey_status_var.set(f"已设置: {new_hotkey.upper()}")
            self.update_status(f"调试测试快捷键 {new_hotkey.upper()} 设置成功")
            
        except Exception as e:
            messagebox.showerror("错误", f"调试测试快捷键设置失败: {str(e)}")
            self.debug_hotkey_status_var.set("设置失败")
    
    def on_debug_hotkey_pressed(self, e):
        """处理调试测试快捷键按下事件"""
        try:
            function_type = self.debug_function_var.get()
            self.test_function(function_type)
        except Exception as e:
            self.update_status(f"调试功能测试失败: {str(e)}")
    
    def stop_coordinate_update(self):
        """停止鼠标坐标更新"""
        if self.coordinate_timer:
            self.root.after_cancel(self.coordinate_timer)
            self.coordinate_timer = None

def main():
    """主函数 - 程序入口"""
    # 设置 pyautogui 安全特性
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0  # 取消自动延时
    
    root = tk.Tk()
    app = MouseKeyboardSimulator(root)
    
    def on_closing():
        """程序关闭时清理快捷键和任务"""
        # 停止快捷键捕获
        if app.capturing_hotkey:
            app.stop_hotkey_capture()
        
        # 停止鼠标坐标更新
        app.stop_coordinate_update()
        
        # 停止所有运行中的任务
        for task_id, task in app.tasks.items():
            if task['running']:
                task['running'] = False
        
        # 停止所有洗练任务
        if hasattr(app, 'reforge_tasks'):
            for task_id, task in app.reforge_tasks.items():
                if task['running']:
                    task['running'] = False
        
        # 释放所有按下的按键
        if hasattr(app, 'pressed_keys') and app.pressed_keys:
            print("程序退出，正在释放按下的按键...")
            for key in list(app.pressed_keys):
                try:
                    pyautogui.keyUp(key)
                    print(f"释放按键: {key.upper()}")
                except:
                    pass
            app.pressed_keys.clear()
        
        # 清理物品坐标快捷键
        if app.coord_hotkey_registered:
            try:
                keyboard.unhook_key(app.current_coord_hotkey)
            except:
                pass
        
        # 清理洗练任务控制快捷键
        if hasattr(app, 'reforge_control_hotkey_registered') and app.reforge_control_hotkey_registered:
            try:
                keyboard.unhook_key(app.current_reforge_control_hotkey)
            except:
                pass
        
        # 清理调试测试快捷键
        if hasattr(app, 'debug_hotkey_registered') and app.debug_hotkey_registered:
            try:
                keyboard.unhook_key(app.current_debug_hotkey)
            except:
                pass
        
        # 清理定时任务控制快捷键
        if hasattr(app, 'task_control_hotkey_registered') and app.task_control_hotkey_registered:
            try:
                keyboard.unhook_key(app.current_task_control_hotkey)
            except:
                pass
        
        # 清理所有快捷键
        try:
            keyboard.unhook_all()
        except:
            pass
        root.destroy()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()

if __name__ == "__main__":
    main()