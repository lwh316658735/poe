# -*- coding: utf-8 -*-
"""
流程编辑器模块
用于创建和编辑流程图
"""
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter import Canvas
import random
import math

from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


class ProcessEditor:
    """流程编辑器窗口类"""
    
    def __init__(self, parent=None):
        self.parent = parent
        self.window = None
        self.canvas = None
        self.selected_node_type = None
        
        # 初始化缩放相关属性
        self.scale = 1.0
        self.min_scale = 0.5  # 最小缩放50%
        self.max_scale = 5.0  # 最大缩放500%
        
    def open_editor(self):
        """打开流程编辑器窗口"""
        if self.window and self.window.winfo_exists():
            self.window.lift()
            return
            
        # 创建新窗口
        self.window = create_hidden_toplevel(self.parent)
        self.window.title("流程编辑器")
        self.window.geometry("1000x700")
        self.window.minsize(800, 600)
        
        # 设置窗口图标(如果有的话)
        try:
            if self.parent and hasattr(self.parent, 'iconbitmap'):
                icon_path = self.parent.iconbitmap()
                if icon_path:
                    self.window.iconbitmap(icon_path)
        except Exception as e:
            # 忽略图标设置错误
            print(f"设置窗口图标失败: {e}")
        
        # 配置网格权重
        self.window.columnconfigure(1, weight=1)
        self.window.rowconfigure(0, weight=1)
        
        # 创建左侧节点面板
        self.create_node_panel()
        
        # 创建右侧画板
        self.create_canvas_panel()
        
        # 创建底部工具栏
        self.create_toolbar()
        show_window_when_ready(self.window)
    
    def create_node_panel(self):
        """创建左侧节点面板"""
        # 左侧面板框架
        left_frame = ttk.Frame(self.window, padding="10")
        left_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))
        
        # 节点类型标签
        ttk.Label(left_frame, text="流程节点", font=("Microsoft YaHei", 12, "bold")).grid(row=0, column=0, pady=(0, 10))
        
        # 基础节点
        basic_frame = ttk.LabelFrame(left_frame, text="基础节点", padding="5")
        basic_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        basic_nodes = [
            ("开始", "start", "#90EE90"),
            ("结束", "end", "#FFB6C1"),
            ("流程", "process", "#87CEEB"),
            ("决策", "decision", "#FFD700"),
            ("延迟", "delay", "#DDA0DD")
        ]
        
        for i, (name, node_type, color) in enumerate(basic_nodes):
            btn = tk.Button(basic_frame, text=name, width=8, height=2,
                           bg=color, relief="raised", 
                           command=lambda t=node_type: self.select_node_type(t))
            btn.grid(row=i//2, column=i%2, padx=2, pady=2)
            
            # 添加拖拽事件绑定
            self.bind_drag_events(btn, node_type)
        
        # 游戏操作节点
        game_frame = ttk.LabelFrame(left_frame, text="游戏操作", padding="5")
        game_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        game_nodes = [
            ("点击", "click", "#FFA07A"),
            ("按键", "keypress", "#98FB98"),
            ("移动", "move", "#F0E68C"),
            ("等待", "wait", "#D3D3D3"),
            ("检查物品", "check_item", "#FFE4E1")
        ]
        
        for i, (name, node_type, color) in enumerate(game_nodes):
            btn = tk.Button(game_frame, text=name, width=8, height=2,
                           bg=color, relief="raised",
                           command=lambda t=node_type: self.select_node_type(t))
            btn.grid(row=i//2, column=i%2, padx=2, pady=2)
            
            # 添加拖拽事件绑定
            self.bind_drag_events(btn, node_type)
        
        # 循环控制节点
        loop_frame = ttk.LabelFrame(left_frame, text="循环控制", padding="5")
        loop_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        loop_nodes = [
            ("循环开始", "loop_start", "#FFEFD5"),
            ("循环结束", "loop_end", "#FFEFD5"),
            ("跳出循环", "break", "#F5DEB3"),
            ("继续循环", "continue", "#F5DEB3")
        ]
        
        for i, (name, node_type, color) in enumerate(loop_nodes):
            btn = tk.Button(loop_frame, text=name, width=8, height=2,
                           bg=color, relief="raised",
                           command=lambda t=node_type: self.select_node_type(t))
            btn.grid(row=i//2, column=i%2, padx=2, pady=2)
            
            # 添加拖拽事件绑定
            self.bind_drag_events(btn, node_type)
        
        # 当前选择显示
        self.selected_label = ttk.Label(left_frame, text="未选择节点", foreground="blue")
        self.selected_label.grid(row=4, column=0, pady=(10, 0))
        
        # 配置左侧面板网格权重
        left_frame.columnconfigure(0, weight=1)
    
    def bind_drag_events(self, widget, node_type):
        """为节点按钮绑定拖拽事件"""
        def on_button_press(event):
            self.drag_start_widget = widget
            self.dragging_node_type = node_type
            widget.config(relief="sunken")
        
        def on_button_motion(event):
            if self.dragging_node_type:
                # 获取鼠标在窗口中的绝对位置
                x = widget.winfo_rootx() + event.x
                y = widget.winfo_rooty() + event.y
                
                # 创建或更新拖拽幽灵节点
                self.update_drag_ghost(x, y)
        
        def on_button_release(event):
            if self.dragging_node_type:
                # 获取鼠标释放位置
                x = widget.winfo_rootx() + event.x
                y = widget.winfo_rooty() + event.y
                
                # 检查是否释放在画板区域
                canvas_x1 = self.canvas.winfo_rootx()
                canvas_y1 = self.canvas.winfo_rooty()
                canvas_x2 = canvas_x1 + self.canvas.winfo_width()
                canvas_y2 = canvas_y1 + self.canvas.winfo_height()
                
                if canvas_x1 <= x <= canvas_x2 and canvas_y1 <= y <= canvas_y2:
                    # 转换为画板内的坐标
                    canvas_x = self.canvas.canvasx(x - canvas_x1)
                    canvas_y = self.canvas.canvasy(y - canvas_y1)
                    
                    # 对齐到网格
                    canvas_x, canvas_y = self.snap_to_grid(canvas_x, canvas_y)
                    
                    # 在画板中创建节点
                    self.create_node(canvas_x, canvas_y, self.dragging_node_type)
                
                # 清理拖拽状态
                self.cleanup_drag()
            
            widget.config(relief="raised")
        
        # 绑定事件
        widget.bind('<Button-1>', on_button_press)
        widget.bind('<B1-Motion>', on_button_motion)
        widget.bind('<ButtonRelease-1>', on_button_release)
    
    def create_canvas_panel(self):
        """创建右侧画板面板"""
        # 右侧面板框架
        right_frame = ttk.Frame(self.window, padding="10")
        right_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(5, 0))
        
        # 画板标题
        ttk.Label(right_frame, text="流程设计", font=("Microsoft YaHei", 12, "bold")).grid(row=0, column=0, pady=(0, 10))
        
        # 创建画板框架
        canvas_frame = ttk.Frame(right_frame)
        canvas_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 创建带滚动条的画板
        self.canvas = Canvas(canvas_frame, bg="white", scrollregion=(0, 0, 2000, 2000))
        
        # 创建滚动条
        v_scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=self.canvas.yview)
        h_scrollbar = ttk.Scrollbar(canvas_frame, orient="horizontal", command=self.canvas.xview)
        
        self.canvas.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        # 绑定滚动条事件，确保滚动时重绘网格
        def on_scroll(*args):
            self.canvas.update_idletasks()
            if hasattr(self, '_grid_redraw_id'):
                self.window.after_cancel(self._grid_redraw_id)
            self._grid_redraw_id = self.window.after(50, self.draw_grid)
        
        v_scrollbar.configure(command=lambda *args: (self.canvas.yview(*args), on_scroll()))
        h_scrollbar.configure(command=lambda *args: (self.canvas.xview(*args), on_scroll()))
        
        # 布局画板和滚动条
        self.canvas.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        v_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        h_scrollbar.grid(row=1, column=0, sticky=(tk.W, tk.E))
        
        # 配置画板框架网格权重
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)
        
        # 配置右侧面板网格权重
        right_frame.columnconfigure(0, weight=1)
        right_frame.rowconfigure(1, weight=1)
        
        # 绑定画板事件
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_canvas_release)
        self.canvas.bind("<Double-Button-1>", self.on_canvas_double_click)
        self.canvas.bind("<Motion>", self.on_canvas_motion)
        self.canvas.bind("<Button-3>", self.on_canvas_right_click)  # 右键点击
        
        # 绑定鼠标滚轮缩放事件
        self.canvas.bind("<Control-MouseWheel>", self.on_mouse_wheel)
        self.canvas.bind("<Control-Button-4>", self.on_mouse_wheel)  # Linux
        self.canvas.bind("<Control-Button-5>", self.on_mouse_wheel)  # Linux
        
        # 绑定滚动事件，确保滚动时重绘网格
        self.canvas.bind("<Configure>", self.on_canvas_configure)
        
        # 让画板可以获得焦点以接收键盘事件
        self.canvas.focus_set()
        
        # 绑定键盘事件到窗口，这样更可靠
        self.window.bind("<Key-Delete>", self.on_delete_key)
        self.window.bind("<Key-BackSpace>", self.on_delete_key)  # 也支持退格键
        
        # 也绑定到画布，双重保险
        self.canvas.bind("<Key-Delete>", self.on_delete_key)
        self.canvas.bind("<Key-BackSpace>", self.on_delete_key)
        
        # 确保画布在点击时获得焦点
        self.canvas.bind("<Button-1>", self.on_canvas_click_with_focus, add="+")
        
        # 绘制网格
        self.draw_grid()
        
        # 存储节点信息
        self.nodes = []
        self.connections = []
        self.dragging = None
        
        # 拖拽相关
        self.dragging_node_type = None
        self.drag_ghost = None
        self.drag_start_widget = None
        
        # 连接相关
        self.connecting = False
        self.connection_start_node = None
        self.connection_start_point = None
        self.connection_start_coords = None
        self.temp_connection_line = None
        
        # 节点大小调整相关
        self.resizing = None
        self.resize_handle = None
        self.resize_start_x = 0
        self.resize_start_y = 0
        self.resize_start_width = 0
        self.resize_start_height = 0
        self.resize_handles = []  # 存储当前显示的调整手柄
        
        # 画布拖动相关
        self.canvas_dragging = False
        self.canvas_drag_start_x = 0
        self.canvas_drag_start_y = 0
        
        # 节点复制相关
        self.copied_node = None
        
        # 菜单抑制相关
        self.suppress_canvas_menu = False
        
    def create_toolbar(self):
        """创建底部工具栏"""
        toolbar_frame = ttk.Frame(self.window)
        toolbar_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))
        
        # 工具按钮
        ttk.Button(toolbar_frame, text="清空画板", command=self.clear_canvas).grid(row=0, column=0, padx=5)
        ttk.Button(toolbar_frame, text="保存流程", command=self.save_process).grid(row=0, column=1, padx=5)
        ttk.Button(toolbar_frame, text="加载流程", command=self.load_process).grid(row=0, column=2, padx=5)
        ttk.Button(toolbar_frame, text="导出图片", command=self.export_image).grid(row=0, column=3, padx=5)
        
        # 缩放信息显示
        ttk.Label(toolbar_frame, text="缩放:").grid(row=0, column=4, padx=(20, 5))
        self.scale_label = ttk.Label(toolbar_frame, text="100%", foreground="blue")
        self.scale_label.grid(row=0, column=5, padx=5)
        
        # 重置缩放按钮
        ttk.Button(toolbar_frame, text="重置缩放", command=self.reset_scale).grid(row=0, column=6, padx=5)
        
        # 右侧关闭按钮
        ttk.Button(toolbar_frame, text="关闭", command=self.close_window).grid(row=0, column=7, padx=(20, 5))
        
    def draw_grid(self):
        """绘制固定间距的网格背景"""
        # 清除之前的网格
        self.canvas.delete("grid_line")
        
        # 获取当前可视区域
        visible_x1 = self.canvas.canvasx(0)
        visible_y1 = self.canvas.canvasy(0)
        visible_x2 = self.canvas.canvasx(self.canvas.winfo_width())
        visible_y2 = self.canvas.canvasy(self.canvas.winfo_height())
        
        # 扩展可视区域以确保完整覆盖
        margin = 100
        x1 = visible_x1 - margin
        y1 = visible_y1 - margin  
        x2 = visible_x2 + margin
        y2 = visible_y2 + margin
        
        # 固定的网格大小（在画布坐标系中的实际大小，不受缩放影响）
        grid_size = 20
        
        # 计算网格起始位置（确保网格线对齐）
        start_x = int(x1 // grid_size) * grid_size
        start_y = int(y1 // grid_size) * grid_size
        
        # 根据缩放调整网格外观，但不改变间距
        grid_color, line_width = self.calculate_grid_appearance()
        
        # 绘制垂直线
        x = start_x
        while x <= x2:
            self.canvas.create_line(x, y1, x, y2, fill=grid_color, width=line_width, tags="grid_line")
            x += grid_size
        
        # 绘制水平线
        y = start_y
        while y <= y2:
            self.canvas.create_line(x1, y, x2, y, fill=grid_color, width=line_width, tags="grid_line")
            y += grid_size
        
        # 将所有网格线移动到最底层
        self.canvas.tag_lower("grid_line")
    
    def calculate_grid_appearance(self):
        """根据缩放级别计算网格的外观（颜色和线宽）"""
        if self.scale >= 1.5:
            # 放大时使用较淡的颜色
            return "#F0F0F0", 1
        elif self.scale >= 0.7:
            # 正常缩放时使用标准外观
            return "#E0E0E0", 1
        else:
            # 缩小时使用稍微明显一点的颜色
            return "#D0D0D0", 1
    
    def get_grid_size(self):
        """获取固定的网格大小（用于对齐）"""
        return 20  # 固定20像素网格，不受缩放影响
    
    def snap_to_grid(self, x, y):
        """将坐标对齐到网格"""
        grid_size = self.get_grid_size()
        if grid_size > 0:
            aligned_x = round(x / grid_size) * grid_size
            aligned_y = round(y / grid_size) * grid_size
            return aligned_x, aligned_y
        return x, y
    
    def select_node_type(self, node_type):
        """选择节点类型"""
        self.selected_node_type = node_type
        self.selected_label.config(text=f"已选择: {node_type}")
        
        # 节点只能通过拖拽创建，不需要改变鼠标光标
    
    def on_canvas_click(self, event):
        """画板点击事件"""
        # 检查是否按下了Ctrl键
        if event.state & 0x4:  # Ctrl键被按下
            # 开始画布拖动
            self.canvas_dragging = True
            self.canvas_drag_start_x = event.x
            self.canvas_drag_start_y = event.y
            self.canvas.config(cursor="fleur")  # 设置拖动光标
            return
        
        # 转换坐标到画板坐标系
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        
        # 查找点击的元素
        clicked_item = self.canvas.find_closest(x, y)[0]
        
        # 调整手柄的事件已经通过tag_bind直接绑定，不需要在这里处理
        
        # 检查是否点击了连接点
        if self.handle_connection_point_click(clicked_item, x, y):
            return
        
        # 节点只能通过拖拽创建，不支持点击创建
        else:
            # 如果正在连接，结束连接
            if self.connecting:
                self.end_connection()
                return
            
            # 检查是否点击了调整手柄
            clicked_handle_node = None
            for node in self.nodes:
                if clicked_item in node['resize_handles']:
                    clicked_handle_node = node
                    break
            
            if clicked_handle_node:
                # 点击了调整手柄，不做任何处理（事件已经通过tag_bind处理）
                return
            
            # 检查是否点击了节点
            clicked_node = None
            for node in self.nodes:
                if clicked_item in node['items']:
                    clicked_node = node
                    break
            
            if clicked_node:
                # 取消所有连接线的选中状态
                for connection in self.connections:
                    if connection.get('selected', False):
                        connection['selected'] = False
                        self.canvas.itemconfig(connection['line'], fill="black", width=2)
                
                # 隐藏连接线提示
                self.hide_connection_hint()
                
                # 选中节点
                self.select_node(clicked_node)
                self.dragging = clicked_node
                self.drag_start_x = x
                self.drag_start_y = y
            else:
                # 点击空白区域，取消所有选中
                for node in self.nodes:
                    if node['selected']:
                        node['selected'] = False
                        self.hide_resize_handles(node)
                
                # 取消所有连接线的选中状态
                for connection in self.connections:
                    if connection.get('selected', False):
                        connection['selected'] = False
                        self.canvas.itemconfig(connection['line'], fill="black", width=2)
                
                # 隐藏连接线提示
                self.hide_connection_hint()
    
    def on_canvas_drag(self, event):
        """画板拖拽事件"""
        # 如果正在拖动画布
        if self.canvas_dragging:
            # 计算鼠标移动距离
            dx = event.x - self.canvas_drag_start_x
            dy = event.y - self.canvas_drag_start_y
            
            # 根据缩放级别调整移动阈值
            # 缩放越大，阈值越大，避免过于敏感
            base_threshold = 3
            if self.scale > 1.0:
                # 放大时，提高阈值
                movement_threshold = int(base_threshold * self.scale)
            else:
                # 缩小时，降低阈值但保持最小值
                movement_threshold = max(2, int(base_threshold * self.scale))
            
            # 只有移动距离超过阈值才进行滚动
            if abs(dx) >= movement_threshold or abs(dy) >= movement_threshold:
                # 根据缩放调整基础灵敏度
                if self.scale > 1.0:
                    # 放大时，降低灵敏度
                    base_sensitivity = 0.3 / self.scale
                else:
                    # 缩小时，适当提高灵敏度
                    base_sensitivity = 0.4 * (1.5 - self.scale * 0.3)
                
                # 限制灵敏度范围
                sensitivity = max(0.1, min(1.0, base_sensitivity))
                
                # 计算实际滚动距离，确保至少为1
                if abs(dx) >= movement_threshold:
                    scroll_dx = max(1, int(abs(dx) * sensitivity)) * (1 if dx > 0 else -1)
                else:
                    scroll_dx = 0
                    
                if abs(dy) >= movement_threshold:
                    scroll_dy = max(1, int(abs(dy) * sensitivity)) * (1 if dy > 0 else -1)
                else:
                    scroll_dy = 0
                
                # 执行滚动
                if scroll_dx != 0:
                    self.canvas.xview_scroll(-scroll_dx, "units")
                    
                if scroll_dy != 0:
                    self.canvas.yview_scroll(-scroll_dy, "units")
                
                # 如果有滚动，重绘网格
                if scroll_dx != 0 or scroll_dy != 0:
                    self.draw_grid()
                
                # 更新拖动起点
                self.canvas_drag_start_x = event.x
                self.canvas_drag_start_y = event.y
            return
        
        # 如果正在调整大小，处理调整大小事件
        if self.resizing:
            self.do_resize(event, self.resizing, self.resize_handle)
            return
            
        if self.dragging:
            # 计算移动距离
            new_x = self.canvas.canvasx(event.x)
            new_y = self.canvas.canvasy(event.y)
            dx = new_x - self.drag_start_x
            dy = new_y - self.drag_start_y
            
            # 移动节点的所有图形元素（包括调整手柄）
            for item in self.dragging['items']:
                self.canvas.move(item, dx, dy)
            
            # 移动调整手柄
            for handle in self.dragging['resize_handles']:
                self.canvas.move(handle, dx, dy)
            
            # 更新节点位置
            self.dragging['x'] += dx
            self.dragging['y'] += dy
            
            # 更新相关的连接线
            self.update_node_connections(self.dragging)
            
            # 更新拖拽起点
            self.drag_start_x = new_x
            self.drag_start_y = new_y
    
    def on_canvas_release(self, event):
        """画板释放事件"""
        # 如果正在拖动画布，结束画布拖动
        if self.canvas_dragging:
            self.canvas_dragging = False
            self.canvas.config(cursor="")  # 恢复默认光标
            return
            
        # 如果正在调整大小，结束调整
        if self.resizing:
            self.end_resize(event, self.resizing)
            return
            
        if self.dragging:
            # 允许节点重叠，直接更新连接线
            self.update_node_connections(self.dragging)
        
        self.dragging = None
    
    def on_canvas_double_click(self, event):
        """画板双击事件"""
        # 转换坐标到画板坐标系
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        
        # 查找被点击的节点
        clicked_item = self.canvas.find_closest(x, y)[0]
        clicked_node = None
        
        for node in self.nodes:
            if clicked_item in node['items']:
                clicked_node = node
                break
        
        if clicked_node:
            print(f"[编辑功能] 双击了节点: {clicked_node['name']} (类型: {clicked_node['type']}, ID: {clicked_node['id']})")
            print(f"[编辑功能] 节点位置: X={clicked_node['x']:.1f}, Y={clicked_node['y']:.1f}")
            print(f"[编辑功能] 输入点数量: {clicked_node.get('input_count', 0)}, 输出点数量: {clicked_node.get('output_count', 0)}")
        else:
            print("[编辑功能] 双击了空白区域，没有找到节点")
    
    def on_canvas_motion(self, event):
        """画板鼠标移动事件"""
        if self.connecting and self.temp_connection_line:
            # 更新临时连接线
            x = self.canvas.canvasx(event.x)
            y = self.canvas.canvasy(event.y)
            
            # 计算绕过节点的路径
            path = self.calculate_connection_path(self.connection_start_coords, (x, y))
            
            # 删除旧的临时连接线
            self.canvas.delete(self.temp_connection_line)
            
            # 绘制新的临时连接线
            if len(path) >= 4:
                self.temp_connection_line = self.canvas.create_line(
                    path, fill="blue", width=2, tags="temp_connection",
                    dash=(5, 5)  # 虚线表示临时连接
                )
                # 确保临时连接线在最顶层
                self.ensure_connections_on_top()
    
    def handle_connection_point_click(self, clicked_item, x, y):
        """处理连接点的点击"""
        # 处理连接点点击事件
        
        # 改用距离检测的方式，更可靠
        closest_point = None
        closest_distance = float('inf')
        closest_node = None
        closest_type = None
        closest_index = None
        
        # 查找最近的连接点
        for node in self.nodes:
            # 检查输出点
            if 'output_points' in node:
                for i, output_point in enumerate(node['output_points']):
                    coords = self.canvas.coords(output_point)
                    if len(coords) >= 4:
                        point_x = (coords[0] + coords[2]) / 2
                        point_y = (coords[1] + coords[3]) / 2
                        distance = ((x - point_x) ** 2 + (y - point_y) ** 2) ** 0.5
                        
                        if distance < 15 and distance < closest_distance:  # 15像素内
                            closest_distance = distance
                            closest_point = output_point
                            closest_node = node
                            closest_type = 'output'
                            closest_index = i
            
            # 检查输入点
            if 'input_points' in node:
                for i, input_point in enumerate(node['input_points']):
                    coords = self.canvas.coords(input_point)
                    if len(coords) >= 4:
                        point_x = (coords[0] + coords[2]) / 2
                        point_y = (coords[1] + coords[3]) / 2
                        distance = ((x - point_x) ** 2 + (y - point_y) ** 2) ** 0.5
                        
                        if distance < 15 and distance < closest_distance:  # 15像素内
                            closest_distance = distance
                            closest_point = input_point
                            closest_node = node
                            closest_type = 'input'
                            closest_index = i
        
        if closest_point:
            # 找到了最近的连接点
            
            if closest_type == 'output':
                if not self.connecting:
                    # 开始连接
                    self.start_connection(closest_node, 'output', closest_index, x, y)
                else:
                    # 正在连接时点击了输出点，给出提示
                    print("[连接] 无法连接到输出点，请点击输入点（蓝色圆圈）")
                return True
            
            elif closest_type == 'input':
                if self.connecting:
                    # 完成连接
                    self.complete_connection(closest_node, 'input', closest_index, x, y)
                else:
                    print("[连接] 请先点击一个输出点（红色圆圈）开始连接")
                return True
        
        # 未找到连接点
        return False
    
    def start_connection(self, node, point_type, point_index, x, y):
        """开始连接"""
        if point_type != 'output':
            return  # 只能从输出点开始连接
        
        # 获取输出点的实际坐标
        output_point = node['output_points'][point_index]
        coords = self.canvas.coords(output_point)
        if len(coords) >= 4:
            # 圆形的中心坐标
            actual_x = (coords[0] + coords[2]) / 2
            actual_y = (coords[1] + coords[3]) / 2
        else:
            actual_x, actual_y = x, y
        
        self.connecting = True
        self.connection_start_node = node
        self.connection_start_point = point_index
        self.connection_start_coords = (actual_x, actual_y)
        
        print(f"[连接] 开始从节点 {node['name']} 的输出点 {point_index} 连接")
        print("[连接] 请点击目标节点的输入点（蓝色圆圈）来完成连接")
        
        # 创建临时连接线
        self.temp_connection_line = self.canvas.create_line(
            actual_x, actual_y, actual_x, actual_y, fill="blue", width=2, tags="temp_connection",
            dash=(5, 5)
        )
        # 确保临时连接线在最顶层
        self.ensure_connections_on_top()
        
        # 改变鼠标光标
        self.canvas.config(cursor="crosshair")
    
    def complete_connection(self, target_node, point_type, point_index, x, y):
        """完成连接"""
        if point_type != 'input':
            return  # 只能连接到输入点
        
        if target_node == self.connection_start_node:
            print("[连接] 无法连接到自身节点")
            self.end_connection()
            return
        
        # 获取输入点的实际坐标
        input_point = target_node['input_points'][point_index]
        coords = self.canvas.coords(input_point)
        if len(coords) >= 4:
            # 圆形的中心坐标
            actual_x = (coords[0] + coords[2]) / 2
            actual_y = (coords[1] + coords[3]) / 2
        else:
            actual_x, actual_y = x, y
        
        # 计算最终连接路径
        path = self.calculate_connection_path(self.connection_start_coords, (actual_x, actual_y))
        
        # 创建永久连接线
        connection_line = self.canvas.create_line(
            path, fill="black", width=2, tags="connection"
        )
        
        # 创建不可见的更宽的点击区域，便于选中
        click_area = self.canvas.create_line(
            path, fill="", width=8, tags="connection_click_area"
        )
        
        # 确保连接线在最顶层
        self.ensure_connections_on_top()
        
        # 存储连接信息
        connection = {
            'id': len(self.connections),
            'from_node': self.connection_start_node,
            'from_point': self.connection_start_point,
            'to_node': target_node,
            'to_point': point_index,
            'line': connection_line,
            'click_area': click_area,
            'path': path,
            'selected': False  # 添加选中状态
        }
        self.connections.append(connection)
        
        # 绑定连接线的事件
        self.bind_connection_events(connection)
        
        print(f"[连接] 完成连接: {self.connection_start_node['name']} -> {target_node['name']}")
        
        self.end_connection()
    
    def end_connection(self):
        """结束连接"""
        if self.connecting:
            print("[连接] 连接已取消")
            
        if self.temp_connection_line:
            self.canvas.delete(self.temp_connection_line)
            self.temp_connection_line = None
        
        self.connecting = False
        self.connection_start_node = None
        self.connection_start_point = None
        self.connection_start_coords = None
        
        # 恢复鼠标光标
        self.canvas.config(cursor="")
    
    def calculate_connection_path(self, start_pos, end_pos):
        """计算连接路径，强制垂直和水平直线，最短距离10像素"""
        start_x, start_y = start_pos
        end_x, end_y = end_pos
        
        # 强制垂直进出，最短距离10像素
        min_vertical_distance = 10
        
        # 计算垂直延伸点
        start_extend_y = start_y + min_vertical_distance  # 输出点向下10px
        end_extend_y = end_y - min_vertical_distance      # 输入点向上10px
        
        # 直接创建安全的垂直路径，这样可以确保所有路径都是直线
        return self.create_safe_orthogonal_path(start_x, start_y, end_x, end_y, 
                                              start_extend_y, end_extend_y)
    
    def create_safe_orthogonal_path(self, start_x, start_y, end_x, end_y, start_extend_y, end_extend_y):
        """创建简化的正交路径，连接线可以穿过节点"""
        
        # 简化路径：允许连接线穿过节点，只关注基本的垂直进出规则
        # 使用中间高度作为水平路径高度
        horizontal_y = (start_extend_y + end_extend_y) / 2
        
        # 构建简洁的正交路径
        path = [start_x, start_y]  # 起点
        
        # 当前位置
        current_x, current_y = start_x, start_y
        
        # 1. 垂直向下到start_extend_y（如果需要）
        if abs(current_y - start_extend_y) > 0.1:
            current_y = start_extend_y
            path.extend([current_x, current_y])
        
        # 2. 垂直移动到水平路径高度（如果需要且不同）
        if abs(current_y - horizontal_y) > 0.1:
            current_y = horizontal_y
            path.extend([current_x, current_y])
        
        # 3. 水平移动到终点x坐标（如果需要）
        if abs(current_x - end_x) > 0.1:
            current_x = end_x
            path.extend([current_x, current_y])
        
        # 4. 垂直移动到end_extend_y（如果需要且不同）
        if abs(current_y - end_extend_y) > 0.1:
            current_y = end_extend_y
            path.extend([current_x, current_y])
        
        # 5. 垂直移动到终点（如果需要且不同）
        if abs(current_y - end_y) > 0.1:
            current_y = end_y
            path.extend([current_x, current_y])
        
        # 确保终点被包含（如果最后一点不是终点）
        if len(path) < 2 or path[-2] != end_x or path[-1] != end_y:
            path.extend([end_x, end_y])
        
        # 清理路径：移除重复的连续点
        cleaned_path = self.clean_path(path)
        
        return cleaned_path
    
    def clean_path(self, path):
        """清理路径，移除重复点和优化线段"""
        if len(path) < 4:
            return path
        
        cleaned = [path[0], path[1]]  # 起点
        
        for i in range(2, len(path), 2):
            x, y = path[i], path[i + 1]
            prev_x, prev_y = cleaned[-2], cleaned[-1]
            
            # 跳过重复点
            if abs(x - prev_x) < 0.1 and abs(y - prev_y) < 0.1:
                continue
            
            # 检查是否与前一个线段在同一直线上
            if len(cleaned) >= 4:
                prev_prev_x, prev_prev_y = cleaned[-4], cleaned[-3]
                
                # 如果三点共线且在同一直线上，移除中间点
                if ((abs(prev_x - prev_prev_x) < 0.1 and abs(x - prev_x) < 0.1) or  # 垂直线
                    (abs(prev_y - prev_prev_y) < 0.1 and abs(y - prev_y) < 0.1)):   # 水平线
                    # 更新最后一点而不是添加中间点
                    cleaned[-2], cleaned[-1] = x, y
                else:
                    cleaned.extend([x, y])
            else:
                cleaned.extend([x, y])
        
        return cleaned
    
    def find_safe_horizontal_y(self, start_x, end_x, start_extend_y, end_extend_y, obstacles):
        """找到安全的水平路径Y坐标"""
        min_x = min(start_x, end_x)
        max_x = max(start_x, end_x)
        
        # 候选水平高度
        candidates = []
        
        # 1. 尝试中间高度
        mid_y = (start_extend_y + end_extend_y) / 2
        candidates.append(mid_y)
        
        # 2. 尝试start_extend_y高度
        candidates.append(start_extend_y)
        
        # 3. 尝试end_extend_y高度  
        candidates.append(end_extend_y)
        
        if obstacles:
            # 4. 尝试所有障碍物上方
            max_bottom = max(obs['bottom'] for obs in obstacles)
            candidates.append(max_bottom + 20)
            
            # 5. 尝试所有障碍物下方
            min_top = min(obs['top'] for obs in obstacles)
            candidates.append(min_top - 20)
        
        # 检查每个候选高度
        for y in candidates:
            if self.is_horizontal_y_safe(min_x, max_x, y, obstacles):
                return y
        
        # 如果没有找到安全高度，使用更大的偏移
        if obstacles:
            max_bottom = max(obs['bottom'] for obs in obstacles)
            min_top = min(obs['top'] for obs in obstacles)
            
            # 选择偏移更小的方向
            upper_offset = abs(min_top - 30 - mid_y)
            lower_offset = abs(max_bottom + 30 - mid_y) 
            
            return min_top - 30 if upper_offset < lower_offset else max_bottom + 30
        
        # 默认返回中间高度
        return mid_y
    
    def is_horizontal_y_safe(self, min_x, max_x, y, obstacles):
        """检查水平线在指定Y坐标是否安全"""
        for obs in obstacles:
            # 检查水平线段是否与障碍物相交
            if (obs['left'] < max_x and obs['right'] > min_x and 
                obs['top'] <= y <= obs['bottom']):
                return False
        return True
    
    def get_blocking_nodes_vertical(self, start_pos, end_pos, start_extend_y, end_extend_y):
        """获取垂直路径上可能阻挡的节点"""
        start_x, start_y = start_pos
        end_x, end_y = end_pos
        
        blocking_nodes = []
        
        # 计算垂直路径的边界框
        min_x = min(start_x, end_x) - 20  # 增加一些边距
        max_x = max(start_x, end_x) + 20
        min_y = min(start_extend_y, end_extend_y) - 20
        max_y = max(start_extend_y, end_extend_y) + 20
        
        for node in self.nodes:
            # 获取节点的边界框
            node_left = node['x'] - node['width'] // 2
            node_right = node['x'] + node['width'] // 2
            node_top = node['y'] - node['height'] // 2
            node_bottom = node['y'] + node['height'] // 2
            
            # 检查节点是否在路径区域内
            if (node_right >= min_x and node_left <= max_x and 
                node_bottom >= min_y and node_top <= max_y):
                # 排除起点和终点所在的节点
                start_node = self.get_node_at_position(start_pos)
                end_node = self.get_node_at_position(end_pos)
                if node != start_node and node != end_node:
                    blocking_nodes.append(node)
        
        return blocking_nodes
    
    def create_vertical_path(self, start_x, start_y, end_x, end_y, start_extend_y, end_extend_y):
        """创建简单的垂直进出路径（纯直线，无斜线）"""
        # 检查简单路径是否与任何节点距离过近
        simple_path = [
            start_x, start_y,           # 起点（输出点）
            start_x, start_extend_y,    # 垂直向下10px
            end_x, end_extend_y,        # 水平到终点上方10px
            end_x, end_y                # 垂直向上到终点（输入点）
        ]
        
        # 检查路径是否与节点距离过近
        if self.path_too_close_to_nodes(simple_path):
            # 如果距离过近，需要绕行
            return self.create_safe_vertical_path(start_x, start_y, end_x, end_y, start_extend_y, end_extend_y)
        
        return simple_path
    
    def path_too_close_to_nodes(self, path):
        """检查路径是否距离任何节点太近（<=10像素）"""
        min_distance = 10
        
        # 检查路径的每个线段
        for i in range(0, len(path) - 2, 2):
            x1, y1 = path[i], path[i + 1]
            x2, y2 = path[i + 2], path[i + 3]
            
            # 检查这个线段与所有节点的距离
            for node in self.nodes:
                # 获取起点和终点所在的节点，不检查它们
                start_node = self.get_node_at_position((path[0], path[1]))
                end_node = self.get_node_at_position((path[-2], path[-1]))
                
                if node == start_node or node == end_node:
                    continue
                
                distance = self.distance_line_to_rect(x1, y1, x2, y2, node)
                if distance <= min_distance:
                    return True
        
        return False
    
    def distance_line_to_rect(self, x1, y1, x2, y2, node):
        """计算线段到矩形的最短距离"""
        # 获取节点的边界框
        rect_left = node['x'] - node['width'] // 2
        rect_right = node['x'] + node['width'] // 2
        rect_top = node['y'] - node['height'] // 2
        rect_bottom = node['y'] + node['height'] // 2
        
        # 如果线段是垂直的
        if abs(x1 - x2) < 1:
            line_x = x1
            line_y1, line_y2 = min(y1, y2), max(y1, y2)
            
            # 检查垂直线与矩形的距离
            if rect_left <= line_x <= rect_right:
                # 线在矩形的垂直范围内
                if line_y2 < rect_top:
                    return rect_top - line_y2
                elif line_y1 > rect_bottom:
                    return line_y1 - rect_bottom
                else:
                    return 0  # 相交
            else:
                # 线在矩形外
                horizontal_dist = min(abs(line_x - rect_left), abs(line_x - rect_right))
                if line_y2 < rect_top:
                    return ((horizontal_dist ** 2) + ((rect_top - line_y2) ** 2)) ** 0.5
                elif line_y1 > rect_bottom:
                    return ((horizontal_dist ** 2) + ((line_y1 - rect_bottom) ** 2)) ** 0.5
                else:
                    return horizontal_dist
        
        # 如果线段是水平的
        elif abs(y1 - y2) < 1:
            line_y = y1
            line_x1, line_x2 = min(x1, x2), max(x1, x2)
            
            # 检查水平线与矩形的距离
            if rect_top <= line_y <= rect_bottom:
                # 线在矩形的水平范围内
                if line_x2 < rect_left:
                    return rect_left - line_x2
                elif line_x1 > rect_right:
                    return line_x1 - rect_right
                else:
                    return 0  # 相交
            else:
                # 线在矩形外
                vertical_dist = min(abs(line_y - rect_top), abs(line_y - rect_bottom))
                if line_x2 < rect_left:
                    return ((vertical_dist ** 2) + ((rect_left - line_x2) ** 2)) ** 0.5
                elif line_x1 > rect_right:
                    return ((vertical_dist ** 2) + ((line_x1 - rect_right) ** 2)) ** 0.5
                else:
                    return vertical_dist
        
        # 如果不是纯水平或垂直线（理论上不应该发生）
        return float('inf')
    
    def create_safe_vertical_path(self, start_x, start_y, end_x, end_y, start_extend_y, end_extend_y):
        """创建与所有节点保持安全距离的垂直路径"""
        safe_distance = 15  # 安全距离
        
        # 获取所有节点的边界信息
        all_obstacles = []
        for node in self.nodes:
            # 排除起点和终点节点
            start_node = self.get_node_at_position((start_x, start_y))
            end_node = self.get_node_at_position((end_x, end_y))
            
            if node != start_node and node != end_node:
                obstacle = {
                    'left': node['x'] - node['width'] // 2 - safe_distance,
                    'right': node['x'] + node['width'] // 2 + safe_distance,
                    'top': node['y'] - node['height'] // 2 - safe_distance,
                    'bottom': node['y'] + node['height'] // 2 + safe_distance
                }
                all_obstacles.append(obstacle)
        
        # 找到安全的水平路径高度
        safe_horizontal_y = self.find_safe_horizontal_level(start_x, end_x, start_extend_y, end_extend_y, all_obstacles)
        
        # 构建安全路径
        path = [
            start_x, start_y,              # 起点
            start_x, start_extend_y,       # 垂直向下10px
            start_x, safe_horizontal_y,    # 垂直到安全水平高度
            end_x, safe_horizontal_y,      # 水平移动到终点x坐标
            end_x, end_extend_y,          # 垂直到终点上方10px
            end_x, end_y                   # 垂直到终点
        ]
        
        return path
    
    def find_safe_horizontal_level(self, start_x, end_x, start_extend_y, end_extend_y, obstacles):
        """找到安全的水平路径高度"""
        # 计算需要检查的x范围
        min_x = min(start_x, end_x)
        max_x = max(start_x, end_x)
        
        # 尝试几个可能的水平高度
        candidate_levels = []
        
        # 1. 尝试中间高度
        mid_y = (start_extend_y + end_extend_y) / 2
        candidate_levels.append(mid_y)
        
        # 2. 尝试在所有障碍物上方
        if obstacles:
            max_obstacle_bottom = max(obs['bottom'] for obs in obstacles) + 10
            candidate_levels.append(max_obstacle_bottom)
        
        # 3. 尝试在所有障碍物下方
        if obstacles:
            min_obstacle_top = min(obs['top'] for obs in obstacles) - 10
            candidate_levels.append(min_obstacle_top)
        
        # 检查每个候选高度是否安全
        for level_y in candidate_levels:
            if self.is_horizontal_level_safe(min_x, max_x, level_y, obstacles):
                return level_y
        
        # 如果都不安全，使用更大的偏移
        if obstacles:
            max_bottom = max(obs['bottom'] for obs in obstacles)
            min_top = min(obs['top'] for obs in obstacles)
            
            # 尝试更远的上方和下方
            upper_level = min_top - 30
            lower_level = max_bottom + 30
            
            # 选择距离起点和终点更近的一个
            upper_dist = abs(upper_level - start_extend_y) + abs(upper_level - end_extend_y)
            lower_dist = abs(lower_level - start_extend_y) + abs(lower_level - end_extend_y)
            
            return upper_level if upper_dist < lower_dist else lower_level
        
        # 默认返回中间高度
        return (start_extend_y + end_extend_y) / 2
    
    def is_horizontal_level_safe(self, min_x, max_x, level_y, obstacles):
        """检查指定的水平高度是否与所有障碍物保持安全距离"""
        for obstacle in obstacles:
            # 检查水平线是否与障碍物相交或过近
            if (obstacle['left'] <= max_x and obstacle['right'] >= min_x and
                obstacle['top'] <= level_y <= obstacle['bottom']):
                return False
        return True
    
    def create_vertical_avoiding_path(self, start_x, start_y, end_x, end_y, 
                                    start_extend_y, end_extend_y, blocking_nodes):
        """创建避开节点的垂直路径（纯直线，安全距离）"""
        
        # 如果没有阻挡节点，直接使用简单路径
        if not blocking_nodes:
            return self.create_vertical_path(start_x, start_y, end_x, end_y, start_extend_y, end_extend_y)
        
        # 使用更严格的安全路径创建方法
        return self.create_safe_vertical_path(start_x, start_y, end_x, end_y, start_extend_y, end_extend_y)
    
    def get_blocking_nodes(self, start_pos, end_pos):
        """获取可能阻挡连线路径的节点"""
        start_x, start_y = start_pos
        end_x, end_y = end_pos
        
        blocking_nodes = []
        
        # 计算起点到终点的边界框（扩展一些边距）
        margin = 20
        min_x = min(start_x, end_x) - margin
        max_x = max(start_x, end_x) + margin
        min_y = min(start_y, end_y) - margin
        max_y = max(start_y, end_y) + margin
        
        for node in self.nodes:
            # 获取节点的边界框
            node_left = node['x'] - node['width'] // 2
            node_right = node['x'] + node['width'] // 2
            node_top = node['y'] - node['height'] // 2
            node_bottom = node['y'] + node['height'] // 2
            
            # 检查节点是否在路径区域内
            if (node_right >= min_x and node_left <= max_x and 
                node_bottom >= min_y and node_top <= max_y):
                # 排除起点和终点所在的节点
                start_node = self.get_node_at_position(start_pos)
                end_node = self.get_node_at_position(end_pos)
                if node != start_node and node != end_node:
                    blocking_nodes.append(node)
        
        return blocking_nodes
    
    def get_node_at_position(self, pos):
        """获取指定位置的节点"""
        x, y = pos
        for node in self.nodes:
            # 检查位置是否在节点的连接点附近
            for point in node.get('input_points', []) + node.get('output_points', []):
                coords = self.canvas.coords(point)
                if len(coords) >= 4:
                    point_x = (coords[0] + coords[2]) / 2
                    point_y = (coords[1] + coords[3]) / 2
                    if abs(x - point_x) < 10 and abs(y - point_y) < 10:
                        return node
        return None
    
    def create_simple_path(self, start_pos, end_pos):
        """创建简单的直角路径"""
        start_x, start_y = start_pos
        end_x, end_y = end_pos
        
        # 判断连接方向，选择最佳的转折点
        if abs(end_x - start_x) > abs(end_y - start_y):
            # 水平距离更大，优先水平走向
            mid_x = start_x + (end_x - start_x) * 0.7
            return [start_x, start_y, mid_x, start_y, mid_x, end_y, end_x, end_y]
        else:
            # 垂直距离更大，优先垂直走向
            mid_y = start_y + (end_y - start_y) * 0.7
            return [start_x, start_y, start_x, mid_y, end_x, mid_y, end_x, end_y]
    
    def create_avoiding_path(self, start_pos, end_pos, blocking_nodes):
        """创建避开节点的路径"""
        start_x, start_y = start_pos
        end_x, end_y = end_pos
        
        # 检查起点和终点的距离
        distance = ((end_x - start_x) ** 2 + (end_y - start_y) ** 2) ** 0.5
        
        # 如果距离很近，使用特殊的近距离路径算法
        if distance < 150:  # 150像素内算作近距离
            return self.create_close_distance_path(start_pos, end_pos, blocking_nodes)
        
        # 距离较远时使用原有算法
        path_points = [start_x, start_y]
        
        # 为每个阻挡节点计算绕行路径
        current_x, current_y = start_x, start_y
        target_x, target_y = end_x, end_y
        
        for node in blocking_nodes:
            # 获取节点边界（添加安全边距）
            safety_margin = 15
            node_left = node['x'] - node['width'] // 2 - safety_margin
            node_right = node['x'] + node['width'] // 2 + safety_margin
            node_top = node['y'] - node['height'] // 2 - safety_margin
            node_bottom = node['y'] + node['height'] // 2 + safety_margin
            
            # 判断是否需要绕过这个节点
            if self.path_intersects_node(current_x, current_y, target_x, target_y, node):
                # 需要绕过，选择绕行方向
                bypass_points = self.calculate_bypass_points(
                    current_x, current_y, target_x, target_y, 
                    node_left, node_right, node_top, node_bottom
                )
                
                # 添加绕行点到路径
                for point in bypass_points:
                    path_points.extend(point)
                    current_x, current_y = point
        
        # 添加终点
        path_points.extend([target_x, target_y])
        
        return path_points
    
    def create_close_distance_path(self, start_pos, end_pos, blocking_nodes):
        """为近距离节点创建特殊路径"""
        start_x, start_y = start_pos
        end_x, end_y = end_pos
        
        # 如果没有阻挡节点，使用简单路径
        if not blocking_nodes:
            return self.create_simple_path(start_pos, end_pos)
        
        # 计算所有阻挡节点的边界框联合
        all_nodes_bounds = self.get_combined_node_bounds(blocking_nodes)
        
        if not all_nodes_bounds:
            return [start_x, start_y, end_x, end_y]
        
        left, top, right, bottom = all_nodes_bounds
        
        # 增加更大的安全边距，确保在近距离时也能避开
        safety_margin = 25
        left -= safety_margin
        right += safety_margin
        top -= safety_margin
        bottom += safety_margin
        
        # 根据起点和终点的相对位置选择最佳绕行策略
        return self.calculate_optimal_close_path(start_x, start_y, end_x, end_y, 
                                               left, right, top, bottom)
    
    def get_combined_node_bounds(self, nodes):
        """获取多个节点的组合边界框"""
        if not nodes:
            return None
        
        # 初始化边界
        first_node = nodes[0]
        min_left = first_node['x'] - first_node['width'] // 2
        max_right = first_node['x'] + first_node['width'] // 2
        min_top = first_node['y'] - first_node['height'] // 2
        max_bottom = first_node['y'] + first_node['height'] // 2
        
        # 扩展边界包含所有节点
        for node in nodes[1:]:
            node_left = node['x'] - node['width'] // 2
            node_right = node['x'] + node['width'] // 2
            node_top = node['y'] - node['height'] // 2
            node_bottom = node['y'] + node['height'] // 2
            
            min_left = min(min_left, node_left)
            max_right = max(max_right, node_right)
            min_top = min(min_top, node_top)
            max_bottom = max(max_bottom, node_bottom)
        
        return (min_left, min_top, max_right, max_bottom)
    
    def calculate_optimal_close_path(self, start_x, start_y, end_x, end_y, 
                                   obstacle_left, obstacle_right, obstacle_top, obstacle_bottom):
        """计算近距离的最优路径"""
        
        # 计算四种可能的绕行路径的成本
        paths = []
        
        # 路径1：从左侧绕过
        if start_x < obstacle_left or end_x < obstacle_left:
            left_path = [
                start_x, start_y,
                obstacle_left - 15, start_y,
                obstacle_left - 15, end_y,
                end_x, end_y
            ]
            left_cost = self.calculate_path_cost(left_path)
            paths.append(('left', left_path, left_cost))
        
        # 路径2：从右侧绕过
        if start_x > obstacle_right or end_x > obstacle_right:
            right_path = [
                start_x, start_y,
                obstacle_right + 15, start_y,
                obstacle_right + 15, end_y,
                end_x, end_y
            ]
            right_cost = self.calculate_path_cost(right_path)
            paths.append(('right', right_path, right_cost))
        
        # 路径3：从上方绕过
        if start_y < obstacle_top or end_y < obstacle_top:
            top_path = [
                start_x, start_y,
                start_x, obstacle_top - 15,
                end_x, obstacle_top - 15,
                end_x, end_y
            ]
            top_cost = self.calculate_path_cost(top_path)
            paths.append(('top', top_path, top_cost))
        
        # 路径4：从下方绕过
        if start_y > obstacle_bottom or end_y > obstacle_bottom:
            bottom_path = [
                start_x, start_y,
                start_x, obstacle_bottom + 15,
                end_x, obstacle_bottom + 15,
                end_x, end_y
            ]
            bottom_cost = self.calculate_path_cost(bottom_path)
            paths.append(('bottom', bottom_path, bottom_cost))
        
        # 如果没有合适的绕行路径，使用扩展路径
        if not paths:
            return self.create_extended_path(start_x, start_y, end_x, end_y, 
                                           obstacle_left, obstacle_right, obstacle_top, obstacle_bottom)
        
        # 选择成本最低的路径
        best_path = min(paths, key=lambda x: x[2])
        return best_path[1]
    
    def calculate_path_cost(self, path):
        """计算路径成本（总长度）"""
        if len(path) < 4:
            return float('inf')
        
        total_cost = 0
        for i in range(0, len(path) - 2, 2):
            x1, y1 = path[i], path[i + 1]
            x2, y2 = path[i + 2], path[i + 3]
            total_cost += ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        
        return total_cost
    
    def create_extended_path(self, start_x, start_y, end_x, end_y, 
                           obstacle_left, obstacle_right, obstacle_top, obstacle_bottom):
        """创建扩展绕行路径，适用于极近距离的情况"""
        
        # 计算扩展的绕行区域
        extend_margin = 40
        
        # 选择最优的扩展方向
        center_x = (obstacle_left + obstacle_right) / 2
        center_y = (obstacle_top + obstacle_bottom) / 2
        
        # 判断起点和终点相对于阻挡区域的位置
        start_to_center_x = start_x - center_x
        start_to_center_y = start_y - center_y
        end_to_center_x = end_x - center_x
        end_to_center_y = end_y - center_y
        
        # 选择绕行方向：选择起点和终点都偏向的方向
        if abs(start_to_center_x) > abs(start_to_center_y) and abs(end_to_center_x) > abs(end_to_center_y):
            # 水平方向绕行
            if start_to_center_x < 0 and end_to_center_x < 0:
                # 都在左侧，从左侧绕行
                bypass_x = obstacle_left - extend_margin
                return [start_x, start_y, bypass_x, start_y, bypass_x, end_y, end_x, end_y]
            elif start_to_center_x > 0 and end_to_center_x > 0:
                # 都在右侧，从右侧绕行
                bypass_x = obstacle_right + extend_margin
                return [start_x, start_y, bypass_x, start_y, bypass_x, end_y, end_x, end_y]
            else:
                # 分布在两侧，选择较远的一侧绕行
                if abs(start_to_center_x) > abs(end_to_center_x):
                    bypass_x = obstacle_left - extend_margin if start_to_center_x < 0 else obstacle_right + extend_margin
                else:
                    bypass_x = obstacle_left - extend_margin if end_to_center_x < 0 else obstacle_right + extend_margin
                return [start_x, start_y, bypass_x, start_y, bypass_x, end_y, end_x, end_y]
        else:
            # 垂直方向绕行
            if start_to_center_y < 0 and end_to_center_y < 0:
                # 都在上方，从上方绕行
                bypass_y = obstacle_top - extend_margin
                return [start_x, start_y, start_x, bypass_y, end_x, bypass_y, end_x, end_y]
            elif start_to_center_y > 0 and end_to_center_y > 0:
                # 都在下方，从下方绕行
                bypass_y = obstacle_bottom + extend_margin
                return [start_x, start_y, start_x, bypass_y, end_x, bypass_y, end_x, end_y]
            else:
                # 分布在上下两侧，选择较远的一侧绕行
                if abs(start_to_center_y) > abs(end_to_center_y):
                    bypass_y = obstacle_top - extend_margin if start_to_center_y < 0 else obstacle_bottom + extend_margin
                else:
                    bypass_y = obstacle_top - extend_margin if end_to_center_y < 0 else obstacle_bottom + extend_margin
                return [start_x, start_y, start_x, bypass_y, end_x, bypass_y, end_x, end_y]
    
    def path_intersects_node(self, x1, y1, x2, y2, node):
        """检查直线路径是否与节点相交"""
        # 获取节点边界
        node_left = node['x'] - node['width'] // 2
        node_right = node['x'] + node['width'] // 2
        node_top = node['y'] - node['height'] // 2
        node_bottom = node['y'] + node['height'] // 2
        
        # 使用线段与矩形相交检测
        return self.line_intersects_rect(x1, y1, x2, y2, node_left, node_top, node_right, node_bottom)
    
    def line_intersects_rect(self, x1, y1, x2, y2, rect_left, rect_top, rect_right, rect_bottom):
        """检查线段是否与矩形相交"""
        # 检查线段是否完全在矩形外
        if ((x1 < rect_left and x2 < rect_left) or
            (x1 > rect_right and x2 > rect_right) or
            (y1 < rect_top and y2 < rect_top) or
            (y1 > rect_bottom and y2 > rect_bottom)):
            return False
        
        # 检查线段端点是否在矩形内
        if ((rect_left <= x1 <= rect_right and rect_top <= y1 <= rect_bottom) or
            (rect_left <= x2 <= rect_right and rect_top <= y2 <= rect_bottom)):
            return True
        
        # 检查线段是否与矩形边相交
        return (self.line_intersects_line(x1, y1, x2, y2, rect_left, rect_top, rect_right, rect_top) or  # 上边
                self.line_intersects_line(x1, y1, x2, y2, rect_right, rect_top, rect_right, rect_bottom) or  # 右边
                self.line_intersects_line(x1, y1, x2, y2, rect_right, rect_bottom, rect_left, rect_bottom) or  # 下边
                self.line_intersects_line(x1, y1, x2, y2, rect_left, rect_bottom, rect_left, rect_top))  # 左边
    
    def line_intersects_line(self, x1, y1, x2, y2, x3, y3, x4, y4):
        """检查两条线段是否相交"""
        # 使用向量叉积判断
        def ccw(A, B, C):
            return (C[1] - A[1]) * (B[0] - A[0]) > (B[1] - A[1]) * (C[0] - A[0])
        
        A, B, C, D = (x1, y1), (x2, y2), (x3, y3), (x4, y4)
        return ccw(A, C, D) != ccw(B, C, D) and ccw(A, B, C) != ccw(A, B, D)
    
    def calculate_bypass_points(self, start_x, start_y, end_x, end_y, 
                               node_left, node_right, node_top, node_bottom):
        """计算绕过节点的路径点"""
        # 选择绕行方向：上下还是左右
        if abs(end_x - start_x) > abs(end_y - start_y):
            # 水平距离更大，选择上下绕行
            if start_y < node_top:
                # 从上方绕过
                return [(start_x, node_top - 10), (end_x, node_top - 10)]
            else:
                # 从下方绕过
                return [(start_x, node_bottom + 10), (end_x, node_bottom + 10)]
        else:
            # 垂直距离更大，选择左右绕行
            if start_x < node_left:
                # 从左侧绕过
                return [(node_left - 10, start_y), (node_left - 10, end_y)]
            else:
                # 从右侧绕过
                return [(node_right + 10, start_y), (node_right + 10, end_y)]
    
    def update_node_connections(self, moved_node):
        """更新与指定节点相关的所有连接线"""
        for connection in self.connections:
            need_update = False
            new_start_coords = None
            new_end_coords = None
            
            # 检查是否是起始节点
            if connection['from_node'] == moved_node:
                # 获取输出点的新坐标
                output_point = moved_node['output_points'][connection['from_point']]
                coords = self.canvas.coords(output_point)
                if len(coords) >= 4:
                    new_start_coords = ((coords[0] + coords[2]) / 2, (coords[1] + coords[3]) / 2)
                    need_update = True
            
            # 检查是否是结束节点
            if connection['to_node'] == moved_node:
                # 获取输入点的新坐标
                input_point = moved_node['input_points'][connection['to_point']]
                coords = self.canvas.coords(input_point)
                if len(coords) >= 4:
                    new_end_coords = ((coords[0] + coords[2]) / 2, (coords[1] + coords[3]) / 2)
                    need_update = True
            
            if need_update:
                # 保持原有的起点和终点坐标（如果没有更新的话）
                if new_start_coords is None:
                    # 获取原来的起点坐标
                    from_output = connection['from_node']['output_points'][connection['from_point']]
                    from_coords = self.canvas.coords(from_output)
                    if len(from_coords) >= 4:
                        new_start_coords = ((from_coords[0] + from_coords[2]) / 2, (from_coords[1] + from_coords[3]) / 2)
                
                if new_end_coords is None:
                    # 获取原来的终点坐标
                    to_input = connection['to_node']['input_points'][connection['to_point']]
                    to_coords = self.canvas.coords(to_input)
                    if len(to_coords) >= 4:
                        new_end_coords = ((to_coords[0] + to_coords[2]) / 2, (to_coords[1] + to_coords[3]) / 2)
                
                if new_start_coords and new_end_coords:
                    # 重新计算路径
                    new_path = self.calculate_connection_path(new_start_coords, new_end_coords)
                    
                    # 更新连接线
                    self.canvas.coords(connection['line'], *new_path)
                    connection['path'] = new_path
                    
                    # 确保连接线在最顶层
                    self.ensure_connections_on_top()
    
    def on_canvas_configure(self, event):
        """画板配置变化事件（窗口大小改变、滚动等）"""
        # 延迟重绘网格，避免频繁更新
        if hasattr(self, '_grid_redraw_id'):
            self.window.after_cancel(self._grid_redraw_id)
        self._grid_redraw_id = self.window.after(50, self.draw_grid)
    
    def update_drag_ghost(self, x, y):
        """更新拖拽幽灵节点位置"""
        if not self.dragging_node_type:
            return
        
        # 如果幽灵节点不存在，创建一个
        if not self.drag_ghost:
            self.drag_ghost = create_hidden_toplevel(self.window)
            self.drag_ghost.wm_overrideredirect(True)  # 去掉窗口装饰
            self.drag_ghost.configure(bg='')
            self.drag_ghost.attributes('-alpha', 0.7)  # 设置透明度
            self.drag_ghost.attributes('-topmost', True)  # 置于最前
            
            # 创建标签显示节点类型
            label = tk.Label(self.drag_ghost, text=self.get_node_display_name(self.dragging_node_type),
                           bg=self.get_node_color(self.dragging_node_type),
                           fg='black', font=('Microsoft YaHei', 8, 'bold'),
                           relief='solid', bd=1, padx=5, pady=2)
            label.pack()
            show_window_when_ready(self.drag_ghost, f'+{x+10}+{y+10}')
            return

        # 更新幽灵节点位置
        self.drag_ghost.geometry(f'+{x+10}+{y+10}')
    
    def cleanup_drag(self):
        """清理拖拽状态"""
        if self.drag_ghost:
            self.drag_ghost.destroy()
            self.drag_ghost = None
        
        self.dragging_node_type = None
        self.drag_start_widget = None
    
    def get_node_display_name(self, node_type):
        """获取节点显示名称"""
        names = {
            "start": "开始", "end": "结束", "process": "流程",
            "decision": "决策", "delay": "延迟", "click": "点击",
            "keypress": "按键", "move": "移动", "wait": "等待",
            "check_item": "检查物品", "loop_start": "循环开始", "loop_end": "循环结束",
            "break": "跳出循环", "continue": "继续循环"
        }
        return names.get(node_type, node_type)
    
    def get_node_color(self, node_type):
        """获取节点颜色"""
        colors = {
            "start": "#90EE90", "end": "#FFB6C1", "process": "#87CEEB",
            "decision": "#FFD700", "delay": "#DDA0DD", "click": "#FFA07A",
            "keypress": "#98FB98", "move": "#F0E68C", "wait": "#D3D3D3",
            "check_item": "#FFE4E1", "loop_start": "#FFEFD5", "loop_end": "#FFEFD5",
            "break": "#F5DEB3", "continue": "#F5DEB3"
        }
        return colors.get(node_type, "#CCCCCC")
    
    def on_mouse_wheel(self, event):
        """处理鼠标滚轮缩放事件"""
        # 获取鼠标在画板中的位置
        mouse_x = self.canvas.canvasx(event.x)
        mouse_y = self.canvas.canvasy(event.y)
        
        # 计算缩放因子
        if event.delta > 0 or event.num == 4:  # 向上滚动，放大
            scale_factor = 1.1
        else:  # 向下滚动，缩小
            scale_factor = 0.9
        
        # 计算新的缩放级别
        new_scale = self.scale * scale_factor
        
        # 限制缩放范围
        if new_scale < self.min_scale:
            scale_factor = self.min_scale / self.scale
            new_scale = self.min_scale
        elif new_scale > self.max_scale:
            scale_factor = self.max_scale / self.scale
            new_scale = self.max_scale
        
        # 如果缩放级别没有变化，直接返回
        if abs(new_scale - self.scale) < 0.001:
            return
        
        # 更新缩放级别
        self.scale = new_scale
        
        # 缩放所有画板内容，但排除调整手柄
        # 先收集所有调整手柄的ID
        resize_handle_ids = []
        for node in self.nodes:
            resize_handle_ids.extend(node['resize_handles'])
        
        # 缩放除调整手柄外的所有对象
        all_items = self.canvas.find_all()
        for item in all_items:
            if item not in resize_handle_ids:
                self.canvas.scale(item, mouse_x, mouse_y, scale_factor, scale_factor)
        
        # 更新网格
        self.draw_grid()
        
        # 更新节点信息中的坐标
        self.update_node_positions_after_scale(mouse_x, mouse_y, scale_factor)
        
        # 更新滚动区域
        self.update_scroll_region()
        
        # 更新缩放显示
        self.update_scale_display()
    
    def update_node_positions_after_scale(self, center_x, center_y, scale_factor):
        """缩放后更新节点位置信息"""
        for node in self.nodes:
            # 计算节点相对于缩放中心的位置
            dx = node['x'] - center_x
            dy = node['y'] - center_y
            
            # 应用缩放
            node['x'] = center_x + dx * scale_factor
            node['y'] = center_y + dy * scale_factor
            
            # 如果节点被选中，重新创建调整手柄以适应新的缩放
            if node['selected']:
                self.create_resize_handles(node)
    
    def update_scroll_region(self):
        """更新滚动区域以适应缩放"""
        if not self.canvas:
            return
        
        # 获取所有对象的边界框
        bbox = self.canvas.bbox("all")
        if bbox:
            x1, y1, x2, y2 = bbox
            # 添加一些边距
            margin = 200 * self.scale
            scroll_region = (x1 - margin, y1 - margin, x2 + margin, y2 + margin)
        else:
            # 如果没有对象，使用默认区域
            base_size = 2000
            scaled_size = base_size * self.scale
            scroll_region = (0, 0, scaled_size, scaled_size)
        
        self.canvas.configure(scrollregion=scroll_region)
    
    def update_scale_display(self):
        """更新缩放比例显示"""
        if hasattr(self, 'scale_label'):
            percentage = int(self.scale * 100)
            self.scale_label.config(text=f"{percentage}%")
    
    def reset_scale(self):
        """重置缩放到100%"""
        if abs(self.scale - 1.0) < 0.001:
            return  # 已经是100%了
        
        # 计算画板中心点
        canvas_center_x = self.canvas.canvasx(self.canvas.winfo_width() / 2)
        canvas_center_y = self.canvas.canvasy(self.canvas.winfo_height() / 2)
        
        # 计算需要的缩放因子
        reset_scale_factor = 1.0 / self.scale
        
        # 缩放所有画板内容
        self.canvas.scale("all", canvas_center_x, canvas_center_y, reset_scale_factor, reset_scale_factor)
        
        # 更新缩放级别
        self.scale = 1.0
        
        # 更新网格
        self.draw_grid()
        
        # 更新节点信息中的坐标
        self.update_node_positions_after_scale(canvas_center_x, canvas_center_y, reset_scale_factor)
        
        # 更新滚动区域
        self.update_scroll_region()
        
        # 更新缩放显示
        self.update_scale_display()
    
    # 防重叠功能已移除，允许节点重叠
    
    def create_node(self, x, y, node_type):
        """在指定位置创建节点"""
        # 允许节点重叠，不需要调整位置
        
        # 节点颜色映射
        colors = {
            "start": "#90EE90", "end": "#FFB6C1", "process": "#87CEEB",
            "decision": "#FFD700", "delay": "#DDA0DD", "click": "#FFA07A",
            "keypress": "#98FB98", "move": "#F0E68C", "wait": "#D3D3D3",
            "check_item": "#FFE4E1", "loop_start": "#FFEFD5", "loop_end": "#FFEFD5",
            "break": "#F5DEB3", "continue": "#F5DEB3"
        }
        
        # 节点名称映射
        names = {
            "start": "开始", "end": "结束", "process": "流程",
            "decision": "决策", "delay": "延迟", "click": "点击",
            "keypress": "按键", "move": "移动", "wait": "等待",
            "check_item": "检查物品", "loop_start": "循环开始", "loop_end": "循环结束",
            "break": "跳出循环", "continue": "继续循环"
        }
        
        color = colors.get(node_type, "#CCCCCC")
        name = names.get(node_type, node_type)
        
        # 节点基础尺寸（不考虑缩放，因为canvas.scale会处理）
        base_width = 80
        base_height = 40
        node_width = base_width
        node_height = base_height
        
        # 固定输入输出点数量（输入1个，输出随机1-4个）
        input_count = 1
        output_count = random.randint(1, 4)
        
        # 连接点和线条的基础大小（不考虑缩放）
        point_radius = 4
        line_width = 2
        
        # 创建矩形节点
        rect = self.canvas.create_rectangle(x - node_width//2, y - node_height//2, 
                                          x + node_width//2, y + node_height//2,
                                          fill=color, outline="black", width=line_width)
        
        # 创建节点文本（使用基础字体大小）
        font_size = 9
        text = self.canvas.create_text(x, y, text=name, font=("Microsoft YaHei", font_size, "bold"))
        
        # 创建输入点（在矩形上方）
        input_points = []
        if input_count > 1:
            # 多个输入点平均分布
            spacing = node_width / (input_count + 1)
            for i in range(input_count):
                point_x = x - node_width//2 + spacing * (i + 1)
                point_y = y - node_height//2
                point = self.canvas.create_oval(point_x - point_radius, point_y - point_radius, 
                                              point_x + point_radius, point_y + point_radius,
                                              fill="white", outline="blue", width=line_width)
                input_points.append(point)
        else:
            # 单个输入点居中
            point_x = x
            point_y = y - node_height//2
            point = self.canvas.create_oval(point_x - point_radius, point_y - point_radius, 
                                          point_x + point_radius, point_y + point_radius,
                                          fill="white", outline="blue", width=line_width)
            input_points.append(point)
        
        # 创建输出点（在矩形下方）
        output_points = []
        if output_count > 1:
            # 多个输出点平均分布
            spacing = node_width / (output_count + 1)
            for i in range(output_count):
                point_x = x - node_width//2 + spacing * (i + 1)
                point_y = y + node_height//2
                point = self.canvas.create_oval(point_x - point_radius, point_y - point_radius, 
                                              point_x + point_radius, point_y + point_radius,
                                              fill="white", outline="red", width=line_width)
                output_points.append(point)
        else:
            # 单个输出点居中
            point_x = x
            point_y = y + node_height//2
            point = self.canvas.create_oval(point_x - point_radius, point_y - point_radius, 
                                          point_x + point_radius, point_y + point_radius,
                                          fill="white", outline="red", width=line_width)
            output_points.append(point)
        
        # 所有图形元素
        items = [rect, text] + input_points + output_points
        
        # 存储节点信息
        node = {
            'id': len(self.nodes),
            'type': node_type,
            'name': name,
            'x': x,
            'y': y,
            'width': node_width,
            'height': node_height,
            'min_width': 60,  # 最小宽度
            'min_height': 30,  # 最小高度
            'max_width': 9999,  # 最大宽度（实际不限制）
            'max_height': 9999,  # 最大高度（实际不限制）
            'input_count': input_count,
            'output_count': output_count,
            'items': items,
            'rect': rect,
            'text': text,
            'input_points': input_points,
            'output_points': output_points,
            'selected': False,  # 是否被选中
            'resize_handles': []  # 调整手柄
        }
        self.nodes.append(node)
        
        # 如果当前有缩放，对新创建的节点应用缩放
        if abs(self.scale - 1.0) > 0.001:
            for item in items:
                self.canvas.scale(item, x, y, self.scale, self.scale)
        
        # 确保新节点的内部图层顺序正确，但不影响节点间的相对顺序
        self.ensure_node_internal_order(node)
        
        # 更新滚动区域
        self.update_scroll_region()
    
    def manage_canvas_layers(self):
        """管理画布图层顺序：网格 -> 节点组件 -> 连接线（最高层）"""
        try:
            # 1. 确保网格在最底层
            if self.canvas.find_withtag("grid_line"):
                self.canvas.tag_lower("grid_line")
            
            # 2. 节点组件在中间层
            # 按照正确的顺序：矩形 -> 文本 -> 连接点
            for node in self.nodes:
                # 先提升矩形（相对于网格）
                if node.get('rect'):
                    self.canvas.tag_raise(node['rect'], "grid_line")
                
                # 再提升文本，确保在矩形之上
                if node.get('text'):
                    self.canvas.tag_raise(node['text'], node['rect'])
                
                # 最后提升连接点，确保在文本之上
                for point in node.get('input_points', []) + node.get('output_points', []):
                    if node.get('text'):
                        self.canvas.tag_raise(point, node['text'])
                    elif node.get('rect'):
                        self.canvas.tag_raise(point, node['rect'])
            
            # 3. 连接线和操作绘制在最顶层
            # 找到最顶层的节点元素作为参考
            top_node_element = "grid_line"
            if self.nodes:
                # 找到所有节点元素中最顶层的
                for node in self.nodes:
                    for point in node.get('input_points', []) + node.get('output_points', []):
                        top_node_element = point
                    if node.get('text') and not (node.get('input_points') or node.get('output_points')):
                        top_node_element = node['text']
                    elif node.get('rect') and not node.get('text') and not (node.get('input_points') or node.get('output_points')):
                        top_node_element = node['rect']
            
            # 将连接线提升到所有节点之上
            if self.canvas.find_withtag("connection"):
                self.canvas.tag_raise("connection", top_node_element)
            
            # 临时连接线在永久连接线之上
            if self.canvas.find_withtag("temp_connection"):
                if self.canvas.find_withtag("connection"):
                    self.canvas.tag_raise("temp_connection", "connection")
                else:
                    self.canvas.tag_raise("temp_connection", top_node_element)
            
            # 调整手柄也在最顶层（操作绘制的一部分）
            temp_connection_exists = bool(self.canvas.find_withtag("temp_connection"))
            connection_exists = bool(self.canvas.find_withtag("connection"))
            
            for node in self.nodes:
                for handle in node.get('resize_handles', []):
                    if temp_connection_exists:
                        self.canvas.tag_raise(handle, "temp_connection")
                    elif connection_exists:
                        self.canvas.tag_raise(handle, "connection")
                    else:
                        self.canvas.tag_raise(handle, top_node_element)
            
        except Exception as e:
            print(f"[图层管理] 发生错误: {e}")
            # 如果图层管理失败，至少确保网格在底层
            if self.canvas.find_withtag("grid_line"):
                self.canvas.tag_lower("grid_line")
    
    def clear_canvas(self):
        """清空画板"""
        if messagebox.askyesno("确认", "确定要清空画板吗？"):
            self.canvas.delete("all")
            self.nodes.clear()
            self.connections.clear()
            
            # 结束当前连接操作
            self.end_connection()
            
            # 清理调整大小状态
            self.resizing = None
            self.resize_handle = None
            self.resize_handles.clear()
            
            # 重置缩放
            self.scale = 1.0
            self.update_scale_display()
            
            self.draw_grid()
    
    def save_process(self):
        """保存流程"""
        messagebox.showinfo("提示", "保存功能待实现")
    
    def load_process(self):
        """加载流程"""
        messagebox.showinfo("提示", "加载功能待实现")
    
    def export_image(self):
        """导出图片"""
        messagebox.showinfo("提示", "导出功能待实现")
    
    def close_window(self):
        """关闭窗口"""
        # 清理拖拽状态
        self.cleanup_drag()
        
        # 清理连接状态
        self.end_connection()
        
        if self.window:
            self.window.destroy()
            self.window = None
    
    def create_resize_handles(self, node):
        """为节点创建调整手柄"""
        if node['resize_handles']:
            # 如果已有手柄，先删除
            for handle in node['resize_handles']:
                self.canvas.delete(handle)
            node['resize_handles'].clear()
        
        # 从Canvas中获取节点矩形的实际坐标
        rect_coords = self.canvas.coords(node['rect'])
        if len(rect_coords) >= 4:
            left, top, right, bottom = rect_coords
            center_x = (left + right) / 2
            center_y = (top + bottom) / 2
        else:
            # 如果无法获取坐标，使用存储的值
            center_x, center_y = node['x'], node['y']
            width, height = node['width'], node['height']
            left = center_x - width//2
            right = center_x + width//2
            top = center_y - height//2
            bottom = center_y + height//2
        
        # 调整手柄保持固定大小，不受缩放影响
        base_handle_size = 8  # 稍微增大一点，便于操作
        handle_size = base_handle_size  # 固定大小
        
        # 创建8个调整手柄：四个角 + 四个边中点
        handle_positions = [
            # 四个角
            (left, top, 'nw'),           # 左上
            (right, top, 'ne'),          # 右上
            (left, bottom, 'sw'),        # 左下
            (right, bottom, 'se'),       # 右下
            # 四个边中点
            (center_x, top, 'n'),        # 上中
            (right, center_y, 'e'),      # 右中
            (center_x, bottom, 's'),     # 下中
            (left, center_y, 'w')        # 左中
        ]
        
        # 调整手柄边框宽度保持固定
        handle_border_width = 2  # 固定边框宽度
        
        for i, (hx, hy, direction) in enumerate(handle_positions):
            handle = self.canvas.create_rectangle(
                hx - handle_size//2, hy - handle_size//2,
                hx + handle_size//2, hy + handle_size//2,
                fill='white', outline='blue', width=handle_border_width,
                tags=f'resize_handle_{direction}'
            )
            node['resize_handles'].append(handle)
            
            # 创建事件处理函数，避免闭包问题
            def make_resize_handler(node_ref, dir_ref):
                def start_handler(event):
                    result = self.start_resize(event, node_ref, dir_ref)
                    # 设置焦点到canvas，确保能接收到后续的拖拽事件
                    self.canvas.focus_set()
                    return result
                def motion_handler(event):
                    return self.do_resize(event, node_ref, dir_ref)
                def release_handler(event):
                    return self.end_resize(event, node_ref)
                return start_handler, motion_handler, release_handler
            
            start_handler, motion_handler, release_handler = make_resize_handler(node, direction)
            
            # 绑定事件
            self.canvas.tag_bind(handle, '<Button-1>', start_handler)
            self.canvas.tag_bind(handle, '<B1-Motion>', motion_handler)
            self.canvas.tag_bind(handle, '<ButtonRelease-1>', release_handler)
            
            # 设置鼠标光标
            cursor_map = {
                'nw': 'top_left_corner', 'ne': 'top_right_corner',
                'sw': 'bottom_left_corner', 'se': 'bottom_right_corner',
                'n': 'top_side', 's': 'bottom_side',
                'e': 'right_side', 'w': 'left_side'
            }
            cursor = cursor_map.get(direction, 'sizing')
            self.canvas.tag_bind(handle, '<Enter>', 
                               lambda e, c=cursor: self.canvas.config(cursor=c))
            self.canvas.tag_bind(handle, '<Leave>', 
                               lambda e: self.canvas.config(cursor=''))
    
    def hide_resize_handles(self, node):
        """隐藏节点的调整手柄"""
        for handle in node['resize_handles']:
            self.canvas.delete(handle)
        node['resize_handles'].clear()
    
    def select_node(self, node):
        """选中节点，显示调整手柄"""
        # 先取消所有节点的选中状态
        for n in self.nodes:
            if n['selected']:
                n['selected'] = False
                self.hide_resize_handles(n)
        
        # 选中当前节点
        node['selected'] = True
        self.create_resize_handles(node)
    
    def start_resize(self, event, node, direction):
        """开始调整节点大小"""
# print(f"[调试] 开始调整大小: 节点={node['name']}, 方向={direction}")
        self.resizing = node
        self.resize_handle = direction
        self.resize_start_x = self.canvas.canvasx(event.x)
        self.resize_start_y = self.canvas.canvasy(event.y)
        # 从Canvas中获取节点矩形的实际显示尺寸
        rect_coords = self.canvas.coords(node['rect'])
        if len(rect_coords) >= 4:
            left, top, right, bottom = rect_coords
            self.resize_start_width = right - left
            self.resize_start_height = bottom - top
        else:
            # 如果无法获取坐标，使用存储的值
            self.resize_start_width = node['width']
            self.resize_start_height = node['height']
        
        # 改变鼠标光标
        cursor_map = {
            'nw': 'top_left_corner', 'ne': 'top_right_corner',
            'sw': 'bottom_left_corner', 'se': 'bottom_right_corner',
            'n': 'top_side', 's': 'bottom_side',
            'e': 'right_side', 'w': 'left_side'
        }
        self.canvas.config(cursor=cursor_map.get(direction, 'sizing'))
        
        # 阻止事件传播，避免触发节点拖拽
        return "break"
    
    def do_resize(self, event, node, direction):
        """执行节点大小调整"""
        if not self.resizing or self.resizing != node:
            return
        
# print(f"[调试] 正在调整大小: 方向={direction}")
        current_x = self.canvas.canvasx(event.x)
        current_y = self.canvas.canvasy(event.y)
        
        # 计算鼠标移动距离
        dx = current_x - self.resize_start_x
        dy = current_y - self.resize_start_y
        
        # 计算新的宽度和高度
        new_width = self.resize_start_width
        new_height = self.resize_start_height
        new_x = node['x']
        new_y = node['y']
        
        # 获取当前矩形的实际坐标
        rect_coords = self.canvas.coords(node['rect'])
        if len(rect_coords) >= 4:
            left, top, right, bottom = rect_coords
            center_x = (left + right) / 2
            center_y = (top + bottom) / 2
            
            # 根据拖拽方向计算新的边界
            new_left, new_top, new_right, new_bottom = left, top, right, bottom
            
            if 'e' in direction:  # 右边
                new_right = left + self.resize_start_width + dx
            elif 'w' in direction:  # 左边
                new_left = right - self.resize_start_width - dx
            
            if 's' in direction:  # 下边
                new_bottom = top + self.resize_start_height + dy
            elif 'n' in direction:  # 上边
                new_top = bottom - self.resize_start_height - dy
            
            # 应用最小尺寸限制（基于显示尺寸）
            min_display_width = node['min_width'] * self.scale
            min_display_height = node['min_height'] * self.scale
            
            if new_right - new_left < min_display_width:
                if 'e' in direction:
                    new_right = new_left + min_display_width
                elif 'w' in direction:
                    new_left = new_right - min_display_width
            
            if new_bottom - new_top < min_display_height:
                if 's' in direction:
                    new_bottom = new_top + min_display_height
                elif 'n' in direction:
                    new_top = new_bottom - min_display_height
            
            # 直接更新Canvas中的矩形坐标
            self.canvas.coords(node['rect'], new_left, new_top, new_right, new_bottom)
            
            # 更新文本位置到新的中心
            new_center_x = (new_left + new_right) / 2
            new_center_y = (new_top + new_bottom) / 2
            self.canvas.coords(node['text'], new_center_x, new_center_y)
            
            # 更新连接点位置
            self.update_connection_points_position(node, new_left, new_top, new_right, new_bottom)
            
            # 更新调整手柄位置
            self.update_resize_handles_position(node, new_left, new_top, new_right, new_bottom)
            
            # 更新存储的逻辑尺寸（用于后续操作）
            node['width'] = (new_right - new_left) / self.scale
            node['height'] = (new_bottom - new_top) / self.scale
            node['x'] = new_center_x / self.scale if self.scale != 0 else new_center_x
            node['y'] = new_center_y / self.scale if self.scale != 0 else new_center_y
        
        return "break"
    
    def end_resize(self, event, node):
        """结束调整节点大小"""
# print(f"[调试] 结束调整大小: 节点={node['name']}")
        self.resizing = None
        self.resize_handle = None
        # 重置鼠标光标
        self.canvas.config(cursor='')
        return "break"
    
    def update_node_size(self, node, new_x, new_y, new_width, new_height):
        """更新节点的大小和位置"""
        # 更新节点数据
        node['x'] = new_x
        node['y'] = new_y
        node['width'] = new_width
        node['height'] = new_height
        
        # 更新矩形
        self.canvas.coords(node['rect'], 
                          new_x - new_width//2, new_y - new_height//2,
                          new_x + new_width//2, new_y + new_height//2)
        
        # 更新文本位置
        self.canvas.coords(node['text'], new_x, new_y)
        
        # 更新输入点位置
        input_count = len(node['input_points'])
        if input_count > 1:
            spacing = new_width / (input_count + 1)
            for i, point in enumerate(node['input_points']):
                point_x = new_x - new_width//2 + spacing * (i + 1)
                point_y = new_y - new_height//2
                point_radius = 4
                self.canvas.coords(point, 
                                 point_x - point_radius, point_y - point_radius,
                                 point_x + point_radius, point_y + point_radius)
        else:
            point_x = new_x
            point_y = new_y - new_height//2
            point_radius = 4
            self.canvas.coords(node['input_points'][0], 
                             point_x - point_radius, point_y - point_radius,
                             point_x + point_radius, point_y + point_radius)
        
        # 更新输出点位置
        output_count = len(node['output_points'])
        if output_count > 1:
            spacing = new_width / (output_count + 1)
            for i, point in enumerate(node['output_points']):
                point_x = new_x - new_width//2 + spacing * (i + 1)
                point_y = new_y + new_height//2
                point_radius = 4
                self.canvas.coords(point, 
                                 point_x - point_radius, point_y - point_radius,
                                 point_x + point_radius, point_y + point_radius)
        else:
            point_x = new_x
            point_y = new_y + new_height//2
            point_radius = 4
            self.canvas.coords(node['output_points'][0], 
                             point_x - point_radius, point_y - point_radius,
                             point_x + point_radius, point_y + point_radius)
        
        # 更新调整手柄位置
        if node['selected']:
            self.create_resize_handles(node)
        
        # 更新相关连接线
        self.update_node_connections(node)
    
    def handle_resize_handle_click(self, clicked_item, event):
        """处理调整手柄的点击"""
        # 检查是否点击了调整手柄
        for node in self.nodes:
            if clicked_item in node['resize_handles']:
                # 找到对应的方向
                handle_index = node['resize_handles'].index(clicked_item)
                directions = ['nw', 'ne', 'sw', 'se', 'n', 'e', 's', 'w']
                if handle_index < len(directions):
                    direction = directions[handle_index]
                    self.start_resize(event, node, direction)
                    return True
        return False
    
    def on_canvas_right_click(self, event):
        """画板右键点击事件"""
        # 检查是否需要抑制菜单显示
        if hasattr(self, 'suppress_canvas_menu') and self.suppress_canvas_menu:
            return
        
        # 转换坐标到画板坐标系
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        
        # 首先尝试通过canvas的find_closest找到实际被点击的元素
        clicked_item = self.canvas.find_closest(x, y)[0]
        
        # 检查是否点击了连接线
        for connection in self.connections:
            if clicked_item == connection['line'] or (connection.get('click_area') and clicked_item == connection['click_area']):
                # 这是连接线的右键点击，已经由连接线的事件处理器处理了
                return
        
        clicked_node = None
        
        # 查找这个元素属于哪个节点
        for node in self.nodes:
            if clicked_item in node['items']:
                clicked_node = node
                break
        
        # 如果没有直接找到节点，或者用户想要循环选择重叠节点
        if not clicked_node:
            # 查找点击位置的所有重叠节点
            overlapping_nodes = self.find_overlapping_nodes(x, y)
            
            if overlapping_nodes:
                # 如果有重叠节点，选择第一个
                clicked_node = overlapping_nodes[0]
        
        if clicked_node:
            # 选中节点并显示调整手柄
            self.select_node(clicked_node)
            # 显示节点右键菜单，并传递重叠信息
            overlapping_nodes = self.find_overlapping_nodes(x, y)
            self.show_node_context_menu(event, clicked_node, overlapping_nodes)
        else:
            # 点击空白区域，取消所有选中
            for node in self.nodes:
                if node['selected']:
                    node['selected'] = False
                    self.hide_resize_handles(node)
            # 显示画布右键菜单
            self.show_canvas_context_menu(event)
    
    def find_overlapping_nodes(self, x, y):
        """查找指定位置的所有重叠节点"""
        overlapping_nodes = []
        
        for node in self.nodes:
            # 检查点击位置是否在节点范围内
            node_left = node['x'] - node['width'] // 2
            node_right = node['x'] + node['width'] // 2
            node_top = node['y'] - node['height'] // 2
            node_bottom = node['y'] + node['height'] // 2
            
            if node_left <= x <= node_right and node_top <= y <= node_bottom:
                overlapping_nodes.append(node)
        
        # 按照图层顺序排序（从上到下）
        # 使用canvas的图层顺序来排序
        overlapping_nodes.sort(key=lambda n: self.get_node_layer_order(n), reverse=True)
        
        return overlapping_nodes
    
    def get_node_layer_order(self, node):
        """获取节点的图层顺序（数值越大越在上层）"""
        # 使用节点矩形的图层位置作为排序依据
        try:
            # 获取所有canvas对象
            all_items = self.canvas.find_all()
            # 返回节点矩形在所有对象中的位置索引
            return all_items.index(node['rect'])
        except (ValueError, KeyError):
            return 0
    
    def get_next_overlapping_node(self, overlapping_nodes):
        """从重叠节点中获取下一个要选择的节点"""
        if not hasattr(self, '_last_selected_overlapping_node'):
            self._last_selected_overlapping_node = None
        
        # 如果上次选择的节点还在重叠列表中，选择下一个
        if self._last_selected_overlapping_node in overlapping_nodes:
            current_index = overlapping_nodes.index(self._last_selected_overlapping_node)
            next_index = (current_index + 1) % len(overlapping_nodes)
            selected_node = overlapping_nodes[next_index]
        else:
            # 否则选择第一个（最上层的）
            selected_node = overlapping_nodes[0]
        
        # 记录这次选择的节点
        self._last_selected_overlapping_node = selected_node
        
        print(f"[图层选择] 在 {len(overlapping_nodes)} 个重叠节点中选择: {selected_node['name']}")
        
        return selected_node
    
    def show_node_context_menu(self, event, node, overlapping_nodes=None):
        """显示节点右键菜单"""
        # 创建右键菜单
        context_menu = tk.Menu(self.window, tearoff=0)
        
        # 如果有多个重叠节点，添加选择其他节点的选项
        if overlapping_nodes and len(overlapping_nodes) > 1:
            select_menu = tk.Menu(context_menu, tearoff=0)
            for i, overlap_node in enumerate(overlapping_nodes):
                label = f"{overlap_node['name']} (ID: {overlap_node['id']})"
                if overlap_node == node:
                    label += " ✓"  # 标记当前选中的节点
                select_menu.add_command(
                    label=label, 
                    command=lambda n=overlap_node: self.select_overlapping_node(n, event)
                )
            context_menu.add_cascade(label=f"选择节点 ({len(overlapping_nodes)}个重叠)", menu=select_menu)
            context_menu.add_separator()
        
        # 添加常规菜单项
        context_menu.add_command(label="置顶图层", command=lambda: self.bring_node_to_front(node))
        context_menu.add_command(label="置底图层", command=lambda: self.send_node_to_back(node))
        context_menu.add_separator()
        context_menu.add_command(label="复制节点", command=lambda: self.copy_node(node))
        context_menu.add_command(label="删除节点", command=lambda: self.delete_node(node))
        context_menu.add_separator()
        context_menu.add_command(label="节点属性", command=lambda: self.show_node_properties(node))
        
        # 显示菜单
        try:
            context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            context_menu.grab_release()
    
    def select_overlapping_node(self, node, event):
        """选择重叠节点中的指定节点"""
        # 取消所有节点的选中状态
        for n in self.nodes:
            if n['selected']:
                n['selected'] = False
                self.hide_resize_handles(n)
        
        # 选中指定节点
        self.select_node(node)
        print(f"[图层选择] 已选择重叠节点: {node['name']} (ID: {node['id']})")
    
    def show_canvas_context_menu(self, event):
        """显示画布右键菜单"""
        # 检查是否需要抑制菜单显示
        if hasattr(self, 'suppress_canvas_menu') and self.suppress_canvas_menu:
            return
        
        # 创建右键菜单
        context_menu = tk.Menu(self.window, tearoff=0)
        
        # 添加菜单项
        context_menu.add_command(label="粘贴节点", command=lambda: self.paste_node(event))
        context_menu.add_separator()
        context_menu.add_command(label="清空画板", command=self.clear_canvas)
        context_menu.add_command(label="重置缩放", command=self.reset_scale)
        
        # 显示菜单
        try:
            context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            context_menu.grab_release()
    
    def bring_node_to_front(self, node):
        """将节点置顶"""
        # 将节点的所有图形元素移到最顶层
        # 按照正确的顺序：矩形 -> 文本 -> 连接点
        
        # 1. 先提升矩形
        if node.get('rect'):
            self.canvas.tag_raise(node['rect'])
        
        # 2. 再提升文本，确保在矩形之上
        if node.get('text'):
            self.canvas.tag_raise(node['text'])
        
        # 3. 最后提升连接点，确保在文本之上
        for point in node.get('input_points', []) + node.get('output_points', []):
            self.canvas.tag_raise(point)
        
        # 4. 确保连接线仍在最顶层（如果有的话）
        for connection in self.connections:
            self.canvas.tag_raise(connection['line'])
        
        # 5. 确保临时连接线在最顶层
        if hasattr(self, 'temp_connection_line') and self.temp_connection_line:
            self.canvas.tag_raise(self.temp_connection_line)
        
        print(f"[图层管理] 节点 {node['name']} 已置顶")
    
    def ensure_node_internal_order(self, node):
        """确保单个节点内部元素的正确图层顺序"""
        # 确保节点内部的图层顺序：矩形 -> 文本 -> 连接点
        if node.get('rect') and node.get('text'):
            self.canvas.tag_raise(node['text'], node['rect'])
        
        # 确保连接点在文本之上
        for point in node.get('input_points', []) + node.get('output_points', []):
            if node.get('text'):
                self.canvas.tag_raise(point, node['text'])
            elif node.get('rect'):
                self.canvas.tag_raise(point, node['rect'])
    
    def ensure_connections_on_top(self):
        """确保连接线在最顶层，但不影响节点间的相对顺序"""
        # 将所有连接线移到最顶层
        for connection in self.connections:
            if 'line' in connection:
                self.canvas.tag_raise(connection['line'])
        
        # 确保临时连接线也在最顶层
        if hasattr(self, 'temp_connection_line') and self.temp_connection_line:
            self.canvas.tag_raise(self.temp_connection_line)
    
    def send_node_to_back(self, node):
        """将节点置底"""
        # 先将矩形背景移到最底层（但在网格之上）
        self.canvas.tag_lower(node['rect'])
        
        # 然后将连接点移到适当位置
        for point in node['input_points'] + node['output_points']:
            self.canvas.tag_lower(point)
        
        # 确保文本在矩形之上
        self.canvas.tag_raise(node['text'], node['rect'])
        
        # 确保网格仍在最底层
        self.canvas.tag_lower("grid_line")
        
        print(f"[图层管理] 节点 {node['name']} 已置底")
    
    def copy_node(self, node):
        """复制节点"""
        # 存储复制的节点信息
        self.copied_node = {
            'type': node['type'],
            'name': node['name'],
            'width': node.get('width', 100),
            'height': node.get('height', 60)
        }
        print(f"[节点操作] 已复制节点: {node['name']}")
    
    def paste_node(self, event):
        """粘贴节点"""
        if hasattr(self, 'copied_node') and self.copied_node:
            # 转换坐标到画板坐标系
            x = self.canvas.canvasx(event.x)
            y = self.canvas.canvasy(event.y)
            
            # 对齐到网格
            x, y = self.snap_to_grid(x, y)
            
            # 创建新节点
            self.create_node(x, y, self.copied_node['type'])
            print(f"[节点操作] 已粘贴节点: {self.copied_node['name']}")
        else:
            print("[节点操作] 没有可粘贴的节点")
    
    def delete_node(self, node):
        """删除节点"""
        # 删除与该节点相关的所有连接
        connections_to_remove = []
        for connection in self.connections:
            if connection['from_node'] == node or connection['to_node'] == node:
                connections_to_remove.append(connection)
        
        for connection in connections_to_remove:
            self.canvas.delete(connection['line'])
            self.connections.remove(connection)
        
        # 删除节点的所有图形元素
        for item in node['items']:
            self.canvas.delete(item)
        
        # 删除调整手柄
        for handle in node['resize_handles']:
            self.canvas.delete(handle)
        
        # 从节点列表中移除
        self.nodes.remove(node)
        
        print(f"[节点操作] 已删除节点: {node['name']}")
    
    def show_node_properties(self, node):
        """显示节点属性对话框"""
        from tkinter import simpledialog
        
        # 简单的属性编辑对话框
        new_name = simpledialog.askstring("节点属性", f"节点名称:", initialvalue=node['name'])
        if new_name:
            node['name'] = new_name
            # 更新节点显示的文本
            for item in node['items']:
                if self.canvas.type(item) == 'text':
                    self.canvas.itemconfig(item, text=new_name)
            print(f"[节点操作] 节点名称已更新为: {new_name}")
    
    def bind_connection_events(self, connection):
        """为连接线绑定事件"""
        line_id = connection['line']
        click_area_id = connection.get('click_area')
        
        # 为连接线绑定事件
        self.canvas.tag_bind(line_id, "<Button-1>", lambda e: self.on_connection_click(e, connection))
        self.canvas.tag_bind(line_id, "<Double-Button-1>", lambda e: self.on_connection_double_click(e, connection))
        self.canvas.tag_bind(line_id, "<Button-3>", lambda e: self.on_connection_right_click(e, connection))
        
        # 为点击区域也绑定相同的事件，提高选中成功率
        if click_area_id:
            self.canvas.tag_bind(click_area_id, "<Button-1>", lambda e: self.on_connection_click(e, connection))
            self.canvas.tag_bind(click_area_id, "<Double-Button-1>", lambda e: self.on_connection_double_click(e, connection))
            self.canvas.tag_bind(click_area_id, "<Button-3>", lambda e: self.on_connection_right_click(e, connection))
    
    def on_connection_click(self, event, connection):
        """连接线点击事件"""
        # 通过连接线ID找到正确的连接对象
        target_connection = None
        for conn in self.connections:
            if conn['id'] == connection['id']:
                target_connection = conn
                break
        
        if not target_connection:
            return
        
        # 取消所有节点的选中状态
        for node in self.nodes:
            if node.get('selected', False):
                node['selected'] = False
                self.hide_resize_handles(node)
        
        # 取消其他连接线的选中状态
        for conn in self.connections:
            if conn != target_connection and conn.get('selected', False):
                conn['selected'] = False
                self.canvas.itemconfig(conn['line'], fill="black", width=2)
        
        # 隐藏之前的提示
        self.hide_connection_hint()
        
        # 选中当前连接线
        target_connection['selected'] = True
        self.canvas.itemconfig(target_connection['line'], fill="red", width=4)
        
        # 添加选中提示
        self.show_connection_selection_hint(target_connection)
        
        print(f"[连接线] 已选中连接线: {target_connection['from_node']['name']} -> {target_connection['to_node']['name']}")
    
    def on_connection_double_click(self, event, connection):
        """连接线双击事件"""
        print(f"[连接线] 双击了连接线: {connection['from_node']['name']} -> {connection['to_node']['name']} (ID: {connection['id']})")
    
    def on_connection_right_click(self, event, connection):
        """连接线右键点击事件"""
        # 先选中连接线
        self.on_connection_click(event, connection)
        
        # 显示连接线右键菜单
        self.show_connection_context_menu(event, connection)
        
        # 阻止事件传播到画布
        return "break"
    
    def show_connection_context_menu(self, event, connection):
        """显示连接线右键菜单"""
        # 创建右键菜单
        context_menu = tk.Menu(self.window, tearoff=0)
        
        # 添加菜单项
        context_menu.add_command(label="删除连接线", command=lambda: self.delete_connection_from_menu(connection))
        context_menu.add_separator()
        context_menu.add_command(label="连接线属性", command=lambda: self.show_connection_properties(connection))
        
        # 显示菜单
        try:
            context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            context_menu.grab_release()
    
    def delete_connection(self, connection):
        """删除连接线"""
        # 从画布中删除连接线
        self.canvas.delete(connection['line'])
        
        # 从连接列表中移除
        if connection in self.connections:
            self.connections.remove(connection)
        
        print(f"[连接线] 已删除连接线: {connection['from_node']['name']} -> {connection['to_node']['name']}")
    
    def delete_connection_from_menu(self, connection):
        """从右键菜单删除连接线"""
        # 删除连接线
        self.delete_connection(connection)
        
        # 立即设置标志并强制刷新，阻止后续菜单
        self.suppress_canvas_menu = True
        
        # 强制处理所有待处理的事件
        self.window.update_idletasks()
        
        # 延迟重置标志
        self.window.after(200, self.reset_menu_suppression)
    
    def reset_menu_suppression(self):
        """重置菜单抑制标志"""
        if hasattr(self, 'suppress_canvas_menu'):
            self.suppress_canvas_menu = False
    
    def show_connection_selection_hint(self, connection):
        """显示连接线选中提示"""
        # 清除之前的提示
        if hasattr(self, 'connection_hint_text'):
            self.canvas.delete(self.connection_hint_text)
        
        # 获取连接线的中点位置
        path = connection.get('path', [])
        if len(path) >= 4:
            # 计算连接线中点
            mid_index = len(path) // 2
            if mid_index % 2 == 1:
                mid_index -= 1
            
            hint_x = path[mid_index]
            hint_y = path[mid_index + 1]
            
            # 创建提示文本
            hint_text = f"已选中: {connection['from_node']['name']} → {connection['to_node']['name']}\n按Del键删除"
            
            # 创建背景矩形
            temp_text = self.canvas.create_text(hint_x, hint_y - 20, text=hint_text, 
                                              font=("Microsoft YaHei", 9), anchor="center")
            bbox = self.canvas.bbox(temp_text)
            self.canvas.delete(temp_text)
            
            if bbox:
                # 创建背景
                bg_rect = self.canvas.create_rectangle(
                    bbox[0] - 5, bbox[1] - 3, bbox[2] + 5, bbox[3] + 3,
                    fill="yellow", outline="orange", width=1
                )
                
                # 创建文本
                self.connection_hint_text = self.canvas.create_text(
                    hint_x, hint_y - 20, text=hint_text,
                    font=("Microsoft YaHei", 9), anchor="center"
                )
                
                # 将背景和文本组合
                self.connection_hint_bg = bg_rect
                
                # 3秒后自动隐藏提示
                self.window.after(3000, self.hide_connection_hint)
    
    def hide_connection_hint(self):
        """隐藏连接线选中提示"""
        if hasattr(self, 'connection_hint_text'):
            self.canvas.delete(self.connection_hint_text)
            delattr(self, 'connection_hint_text')
        
        if hasattr(self, 'connection_hint_bg'):
            self.canvas.delete(self.connection_hint_bg)
            delattr(self, 'connection_hint_bg')
    
    def show_connection_properties(self, connection):
        """显示连接线属性"""
        from tkinter import messagebox
        
        info = f"连接线信息:\n"
        info += f"起始节点: {connection['from_node']['name']}\n"
        info += f"目标节点: {connection['to_node']['name']}\n"
        info += f"连接ID: {connection['id']}"
        
        messagebox.showinfo("连接线属性", info)
    
    def on_delete_key(self, event):
        """处理删除键事件"""
        # 查找当前选中的节点
        selected_nodes = [node for node in self.nodes if node.get('selected', False)]
        
        # 查找当前选中的连接线
        selected_connections = [conn for conn in self.connections if conn.get('selected', False)]
        

        
        deleted_count = 0
        
        if selected_nodes:
            # 删除所有选中的节点
            for node in selected_nodes:
                self.delete_node(node)
                deleted_count += 1
            print(f"[快捷键] 已删除 {len(selected_nodes)} 个选中的节点")
        
        if selected_connections:
            # 删除所有选中的连接线
            for connection in selected_connections:
                self.delete_connection(connection)
                deleted_count += 1
            print(f"[快捷键] 已删除 {len(selected_connections)} 个选中的连接线")
        
        if deleted_count == 0:
            print("[快捷键] 没有选中的节点或连接线可删除")
    
    def on_canvas_click_with_focus(self, event):
        """画布点击时确保获得焦点"""
        self.canvas.focus_set()
    
    def delete_connection(self, connection):
        """删除连接线"""
        # 删除画布上的连接线
        if 'line' in connection:
            self.canvas.delete(connection['line'])
        
        # 删除点击区域
        if 'click_area' in connection:
            self.canvas.delete(connection['click_area'])
        
        # 隐藏连接线提示
        if connection.get('selected', False):
            self.hide_connection_hint()
        
        # 从连接列表中移除
        if connection in self.connections:
            self.connections.remove(connection)
        
        print(f"[连接线] 已删除连接线: {connection['from_node']['name']} -> {connection['to_node']['name']}")
    
    def show_connection_selection_hint(self, connection):
        """显示连接线选中提示"""
        # 隐藏之前的提示
        self.hide_connection_hint()
        
        # 计算连接线中点位置
        coords = self.canvas.coords(connection['line'])
        if len(coords) >= 4:
            # 找到连接线的中点
            mid_index = len(coords) // 2
            if mid_index % 2 == 1:
                mid_index -= 1
            
            hint_x = coords[mid_index]
            hint_y = coords[mid_index + 1]
            
            # 创建提示文本
            hint_text = f"{connection['from_node']['name']} → {connection['to_node']['name']}"
            self.connection_hint = self.canvas.create_text(
                hint_x, hint_y - 15, 
                text=hint_text, 
                fill="red", 
                font=("Microsoft YaHei", 8, "bold"),
                tags="connection_hint"
            )
            
            # 创建提示背景
            bbox = self.canvas.bbox(self.connection_hint)
            if bbox:
                self.connection_hint_bg = self.canvas.create_rectangle(
                    bbox[0] - 2, bbox[1] - 1, bbox[2] + 2, bbox[3] + 1,
                    fill="white", outline="red", width=1,
                    tags="connection_hint"
                )
                # 确保文本在背景之上
                self.canvas.tag_raise(self.connection_hint, self.connection_hint_bg)
    
    def hide_connection_hint(self):
        """隐藏连接线提示"""
        self.canvas.delete("connection_hint")
        if hasattr(self, 'connection_hint'):
            delattr(self, 'connection_hint')
        if hasattr(self, 'connection_hint_bg'):
            delattr(self, 'connection_hint_bg')

    def update_connection_points_position(self, node, left, top, right, bottom):
        """更新连接点位置"""
        center_x = (left + right) / 2
        center_y = (top + bottom) / 2
        
        # 更新输入点位置
        input_count = len(node['input_points'])
        if input_count > 1:
            spacing = (right - left) / (input_count + 1)
            for i, point in enumerate(node['input_points']):
                point_x = left + spacing * (i + 1)
                point_y = top
                point_radius = 4 * self.scale  # 连接点大小跟随缩放
                self.canvas.coords(point, 
                                 point_x - point_radius, point_y - point_radius,
                                 point_x + point_radius, point_y + point_radius)
        elif input_count == 1:
            point_x = center_x
            point_y = top
            point_radius = 4 * self.scale
            self.canvas.coords(node['input_points'][0], 
                             point_x - point_radius, point_y - point_radius,
                             point_x + point_radius, point_y + point_radius)
        
        # 更新输出点位置
        output_count = len(node['output_points'])
        if output_count > 1:
            spacing = (right - left) / (output_count + 1)
            for i, point in enumerate(node['output_points']):
                point_x = left + spacing * (i + 1)
                point_y = bottom
                point_radius = 4 * self.scale
                self.canvas.coords(point, 
                                 point_x - point_radius, point_y - point_radius,
                                 point_x + point_radius, point_y + point_radius)
        elif output_count == 1:
            point_x = center_x
            point_y = bottom
            point_radius = 4 * self.scale
            self.canvas.coords(node['output_points'][0], 
                             point_x - point_radius, point_y - point_radius,
                             point_x + point_radius, point_y + point_radius)
    
    def update_resize_handles_position(self, node, left, top, right, bottom):
        """更新调整手柄位置"""
        if not node['resize_handles']:
            return
        
        center_x = (left + right) / 2
        center_y = (top + bottom) / 2
        handle_size = 8  # 固定大小
        
        # 8个调整手柄的新位置：四个角 + 四个边中点
        new_positions = [
            # 四个角
            (left, top),           # 左上 (nw)
            (right, top),          # 右上 (ne)
            (left, bottom),        # 左下 (sw)
            (right, bottom),       # 右下 (se)
            # 四个边中点
            (center_x, top),       # 上中 (n)
            (right, center_y),     # 右中 (e)
            (center_x, bottom),    # 下中 (s)
            (left, center_y)       # 左中 (w)
        ]
        
        # 更新每个调整手柄的位置
        for i, (hx, hy) in enumerate(new_positions):
            if i < len(node['resize_handles']):
                handle = node['resize_handles'][i]
                self.canvas.coords(handle,
                                 hx - handle_size//2, hy - handle_size//2,
                                 hx + handle_size//2, hy + handle_size//2)
    
    def ensure_connections_on_top(self):
        """确保连接线始终在最顶层"""
        try:
            # 找到最顶层的节点元素作为参考
            top_element = "grid_line"
            
            # 遍历所有节点，找到最顶层的元素
            for node in self.nodes:
                # 连接点是节点中最顶层的元素
                for point in node.get('input_points', []) + node.get('output_points', []):
                    top_element = point
                # 如果没有连接点，文本是最顶层的
                if not (node.get('input_points') or node.get('output_points')) and node.get('text'):
                    top_element = node['text']
                # 如果没有文本和连接点，矩形是最顶层的
                elif not node.get('text') and not (node.get('input_points') or node.get('output_points')) and node.get('rect'):
                    top_element = node['rect']
            
            # 将永久连接线提升到所有节点之上
            if self.canvas.find_withtag("connection"):
                self.canvas.tag_raise("connection", top_element)
            
            # 将临时连接线提升到永久连接线之上
            if self.canvas.find_withtag("temp_connection"):
                if self.canvas.find_withtag("connection"):
                    self.canvas.tag_raise("temp_connection", "connection")
                else:
                    self.canvas.tag_raise("temp_connection", top_element)
            
            # 调整手柄在连接线之上
            for node in self.nodes:
                for handle in node.get('resize_handles', []):
                    if self.canvas.find_withtag("temp_connection"):
                        self.canvas.tag_raise(handle, "temp_connection")
                    elif self.canvas.find_withtag("connection"):
                        self.canvas.tag_raise(handle, "connection")
                    else:
                        self.canvas.tag_raise(handle, top_element)
                        
        except Exception as e:
            print(f"[图层管理] 确保连接线在顶层失败: {e}")
