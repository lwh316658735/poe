"""快捷键启动恢复与紧急停止注册。"""

from __future__ import annotations

import traceback

from poe_tool.infrastructure.lazy_module import LazyModule


keyboard = LazyModule("keyboard")


class HotkeyBootstrap:
    def __init__(self, manager):
        object.__setattr__(self, "_manager", manager)

    def __getattr__(self, name):
        return getattr(self._manager, name)

    def __setattr__(self, name, value):
        setattr(self._manager, name, value)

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
                    
                    self._cancel_pending_reforge_start()
                    
                    # 显示停止信息
                    print(f"[调试] ESC停止完成，停止了{stopped_count}个任务")
                    if stopped_count > 0:
                        self.app.update_status(f"ESC紧急停止：已停止{stopped_count}个洗练任务")
                    else:
                        self.app.update_status("ESC紧急停止：当前没有运行中的洗练任务")
                        
                except Exception as e:
                    print(f"ESC紧急停止执行失败: {e}")
                    traceback.print_exc()
            
            # 注册ESC键
            keyboard.on_press_key('esc', lambda e: emergency_stop_callback())
            self.emergency_stop_registered = True
            
            print("[信息] ESC紧急停止键已启用")
            
            return True
            
        except Exception as e:
            print(f"注册ESC紧急停止键失败: {e}")
            return False

    def _cancel_pending_reforge_start(self):
        if hasattr(self.app, "reforge_starting"):
            print(f"[调试] 重置启动标志，当前值={self.app.reforge_starting}")
            self.app.reforge_starting = False
        if hasattr(self.app, "reforge_start_cancel_event"):
            self.app.reforge_start_cancel_event.set()

    def auto_register_hotkeys(self):
        """注册设置中已有的快捷键，并始终恢复状态回调。"""
        original_update_status = self.app.update_status

        def report_errors_only(message):
            if "失败" in message or "错误" in message:
                original_update_status(message)

        self.app.update_status = report_errors_only
        try:
            for definition in self._automatic_hotkey_definitions():
                self._register_configured_hotkey(definition, original_update_status)
            self.register_emergency_stop()
        except Exception as exc:
            print(f"自动注册快捷键失败: {exc}")
        finally:
            self.app.update_status = original_update_status

    def _automatic_hotkey_definitions(self):
        return (
            (
                "left",
                "left_hotkey_var",
                self.app.start_left_continuous_click,
                self.app.stop_left_continuous_click,
            ),
            (
                "right",
                "right_hotkey_var",
                self.app.start_right_continuous_click,
                self.app.stop_right_continuous_click,
            ),
            ("task_control", "task_control_hotkey_var", None, None),
            ("reforge", "reforge_hotkey_var", None, None),
            ("collect", "collect_hotkey_var", None, None),
        )

    def _register_configured_hotkey(self, definition, report):
        hotkey_type, variable_name, press, release = definition
        if not hasattr(self.app.ui, variable_name):
            return
        variable = getattr(self.app.ui, variable_name)
        if not variable.get():
            return
        callback = self._callback_for(hotkey_type, press)
        success = self.register_hotkey(
            hotkey_type,
            callback,
            press,
            release,
            save_config=False,
        )
        if success:
            name = self.hotkey_configs[hotkey_type]["name"]
            report(f"已加载{name}快捷键: {variable.get().upper()}")

    def _callback_for(self, hotkey_type, press):
        if press is not None:
            return press
        callbacks = {
            "task_control": self.app.on_task_control_hotkey_pressed,
            "reforge": self.app.on_reforge_hotkey_pressed,
            "collect": self.app.on_collect_hotkey_pressed,
        }
        return callbacks[hotkey_type]
