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
import json
import concurrent.futures
from pathlib import Path
from typing import List, Dict, Optional

class BuildConfig:
    """构建配置类"""
    def __init__(self, config_file: str = "build_config.json"):
        self.config_file = config_file
        self.config = self._load_config()
    
    def _load_config(self) -> Dict:
        """加载配置文件"""
        default_config = {
            "app_name": "流放之路工具",
            "target_dir": "D:/流放之路工具",
            "exclude_dirs": [".git", ".claude", "build", "dist", "__pycache__", ".vscode", ".idea"],
            "exclude_modules": [
                "matplotlib", "numpy", "scipy", "pandas", "PIL.ImageQt", "PIL.ImageTk",
                "tkinter.test", "unittest", "test", "distutils", "setuptools",
                "pkg_resources", "email", "html", "http", "urllib3", "requests",
                "certifi", "charset_normalizer", "idna", "multiprocessing.pool",
                "multiprocessing.managers", "multiprocessing.synchronize",
                "multiprocessing.heap", "multiprocessing.queues", "multiprocessing.sharedctypes"
            ],
            "hidden_imports": [
                "keyboard", "pyautogui", "psutil", "ctypes", "win32api", "win32gui", "win32process"
            ],
            "icon_file": "game.ico",
            "main_file": "main.py"
        }
        
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    user_config = json.load(f)
                    default_config.update(user_config)
        except Exception as e:
            print(f"配置文件加载失败，使用默认配置: {e}")
        
        return default_config
    
    def save_config(self):
        """保存配置文件"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"配置文件保存失败: {e}")

def get_python_files(exclude_files: List[str] = None) -> List[str]:
    """获取所有Python文件（优化版）"""
    if exclude_files is None:
        exclude_files = ['build_multi_file.py']
    
    return [
        f.name for f in Path('.').glob('*.py') 
        if f.name not in exclude_files
    ]

def get_data_directories(exclude_dirs: List[str] = None) -> List[str]:
    """获取数据目录（优化版）"""
    if exclude_dirs is None:
        exclude_dirs = ['.git', '.claude', 'build', 'dist', '__pycache__']
    
    return [
        item.name for item in Path('.').iterdir()
        if item.is_dir() and item.name not in exclude_dirs
    ]

def copy_exe_to_target(exe_path: str, target_dir: str = "release") -> Optional[str]:
    """复制exe文件到指定目录（优化版）"""
    try:
        target_path = Path(target_dir)
        target_path.mkdir(parents=True, exist_ok=True)
        print(f"创建目录: {target_path}")
        
        
        exe_file = Path(exe_path)
        target_file = target_path / exe_file.name
        
        shutil.copy2(exe_file, target_file)
        print(f"已复制到: {target_file}")
        
        if target_file.exists():
            file_size = target_file.stat().st_size / (1024 * 1024)
            print(f"目标文件大小: {file_size:.1f} MB")
            return str(target_file)
            
    except Exception as e:
        print(f"复制文件失败: {e}")
        return None

def clean_build_dirs(dirs_to_clean: List[str] = None) -> None:
    """清理构建目录（优化版）"""
    if dirs_to_clean is None:
        dirs_to_clean = ["build", "dist", "__pycache__"]
    
    def clean_dir(dir_name: str):
        dir_path = Path(dir_name)
        if dir_path.exists():
            shutil.rmtree(dir_path)
            print(f"已删除目录: {dir_name}")
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        executor.map(clean_dir, dirs_to_clean)

def build_pyinstaller_command(config: BuildConfig, python_files: List[str], data_dirs: List[str]) -> List[str]:
    """构建PyInstaller命令（优化版）"""
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed", 
        f"--name={config.config['app_name']}",
        "--clean",
        "--noconfirm",
        "--strip",
        "--optimize=2",
    ]
    
    # 添加图标
    icon_file = config.config.get('icon_file')
    if icon_file and Path(icon_file).exists():
        cmd.append(f"--icon={icon_file}")
        print(f"使用图标: {icon_file}")
    
    # 排除模块
    for module in config.config.get('exclude_modules', []):
        cmd.append(f"--exclude-module={module}")
    
    # 隐藏导入
    for module in config.config.get('hidden_imports', []):
        cmd.append(f"--hidden-import={module}")
    
    # 添加数据目录
    for data_dir in data_dirs:
        cmd.append(f"--add-data={data_dir};{data_dir}")
        print(f"添加数据目录: {data_dir}")
    
    # 主程序文件
    main_file = config.config.get('main_file', 'main.py')
    cmd.append(main_file)
    
    return cmd

def main():
    """优化后的主函数"""
    print("=== 流放之路工具多文件打包程序（优化版）===")
    
    try:
        # 检查Python版本
        if sys.version_info < (3, 7):
            raise RuntimeError("需要Python 3.7或更高版本")
        
        # 加载配置
        config = BuildConfig()
        print(f"配置已加载: {config.config_file}")
        
        # 清理之前的构建目录
        print("清理之前的构建文件...")
        clean_build_dirs()
        
        # 获取文件列表
        python_files = get_python_files()
        data_dirs = get_data_directories(config.config.get('exclude_dirs'))
        
        print(f"发现Python文件: {', '.join(python_files)}")
        print(f"发现数据目录: {', '.join(data_dirs)}")
        
        # 构建PyInstaller命令
        cmd = build_pyinstaller_command(config, python_files, data_dirs)
        
        print("开始多文件打包程序...")
        print(f"执行命令: {' '.join(cmd)}")
        
        # 执行打包
        subprocess.check_call(cmd)
        print("\n=== 多文件打包成功！ ===")
        
        # 处理生成的文件
        app_name = config.config.get('app_name', '流放之路工具')
        exe_path = f"dist/{app_name}.exe"
        
        if Path(exe_path).exists():
            file_size = Path(exe_path).stat().st_size / (1024 * 1024)
            print(f"可执行文件: {exe_path}")
            print(f"文件大小: {file_size:.1f} MB")
            
            print(f"\n包含的文件:")
            print(f"主程序: {config.config.get('main_file', 'main.py')}")
            for py_file in python_files:
                if py_file != config.config.get('main_file', 'main.py'):
                    print(f"模块: {py_file}")
            for data_dir in data_dirs:
                print(f"数据: {data_dir}/")
            
            print("\n优化效果:")
            print("✅ 使用配置文件管理参数")
            print("✅ 优化文件扫描性能")
            print("✅ 并行清理构建目录")
            print("✅ 支持多Python文件")
            print("✅ 自动包含数据目录")
            print("✅ 移除了不必要的模块")
            print("✅ 优化了Python字节码")
            print("✅ 去除了调试信息")
            
            # 复制exe文件到指定目录
            print("\n=== 复制文件到发布目录 ===")
            target_dir = config.config.get('target_dir', 'release')
            target_path = copy_exe_to_target(exe_path, target_dir)
            
            if target_path:
                print(f"✅ 文件已成功复制到发布目录")
                print(f"发布路径: {Path(target_path).absolute()}")
            else:
                print("⚠️  文件复制失败，但主程序仍在 dist 目录中")
            
            # 保存配置文件（如果不存在）
            if not Path(config.config_file).exists():
                config.save_config()
                print(f"已生成配置文件: {config.config_file}")
                
        else:
            print("警告: 可执行文件未找到")
            
    except subprocess.CalledProcessError as e:
        print(f"\n=== 打包失败: {e} ===")
        print("请检查错误信息并重试")
        sys.exit(1)
    except Exception as e:
        print(f"\n=== 程序执行失败: {e} ===")
        sys.exit(1)

if __name__ == "__main__":
    main() 