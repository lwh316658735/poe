# -*- coding: utf-8 -*-
"""TaskEditor 的分组界面职责。"""

import tkinter as tk


class StepListInteractionsMixin:
    def setup_drag_and_drop(self):
        """设置拖动排序功能"""
        self.drag_data = {
            'source': None, 
            'target': None, 
            'start_x': 0, 
            'start_y': 0, 
            'is_dragging': False,
            'min_drag_distance': 5  # 最小拖动距离
        }
        
        # 绑定鼠标事件
        self.exec_tree.bind('<Button-1>', self.on_drag_start)
        self.exec_tree.bind('<B1-Motion>', self.on_drag_motion)
        self.exec_tree.bind('<ButtonRelease-1>', self.on_drag_release)
    
    def on_drag_start(self, event):
        """开始拖动或处理折叠点击"""
        # 获取点击的项目
        item = self.exec_tree.identify_row(event.y)
        if item:
            # 检查是否点击了折叠指示符
            if self.handle_collapse_click(item, event.x):
                return  # 处理了折叠点击，不执行拖拽
                
            self.drag_data['source'] = item
            self.drag_data['start_x'] = event.x
            self.drag_data['start_y'] = event.y
            self.drag_data['is_dragging'] = False
    
    def on_drag_motion(self, event):
        """拖动过程中"""
        if self.drag_data['source']:
            # 计算移动距离
            dx = abs(event.x - self.drag_data['start_x'])
            dy = abs(event.y - self.drag_data['start_y'])
            
            # 只有移动距离超过最小值才开始真正的拖动
            if not self.drag_data['is_dragging'] and (dx > self.drag_data['min_drag_distance'] or dy > self.drag_data['min_drag_distance']):
                self.drag_data['is_dragging'] = True
                self.exec_tree.configure(cursor="hand2")
            
            if self.drag_data['is_dragging']:
                # 获取当前悬停的项目
                item = self.exec_tree.identify_row(event.y)
                if item and item != self.drag_data['source']:
                    self.drag_data['target'] = item
    
    def on_drag_release(self, event):
        """释放拖动"""
        try:
            if self.drag_data['source'] and self.drag_data['target']:
                source_item = self.drag_data['source']
                target_item = self.drag_data['target']
                
                # 获取源和目标的步骤编号
                source_step_num = int(self.exec_tree.item(source_item)['values'][1])  # 步骤列现在是第2列
                target_step_num = int(self.exec_tree.item(target_item)['values'][1])  # 步骤列现在是第2列
                
                # 找到对应的步骤索引
                source_index = None
                target_index = None
                
                for i, step in enumerate(self.execution_steps):
                    step_info = self.get_step_info(step)
                    if step_info['step'] == source_step_num:
                        source_index = i
                    if step_info['step'] == target_step_num:
                        target_index = i
                
                if source_index is not None and target_index is not None and source_index != target_index:
                    # 执行移动操作
                    self.move_step(source_index, target_index)
                    
        except (ValueError, IndexError, KeyError) as exc:
            print(f"移动步骤失败: {exc}")
        finally:
            # 重置拖动状态
            self.drag_data = {
                'source': None, 
                'target': None, 
                'start_x': 0, 
                'start_y': 0, 
                'is_dragging': False,
                'min_drag_distance': 5
            }
            self.exec_tree.configure(cursor="")
    
    def move_step(self, from_index, to_index):
        """移动步骤"""
        if from_index == to_index:
            return
        
        # 获取要移动的步骤
        step_to_move = self.execution_steps.pop(from_index)
        
        # 插入到新位置
        self.execution_steps.insert(to_index, step_to_move)
        
        # 重新编号所有步骤
        for i, step in enumerate(self.execution_steps):
            self.update_step_info(step, step_num=i + 1)
        
        # 刷新显示
        self.refresh_execution_list()
        
        # 选中移动后的项目
        try:
            # 找到移动后的步骤在Treeview中的位置
            for item in self.exec_tree.get_children():
                if int(self.exec_tree.item(item)['values'][1]) == to_index + 1:
                    self.exec_tree.selection_set(item)
                    self.exec_tree.focus(item)
                    break
        except (IndexError, KeyError, tk.TclError, TypeError, ValueError) as exc:
            print(f"恢复移动后步骤选择失败: {exc}")
            
        self.update_status(f"已移动步骤到位置 {to_index + 1}")
    
