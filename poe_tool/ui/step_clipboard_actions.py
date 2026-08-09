# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

import copy

class StepClipboardActionsMixin:
    def delete_step_at_position(self, position):
        """删除指定位置的步骤"""
        if 0 <= position < len(self.execution_steps):
            step_info = self.get_step_info(self.execution_steps[position])
            step_type = step_info['type']
            step_desc = step_info['description']
            
            # 检查是否是循环步骤，如果是则成对删除
            if step_type == 'loop_start':
                # 删除循环开始，同时删除对应的循环结束
                loop_end_index = self.find_matching_loop_end_index(position)
                if loop_end_index != -1:
                    # 找到匹配的循环结束，成对删除
                    loop_end_desc = self.get_step_info(self.execution_steps[loop_end_index])['description']
                    
                    # 先删除后面的（索引大的）
                    self.execution_steps.pop(loop_end_index)
                    # 再删除前面的（索引小的）  
                    self.execution_steps.pop(position)
                    
                    # 重新编号所有步骤
                    self.renumber_all_steps()
                    
                    # 刷新列表
                    self.refresh_execution_list()
                    
                    # 显示状态
                    self.update_status(f"已删除循环块: {step_desc} 和 {loop_end_desc}")
                    return
                else:
                    # 没有找到匹配的循环结束，单独删除
                    self.execution_steps.pop(position)
                    self.update_status(f"已删除步骤: {step_desc} (警告: 未找到匹配的循环结束)")
                    
            elif step_type == 'loop_end':
                # 删除循环结束，同时删除对应的循环开始
                loop_start_index = self.find_matching_loop_start_index(position)
                if loop_start_index != -1:
                    # 找到匹配的循环开始，成对删除
                    loop_start_desc = self.get_step_info(self.execution_steps[loop_start_index])['description']
                    
                    # 先删除后面的（索引大的）
                    self.execution_steps.pop(position)
                    # 再删除前面的（索引小的）
                    self.execution_steps.pop(loop_start_index)
                    
                    # 重新编号所有步骤
                    self.renumber_all_steps()
                    
                    # 刷新列表
                    self.refresh_execution_list()
                    
                    # 显示状态
                    self.update_status(f"已删除循环块: {loop_start_desc} 和 {step_desc}")
                    return
                else:
                    # 没有找到匹配的循环开始，单独删除
                    self.execution_steps.pop(position)
                    self.update_status(f"已删除步骤: {step_desc} (警告: 未找到匹配的循环开始)")
                    
            else:
                # 非循环步骤，正常删除
                self.execution_steps.pop(position)
                self.update_status(f"已删除步骤: {step_desc}")
            
            # 重新编号所有步骤
            self.renumber_all_steps()
            
            # 刷新列表
            self.refresh_execution_list()
    
    def copy_step(self, step_index):
        """复制步骤到剪贴板"""
        if 0 <= step_index < len(self.execution_steps):
            step = self.execution_steps[step_index]
            # 深度复制步骤数据
            self.clipboard_step = copy.deepcopy(step)
            
            # 获取步骤信息显示状态
            step_info = self.get_step_info(step)
            self.update_status(f"已复制步骤: {step_info['description']}")
    
    def paste_step(self, position):
        """在指定位置粘贴步骤"""
        if self.clipboard_step is None:
            self.update_status("剪贴板为空，无法粘贴")
            return
        
        # 深度复制剪贴板中的步骤
        new_step = copy.deepcopy(self.clipboard_step)
        
        # 在指定位置插入步骤
        self.execution_steps.insert(position, new_step)
        
        # 重新编号所有步骤
        self.renumber_all_steps()
        
        # 刷新列表
        self.refresh_execution_list()
        
        # 显示状态
        step_info = self.get_step_info(new_step)
        self.update_status(f"已在位置 {position + 1} 粘贴: {step_info['description']}")
    
    def clear_clipboard(self):
        """清空剪贴板"""
        if self.clipboard_step is not None:
            step_info = self.get_step_info(self.clipboard_step)
            self.clipboard_step = None
            self.update_status(f"已清空剪贴板: {step_info['description']}")
        else:
            self.update_status("剪贴板已经是空的")
    
    def on_copy_shortcut(self, event):
        """处理Ctrl+C快捷键复制"""
        selection = self.exec_tree.selection()
        if selection:
            item = selection[0]
            step_num = int(self.exec_tree.item(item)['values'][1])  # 步骤列现在是第2列
            
            # 找到对应的步骤索引
            for i, step in enumerate(self.execution_steps):
                step_info = self.get_step_info(step)
                if step_info['step'] == step_num:
                    self.copy_step(i)
                    break
    
    def on_paste_shortcut(self, event):
        """处理Ctrl+V快捷键粘贴"""
        selection = self.exec_tree.selection()
        if selection:
            # 粘贴到选中项目之前
            item = selection[0]
            step_num = int(self.exec_tree.item(item)['values'][1])  # 步骤列现在是第2列
            
            # 找到对应的步骤索引
            for i, step in enumerate(self.execution_steps):
                step_info = self.get_step_info(step)
                if step_info['step'] == step_num:
                    self.paste_step(i)
                    break
        else:
            # 如果没有选中任何项目，粘贴到列表末尾
            self.paste_step(len(self.execution_steps))
    
    def renumber_all_steps(self):
        """重新编号所有步骤"""
        self.step_model.renumber()
        self.step_counter = len(self.execution_steps)
    
