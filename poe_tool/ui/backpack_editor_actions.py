# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

import tkinter as tk
from tkinter import messagebox


class BackpackEditorActionsMixin:
    def delete_backpack_positions(self):
        """删除所有背包位置步骤"""
        if not self.execution_steps:
            self.update_status("执行列表为空")
            return
        
        # 统计背包位置步骤数量
        backpack_steps = []
        for i, step in enumerate(self.execution_steps):
            step_info = self.get_step_info(step)
            if step_info.get('type') == 'backpack_position':
                backpack_steps.append(i)
        
        if not backpack_steps:
            self.update_status("没有找到背包位置步骤")
            return
        
        # 确认删除
        result = messagebox.askyesno(
            "确认删除", 
            f"确定要删除所有 {len(backpack_steps)} 个背包位置步骤吗？",
            parent=self.edit_window
        )
        
        if not result:
            return
        
        # 从后往前删除，避免索引变化
        for i in reversed(backpack_steps):
            del self.execution_steps[i]
        
        # 重新编号步骤
        for i, step in enumerate(self.execution_steps):
            self.update_step_info(step, step_num=i + 1)
        
        # 更新计数器
        self.step_counter = len(self.execution_steps)
        
        # 刷新显示
        self.refresh_execution_list()
        self.update_status(f"已删除 {len(backpack_steps)} 个背包位置步骤")
    
    def delete_selected_backpack_positions(self):
        """删除选中的背包位置步骤"""
        selection = self.exec_tree.selection()
        if not selection:
            self.update_status("请先选择要删除的步骤")
            return
        
        # 获取选中步骤的索引
        selected_indices = []
        backpack_indices = []
        
        for item in selection:
            step_num = int(self.exec_tree.item(item)['values'][1])  # 步骤列现在是第2列
            # 找到对应的步骤索引
            for i, step in enumerate(self.execution_steps):
                step_info = self.get_step_info(step)
                if step_info['step'] == step_num:
                    selected_indices.append(i)
                    if step_info.get('type') == 'backpack_position':
                        backpack_indices.append(i)
                    break
        
        if not backpack_indices:
            self.update_status("选中的步骤中没有背包位置步骤")
            return
        
        # 确认删除
        result = messagebox.askyesno(
            "确认删除", 
            f"确定要删除选中的 {len(backpack_indices)} 个背包位置步骤吗？",
            parent=self.edit_window
        )
        
        if not result:
            return
        
        # 从后往前删除，避免索引变化
        for i in reversed(sorted(backpack_indices)):
            del self.execution_steps[i]
        
        # 重新编号步骤
        for i, step in enumerate(self.execution_steps):
            self.update_step_info(step, step_num=i + 1)
        
        # 更新计数器
        self.step_counter = len(self.execution_steps)
        
        # 刷新显示
        self.refresh_execution_list()
        self.update_status(f"已删除 {len(backpack_indices)} 个背包位置步骤")
    
    def get_collect_hotkey_display(self):
        """获取采集快捷键的显示文本"""
        try:
            # 从主程序的应用设置中获取采集快捷键
            if hasattr(self, 'task_manager') and hasattr(self.task_manager, 'app_settings'):
                collect_hotkey = self.task_manager.app_settings.get('collect_hotkey', '')
                if collect_hotkey:
                    return collect_hotkey.upper()
            return None
        except Exception as e:
            return None
    
    def start_mouse_coordinate_update(self):
        """启动鼠标坐标实时更新"""
        # 延迟100毫秒后开始更新，确保窗口完全加载
        if hasattr(self, 'edit_window'):
            self.edit_window.after(100, self.update_mouse_coordinates)
    
    def update_mouse_coordinates(self):
        """更新当前鼠标坐标显示（相对于游戏窗口客户区）"""
        try:
            # 检查必要的属性是否存在
            if not hasattr(self, 'current_mouse_coord_var'):
                return
                
            # 获取鼠标位置
            screen_x, screen_y = self.task_manager.input_backend.position()
            
            coord_text = "(无窗口)"
            
            if (hasattr(self, 'task_manager') and 
                hasattr(self.task_manager, 'window_manager') and 
                self.task_manager.window_manager):
                
                window_manager = self.task_manager.window_manager
                
                # 确保找到POE窗口
                if not window_manager.poe_hwnd:
                    window_manager.find_poe_window()
                
                if window_manager.poe_hwnd:
                    try:
                        # 获取窗口客户区位置（与主页面相同的方法）
                        client_rect = window_manager.get_client_rect(window_manager.poe_hwnd)
                        if client_rect:
                            client_x, client_y, client_width, client_height = client_rect
                            
                            # 计算相对于客户区的坐标
                            relative_x = screen_x - client_x
                            relative_y = screen_y - client_y
                            
                            coord_text = f"({relative_x}, {relative_y})"
                        else:
                            coord_text = "(客户区错误)"
                    except Exception:
                        coord_text = "(计算失败)"
                else:
                    coord_text = "(未找到POE)"
                    
            self.current_mouse_coord_var.set(coord_text)
                
        except Exception:
            if hasattr(self, 'current_mouse_coord_var'):
                self.current_mouse_coord_var.set("(获取失败)")
        
        # 每100毫秒更新一次
        try:
            if hasattr(self, 'edit_window') and self.edit_window and self.edit_window.winfo_exists():
                self.edit_window.after(100, self.update_mouse_coordinates)
        except tk.TclError:
            return  # 窗口已关闭，停止更新
    
