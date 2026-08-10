# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

from tkinter import messagebox


class StepEditActionsMixin:
    def find_matching_block_end_index(self, block_start_index):
        return self.step_model.find_matching_end(block_start_index)

    def find_matching_block_start_index(self, block_end_index):
        return self.step_model.find_matching_start(block_end_index)

    def find_matching_loop_start_index(self, loop_end_index):
        """查找与loop_end匹配的loop_start索引"""
        return self.step_model.find_loop_start(loop_end_index)
    
    def edit_execution_step(self, event):
        """编辑执行步骤"""
        selection = self.exec_tree.selection()
        if not selection:
            return
        
        item = self._focused_selection_item(selection, event)
        values = self.exec_tree.item(item)['values']
        
        # 检查是否点击了激活列
        if event and hasattr(event, 'x'):
            # 获取点击的列
            column = self.exec_tree.identify_column(event.x)
            if column == '#1':  # 激活列
                self.toggle_step_enabled(item)
                return
        
        step_num = int(values[1])  # 步骤列现在是第2列
        
        # 找到对应的步骤
        step_index = None
        for i, step in enumerate(self.execution_steps):
            step_info = self.get_step_info(step)
            if step_info['step'] == step_num:
                step_index = i
                break
        
        if step_index is None:
            return
        
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        step_type = step_info['type']
        
        # 根据步骤类型打开对应的编辑对话框
        if step_type == 'delay':
            self.edit_delay_step(step_index)
        elif step_type == 'mouse_move':
            self.edit_mouse_move_step(step_index)
        elif step_type == 'click':
            self.edit_click_step(step_index)
        elif step_type == 'reforge_item':
            self.edit_reforge_item_step(step_index)
        elif step_type == 'loop_start':
            self.edit_loop_start_step(step_index)
        elif step_type == 'keyboard':
            self.edit_keyboard_step(step_index)
        elif step_type == 'backpack_position':
            self.edit_backpack_position_step(step_index)
        elif step_type == 'move_cell':
            self.edit_move_cell_step(step_index)
        elif step_type == 'move_to_bag_index':
            # 移动到背包索引位置不需要编辑，显示提示
            messagebox.showinfo("提示", "移动到背包索引位置功能无需配置参数")
        elif step_type == 'reference_task':
            self.edit_reference_task_step(step_index)
        elif step_type == 'item_detection':
            self.edit_item_detection_step(step_index)
        elif step_type == 'item_detection_end':
            start_index = self.find_matching_block_start_index(step_index)
            if start_index >= 0:
                self.edit_item_detection_step(start_index)
            else:
                messagebox.showwarning("结构错误", "未找到物品检测块的开始边界")
        else:
            messagebox.showinfo("提示", f"步骤类型 '{step_type}' 暂不支持编辑")
    
    def edit_delay_step(self, step_index):
        """编辑延迟步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_delay = step_info['params']['delay_ms']
        
        # 使用统一的延迟对话框
        dialog_result = self.create_delay_dialog(current_delay)
        if dialog_result is not None:
            # 更新步骤
            self.update_step_info(step, 
                                params=dialog_result['params'], 
                                description=dialog_result['description'])
            
            # 刷新显示
            self.refresh_execution_list()
            self.update_status(f"已修改延迟为 {dialog_result['params']['delay_ms']} 毫秒")
    
    def edit_click_step(self, step_index):
        """编辑点击步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用统一的点击对话框
        result = self.create_click_dialog(current_params)
        
        if result:
            # 更新步骤 - 使用统一的更新方法
            self.update_step_info(self.execution_steps[step_index], 
                                params=result['params'], 
                                description=result['description'])
            self.refresh_execution_list()
            
            click_type = result['params']['click_type']
            self.update_status(f"已修改点击类型为 {click_type}")
            return True
        
        return False
    
    def edit_loop_start_step(self, step_index):
        """编辑循环开始步骤 - 提供两种编辑方式"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 查找对应的loop_end
        loop_end_index = self.find_matching_loop_end_index(step_index)
        
        if loop_end_index != -1:
            # 找到了匹配的loop_end，使用合并的循环块编辑
            result = self.edit_loop_block(step_index, loop_end_index)
            return result
        else:
            # 没有找到匹配的loop_end，使用传统的单独编辑
            result = self.create_loop_start_dialog(current_params)
            
            if result:
                # 更新步骤
                step = self.execution_steps[step_index]
                self.update_step_info(step, params=result['params'], description=result['description'])
                
                self.refresh_execution_list()
                
                count = result['params']['loop_count']
                interval = result['params']['interval']
                count_desc = "无限次" if count == 0 else f"{count}次"
                self.update_status(f"已修改循环设置为 {count_desc}, 间隔 {interval}秒")
                return True
            
            return False
    
    def find_matching_loop_end_index(self, loop_start_index):
        """查找与loop_start匹配的loop_end索引"""
        return self.step_model.find_loop_end(loop_start_index)
    
    def edit_loop_block(self, loop_start_index, loop_end_index):
        """编辑整个循环块"""
        loop_start_step = self.execution_steps[loop_start_index]
        loop_start_info = self.get_step_info(loop_start_step)
        current_params = loop_start_info['params']
        
        # 使用合并的循环对话框进行编辑
        result = self.create_loop_dialog(current_params)
        
        if result:
            # 更新开始循环步骤
            loop_start_params = result['loop_start']['params']
            loop_start_description = result['loop_start']['description']
            
            # 检查是否为ExecutionStep对象还是字典
            loop_start_step = self.execution_steps[loop_start_index]
            if hasattr(loop_start_step, 'params'):
                # ExecutionStep对象，直接修改属性
                loop_start_step.params = loop_start_params
                loop_start_step.description = loop_start_description
            else:
                # 字典格式，使用字典赋值
                self.execution_steps[loop_start_index]['params'] = loop_start_params
                self.execution_steps[loop_start_index]['description'] = loop_start_description
            
            # 更新结束循环步骤描述
            loop_end_step = self.execution_steps[loop_end_index]
            if hasattr(loop_end_step, 'description'):
                # ExecutionStep对象
                loop_end_step.description = result['loop_end']['description']
            else:
                # 字典格式
                self.execution_steps[loop_end_index]['description'] = result['loop_end']['description']
            
            self.refresh_execution_list()
            
            count = loop_start_params['loop_count']
            interval = loop_start_params['interval']
            count_desc = "无限次" if count == 0 else f"{count}次"
            self.update_status(f"已修改循环块设置为 {count_desc}, 间隔 {interval}秒")
            return True
        
        return False
    
    def edit_backpack_position_step(self, step_index):
        """编辑背包位置步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用背包位置对话框进行编辑
        result = self.create_backpack_position_dialog(current_params)
        
        if result:
            # 更新步骤
            if hasattr(step, 'params'):
                # ExecutionStep对象
                step.params = result['params']
                step.description = result['description']
            else:
                # 字典格式
                self.execution_steps[step_index]['params'] = result['params']
                self.execution_steps[step_index]['description'] = result['description']
            
            self.refresh_execution_list()
            
            grid_pos = result['params'].get('grid_position', result['params'].get('position', 1))
            self.update_status(f"已修改背包位置为第{grid_pos}格")
            return True
        
        return False
    
    def edit_move_cell_step(self, step_index):
        """编辑移动单元格步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用移动单元格对话框进行编辑
        result = self.create_move_cell_dialog(current_params)
        
        if result:
            # 更新步骤
            if hasattr(step, 'params'):
                # ExecutionStep对象
                step.params = result['params']
                step.description = result['description']
            else:
                # 字典格式
                self.execution_steps[step_index]['params'] = result['params']
                self.execution_steps[step_index]['description'] = result['description']
            
            self.refresh_execution_list()
            
            rows = result['params']['rows']
            cols = result['params']['cols']
            self.update_status(f"已修改移动单元格为 行{rows:+d} 列{cols:+d}")
            return True
        
        return False
    
    def edit_keyboard_step(self, step_index):
        """编辑键盘操作步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用统一的键盘对话框
        result = self.create_keyboard_dialog(current_params)
        
        if result:
            # 更新步骤 - 使用统一的更新方法
            self.update_step_info(self.execution_steps[step_index], 
                                params=result['params'], 
                                description=result['description'])
            self.refresh_execution_list()
            
            self.update_status(f"已修改键盘操作为 {result['description']}")
            return True
        
        return False
    
    def edit_reference_task_step(self, step_index):
        """编辑引用任务步骤"""
        step = self.execution_steps[step_index]
        step_info = self.get_step_info(step)
        current_params = step_info['params']
        
        # 使用引用任务对话框进行编辑
        result = self.create_reference_task_dialog(current_params)
        
        if result:
            # 更新步骤
            self.update_step_info(self.execution_steps[step_index], 
                                params=result['params'], 
                                description=result['description'])
            self.refresh_execution_list()
            
            task_name = result['params']['task_name']
            self.update_status(f"已修改引用任务为 {task_name}")
            return True
        
        return False
