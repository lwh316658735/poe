# CLAUDE.md

本文件为 Claude Code (claude.ai/code) 在此代码库中工作时提供指导。

## 项目概述
这是一个为《流放之路》(Path of Exile) 游戏设计的 Python 自动化工具。提供鼠标连点、定时任务和物品洗练自动化功能，基于 tkinter 构建 GUI 界面。

## 构建和开发命令

### 安装依赖
```bash
pip install -r requirements.txt
```

### 运行应用程序
```bash
python main.py
```

### 构建可执行文件
```bash
# 带图标的单文件构建
python build_with_icon.py

# 多文件构建 (使用 build_multi_file.py)
python build_multi_file.py

# PyInstaller 构建 (使用 .spec 文件)
pyinstaller main.spec
pyinstaller 流放之路工具.spec
```

## 架构概览

### 核心模块结构
- **main.py** (949行): 主程序入口，包含 `MouseKeyboardSimulator` 主类
- **task_manager.py** (959行): 核心任务管理，CRUD操作，执行逻辑
- **data_parser.py** (679行): 物品数据解析，词缀匹配算法  
- **data_structures.py** (531行): 使用 @dataclass 的所有数据类
- **ui_components.py**: GUI组件和标签页管理
- **task_editor.py**: 任务创建和编辑界面
- **window_manager.py**: Windows API调用，POE窗口检测
- **hotkey_manager.py**: 全局快捷键处理
- **process_editor.py**: 基于流程的任务编辑
- **task_panel.py**: 任务显示面板

### 主要依赖库
- **tkinter**: GUI界面框架
- **pyautogui**: 鼠标/键盘自动化  
- **keyboard**: 全局快捷键监听
- **pyperclip**: 剪贴板操作
- **psutil**: 进程管理
- **ctypes**: Windows API访问

### 数据管理
所有配置以 JSON 格式存储在 `configs/` 目录：
- `定时任务.json`: 定时任务配置
- `洗练任务.json`: 洗练任务配置  
- `背包.json`: 各分辨率下的背包配置

### 核心数据结构

#### ReforgeTask (洗练任务)
复杂的洗练任务，包含执行步骤、循环控制和条件检查。

#### ExecutionStep (执行步骤)
单个任务步骤，支持：延迟、鼠标移动、点击、键盘操作、循环、洗练物品等操作。

#### ItemInfo (物品信息)
全面的物品数据，包括类别、稀有度、前后缀词缀，以及地图专有属性（阶级、数量加成）。

### 坐标系统
- POE窗口的自动分辨率检测
- POE相对坐标与屏幕绝对坐标的转换
- 多分辨率支持，自动选择配置文件

### 任务执行引擎
- 支持嵌套循环，基于条件的退出
- 多线程任务执行
- 自动按键状态跟踪和清理
- 全面的错误处理和资源管理

### 特殊功能
- **词缀匹配**: 复杂的 AND/OR 逻辑进行物品条件检查
- **地图处理**: 地图物品的特殊处理，包含阶级和加成计算  
- **窗口监控**: 实时 POE 窗口检测和坐标适应
- **快捷键集成**: 全局快捷键控制任务 (F1/F2, Ctrl+上/下)

## 重要实现说明

### 模块交互模式
所有模块使用回调机制实现松耦合。主类在UI组件、任务管理器和数据解析器之间进行协调。

### 线程架构  
- UI在主线程运行
- 任务执行使用专用工作线程
- 快捷键监听在后台线程运行
- 线程安全的任务状态管理

### 错误处理策略
- 在所有任务执行路径中进行全面的异常捕获
- 错误时自动资源清理
- 通过UI状态更新向用户反馈
- 当找不到POE窗口时优雅降级

### 数据持久化
- 配置更改时自动保存
- 重大操作前创建备份  
- 升级时的格式兼容性处理
- 缺失文件的默认配置生成