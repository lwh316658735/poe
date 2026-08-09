# -*- coding: utf-8 -*-
"""从主窗口提取的控制器职责。"""

from tkinter import simpledialog

from poe_tool.domain.models import PoeCoordinate
from poe_tool.infrastructure.lazy_module import LazyModule


keyboard = LazyModule("keyboard")
PANEL_HOTKEY_UP = "ctrl+up"
PANEL_HOTKEY_DOWN = "ctrl+down"


class CoordinateController:
    def get_selected_item_name(self):
        """获取当前选中的物品名称"""
        try:
            selection = self.ui.item_tree.selection()
            if not selection:
                return None
            
            item = selection[0]
            display_name = self.ui.item_tree.item(item)['values'][0]
            return self.ui.extract_real_item_name(display_name)
        except Exception:
            return None
    
    def set_item_coordinate(self):
        """设置物品坐标"""
        item_name = self.get_selected_item_name()
        if not item_name:
            self.show_topmost_messagebox("warning", "警告", "请先在物品坐标列表中选择一个物品")
            return
        
        try:
            # 获取POE窗口分辨率并检查有效性
            width, height = self.window_manager.get_poe_resolution()
            if not self.window_manager.is_valid_resolution(width, height):
                self.show_topmost_messagebox("error", "错误", 
                    f"POE窗口分辨率无效 ({width}x{height})\n"
                    "请确保POE窗口大小在合理范围内 (800x600 - 7680x4320)")
                return
            
            # 获取当前鼠标位置（POE相对坐标）
            screen_x, screen_y = self.task_manager.input_backend.position()
            
            # 获取POE窗口信息
            if not self.window_manager.poe_hwnd:
                if not self.window_manager.find_poe_window():
                    self.show_topmost_messagebox("error", "错误", "未找到POE窗口")
                    return
            
            client_rect = self.window_manager.get_client_rect(self.window_manager.poe_hwnd)
            if not client_rect:
                self.show_topmost_messagebox("error", "错误", "获取POE窗口客户区失败")
                return
            
            client_x, client_y, client_width, client_height = client_rect
            
            # 计算POE相对坐标
            poe_x = screen_x - client_x
            poe_y = screen_y - client_y
            
            # 检查坐标是否在客户区内
            if 0 <= poe_x <= client_width and 0 <= poe_y <= client_height:
                self.task_manager.item_coordinates[item_name] = PoeCoordinate(poe_x, poe_y)
                # 自动保存坐标
                if self.task_manager.save_item_coordinates():
                    self.update_status(f"已设置并保存 {item_name} 坐标: ({poe_x}, {poe_y}) [分辨率: {width}x{height}]")
                else:
                    self.update_status(f"已设置 {item_name} 坐标: ({poe_x}, {poe_y}) [分辨率: {width}x{height}] (保存失败)")
                self.refresh_all_lists()
            else:
                self.show_topmost_messagebox("warning", "警告", "鼠标位置不在POE客户区内")
                
        except Exception as e:
            self.show_topmost_messagebox("error", "错误", f"设置坐标失败: {str(e)}")
    
    
    def on_coord_hotkey_pressed(self, e):
        """处理坐标快捷键按下事件"""
        try:
            if self.get_selected_item_name():
                self.set_item_coordinate()
            else:
                self.update_status("请先在物品坐标列表中选择一个物品")
        except Exception as e:
            self.update_status(f"坐标快捷键执行失败: {str(e)}")
    
    def item_tree_double_click(self, event):
        """双击物品列表项选择物品"""
        try:
            # 获取选中的物品
            selection = self.ui.item_tree.selection()
            if not selection:
                return
            
            item = selection[0]
            display_name = self.ui.item_tree.item(item)['values'][0]
            item_name = self.ui.extract_real_item_name(display_name)
            
            self.update_status(f"已选择物品: {item_name}")
            
        except Exception as e:
            self.update_status(f"双击选择物品失败: {str(e)}")
    
    def add_item_coordinate(self):
        """添加新物品坐标"""
        try:
            # 弹出对话框让用户输入物品名称
            item_name = simpledialog.askstring("添加物品", "请输入物品名称:", parent=self.root)
            
            if not item_name:
                return
                
            item_name = item_name.strip()
            if not item_name:
                self.update_status("物品名称不能为空")
                return
                
            # 检查物品是否已存在
            if item_name in self.task_manager.item_coordinates:
                self.update_status(f"物品 '{item_name}' 已存在")
                return
            
            # 添加物品到坐标列表，初始坐标为(0, 0)
            self.task_manager.item_coordinates[item_name] = PoeCoordinate(0, 0)
            
            # 保存坐标数据
            self.task_manager.save_item_coordinates()
            
            # 刷新物品列表
            self.load_item_list()
            
            self.update_status(f"已添加物品: {item_name}")
            
        except Exception as e:
            self.update_status(f"添加物品失败: {str(e)}")
    
    def add_item_subitem(self):
        """为选中的物品添加子项"""
        try:
            # 获取选中的物品
            selection = self.ui.item_tree.selection()
            if not selection:
                self.update_status("请先选择要添加子项的物品")
                return
            
            item = selection[0]
            display_name = self.ui.item_tree.item(item)['values'][0]
            selected_item_name = self.ui.extract_real_item_name(display_name)
            
            # 如果选中的是子项，提取其父项名称
            if '-' in selected_item_name and selected_item_name.split('-')[-1].isdigit():
                parent_item_name = '-'.join(selected_item_name.split('-')[:-1])
            else:
                parent_item_name = selected_item_name
            
            # 查找当前父项下已有的子项数量
            subitem_count = 0
            for item_name in self.task_manager.item_coordinates.keys():
                if item_name.startswith(f"{parent_item_name}-") and item_name != parent_item_name:
                    # 检查是否为数字结尾的子项
                    suffix = item_name[len(parent_item_name)+1:]
                    if suffix.isdigit():
                        subitem_count = max(subitem_count, int(suffix))
            
            # 生成新的子项名称
            new_subitem_name = f"{parent_item_name}-{subitem_count + 1}"
            
            # 检查新子项名称是否已存在（理论上不应该存在）
            if new_subitem_name in self.task_manager.item_coordinates:
                self.update_status(f"子项 '{new_subitem_name}' 已存在")
                return
            
            # 添加子项到坐标列表，初始坐标为(0, 0)
            self.task_manager.item_coordinates[new_subitem_name] = PoeCoordinate(0, 0)
            
            # 保存坐标数据
            self.task_manager.save_item_coordinates()
            
            # 刷新物品列表
            self.load_item_list()
            
            self.update_status(f"已为 '{parent_item_name}' 添加子项: {new_subitem_name}")
            
        except Exception as e:
            self.update_status(f"添加子项失败: {str(e)}")
    
    def delete_selected_item(self):
        """删除选中的物品坐标"""
        try:
            # 获取选中的物品
            selection = self.ui.item_tree.selection()
            if not selection:
                self.update_status("请先选择要删除的物品")
                return
            
            item = selection[0]
            display_name = self.ui.item_tree.item(item)['values'][0]
            item_name = self.ui.extract_real_item_name(display_name)
            
            # 确认删除
            result = self.show_topmost_messagebox(
                "yesno",
                "确认删除", 
                f"确定要删除物品 '{item_name}' 吗？\n此操作不可撤销。"
            )
            
            if not result:
                return
            
            # 从坐标字典中删除物品
            if item_name in self.task_manager.item_coordinates:
                del self.task_manager.item_coordinates[item_name]
                
                # 保存坐标数据
                self.task_manager.save_item_coordinates()
                
                # 刷新物品列表
                self.load_item_list()
                
                self.update_status(f"已删除物品: {item_name}")
            else:
                self.update_status(f"未找到物品: {item_name}")
                
        except Exception as e:
            self.update_status(f"删除物品失败: {str(e)}")
    
    # 删除了背包配置功能，改为每个任务独立配置
    # =========================== 窗口设置功能 ===========================
    
