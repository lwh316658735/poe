# -*- coding: utf-8 -*-
"""
任务面板模块
负责创建和管理任务面板窗口
"""
import tkinter as tk

from poe_tool.ui.task_panel_interactions import TaskPanelInteractionsMixin
from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


class TaskPanel(TaskPanelInteractionsMixin):
    """任务面板类，负责创建和管理任务面板窗口"""
    
    def __init__(self, parent, task_manager, ui_components, update_status_callback):
        self.parent = parent
        self.task_manager = task_manager
        self.ui = ui_components
        self.update_status = update_status_callback
        self.sync_callback = None  # 同步主界面选择的回调函数
        
        # 任务面板窗口
        self.task_panel_window = None
        self.panel_current_task_var = None
        self.panel_task_listbox = None
        self.panel_selected_index = -1  # 初始化为-1，表示没有选中任何任务
        
        # 拖拽变量
        self.drag_start_x = 0
        self.drag_start_y = 0
    
    def create_task_panel(self):
        """创建任务面板窗口"""
        if self.task_panel_window is not None:
            return
        
        # 创建无边框的置顶窗口
        self.task_panel_window = create_hidden_toplevel(self.parent)
        self.task_panel_window.title("任务面板")
        self.task_panel_window.overrideredirect(True)  # 无边框
        self.task_panel_window.attributes('-topmost', True)  # 置顶
        self.task_panel_window.attributes('-alpha', 0.9)  # 半透明
        
        # 设置窗口大小和位置（从配置加载或使用默认值）
        panel_width = 300
        panel_height = 200
        panel_x, panel_y = self.load_panel_position()
        self.task_panel_window.geometry(f"{panel_width}x{panel_height}+{panel_x}+{panel_y}")
        
        # 设置背景色
        self.task_panel_window.configure(bg='#2b2b2b')
        
        self._create_panel_content()
        
        # 同步当前运行任务状态和任务列表
        self.sync_task_panel_status()
        show_window_when_ready(self.task_panel_window)

    def _create_panel_content(self):
        """创建面板内容"""
        # 创建主框架
        main_frame = tk.Frame(self.task_panel_window, bg='#2b2b2b', padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题栏（可拖拽）
        title_frame = tk.Frame(main_frame, bg='#404040', height=30)
        title_frame.pack(fill=tk.X, pady=(0, 10))
        title_frame.pack_propagate(False)
        
        # 标题文本
        title_label = tk.Label(title_frame, text="任务面板", bg='#404040', fg='white', 
                              font=('Microsoft YaHei', 10, 'bold'))
        title_label.pack(side=tk.LEFT, padx=10, pady=5)
        
        # 关闭按钮
        close_btn = tk.Button(title_frame, text="×", bg='#ff4444', fg='white', 
                             font=('Arial', 12, 'bold'), width=3, height=1,
                             command=self.close_task_panel, relief=tk.FLAT)
        close_btn.pack(side=tk.RIGHT, padx=2, pady=2)
        
        # 绑定拖拽事件
        title_frame.bind('<Button-1>', self.start_drag_task_panel)
        title_frame.bind('<B1-Motion>', self.drag_task_panel)
        title_label.bind('<Button-1>', self.start_drag_task_panel)
        title_label.bind('<B1-Motion>', self.drag_task_panel)
        
        # 内容区域
        content_frame = tk.Frame(main_frame, bg='#2b2b2b')
        content_frame.pack(fill=tk.BOTH, expand=True)
        
        self._create_current_task_display(content_frame)
        self._create_task_list(content_frame)
        self._create_operation_hints(content_frame)    

    def _create_current_task_display(self, parent):
        """创建当前任务显示区域"""
        current_task_frame = tk.Frame(parent, bg='#2b2b2b')
        current_task_frame.pack(fill=tk.X, pady=(0, 10))
        
        tk.Label(current_task_frame, text="当前任务:", bg='#2b2b2b', fg='white', 
                font=('Microsoft YaHei', 9)).pack(side=tk.LEFT)
        
        self.panel_current_task_var = tk.StringVar(value="无")
        tk.Label(current_task_frame, textvariable=self.panel_current_task_var, 
                bg='#2b2b2b', fg='#00ff00', font=('Microsoft YaHei', 9, 'bold')).pack(side=tk.LEFT, padx=(10, 0))
    
    def _create_task_list(self, parent):
        """创建任务列表区域"""
        task_list_frame = tk.Frame(parent, bg='#2b2b2b')
        task_list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        tk.Label(task_list_frame, text="任务列表:", bg='#2b2b2b', fg='white', 
                font=('Microsoft YaHei', 9)).pack(anchor=tk.W, pady=(0, 5))
        
        # 创建列表框容器
        listbox_container = tk.Frame(task_list_frame, bg='#2b2b2b')
        listbox_container.pack(fill=tk.BOTH, expand=True)
        
        # 创建任务列表框（无边框）
        self.panel_task_listbox = tk.Listbox(listbox_container, bg='#3b3b3b', fg='white',
                                           selectbackground='#0078d4', selectforeground='white',
                                           font=('Microsoft YaHei', 9), height=6,
                                           activestyle='none', relief=tk.FLAT,
                                           bd=0, highlightthickness=0)
        self.panel_task_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 隐藏滚动条，但保留滚动功能
        # panel_scrollbar = tk.Scrollbar(listbox_container, orient=tk.VERTICAL, 
        #                              command=self.panel_task_listbox.yview,
        #                              bg='#3b3b3b', troughcolor='#2b2b2b',
        #                              activebackground='#555555')
        # panel_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 绑定鼠标事件
        self.panel_task_listbox.bind('<Button-1>', self.on_panel_task_click)
        self.panel_task_listbox.bind('<Double-Button-1>', self.on_panel_task_double_click)
        self.panel_task_listbox.bind('<ButtonRelease-1>', self.on_panel_task_release)
        
        # 让列表框获得焦点
        self.panel_task_listbox.focus_set()
    
    def _create_operation_hints(self, parent):
        """创建操作提示区域"""
        hint_frame = tk.Frame(parent, bg='#2b2b2b')
        hint_frame.pack(fill=tk.X, pady=(5, 0))
        
        tk.Label(hint_frame, text="Ctrl+↑↓键选择 | 使用任务快捷键启动/停止", bg='#2b2b2b', fg='#888888', 
                font=('Microsoft YaHei', 8)).pack(anchor=tk.W)
    
    def show_task_panel(self):
        """显示任务面板"""
        if self.task_panel_window is None:
            self.create_task_panel()
        else:
            self.task_panel_window.deiconify()
    
    def hide_task_panel(self):
        """隐藏任务面板"""
        if self.task_panel_window is not None:
            # 在隐藏前保存当前位置
            try:
                x = self.task_panel_window.winfo_x()
                y = self.task_panel_window.winfo_y()
                self.save_panel_position(x, y)
            except Exception as e:
                print(f"保存任务面板位置失败: {e}")
            
            self.task_panel_window.withdraw()
    
    def close_task_panel(self):
        """关闭任务面板并取消勾选"""
        # 保存当前位置
        if self.task_panel_window is not None:
            try:
                x = self.task_panel_window.winfo_x()
                y = self.task_panel_window.winfo_y()
                self.save_panel_position(x, y)
            except Exception as e:
                print(f"保存任务面板位置失败: {e}")
        
        self.hide_task_panel()
        self.ui.show_task_panel_var.set(False)
        self.task_manager.app_settings['show_task_panel'] = False
        self.task_manager.save_app_settings()
        self.update_status("任务窗口面板已关闭")
    

    
