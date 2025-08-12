#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试错误处理和弹窗功能的脚本
"""

import sys
import os

# 添加当前目录到路径
sys.path.append('.')

from data_structures import ReforgeTask, InventoryConfig, create_reforge_task

def test_error_handling():
    """测试错误处理功能"""
    
    print("测试错误处理功能...")
    
    # 创建测试任务
    task = create_reforge_task(
        task_id="test_1",
        name="测试任务",
        loop_count=10,
        interval=1.0,
        execution_steps=[],
        description="测试错误处理",
        resolution="2560x1440",  # 假设这与当前分辨率不匹配
        inventory_config=InventoryConfig(cell_size=40, width=12, height=5)
    )
    
    # 模拟分辨率检查
    def mock_check_resolution_compatibility(task):
        task_resolution = getattr(task, 'resolution', None)
        current_resolution = "1920x1080"  # 模拟当前分辨率
        
        if not task_resolution or task_resolution == '未知':
            return True, None
        
        if task_resolution != current_resolution:
            error_msg = f"分辨率不匹配！\n\n任务分辨率: {task_resolution}\n当前分辨率: {current_resolution}\n\n解决方案：\n1. 调整游戏窗口分辨率至 {task_resolution}\n2. 或编辑任务，修改分辨率设置为 {current_resolution}"
            return False, error_msg
        
        return True, None
    
    # 测试分辨率检查
    compatible, error_msg = mock_check_resolution_compatibility(task)
    
    print(f"任务: {task.name}")
    print(f"任务分辨率: {task.resolution}")
    print(f"模拟当前分辨率: 1920x1080")
    print(f"兼容性检查: {'通过' if compatible else '失败'}")
    
    if not compatible:
        print(f"错误信息:\n{error_msg}")
        # 模拟将错误信息存储到任务对象
        task._last_start_error = error_msg
        print(f"错误信息已存储到任务对象: {hasattr(task, '_last_start_error')}")
    
    print("\n✓ 错误处理功能测试完成!")

if __name__ == "__main__":
    test_error_handling()