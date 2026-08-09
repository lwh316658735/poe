# -*- coding: utf-8 -*-
"""UIComponents 提取的界面职责。"""

import tkinter as tk
from tkinter import ttk

from poe_tool.infrastructure.lazy_module import LazyModule


keyboard = LazyModule("keyboard")
KEY_NAME_MAPPING = {
    "ctrl": "ctrl",
    "alt": "alt",
    "shift": "shift",
    "cmd": "cmd",
    "win": "win",
    "windows": "win",
    "right ctrl": "ctrl",
    "right alt": "alt",
    "right shift": "shift",
    "rctrl": "ctrl",
    "ralt": "alt",
    "rshift": "shift",
    "left ctrl": "ctrl",
    "left alt": "alt",
    "left shift": "shift",
    "lctrl": "ctrl",
    "lalt": "alt",
    "lshift": "shift",
    "space": "space",
    "enter": "enter",
    "tab": "tab",
    "backspace": "backspace",
    "delete": "delete",
    "escape": "escape",
    "esc": "escape",
}
MODIFIER_KEYS = {"ctrl", "alt", "shift", "win", "cmd"}


class HotkeyCaptureViewMixin:
    def on_hotkey_entry_focus_in(self, event, target_var, target_entry):
        """处理快捷键输入框获得焦点事件，防止在切换tab时自动开始捕获"""
        return None
    
    def start_hotkey_capture(self, target_var, target_entry):
        """开始捕获快捷键"""
        if self.capturing_hotkey:
            return
            
        self.capturing_hotkey = True
        self.current_capture_var = target_var
        self.current_capture_entry = target_entry
        self.captured_keys.clear()
        
        # 保存原始值，用于取消时还原
        self.original_hotkey_value = target_var.get()
        
        # 清空当前输入框内容并禁用输入框
        target_var.set("按下快捷键...")
        target_entry.config(state='readonly')
        
        # 设置键盘监听，使用suppress参数阻止事件传播
        try:
            self.capture_hook = keyboard.hook(self.on_key_event, suppress=True)
        except Exception as e:
            if hasattr(self.callbacks, 'update_status'):
                self.callbacks['update_status'](f"快捷键捕获启动失败: {str(e)}")
            self.capturing_hotkey = False
            target_entry.config(state='normal')
    
    def stop_hotkey_capture(self):
        """停止捕获快捷键"""
        if not self.capturing_hotkey:
            return
            
        self.capturing_hotkey = False
        
        # 移除键盘监听
        if self.capture_hook:
            try:
                keyboard.unhook(self.capture_hook)
                self.capture_hook = None
            except Exception as exc:
                print(f"移除快捷键捕获监听失败: {exc}")
        
        # 恢复输入框状态
        if self.current_capture_entry:
            self.current_capture_entry.config(state='normal')
        
        # 如果捕获到快捷键，自动保存并生效
        if self.captured_keys and self.current_capture_var:
            hotkey_string = self.current_capture_var.get()
            if hotkey_string and hotkey_string != "按下快捷键..." and hotkey_string != "已取消":
                self.auto_apply_hotkey()
                # 设置完成后让输入框失去焦点
                if self.current_capture_entry:
                    self.current_capture_entry.master.focus_set()
        
        # 如果没有捕获到按键，恢复原值
        if not self.captured_keys and self.current_capture_var:
            # 还原之前保存的原始值
            if hasattr(self, 'original_hotkey_value'):
                self.current_capture_var.set(self.original_hotkey_value)
                self.original_hotkey_value = None
            else:
                self.current_capture_var.set("")
        
        self.current_capture_var = None
        self.current_capture_entry = None
        self.captured_keys.clear()
    
    def on_key_event(self, event):
        """处理按键事件"""
        if not self.capturing_hotkey or not self.current_capture_var:
            return
        if event.event_type != keyboard.KEY_DOWN:
            return
        key_name = event.name.lower()
        if key_name in {"escape", "esc"}:
            self._cancel_active_capture()
            return
        mapped_key = KEY_NAME_MAPPING.get(key_name, key_name)
        self.captured_keys.add(mapped_key)
        self._complete_capture_if_ready(mapped_key)

    def _cancel_active_capture(self):
        self.current_capture_var.set("")
        self.captured_keys.clear()
        self.cancel_hotkey_binding()
        self.capturing_hotkey = False
        if self.capture_hook:
            try:
                keyboard.unhook(self.capture_hook)
                self.capture_hook = None
            except Exception as exc:
                print(f"取消快捷键捕获监听失败: {exc}")
        if self.current_capture_entry:
            self.current_capture_entry.config(state='normal')
            self.current_capture_entry.master.focus_set()
        self.current_capture_var = None
        self.current_capture_entry = None
        self.original_hotkey_value = None

    def _complete_capture_if_ready(self, mapped_key):
        if len(self.captured_keys) == 1 and mapped_key not in MODIFIER_KEYS:
            self.current_capture_var.set(mapped_key.upper())
            self.stop_hotkey_capture()
            return
        if len(self.captured_keys) < 2:
            return
        combination = "+".join(key.upper() for key in self._ordered_keys())
        self.current_capture_var.set(combination)
        self.stop_hotkey_capture()

    def _ordered_keys(self):
        keys = sorted(self.captured_keys - MODIFIER_KEYS)
        modifiers = [
            modifier
            for modifier in ("ctrl", "alt", "shift", "win", "cmd")
            if modifier in self.captured_keys
        ]
        return [*modifiers, *keys]
    
    def auto_apply_hotkey(self):
        """自动应用捕获的快捷键"""
        if not hasattr(self, 'callbacks') or not self.current_capture_var:
            return
            
        # 确定快捷键类型
        hotkey_type = None
        if self.current_capture_var == self.left_hotkey_var:
            hotkey_type = 'left'
        elif self.current_capture_var == self.right_hotkey_var:
            hotkey_type = 'right'
        elif self.current_capture_var == self.task_control_hotkey_var:
            hotkey_type = 'task_control'
        elif self.current_capture_var == self.reforge_hotkey_var:
            hotkey_type = 'reforge'
        elif self.current_capture_var == self.collect_hotkey_var:
            hotkey_type = 'collect'
        
        if hotkey_type and hasattr(self.callbacks, 'get') and 'apply_hotkey' in self.callbacks:
            self.callbacks['apply_hotkey'](hotkey_type)
    
    def cancel_hotkey_binding(self):
        """取消快捷键绑定"""
        if not hasattr(self, 'callbacks') or not self.current_capture_var:
            return
            
        # 确定快捷键类型
        hotkey_type = None
        if self.current_capture_var == self.left_hotkey_var:
            hotkey_type = 'left'
        elif self.current_capture_var == self.right_hotkey_var:
            hotkey_type = 'right'
        elif self.current_capture_var == self.task_control_hotkey_var:
            hotkey_type = 'task_control'
        elif self.current_capture_var == self.reforge_hotkey_var:
            hotkey_type = 'reforge'
        elif self.current_capture_var == self.collect_hotkey_var:
            hotkey_type = 'collect'
        
        if hotkey_type and hasattr(self.callbacks, 'get') and 'cancel_hotkey' in self.callbacks:
            self.callbacks['cancel_hotkey'](hotkey_type)
    
    def handle_entry_escape(self, entry):
        """处理输入框ESC按键"""
        # 让输入框失去焦点
        entry.master.focus_set()
    
    def on_tab_changed(self, event):
        """处理tab切换事件，防止快捷键输入框自动获得焦点"""
        # 延迟执行，让tab切换完成
        def fix_focus():
            try:
                # 将焦点设置到notebook本身，而不是其中的输入框
                self.notebook.focus_set()
            except tk.TclError as exc:
                print(f"切换标签页后恢复焦点失败: {exc}")
        
        # 延迟执行以确保tab切换完成
        self.root.after(10, fix_focus)
    
    def on_root_click(self, event):
        """处理根窗口点击事件，让快捷键输入框失去焦点"""
        # 检查是否正在录制快捷键
        if self.capturing_hotkey and self.current_capture_entry:
            # 检查点击的不是当前正在录制的输入框
            if event.widget != self.current_capture_entry:
                # 让当前输入框失去焦点，这会触发FocusOut事件
                self.root.focus_set()
    
    def bind_click_events_to_all_widgets(self):
        """给所有容器控件添加点击事件"""
        def bind_recursive(widget):
            # 跳过Entry控件，避免影响正常输入
            if isinstance(widget, tk.Entry) or isinstance(widget, ttk.Entry):
                return
            
            # 给当前控件绑定点击事件
            try:
                widget.bind('<Button-1>', self.on_root_click, add=True)
            except (AttributeError, tk.TclError) as exc:
                print(f"绑定控件点击事件失败: {exc}")
            
            # 递归处理子控件
            for child in widget.winfo_children():
                bind_recursive(child)
        
        # 从根窗口开始递归绑定
        bind_recursive(self.root)
    
    def on_log_level_changed(self, event=None):
        """处理日志级别下拉框选择变化"""
        try:
            # 调用回调函数更新日志级别
            if 'set_log_level' in self.callbacks:
                self.callbacks['set_log_level']()
        except Exception as e:
            print(f"处理日志级别变化失败: {e}")
    
    # =========================== 辅助方法 ===========================
    
