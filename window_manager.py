# -*- coding: utf-8 -*-
"""
窗口管理模块
负责Windows API相关功能，包括窗口查找、坐标转换等
"""
import ctypes
from ctypes import wintypes
import psutil
import tkinter as tk


class WindowManager:
    """窗口管理器类，处理Windows API相关功能"""
    
    def __init__(self, target_process_name="PathOfExile_x64.exe"):
        self.target_process_name = target_process_name
        self.poe_hwnd = None
        self.poe_rect = None
        self._poe_check_counter = 0
        
        # 窗口状态监控相关
        self._last_window_state = None  # 上次的窗口状态 (hwnd, width, height, x, y)
        self._window_change_callbacks = []  # 窗口变化回调函数列表
        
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
                            except:
                                pass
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
    
    def get_window_rect(self, hwnd):
        """获取窗口位置和大小"""
        try:
            rect = wintypes.RECT()
            ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
            return (rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)
        except Exception:
            return None
    
    def get_client_rect(self, hwnd):
        """获取窗口客户区位置和大小"""
        try:
            # 获取客户区矩形（相对于窗口）
            client_rect = wintypes.RECT()
            ctypes.windll.user32.GetClientRect(hwnd, ctypes.byref(client_rect))
            
            # 将客户区左上角转换为屏幕坐标
            client_point = wintypes.POINT()
            client_point.x = 0
            client_point.y = 0
            ctypes.windll.user32.ClientToScreen(hwnd, ctypes.byref(client_point))
            
            return (
                client_point.x,  # 客户区左上角X坐标（屏幕坐标）
                client_point.y,  # 客户区左上角Y坐标（屏幕坐标）
                client_rect.right - client_rect.left,  # 客户区宽度
                client_rect.bottom - client_rect.top   # 客户区高度
            )
        except Exception:
            return None
    
    def update_poe_coordinates(self, screen_x, screen_y, poe_coord_var):
        """更新POE窗口相对坐标"""
        # 每10次更新检查一次窗口句柄（减少性能开销）
        self._poe_check_counter += 1
        
        # 每1秒检查一次窗口状态
        if self._poe_check_counter >= 10 or not self.poe_hwnd:
            self._poe_check_counter = 0
            if not self.find_poe_window():
                poe_coord_var.set("POE坐标: X: -, Y: - (未找到POE)")
                return
        
        # 检查窗口是否仍然存在且可见
        if self.poe_hwnd:
            # 检查窗口是否仍然有效
            if not ctypes.windll.user32.IsWindow(self.poe_hwnd):
                self.poe_hwnd = None
                poe_coord_var.set("POE坐标: X: -, Y: - (窗口已关闭)")
                return
            
            # 检查窗口是否可见
            if not ctypes.windll.user32.IsWindowVisible(self.poe_hwnd):
                poe_coord_var.set("POE坐标: X: -, Y: - (窗口已隐藏)")
                return
            
            # 检查窗口是否最小化
            if ctypes.windll.user32.IsIconic(self.poe_hwnd):
                poe_coord_var.set("POE坐标: X: -, Y: - (窗口最小化)")
                return
            
            # 获取窗口客户区位置
            client_rect = self.get_client_rect(self.poe_hwnd)
            if client_rect:
                client_x, client_y, client_width, client_height = client_rect
                
                # 计算相对于客户区的坐标
                relative_x = screen_x - client_x
                relative_y = screen_y - client_y
                
                # 检查鼠标是否在客户区内
                if 0 <= relative_x <= client_width and 0 <= relative_y <= client_height:
                    poe_coord_var.set(f"POE坐标: X: {relative_x}, Y: {relative_y}")
                else:
                    poe_coord_var.set(f"POE坐标: X: {relative_x}, Y: {relative_y} (客户区外)")
            else:
                poe_coord_var.set("POE坐标: X: -, Y: - (客户区错误)")
        else:
            poe_coord_var.set("POE坐标: X: -, Y: - (未找到POE)")
    
    def is_poe_window_available(self):
        """检查POE窗口是否可用（存在且可见）"""
        try:
            # 如果没有窗口句柄，尝试查找
            if not self.poe_hwnd:
                if not self.find_poe_window():
                    return False, "未找到POE进程"
            
            # 检查窗口是否仍然有效
            if not ctypes.windll.user32.IsWindow(self.poe_hwnd):
                self.poe_hwnd = None
                return False, "窗口已关闭"
            
            # 检查窗口是否可见
            if not ctypes.windll.user32.IsWindowVisible(self.poe_hwnd):
                return False, "窗口已隐藏"
            
            # 检查窗口是否最小化
            if ctypes.windll.user32.IsIconic(self.poe_hwnd):
                return False, "窗口最小化"
            
            # 检查客户区是否有效
            client_rect = self.get_client_rect(self.poe_hwnd)
            if not client_rect:
                return False, "客户区错误"
            
            return True, "窗口正常"
            
        except Exception as e:
            return False, f"检查窗口状态出错: {str(e)}"
    
    def is_poe_window_foreground(self):
        """检查POE窗口是否在前台（活动窗口）"""
        try:
            # 如果没有窗口句柄，尝试查找
            if not self.poe_hwnd:
                if not self.find_poe_window():
                    return False, "未找到POE进程"
            
            # 检查窗口是否仍然有效
            if not ctypes.windll.user32.IsWindow(self.poe_hwnd):
                self.poe_hwnd = None
                return False, "窗口已关闭"
            
            # 获取前台窗口句柄
            foreground_hwnd = ctypes.windll.user32.GetForegroundWindow()
            
            # 检查POE窗口是否是前台窗口
            if self.poe_hwnd == foreground_hwnd:
                return True, "POE窗口在前台"
            else:
                # 获取前台窗口的标题用于调试
                try:
                    title_buffer = ctypes.create_unicode_buffer(256)
                    ctypes.windll.user32.GetWindowTextW(foreground_hwnd, title_buffer, 256)
                    foreground_title = title_buffer.value
                    return False, f"其他窗口在前台: {foreground_title}"
                except:
                    return False, "其他窗口在前台"
            
        except Exception as e:
            return False, f"检查前台窗口出错: {str(e)}"
    
    def is_mouse_in_poe_window(self):
        """检查鼠标是否在POE窗口内"""
        try:
            # 检查POE窗口是否可用
            window_available, _ = self.is_poe_window_available()
            if not window_available:
                return False, "POE窗口不可用"
            
            # 获取当前鼠标位置
            import pyautogui
            mouse_x, mouse_y = pyautogui.position()
            
            # 获取窗口客户区位置
            client_rect = self.get_client_rect(self.poe_hwnd)
            if not client_rect:
                return False, "无法获取窗口客户区"
            
            client_x, client_y, client_width, client_height = client_rect
            
            # 检查鼠标是否在客户区内
            if (client_x <= mouse_x <= client_x + client_width and 
                client_y <= mouse_y <= client_y + client_height):
                return True, "鼠标在窗口内"
            else:
                return False, "鼠标在窗口外"
                
        except Exception as e:
            return False, f"检查鼠标位置出错: {str(e)}"
    
    def get_poe_resolution(self):
        """获取POE窗口客户区分辨率"""
        if not self.poe_hwnd:
            if not self.find_poe_window():
                return None, None
        
        client_rect = self.get_client_rect(self.poe_hwnd)
        if client_rect:
            client_x, client_y, client_width, client_height = client_rect
            return client_width, client_height
        else:
            return None, None
    
    def is_valid_resolution(self, width, height):
        """检查分辨率是否有效"""
        if width is None or height is None:
            return False
        
        # 检查分辨率是否在合理范围内
        # POE最小分辨率约为800x600，最大不超过8K分辨率
        if width < 800 or height < 600:
            return False
        if width > 7680 or height > 4320:  # 8K分辨率
            return False
        
        return True
    
    def poe_to_screen_coordinates(self, poe_x, poe_y):
        """将POE相对坐标转换为屏幕绝对坐标"""
        if not self.poe_hwnd:
            # 没有找到POE窗口，尝试查找
            if not self.find_poe_window():
                return None, None
        
        # 获取窗口客户区位置
        client_rect = self.get_client_rect(self.poe_hwnd)
        if not client_rect:
            return None, None
            
        client_x, client_y, client_width, client_height = client_rect
        
        # 检查坐标是否在客户区范围内
        if 0 <= poe_x <= client_width and 0 <= poe_y <= client_height:
            screen_x = client_x + poe_x
            screen_y = client_y + poe_y
            return screen_x, screen_y
        else:
            # 坐标超出客户区范围，返回None表示无效
            return None, None
    
    def print_all_processes(self, text_widget):
        """打印所有进程信息"""
        try:
            text_widget.delete(1.0, tk.END)
            text_widget.insert(tk.END, "正在获取所有进程信息...\n\n")
            text_widget.update()
            
            processes_info = []
            
            for proc in psutil.process_iter(['pid', 'name', 'memory_info', 'cpu_percent']):
                try:
                    info = proc.info
                    processes_info.append({
                        'pid': info['pid'],
                        'name': info['name'],
                        'memory': info['memory_info'].rss / 1024 / 1024 if info['memory_info'] else 0,  # MB
                        'cpu': info['cpu_percent'] if info['cpu_percent'] is not None else 0
                    })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            # 按内存使用量排序
            processes_info.sort(key=lambda x: x['memory'], reverse=True)
            
            text_widget.delete(1.0, tk.END)
            text_widget.insert(tk.END, f"找到 {len(processes_info)} 个进程:\n")
            text_widget.insert(tk.END, "-" * 80 + "\n")
            text_widget.insert(tk.END, f"{'PID':<8} {'进程名':<30} {'内存(MB)':<12} {'CPU%':<8}\n")
            text_widget.insert(tk.END, "-" * 80 + "\n")
            
            for proc in processes_info:
                line = f"{proc['pid']:<8} {proc['name']:<30} {proc['memory']:<12.1f} {proc['cpu']:<8.1f}\n"
                text_widget.insert(tk.END, line)
                
                # 高亮显示包含POE相关的进程
                if 'poe' in proc['name'].lower() or 'pathofexile' in proc['name'].lower():
                    # 获取当前行的位置
                    current_line = text_widget.index(tk.INSERT).split('.')[0]
                    line_start = f"{current_line}.0"
                    line_end = f"{current_line}.end"
                    text_widget.tag_add("highlight", line_start, line_end)
                    text_widget.tag_config("highlight", background="yellow")
            
            text_widget.insert(tk.END, "\n注意: 黄色高亮显示的是可能与POE相关的进程")
            
        except Exception as e:
            text_widget.delete(1.0, tk.END)
            text_widget.insert(tk.END, f"获取进程信息失败: {str(e)}")
    
    def debug_find_poe(self, text_widget):
        """调试查找POE进程"""
        try:
            text_widget.delete(1.0, tk.END)
            text_widget.insert(tk.END, f"正在查找进程: {self.target_process_name}\n\n")
            
            found_processes = []
            
            # 查找所有相关进程
            for proc in psutil.process_iter(['pid', 'name', 'exe', 'cmdline']):
                try:
                    info = proc.info
                    if (self.target_process_name.lower() in info['name'].lower() or 
                        'pathofexile' in info['name'].lower() or
                        'poe' in info['name'].lower()):
                        
                        found_processes.append({
                            'pid': info['pid'],
                            'name': info['name'],
                            'exe': info['exe'] if info['exe'] else 'N/A'
                        })
                
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            if found_processes:
                text_widget.insert(tk.END, f"找到 {len(found_processes)} 个相关进程:\n")
                text_widget.insert(tk.END, "-" * 80 + "\n")
                
                for proc in found_processes:
                    text_widget.insert(tk.END, f"PID: {proc['pid']}\n")
                    text_widget.insert(tk.END, f"名称: {proc['name']}\n")
                    text_widget.insert(tk.END, f"路径: {proc['exe']}\n")
                    text_widget.insert(tk.END, "-" * 40 + "\n")
                
                # 尝试查找窗口
                if self.find_poe_window():
                    text_widget.insert(tk.END, f"\n✓ 成功找到POE窗口: {self.poe_hwnd}\n")
                    
                    # 获取窗口信息
                    window_rect = self.get_window_rect(self.poe_hwnd)
                    client_rect = self.get_client_rect(self.poe_hwnd)
                    
                    if window_rect:
                        text_widget.insert(tk.END, f"窗口位置: ({window_rect[0]}, {window_rect[1]})\n")
                        text_widget.insert(tk.END, f"窗口大小: {window_rect[2]} x {window_rect[3]}\n")
                    
                    if client_rect:
                        text_widget.insert(tk.END, f"客户区位置: ({client_rect[0]}, {client_rect[1]})\n")
                        text_widget.insert(tk.END, f"客户区大小: {client_rect[2]} x {client_rect[3]}\n")
                else:
                    text_widget.insert(tk.END, "\n✗ 找到进程但未找到窗口\n")
            else:
                text_widget.insert(tk.END, "未找到相关进程\n")
                text_widget.insert(tk.END, f"请确保 {self.target_process_name} 正在运行\n")
            
        except Exception as e:
            text_widget.delete(1.0, tk.END)
            text_widget.insert(tk.END, f"调试查找失败: {str(e)}")
    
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