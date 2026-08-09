# -*- coding: utf-8 -*-
"""TaskEditor 的分组界面职责。"""

class BackpackEditorToolsMixin:
    def update_bag_preview(self):
        """更新背包预览"""
        if not hasattr(self, 'bag_preview_canvas'):
            return
            
        self.bag_preview_canvas.delete("all")
        cell_size, width, height = self._read_preview_config()
        start_x, start_y, preview_cell_size = self._preview_geometry(
            cell_size, width, height
        )
        for row in range(height):
            for col in range(width):
                self._draw_preview_cell(
                    row, col, height, start_x, start_y, preview_cell_size
                )
        self.preview_params = {
            'start_x': start_x,
            'start_y': start_y,
            'cell_size': preview_cell_size,
            'width': width,
            'height': height,
        }

    def _read_preview_config(self):
        try:
            cell_size = int(self.edit_cell_size_var.get())
            width = int(self.edit_bag_width_var.get())
            height = int(self.edit_bag_height_var.get())
        except (ValueError, AttributeError):
            cell_size, width, height = 30, 12, 5
        return cell_size, width, height

    @staticmethod
    def _preview_geometry(cell_size, width, height):
        canvas_width = 240
        canvas_height = 100
        bag_width = width * cell_size
        bag_height = height * cell_size
        scale_x = canvas_width / bag_width if bag_width > 0 else 1
        scale_y = canvas_height / bag_height if bag_height > 0 else 1
        scale = min(scale_x, scale_y, 1.0)
        preview_cell_size = max(int(cell_size * scale), 8)
        total_width = width * preview_cell_size
        total_height = height * preview_cell_size
        start_x = (canvas_width - total_width) // 2
        start_y = (canvas_height - total_height) // 2
        return start_x, start_y, preview_cell_size

    def _draw_preview_cell(self, row, col, height, start_x, start_y, cell_size):
        x1 = start_x + col * cell_size
        y1 = start_y + row * cell_size
        x2 = x1 + cell_size
        y2 = y1 + cell_size
        selected = getattr(self, "selected_start_position", None) == (row, col)
        self.bag_preview_canvas.create_rectangle(
            x1,
            y1,
            x2,
            y2,
            outline="#2E7D32" if selected else "#cccccc",
            fill="#4CAF50" if selected else "#f8f9fa",
            width=2 if selected else 1,
            tags=f"cell_{row}_{col}",
        )
        if cell_size < 16:
            return
        self.bag_preview_canvas.create_text(
            x1 + cell_size // 2,
            y1 + cell_size // 2,
            text=str(col * height + row + 1),
            font=("Arial", max(8, cell_size // 3), "bold" if selected else "normal"),
            fill="#FFFFFF" if selected else "#666666",
        )
    
    def on_bag_preview_click(self, event):
        """背包预览点击事件 - 设置背包操作起始位置"""
        if not hasattr(self, 'preview_params'):
            return
        
        params = self.preview_params
        
        # 计算点击的格子位置
        rel_x = event.x - params['start_x']
        rel_y = event.y - params['start_y']
        
        if rel_x < 0 or rel_y < 0:
            return
        
        col = rel_x // params['cell_size']
        row = rel_y // params['cell_size']
        
        if col >= params['width'] or row >= params['height']:
            return
        
        # 计算背包位置编号
        position = col * params['height'] + row + 1
        
        # 设置选中的起始位置
        self.selected_start_position = (row, col)
        
        # 更新背包预览显示
        self.update_bag_preview()
        
        # 更新任务的背包起始位置配置
        if hasattr(self, 'current_edit_task') and self.current_edit_task:
            # 更新任务的背包起始位置
            self.current_edit_task.start_position = (row, col)
            
            # 更新起始位置标签显示
            if hasattr(self, 'start_position_label'):
                self.start_position_label.config(text=f"当前起始位置: 第{position}格 (第{row+1}行第{col+1}列)")
            
            self.update_status(f"已设置背包操作起始位置: 第{position}格 (第{row+1}行第{col+1}列)")
        else:
            self.update_status("⚠ 当前没有编辑中的任务")
    
    def update_start_position_label(self):
        """更新起始位置标签显示"""
        if not hasattr(self, 'start_position_label'):
            return
            
        if self.selected_start_position:
            row, col = self.selected_start_position
            try:
                height = int(self.edit_bag_height_var.get())
                position = col * height + row + 1
                self.start_position_label.config(text=f"当前起始位置: 第{position}格 (第{row+1}行第{col+1}列)")
            except (ValueError, AttributeError):
                self.start_position_label.config(text=f"当前起始位置: 第{row+1}行第{col+1}列")
        else:
            self.start_position_label.config(text="当前起始位置: 未设置")
    
    def reset_start_position(self):
        """重置起始位置"""
        self.selected_start_position = None
        
        # 更新任务的起始位置
        if hasattr(self, 'current_edit_task') and self.current_edit_task:
            self.current_edit_task.start_position = None
        
        # 更新显示
        self.update_bag_preview()
        self.update_start_position_label()
        self.update_status("已重置背包操作起始位置")
    
    def update_task_statistics(self):
        """更新任务统计信息"""
        if not hasattr(self, 'stats_steps_label'):
            return
        
        total_steps = len(self.execution_steps)
        delay_steps = 0
        click_steps = 0
        loop_steps = 0
        detection_blocks = 0
        
        for step in self.execution_steps:
            step_info = self.get_step_info(step)
            step_type = step_info.get('type', '')
            
            if step_type == 'delay':
                delay_steps += 1
            elif step_type in ['click', 'mouse_move']:
                click_steps += 1
            elif step_type in ['loop_start', 'loop_end']:
                loop_steps += 1
            elif step_type == 'item_detection':
                detection_blocks += 1
        
        # 更新统计标签
        self.stats_steps_label.config(text=f"总步骤: {total_steps}")
        self.stats_delays_label.config(text=f"延迟步骤: {delay_steps}")
        self.stats_clicks_label.config(text=f"点击步骤: {click_steps}")
        self.stats_loops_label.config(text=f"循环步骤: {loop_steps}")
        if hasattr(self, 'stats_detection_label'):
            self.stats_detection_label.config(text=f"物品检测块: {detection_blocks}")
    
    
    def calculate_bag_position_coordinates(self, position, row, col):
        """计算背包位置的POE坐标"""
        try:
            # 获取背包配置
            cell_size = int(self.edit_cell_size_var.get())
            
            # 检查是否有背包第一格坐标配置
            if not hasattr(self.task_manager, 'item_coordinates') or "背包第一格" not in self.task_manager.item_coordinates:
                return None
            
            first_pos = self.task_manager.item_coordinates["背包第一格"]
            first_poe_x = first_pos.x
            first_poe_y = first_pos.y
            
            # 计算POE坐标（基于第一格的精准位置）
            poe_x = first_poe_x + col * cell_size
            poe_y = first_poe_y + row * cell_size
            
            return {
                'poe_x': poe_x,
                'poe_y': poe_y
            }
        except (ValueError, AttributeError):
            return None
    
