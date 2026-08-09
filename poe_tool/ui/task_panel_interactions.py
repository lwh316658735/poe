# -*- coding: utf-8 -*-
"""任务悬浮面板的选择、同步和持久化交互。"""

import tkinter as tk


class TaskPanelInteractionsMixin:
    def start_drag_task_panel(self, event):
        """开始拖拽任务面板"""
        self.drag_start_x = event.x_root
        self.drag_start_y = event.y_root
    
    def drag_task_panel(self, event):
        """拖拽任务面板"""
        if self.task_panel_window is not None:
            x = self.task_panel_window.winfo_x() + (event.x_root - self.drag_start_x)
            y = self.task_panel_window.winfo_y() + (event.y_root - self.drag_start_y)
            self.task_panel_window.geometry(f"+{x}+{y}")
            self.drag_start_x = event.x_root
            self.drag_start_y = event.y_root
            
            # 保存任务面板位置到配置
            self.save_panel_position(x, y)
    
    def on_panel_task_up(self, e=None):
        """任务面板上键事件（全局快捷键）"""
        try:
            # 只有当任务面板显示时才响应
            if self.task_panel_window is None or not self.task_panel_window.winfo_viewable():
                return
            
            if self.panel_task_listbox.size() > 0:
                if self.panel_selected_index == -1:
                    # 如果没有选中任何任务，选中最后一项
                    self.panel_selected_index = self.panel_task_listbox.size() - 1
                elif self.panel_selected_index > 0:
                    self.panel_selected_index -= 1
                else:
                    self.panel_selected_index = self.panel_task_listbox.size() - 1  # 循环到最后一项
                
                # 更新选中状态
                self.panel_task_listbox.selection_clear(0, tk.END)
                self.panel_task_listbox.selection_set(self.panel_selected_index)
                self.panel_task_listbox.activate(self.panel_selected_index)
                
                # 自动滑动到可见区域
                self.panel_task_listbox.see(self.panel_selected_index)
                
                # 通知主程序同步选择
                if self.sync_callback:
                    self.sync_callback()
                
        except Exception as e:
            print(f"任务面板上键事件处理失败: {e}")
    
    def on_panel_task_down(self, e=None):
        """任务面板下键事件（全局快捷键）"""
        try:
            # 只有当任务面板显示时才响应
            if self.task_panel_window is None or not self.task_panel_window.winfo_viewable():
                return
            
            if self.panel_task_listbox.size() > 0:
                if self.panel_selected_index == -1:
                    # 如果没有选中任何任务，选中第一项
                    self.panel_selected_index = 0
                elif self.panel_selected_index < self.panel_task_listbox.size() - 1:
                    self.panel_selected_index += 1
                else:
                    self.panel_selected_index = 0  # 循环到第一项
                
                # 更新选中状态
                self.panel_task_listbox.selection_clear(0, tk.END)
                self.panel_task_listbox.selection_set(self.panel_selected_index)
                self.panel_task_listbox.activate(self.panel_selected_index)
                
                # 自动滑动到可见区域
                self.panel_task_listbox.see(self.panel_selected_index)
                
                # 通知主程序同步选择
                if self.sync_callback:
                    self.sync_callback()
                
        except Exception as e:
            print(f"任务面板下键事件处理失败: {e}")    

    def on_panel_task_click(self, event):
        """任务面板点击事件 - 更新选中索引"""
        try:
            # 获取点击的项目索引
            clicked_index = self.panel_task_listbox.nearest(event.y)
            
            if 0 <= clicked_index < self.panel_task_listbox.size():
                self.panel_selected_index = clicked_index
                
                # 手动设置选中状态
                self.panel_task_listbox.selection_clear(0, tk.END)
                self.panel_task_listbox.selection_set(clicked_index)
                self.panel_task_listbox.activate(clicked_index)
                
                # 通知主程序同步选择
                if self.sync_callback:
                    self.sync_callback()
        except Exception as e:
            print(f"任务面板点击事件处理失败: {e}")
    
    def on_panel_task_double_click(self, event):
        """任务面板双击事件 - 只更新选择，不启动任务"""
        try:
            selection = self.panel_task_listbox.curselection()
            if selection:
                self.panel_selected_index = selection[0]
                # 通知主程序同步选择
                if self.sync_callback:
                    self.sync_callback()
        except Exception as e:
            print(f"任务面板双击事件处理失败: {e}")
    
    def on_panel_task_release(self, event):
        """任务面板鼠标释放事件 - 确保选择同步"""
        try:
            # 延迟一点执行，确保listbox的选择状态已更新
            self.task_panel_window.after(10, self._delayed_sync_selection)
        except Exception as e:
            print(f"任务面板鼠标释放事件处理失败: {e}")
    
    def _delayed_sync_selection(self):
        """延迟同步选择"""
        try:
            selection = self.panel_task_listbox.curselection()
            if selection:
                self.panel_selected_index = selection[0]
                # 通知主程序同步选择
                if self.sync_callback:
                    self.sync_callback()
        except Exception as e:
            print(f"延迟同步选择失败: {e}")
    
    
    def update_panel_task_list(self):
        """更新任务面板中的任务列表"""
        try:
            if self.task_panel_window is None or not hasattr(self, 'panel_task_listbox'):
                return
            
            # 清空列表
            self.panel_task_listbox.delete(0, tk.END)
            
            # 添加任务到列表，根据实际运行状态显示（排除子任务）
            for task_id, task in self.task_manager.reforge_tasks.items():
                task_name = str(task.name)
                
                # 跳过子任务（以"子任务-"开头的任务不在面板中显示）
                if task_name.startswith("子任务-"):
                    continue
                
                # 检查任务是否正在运行
                is_running = (self.task_manager.current_running_task == task_id and 
                             hasattr(task, 'running') and task.running) or \
                            (hasattr(task, 'is_running') and task.is_running)
                
                if is_running:
                    display_name = f"{task_name} [运行中]"
                else:
                    display_name = task_name
                    
                self.panel_task_listbox.insert(tk.END, display_name)
            
            # 确保选中索引有效
            if self.panel_task_listbox.size() > 0:
                if self.panel_selected_index >= self.panel_task_listbox.size():
                    self.panel_selected_index = -1  # 重置为没有选中
                
                # 只有当有有效选中索引时才设置选中状态
                if self.panel_selected_index >= 0:
                    self.panel_task_listbox.selection_set(self.panel_selected_index)
                    self.panel_task_listbox.activate(self.panel_selected_index)
                    self.panel_task_listbox.see(self.panel_selected_index)
                
        except Exception as e:
            print(f"更新任务面板列表失败: {e}")
    
    def sync_task_panel_status(self):
        """同步任务面板状态显示"""
        if self.task_panel_window is not None and hasattr(self, 'panel_current_task_var'):
            # 同步当前运行任务
            current_task = self.ui.current_running_task_var.get()
            self.panel_current_task_var.set(current_task)
            
            # 更新任务列表
            self.update_panel_task_list()
    
    def select_task_by_name(self, task_name):
        """根据任务名称选中任务面板中的对应项"""
        try:
            if self.task_panel_window is None or not hasattr(self, 'panel_task_listbox'):
                return
            
            # 遍历任务列表，找到匹配的任务
            for i in range(self.panel_task_listbox.size()):
                task_text = self.panel_task_listbox.get(i)
                # 去掉状态标识
                clean_task_name = task_text.replace(" [运行中]", "")
                
                if clean_task_name == task_name:
                    # 更新选中索引
                    self.panel_selected_index = i
                    
                    # 更新选中状态
                    self.panel_task_listbox.selection_clear(0, tk.END)
                    self.panel_task_listbox.selection_set(i)
                    self.panel_task_listbox.activate(i)
                    self.panel_task_listbox.see(i)
                    
                    break
                    
        except Exception as e:
            print(f"任务面板选择同步失败: {e}")
    
    def clear_selection(self):
        """清除任务面板的选择"""
        try:
            if self.task_panel_window is not None and hasattr(self, 'panel_task_listbox'):
                self.panel_task_listbox.selection_clear(0, tk.END)
                # 重置选中索引为-1（没有选中）
                self.panel_selected_index = -1
        except Exception as e:
            print(f"清除任务面板选择失败: {e}")
    
    def save_panel_position(self, x, y):
        """保存任务面板位置到配置"""
        try:
            # 保存到任务管理器的应用设置中
            self.task_manager.app_settings['task_panel_x'] = x
            self.task_manager.app_settings['task_panel_y'] = y
            self.task_manager.save_app_settings()
        except Exception as e:
            print(f"保存任务面板位置失败: {e}")
    
    def load_panel_position(self):
        """从配置加载任务面板位置"""
        try:
            # 从任务管理器的应用设置中加载
            x = self.task_manager.app_settings.get('task_panel_x', 10)
            y = self.task_manager.app_settings.get('task_panel_y', 10)
            
            # 确保位置在屏幕范围内
            screen_width = self.parent.winfo_screenwidth()
            screen_height = self.parent.winfo_screenheight()
            
            # 限制位置范围，确保窗口不会完全移出屏幕
            x = max(0, min(x, screen_width - 300))  # 300是面板宽度
            y = max(0, min(y, screen_height - 200))  # 200是面板高度
            
            return x, y
        except Exception as e:
            print(f"加载任务面板位置失败: {e}")
            return 10, 10  # 返回默认位置
    
    def destroy(self):
        """销毁任务面板"""
        if self.task_panel_window is not None:
            try:
                # 在销毁前保存当前位置
                x = self.task_panel_window.winfo_x()
                y = self.task_panel_window.winfo_y()
                self.save_panel_position(x, y)
                
                self.task_panel_window.destroy()
                self.task_panel_window = None
            except Exception as e:
                print(f"销毁任务面板时出错: {e}")
