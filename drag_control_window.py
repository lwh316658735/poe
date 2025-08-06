# -*- coding: utf-8 -*-
"""
拖动控件窗口模块
提供一个独立的拖动控件测试窗口
"""
import tkinter as tk
from tkinter import ttk
import uuid
from drag_control_data import (
    NodeType, NodeCategory, DragNode, NodePosition, 
    FlowChart, NODE_TEMPLATES, create_node_from_template
)
import math


class DragControlWindow:
    """拖动控件窗口类"""
    
    def __init__(self, parent=None):
        self.parent = parent
        self.window = None
        
        # 拖拽状态
        self.dragging_node = None
        self.drag_data = {}
        
        # 流程图数据
        self.current_flowchart = FlowChart(
            id=str(uuid.uuid4()),
            name="新建流程",
            description="",
            nodes={},
            connections=[]
        )
        
        # Canvas相关
        self.design_canvas = None
        self.canvas_nodes = {}  # canvas item id -> node id 映射
        self.node_canvas_items = {}  # node id -> canvas item id 映射
        
        # 连接线相关
        self.connecting_from = None  # 正在连接的起始节点
        self.connecting_from_point = None  # 起始连接点类型
        self.temp_line_segments = []  # 临时连接线段列表
        self.connection_start_pos = None  # 连接起始位置
        self.connection_lines = {}  # 永久连接线: connection_key -> [line_items]
        
        # 节点拖拽相关
        self.dragging_canvas_node = None  # 正在画布上拖拽的节点
        self.drag_start_pos = None  # 拖拽开始位置
        self.node_drag_offset = None  # 节点拖拽偏移
        
        # 美化设置
        self.enable_bezier_curves = True  # 是否启用贝塞尔曲线
        self.corner_radius = 20  # 转角半径
        
    def show(self):
        """显示拖动控件窗口"""
        if self.window and self.window.winfo_exists():
            # 如果窗口已存在，则将其置于前台
            self.window.lift()
            self.window.focus_force()
            return
            
        # 创建新窗口
        self.window = tk.Toplevel(self.parent)
        self.window.title("拖动控件测试窗口")
        self.window.geometry("1280x1000")
        
        # 设置窗口图标（如果有的话）
        try:
            if self.parent and hasattr(self.parent, 'iconbitmap'):
                self.window.iconbitmap(self.parent.iconbitmap())
        except:
            pass
        
        # 设置窗口在屏幕中央
        self.center_window()
        
        # 创建界面
        self.create_widgets()
        
        # 绑定关闭事件
        self.window.protocol("WM_DELETE_WINDOW", self.on_closing)
        
    def center_window(self):
        """将窗口居中显示"""
        self.window.update_idletasks()
        
        # 获取窗口尺寸
        window_width = 1280
        window_height = 1000
        
        # 获取屏幕尺寸
        screen_width = self.window.winfo_screenwidth()
        screen_height = self.window.winfo_screenheight()
        
        # 计算居中位置
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2
        
        # 设置窗口位置
        self.window.geometry(f"{window_width}x{window_height}+{x}+{y}")
        
    def create_widgets(self):
        """创建窗口组件"""
        # 配置根窗口网格权重
        self.window.columnconfigure(0, weight=1)
        self.window.rowconfigure(0, weight=1)
        
        # 创建主容器 - 使用PanedWindow分割左右区域
        main_paned = ttk.PanedWindow(self.window, orient=tk.HORIZONTAL)
        main_paned.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5, pady=5)
        
        # 左侧工具面板
        self.create_tool_panel(main_paned)
        
        # 右侧设计区域
        self.create_design_panel(main_paned)
        
        # 设置分割比例（左侧250px，右侧其余）
        self.window.update_idletasks()
        main_paned.sashpos(0, 250)
    
    def create_tool_panel(self, parent):
        """创建左侧工具面板"""
        tool_frame = ttk.Frame(parent, padding="5")
        parent.add(tool_frame, weight=0)
        
        # 工具面板标题
        title_label = ttk.Label(tool_frame, text="工具箱", font=("Microsoft YaHei", 14, "bold"))
        title_label.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 创建滚动区域
        canvas = tk.Canvas(tool_frame, width=230, bg="white", highlightthickness=1, 
                          highlightbackground="gray")
        scrollbar = ttk.Scrollbar(tool_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=1, column=1, sticky=(tk.N, tk.S))
        
        # 配置工具面板网格权重
        tool_frame.columnconfigure(0, weight=1)
        tool_frame.rowconfigure(1, weight=1)
        
        # 按分类创建节点按钮
        self.create_node_categories(scrollable_frame)
    
    def create_node_categories(self, parent):
        """创建节点分类"""
        categories = {}
        
        # 按分类组织节点
        for node_type, template in NODE_TEMPLATES.items():
            category = template["category"]
            if category not in categories:
                categories[category] = []
            categories[category].append((node_type, template))
        
        row = 0
        for category, nodes in categories.items():
            # 分类标签
            category_frame = ttk.LabelFrame(parent, text=category.value, padding="5")
            category_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(0, 10), padx=5)
            category_frame.columnconfigure(0, weight=1)
            
            node_row = 0
            for node_type, template in nodes:
                # 创建节点按钮
                node_button = tk.Button(
                    category_frame,
                    text=template["name"],
                    bg=template["color"],
                    relief="raised",
                    borderwidth=2,
                    font=("Microsoft YaHei", 9),
                    width=20,
                    height=2,
                    cursor="hand2"
                )
                node_button.grid(row=node_row, column=0, sticky=(tk.W, tk.E), pady=2)
                
                # 绑定拖拽事件
                self.bind_drag_events(node_button, node_type, template)
                
                node_row += 1
            
            row += 1
    
    def create_design_panel(self, parent):
        """创建右侧设计面板"""
        design_frame = ttk.Frame(parent)
        parent.add(design_frame, weight=1)
        
        # 顶部工具栏
        toolbar_frame = ttk.Frame(design_frame)
        toolbar_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 5))
        
        # 工具栏按钮
        ttk.Label(toolbar_frame, text="流程设计器", font=("Microsoft YaHei", 14, "bold")).pack(side=tk.LEFT)
        
        button_frame = ttk.Frame(toolbar_frame)
        button_frame.pack(side=tk.RIGHT)
        
        ttk.Button(button_frame, text="清空", command=self.clear_canvas).pack(side=tk.LEFT, padx=2)
        ttk.Button(button_frame, text="取消连接", command=self.cancel_connection).pack(side=tk.LEFT, padx=2)
        
        # 圆角开关按钮
        self.bezier_button = ttk.Button(
            button_frame, 
            text="圆角: 开", 
            command=self.toggle_bezier_curves,
            width=8
        )
        self.bezier_button.pack(side=tk.LEFT, padx=2)
        
        ttk.Button(button_frame, text="调试信息", command=self.show_debug_info).pack(side=tk.LEFT, padx=2)
        ttk.Button(button_frame, text="修复数据", command=self.fix_data_sync).pack(side=tk.LEFT, padx=2)
        ttk.Button(button_frame, text="保存", command=self.save_flowchart).pack(side=tk.LEFT, padx=2)
        ttk.Button(button_frame, text="加载", command=self.load_flowchart).pack(side=tk.LEFT, padx=2)
        
        # 设计画布
        canvas_frame = ttk.Frame(design_frame, relief="sunken", borderwidth=2)
        canvas_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.design_canvas = tk.Canvas(
            canvas_frame,
            bg="white",
            scrollregion=(0, 0, 2000, 2000),
            highlightthickness=0
        )
        
        # 滚动条
        h_scrollbar = ttk.Scrollbar(canvas_frame, orient="horizontal", command=self.design_canvas.xview)
        v_scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=self.design_canvas.yview)
        
        self.design_canvas.configure(xscrollcommand=h_scrollbar.set, yscrollcommand=v_scrollbar.set)
        
        self.design_canvas.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        h_scrollbar.grid(row=1, column=0, sticky=(tk.W, tk.E))
        v_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # 配置画布框架网格权重
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)
        
        # 配置设计面板网格权重
        design_frame.columnconfigure(0, weight=1)
        design_frame.rowconfigure(1, weight=1)
        
        # 绑定画布事件
        self.bind_canvas_events()
    
    def bind_drag_events(self, button, node_type, template):
        """绑定拖拽事件到节点按钮"""
        def on_drag_start(event):
            self.dragging_node = {
                "type": node_type,
                "template": template,
                "start_x": event.x_root,
                "start_y": event.y_root
            }
        
        def on_drag_motion(event):
            if self.dragging_node:
                # 可以在这里添加拖拽时的视觉反馈
                pass
        
        def on_drag_end(event):
            if self.dragging_node and self.design_canvas:
                # 获取canvas相对坐标
                canvas_x = self.design_canvas.canvasx(event.x_root - self.design_canvas.winfo_rootx())
                canvas_y = self.design_canvas.canvasy(event.y_root - self.design_canvas.winfo_rooty())
                
                # 检查是否在canvas范围内
                if (0 <= canvas_x <= self.design_canvas.winfo_width() and 
                    0 <= canvas_y <= self.design_canvas.winfo_height()):
                    self.create_node_on_canvas(canvas_x, canvas_y, node_type, template)
                
            self.dragging_node = None
        
        button.bind("<Button-1>", on_drag_start)
        button.bind("<B1-Motion>", on_drag_motion)
        button.bind("<ButtonRelease-1>", on_drag_end)
    
    def bind_canvas_events(self):
        """绑定画布事件"""
        def on_canvas_click(event):
            if self.dragging_node:
                # 从工具箱拖拽节点到画布
                canvas_x = self.design_canvas.canvasx(event.x)
                canvas_y = self.design_canvas.canvasy(event.y)
                self.create_node_on_canvas(canvas_x, canvas_y, 
                                         self.dragging_node["type"], 
                                         self.dragging_node["template"])
                self.dragging_node = None
            # 注释掉空白处点击取消连接的逻辑，让连接只能通过释放在连接点上完成或取消
            # elif self.connecting_from:
            #     # 在空白处点击取消连接
            #     print("在空白处点击，取消连接")
            #     self.cancel_connection()
        
        def on_canvas_motion(event):
            if self.connecting_from and self.connection_start_pos:
                # 更新临时连接线（横竖直线）
                canvas_x = self.design_canvas.canvasx(event.x)
                canvas_y = self.design_canvas.canvasy(event.y)
                self.update_temp_connection_line(canvas_x, canvas_y)
            elif self.dragging_canvas_node:
                # 拖拽画布上的节点
                canvas_x = self.design_canvas.canvasx(event.x)
                canvas_y = self.design_canvas.canvasy(event.y)
                self.move_node_to_position(self.dragging_canvas_node, canvas_x, canvas_y)
        
        def on_canvas_release(event):
            if self.dragging_canvas_node:
                # 结束节点拖拽
                self.dragging_canvas_node = None
                self.drag_start_pos = None
                self.node_drag_offset = None
            elif self.connecting_from:
                # 检查释放位置是否有连接点
                canvas_x = self.design_canvas.canvasx(event.x)
                canvas_y = self.design_canvas.canvasy(event.y)
                target_item = self.design_canvas.find_closest(canvas_x, canvas_y)[0]
                
                print(f"画布释放检测: 位置({canvas_x}, {canvas_y}), 最近的item={target_item}")
                print(f"canvas_nodes映射中的所有item: {list(self.canvas_nodes.keys())}")
                
                # 检查附近的多个item，而不只是最近的那个
                nearby_items = self.design_canvas.find_overlapping(
                    canvas_x - 10, canvas_y - 10, canvas_x + 10, canvas_y + 10
                )
                print(f"释放位置附近的所有item: {nearby_items}")
                
                # 从附近的items中找到属于节点的item
                target_node_id = None
                for item in nearby_items:
                    if item in self.canvas_nodes:
                        candidate_node_id = self.canvas_nodes[item]
                        print(f"找到候选节点: item={item}, node_id={candidate_node_id}")
                        if candidate_node_id != self.connecting_from:
                            target_node_id = candidate_node_id
                            break
                
                if target_node_id:
                    print(f"画布释放: 完成连接 {self.connecting_from} -> {target_node_id}")
                    self.complete_connection(target_node_id)
                    return
                
                # 在空白处释放鼠标取消连接
                print("在空白处释放鼠标，取消连接")
                self.cancel_connection()
        
        self.design_canvas.bind("<Button-1>", on_canvas_click)
        self.design_canvas.bind("<Motion>", on_canvas_motion)
        self.design_canvas.bind("<ButtonRelease-1>", on_canvas_release)
    
    def create_node_on_canvas(self, x, y, node_type, template):
        """在画布上创建节点"""
        # 生成节点ID
        node_id = f"{node_type.value}_{str(uuid.uuid4())[:8]}"
        
        # 创建节点数据
        node = create_node_from_template(node_type, node_id, NodePosition(int(x), int(y)))
        
        # 打印创建信息
        print(f"创建控件: {node.name}({node_id}) 位置({int(x)}, {int(y)}) 尺寸{node.width}x{node.height}")
        
        # 添加到流程图
        self.current_flowchart.nodes[node_id] = node
        
        # 在画布上绘制节点
        self.draw_node_on_canvas(node)
    
    def draw_node_on_canvas(self, node):
        """在画布上绘制节点"""
        x, y = node.position.x, node.position.y  # 左上角坐标
        w, h = node.width, node.height
        
        # 绘制节点矩形 (左上角坐标系)
        rect = self.design_canvas.create_rectangle(
            x, y, x + w, y + h,
            fill=node.color, outline="black", width=2
        )
        
        # 绘制节点文本 (居中显示)
        text = self.design_canvas.create_text(
            x + w//2, y + h//2, text=node.name, font=("Microsoft YaHei", 10, "bold")
        )
        
        # 保存映射关系
        self.canvas_nodes[rect] = node.id
        self.canvas_nodes[text] = node.id
        self.node_canvas_items[node.id] = [rect, text]
        
        # 绑定节点事件
        def on_node_double_click(event):
            self.edit_node_properties(node.id)
            return "break"
        
        def on_node_press(event):
            # 开始拖拽节点
            self.dragging_canvas_node = node.id
            canvas_x = self.design_canvas.canvasx(event.x)
            canvas_y = self.design_canvas.canvasy(event.y)
            self.drag_start_pos = (canvas_x, canvas_y)
            # 计算鼠标点击位置相对于节点左上角的偏移量
            self.node_drag_offset = (canvas_x - node.position.x, canvas_y - node.position.y)
            print(f"开始拖拽: {node.name}({node.id}) 节点位置({node.position.x}, {node.position.y}) 鼠标位置({canvas_x}, {canvas_y}) 偏移({self.node_drag_offset[0]}, {self.node_drag_offset[1]})")
            return "break"
        
        def on_node_drag(event):
            if self.dragging_canvas_node == node.id:
                canvas_x = self.design_canvas.canvasx(event.x)
                canvas_y = self.design_canvas.canvasy(event.y)
                new_x = canvas_x - self.node_drag_offset[0]
                new_y = canvas_y - self.node_drag_offset[1]
                self.move_node_to_position(node.id, new_x, new_y)
            return "break"
        
        def on_node_release(event):
            if self.dragging_canvas_node == node.id:
                self.dragging_canvas_node = None
                self.drag_start_pos = None
                self.node_drag_offset = None
            return "break"
        
        self.design_canvas.tag_bind(rect, "<Double-Button-1>", on_node_double_click)
        self.design_canvas.tag_bind(text, "<Double-Button-1>", on_node_double_click)
        self.design_canvas.tag_bind(rect, "<Button-1>", on_node_press)
        self.design_canvas.tag_bind(text, "<Button-1>", on_node_press)
        self.design_canvas.tag_bind(rect, "<B1-Motion>", on_node_drag)
        self.design_canvas.tag_bind(text, "<B1-Motion>", on_node_drag)
        self.design_canvas.tag_bind(rect, "<ButtonRelease-1>", on_node_release)
        self.design_canvas.tag_bind(text, "<ButtonRelease-1>", on_node_release)
        
        # 绘制连接点（输入输出端口）
        self.draw_connection_points(node)
    
    def draw_connection_points(self, node):
        """绘制节点的连接点"""
        x, y = node.position.x, node.position.y  # 左上角坐标
        w, h = node.width, node.height
        
        # 定义连接点事件处理函数
        def on_point_press(event, point_type=""):
            print(f"连接点按下: {node.id} ({point_type})")
            if not self.connecting_from:
                # 开始连接
                self.start_connection_from_point(node.id, point_type, event)
            return "break"
        
        def on_point_release(event, point_type=""):
            print(f"连接点释放: {node.id} ({point_type})")
            # 不在这里处理连接逻辑，让画布统一处理
            # 这样可以避免事件传播问题
            return "break"
        
        # 输入连接点（上方中央）
        if node.input_points > 0:
            input_point = self.design_canvas.create_oval(
                x + w//2 - 5, y - 5, x + w//2 + 5, y + 5,
                fill="lightblue", outline="darkblue", width=2
            )
            self.canvas_nodes[input_point] = node.id
            self.node_canvas_items[node.id].append(input_point)
            # 绑定连接点事件
            self.design_canvas.tag_bind(input_point, "<Button-1>", 
                                       lambda e: on_point_press(e, "input"))
            self.design_canvas.tag_bind(input_point, "<ButtonRelease-1>", 
                                       lambda e: on_point_release(e, "input"))
        
        # 输出连接点（下方）
        if node.output_points > 0 or node.has_condition_outputs:
            if node.has_condition_outputs:
                # 条件输出：True和False两个连接点（下方左右两侧）
                true_point = self.design_canvas.create_oval(
                    x + w//2 - 15 - 5, y + h - 5, x + w//2 - 15 + 5, y + h + 5,
                    fill="lightgreen", outline="darkgreen", width=2
                )
                false_point = self.design_canvas.create_oval(
                    x + w//2 + 15 - 5, y + h - 5, x + w//2 + 15 + 5, y + h + 5,
                    fill="lightcoral", outline="darkred", width=2
                )
                self.canvas_nodes[true_point] = node.id
                self.canvas_nodes[false_point] = node.id
                self.node_canvas_items[node.id].extend([true_point, false_point])
                
                # 绑定连接点事件
                self.design_canvas.tag_bind(true_point, "<Button-1>", 
                                           lambda e: on_point_press(e, "true"))
                self.design_canvas.tag_bind(true_point, "<ButtonRelease-1>", 
                                           lambda e: on_point_release(e, "true"))
                self.design_canvas.tag_bind(false_point, "<Button-1>", 
                                           lambda e: on_point_press(e, "false"))
                self.design_canvas.tag_bind(false_point, "<ButtonRelease-1>", 
                                           lambda e: on_point_release(e, "false"))
                
                # 添加标签
                self.design_canvas.create_text(x + w//2 - 15, y + h + 15, text="T", 
                                             font=("Arial", 8), fill="darkgreen")
                self.design_canvas.create_text(x + w//2 + 15, y + h + 15, text="F", 
                                             font=("Arial", 8), fill="darkred")
            else:
                # 普通输出（下方中央）
                output_point = self.design_canvas.create_oval(
                    x + w//2 - 5, y + h - 5, x + w//2 + 5, y + h + 5,
                    fill="lightgreen", outline="darkgreen", width=2
                )
                self.canvas_nodes[output_point] = node.id
                self.node_canvas_items[node.id].append(output_point)
                # 绑定连接点事件
                self.design_canvas.tag_bind(output_point, "<Button-1>", 
                                           lambda e: on_point_press(e, "output"))
                self.design_canvas.tag_bind(output_point, "<ButtonRelease-1>", 
                                           lambda e: on_point_release(e, "output"))
    
    def move_node_to_position(self, node_id, new_x, new_y):
        """移动节点到新位置"""
        node = self.current_flowchart.nodes.get(node_id)
        if not node:
            return
        
        # 确保节点位置不会移出画布边界
        new_x = max(0, int(new_x))  # 不能小于0（左边界）
        new_y = max(0, int(new_y))  # 不能小于0（上边界）
        
        # 更新节点数据
        old_x, old_y = node.position.x, node.position.y
        node.position.x = new_x
        node.position.y = new_y
        
        # 打印移动信息
        print(f"移动控件: {node.name}({node_id}) 从({old_x}, {old_y}) -> ({new_x}, {new_y})")
        
        # 计算移动偏移
        dx = new_x - old_x
        dy = new_y - old_y
        
        # 移动画布上的所有相关元素
        canvas_items = self.node_canvas_items.get(node_id, [])
        for item in canvas_items:
            self.design_canvas.move(item, dx, dy)
        
        # 更新与此节点相关的所有连接线
        self.update_connections_for_node(node_id)
    
    
    def start_connection_from_point(self, from_node_id, point_type, event):
        """从连接点开始连接"""
        self.connecting_from = from_node_id
        self.connecting_from_point = point_type
        
        # 根据连接点类型获取精确位置（左上角坐标系）
        node = self.current_flowchart.nodes.get(from_node_id)
        if node:
            if point_type in ["output", "true", "false"]:
                # 输出连接点在节点下方
                start_x = node.position.x + node.width//2
                start_y = node.position.y + node.height
                if point_type == "true":
                    start_x = node.position.x + node.width//2 - 15
                elif point_type == "false":
                    start_x = node.position.x + node.width//2 + 15
            else:  # input
                # 输入连接点在节点上方
                start_x = node.position.x + node.width//2
                start_y = node.position.y
            
            self.connection_start_pos = (start_x, start_y)
            print(f"开始连接: {from_node_id} ({point_type}) at ({start_x}, {start_y})")
            
            # 创建初始的临时连接线段
            self.create_temp_connection_line(start_x, start_y)
        else:
            print(f"未找到节点: {from_node_id}")
            self.cancel_connection()
    
    def create_temp_connection_line(self, start_x, start_y):
        """创建临时连接线（横竖直线）"""
        # 清除之前的临时线段
        self.clear_temp_connection_line()
        
        # 创建初始线段（只有一个点，长度为0）
        line = self.design_canvas.create_line(
            start_x, start_y, start_x, start_y,
            width=2, fill="red", dash=(5, 5)
        )
        self.temp_line_segments.append(line)
    
    def update_temp_connection_line(self, current_x, current_y):
        """更新临时连接线（智能避障预览）"""
        if not self.connection_start_pos:
            return
        
        start_x, start_y = self.connection_start_pos
        
        # 清除旧的线段
        self.clear_temp_connection_line()
        
        # 为临时连接寻找避障路径
        # 收集所有需要避开的节点（除了起始节点）
        obstacles = []
        for node_id, node in self.current_flowchart.nodes.items():
            if node_id != self.connecting_from:
                obstacles.append(self.get_node_bounds(node))
        
        # 使用新的智能路径算法
        try:
            from flowchart_pathfinding import create_beautified_path
            
            # 获取美化的路径
            connection_type = "normal"
            if self.connecting_from_point in ["true", "false"]:
                connection_type = f"conditional_{self.connecting_from_point}"
            
            path_points = create_beautified_path(
                start_x, start_y, current_x, current_y,
                obstacles, connection_type
            )
        except:
            # 如果新算法失败，回退到简单路径
            path_points = self.calculate_simple_path(start_x, start_y, current_x, current_y, obstacles)
        
        # 绘制临时路径（带圆角效果）
        for i in range(len(path_points) - 1):
            x1, y1 = path_points[i]
            x2, y2 = path_points[i + 1]
            
            # 检查是否需要绘制圆角
            if i < len(path_points) - 2:
                x3, y3 = path_points[i + 2]
                # 如果存在转角，可以添加圆角效果
                # 这里暂时使用直线，后续可以优化为贝塞尔曲线
            
            line = self.design_canvas.create_line(
                x1, y1, x2, y2,
                width=2, fill="#FF6B6B", dash=(5, 5),
                capstyle=tk.ROUND, joinstyle=tk.ROUND
            )
            self.temp_line_segments.append(line)
    
    def calculate_simple_path(self, start_x, start_y, end_x, end_y, obstacles):
        """计算简化的临时路径（用于实时预览）"""
        # 生成几个简单的候选路径
        paths = []
        
        # 路径1：标准流程图风格（优先选择）
        standard_offset = 40
        flow_start_y = start_y + standard_offset
        flow_end_y = end_y - standard_offset  
        flow_horizontal_y = (flow_start_y + flow_end_y) / 2
        path1 = [(start_x, start_y), (start_x, flow_horizontal_y), (end_x, flow_horizontal_y), (end_x, end_y)]
        
        # 路径2：L形路径（先垂直后水平）
        mid_y = start_y + (end_y - start_y) * 0.5
        path2 = [(start_x, start_y), (start_x, mid_y), (end_x, mid_y), (end_x, end_y)]
        
        # 路径3：L形路径（先水平后垂直）
        mid_x = start_x + (end_x - start_x) * 0.5
        path3 = [(start_x, start_y), (mid_x, start_y), (mid_x, end_y), (end_x, end_y)]
        
        paths = [path1, path2, path3]
        
        # 选择冲突最少的路径
        best_path = path1
        min_conflicts = float('inf')
        
        for path in paths:
            conflicts = self.count_path_conflicts(path, obstacles)
            if conflicts < min_conflicts:
                min_conflicts = conflicts
                best_path = path
        
        return best_path
    
    def clear_temp_connection_line(self):
        """清除临时连接线"""
        for line in self.temp_line_segments:
            self.design_canvas.delete(line)
        self.temp_line_segments.clear()
    
    def complete_connection(self, to_node_id):
        """完成连接"""
        print(f"尝试完成连接: {self.connecting_from} -> {to_node_id}")
        
        try:
            from drag_control_data import Connection, ConnectionPoint
            
            # 创建连接数据
            connection = Connection(
                from_point=ConnectionPoint(self.connecting_from, self.connecting_from_point or "output"),
                to_point=ConnectionPoint(to_node_id, "input")
            )
            
            # 添加到流程图
            self.current_flowchart.connections.append(connection)
            print(f"连接数据已添加到流程图")
            
            # 绘制永久连接线（横竖直线风格）
            self.draw_permanent_connection_line(self.connecting_from, to_node_id)
            
            # 取消连接状态
            self.cancel_connection()
            
            print(f"连接创建成功: {self.connecting_from} -> {to_node_id}")
            
        except Exception as e:
            print(f"连接创建失败: {e}")
            self.cancel_connection()
    
    def get_node_bounds(self, node):
        """获取节点的边界矩形（包含绕行安全距离）- 左上角坐标系"""
        # 节点基本尺寸
        base_width = node.width
        base_height = node.height
        
        # 计算实际占用空间（包括连接点）
        connection_space = 10   # 连接点占用的额外空间
        safety_distance = 30    # 连接线与节点的安全距离
        
        # 左上角坐标系的边界计算
        bounds = {
            'left': node.position.x - safety_distance,
            'right': node.position.x + base_width + safety_distance,
            'top': node.position.y - safety_distance,
            'bottom': node.position.y + base_height + safety_distance
        }
        
        return bounds
    
    def find_clear_path(self, start_x, start_y, end_x, end_y, from_node_id, to_node_id):
        """寻找避开所有节点的清晰路径"""
        # 收集所有需要避开的节点（包括起始和目标节点）
        obstacles = []
        for node_id, node in self.current_flowchart.nodes.items():
            bounds = self.get_node_bounds(node)
            # 标记节点类型以便路径计算时特殊处理
            bounds['node_id'] = node_id
            bounds['is_start'] = (node_id == from_node_id)
            bounds['is_end'] = (node_id == to_node_id)
            obstacles.append(bounds)
        
        # 生成路径点
        path_points = self.calculate_optimal_path(start_x, start_y, end_x, end_y, obstacles)
        return path_points
    
    def calculate_optimal_path(self, start_x, start_y, end_x, end_y, obstacles):
        """计算最优路径，避开障碍物"""
        # 流程图标准：必须从下方出线，从上方进线
        margin = 50  # 安全绕行距离
        
        # 找到所有障碍物的边界
        if obstacles:
            all_lefts = [obs['left'] for obs in obstacles]
            all_rights = [obs['right'] for obs in obstacles]  
            all_tops = [obs['top'] for obs in obstacles]
            all_bottoms = [obs['bottom'] for obs in obstacles]
            
            leftmost = min(all_lefts)
            rightmost = max(all_rights)
            topmost = min(all_tops)
            bottommost = max(all_bottoms)
        else:
            # 没有障碍物时的简单路径
            return [(start_x, start_y), (start_x, (start_y + end_y) / 2), 
                    (end_x, (start_y + end_y) / 2), (end_x, end_y)]
        
        # 生成多种绕行路径选项
        paths = []
        
        # 路径1: 左侧绕行
        left_x = leftmost - margin
        if left_x > 0:  # 确保不超出画布边界
            path_left = [
                (start_x, start_y),           # 起点
                (start_x, start_y + 20),      # 向下一点
                (left_x, start_y + 20),       # 向左绕行
                (left_x, end_y - 20),         # 向目标Y位置
                (end_x, end_y - 20),          # 向右到目标X
                (end_x, end_y)                # 终点
            ]
            paths.append(path_left)
        
        # 路径2: 右侧绕行
        right_x = rightmost + margin
        path_right = [
            (start_x, start_y),           # 起点
            (start_x, start_y + 20),      # 向下一点
            (right_x, start_y + 20),      # 向右绕行
            (right_x, end_y - 20),        # 向目标Y位置
            (end_x, end_y - 20),          # 向左到目标X
            (end_x, end_y)                # 终点
        ]
        paths.append(path_right)
        
        # 路径3: 下方绕行
        bottom_y = bottommost + margin
        path_bottom = [
            (start_x, start_y),           # 起点
            (start_x, bottom_y),          # 向下绕行
            (end_x, bottom_y),            # 水平到目标X
            (end_x, end_y)                # 向上到终点
        ]
        paths.append(path_bottom)
        
        # 路径4: 上方绕行（如果目标在上方）
        if end_y < start_y:
            top_y = topmost - margin
            if top_y > 0:  # 确保不超出画布上边界
                path_top = [
                    (start_x, start_y),           # 起点
                    (start_x, start_y + 20),      # 向下出线
                    (start_x, top_y),             # 向上绕行
                    (end_x, top_y),               # 水平到目标X
                    (end_x, end_y - 20),          # 向下接近目标
                    (end_x, end_y)                # 终点
                ]
                paths.append(path_top)
        
        # 选择冲突最少的路径
        best_path = None
        min_conflicts = float('inf')
        
        for path in paths:
            conflicts = self.count_path_obstacles_intersections(path, obstacles)
            if conflicts < min_conflicts:
                min_conflicts = conflicts
                best_path = path
        
        return best_path or paths[0]  # 返回最佳路径或第一个路径
    
    def count_path_obstacles_intersections(self, path, obstacles):
        """计算路径与障碍物的交集数量"""
        intersection_count = 0
        
        for i in range(len(path) - 1):
            x1, y1 = path[i]
            x2, y2 = path[i + 1]
            
            for obs in obstacles:
                if self.line_intersects_rect(x1, y1, x2, y2, obs):
                    intersection_count += 1
        
        return intersection_count
    
    def path_intersects_obstacles(self, path, obstacles):
        """检查路径是否与障碍物相交"""
        for i in range(len(path) - 1):
            x1, y1 = path[i]
            x2, y2 = path[i + 1]
            
            for j, obs in enumerate(obstacles):
                if self.line_intersects_rect(x1, y1, x2, y2, obs):
                    return True
        return False
    
    def line_intersects_rect(self, x1, y1, x2, y2, rect):
        """检查线段是否与矩形相交"""
        # 线段边界框
        line_left = min(x1, x2)
        line_right = max(x1, x2)
        line_top = min(y1, y2)
        line_bottom = max(y1, y2)
        
        # 检查边界框是否重叠
        no_overlap = (line_right < rect['left'] or 
                     line_left > rect['right'] or
                     line_bottom < rect['top'] or 
                     line_top > rect['bottom'])
        
        return not no_overlap
    
    def count_path_conflicts(self, path, obstacles):
        """计算路径与障碍物的冲突数量"""
        conflicts = 0
        for i in range(len(path) - 1):
            x1, y1 = path[i]
            x2, y2 = path[i + 1]
            for obs in obstacles:
                if self.line_intersects_rect(x1, y1, x2, y2, obs):
                    conflicts += 1
        return conflicts
    
    def calculate_path_length(self, path):
        """计算路径总长度"""
        total_length = 0
        for i in range(len(path) - 1):
            x1, y1 = path[i]
            x2, y2 = path[i + 1]
            total_length += abs(x2 - x1) + abs(y2 - y1)  # 曼哈顿距离
        return total_length
    
    def draw_permanent_connection_line(self, from_node_id, to_node_id):
        """绘制永久连接线（智能避障）"""
        from_node = self.current_flowchart.nodes[from_node_id]
        to_node = self.current_flowchart.nodes[to_node_id]
        
        # 生成连接键
        connection_key = f"{from_node_id}->{to_node_id}"
        
        # 如果已有连接线，先删除
        if connection_key in self.connection_lines:
            for line_item in self.connection_lines[connection_key]:
                self.design_canvas.delete(line_item)
            del self.connection_lines[connection_key]
        
        # 计算连接点位置 - 遵循流程图规范（左上角坐标系）
        # 起始节点：从输出连接点出线（节点下方中央）
        start_x = from_node.position.x + from_node.width//2
        start_y = from_node.position.y + from_node.height
        
        # 根据连接点类型调整起始位置
        if self.connecting_from_point == "true":
            start_x = from_node.position.x + from_node.width//2 - 15
        elif self.connecting_from_point == "false":
            start_x = from_node.position.x + from_node.width//2 + 15
        
        # 目标节点：到输入连接点进线（节点上方中央）
        end_x = to_node.position.x + to_node.width//2
        end_y = to_node.position.y
        
        # 收集所有需要避开的节点
        obstacles = []
        for node_id, node in self.current_flowchart.nodes.items():
            bounds = self.get_node_bounds(node)
            bounds['node_id'] = node_id
            bounds['is_start'] = (node_id == from_node_id)
            bounds['is_end'] = (node_id == to_node_id)
            obstacles.append(bounds)
        
        # 使用新的智能路径算法
        try:
            from flowchart_pathfinding import create_beautified_path
            
            connection_type = "normal"
            if self.connecting_from_point in ["true", "false"]:
                connection_type = f"conditional_{self.connecting_from_point}"
            
            path_points = create_beautified_path(
                start_x, start_y, end_x, end_y,
                obstacles, connection_type
            )
        except Exception as e:
            print(f"使用新算法失败: {e}")
            # 如果新算法失败，回退到旧算法
            path_points = self.find_clear_path(start_x, start_y, end_x, end_y, from_node_id, to_node_id)
        
        # 存储线段
        line_items = []
        
        # 确定线段颜色（条件分支使用不同颜色）
        line_color = "#2E3440"  # 默认深灰色
        if self.connecting_from_point == "true":
            line_color = "#5E81AC"  # 蓝色（True分支）
        elif self.connecting_from_point == "false":
            line_color = "#BF616A"  # 红色（False分支）
        
        # 使用圆角连接绘制
        segments = self.create_rounded_path_segments(path_points)
        line_items = self.draw_rounded_connection(segments, line_color, width=3, arrow=True)
        
        print(f"连接线创建完成: 共{len(line_items)}个线段")
        
        # 保存连接线
        self.connection_lines[connection_key] = line_items
    
    def update_connections_for_node(self, node_id):
        """更新与指定节点相关的所有连接线"""
        # 找到所有与该节点相关的连接
        connections_to_update = []
        for connection in self.current_flowchart.connections:
            if (connection.from_point.node_id == node_id or 
                connection.to_point.node_id == node_id):
                connections_to_update.append(connection)
        
        # 重新绘制这些连接线
        for connection in connections_to_update:
            self.draw_permanent_connection_line(
                connection.from_point.node_id,
                connection.to_point.node_id
            )
    
    def cancel_connection(self):
        """取消连接"""
        print(f"取消连接: temp_lines={len(self.temp_line_segments)}, connecting_from={self.connecting_from}")
        
        # 清除临时连接线
        self.clear_temp_connection_line()
        
        # 重置连接状态
        self.connecting_from = None
        self.connecting_from_point = None
        self.connection_start_pos = None
        
        print("连接已取消")
    
    
    def edit_node_properties(self, node_id):
        """编辑节点属性"""
        # 这里可以打开一个属性编辑对话框
        node = self.current_flowchart.nodes.get(node_id)
        if node:
            print(f"编辑节点: {node.name} ({node_id})")
            # TODO: 实现属性编辑对话框
    
    def toggle_bezier_curves(self):
        """切换贝塞尔曲线（圆角）效果"""
        self.enable_bezier_curves = not self.enable_bezier_curves
        self.bezier_button.configure(
            text=f"圆角: {'开' if self.enable_bezier_curves else '关'}"
        )
        
        # 重新绘制所有连接线
        self.redraw_all_connections()
    
    def redraw_all_connections(self):
        """重新绘制所有连接线"""
        # 保存当前连接信息
        connections_to_redraw = []
        for connection in self.current_flowchart.connections:
            connections_to_redraw.append({
                'from_id': connection.from_point.node_id,
                'to_id': connection.to_point.node_id,
                'from_type': connection.from_point.point_type,
                'to_type': connection.to_point.point_type
            })
        
        # 清除所有连接线
        for line_items in self.connection_lines.values():
            for item in line_items:
                self.design_canvas.delete(item)
        self.connection_lines.clear()
        
        # 重新绘制连接线
        for conn_info in connections_to_redraw:
            # 临时设置连接点类型
            old_from_point = self.connecting_from_point
            self.connecting_from_point = conn_info['from_type']
            
            self.draw_permanent_connection_line(
                conn_info['from_id'],
                conn_info['to_id']
            )
            
            # 恢复原值
            self.connecting_from_point = old_from_point
    
    def clear_canvas(self):
        """清空画布"""
        self.design_canvas.delete("all")
        self.current_flowchart.nodes.clear()
        self.current_flowchart.connections.clear()
        self.canvas_nodes.clear()
        self.node_canvas_items.clear()
        self.connection_lines.clear()  # 清空连接线映射
        
        # 清除连接状态
        self.cancel_connection()
    
    def save_flowchart(self):
        """保存流程图"""
        # TODO: 实现保存功能
        print("保存流程图")
    
    def load_flowchart(self):
        """加载流程图"""
        # TODO: 实现加载功能
        print("加载流程图")
    
    def show_debug_info(self):
        """显示调试信息"""
        print("=== 完整调试信息 ===")
        print(f"流程图中的节点数量: {len(self.current_flowchart.nodes)}")
        for node_id, node in self.current_flowchart.nodes.items():
            print(f"  节点 {node_id}: {node.name} 位置({node.position.x}, {node.position.y})")
        
        print(f"连接数量: {len(self.current_flowchart.connections)}")
        for i, conn in enumerate(self.current_flowchart.connections):
            print(f"  连接{i+1}: {conn.from_point.node_id} -> {conn.to_point.node_id}")
        
        print(f"Canvas节点映射: {len(self.canvas_nodes)} 个映射")
        for item_id, node_id in self.canvas_nodes.items():
            print(f"  Canvas item {item_id} -> 节点 {node_id}")
        
        print(f"节点Canvas元素映射: {len(self.node_canvas_items)} 个节点")
        for node_id, items in self.node_canvas_items.items():
            print(f"  节点 {node_id} -> Canvas items {items}")
        
        # 获取画布上的所有元素
        all_canvas_items = self.design_canvas.find_all()
        print(f"画布上的所有元素: {len(all_canvas_items)} 个")
        print("======================")
    
    def fix_data_sync(self):
        """修复数据同步问题"""
        print("=== 开始修复数据同步 ===")
        
        # 清理无效的映射
        valid_canvas_items = set(self.design_canvas.find_all())
        invalid_items = []
        
        for item_id in list(self.canvas_nodes.keys()):
            if item_id not in valid_canvas_items:
                invalid_items.append(item_id)
        
        for item_id in invalid_items:
            node_id = self.canvas_nodes.pop(item_id, None)
            print(f"移除无效映射: Canvas item {item_id} -> 节点 {node_id}")
        
        # 检查节点数据完整性
        canvas_node_ids = set(self.canvas_nodes.values())
        flowchart_node_ids = set(self.current_flowchart.nodes.keys())
        
        missing_in_flowchart = canvas_node_ids - flowchart_node_ids
        missing_in_canvas = flowchart_node_ids - canvas_node_ids
        
        print(f"Canvas中存在但流程图中缺失的节点: {missing_in_flowchart}")
        print(f"流程图中存在但Canvas中缺失的节点: {missing_in_canvas}")
        
        # 清理不一致的数据
        for node_id in missing_in_canvas:
            # 移除流程图中的孤立节点
            if node_id in self.current_flowchart.nodes:
                del self.current_flowchart.nodes[node_id]
                print(f"移除流程图中的孤立节点: {node_id}")
        
        for node_id in missing_in_flowchart:
            # 这些节点在Canvas中存在但流程图中缺失，可能需要重建
            print(f"警告: 节点 {node_id} 在Canvas中存在但数据结构中缺失")
        
        # 清理失效的连接
        valid_connections = []
        for conn in self.current_flowchart.connections:
            if (conn.from_point.node_id in self.current_flowchart.nodes and 
                conn.to_point.node_id in self.current_flowchart.nodes):
                valid_connections.append(conn)
            else:
                print(f"移除无效连接: {conn.from_point.node_id} -> {conn.to_point.node_id}")
        
        self.current_flowchart.connections = valid_connections
        
        print("数据同步修复完成")
        print("======================")
        
    def on_closing(self):
        """处理窗口关闭事件"""
        if self.window:
            self.window.destroy()
            self.window = None
    
    def create_rounded_path_segments(self, path_points):
        """
        将路径点转换为带圆角的线段
        
        Args:
            path_points: 路径点列表
            
        Returns:
            包含直线和曲线段的列表
        """
        if len(path_points) < 3 or not self.enable_bezier_curves:
            # 点数不足或禁用贝塞尔曲线时，返回直线段
            return [(path_points[i], path_points[i+1], "line") 
                    for i in range(len(path_points)-1)]
        
        segments = []
        
        for i in range(len(path_points) - 2):
            p1 = path_points[i]
            p2 = path_points[i + 1]
            p3 = path_points[i + 2]
            
            # 计算两条线段的方向
            dx1, dy1 = p2[0] - p1[0], p2[1] - p1[1]
            dx2, dy2 = p3[0] - p2[0], p3[1] - p2[1]
            
            # 检查是否需要圆角（不是直线）
            if (dx1 * dy2 - dy1 * dx2) != 0:  # 不共线
                # 计算圆角的起点和终点
                len1 = math.sqrt(dx1 * dx1 + dy1 * dy1)
                len2 = math.sqrt(dx2 * dx2 + dy2 * dy2)
                
                if len1 > 0 and len2 > 0:
                    # 确保圆角半径不超过线段长度的一半
                    radius = min(self.corner_radius, len1 / 2, len2 / 2)
                    
                    # 计算圆角起点（在第一条线段上）
                    t1 = 1 - radius / len1
                    corner_start = (
                        p1[0] + t1 * dx1,
                        p1[1] + t1 * dy1
                    )
                    
                    # 计算圆角终点（在第二条线段上）
                    t2 = radius / len2
                    corner_end = (
                        p2[0] + t2 * dx2,
                        p2[1] + t2 * dy2
                    )
                    
                    # 添加第一条线段（到圆角起点）
                    if i == 0:
                        segments.append((p1, corner_start, "line"))
                    
                    # 添加圆角（使用贝塞尔曲线）
                    segments.append((corner_start, p2, corner_end, "curve"))
                    
                    # 如果是最后一个转角，添加最后一条线段
                    if i == len(path_points) - 3:
                        segments.append((corner_end, p3, "line"))
                else:
                    # 长度为0的情况，使用直线
                    if i == 0:
                        segments.append((p1, p2, "line"))
                    if i == len(path_points) - 3:
                        segments.append((p2, p3, "line"))
            else:
                # 共线，使用直线
                if i == 0:
                    segments.append((p1, p2, "line"))
                if i == len(path_points) - 3:
                    segments.append((p2, p3, "line"))
        
        # 如果只有两个点，添加直线
        if len(path_points) == 2:
            segments.append((path_points[0], path_points[1], "line"))
        
        return segments
    
    def draw_rounded_connection(self, segments, color="#2E3440", width=3, arrow=False):
        """
        绘制带圆角的连接线
        
        Args:
            segments: 线段列表
            color: 线条颜色
            width: 线条宽度
            arrow: 是否在最后添加箭头
            
        Returns:
            创建的canvas项目列表
        """
        items = []
        
        for i, segment in enumerate(segments):
            is_last = (i == len(segments) - 1)
            
            if segment[2] == "line":
                # 绘制直线
                line_args = {
                    "width": width,
                    "fill": color,
                    "capstyle": tk.ROUND,
                    "joinstyle": tk.ROUND
                }
                
                if is_last and arrow:
                    line_args["arrow"] = tk.LAST
                    line_args["arrowshape"] = (16, 20, 6)
                
                item = self.design_canvas.create_line(
                    segment[0][0], segment[0][1],
                    segment[1][0], segment[1][1],
                    **line_args
                )
                items.append(item)
                
            elif segment[2] == "curve":
                # 绘制贝塞尔曲线（使用多个小线段近似）
                start, control, end = segment[0], segment[1], segment[2]
                
                # 生成贝塞尔曲线上的点
                curve_points = []
                steps = 10
                for t in range(steps + 1):
                    t_norm = t / steps
                    # 二次贝塞尔曲线公式
                    x = (1-t_norm)**2 * start[0] + 2*(1-t_norm)*t_norm * control[0] + t_norm**2 * end[0]
                    y = (1-t_norm)**2 * start[1] + 2*(1-t_norm)*t_norm * control[1] + t_norm**2 * end[1]
                    curve_points.append((x, y))
                
                # 绘制曲线段
                for j in range(len(curve_points) - 1):
                    line_args = {
                        "width": width,
                        "fill": color,
                        "capstyle": tk.ROUND,
                        "joinstyle": tk.ROUND
                    }
                    
                    # 最后一个段落添加箭头
                    if is_last and arrow and j == len(curve_points) - 2:
                        line_args["arrow"] = tk.LAST
                        line_args["arrowshape"] = (16, 20, 6)
                    
                    item = self.design_canvas.create_line(
                        curve_points[j][0], curve_points[j][1],
                        curve_points[j+1][0], curve_points[j+1][1],
                        **line_args
                    )
                    items.append(item)
        
        return items