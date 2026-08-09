# -*- coding: utf-8 -*-
"""TaskEditor 进一步拆分的界面职责。"""

class ConditionDialogFormattingMixin:
    def create_reforge_dialog(self, current_params=None):
        """创建洗物品对话框，直接使用多条件组模式"""
        return self.create_multi_condition_dialog(current_params)
    
    def truncate_text(self, text, max_length=30):
        """截断过长的文本并添加省略号"""
        if len(text) <= max_length:
            return text
        return text[:max_length-3] + "..."

    @staticmethod
    def format_key_display_name(key):
        """将Tk键名转换为适合用户阅读的名称。"""
        normalized_key = str(key or '').strip().lower()
        key_names = {
            'control_l': '左 Ctrl 键',
            'control_r': '右 Ctrl 键',
            'ctrl_l': '左 Ctrl 键',
            'ctrl_r': '右 Ctrl 键',
            'ctrl': 'Ctrl 键',
            'shift_l': '左 Shift 键',
            'shift_r': '右 Shift 键',
            'shift': 'Shift 键',
            'alt_l': '左 Alt 键',
            'alt_r': '右 Alt 键',
            'alt': 'Alt 键',
            'win_l': '左 Win 键',
            'win_r': '右 Win 键',
            'super_l': '左 Win 键',
            'super_r': '右 Win 键',
            'return': 'Enter 键',
            'kp_enter': '小键盘 Enter 键',
            'escape': 'Esc 键',
            'space': '空格键',
            'backspace': '退格键',
            'tab': 'Tab 键',
            'delete': '删除键',
            'insert': '插入键',
            'home': 'Home 键',
            'end': 'End 键',
            'prior': 'Page Up 键',
            'next': 'Page Down 键',
            'up': '上方向键',
            'down': '下方向键',
            'left': '左方向键',
            'right': '右方向键',
            'caps_lock': 'Caps Lock 键',
            'num_lock': 'Num Lock 键',
            'scroll_lock': 'Scroll Lock 键',
            'print': 'Print Screen 键',
            'snapshot': 'Print Screen 键',
            'pause': 'Pause 键',
            'comma': '逗号键',
            'period': '句号键',
            'minus': '减号键',
            'equal': '等号键',
            'semicolon': '分号键',
            'apostrophe': '单引号键',
            'slash': '斜杠键',
            'backslash': '反斜杠键',
            'grave': '反引号键',
            'bracketleft': '左方括号键',
            'bracketright': '右方括号键',
        }

        if not normalized_key:
            return '未设置按键'
        if normalized_key in key_names:
            return key_names[normalized_key]
        if len(normalized_key) == 1:
            return f'{normalized_key.upper()} 键'
        if normalized_key.startswith('f') and normalized_key[1:].isdigit():
            return f'{normalized_key.upper()} 键'
        if normalized_key.startswith('kp_'):
            keypad_key = normalized_key[3:].replace('_', ' ').upper()
            return f'小键盘 {keypad_key} 键'

        readable_key = normalized_key.replace('_', ' ').title()
        return f'{readable_key} 键'

    @classmethod
    def format_keyboard_description(cls, action, key):
        """生成自然、统一的键盘操作描述。"""
        key_name = cls.format_key_display_name(key)
        if action == 'press':
            return f'按一下 {key_name}'
        if action == 'keydown':
            return f'按住{key_name}'
        if action == 'keyup':
            return f'松开{key_name}'
        return f'操作{key_name}'
    
