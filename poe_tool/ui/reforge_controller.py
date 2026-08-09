# -*- coding: utf-8 -*-
"""从主窗口提取的控制器职责。"""

import copy
import time

from poe_tool.infrastructure.lazy_module import LazyModule


keyboard = LazyModule("keyboard")
PANEL_HOTKEY_UP = "ctrl+up"
PANEL_HOTKEY_DOWN = "ctrl+down"


class ReforgeController:
    def add_reforge_task(self):
        """添加任务"""
        # 这里需要打开任务创建窗口
        self.open_task_create_window()
    
    def edit_selected_task(self):
        """编辑选中的任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            self.show_topmost_messagebox("warning", "警告", "请先选择要编辑的任务")
            return
        
        # 找到对应的任务ID - 修复数字任务名称问题
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            self.open_task_edit_window(task_id)
    
    def start_selected_task(self):
        """启动选中的任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            self.show_topmost_messagebox("warning", "警告", "请先选择要启动的任务")
            return
        
        # 找到对应的任务ID - 修复数字任务名称问题
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            if self.task_manager.start_reforge_task(task_id):
                self.update_status(f"已启动任务: {task_name}")
                self.ui.current_running_task_var.set(task_name)
                self.task_panel.sync_task_panel_status()
                self.refresh_all_lists()
            else:
                # 获取任务信息用于错误提示
                task = self.task_manager.reforge_tasks.get(task_id)
                if task and task.last_start_error:
                    # 显示详细的错误信息弹窗
                    self.show_topmost_messagebox("error", "任务启动失败", task.last_start_error)
                else:
                    # 通用错误提示
                    self.show_topmost_messagebox("warning", "警告", "任务启动失败，请查看日志了解详细信息")
    
    def delete_selected_reforge_task(self):
        """删除选中的任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            self.show_topmost_messagebox("warning", "警告", "请先选择要删除的任务")
            return
        
        # 找到对应的任务ID - 修复数字任务名称问题
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            if self.show_topmost_messagebox("yesno", "确认", f"确定要删除任务 '{task_name}' 吗？"):
                if self.task_manager.delete_reforge_task(task_id):
                    self.update_status(f"任务 '{task_name}' 已删除")
                    if self.task_manager.current_running_task == task_id:
                        self.ui.current_running_task_var.set("无")
                        self.task_panel.sync_task_panel_status()
                    self.refresh_all_lists()
    
    def copy_selected_reforge_task(self):
        """复制选中的任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            self.show_topmost_messagebox("warning", "警告", "请先选择要复制的任务")
            return
        
        # 找到对应的任务ID
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            try:
                # 获取原任务
                original_task = self.task_manager.reforge_tasks[task_id]
                
                # 生成新的任务名称
                new_task_name = self.generate_copy_task_name(task_name)
                
                # 创建新任务ID
                new_task_id = self.task_manager.generate_task_id()
                
                # 深度复制任务数据
                new_task = copy.deepcopy(original_task)
                new_task.id = new_task_id
                new_task.name = new_task_name
                
                # 添加到任务管理器
                self.task_manager.reforge_tasks[new_task_id] = new_task
                
                # 保存任务
                if self.task_manager.save_reforge_tasks():
                    self.update_status(f"任务 '{task_name}' 已复制为 '{new_task_name}'")
                    self.refresh_all_lists()
                    
                    # 选中新复制的任务
                    self.select_task_by_name(new_task_name)
                else:
                    self.update_status(f"复制任务失败：保存失败")
                    
            except Exception as e:
                self.show_topmost_messagebox("error", "错误", f"复制任务失败: {str(e)}")
                self.update_status(f"复制任务失败: {str(e)}")
    
    def stop_current_task(self):
        """停止当前正在运行的任务"""
        if self.task_manager.current_running_task:
            task_id = self.task_manager.current_running_task
            if self.task_manager.stop_reforge_task(task_id):
                self.ui.current_running_task_var.set("无")
                self.task_panel.sync_task_panel_status()
                self.refresh_all_lists()
        else:
            self.show_topmost_messagebox("info", "提示", "没有正在运行的任务")
    
    def generate_copy_task_name(self, original_name):
        """生成复制任务的名称"""
        # 检查是否已经是复制的任务
        if " - 副本" in original_name:
            # 如果已经是副本，提取基础名称
            base_name = original_name.split(" - 副本")[0]
        else:
            base_name = original_name
        
        # 查找合适的副本编号
        copy_number = 1
        while True:
            if copy_number == 1:
                new_name = f"{base_name} - 副本"
            else:
                new_name = f"{base_name} - 副本{copy_number}"
            
            # 检查名称是否已存在
            name_exists = False
            for task in self.task_manager.reforge_tasks.values():
                if str(task.name) == new_name:
                    name_exists = True
                    break
            
            if not name_exists:
                return new_name
            
            copy_number += 1
            
            # 防止无限循环
            if copy_number > 100:
                return f"{base_name} - 副本{int(time.time())}"
    
    def select_task_by_name(self, task_name):
        """根据任务名称选中任务"""
        try:
            # 遍历任务列表找到对应的项目
            for item in self.ui.reforge_task_tree.get_children():
                item_values = self.ui.reforge_task_tree.item(item)['values']
                if item_values and str(item_values[0]) == str(task_name):
                    # 选中该项目
                    self.ui.reforge_task_tree.selection_set(item)
                    self.ui.reforge_task_tree.focus(item)
                    # 确保该项目可见
                    self.ui.reforge_task_tree.see(item)
                    break
        except Exception as e:
            print(f"选中任务失败: {e}")
    
    def open_task_create_window(self):
        """打开任务创建窗口"""
        self.task_editor.open_task_create_window()
    
    def open_task_edit_window(self, task_id):
        """打开任务编辑窗口"""
        editable, reason = self.task_manager.can_edit_reforge_task(task_id)
        if not editable:
            self.show_topmost_messagebox("warning", "无法编辑", reason)
            return
        self.task_editor.open_task_edit_window(task_id)
    
    def edit_reforge_task_double_click(self, event):
        """双击编辑任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            return
        
        # 找到对应的任务ID - 修复数字任务名称问题
        task_id = None
        for tid, task in self.task_manager.reforge_tasks.items():
            if str(task.name) == str(task_name):
                task_id = tid
                break
        
        if task_id:
            self.open_task_edit_window(task_id)
    
