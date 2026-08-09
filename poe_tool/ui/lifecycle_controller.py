# -*- coding: utf-8 -*-
"""从主窗口提取的控制器职责。"""

from poe_tool.infrastructure.lazy_module import LazyModule


keyboard = LazyModule("keyboard")
PANEL_HOTKEY_UP = "ctrl+up"
PANEL_HOTKEY_DOWN = "ctrl+down"


class LifecycleController:
    def load_data(self):
        """加载所有数据"""
        # 加载物品坐标
        self.task_manager.load_item_coordinates()
        
        # 加载任务数据
        task_count = self.task_manager.load_tasks()
        reforge_task_count = self.task_manager.load_reforge_tasks()
        
        # 刷新UI显示
        self.refresh_all_lists()
        
        # 加载物品列表到UI
        self.load_item_list()
        
        # 加载日志级别到UI
        self.load_log_level_to_ui()
        
        # 加载窗口设置到UI
        self.load_window_settings_to_ui()
        
        # 加载快捷键配置
        self.hotkey_manager.load_hotkeys_from_config()
        
        if task_count > 0:
            self.update_status(f"已加载 {task_count} 个定时任务")
        if reforge_task_count > 0:
            self.update_status(f"已加载 {reforge_task_count} 个任务")
    
    def refresh_all_lists(self):
        """刷新所有列表显示"""
        try:
            self.ui.refresh_task_list(self.task_manager.tasks)
            self.ui.refresh_reforge_task_list(self.task_manager.reforge_tasks, self.task_manager.window_manager)
            self.ui.refresh_item_list(self.task_manager.item_coordinates)
            # 更新任务面板列表
            self.task_panel.update_panel_task_list()
        except Exception as e:
            print(f"刷新UI列表时出错: {e}")
            # 尝试单独刷新每个列表
            try:
                self.ui.refresh_task_list(self.task_manager.tasks)
            except Exception as task_error:
                print(f"刷新任务列表失败: {task_error}")
            
            try:
                self.ui.refresh_reforge_task_list(self.task_manager.reforge_tasks, self.task_manager.window_manager)
            except Exception as reforge_error:
                print(f"刷新任务列表失败: {reforge_error}")
            
            try:
                self.ui.refresh_item_list(self.task_manager.item_coordinates)
            except Exception as item_error:
                print(f"刷新物品列表失败: {item_error}")
            
            try:
                self.task_panel.update_panel_task_list()
            except Exception as panel_error:
                print(f"刷新任务面板列表失败: {panel_error}")
    
    def register_panel_hotkeys(self):
        """注册任务面板全局快捷键"""
        try:
            if self.panel_hotkeys_registered:
                print("[信息] 快捷键已经注册，跳过")
                return
            
            print("[信息] 开始注册任务面板全局快捷键...")
            
            # 使用keyboard库注册全局快捷键
            keyboard.add_hotkey(PANEL_HOTKEY_UP, self.on_global_panel_up, suppress=False)
            print(f"[成功] 已注册 {PANEL_HOTKEY_UP}")
            
            keyboard.add_hotkey(PANEL_HOTKEY_DOWN, self.on_global_panel_down, suppress=False)
            print(f"[成功] 已注册 {PANEL_HOTKEY_DOWN}")
            
            self.panel_hotkeys_registered = True
            print("[成功] 任务面板全局快捷键注册完成")
            self.update_status("任务面板全局快捷键已启用 (Ctrl+↑/↓)")
            
        except Exception as e:
            print(f"[错误] 注册任务面板快捷键失败: {e}")
            self.update_status(f"注册任务面板快捷键失败: {e}")
    
    def unregister_panel_hotkeys(self):
        """取消注册任务面板全局快捷键"""
        try:
            if hasattr(self, 'panel_hotkeys_registered') and self.panel_hotkeys_registered:
                print("[信息] 开始取消注册任务面板快捷键...")
                
                # 使用keyboard库取消注册
                keyboard.remove_hotkey(PANEL_HOTKEY_UP)
                print(f"[成功] 已取消注册 {PANEL_HOTKEY_UP}")
                
                keyboard.remove_hotkey(PANEL_HOTKEY_DOWN)
                print(f"[成功] 已取消注册 {PANEL_HOTKEY_DOWN}")
                
                self.panel_hotkeys_registered = False
                print("[成功] 任务面板全局快捷键已全部取消注册")
                self.update_status("任务面板全局快捷键已禁用")
                
        except Exception as e:
            print(f"[错误] 取消注册任务面板快捷键失败: {e}")
    
    
    def on_global_panel_up(self):
        """全局上键事件 - 任务面板向上选择"""
        try:
            # 检查任务面板是否存在且可见
            if (hasattr(self, 'task_panel') and 
                self.task_panel.task_panel_window is not None and 
                self.task_panel.task_panel_window.winfo_exists() and
                self.task_panel.task_panel_window.winfo_viewable()):
                
                print("[信息] 任务面板可见，执行向上选择")
                self.task_panel.on_panel_task_up()
            else:
                print("[信息] 任务面板不可见，忽略上键操作")
        except Exception as e:
            print(f"全局上键事件处理失败: {e}")
    
    def on_global_panel_down(self):
        """全局下键事件 - 任务面板向下选择"""
        try:
            # 检查任务面板是否存在且可见
            if (hasattr(self, 'task_panel') and 
                self.task_panel.task_panel_window is not None and 
                self.task_panel.task_panel_window.winfo_exists() and
                self.task_panel.task_panel_window.winfo_viewable()):
                
                print("[信息] 任务面板可见，执行向下选择")
                self.task_panel.on_panel_task_down()
            else:
                print("[信息] 任务面板不可见，忽略下键操作")
        except Exception as e:
            print(f"全局下键事件处理失败: {e}")
    
    def sync_main_ui_selection(self):
        """同步主界面的任务选择"""
        try:
            if (hasattr(self, 'task_panel') and 
                hasattr(self.task_panel, 'panel_selected_index') and
                hasattr(self.task_panel, 'panel_task_listbox')):
                
                # 检查是否有选中的任务
                selected_index = self.task_panel.panel_selected_index
                if selected_index == -1:
                    # 没有选中任务，清除主界面选择
                    self.ui.reforge_task_tree.selection_remove(self.ui.reforge_task_tree.selection())
                    print("[信息] 已清除主界面选择")
                    return
                
                # 获取任务面板当前选中的任务名称
                if (self.task_panel.panel_task_listbox.size() > 0 and 
                    0 <= selected_index < self.task_panel.panel_task_listbox.size()):
                    
                    task_text = self.task_panel.panel_task_listbox.get(selected_index)
                    
                    # 去掉状态标识
                    task_name = task_text.replace(" [运行中]", "")
                    
                    # 在主界面的任务列表中选中对应的任务
                    self.select_task_in_main_ui(task_name)
                        
        except Exception as e:
            print(f"同步主界面选择失败: {e}")
    
    def select_task_in_main_ui(self, task_name):
        """在主界面的任务列表中选中指定任务"""
        try:
            # 清除当前选择
            self.ui.reforge_task_tree.selection_remove(self.ui.reforge_task_tree.selection())
            
            # 遍历任务列表，找到匹配的任务并选中
            for item in self.ui.reforge_task_tree.get_children():
                item_values = self.ui.reforge_task_tree.item(item, 'values')
                if item_values and str(item_values[0]) == str(task_name):  # 任务名称在第一列
                    self.ui.reforge_task_tree.selection_set(item)
                    self.ui.reforge_task_tree.focus(item)
                    self.ui.reforge_task_tree.see(item)
                    break
                    
        except Exception as e:
            print(f"在主界面选中任务失败: {e}")
    
    def sync_task_panel_selection(self, task_name):
        """同步任务面板的选择（从主界面到任务面板）"""
        try:
            if hasattr(self, 'task_panel') and self.task_panel:
                self.task_panel.select_task_by_name(task_name)
        except Exception as e:
            print(f"同步任务面板选择失败: {e}")
    
    def clear_task_panel_selection(self):
        """清除任务面板的选择"""
        try:
            if hasattr(self, 'task_panel') and self.task_panel:
                self.task_panel.clear_selection()
        except Exception as e:
            print(f"清除任务面板选择失败: {e}")
    
    def safe_refresh_ui(self):
        """线程安全的UI刷新方法"""
        def update_ui():
            # 检查当前运行任务状态
            if self.task_manager.current_running_task is None:
                # 没有运行中的任务，清除UI状态
                self.ui.current_running_task_var.set("无")
                self.update_status("任务执行完成")
            
            # 刷新所有列表
            self.refresh_all_lists()
            
            # 同步任务面板状态
            if hasattr(self, 'task_panel') and self.task_panel:
                self.task_panel.sync_task_panel_status()
        
        # 使用after方法在主线程中执行UI更新
        try:
            if hasattr(self, 'root') and self.root:
                self.root.after(0, update_ui)
        except Exception as e:
            print(f"安全UI刷新失败: {e}")
    
