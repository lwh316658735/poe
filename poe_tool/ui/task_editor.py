# -*- coding: utf-8 -*-
"""
任务编辑器模块
负责任务的创建和编辑界面
"""
import tkinter as tk
from typing import Optional, Union

from poe_tool.domain.models import ReforgeTask
from poe_tool.domain.step_list import StepListModel
from poe_tool.ui.backpack_delay_dialogs import BackpackDelayDialogsMixin
from poe_tool.ui.backpack_editor_tools import BackpackEditorToolsMixin
from poe_tool.ui.backpack_editor_actions import BackpackEditorActionsMixin
from poe_tool.ui.basic_step_dialogs import BasicStepDialogsMixin
from poe_tool.ui.batch_step_editor import BatchStepEditorMixin
from poe_tool.ui.condition_step_dialogs import ConditionStepDialogsMixin
from poe_tool.ui.condition_dialog_formatting import ConditionDialogFormattingMixin
from poe_tool.ui.click_step_dialog import ClickStepDialogMixin
from poe_tool.ui.loop_block_dialog import LoopBlockDialogMixin
from poe_tool.ui.loop_start_dialog import LoopStartDialogMixin
from poe_tool.ui.loop_step_dialogs import LoopStepDialogsMixin
from poe_tool.ui.move_cell_dialog import MoveCellDialogMixin
from poe_tool.ui.reference_task_dialog import ReferenceTaskDialogMixin
from poe_tool.ui.special_step_dialogs import SpecialStepDialogsMixin
from poe_tool.ui.step_list_interactions import StepListInteractionsMixin
from poe_tool.ui.step_clipboard_actions import StepClipboardActionsMixin
from poe_tool.ui.step_context_actions import StepContextActionsMixin
from poe_tool.ui.step_edit_actions import StepEditActionsMixin
from poe_tool.ui.step_list_presenter import StepListPresenterMixin
from poe_tool.ui.task_form import TaskFormMixin
from poe_tool.ui.task_edit_layout import TaskEditLayoutMixin
from poe_tool.ui.task_form_save import TaskFormSaveMixin


class TaskEditor(
    TaskFormMixin,
    TaskEditLayoutMixin,
    TaskFormSaveMixin,
    BasicStepDialogsMixin,
    ClickStepDialogMixin,
    LoopStepDialogsMixin,
    LoopStartDialogMixin,
    LoopBlockDialogMixin,
    BackpackDelayDialogsMixin,
    ConditionStepDialogsMixin,
    ConditionDialogFormattingMixin,
    StepListPresenterMixin,
    StepEditActionsMixin,
    BatchStepEditorMixin,
    StepListInteractionsMixin,
    StepContextActionsMixin,
    StepClipboardActionsMixin,
    SpecialStepDialogsMixin,
    MoveCellDialogMixin,
    ReferenceTaskDialogMixin,
    BackpackEditorToolsMixin,
    BackpackEditorActionsMixin,
):
    """任务编辑器类，负责任务的创建和编辑界面"""
    
    def __init__(self, parent, task_manager, update_status_callback, refresh_callback=None):
        self.parent = parent
        self.task_manager = task_manager
        self.update_status = update_status_callback
        self.refresh_callback = refresh_callback
        
        # 编辑相关变量
        self.edit_window: Optional[tk.Toplevel] = None
        self.current_edit_task: Optional[Union[ReforgeTask, dict]] = None
        self.step_model = StepListModel()
        self.step_counter: int = 0
        
        # 剪贴板变量
        self.clipboard_step = None
        
    @property
    def execution_steps(self):
        return self.step_model.steps

    @execution_steps.setter
    def execution_steps(self, steps):
        self.step_model.replace(steps)

    @property
    def loop_collapsed_states(self):
        return self.step_model.collapsed_states

    @loop_collapsed_states.setter
    def loop_collapsed_states(self, states):
        self.step_model.collapsed_states = dict(states)
    
    def get_step_info(self, step):
        """获取步骤信息"""
        return self.step_model.info(step)
    
    def update_step_info(self, step, step_num=None, step_type=None, params=None, description=None):
        """更新步骤信息"""
        self.step_model.update(
            step,
            step_num=step_num,
            step_type=step_type,
            params=params,
            description=description,
        )
        


