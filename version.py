# -*- coding: utf-8 -*-
"""
版本信息模块
包含应用程序的版本信息和更新历史
"""

# 版本信息
VERSION = "1.0.10"
BUILD_DATE = "2025-08-02"
AUTHOR = "lwh"
DESCRIPTION = "POE自动化工具 - 支持定时任务、洗练任务、坐标管理等功能"

# 版本历史
VERSION_HISTORY = [
    {
        "version": "1.0.8",
        "date": "2025-08-02",
        "changes": [
            "🔧 优化UI刷新逻辑，新增线程安全的UI刷新方法",
            "🔧 增强错误处理机制，确保异常时安全记录错误信息",
            "✨ 新增POE窗口前台状态检查功能",
            "🔧 优化任务管理器，确保窗口不可用时停止任务执行",
            "⚡ 移除清空剪切板时的短暂延迟，提升任务执行效率",
            "✨ 新增物品检测功能，支持数据结构中的新步骤类型",
            "🔧 优化任务编辑器和任务管理器以支持物品检测",
            "🔧 优化间隔时间设置为毫秒，提升用户交互体验",
            "🔧 优化构建脚本，新增构建配置类支持自定义配置文件",
            "⚡ 优化快捷键设置功能，支持快捷键的设置、应用和取消"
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