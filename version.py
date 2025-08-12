# -*- coding: utf-8 -*-
"""
版本信息模块
包含应用程序的版本信息和更新历史
"""

# 版本信息
# 主版本.次版本.修订版本.构建版本
VERSION = "1.2.0.0"
BUILD_DATE = "2025-08-12"
AUTHOR = "lwh"
DESCRIPTION = "POE自动化工具 - 支持定时任务、洗练任务、坐标管理等功能"

# 版本历史
VERSION_HISTORY = [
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
    },
    {
        "version": "1.1.2",
        "date": "2025-08-06",
        "changes": [
            "✨ 添加鼠标左键点击检查物品是否被点击起来功能"
        ]
    },
    {
        "version": "1.1.1",
        "date": "2025-08-04",
        "changes": [
            "✨ 新增执行步骤复制粘贴功能，支持右键菜单操作",
            "⌨️ 新增键盘快捷键支持，Ctrl+C复制和Ctrl+V粘贴执行步骤",
            "📋 新增剪贴板管理功能，支持深度复制步骤数据",
            "✨ 新增清空剪贴板功能，便于管理复制的步骤",
            "🎨 优化右键菜单界面，添加图标和快捷键提示",
            "💡 智能菜单状态显示，剪贴板为空时自动禁用粘贴选项",
            "⚡ 支持灵活粘贴位置，可粘贴到指定步骤前或列表末尾",
            "🔧 增强用户体验，所有操作都有清晰的状态反馈"
        ]
    },
    {
        "version": "1.0.11",
        "date": "2025-08-03",
        "changes": [
            "✨ 新增可堆叠通货物品解析功能，支持通货名称和堆叠数量提取",
            "✨ 新增洗练任务右键菜单功能，支持任务导出和导入",
            "📤 新增任务导出功能，可将洗练任务保存为JSON文件",
            "📥 新增任务导入功能，支持从JSON文件加载洗练任务",
            "🔧 完善数据解析器日志控制功能，所有打印输出均可通过设置控制",
            "🔧 修复前后缀数量总和检查功能，正确传递total_affix_count参数",
            "🔧 优化任务导入时的重名处理，自动添加数字后缀避免冲突",
            "🔧 增强错误处理和用户反馈，提升用户体验"
        ]
    },
    {
        "version": "1.0.10",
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