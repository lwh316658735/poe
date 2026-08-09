"""按进程定位 POE 窗口。"""

import ctypes
from ctypes import wintypes

from poe_tool.infrastructure.lazy_module import LazyModule


psutil = LazyModule("psutil")


class WindowLocator:
    def __init__(self, manager):
        object.__setattr__(self, "_manager", manager)

    def __getattr__(self, name):
        return getattr(self._manager, name)

    def __setattr__(self, name, value):
        setattr(self._manager, name, value)

    def find_poe_window(self):
        """查找POE窗口"""
        try:
            found_hwnd = None
            
            # 首先通过进程名查找
            for proc in psutil.process_iter(['pid', 'name']):
                try:
                    if proc.info['name'] == self.target_process_name:
                        pid = proc.info['pid']
                        
                        # 定义枚举窗口的回调函数
                        def enum_windows_callback(hwnd, lParam):
                            nonlocal found_hwnd
                            try:
                                # 获取窗口对应的进程ID
                                window_pid = wintypes.DWORD()
                                ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
                                
                                if window_pid.value == pid:
                                    # 检查窗口是否可见
                                    if ctypes.windll.user32.IsWindowVisible(hwnd):
                                        # 获取窗口标题长度
                                        title_length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                                        if title_length > 0:
                                            found_hwnd = hwnd
                                            return False  # 停止枚举
                            except (OSError, ValueError):
                                # 枚举期间窗口可能已关闭；继续检查下一个句柄。
                                return True
                            return True
                        
                        # 枚举所有窗口找到对应进程的窗口
                        enum_func = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
                        ctypes.windll.user32.EnumWindows(enum_func(enum_windows_callback), 0)
                        
                        if found_hwnd:
                            self.poe_hwnd = found_hwnd
                            return True
                
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            self.poe_hwnd = None
            return False
            
        except Exception as e:
            print(f"find_poe_window error: {e}")  # 调试用
            self.poe_hwnd = None
            return False
    
