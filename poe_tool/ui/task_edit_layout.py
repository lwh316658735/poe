# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

import tkinter as tk
from tkinter import ttk


class TaskEditLayoutMixin:
    def create_edit_window_content(self):
        """创建编辑窗口内容"""
        # 主框架
        main_frame = ttk.Frame(self.edit_window, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置网格权重
        self.edit_window.columnconfigure(0, weight=1)
        self.edit_window.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=0)  # 左侧固定宽度
        main_frame.columnconfigure(1, weight=1)  # 右侧可扩展
        main_frame.rowconfigure(0, weight=0)     # 顶部任务信息固定高度
        main_frame.rowconfigure(1, weight=1)     # 底部执行列表可扩展
        
        # 左侧功能选择区域
        function_frame = ttk.LabelFrame(main_frame, text="🛠️ 功能选择", padding="10")
        function_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 10), rowspan=2)
        function_frame.configure(width=200)  # 设置固定宽度
        
        # 功能按钮
        ttk.Button(function_frame, text="延迟", command=lambda: self.add_function("delay")).grid(row=0, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="鼠标移动", command=lambda: self.add_function("mouse_move")).grid(row=1, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="鼠标点击", command=lambda: self.add_function("click")).grid(row=2, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="键盘操作", command=lambda: self.add_function("keyboard")).grid(row=3, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="循环块", command=lambda: self.add_function("loop")).grid(row=4, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="洗练物品", command=lambda: self.add_function("reforge_item")).grid(row=5, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="放置物品", command=lambda: self.add_function("place_item")).grid(row=6, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="引用子任务", command=lambda: self.add_function("reference_task")).grid(row=7, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="物品检测", command=lambda: self.add_function("item_detection")).grid(row=8, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="移动单元格", command=lambda: self.add_function("move_cell")).grid(row=9, column=0, pady=2, sticky=(tk.W, tk.E))
        ttk.Button(function_frame, text="移动到背包索引位置", command=lambda: self.add_function("move_to_bag_index")).grid(row=10, column=0, pady=2, sticky=(tk.W, tk.E))
        
        function_frame.columnconfigure(0, weight=1)
        
        # 右侧区域重新布局 - 分为上中下三部分
        right_frame = ttk.Frame(main_frame)
        right_frame.grid(row=0, column=1, rowspan=2, sticky=(tk.W, tk.E, tk.N, tk.S))
        right_frame.columnconfigure(0, weight=1)
        right_frame.columnconfigure(1, weight=1)
        right_frame.rowconfigure(0, weight=0)  # 顶部配置区域
        right_frame.rowconfigure(1, weight=1)  # 中部执行列表
        right_frame.rowconfigure(2, weight=0)  # 底部统计和工具区域
        
        # 顶部配置区域
        config_container = ttk.Frame(right_frame)
        config_container.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        config_container.columnconfigure(0, weight=1)
        config_container.columnconfigure(1, weight=1)
        
        # 左半部分：基本信息
        info_frame = ttk.LabelFrame(config_container, text="📋 基本信息", padding="10")
        info_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        
        # 任务名称
        ttk.Label(info_frame, text="任务名称:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.edit_task_name_var = tk.StringVar(value=self.current_edit_task.name)
        ttk.Entry(info_frame, textvariable=self.edit_task_name_var, width=20).grid(row=0, column=1, padx=(0, 20))
        
        # 循环次数
        ttk.Label(info_frame, text="循环次数:").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
        self.edit_loop_count_var = tk.StringVar(value=str(self.current_edit_task.loop_count))
        ttk.Spinbox(info_frame, from_=1, to=9999, textvariable=self.edit_loop_count_var, width=10).grid(row=0, column=3, padx=(0, 20))
        
        # 间隔时间
        ttk.Label(info_frame, text="间隔时间(毫秒):").grid(row=0, column=4, sticky=tk.W, padx=(0, 5))
        # 将秒转换为毫秒显示
        interval_ms = int(self.current_edit_task.interval * 1000)
        self.edit_interval_var = tk.StringVar(value=str(interval_ms))
        ttk.Spinbox(info_frame, from_=1, to=60000, increment=1, textvariable=self.edit_interval_var, width=10).grid(row=0, column=5)

        # 任务类型
        self.edit_is_subtask_var = tk.BooleanVar(value=self.current_edit_task.is_subtask)
        ttk.Checkbutton(
            info_frame,
            text="设为子任务（只能通过“引用子任务”步骤执行）",
            variable=self.edit_is_subtask_var,
        ).grid(row=1, column=0, columnspan=6, sticky=tk.W, pady=(10, 0))
        
        # 任务描述区域（独立的LabelFrame）
        description_frame = ttk.LabelFrame(info_frame, text="📝 任务描述", padding="10")
        description_frame.grid(row=2, column=0, columnspan=6, sticky=(tk.W, tk.E), pady=(10, 0))
        description_frame.grid_columnconfigure(0, weight=1)
        description_frame.grid_rowconfigure(0, weight=1)
        
        # 多行文本输入框
        self.edit_task_description_text = tk.Text(description_frame, height=3, width=60, 
                                                 font=("Microsoft YaHei", 9), wrap=tk.WORD,
                                                 relief='solid', borderwidth=1)
        self.edit_task_description_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), 
                                            padx=(0, 5), pady=(0, 5))
        
        # 滚动条
        desc_scrollbar = ttk.Scrollbar(description_frame, orient=tk.VERTICAL, 
                                      command=self.edit_task_description_text.yview)
        desc_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S), pady=(0, 5))
        self.edit_task_description_text.configure(yscrollcommand=desc_scrollbar.set)
        
        # 设置初始内容
        current_description = getattr(self.current_edit_task, 'description', '')
        if current_description:
            self.edit_task_description_text.insert(1.0, current_description)
        
        # 描述说明
        desc_info = ttk.Label(description_frame, 
                             text="💡 可输入多行描述，用于记录任务的用途、注意事项等信息", 
                             font=("Microsoft YaHei", 8), foreground="#666666")
        desc_info.grid(row=1, column=0, columnspan=2, pady=(5, 0), sticky=tk.W)
        
        # 分辨率配置区域（独立的LabelFrame）
        resolution_frame = ttk.LabelFrame(info_frame, text="📐 分辨率设置", padding="10")
        resolution_frame.grid(row=3, column=0, columnspan=6, sticky=(tk.W, tk.E), pady=(15, 0))
        resolution_frame.grid_columnconfigure(1, weight=1)
        
        # 分辨率标签和输入框
        ttk.Label(resolution_frame, text="任务分辨率:", font=("Microsoft YaHei", 9)).grid(
            row=0, column=0, sticky=tk.W, padx=(0, 10), pady=(0, 5))
        
        current_resolution = getattr(self.current_edit_task, 'resolution', None) or '未知'
        self.edit_resolution_var = tk.StringVar(value=current_resolution)
        
        # 分辨率输入框和按钮的容器
        resolution_input_frame = ttk.Frame(resolution_frame)
        resolution_input_frame.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=(0, 5))
        resolution_input_frame.grid_columnconfigure(0, weight=1)
        
        resolution_entry = ttk.Entry(resolution_input_frame, textvariable=self.edit_resolution_var, 
                                    width=15, font=("Arial", 9))
        resolution_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 10))
        
        # 获取当前分辨率按钮
        def get_current_resolution():
            current = self.task_manager.window_manager.get_current_resolution_string()
            self.edit_resolution_var.set(current)
            self.update_status(f"已获取当前分辨率: {current}")
            
        get_resolution_btn = ttk.Button(resolution_input_frame, text="获取当前分辨率", 
                                       command=get_current_resolution, width=15)
        get_resolution_btn.grid(row=0, column=1)
        
        # 分辨率说明
        resolution_info = ttk.Label(resolution_frame, 
                                   text="💡 分辨率不匹配时无法启动任务，请确保与游戏窗口分辨率一致", 
                                   font=("Microsoft YaHei", 8), foreground="#666666")
        resolution_info.grid(row=1, column=0, columnspan=2, pady=(8, 0), sticky=tk.W)
        
        # 背包配置区域（独立的LabelFrame）
        inventory_frame = ttk.LabelFrame(info_frame, text="🎒 背包配置", padding="10")
        inventory_frame.grid(row=4, column=0, columnspan=6, sticky=(tk.W, tk.E), pady=(10, 0))
        inventory_frame.grid_columnconfigure(1, weight=1)
        inventory_frame.grid_columnconfigure(3, weight=1)
        inventory_frame.grid_columnconfigure(5, weight=1)
        
        # 获取背包配置数据
        inventory_config = getattr(self.current_edit_task, 'inventory_config', None)
        if inventory_config:
            # 确保所有值都在合理范围内，如果不合理则使用默认值
            cell_size = inventory_config.cell_size if (20 <= inventory_config.cell_size <= 100) else 30
            width = inventory_config.width if (1 <= inventory_config.width <= 20) else 12
            height = inventory_config.height if (1 <= inventory_config.height <= 20) else 5
            first_slot_x = getattr(inventory_config, 'first_slot_x', -1)
            first_slot_y = getattr(inventory_config, 'first_slot_y', -1)
        else:
            cell_size, width, height = 30, 12, 5
            first_slot_x, first_slot_y = -1, -1
        
        # 每格大小
        ttk.Label(inventory_frame, text="每格大小(像素):", font=("Microsoft YaHei", 9)).grid(
            row=0, column=0, sticky=tk.W, padx=(0, 10), pady=(0, 5))
        self.edit_cell_size_var = tk.StringVar(value=str(cell_size))
        self.edit_cell_size_var.trace_add('write', lambda *args: (self.update_bag_preview(), self.update_start_position_label()))
        cell_size_spinbox = ttk.Spinbox(inventory_frame, from_=20, to=100, increment=5, 
                                       textvariable=self.edit_cell_size_var, width=10, 
                                       font=("Arial", 9))
        cell_size_spinbox.grid(row=0, column=1, sticky=tk.W, padx=(0, 20), pady=(0, 5))
        
        # 横向格子数
        ttk.Label(inventory_frame, text="横向格子数:", font=("Microsoft YaHei", 9)).grid(
            row=0, column=2, sticky=tk.W, padx=(0, 10), pady=(0, 5))
        self.edit_bag_width_var = tk.StringVar(value=str(width))
        self.edit_bag_width_var.trace_add('write', lambda *args: (self.update_bag_preview(), self.update_start_position_label()))
        width_spinbox = ttk.Spinbox(inventory_frame, from_=1, to=20, increment=1, 
                                   textvariable=self.edit_bag_width_var, width=10, 
                                   font=("Arial", 9))
        width_spinbox.grid(row=0, column=3, sticky=tk.W, padx=(0, 20), pady=(0, 5))
        
        # 竖向格子数
        ttk.Label(inventory_frame, text="竖向格子数:", font=("Microsoft YaHei", 9)).grid(
            row=0, column=4, sticky=tk.W, padx=(0, 10), pady=(0, 5))
        self.edit_bag_height_var = tk.StringVar(value=str(height))
        self.edit_bag_height_var.trace_add('write', lambda *args: (self.update_bag_preview(), self.update_start_position_label()))
        height_spinbox = ttk.Spinbox(inventory_frame, from_=1, to=20, increment=1, 
                                    textvariable=self.edit_bag_height_var, width=10, 
                                    font=("Arial", 9))
        height_spinbox.grid(row=0, column=5, sticky=tk.W, pady=(0, 5))
        
        # 背包第一格位置设置（美化版）
        coord_frame = ttk.LabelFrame(inventory_frame, text="📍 背包第一格坐标", padding="8")
        coord_frame.grid(row=1, column=0, columnspan=6, sticky=(tk.W, tk.E), pady=(8, 0))
        coord_frame.grid_columnconfigure(1, weight=1)
        coord_frame.grid_columnconfigure(3, weight=1)
        coord_frame.grid_columnconfigure(5, weight=1)
        
        # X坐标设置
        ttk.Label(coord_frame, text="X坐标:", font=("Microsoft YaHei", 9, "bold")).grid(
            row=0, column=0, sticky=tk.W, padx=(0, 8), pady=(0, 5))
        self.edit_first_slot_x_var = tk.StringVar(value=str(first_slot_x))
        first_slot_x_entry = ttk.Entry(coord_frame, textvariable=self.edit_first_slot_x_var, 
                                      width=12, font=("Arial", 10), justify='center')
        first_slot_x_entry.grid(row=0, column=1, sticky=tk.W, padx=(0, 15), pady=(0, 5))
        
        # Y坐标设置
        ttk.Label(coord_frame, text="Y坐标:", font=("Microsoft YaHei", 9, "bold")).grid(
            row=0, column=2, sticky=tk.W, padx=(0, 8), pady=(0, 5))
        self.edit_first_slot_y_var = tk.StringVar(value=str(first_slot_y))
        first_slot_y_entry = ttk.Entry(coord_frame, textvariable=self.edit_first_slot_y_var, 
                                      width=12, font=("Arial", 10), justify='center')
        first_slot_y_entry.grid(row=0, column=3, sticky=tk.W, padx=(0, 15), pady=(0, 5))
        
        # 当前鼠标坐标显示
        ttk.Label(coord_frame, text="当前鼠标:", font=("Microsoft YaHei", 9, "bold")).grid(
            row=0, column=4, sticky=tk.W, padx=(0, 8), pady=(0, 5))
        self.current_mouse_coord_var = tk.StringVar(value="(0, 0)")
        current_coord_label = ttk.Label(coord_frame, textvariable=self.current_mouse_coord_var, 
                                       font=("Arial", 10, "bold"), foreground="#2E86AB")
        current_coord_label.grid(row=0, column=5, sticky=tk.W, pady=(0, 5))
        
        # 快捷键提示
        hotkey_tip_frame = ttk.Frame(coord_frame)
        hotkey_tip_frame.grid(row=1, column=0, columnspan=6, sticky=(tk.W, tk.E), pady=(8, 0))
        
        # 获取当前设置的采集快捷键
        collect_hotkey = self.get_collect_hotkey_display()
        
        ttk.Label(hotkey_tip_frame, text="💡 快捷键提示:", font=("Microsoft YaHei", 9, "bold"), 
                 foreground="#FF6B35").grid(row=0, column=0, sticky=tk.W, padx=(0, 8))
        
        if collect_hotkey:
            tip_text = f"按 {collect_hotkey} 快速设置当前鼠标位置为背包第一格坐标"
        else:
            tip_text = "请先在设置页面配置采集快捷键，然后可快速设置坐标"
        
        ttk.Label(hotkey_tip_frame, text=tip_text, font=("Microsoft YaHei", 9), 
                 foreground="#2E86AB").grid(row=0, column=1, sticky=tk.W)
        
        # 启动鼠标坐标更新
        self.start_mouse_coordinate_update()
        

        
        # 背包配置说明
        config_info = ttk.Label(inventory_frame, 
                               text="💡 背包配置影响背包位置步骤的计算，第一格坐标为背包左上角格子的POE坐标", 
                               font=("Microsoft YaHei", 8), foreground="#666666")
        config_info.grid(row=2, column=0, columnspan=6, pady=(8, 0), sticky=tk.W)
        
        # 右半部分：快捷工具和预览
        tools_frame = ttk.LabelFrame(config_container, text="🔧 快捷工具", padding="10")
        tools_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(5, 0))
        tools_frame.columnconfigure(0, weight=1)
        tools_frame.columnconfigure(1, weight=1)
        

        
        # 背包预览区域
        preview_frame = ttk.LabelFrame(tools_frame, text="🎒 背包预览", padding="8")
        preview_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        preview_frame.columnconfigure(0, weight=1)
        
        # 背包预览画布
        self.bag_preview_canvas = tk.Canvas(preview_frame, width=240, height=100, 
                                           bg='white', relief='solid', borderwidth=1)
        self.bag_preview_canvas.grid(row=0, column=0, pady=(0, 5))
        
        # 预览说明
        preview_info = ttk.Label(preview_frame, 
                               text="💡 点击格子设置背包操作起始位置，选中的格子会高亮显示", 
                               font=("Microsoft YaHei", 8), foreground="#666666")
        preview_info.grid(row=1, column=0, sticky=tk.W)
        
        # 当前选中位置显示和重置按钮
        position_control_frame = ttk.Frame(preview_frame)
        position_control_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(5, 0))
        position_control_frame.columnconfigure(0, weight=1)
        
        self.start_position_label = ttk.Label(position_control_frame, 
                                            text="当前起始位置: 未设置", 
                                            font=("Microsoft YaHei", 9, "bold"), 
                                            foreground="#2E7D32")
        self.start_position_label.grid(row=0, column=0, sticky=tk.W)
        
        # 重置起始位置按钮
        reset_btn = ttk.Button(position_control_frame, text="重置", 
                              command=self.reset_start_position, width=8)
        reset_btn.grid(row=0, column=1, sticky=tk.E, padx=(10, 0))
        
        # 绑定画布点击事件
        self.bag_preview_canvas.bind('<Button-1>', self.on_bag_preview_click)
        
        # 任务统计区域
        stats_frame = ttk.LabelFrame(tools_frame, text="📊 任务统计", padding="8")
        stats_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))
        stats_frame.columnconfigure(0, weight=1)
        stats_frame.columnconfigure(1, weight=1)
        
        # 统计标签
        self.stats_steps_label = ttk.Label(stats_frame, text="总步骤: 0", font=("Microsoft YaHei", 9))
        self.stats_steps_label.grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        
        self.stats_delays_label = ttk.Label(stats_frame, text="延迟步骤: 0", font=("Microsoft YaHei", 9))
        self.stats_delays_label.grid(row=0, column=1, sticky=tk.W)
        
        self.stats_clicks_label = ttk.Label(stats_frame, text="点击步骤: 0", font=("Microsoft YaHei", 9))
        self.stats_clicks_label.grid(row=1, column=0, sticky=tk.W, padx=(0, 10))
        
        self.stats_loops_label = ttk.Label(stats_frame, text="循环步骤: 0", font=("Microsoft YaHei", 9))
        self.stats_loops_label.grid(row=1, column=1, sticky=tk.W)

        self.stats_detection_label = ttk.Label(
            stats_frame,
            text="物品检测块: 0",
            font=("Microsoft YaHei", 9),
        )
        self.stats_detection_label.grid(row=2, column=0, sticky=tk.W, padx=(0, 10))
        
        # 中部：执行列表
        exec_frame = ttk.LabelFrame(right_frame, text="📋 执行列表", padding="10")
        exec_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        exec_frame.columnconfigure(0, weight=1)
        exec_frame.rowconfigure(0, weight=1)
        
        # 创建Treeview显示执行列表
        exec_columns = ('激活', '步骤', '描述')
        self.exec_tree = ttk.Treeview(exec_frame, columns=exec_columns, show='headings', height=15)
        
        # 设置列标题和宽度
        self.exec_tree.heading('激活', text='激活')
        self.exec_tree.heading('步骤', text='步骤')
        self.exec_tree.heading('描述', text='描述')
        
        self.exec_tree.column('激活', width=50, minwidth=50, anchor='center', stretch=False)
        self.exec_tree.column('步骤', width=60, minwidth=60, anchor='center', stretch=False)
        self.exec_tree.column('描述', width=650, minwidth=240, anchor='w', stretch=True)
        
        self.exec_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置灰色样式标签
        self.exec_tree.tag_configure('disabled', foreground='gray')
        
        # 绑定双击编辑事件
        self.exec_tree.bind('<Double-1>', self.edit_execution_step)
        
        # 绑定右键菜单事件
        self.exec_tree.bind('<Button-3>', self.show_context_menu)
        
        # 绑定键盘快捷键
        self.exec_tree.bind('<Control-c>', self.on_copy_shortcut)
        self.exec_tree.bind('<Control-v>', self.on_paste_shortcut)
        
        # 绑定拖动排序事件
        self.setup_drag_and_drop()
        
        # 滚动条
        exec_scrollbar = ttk.Scrollbar(exec_frame, orient=tk.VERTICAL, command=self.exec_tree.yview)
        exec_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.exec_tree.configure(yscrollcommand=exec_scrollbar.set)
        
        # 底部：操作工具区域
        bottom_tools_frame = ttk.LabelFrame(right_frame, text="🛠️ 批量操作", padding="10")
        bottom_tools_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        bottom_tools_frame.columnconfigure(0, weight=1)
        bottom_tools_frame.columnconfigure(1, weight=1)
        
        # 左侧批量操作按钮
        batch_frame = ttk.Frame(bottom_tools_frame)
        batch_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 10))
        
        ttk.Button(batch_frame, text="清空列表", command=self.clear_function_list, width=12).grid(row=0, column=0, padx=2)
        ttk.Button(batch_frame, text="批量修改延迟", command=self.batch_edit_delays, width=12).grid(row=0, column=1, padx=2)
        ttk.Button(batch_frame, text="批量添加延迟", command=self.batch_add_delays, width=12).grid(row=0, column=2, padx=2)
        
        # 右侧保存和关闭按钮
        action_frame = ttk.Frame(bottom_tools_frame)
        action_frame.grid(row=0, column=1, sticky=(tk.E))
        
        ttk.Button(action_frame, text="💾 保存任务", command=self.save_current_task, width=12).grid(row=0, column=0, padx=5)
        ttk.Button(action_frame, text="❌ 关闭", command=self.edit_window.destroy, width=12).grid(row=0, column=1, padx=5)
        
        # 最底部按钮区域（保持原有的全局按钮）
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, columnspan=2, pady=(10, 0))
        
        # 初始化执行步骤列表
        self.execution_steps = self.current_edit_task.execution_steps.copy() if self.current_edit_task.execution_steps else []
        self.step_counter = len(self.execution_steps)
        
        # 加载现有的执行步骤
        self.refresh_execution_list()
        
        # 初始化背包预览
        self.update_bag_preview()
        
        # 更新起始位置标签显示
        self.update_start_position_label()
        
        # 更新统计信息
        self.update_task_statistics()
    
