# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

class StepClipboardActionsMixin:
    def delete_step_at_position(self, position):
        """删除指定位置的步骤"""
        if 0 <= position < len(self.execution_steps):
            step_info = self.get_step_info(self.execution_steps[position])
            step_desc = step_info['description']
            removed = self.step_model.delete(position)
            if not removed:
                return
            self.renumber_all_steps()
            self.refresh_execution_list()
            if len(removed) > 1 and step_info['type'].startswith('item_detection'):
                self.update_status(f"已删除物品检测块: {step_desc}")
            elif len(removed) == 2:
                self.update_status(f"已删除配对步骤: {step_desc}")
            else:
                self.update_status(f"已删除步骤: {step_desc}")
    
    def copy_step(self, step_index):
        """复制步骤到剪贴板"""
        if 0 <= step_index < len(self.execution_steps):
            self.clipboard_step = self.step_model.copy_group(step_index)
            step_info = self.get_step_info(self.clipboard_step[0])
            label = "物品检测块" if len(self.clipboard_step) > 1 else "步骤"
            self.update_status(f"已复制{label}: {step_info['description']}")
    
    def paste_step(self, position):
        """在指定位置粘贴步骤"""
        if self.clipboard_step is None:
            self.update_status("剪贴板为空，无法粘贴")
            return
        
        inserted_at = self.step_model.paste_group(position, self.clipboard_step)
        self.renumber_all_steps()
        self.refresh_execution_list()
        step_info = self.get_step_info(self.execution_steps[inserted_at])
        self.update_status(f"已在位置 {inserted_at + 1} 粘贴: {step_info['description']}")
    
    def clear_clipboard(self):
        """清空剪贴板"""
        if self.clipboard_step is not None:
            step_info = self.get_step_info(self.clipboard_step[0])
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
    
