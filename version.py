# -*- coding: utf-8 -*-
"""
版本信息模块
包含应用程序的版本信息和更新历史
"""

# 版本信息
VERSION = "0.0.5"
BUILD_DATE = "2025-08-31"
AUTHOR = "lwh"
DESCRIPTION = "POE自动化工具 - 支持定时任务、洗练任务、坐标管理等功能"

# 版本历史
VERSION_HISTORY = [
    {
        "version": "0.0.1",
        "date": "2025-01-31",
        "changes": [
            "✨ 新增定时任务功能，支持按键自动化",
            "✨ 新增洗练任务功能，支持复杂的步骤序列执行",
            "✨ 新增物品坐标管理，支持多分辨率配置",
            "✨ 新增背包位置管理，支持自动位置计算",
            "✨ 新增循环控制功能，支持嵌套循环",
            "✨ 新增窗口状态检测，确保安全执行",
            "✨ 新增快捷键支持，方便快速操作",
            "🔧 优化UI界面，提升用户体验",
            "🔧 完善错误处理和日志系统"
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