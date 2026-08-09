# -*- coding: utf-8 -*-
"""
快捷键管理模块
统一管理所有快捷键的注册、取消注册、配置保存等功能
"""
from tkinter import messagebox

from poe_tool.infrastructure.lazy_module import LazyModule
from poe_tool.infrastructure.hotkey_bootstrap import HotkeyBootstrap


keyboard = LazyModule("keyboard")


class HotkeyManager:
    """统一的快捷键管理器"""
    
    def __init__(self, app_instance):
        self.app = app_instance
        self.registered_hotkeys = {}  # 存储已注册的快捷键
        self.emergency_stop_registered = False  # ESC紧急停止键是否已注册
        self.bootstrap = HotkeyBootstrap(self)
        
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
    
    def register_hotkey(
        self,
        hotkey_type,
        callback,
        press_callback=None,
        release_callback=None,
        save_config=True,
    ):
        """注册单键或组合键，并同步状态与设置。"""
        config = self.hotkey_configs.get(hotkey_type)
        if config is None:
            return self._report_registration_error(
                hotkey_type,
                ValueError(f"未知的快捷键类型: {hotkey_type}"),
            )
        try:
            hotkey = getattr(self.app.ui, config["var_name"]).get().lower().strip()
            status = getattr(self.app.ui, config["status_var_name"])
            self.unregister_hotkey(hotkey_type)
            setattr(self.app, config["registered_attr"], False)
            if not hotkey:
                return self._cancel_binding(hotkey_type, config, status, save_config)
            self._register_binding(
                hotkey_type,
                hotkey,
                callback,
                press_callback,
                release_callback,
            )
            self._record_binding(
                hotkey_type,
                hotkey,
                callback,
                press_callback,
                release_callback,
                config,
                status,
            )
            if save_config:
                self._save_hotkey(hotkey_type, hotkey)
            return True
        except Exception as exc:
            return self._report_registration_error(hotkey_type, exc)

    def _register_binding(self, hotkey_type, hotkey, callback, press, release):
        if "+" in hotkey:
            if press and release:
                keyboard.add_hotkey(
                    hotkey,
                    self._toggle_callback(hotkey_type, press, release),
                )
            else:
                keyboard.add_hotkey(hotkey, lambda: callback(None))
        elif press and release:
            keyboard.on_press_key(hotkey, press)
            keyboard.on_release_key(hotkey, release)
        else:
            keyboard.on_press_key(hotkey, callback)

    def _toggle_callback(self, hotkey_type, press, release):
        def toggle():
            attribute = f"continuous_{hotkey_type}_clicking"
            if getattr(self.app, attribute, False):
                release(None)
            else:
                press(None)
        return toggle

    def _record_binding(
        self,
        hotkey_type,
        hotkey,
        callback,
        press,
        release,
        config,
        status,
    ):
        self.registered_hotkeys[hotkey_type] = {
            "hotkey_string": hotkey,
            "is_combination": "+" in hotkey,
            "callback": callback,
            "press_callback": press,
            "release_callback": release,
        }
        setattr(self.app, config["current_key_attr"], hotkey)
        setattr(self.app, config["registered_attr"], True)
        status.set(f"已设置: {hotkey.upper()}")
        self.app.update_status(f"{config['name']}快捷键 {hotkey.upper()} 设置成功")

    def _cancel_binding(self, hotkey_type, config, status, save_config):
        status.set("已取消")
        self.app.update_status(f"{config['name']}快捷键已取消")
        if save_config:
            self._save_hotkey(hotkey_type, "")
        return True

    def _save_hotkey(self, hotkey_type, hotkey):
        self.app.task_manager.app_settings[f"{hotkey_type}_hotkey"] = hotkey
        self.app.task_manager.save_app_settings()

    def _report_registration_error(self, hotkey_type, exc):
        config = self.hotkey_configs.get(hotkey_type, {})
        status_name = config.get("status_var_name")
        if status_name and hasattr(self.app.ui, status_name):
            getattr(self.app.ui, status_name).set("设置失败")
        message = f"{config.get('name', hotkey_type)}快捷键设置失败: {exc}"
        self.app.update_status(message)
        messagebox.showerror("错误", message)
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
        return self.bootstrap.register_emergency_stop()

    def auto_register_hotkeys(self):
        return self.bootstrap.auto_register_hotkeys()

    def get_hotkey_config(self, hotkey_type):
        """获取快捷键配置"""
        return self.hotkey_configs.get(hotkey_type)
