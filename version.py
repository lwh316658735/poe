# -*- coding: utf-8 -*-
"""
版本信息模块
包含应用程序的版本信息和更新历史
"""

# 版本信息
# 主版本.次版本.修订版本.构建版本
VERSION = "1.4.0.0"
BUILD_DATE = "2025-08-16"
AUTHOR = "lwh"
DESCRIPTION = "POE自动化工具 - 支持定时任务、洗练任务、坐标管理等功能"

# 功能开关配置
SHOW_FLOW_TAB = False  # 控制是否显示流程tab，默认隐藏

# 版本历史
VERSION_HISTORY = [
    {
        "version": "1.3.1",
        "date": "2025-08-13",
        "changes": [
            "⚡ 重构背包位置功能：删除物品大小相关参数和索引自动递增逻辑",
            "⚡ 新增移务动单元格功能：支持按行列数移动鼠标，带智能边界检查",
            "🎯 边界检查逻辑：行数超过最大值时自动移到下一列，列数超过时停止任务",
            "🏠 背包第一格坐标本地化：从全局配置移至每个任务的独立配置",
            "✨ 任务编辑界面优化：背包配置中新增第一格坐标设置",
            "⚡ 实时坐标显示：任务编辑界面显示当前鼠标相对游戏窗口坐标",
            "⚡ 坐标刷新优化：更新间隔从500ms提升至100ms，更流畅的实时显示",
            "⚡  坐标验证增强：背包第一格坐标默认-1，未设置时禁止保存任务",
            "🎨 界面简化：删除创建任务时的背包配置设置，专注核心功能",
            "🧹 UI清理：移除功能列表中的所有图标，采用纯文本显示",
            "🔧 数据结构优化：InventoryConfig新增first_slot_x和first_slot_y字段",
            "⚡ 错误处旧理改进：修复任务验证中的变量未定义问题"
        ]
    },
    {
        "version": "1.2.0",
        "date": "2025-08-12",
        "changes": [
            "🎒 重大更新：背包设置从全局配置改为每个任务独立配置",
            "📐 新增任务分辨率字段，创建任务时自动记录当前分辨率",
            "⚡ 任务分辨率可在编辑界面修改，支持手动输入和获取当前分辨率",
            "🔒 新增分辨率兼容性检查，分辨率不匹配时禁止启动洗练任务",
            "💬 启动失败时显示详细错误弹窗，提供解决方案建议",
            "⚡ 删除'其他设置'tab页，简化界面结构",
            "🔄 游戏分辨率变化时自动更新任务列表状态显示",
            "📌 所有弹窗支持置顶显示，确保重要信息不被遮挡",
            "🎨 洗练任务列表新增分辨率列，分辨率不匹配时显示警告标记",
            "⚡ 优化任务创建和编辑界面，集成背包配置设置",
            "🔧 增强错误处理机制，提供更友好的用户反馈",
            "📋 向后兼容旧任务，自动为无分辨率信息的任务分配默认配置"
        ]
    }
]

def get_version_info():
    """获取版本信息字典"""
    return {
        "version": VERSION,
        "build_date": BUILD_DATE,
        "author": AUTHOR,
        "description": DESCRIPTION
    }

def get_version_string():
    """获取版本字符串"""
    return f"v{VERSION} ({BUILD_DATE})"

def get_full_version_info():
    """获取完整版本信息"""
    return f"{DESCRIPTION}\n版本: {VERSION}\n构建日期: {BUILD_DATE}\n作者: {AUTHOR}"

def get_latest_changes():
    """获取最新版本的更新内容"""
    if VERSION_HISTORY:
        return VERSION_HISTORY[0]["changes"]
    return []

def get_all_version_history():
    """获取所有版本的历史记录"""
    all_changes = []
    for version_info in VERSION_HISTORY:
        version = version_info["version"]
        date = version_info["date"]
        changes = version_info["changes"]
        
        # 添加版本标题
        all_changes.append(f"🚀 版本 {version} ({date})")
        all_changes.append("=" * 50)
        
        # 添加该版本的所有更新内容
        for change in changes:
            all_changes.append(change)
        
        # 添加空行分隔不同版本
        all_changes.append("")
    
    return all_changes