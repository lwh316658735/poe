#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多文件版本的流放之路工具打包脚本
支持多个Python文件和资源文件
"""

import os
import sys
import subprocess
import shutil

def get_python_files():
    """获取所有Python文件"""
    python_files = []
    for file in os.listdir('.'):
        if file.endswith('.py') and file != 'build_multi_file.py':
            python_files.append(file)
    return python_files

def get_data_directories():
    """获取数据目录"""
    data_dirs = []
    for item in os.listdir('.'):
        if os.path.isdir(item) and item not in ['.git', '.claude', 'build', 'dist', '__pycache__']:
            data_dirs.append(item)
    return data_dirs

def copy_exe_to_target(exe_path, target_dir="release"):
    """复制exe文件到指定目录"""
    try:
        # 创建目标目录
        if not os.path.exists(target_dir):
            os.makedirs(target_dir)
            print(f"创建目录: {target_dir}")
        
        # 复制文件
        target_path = os.path.join(target_dir, os.path.basename(exe_path))
        shutil.copy2(exe_path, target_path)
        print(f"已复制到: {target_path}")
        
        # 显示目标文件信息
        if os.path.exists(target_path):
            file_size = os.path.getsize(target_path) / (1024 * 1024)
            print(f"目标文件大小: {file_size:.1f} MB")
            return target_path
    except Exception as e:
        print(f"复制文件失败: {e}")
        return None

def main():
    """主函数"""
    print("=== 流放之路工具多文件打包程序 ===")
    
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
    
    # 获取Python文件
    python_files = get_python_files()
    print(f"发现Python文件: {', '.join(python_files)}")
    
    # 获取数据目录
    data_dirs = get_data_directories()
    print(f"发现数据目录: {', '.join(data_dirs)}")
    
    # 构建PyInstaller命令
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
    
    # 添加数据目录
    for data_dir in data_dirs:
        cmd.append(f"--add-data={data_dir};{data_dir}")
        print(f"添加数据目录: {data_dir}")
    
    # 添加主程序文件
    cmd.append("main.py")
    
    print("开始多文件打包程序...")
    print(f"执行命令: {' '.join(cmd)}")
    
    try:
        subprocess.check_call(cmd)
        print("\n=== 多文件打包成功！ ===")
        print("可执行文件位置: dist/流放之路工具.exe")
        
        # 检查生成的文件
        exe_path = "dist/流放之路工具.exe"
        if os.path.exists(exe_path):
            file_size = os.path.getsize(exe_path) / (1024 * 1024)  # MB
            print(f"文件大小: {file_size:.1f} MB")
            
            print("\n包含的文件:")
            print(f"主程序: main.py")
            for py_file in python_files:
                if py_file != 'main.py':
                    print(f"模块: {py_file}")
            for data_dir in data_dirs:
                print(f"数据: {data_dir}/")
            
            print("\n优化效果:")
            print("✅ 支持多Python文件")
            print("✅ 自动包含数据目录")
            print("✅ 移除了不必要的模块")
            print("✅ 优化了Python字节码")
            print("✅ 去除了调试信息")
            
            print("\n你可以将 dist 目录中的文件分发给其他用户")
            print("注意: 用户不需要安装Python即可运行")
            
            # 复制exe文件到指定目录
            print("\n=== 复制文件到发布目录 ===")
            target_path = copy_exe_to_target(exe_path,"D:\流放之路工具")
            if target_path:
                print(f"✅ 文件已成功复制到发布目录")
                print(f"发布路径: {os.path.abspath(target_path)}")
            else:
                print("⚠️  文件复制失败，但主程序仍在 dist 目录中")
                
        else:
            print("警告: 可执行文件未找到")
            
    except subprocess.CalledProcessError as e:
        print(f"\n=== 打包失败: {e} ===")
        print("请检查错误信息并重试")

if __name__ == "__main__":
    main() 