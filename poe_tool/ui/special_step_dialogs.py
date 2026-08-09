# -*- coding: utf-8 -*-
"""TaskEditor 的分组界面职责。"""

import tkinter as tk


class SpecialStepDialogsMixin:
    def create_item_detection_dialog(self, current_params=None):
        """创建物品检测对话框"""
        is_edit_mode = current_params is not None
        title = "编辑物品检测" if is_edit_mode else "物品检测设置"
        
        dialog = tk.Toplevel(self.edit_window)
        dialog.title(f"🔍 {title}")
        dialog.geometry("500x500")
        dialog.transient(self.edit_window)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.update_idletasks()
        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 250
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 250
        dialog.geometry(f"500x500+{x}+{y}")
        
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
        
        logic_text = """✓ 检测到物品：继续执行后续步骤
⏭ 未检测到物品：跳过当前步骤，进入下一次循环

💡 物品检测用于自动跳过空位置，提高任务执行效率"""
        
        logic_label = tk.Label(logic_frame, text=logic_text, 
                              font=("Microsoft YaHei", 10),
                              bg="#f0f0f0", fg="#34495e",
                              justify=tk.LEFT)
        logic_label.pack(anchor=tk.W, pady=5)
        
        result = [None]
        
        def confirm():
            if is_edit_mode:
                result[0] = {
                    'params': {},
                    'description': '物品检测 (无物品时跳过当前步骤)'
                }
            else:
                result[0] = {
                    'step': self.step_counter,
                    'type': 'item_detection',
                    'params': {},
                    'description': '物品检测 (无物品时跳过当前步骤)'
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
    
