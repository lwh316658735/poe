"""POE 窗口状态变化监听。"""

from __future__ import annotations


class WindowMonitor:
    def __init__(self, manager):
        object.__setattr__(self, "_manager", manager)

    def __getattr__(self, name):
        return getattr(self._manager, name)

    def __setattr__(self, name, value):
        setattr(self._manager, name, value)

    def register_window_change_callback(self, callback):
        """注册窗口变化回调函数"""
        if callback not in self._window_change_callbacks:
            self._window_change_callbacks.append(callback)
    
    def unregister_window_change_callback(self, callback):
        """取消注册窗口变化回调函数"""
        if callback in self._window_change_callbacks:
            self._window_change_callbacks.remove(callback)
    
    def get_current_window_state(self):
        """获取当前POE窗口状态"""
        if not self.find_poe_window():
            return None
        
        if self.poe_hwnd:
            client_rect = self.get_client_rect(self.poe_hwnd)
            if client_rect:
                x, y, width, height = client_rect
                return (self.poe_hwnd, width, height, x, y)
        
        return None
    
    def check_window_changes(self):
        """检查窗口状态是否发生变化"""
        current_state = self.get_current_window_state()
        
        # 检查是否有变化
        changed = False
        change_info = {}
        
        if self._last_window_state != current_state:
            changed = True
            
            # 分析变化类型
            if self._last_window_state is None and current_state is not None:
                change_info['type'] = 'window_found'
                change_info['message'] = 'POE窗口已找到'
            elif self._last_window_state is not None and current_state is None:
                change_info['type'] = 'window_lost'
                change_info['message'] = 'POE窗口已丢失'
            elif self._last_window_state is not None and current_state is not None:
                last_hwnd, last_width, last_height, last_x, last_y = self._last_window_state
                curr_hwnd, curr_width, curr_height, curr_x, curr_y = current_state
                
                if last_hwnd != curr_hwnd:
                    change_info['type'] = 'window_changed'
                    change_info['message'] = 'POE窗口句柄已改变'
                elif (last_width, last_height) != (curr_width, curr_height):
                    change_info['type'] = 'size_changed'
                    change_info['message'] = f'窗口大小已改变: {last_width}x{last_height} → {curr_width}x{curr_height}'
                    change_info['old_size'] = (last_width, last_height)
                    change_info['new_size'] = (curr_width, curr_height)
                elif (last_x, last_y) != (curr_x, curr_y):
                    change_info['type'] = 'position_changed'
                    change_info['message'] = f'窗口位置已改变: ({last_x},{last_y}) → ({curr_x},{curr_y})'
                    change_info['old_position'] = (last_x, last_y)
                    change_info['new_position'] = (curr_x, curr_y)
            
            # 更新状态
            self._last_window_state = current_state
            
            # 触发回调函数
            if changed and self._window_change_callbacks:
                change_info['current_state'] = current_state
                for callback in self._window_change_callbacks:
                    try:
                        callback(change_info)
                    except Exception as e:
                        print(f"窗口变化回调函数执行错误: {e}")
        
        return changed, change_info

