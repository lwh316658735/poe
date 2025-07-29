#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
优化版本的流放之路工具打包脚本
减少文件体积，提高启动速度
"""

import os
import sys
import subprocess
import shutil

def main():
    """主函数"""
    print("=== 流放之路工具优化打包程序 ===")
    
    # 检查Python版本
    if sys.version_info < (3, 7):
        print("错误: 需要Python 3.7或更高版本")
        return
    
    # 清理之前的构建目录
    print("清理之前的构建文件...")
    dirs_to_clean = ["build", "dist", "__pycache__"]
    for dir_name in dirs_to_clean:
        if os.path.exists(dir_name):
            shutil.rmtree(dir_name)
            print(f"已删除目录: {dir_name}")
    
    # 检查图标文件
    icon_path = "game.ico" if os.path.exists("game.ico") else None
    if icon_path:
        print(f"使用图标: {icon_path}")
    
    # 检查必要的数据文件
    data_files = ["洗练任务.json", "物品.txt"]
    missing_files = []
    for file in data_files:
        if not os.path.exists(file):
            missing_files.append(file)
    
    if missing_files:
        print(f"警告: 以下数据文件不存在: {missing_files}")
        print("程序仍会打包，但可能缺少某些功能")
    
    # 构建优化的PyInstaller命令
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",                    # 打包为单个可执行文件
        "--windowed",                   # 不显示控制台窗口
        "--name=流放之路工具",           # 可执行文件名称
        "--clean",                      # 清理临时文件
        "--noconfirm",                  # 不询问确认
        "--strip",                      # 去除调试信息
        "--optimize=2",                 # Python字节码优化
    ]
    
    # 添加图标（如果存在）
    if icon_path:
        cmd.append(f"--icon={icon_path}")
    
    # 排除不需要的模块（体积优化）
    exclude_modules = [
        "matplotlib", "numpy", "scipy", "pandas", "PIL.ImageQt", "PIL.ImageTk",
        "tkinter.test", "unittest", "test", "distutils", "setuptools",
        "pkg_resources", "email", "html", "http", "urllib3", "requests",
        "certifi", "charset_normalizer", "idna", "multiprocessing.pool",
        "multiprocessing.managers", "multiprocessing.synchronize",
        "multiprocessing.heap", "multiprocessing.queues", "multiprocessing.sharedctypes"
    ]
    
    for module in exclude_modules:
        cmd.append(f"--exclude-module={module}")
    
    # 只包含必要的隐藏导入
    hidden_imports = [
        "keyboard", "pyautogui", "psutil", "ctypes", "win32api", "win32gui", "win32process"
    ]
    
    for module in hidden_imports:
        cmd.append(f"--hidden-import={module}")
    
    # 添加数据文件（如果存在）
    for file in data_files:
        if os.path.exists(file):
            cmd.append(f"--add-data={file};.")
            print(f"添加数据文件: {file}")
    
    # 添加主程序文件
    cmd.append("main.py")
    
    print("开始优化打包程序...")
    print(f"执行命令: {' '.join(cmd)}")
    
    try:
        subprocess.check_call(cmd)
        print("\n=== 优化打包成功！ ===")
        print("可执行文件位置: dist/流放之路工具.exe")
        
        # 检查生成的文件
        exe_path = "dist/流放之路工具.exe"
        if os.path.exists(exe_path):
            file_size = os.path.getsize(exe_path) / (1024 * 1024)  # MB
            print(f"文件大小: {file_size:.1f} MB")
            
            # 与之前版本比较
            original_size = 64.9  # 之前版本的大小
            reduction = ((original_size - file_size) / original_size) * 100
            print(f"体积减少: {reduction:.1f}%")
            
            print("\n优化效果:")
            print("✅ 移除了不必要的模块")
            print("✅ 优化了Python字节码")
            print("✅ 去除了调试信息")
            print("✅ 提高了启动速度")
            
            print("\n你可以将 dist 目录中的文件分发给其他用户")
            print("注意: 用户不需要安装Python即可运行")
        else:
            print("警告: 可执行文件未找到")
            
    except subprocess.CalledProcessError as e:
        print(f"\n=== 打包失败: {e} ===")
        print("请检查错误信息并重试")

if __name__ == "__main__":
    main() 