# -*- coding: utf-8 -*-
"""
流程编辑器模块
用于创建和编辑流程图
"""
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter import Canvas


class ProcessEditor:
    """流程编辑器窗口类"""
    
    def __init__(self, parent=None):
        self.parent = parent
        self.window = None
        self.canvas = None
        self.selected_node_type = None
        
    def open_editor(self):
        """打开流程编辑器窗口"""
        if self.window and self.window.winfo_exists():
            self.window.lift()
            return
            
        # 创建新窗口
        self.window = tk.Toplevel(self.parent)
        self.window.title("流程编辑器")
        self.window.geometry("1000x700")
        self.window.minsize(800, 600)
        
        # 设置窗口图标(如果有的话)
        try:
            if self.parent:
                self.window.iconbitmap(self.parent.iconbitmap())
        except:
            pass
        
        # 配置网格权重
        self.window.columnconfigure(1, weight=1)
        self.window.rowconfigure(0, weight=1)
        
        # 创建左侧节点面板
        self.create_node_panel()
        
        # 创建右侧画板
        self.create_canvas_panel()
        
        # 创建底部工具栏
        self.create_toolbar()
    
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
        
        # 当前选择显示
        self.selected_label = ttk.Label(left_frame, text="未选择节点", foreground="blue")
        self.selected_label.grid(row=4, column=0, pady=(10, 0))
        
        # 配置左侧面板网格权重
        left_frame.columnconfigure(0, weight=1)
    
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
        
        # 绘制网格
        self.draw_grid()
        
        # 存储节点信息
        self.nodes = []
        self.connections = []
        self.dragging = None
        
    def create_toolbar(self):
        """创建底部工具栏"""
        toolbar_frame = ttk.Frame(self.window)
        toolbar_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))
        
        # 工具按钮
        ttk.Button(toolbar_frame, text="清空画板", command=self.clear_canvas).grid(row=0, column=0, padx=5)
        ttk.Button(toolbar_frame, text="保存流程", command=self.save_process).grid(row=0, column=1, padx=5)
        ttk.Button(toolbar_frame, text="加载流程", command=self.load_process).grid(row=0, column=2, padx=5)
        ttk.Button(toolbar_frame, text="导出图片", command=self.export_image).grid(row=0, column=3, padx=5)
        
        # 右侧关闭按钮
        ttk.Button(toolbar_frame, text="关闭", command=self.close_window).grid(row=0, column=4, padx=(20, 5))
        
    def draw_grid(self):
        """绘制网格背景"""
        # 清除之前的网格
        self.canvas.delete("grid_line")
        
        # 获取画板大小
        canvas_width = 2000
        canvas_height = 2000
        grid_size = 20
        
        # 绘制垂直线
        for x in range(0, canvas_width, grid_size):
            self.canvas.create_line(x, 0, x, canvas_height, fill="#E0E0E0", tags="grid_line")
        
        # 绘制水平线
        for y in range(0, canvas_height, grid_size):
            self.canvas.create_line(0, y, canvas_width, y, fill="#E0E0E0", tags="grid_line")
    
    def select_node_type(self, node_type):
        """选择节点类型"""
        self.selected_node_type = node_type
        self.selected_label.config(text=f"已选择: {node_type}")
        
        # 更新鼠标光标
        self.canvas.config(cursor="cross")
    
    def on_canvas_click(self, event):
        """画板点击事件"""
        if self.selected_node_type:
            # 转换坐标到画板坐标系
            x = self.canvas.canvasx(event.x)
            y = self.canvas.canvasy(event.y)
            
            # 对齐到网格
            x = round(x / 20) * 20
            y = round(y / 20) * 20
            
            # 创建节点
            self.create_node(x, y, self.selected_node_type)
        else:
            # 检查是否点击了节点
            clicked_item = self.canvas.find_closest(self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))[0]
            for node in self.nodes:
                if clicked_item in node['items']:
                    self.dragging = node
                    self.drag_start_x = self.canvas.canvasx(event.x)
                    self.drag_start_y = self.canvas.canvasy(event.y)
                    break
    
    def on_canvas_drag(self, event):
        """画板拖拽事件"""
        if self.dragging:
            # 计算移动距离
            new_x = self.canvas.canvasx(event.x)
            new_y = self.canvas.canvasy(event.y)
            dx = new_x - self.drag_start_x
            dy = new_y - self.drag_start_y
            
            # 移动节点
            for item in self.dragging['items']:
                self.canvas.move(item, dx, dy)
            
            # 更新节点位置
            self.dragging['x'] += dx
            self.dragging['y'] += dy
            
            # 更新拖拽起点
            self.drag_start_x = new_x
            self.drag_start_y = new_y
    
    def on_canvas_release(self, event):
        """画板释放事件"""
        self.dragging = None
    
    def create_node(self, x, y, node_type):
        """在指定位置创建节点"""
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
        
        # 根据节点类型决定形状
        if node_type in ["start", "end"]:
            # 圆形节点
            oval = self.canvas.create_oval(x-30, y-20, x+30, y+20, 
                                         fill=color, outline="black", width=2)
            text = self.canvas.create_text(x, y, text=name, font=("Microsoft YaHei", 9, "bold"))
            items = [oval, text]
        elif node_type == "decision":
            # 菱形节点
            diamond = self.canvas.create_polygon(x, y-25, x+35, y, x, y+25, x-35, y,
                                               fill=color, outline="black", width=2)
            text = self.canvas.create_text(x, y, text=name, font=("Microsoft YaHei", 9, "bold"))
            items = [diamond, text]
        else:
            # 矩形节点
            rect = self.canvas.create_rectangle(x-40, y-20, x+40, y+20,
                                              fill=color, outline="black", width=2)
            text = self.canvas.create_text(x, y, text=name, font=("Microsoft YaHei", 9, "bold"))
            items = [rect, text]
        
        # 存储节点信息
        node = {
            'id': len(self.nodes),
            'type': node_type,
            'name': name,
            'x': x,
            'y': y,
            'items': items
        }
        self.nodes.append(node)
        
        # 清除选择
        self.selected_node_type = None
        self.selected_label.config(text="未选择节点")
        self.canvas.config(cursor="")
    
    def clear_canvas(self):
        """清空画板"""
        if messagebox.askyesno("确认", "确定要清空画板吗？"):
            self.canvas.delete("all")
            self.nodes.clear()
            self.connections.clear()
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
        if self.window:
            self.window.destroy()
            self.window = None