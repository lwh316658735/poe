#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试任务窗口面板显示/隐藏功能
"""

import json
import os

def test_task_panel_setting():
    """测试任务面板设置功能"""
    config_path = "configs/应用设置.json"
    
    # 检查配置文件是否存在
    if not os.path.exists(config_path):
        print("❌ 配置文件不存在")
        return False
    
    # 读取配置文件
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # 检查是否包含show_task_panel设置
        if 'show_task_panel' not in config:
            print("❌ 配置文件中缺少show_task_panel设置")
            return False
        
        print(f"✅ 找到show_task_panel设置，当前值: {config['show_task_panel']}")
        
        # 测试切换设置值
        original_value = config['show_task_panel']
        config['show_task_panel'] = not original_value
        
        # 保存修改后的配置
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        print(f"✅ 成功切换设置值为: {config['show_task_panel']}")
        
        # 恢复原始值
        config['show_task_panel'] = original_value
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        print(f"✅ 已恢复原始设置值: {original_value}")
        return True
        
    except Exception as e:
        print(f"❌ 测试过程中出错: {e}")
        return False

if __name__ == "__main__":
    print("🧪 开始测试任务窗口面板显示/隐藏功能...")
    success = test_task_panel_setting()
    
    if success:
        print("\n🎉 测试通过！任务窗口面板显示控制功能已成功添加")
        print("\n📋 功能说明:")
        print("- 在设置页面的应用设置区域添加了'显示任务窗口面板'复选框")
        print("- 该设置会保存到configs/应用设置.json文件中")
        print("- 目前只是添加了控制开关，尚未实现实际的显示/隐藏功能")
    else:
        print("\n❌ 测试失败！请检查配置")