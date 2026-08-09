# -*- coding: utf-8 -*-
"""TaskManager 提取服务。"""

import re

from poe_tool.application.manager_service import ManagerBoundService
from poe_tool.domain.models import PoeCoordinate


class ItemQuantityService(ManagerBoundService):
    def check_item_quantity_with_subitems(self, item_name):
        """检测物品数量，支持子项遍历
        
        Args:
            item_name: 主物品名称
            
        Returns:
            tuple: (找到物品的名称, 数量) 如果失败返回None
        """
        # 1. 先检测主物品位置
        self.log_debug(f"   → 检测主物品位置: {item_name}")
        quantity = self.check_item_quantity()
        if quantity is not None:
            return (item_name, quantity)
        
        # 2. 如果主物品位置没有物品，检测所有子项
        subitems = self.get_item_subitems(item_name)
        if not subitems:
            self.log_debug(f"   → 物品 {item_name} 没有子项")
            return None
        
        self.log_debug(f"   → 主物品位置无物品，开始检测 {len(subitems)} 个子项")
        
        for subitem_name in subitems:
            self.log_debug(f"   → 检测子项: {subitem_name}")
            
            # 移动到子项位置
            if subitem_name in self.item_coordinates:
                poe_x, poe_y = self.item_coordinates[subitem_name]
                screen_x, screen_y = self.window_manager.poe_to_screen_coordinates(poe_x, poe_y)
                
                if screen_x is not None and screen_y is not None:
                    self.input_backend.move_to(screen_x, screen_y)
                    self.wait_interruptibly(0.05)
                    
                    # 检测子项数量
                    quantity = self.check_item_quantity()
                    if quantity is not None:
                        # 找到有物品的子项，更新主物品坐标
                        self.update_item_coordinates(item_name, poe_x, poe_y)
                        self.log_info(f"   ✓ 更新 {item_name} 坐标为子项 {subitem_name} 的位置 ({poe_x}, {poe_y})")
                        return (subitem_name, quantity)
        
        # 所有位置都没有找到物品
        return None
    
    def get_item_subitems(self, parent_item_name):
        """获取指定物品的所有子项
        
        Args:
            parent_item_name: 父物品名称
            
        Returns:
            list: 子项名称列表，按数字索引排序
        """
        subitems = []
        for item_name in self.item_coordinates.keys():
            if item_name.startswith(f"{parent_item_name}-") and item_name != parent_item_name:
                # 检查是否为数字结尾的子项
                suffix = item_name[len(parent_item_name)+1:]
                if suffix.isdigit():
                    subitems.append((item_name, int(suffix)))
        
        # 按数字索引排序
        subitems.sort(key=lambda x: x[1])
        return [item[0] for item in subitems]
    
    def update_item_coordinates(self, item_name, new_x, new_y):
        """更新物品坐标
        
        Args:
            item_name: 物品名称
            new_x: 新的X坐标
            new_y: 新的Y坐标
        """
        self.item_coordinates[item_name] = PoeCoordinate(new_x, new_y)
        # 保存到文件
        self.save_item_coordinates()
    
    def check_item_quantity(self):
        """检测物品数量
        
        执行流程:
        1. 清空剪切板
        2. 执行Ctrl+C复制
        3. 获取剪切板数据
        4. 解析物品数量
        
        Returns:
            int: 物品数量，如果失败返回None
        """
        try:
            # 1. 清空剪切板
            self.clipboard_backend.copy("")
            self.wait_interruptibly(0.05)
            
            # 2. 执行Ctrl+C复制
            self.input_backend.hotkey('ctrl', 'c')
            self.wait_interruptibly(0.05)
            
            # 3. 获取剪切板数据
            clipboard_data = self.clipboard_backend.paste()
            
            if not clipboard_data:
                self.log_debug("   → 剪切板为空，该位置可能没有物品")
                return None
            
            # 4. 解析物品数量
            quantity = self.parse_item_quantity(clipboard_data)
            return quantity
            
        except Exception as e:
            self.log_error(f"   ✗ 检测物品数量时发生错误: {str(e)}")
            return None
    
    def parse_item_quantity(self, clipboard_data):
        """解析物品数量信息
        
        Args:
            clipboard_data: 剪切板中的物品数据
            
        Returns:
            int: 解析出的物品数量，如果解析失败返回None
        """
        try:
            # 查找"堆叠数量: X / Y"或"堆叠数量: X,XXX / Y"格式
            # 支持数字中的逗号分隔符
            quantity_pattern = r'堆叠数量:\s*([\d,]+)\s*/\s*\d+'
            
            match = re.search(quantity_pattern, clipboard_data)
            if match:
                quantity_str = match.group(1)
                # 移除逗号分隔符并转换为整数
                quantity = int(quantity_str.replace(',', ''))
                self.log_debug(f"   → 解析物品数量: {quantity}")
                return quantity
            else:
                self.log_warning("   ⚠ 未找到物品数量信息")
                self.log_debug(f"   → 剪切板内容: {clipboard_data[:200]}...")  # 只显示前200个字符
                return None
                
        except Exception as e:
            self.log_error(f"   ✗ 解析物品数量时发生错误: {str(e)}")
            return None
