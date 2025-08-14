# -*- coding: utf-8 -*-
"""
快捷键管理模块
统一管理所有快捷键的注册、取消注册、配置保存等功能
"""
import keyboard
from tkinter import messagebox


class HotkeyManager:
    """统一的快捷键管理器"""
    
    def __init__(self, app_instance):
        self.app = app_instance
        self.registered_hotkeys = {}  # 存储已注册的快捷键
        self.emergency_stop_registered = False  # ESC紧急停止键是否已注册
        
        # 快捷键映射表
        self.hotkey_configs = {
            'left': {
                'name': '左键',
                'var_name': 'left_hotkey_var',
                'status_var_name': 'left_hotkey_status_var',
                'current_key_attr': 'current_left_hotkey',
                'registered_attr': 'left_hotkey_registered',
                'default_key': 'f1'
            },
            'right': {
                'name': '右键',
                'var_name': 'right_hotkey_var',
                'status_var_name': 'right_hotkey_status_var',
                'current_key_attr': 'current_right_hotkey',
                'registered_attr': 'right_hotkey_registered',
                'default_key': 'f2'
            },
            'task_control': {
                'name': '定时任务控制',
                'var_name': 'task_control_hotkey_var',
                'status_var_name': 'task_control_hotkey_status_var',
                'current_key_attr': 'current_task_control_hotkey',
                'registered_attr': 'task_control_hotkey_registered',
                'default_key': ''
            },
            'reforge': {
                'name': '洗练任务',
                'var_name': 'reforge_hotkey_var',
                'status_var_name': 'reforge_hotkey_status_var',
                'current_key_attr': 'current_reforge_hotkey',
                'registered_attr': 'reforge_hotkey_registered',
                'default_key': ''
            },

            'collect': {
                'name': '采集',
                'var_name': 'collect_hotkey_var',
                'status_var_name': 'collect_hotkey_status_var',
                'current_key_attr': 'current_collect_hotkey',
                'registered_attr': 'collect_hotkey_registered',
                'default_key': ''
            }
        }
    
    def register_hotkey(self, hotkey_type, callback, press_callback=None, release_callback=None, save_config=True):
        """统一注册快捷键方法"""
        try:
            config = self.hotkey_configs.get(hotkey_type)
            if not config:
                raise ValueError(f"未知的快捷键类型: {hotkey_type}")
            
            # 获取快捷键字符串（从UI获取大写，转换为小写用于注册）
            hotkey_var = getattr(self.app.ui, config['var_name'])
            hotkey_string = hotkey_var.get().lower().strip()
            
            # 获取状态变量
            status_var = getattr(self.app.ui, config['status_var_name'])
            
            # 先取消已有的快捷键
            if hotkey_type in self.registered_hotkeys:
                self.unregister_hotkey(hotkey_type)
            
            # 更新注册状态
            setattr(self.app, config['registered_attr'], False)
            
            if not hotkey_string:
                status_var.set("已取消")
                self.app.update_status(f"{config['name']}快捷键已取消")
                # 保存到配置
                if save_config:
                    self.app.task_manager.app_settings[f'{hotkey_type}_hotkey'] = ""
                    self.app.task_manager.save_app_settings()
                return True
            
            # 处理组合键和单键
            success = False
            if '+' in hotkey_string:
                # 组合键使用add_hotkey
                if press_callback and release_callback:
                    # 对于需要按下和释放的组合键，创建一个切换函数
                    def make_toggle(htype, press_cb, release_cb):
                        def toggle_callback():
                            if htype == 'left':
                                clicking_attr = 'continuous_left_clicking'
                            elif htype == 'right':
                                clicking_attr = 'continuous_right_clicking'
                            else:
                                clicking_attr = f'continuous_{htype}_clicking'
                                
                            if not getattr(self.app, clicking_attr, False):
                                press_cb(None)
                            else:
                                release_cb(None)
                        return toggle_callback
                    keyboard.add_hotkey(hotkey_string, make_toggle(hotkey_type, press_callback, release_callback))
                else:
                    # 为组合键创建包装函数，传递None作为事件参数
                    def make_wrapper(cb):
                        return lambda: cb(None)
                    keyboard.add_hotkey(hotkey_string, make_wrapper(callback))
                success = True
            else:
                # 单键处理
                if press_callback and release_callback:
                    keyboard.on_press_key(hotkey_string, press_callback)
                    keyboard.on_release_key(hotkey_string, release_callback)
                else:
                    keyboard.on_press_key(hotkey_string, callback)
                success = True
            
            if success:
                # 记录注册信息
                self.registered_hotkeys[hotkey_type] = {
                    'hotkey_string': hotkey_string,
                    'is_combination': '+' in hotkey_string,
                    'callback': callback,
                    'press_callback': press_callback,
                    'release_callback': release_callback
                }
                
                # 更新状态
                setattr(self.app, config['current_key_attr'], hotkey_string)
                setattr(self.app, config['registered_attr'], True)
                status_var.set(f"已设置: {hotkey_string.upper()}")
                self.app.update_status(f"{config['name']}快捷键 {hotkey_string.upper()} 设置成功")
                
                # 保存到配置
                if save_config:
                    self.app.task_manager.app_settings[f'{hotkey_type}_hotkey'] = hotkey_string
                    self.app.task_manager.save_app_settings()
                
                return True
            
        except Exception as e:
            config = self.hotkey_configs.get(hotkey_type, {})
            status_var_name = config.get('status_var_name')
            if status_var_name and hasattr(self.app.ui, status_var_name):
                status_var = getattr(self.app.ui, status_var_name)
                status_var.set("设置失败")
            
            error_msg = f"{config.get('name', hotkey_type)}快捷键设置失败: {str(e)}"
            self.app.update_status(error_msg)
            messagebox.showerror("错误", error_msg)
            return False
    
    def unregister_hotkey(self, hotkey_type):
        """取消注册快捷键"""
        try:
            if hotkey_type not in self.registered_hotkeys:
                return True
                
            hotkey_info = self.registered_hotkeys[hotkey_type]
            hotkey_string = hotkey_info['hotkey_string']
            
            if hotkey_info['is_combination']:
                keyboard.remove_hotkey(hotkey_string)
            else:
                keyboard.unhook_key(hotkey_string)
            
            del self.registered_hotkeys[hotkey_type]
            
            # 更新注册状态
            config = self.hotkey_configs.get(hotkey_type)
            if config:
                setattr(self.app, config['registered_attr'], False)
            
            return True
            
        except Exception as e:
            config = self.hotkey_configs.get(hotkey_type, {})
            print(f"取消{config.get('name', hotkey_type)}快捷键失败: {e}")
            return False
    
    def unregister_all(self):
        """取消所有快捷键注册"""
        for hotkey_type in list(self.registered_hotkeys.keys()):
            self.unregister_hotkey(hotkey_type)
        
        # 取消ESC紧急停止键
        if self.emergency_stop_registered:
            try:
                keyboard.unhook_key('esc')
                self.emergency_stop_registered = False
            except Exception as e:
                print(f"取消ESC紧急停止键失败: {e}")
    
    def load_hotkeys_from_config(self):
        """从配置文件加载快捷键设置"""
        try:
            settings = self.app.task_manager.app_settings
            
            for hotkey_type, config in self.hotkey_configs.items():
                # 从配置中获取快捷键
                hotkey_value = settings.get(f'{hotkey_type}_hotkey', config['default_key'])
                
                if hotkey_value:
                    # 设置到UI变量（显示大写）
                    hotkey_var = getattr(self.app.ui, config['var_name'])
                    hotkey_var.set(hotkey_value.upper())
                    
                    # 设置到app属性（保持小写用于注册）
                    setattr(self.app, config['current_key_attr'], hotkey_value)
                
        except Exception as e:
            print(f"加载快捷键配置失败: {e}")
    
    def register_emergency_stop(self):
        """注册ESC紧急停止键"""
        try:
            if self.emergency_stop_registered:
                return True
                
            def emergency_stop_callback():
                """ESC紧急停止回调函数"""
                try:
                    print(f"[调试] ESC键被按下，开始紧急停止...")
                    
                    # 停止所有运行中的洗练任务
                    stopped_count = 0
                    print(f"[调试] 检查洗练任务，共有{len(self.app.task_manager.reforge_tasks)}个任务")
                    
                    for task_id, task in self.app.task_manager.reforge_tasks.items():
                        print(f"[调试] 任务{task_id}: 运行状态={getattr(task, 'is_running', False)}")
                        if hasattr(task, 'is_running') and task.is_running:
                            print(f"[调试] 正在停止任务{task_id}")
                            self.app.task_manager.stop_reforge_task(task.id)
                            stopped_count += 1
                    
                    # 重置启动标志
                    if hasattr(self.app, 'reforge_starting'):
                        print(f"[调试] 重置启动标志，当前值={self.app.reforge_starting}")
                        self.app.reforge_starting = False
                    
                    # 显示停止信息
                    print(f"[调试] ESC停止完成，停止了{stopped_count}个任务")
                    if stopped_count > 0:
                        self.app.update_status(f"ESC紧急停止：已停止{stopped_count}个洗练任务")
                    else:
                        self.app.update_status("ESC紧急停止：当前没有运行中的洗练任务")
                        
                except Exception as e:
                    print(f"ESC紧急停止执行失败: {e}")
                    import traceback
                    traceback.print_exc()
            
            # 注册ESC键
            keyboard.on_press_key('esc', lambda e: emergency_stop_callback())
            self.emergency_stop_registered = True
            
            print("[信息] ESC紧急停止键已启用")
            
            return True
            
        except Exception as e:
            print(f"注册ESC紧急停止键失败: {e}")
            return False

    def auto_register_hotkeys(self):
        """自动注册所有已配置的快捷键"""
        try:
            # 静默注册，不显示设置成功消息
            original_update_status = self.app.update_status
            def silent_update_status(message):
                # 只有在包含"失败"时才显示消息
                if "失败" in message or "错误" in message:
                    original_update_status(message)
            
            self.app.update_status = silent_update_status
            
            # 左键快捷键 - 需要按下和释放回调
            if hasattr(self.app.ui, 'left_hotkey_var') and self.app.ui.left_hotkey_var.get():
                success = self.register_hotkey('left', 
                                             self.app.start_left_continuous_click,
                                             self.app.start_left_continuous_click,
                                             self.app.stop_left_continuous_click,
                                             save_config=False)
                if success:
                    original_update_status(f"已加载左键快捷键: {self.app.ui.left_hotkey_var.get().upper()}")
            
            # 右键快捷键 - 需要按下和释放回调
            if hasattr(self.app.ui, 'right_hotkey_var') and self.app.ui.right_hotkey_var.get():
                success = self.register_hotkey('right',
                                             self.app.start_right_continuous_click,
                                             self.app.start_right_continuous_click,
                                             self.app.stop_right_continuous_click,
                                             save_config=False)
                if success:
                    original_update_status(f"已加载右键快捷键: {self.app.ui.right_hotkey_var.get().upper()}")
            
            # 任务控制快捷键
            if hasattr(self.app.ui, 'task_control_hotkey_var') and self.app.ui.task_control_hotkey_var.get():
                success = self.register_hotkey('task_control', self.app.on_task_control_hotkey_pressed, save_config=False)
                if success:
                    original_update_status(f"已加载任务控制快捷键: {self.app.ui.task_control_hotkey_var.get().upper()}")
            
            # 洗练快捷键
            if hasattr(self.app.ui, 'reforge_hotkey_var') and self.app.ui.reforge_hotkey_var.get():
                success = self.register_hotkey('reforge', self.app.on_reforge_hotkey_pressed, save_config=False)
                if success:
                    original_update_status(f"已加载洗练快捷键: {self.app.ui.reforge_hotkey_var.get().upper()}")
            

            # 采集快捷键
            if hasattr(self.app.ui, 'collect_hotkey_var') and self.app.ui.collect_hotkey_var.get():
                success = self.register_hotkey('collect', self.app.on_collect_hotkey_pressed, save_config=False)
                if success:
                    original_update_status(f"已加载采集快捷键: {self.app.ui.collect_hotkey_var.get().upper()}")
            
            # 恢复原来的update_status函数
            self.app.update_status = original_update_status
            
            # 注册ESC紧急停止键
            self.register_emergency_stop()
                
        except Exception as e:
            print(f"自动注册快捷键失败: {e}")
            # 确保恢复原来的update_status函数
            if 'original_update_status' in locals():
                self.app.update_status = original_update_status
    
    def get_hotkey_config(self, hotkey_type):
        """获取快捷键配置"""
        return self.hotkey_configs.get(hotkey_type)