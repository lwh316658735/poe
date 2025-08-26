# -*- coding: utf-8 -*-
"""
任务面板模块
负责创建和管理任务面板窗口
"""
import tkinter as tk


class TaskPanel:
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
        self.task_panel_window = tk.Toplevel(self.parent)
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
        # self.panel_task_listbox.configure(yscrollcommand=panel_scrollbar.set)
        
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
    

    
    def start_drag_task_panel(self, event):
        """开始拖拽任务面板"""
        self.drag_start_x = event.x_root
        self.drag_start_y = event.y_root
    
    def drag_task_panel(self, event):
        """拖拽任务面板"""
        if self.task_panel_window is not None:
            x = self.task_panel_window.winfo_x() + (event.x_root - self.drag_start_x)
            y = self.task_panel_window.winfo_y() + (event.y_root - self.drag_start_y)
            self.task_panel_window.geometry(f"+{x}+{y}")
            self.drag_start_x = event.x_root
            self.drag_start_y = event.y_root
            
            # 保存任务面板位置到配置
            self.save_panel_position(x, y)
    
    def on_panel_task_up(self, e=None):
        """任务面板上键事件（全局快捷键）"""
        try:
            # 只有当任务面板显示时才响应
            if self.task_panel_window is None or not self.task_panel_window.winfo_viewable():
                return
            
            if self.panel_task_listbox.size() > 0:
                if self.panel_selected_index == -1:
                    # 如果没有选中任何任务，选中最后一项
                    self.panel_selected_index = self.panel_task_listbox.size() - 1
                elif self.panel_selected_index > 0:
                    self.panel_selected_index -= 1
                else:
                    self.panel_selected_index = self.panel_task_listbox.size() - 1  # 循环到最后一项
                
                # 更新选中状态
                self.panel_task_listbox.selection_clear(0, tk.END)
                self.panel_task_listbox.selection_set(self.panel_selected_index)
                self.panel_task_listbox.activate(self.panel_selected_index)
                
                # 自动滑动到可见区域
                self.panel_task_listbox.see(self.panel_selected_index)
                
                # 通知主程序同步选择
                if self.sync_callback:
                    self.sync_callback()
                
        except Exception as e:
            print(f"任务面板上键事件处理失败: {e}")
    
    def on_panel_task_down(self, e=None):
        """任务面板下键事件（全局快捷键）"""
        try:
            # 只有当任务面板显示时才响应
            if self.task_panel_window is None or not self.task_panel_window.winfo_viewable():
                return
            
            if self.panel_task_listbox.size() > 0:
                if self.panel_selected_index == -1:
                    # 如果没有选中任何任务，选中第一项
                    self.panel_selected_index = 0
                elif self.panel_selected_index < self.panel_task_listbox.size() - 1:
                    self.panel_selected_index += 1
                else:
                    self.panel_selected_index = 0  # 循环到第一项
                
                # 更新选中状态
                self.panel_task_listbox.selection_clear(0, tk.END)
                self.panel_task_listbox.selection_set(self.panel_selected_index)
                self.panel_task_listbox.activate(self.panel_selected_index)
                
                # 自动滑动到可见区域
                self.panel_task_listbox.see(self.panel_selected_index)
                
                # 通知主程序同步选择
                if self.sync_callback:
                    self.sync_callback()
                
        except Exception as e:
            print(f"任务面板下键事件处理失败: {e}")    

    def on_panel_task_click(self, event):
        """任务面板点击事件 - 更新选中索引"""
        try:
            # 获取点击的项目索引
            clicked_index = self.panel_task_listbox.nearest(event.y)
            
            if 0 <= clicked_index < self.panel_task_listbox.size():
                self.panel_selected_index = clicked_index
                
                # 手动设置选中状态
                self.panel_task_listbox.selection_clear(0, tk.END)
                self.panel_task_listbox.selection_set(clicked_index)
                self.panel_task_listbox.activate(clicked_index)
                
                # 通知主程序同步选择
                if self.sync_callback:
                    self.sync_callback()
        except Exception as e:
            print(f"任务面板点击事件处理失败: {e}")
    
    def on_panel_task_double_click(self, event):
        """任务面板双击事件 - 只更新选择，不启动任务"""
        try:
            selection = self.panel_task_listbox.curselection()
            if selection:
                self.panel_selected_index = selection[0]
                # 通知主程序同步选择
                if self.sync_callback:
                    self.sync_callback()
        except Exception as e:
            print(f"任务面板双击事件处理失败: {e}")
    
    def on_panel_task_release(self, event):
        """任务面板鼠标释放事件 - 确保选择同步"""
        try:
            # 延迟一点执行，确保listbox的选择状态已更新
            self.task_panel_window.after(10, self._delayed_sync_selection)
        except Exception as e:
            print(f"任务面板鼠标释放事件处理失败: {e}")
    
    def _delayed_sync_selection(self):
        """延迟同步选择"""
        try:
            selection = self.panel_task_listbox.curselection()
            if selection:
                self.panel_selected_index = selection[0]
                # 通知主程序同步选择
                if self.sync_callback:
                    self.sync_callback()
        except Exception as e:
            print(f"延迟同步选择失败: {e}")
    
    
    def update_panel_task_list(self):
        """更新任务面板中的任务列表"""
        try:
            if self.task_panel_window is None or not hasattr(self, 'panel_task_listbox'):
                return
            
            # 清空列表
            self.panel_task_listbox.delete(0, tk.END)
            
            # 添加任务到列表，根据实际运行状态显示（排除子任务）
            for task_id, task in self.task_manager.reforge_tasks.items():
                task_name = str(task.name)
                
                # 跳过子任务（以"子任务-"开头的任务不在面板中显示）
                if task_name.startswith("子任务-"):
                    continue
                
                # 检查任务是否正在运行
                is_running = (self.task_manager.current_running_task == task_id and 
                             hasattr(task, 'running') and task.running) or \
                            (hasattr(task, 'is_running') and task.is_running)
                
                if is_running:
                    display_name = f"{task_name} [运行中]"
                else:
                    display_name = task_name
                    
                self.panel_task_listbox.insert(tk.END, display_name)
            
            # 确保选中索引有效
            if self.panel_task_listbox.size() > 0:
                if self.panel_selected_index >= self.panel_task_listbox.size():
                    self.panel_selected_index = -1  # 重置为没有选中
                
                # 只有当有有效选中索引时才设置选中状态
                if self.panel_selected_index >= 0:
                    self.panel_task_listbox.selection_set(self.panel_selected_index)
                    self.panel_task_listbox.activate(self.panel_selected_index)
                    self.panel_task_listbox.see(self.panel_selected_index)
                
        except Exception as e:
            print(f"更新任务面板列表失败: {e}")
    
    def sync_task_panel_status(self):
        """同步任务面板状态显示"""
        if self.task_panel_window is not None and hasattr(self, 'panel_current_task_var'):
            # 同步当前运行任务
            current_task = self.ui.current_running_task_var.get()
            self.panel_current_task_var.set(current_task)
            
            # 更新任务列表
            self.update_panel_task_list()
    
    def select_task_by_name(self, task_name):
        """根据任务名称选中任务面板中的对应项"""
        try:
            if self.task_panel_window is None or not hasattr(self, 'panel_task_listbox'):
                return
            
            # 遍历任务列表，找到匹配的任务
            for i in range(self.panel_task_listbox.size()):
                task_text = self.panel_task_listbox.get(i)
                # 去掉状态标识
                clean_task_name = task_text.replace(" [运行中]", "")
                
                if clean_task_name == task_name:
                    # 更新选中索引
                    self.panel_selected_index = i
                    
                    # 更新选中状态
                    self.panel_task_listbox.selection_clear(0, tk.END)
                    self.panel_task_listbox.selection_set(i)
                    self.panel_task_listbox.activate(i)
                    self.panel_task_listbox.see(i)
                    
                    #print(f"🔄 任务面板已同步选择: {task_name}")
                    break
                    
        except Exception as e:
            print(f"任务面板选择同步失败: {e}")
    
    def clear_selection(self):
        """清除任务面板的选择"""
        try:
            if self.task_panel_window is not None and hasattr(self, 'panel_task_listbox'):
                self.panel_task_listbox.selection_clear(0, tk.END)
                # 重置选中索引为-1（没有选中）
                self.panel_selected_index = -1
                #print("🔄 任务面板已清除选择")
        except Exception as e:
            print(f"清除任务面板选择失败: {e}")
    
    def save_panel_position(self, x, y):
        """保存任务面板位置到配置"""
        try:
            # 保存到任务管理器的应用设置中
            self.task_manager.app_settings['task_panel_x'] = x
            self.task_manager.app_settings['task_panel_y'] = y
            self.task_manager.save_app_settings()
        except Exception as e:
            print(f"保存任务面板位置失败: {e}")
    
    def load_panel_position(self):
        """从配置加载任务面板位置"""
        try:
            # 从任务管理器的应用设置中加载
            x = self.task_manager.app_settings.get('task_panel_x', 10)
            y = self.task_manager.app_settings.get('task_panel_y', 10)
            
            # 确保位置在屏幕范围内
            import tkinter as tk
            screen_width = self.parent.winfo_screenwidth()
            screen_height = self.parent.winfo_screenheight()
            
            # 限制位置范围，确保窗口不会完全移出屏幕
            x = max(0, min(x, screen_width - 300))  # 300是面板宽度
            y = max(0, min(y, screen_height - 200))  # 200是面板高度
            
            return x, y
        except Exception as e:
            print(f"加载任务面板位置失败: {e}")
            return 10, 10  # 返回默认位置
    
    def destroy(self):
        """销毁任务面板"""
        if self.task_panel_window is not None:
            try:
                # 在销毁前保存当前位置
                x = self.task_panel_window.winfo_x()
                y = self.task_panel_window.winfo_y()
                self.save_panel_position(x, y)
                
                self.task_panel_window.destroy()
                self.task_panel_window = None
            except Exception as e:
                print(f"销毁任务面板时出错: {e}")