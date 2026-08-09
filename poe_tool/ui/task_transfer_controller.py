# -*- coding: utf-8 -*-
"""从主窗口提取的控制器职责。"""

import threading
from pathlib import Path
from tkinter import filedialog

from poe_tool.infrastructure.config_repository import ConfigError


class TaskTransferController:
    def export_reforge_task(self):
        """导出选中的任务"""
        task_name = self.ui.get_selected_reforge_task_name()
        if not task_name:
            self.update_status("请先选择要导出的任务")
            return
        
        try:
            task_to_export = next(
                (
                    task
                    for task in self.task_manager.reforge_tasks.values()
                    if str(task.name) == str(task_name)
                ),
                None,
            )
            if task_to_export is None:
                self.update_status("未找到选中的任务数据")
                return
            
            # 默认文件名使用任务名称
            default_filename = f"任务_{task_name}.json"
            # 移除文件名中的非法字符
            default_filename = "".join(c for c in default_filename if c.isalnum() or c in (' ', '-', '_', '.', '(', ')')).rstrip()
            
            file_path = filedialog.asksaveasfilename(
                title="导出任务",
                defaultextension=".json",
                initialfile=default_filename,
                filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")]
            )
            
            if file_path:
                self.config_repository.export_reforge_task(file_path, task_to_export)
                self.update_status(
                    f"任务 '{task_name}' 已导出到: {Path(file_path).name}"
                )
        
        except Exception as e:
            self.update_status(f"导出任务失败: {str(e)}")
    
    def import_reforge_task(self):
        """导入任务"""
        try:
            # 打开文件选择对话框
            file_path = filedialog.askopenfilename(
                title="导入任务",
                filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")]
            )
            
            if not file_path:
                return
            
            imported_task = self.config_repository.import_reforge_task(file_path)
            original_name = imported_task.name
            task_name = original_name
            counter = 1
            existing_names = {
                str(task.name)
                for task in self.task_manager.reforge_tasks.values()
            }
            
            while task_name in existing_names:
                task_name = f"{original_name}_{counter}"
                counter += 1
            
            if task_name != original_name:
                imported_task.name = task_name
                self.show_topmost_messagebox("info", "任务名称", f"任务名称已存在，自动重命名为: {task_name}")

            self.task_manager.reforge_task_counter += 1
            new_task_id = str(self.task_manager.reforge_task_counter)
            imported_task.id = new_task_id
            self.task_manager.reforge_tasks[new_task_id] = imported_task
            if not self.task_manager.save_reforge_tasks():
                self.task_manager.reforge_tasks.pop(new_task_id, None)
                self.task_manager.reforge_task_counter -= 1
                return
            
            # 刷新UI
            self.ui.refresh_reforge_task_list(self.task_manager.reforge_tasks, self.task_manager.window_manager)
            
            self.update_status(f"成功导入任务: {task_name}")
        
        except ConfigError as exc:
            self.show_topmost_messagebox("error", "导入错误", str(exc))
        except Exception as e:
            self.update_status(f"导入任务失败: {str(e)}")
    
    def on_reforge_hotkey_pressed(self, e):
        """处理任务快捷键按下事件"""
        try:
            if not self.check_hotkey_cooldown('reforge'):
                return
            task_name = self.ui.get_selected_reforge_task_name()
            if not task_name:
                self.update_status("请先选择任务")
                return
            task_id = self._find_reforge_task_id(task_name)
            if task_id is not None:
                self._toggle_reforge_task(task_id, task_name)
        except Exception as e:
            self.update_status(f"任务快捷键执行失败: {str(e)}")

    def _find_reforge_task_id(self, task_name):
        return next(
            (
                task_id
                for task_id, task in self.task_manager.reforge_tasks.items()
                if str(task.name) == str(task_name)
            ),
            None,
        )

    def _toggle_reforge_task(self, task_id, task_name):
        if self.task_manager.current_running_task == task_id:
            self._stop_reforge_task(task_id, task_name)
            return
        if self.reforge_starting:
            self.reforge_starting = False
            self.reforge_start_cancel_event.set()
            self.update_status("已取消任务启动")
            return
        self._schedule_reforge_start(task_id, task_name)

    def _stop_reforge_task(self, task_id, task_name):
        if not self.task_manager.stop_reforge_task(task_id):
            return
        self.ui.current_running_task_var.set("无")
        self.task_panel.sync_task_panel_status()
        self.update_status(f"已停止任务: {task_name}")
        self.refresh_all_lists()

    def _schedule_reforge_start(self, task_id, task_name):
        self.reforge_starting = True
        self.reforge_start_cancel_event.clear()
        self.update_status("任务启动中，请稍候...")
        thread = threading.Thread(
            target=self._delayed_reforge_start,
            args=(task_id, task_name),
            daemon=True,
        )
        thread.start()

    def _delayed_reforge_start(self, task_id, task_name):
        try:
            delay_ms = int(self.task_manager.app_settings.get('task_startup_delay', 500))
            cancelled = self.reforge_start_cancel_event.wait(max(0, delay_ms) / 1000.0)
            if cancelled or not self.reforge_starting:
                if self.task_manager.log_level >= 3:
                    print("[调试] 启动被取消，不执行启动")
                return
            if self.task_manager.start_reforge_task(task_id):
                self._finish_successful_start(task_name)
            else:
                self._report_start_failure(task_id)
        except Exception as exc:
            self.reforge_starting = False
            self.safe_update_status(f"任务启动失败: {exc}")

    def _finish_successful_start(self, task_name):
        self.reforge_starting = False
        self.safe_update_status(f"已启动任务: {task_name}")
        self.root.after(0, lambda: self._update_running_task_ui(task_name))

    def _update_running_task_ui(self, task_name):
        self.ui.current_running_task_var.set(task_name)
        self.task_panel.sync_task_panel_status()
        self.refresh_all_lists()

    def _report_start_failure(self, task_id):
        self.reforge_starting = False
        task = self.task_manager.reforge_tasks.get(task_id)
        if not task or not task.last_start_error:
            self.safe_update_status("任务启动失败，请查看日志")
            return
        error = task.last_start_error
        self.safe_update_status("任务启动失败：" + error.split('\n')[0])
        self.root.after(
            0,
            lambda: self.show_topmost_messagebox("error", "任务启动失败", error),
        )
