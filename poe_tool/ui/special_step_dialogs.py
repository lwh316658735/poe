# -*- coding: utf-8 -*-
"""TaskEditor 的分组界面职责。"""

import tkinter as tk

from poe_tool.domain.models import (
    ITEM_DETECTION_BLOCK_VERSION,
    ITEM_DETECTION_BLOCK_VERSION_KEY,
)


class SpecialStepDialogsMixin:
    def edit_item_detection_step(self, step_index):
        """显示并确认物品检测块的执行规则。"""
        step = self.execution_steps[step_index]
        current_params = self.get_step_info(step)['params']
        result = self.create_item_detection_dialog(current_params)
        if not result:
            return False
        self.update_step_info(
            step,
            params=result['params'],
            description=result['description'],
        )
        self.refresh_execution_list()
        self.update_status("已更新物品检测块")
        return True

    def create_item_detection_dialog(self, current_params=None):
        """创建物品检测对话框"""
        dialog_width = 500
        dialog_height = 550
        is_edit_mode = current_params is not None
        block_params = dict(current_params or {})
        block_params[ITEM_DETECTION_BLOCK_VERSION_KEY] = ITEM_DETECTION_BLOCK_VERSION
        title = "编辑物品检测" if is_edit_mode else "物品检测设置"
        
        dialog = tk.Toplevel(self.edit_window)
        dialog.title(f"🔍 {title}")
        dialog.geometry(f"{dialog_width}x{dialog_height}")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() - dialog_width) // 2
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() - dialog_height) // 2
        dialog.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")
        
        # 标题
        title_label = tk.Label(dialog, text="🔍 物品检测设置", 
                              font=("Microsoft YaHei", 16, "bold"),
                              bg="#f0f0f0", fg="#2c3e50")
        title_label.pack(pady=(20, 10))
        
        subtitle_label = tk.Label(dialog, text="检测鼠标位置是否存在物品",
                                 font=("Microsoft YaHei", 10),
                                 bg="#f0f0f0", fg="#7f8c8d")
        subtitle_label.pack(pady=(0, 20))
        
        # 功能说明
        desc_frame = tk.LabelFrame(dialog, text="📋 功能说明", 
                                  font=("Microsoft YaHei", 10, "bold"),
                                  bg="#f0f0f0", padx=20, pady=10)
        desc_frame.pack(fill=tk.X, padx=20, pady=(0, 15))
        
        desc_text = """① 清空系统剪切板
② 按下 Ctrl+Alt+C 获取物品信息
③ 检查剪切板是否有物品数据
④ 根据检测结果执行相应操作"""
        
        desc_label = tk.Label(desc_frame, text=desc_text, 
                             font=("Microsoft YaHei", 10),
                             bg="#f0f0f0", fg="#34495e",
                             justify=tk.LEFT)
        desc_label.pack(anchor=tk.W, pady=5)
        
        # 执行逻辑
        logic_frame = tk.LabelFrame(dialog, text="执行逻辑", 
                                   font=("Microsoft YaHei", 10, "bold"),
                                   bg="#f0f0f0", padx=20, pady=10)
        logic_frame.pack(fill=tk.X, padx=20, pady=(0, 15))
        
        logic_text = """✓ 检测到物品：执行块内的子步骤
⏭ 未检测到物品：跳过子步骤，继续块后的步骤
⚠ 检测异常：安全跳过子步骤

💡 没有有效子步骤或父步骤被禁用时，不会发送检测按键"""
        
        logic_label = tk.Label(logic_frame, text=logic_text, 
                              font=("Microsoft YaHei", 10),
                              bg="#f0f0f0", fg="#34495e",
                              justify=tk.LEFT)
        logic_label.pack(anchor=tk.W, pady=5)
        
        result = [None]
        
        def confirm():
            if is_edit_mode:
                result[0] = {
                    'params': dict(block_params),
                    'description': '物品检测（检测到物品时执行内部步骤）'
                }
            else:
                result[0] = {
                    'step': self.step_counter,
                    'type': 'item_detection',
                    'params': dict(block_params),
                    'description': '物品检测（检测到物品时执行内部步骤）'
                }
            dialog.destroy()
        
        # 按钮区域 - 使用最简单的方式
        button_frame = tk.Frame(dialog, bg="#f0f0f0")
        button_frame.pack(fill=tk.X, pady=30, padx=20)
        
        # 确定按钮
        confirm_btn = tk.Button(button_frame, 
                               text="✓ 确定", 
                               command=confirm,
                               font=('Microsoft YaHei', 10, 'bold'),
                               bg="#3498db", fg="white",
                               width=12, height=2,
                               relief=tk.RAISED)
        confirm_btn.pack(side=tk.RIGHT, padx=(10, 0))
        
        # 取消按钮
        cancel_btn = tk.Button(button_frame, 
                              text="✕ 取消", 
                              command=dialog.destroy,
                              font=('Microsoft YaHei', 10),
                              bg="#95a5a6", fg="white", 
                              width=12, height=2,
                              relief=tk.RAISED)
        cancel_btn.pack(side=tk.RIGHT, padx=(0, 10))
        
        # 绑定快捷键
        dialog.bind('<Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())
        
        # 焦点设置
        confirm_btn.focus_set()
        
        dialog.wait_window()
        return result[0]
    
