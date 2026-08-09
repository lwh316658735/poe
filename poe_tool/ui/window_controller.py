# -*- coding: utf-8 -*-
"""从主窗口提取的控制器职责。"""

from poe_tool.domain.models import InventoryConfig
from poe_tool.infrastructure.config_repository import ConfigError


class WindowController:
    def toggle_window_topmost(self):
        """切换窗口置顶状态"""
        try:
            is_topmost = self.ui.window_topmost_var.get()
            self.root.attributes('-topmost', is_topmost)
            
            # 保存设置到配置
            self.task_manager.app_settings['window_topmost'] = is_topmost
            self.task_manager.save_app_settings()
            
            status_text = "已启用" if is_topmost else "已禁用"
            self.update_status(f"窗口置顶 {status_text}")
            
        except Exception as e:
            self.update_status(f"设置窗口置顶失败: {str(e)}")
    
    def toggle_task_panel(self):
        """切换任务窗口面板显示状态"""
        try:
            show_panel = self.ui.show_task_panel_var.get()
            
            if show_panel:
                self.task_panel.show_task_panel()
                if self.enable_global_hotkeys:
                    self.register_panel_hotkeys()
            else:
                # 隐藏任务面板
                self.task_panel.hide_task_panel()
                # 取消注册全局快捷键
                self.unregister_panel_hotkeys()
            
            # 保存设置到配置
            self.task_manager.app_settings['show_task_panel'] = show_panel
            self.task_manager.save_app_settings()
            
            status_text = "已显示" if show_panel else "已隐藏"
            self.update_status(f"任务窗口面板 {status_text}")
            
        except Exception as e:
            self.update_status(f"设置任务窗口面板显示状态失败: {str(e)}")
    

    
    def apply_hotkey(self, hotkey_type):
        """应用快捷键设置"""
        try:
            if hotkey_type == 'left':
                self.hotkey_manager.register_hotkey('left', 
                                                   self.start_left_continuous_click,
                                                   self.start_left_continuous_click,
                                                   self.stop_left_continuous_click)
            elif hotkey_type == 'right':
                self.hotkey_manager.register_hotkey('right',
                                                   self.start_right_continuous_click,
                                                   self.start_right_continuous_click,
                                                   self.stop_right_continuous_click)
            elif hotkey_type == 'task_control':
                self.hotkey_manager.register_hotkey('task_control', self.on_task_control_hotkey_pressed)
            elif hotkey_type == 'reforge':
                self.hotkey_manager.register_hotkey('reforge', self.on_reforge_hotkey_pressed)

            elif hotkey_type == 'collect':
                self.hotkey_manager.register_hotkey('collect', self.on_collect_hotkey_pressed)
        except Exception as e:
            self.update_status(f"应用{hotkey_type}快捷键失败: {str(e)}")
    
    def cancel_hotkey(self, hotkey_type):
        """取消快捷键绑定"""
        try:
            self.hotkey_manager.unregister_hotkey(hotkey_type)
            # 更新状态显示
            config = self.hotkey_manager.get_hotkey_config(hotkey_type)
            if config:
                status_var = getattr(self.ui, config['status_var_name'])
                status_var.set("已取消")
                self.update_status(f"{config['name']}快捷键已取消")
                
                # 保存到配置
                self.task_manager.app_settings[f'{hotkey_type}_hotkey'] = ""
                self.task_manager.save_app_settings()
        except Exception as e:
            self.update_status(f"取消{hotkey_type}快捷键失败: {str(e)}")
    
    # =========================== 流程管理 ===========================
    
    def create_process(self):
        """创建新流程"""
        try:
            if self.process_editor is None:
                from poe_tool.experimental.flow.process_editor import ProcessEditor

                self.process_editor = ProcessEditor(self.root)
            self.process_editor.open_editor()
            self.update_status("流程编辑器已打开")
        except Exception as e:
            self.update_status(f"打开流程编辑器失败: {str(e)}")
            self.show_topmost_messagebox("error", "错误", f"打开流程编辑器失败: {str(e)}")
    
    # =========================== 程序退出处理 ===========================
    
    def on_closing(self):
        """程序退出处理"""
        try:
            self.reforge_starting = False
            self.reforge_start_cancel_event.set()
            # 停止所有任务
            self.task_manager.stop_all_tasks()
            if self.task_manager.current_running_task:
                self.task_manager.stop_reforge_task(self.task_manager.current_running_task)
            
            # 释放所有按键
            self.task_manager.release_all_pressed_keys()
            
            # 停止窗口监控
            self.stop_window_monitoring()
            
            # 停止坐标更新
            self.stop_coordinate_update()
            
            # 取消注册任务面板快捷键
            self.unregister_panel_hotkeys()
            
            # 停止热键监听
            if hasattr(self, 'hotkey_listener_running'):
                self.hotkey_listener_running = False
            
            # 关闭任务面板窗口
            try:
                self.task_panel.destroy()
            except Exception as e:
                print(f"关闭任务面板窗口时出错: {e}")
            
            # 取消所有快捷键
            try:
                self.hotkey_manager.unregister_all()
            except Exception as e:
                print(f"取消快捷键时出错: {e}")
            
            # 关闭程序
            self.root.destroy()
            
        except Exception as e:
            print(f"程序退出时发生错误: {str(e)}")
            self.root.destroy()
    
    def auto_save_bag_defaults(self):
        """自动保存背包默认配置"""
        try:
            # 获取UI中的值
            cell_size = int(self.ui.default_cell_size_var.get())
            width = int(self.ui.default_bag_width_var.get())
            height = int(self.ui.default_bag_height_var.get())
            first_slot_x = int(self.ui.default_first_slot_x_var.get())
            first_slot_y = int(self.ui.default_first_slot_y_var.get())
            
            # 验证值的合理性（静默验证，不显示错误弹窗）
            if not (20 <= cell_size <= 100):
                return
            
            if not (1 <= width <= 20):
                return
            
            if not (1 <= height <= 20):
                return
            
            # 保存到任务管理器的默认配置
            config = InventoryConfig(
                cell_size=cell_size,
                width=width,
                height=height,
                first_slot_x=first_slot_x,
                first_slot_y=first_slot_y,
            )
            self.task_manager.default_inventory_config = config
            self.config_repository.save_default_inventory(config)
            
            # 更新坐标状态显示
            if hasattr(self.ui, 'coord_status_var'):
                if first_slot_x == -1 or first_slot_y == -1:
                    self.ui.coord_status_var.set("未设置坐标")
                else:
                    self.ui.coord_status_var.set(f"坐标: ({first_slot_x}, {first_slot_y})")
            
            # 静默保存，只在状态栏显示
            self.update_status("背包默认配置已自动保存")
            
        except ValueError:
            return
        except Exception as e:
            # 保存失败时在状态栏显示错误
            self.update_status(f"保存配置失败: {str(e)}")
    
    def load_bag_defaults(self):
        """加载背包默认配置"""
        try:
            config = self.config_repository.load_default_inventory(InventoryConfig())
            self.task_manager.default_inventory_config = config
            self.ui.default_cell_size_var.set(str(config.cell_size))
            self.ui.default_bag_width_var.set(str(config.width))
            self.ui.default_bag_height_var.set(str(config.height))
            self.ui.default_first_slot_x_var.set(str(config.first_slot_x))
            self.ui.default_first_slot_y_var.set(str(config.first_slot_y))
            if hasattr(self.ui, 'coord_status_var'):
                if config.first_slot_x == -1 or config.first_slot_y == -1:
                    self.ui.coord_status_var.set("未设置坐标")
                else:
                    self.ui.coord_status_var.set(
                        f"坐标: ({config.first_slot_x}, {config.first_slot_y})"
                    )
            self.update_status("背包默认配置已加载")
        except ConfigError as exc:
            self.update_status(f"加载背包默认配置失败: {exc}")
