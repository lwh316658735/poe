#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
支持自定义图标的流放之路工具打包脚本
"""

import os
import sys
import subprocess
import shutil

def create_default_icon():
    """创建默认图标（如果不存在）"""
    icon_path = "game.ico"
    if not os.path.exists(icon_path):
        print("未找到图标文件 game.ico，将使用默认图标")
        print("请确保 game.ico 文件存在于项目根目录")
        return None
    return icon_path

def main():
    """主函数"""
    print("=== 流放之路工具图标打包程序 ===")
    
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
    icon_path = create_default_icon()
    
    # 检查必要的数据文件
    data_files = ["洗练任务.json", "物品.txt"]
    missing_files = []
    for file in data_files:
        if not os.path.exists(file):
            missing_files.append(file)
    
    if missing_files:
        print(f"警告: 以下数据文件不存在: {missing_files}")
        print("程序仍会打包，但可能缺少某些功能")
    
    # 构建PyInstaller命令
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",                    # 打包为单个可执行文件
        "--windowed",                   # 不显示控制台窗口
        "--name=流放之路工具",           # 可执行文件名称
        "--clean",                      # 清理临时文件
        "--noconfirm",                  # 不询问确认
    ]
    
    # 添加图标（如果存在）
    if icon_path:
        cmd.append(f"--icon={icon_path}")
        print(f"使用图标: {icon_path}")
    
    # 添加数据文件（如果存在）
    for file in data_files:
        if os.path.exists(file):
            cmd.append(f"--add-data={file};.")
            print(f"添加数据文件: {file}")
    
    # 添加主程序文件
    cmd.append("main.py")
    
    print("开始打包程序...")
    print(f"执行命令: {' '.join(cmd)}")
    
    try:
        subprocess.check_call(cmd)
        print("\n=== 打包成功！ ===")
        print("可执行文件位置: dist/流放之路工具.exe")
        
        # 检查生成的文件
        exe_path = "dist/流放之路工具.exe"
        if os.path.exists(exe_path):
            file_size = os.path.getsize(exe_path) / (1024 * 1024)  # MB
            print(f"文件大小: {file_size:.1f} MB")
            print("\n你可以将 dist 目录中的文件分发给其他用户")
            print("注意: 用户不需要安装Python即可运行")
        else:
            print("警告: 可执行文件未找到")
            
    except subprocess.CalledProcessError as e:
        print(f"\n=== 打包失败: {e} ===")
        print("请检查错误信息并重试")

if __name__ == "__main__":
    main() 