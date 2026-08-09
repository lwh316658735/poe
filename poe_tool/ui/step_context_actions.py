# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

import tkinter as tk
from typing import List, Union

from poe_tool.domain.models import ExecutionStep, create_execution_step


class StepContextActionsMixin:
    def show_context_menu(self, event):
        """显示右键菜单"""
        item = self.exec_tree.identify_row(event.y)
        context_menu = tk.Menu(self.edit_window, tearoff=0)
        if item:
            self._populate_step_context_menu(context_menu, item)
        else:
            self._populate_empty_context_menu(context_menu)
        try:
            context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            context_menu.grab_release()

    def _populate_step_context_menu(self, menu, item):
        self.exec_tree.selection_set(item)
        self.exec_tree.focus(item)
        step_index = self._step_index_for_item(item)
        if step_index is None:
            return
        menu.add_command(label="✏ 编辑步骤", command=lambda: self.edit_execution_step(None))
        menu.add_separator()
        menu.add_command(label="📋 复制步骤 (Ctrl+C)", command=lambda: self.copy_step(step_index))
        paste_state = "normal" if self.clipboard_step is not None else "disabled"
        paste_label = "📄 在此前粘贴步骤 (Ctrl+V)" if self.clipboard_step else "📄 在此前粘贴步骤 (剪贴板为空)"
        menu.add_command(
            label=paste_label,
            state=paste_state,
            command=lambda: self.paste_step(step_index),
        )
        if self.clipboard_step is not None:
            menu.add_command(label="🗑 清空剪贴板", command=self.clear_clipboard)
        menu.add_separator()
        menu.add_cascade(
            label="+ 在此前插入步骤",
            menu=self._create_insert_menu(menu, step_index),
        )
        menu.add_separator()
        menu.add_command(
            label="× 删除步骤",
            command=lambda: self.delete_step_at_position(step_index),
        )

    def _step_index_for_item(self, item):
        step_number = int(self.exec_tree.item(item)['values'][1])
        return next(
            (
                index
                for index, step in enumerate(self.execution_steps)
                if self.get_step_info(step)['step'] == step_number
            ),
            None,
        )

    def _create_insert_menu(self, parent, step_index):
        menu = tk.Menu(parent, tearoff=0)
        definitions = (
            ("延迟", "delay"),
            ("鼠标移动", "mouse_move"),
            ("鼠标点击", "click"),
            ("键盘操作", "keyboard"),
            ("循环块", "loop"),
            ("洗物品", "reforge_item"),
            ("放置物品", "place_item"),
            ("物品检测", "item_detection"),
            ("移动单元格", "move_cell"),
            ("移动到背包索引位置", "move_to_bag_index"),
        )
        for label, step_type in definitions:
            menu.add_command(
                label=label,
                command=lambda value=step_type: self.insert_step_at_position(
                    step_index, value
                ),
            )
        return menu

    def _populate_empty_context_menu(self, menu):
        if self.clipboard_step is not None:
            menu.add_command(
                label="📄 粘贴步骤 (Ctrl+V)",
                command=lambda: self.paste_step(len(self.execution_steps)),
            )
            menu.add_separator()
        definitions = (
            ("添加延迟", "delay"),
            ("添加鼠标移动", "mouse_move"),
            ("添加鼠标点击", "click"),
            ("添加键盘操作", "keyboard"),
            ("添加循环块", "loop"),
            ("添加洗物品", "reforge_item"),
            ("添加放置物品", "place_item"),
            ("添加物品检测", "item_detection"),
            ("添加移动单元格", "move_cell"),
            ("添加移动到背包索引位置", "move_to_bag_index"),
        )
        for label, step_type in definitions:
            menu.add_command(
                label=label,
                command=lambda value=step_type: self.add_function(value),
            )
    
    def insert_step_at_position(self, position: int, function_type: str) -> bool:
        """在指定位置插入功能，返回是否成功创建并插入。"""
        position = max(0, min(position, len(self.execution_steps)))
        original_counter = self.step_counter
        self.step_counter = position + 1

        try:
            steps = self._create_function_steps(function_type)
        except Exception:
            self.step_counter = original_counter
            raise

        if not steps:
            self.step_counter = original_counter
            return False

        for offset, step in enumerate(steps):
            self.update_step_info(step, step_num=position + offset + 1)

        self.step_model.insert(position, steps)
        self.renumber_all_steps()
        self.refresh_execution_list()

        if function_type in {"loop", "item_detection"}:
            block_name = "循环块" if function_type == "loop" else "物品检测块"
            self.update_status(f"已在位置 {position + 1} 插入{block_name}")
        else:
            description = self.get_step_info(steps[0])['description']
            self.update_status(f"已在位置 {position + 1} 插入: {description}")
        return True

    def _create_function_steps(
        self, function_type: str
    ) -> List[Union[ExecutionStep, dict]]:
        """通过统一入口创建一个功能对应的步骤列表。"""
        dialog_factories = {
            "delay": self.create_delay_dialog,
            "mouse_move": self.create_mouse_move_dialog,
            "click": self.create_click_dialog,
            "keyboard": self.create_keyboard_dialog,
            "loop_start": self.create_loop_start_dialog,
            "reforge_item": self.create_reforge_dialog,
            "backpack_position": self.create_backpack_position_dialog,
            "reference_task": self.create_reference_task_dialog,
            "move_cell": self.create_move_cell_dialog,
        }
        if function_type in dialog_factories:
            step = dialog_factories[function_type]()
            return [step] if step is not None else []

        if function_type == "loop":
            result = self.create_loop_dialog()
            if result is None:
                return []
            return [result['loop_start'], result['loop_end']]

        if function_type == "item_detection":
            start = self.create_item_detection_dialog()
            if start is None:
                return []
            end = {
                'step': self.step_counter + 1,
                'type': 'item_detection_end',
                'params': {},
                'description': '结束物品检测',
            }
            return [start, end]

        if function_type == "loop_end":
            return [{
                'step': self.step_counter,
                'type': 'loop_end',
                'params': {},
                'description': '停止循环'
            }]

        if function_type == "place_item":
            return [{
                'step': self.step_counter,
                'type': 'place_item',
                'params': {},
                'description': '放置物品'
            }]

        if function_type == "move_to_bag_index":
            return [create_execution_step(
                step_num=self.step_counter,
                step_type='move_to_bag_index',
                params={},
                description='移动到背包索引位置'
            )]

        return []
