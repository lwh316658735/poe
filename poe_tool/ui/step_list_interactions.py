# -*- coding: utf-8 -*-
"""任务步骤列表的选择和拖动交互。"""

import tkinter as tk


SHIFT_MASK = 0x0001
CONTROL_MASK = 0x0004
DRAG_DISTANCE = 8
DROP_INDICATOR_HEIGHT = 2


class StepListInteractionsMixin:
    def setup_drag_and_drop(self):
        """设置支持多选的拖动排序。"""
        self.drag_data = self._new_drag_data()
        self.drop_indicator = tk.Frame(
            self.exec_tree,
            background="#2E86AB",
            height=DROP_INDICATOR_HEIGHT,
        )
        self.exec_tree.bind('<Button-1>', self.on_drag_start)
        self.exec_tree.bind('<B1-Motion>', self.on_drag_motion)
        self.exec_tree.bind('<ButtonRelease-1>', self.on_drag_release)

    @staticmethod
    def _new_drag_data():
        return {
            'source': None,
            'start_x': 0,
            'start_y': 0,
            'is_dragging': False,
            'preserve_selection': False,
            'modifiers': 0,
            'collapse_consumed': False,
            'selected_indexes': [],
            'focused_step': None,
            'insertion_index': None,
        }

    def on_drag_start(self, event):
        """记录按下位置，并延迟收缩已有多选。"""
        self._reset_drag_state()
        item = self.exec_tree.identify_row(event.y)
        if not item:
            return None
        if self.handle_collapse_click(item, event.x):
            self.drag_data['collapse_consumed'] = True
            return "break"

        modifiers = event.state & (SHIFT_MASK | CONTROL_MASK)
        selection = self.exec_tree.selection()
        self.drag_data.update({
            'source': item,
            'start_x': event.x,
            'start_y': event.y,
            'preserve_selection': item in selection,
            'modifiers': modifiers,
        })
        self.exec_tree.focus_set()
        if not (modifiers & SHIFT_MASK and item not in selection):
            self.exec_tree.focus(item)
        if self.drag_data['preserve_selection']:
            return "break"
        return None

    def on_drag_motion(self, event):
        """超过阈值后显示插入位置并保持多选。"""
        source = self.drag_data['source']
        if not source or self.drag_data['collapse_consumed']:
            return None
        if not self.drag_data['is_dragging']:
            dx = abs(event.x - self.drag_data['start_x'])
            dy = abs(event.y - self.drag_data['start_y'])
            if dx <= DRAG_DISTANCE and dy <= DRAG_DISTANCE:
                return "break"
            self._begin_selection_drag(source)
            if not self.drag_data['is_dragging']:
                return "break"

        insertion_index, indicator_y = self._drop_position(event.y)
        self.drag_data['insertion_index'] = insertion_index
        self._show_drop_indicator(indicator_y)
        return "break"

    def _begin_selection_drag(self, source):
        selection = self.exec_tree.selection()
        if source not in selection:
            self.exec_tree.selection_set(source)
            selection = (source,)
        indexes = self._selected_step_indexes(selection)
        operation_indexes = self.step_model.structural_selection_indexes(indexes)
        self.drag_data['selected_indexes'] = operation_indexes
        source_index = self._step_index_for_item(source)
        if source_index in operation_indexes:
            self.drag_data['focused_step'] = self.execution_steps[source_index]
        self.drag_data['is_dragging'] = bool(operation_indexes)
        if self.drag_data['is_dragging']:
            self.exec_tree.configure(cursor="hand2")

    def on_drag_release(self, event):
        """完成移动，或在普通单击释放时收缩为单选。"""
        try:
            if self.drag_data['collapse_consumed']:
                return "break"
            if self.drag_data['is_dragging']:
                self._finish_selection_drag()
                return "break"
            source = self.drag_data['source']
            if source and self.drag_data['preserve_selection']:
                if self.drag_data['modifiers'] & CONTROL_MASK:
                    self.exec_tree.selection_remove(source)
                elif not self.drag_data['modifiers'] & SHIFT_MASK:
                    self.exec_tree.selection_set(source)
                self.exec_tree.focus(source)
                return "break"
            return None
        finally:
            self._reset_drag_state()

    def _finish_selection_drag(self):
        insertion_index = self.drag_data['insertion_index']
        if insertion_index is None:
            return
        self.move_selected_steps(
            self.drag_data['selected_indexes'],
            insertion_index,
            self.drag_data['focused_step'],
        )

    def move_selected_steps(self, indexes, insertion_index, focused_step=None):
        """移动逻辑索引对应的步骤，并恢复移动后的选择。"""
        operation_indexes = self.step_model.structural_selection_indexes(indexes)
        if not operation_indexes:
            return []
        selected_steps = [self.execution_steps[index] for index in operation_indexes]
        selected_ids = {id(step) for step in selected_steps}
        if focused_step is None or id(focused_step) not in selected_ids:
            focused_step = selected_steps[0]
        moved_indexes = self.step_model.move_selection(
            operation_indexes,
            insertion_index,
        )
        if not moved_indexes:
            self.update_status("步骤位置未改变")
            return []

        self.step_counter = len(self.execution_steps)
        self.refresh_execution_list()
        self._restore_execution_selection(selected_steps, focused_step)
        self.update_status(
            f"已移动 {len(selected_steps)} 个步骤到位置 {moved_indexes[0] + 1}"
        )
        return moved_indexes

    def move_step(self, from_index, to_index):
        """兼容单步骤调用，目标行之后作为插入位置。"""
        insertion_index = to_index if to_index < from_index else to_index + 1
        return self.move_selected_steps([from_index], insertion_index)

    def _drop_position(self, pointer_y):
        children = self.exec_tree.get_children()
        if not children:
            return 0, 0
        item = self.exec_tree.identify_row(pointer_y)
        if not item:
            return self._drop_position_outside_rows(pointer_y, children)

        bbox = self.exec_tree.bbox(item)
        step_index = self._step_index_for_item(item)
        if not bbox or step_index is None:
            return len(self.execution_steps), self.exec_tree.winfo_height()
        _, row_y, _, row_height = bbox
        if pointer_y < row_y + row_height / 2:
            return step_index, row_y
        return self._position_after_step(step_index), row_y + row_height

    def _drop_position_outside_rows(self, pointer_y, children):
        first_bbox = self.exec_tree.bbox(children[0])
        last_bbox = self.exec_tree.bbox(children[-1])
        if first_bbox and pointer_y < first_bbox[1]:
            return 0, first_bbox[1]
        if last_bbox:
            return len(self.execution_steps), last_bbox[1] + last_bbox[3]
        return len(self.execution_steps), self.exec_tree.winfo_height()

    def _position_after_step(self, step_index):
        if self.loop_collapsed_states.get(step_index, False):
            block_end = self.step_model.find_matching_end(step_index)
            if block_end >= 0:
                return block_end + 1
        return step_index + 1

    def _show_drop_indicator(self, y_position):
        self.drop_indicator.place(
            x=0,
            y=max(0, int(y_position) - 1),
            relwidth=1,
            height=DROP_INDICATOR_HEIGHT,
        )
        self.drop_indicator.lift()

    def _reset_drag_state(self):
        if hasattr(self, 'drop_indicator'):
            self.drop_indicator.place_forget()
        if hasattr(self, 'exec_tree'):
            self.exec_tree.configure(cursor="")
        self.drag_data = self._new_drag_data()

    def _selected_step_indexes(self, items=None):
        items = self.exec_tree.selection() if items is None else items
        indexes = [self._step_index_for_item(item) for item in items]
        return self.step_model.normalized_indexes(
            index for index in indexes if index is not None
        )

    def _focused_selection_item(self, selection, event=None):
        focused_item = self.exec_tree.focus()
        item = focused_item if focused_item in selection else selection[0]
        if event and hasattr(event, 'y'):
            clicked_item = self.exec_tree.identify_row(event.y)
            if clicked_item in selection:
                self.exec_tree.focus(clicked_item)
                return clicked_item
        return item

    def _step_index_for_item(self, item):
        step = self._get_step_for_tree_item(item)
        if step is None:
            return None
        return next(
            (index for index, candidate in enumerate(self.execution_steps)
             if candidate is step),
            None,
        )
