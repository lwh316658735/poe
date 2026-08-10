# -*- coding: utf-8 -*-
"""任务步骤列表的批量删除和剪贴板操作。"""


class StepClipboardActionsMixin:
    def delete_step_at_position(self, position):
        """兼容单步骤删除入口。"""
        return self.delete_steps([position])

    def delete_selected_steps(self):
        """删除当前选择，并在刷新后选择相邻步骤。"""
        return self.delete_steps(self._selected_step_indexes())

    def delete_steps(self, indexes):
        """按领域边界规则一次删除多个步骤。"""
        indexes = self.step_model.normalized_indexes(indexes)
        if not indexes:
            return []
        selection_anchor = indexes[0]
        removed = self.step_model.delete_selection(indexes)
        if not removed:
            return []

        self.renumber_all_steps()
        self.refresh_execution_list()
        if self.execution_steps:
            self._select_step_indexes([
                min(selection_anchor, len(self.execution_steps) - 1)
            ])
        self.update_status(f"已删除 {len(removed)} 个步骤")
        return removed

    def copy_step(self, step_index):
        """兼容单步骤复制入口。"""
        return self.copy_steps([step_index])

    def copy_selected_steps(self):
        """复制当前选择及其必须保持完整的结构块。"""
        return self.copy_steps(self._selected_step_indexes())

    def copy_steps(self, indexes):
        operation_indexes = self.step_model.structural_selection_indexes(indexes)
        if not operation_indexes:
            self.update_status("所选结构边界不完整，无法复制")
            return []
        self.clipboard_step = self.step_model.copy_selection(operation_indexes)
        count = len(self.clipboard_step)
        if count == 1:
            description = self.get_step_info(self.clipboard_step[0])['description']
            self.update_status(f"已复制步骤: {description}")
        else:
            self.update_status(f"已复制 {count} 个步骤")
        return self.clipboard_step

    def paste_step(self, position):
        """在指定逻辑位置粘贴剪贴板中的全部步骤。"""
        if not self.clipboard_step:
            self.update_status("剪贴板为空，无法粘贴")
            return []

        inserted_at = self.step_model.paste_group(position, self.clipboard_step)
        count = len(self.clipboard_step)
        inserted_steps = self.execution_steps[inserted_at:inserted_at + count]
        self.renumber_all_steps()
        self.refresh_execution_list()
        self._restore_execution_selection(inserted_steps, inserted_steps[0])
        self.update_status(
            f"已在位置 {inserted_at + 1} 粘贴 {count} 个步骤"
        )
        return inserted_steps

    def clear_clipboard(self):
        """清空内部步骤剪贴板。"""
        if self.clipboard_step:
            count = len(self.clipboard_step)
            self.clipboard_step = None
            self.update_status(f"已清空剪贴板中的 {count} 个步骤")
        else:
            self.update_status("剪贴板已经是空的")

    def on_copy_shortcut(self, event):
        """处理 Ctrl+C 多选复制。"""
        if self.exec_tree.selection():
            self.copy_selected_steps()
        return "break"

    def on_paste_shortcut(self, event):
        """处理 Ctrl+V，在焦点行之前粘贴。"""
        self.paste_step(self._paste_position())
        return "break"

    def _paste_position(self):
        selection = self.exec_tree.selection()
        if not selection:
            return len(self.execution_steps)
        focused = self.exec_tree.focus()
        item = focused if focused in selection else selection[0]
        step_index = self._step_index_for_item(item)
        return len(self.execution_steps) if step_index is None else step_index

    def _select_step_indexes(self, indexes):
        wanted = set(self.step_model.normalized_indexes(indexes))
        selected_items = []
        for item in self.exec_tree.get_children():
            if self._step_index_for_item(item) in wanted:
                selected_items.append(item)
        if selected_items:
            self.exec_tree.selection_set(*selected_items)
            self.exec_tree.focus(selected_items[0])
            self.exec_tree.see(selected_items[0])

    def renumber_all_steps(self):
        """重新编号所有步骤。"""
        self.step_model.renumber()
        self.step_counter = len(self.execution_steps)
