#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多文件版本的流放之路工具打包脚本
支持多个Python文件和资源文件
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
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
            "target_dir": "release",
            "data_dirs": [],
            "exclude_modules": [
                "matplotlib", "numpy", "scipy", "pandas", "PIL.ImageQt", "PIL.ImageTk",
                "tkinter.test", "unittest", "test", "distutils", "setuptools",
                "pkg_resources", "email", "html", "http", "urllib3", "requests",
                "certifi", "charset_normalizer", "idna", "multiprocessing.pool",
                "multiprocessing.managers", "multiprocessing.synchronize",
                "multiprocessing.heap", "multiprocessing.queues", "multiprocessing.sharedctypes"
            ],
            "hidden_imports": [
                "keyboard", "pyautogui", "pyperclip", "psutil"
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
    """获取入口和正式包中的 Python 文件，用于构建报告。"""
    if exclude_files is None:
        exclude_files = ['build_multi_file.py']
    
    files = [Path("main.py")]
    files.extend(Path("poe_tool").rglob("*.py"))
    return [str(path) for path in files if path.name not in exclude_files]

def get_data_directories(configured_dirs: List[str] | None = None) -> List[str]:
    """仅返回配置中明确声明且存在的静态资源目录。"""
    return [
        directory
        for directory in configured_dirs or []
        if Path(directory).is_dir()
    ]

def copy_exe_to_target(exe_path: str, target_dir: str = "release") -> Optional[str]:
    """复制exe文件到指定目录（优化版）"""
    try:
        target_path = Path(target_dir)
        target_path.mkdir(parents=True, exist_ok=True)
        print(f"创建目录: {target_path}")
        
        
        exe_file = Path(exe_path)
        target_file = target_path / exe_file.name
        if target_file.exists():
            timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            target_file = target_path / f"{exe_file.stem}-{timestamp}{exe_file.suffix}"
        
        shutil.copy2(exe_file, target_file)
        print(f"已复制到: {target_file}")
        
        if target_file.exists():
            file_size = target_file.stat().st_size / (1024 * 1024)
            print(f"目标文件大小: {file_size:.1f} MB")
            return str(target_file)
            
    except Exception as e:
        print(f"复制文件失败: {e}")
        return None

def build_pyinstaller_command(
    config: BuildConfig,
    python_files: List[str],
    data_dirs: List[str],
    work_dir: Path | None = None,
    dist_dir: Path | None = None,
    spec_dir: Path | None = None,
) -> List[str]:
    """构建PyInstaller命令（优化版）"""
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed", 
        f"--name={config.config['app_name']}",
        "--clean",
        "--noconfirm",
        "--optimize=2",
    ]
    if work_dir is not None:
        cmd.append(f"--workpath={work_dir}")
    if dist_dir is not None:
        cmd.append(f"--distpath={dist_dir}")
    if spec_dir is not None:
        cmd.append(f"--specpath={spec_dir}")
    
    # 添加图标
    icon_file = config.config.get('icon_file')
    if icon_file and Path(icon_file).exists():
        cmd.append(f"--icon={Path(icon_file).resolve()}")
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

def _report_build_contents(config, python_files, data_dirs):
    print("\n包含的文件:")
    main_file = config.config.get('main_file', 'main.py')
    print(f"主程序: {main_file}")
    for py_file in python_files:
        if py_file != main_file:
            print(f"模块: {py_file}")
    for data_dir in data_dirs:
        print(f"数据: {data_dir}/")


def _report_optimizations():
    print("\n优化效果:")
    messages = (
        "使用配置文件管理参数",
        "优化文件扫描性能",
        "使用隔离临时目录，不清理或覆盖既有构建产物",
        "支持多Python文件",
        "仅包含显式声明的静态资源目录",
        "移除了不必要的模块",
        "优化了Python字节码",
        "去除了调试信息",
    )
    for message in messages:
        print(f"[OK] {message}")


def _publish_executable(exe_path, config, target_dir_override):
    print("\n=== 复制文件到发布目录 ===")
    target_dir = target_dir_override or config.config.get('target_dir', 'release')
    target_path = copy_exe_to_target(str(exe_path), target_dir)
    if target_path:
        print("[OK] 文件已成功复制到发布目录")
        print(f"发布路径: {Path(target_path).absolute()}")
    else:
        print("[WARN] 文件复制失败，临时构建产物不会保留")


def _run_isolated_build(config, python_files, data_dirs, target_dir_override):
    with tempfile.TemporaryDirectory(prefix=".poe-build-", dir=Path.cwd()) as temp:
        build_root = Path(temp)
        work_dir = build_root / "work"
        dist_dir = build_root / "dist"
        spec_dir = build_root / "spec"
        spec_dir.mkdir()
        cmd = build_pyinstaller_command(
            config, python_files, data_dirs, work_dir, dist_dir, spec_dir
        )
        print("开始多文件打包程序...")
        print(f"执行命令: {' '.join(str(part) for part in cmd)}")
        subprocess.check_call(cmd)
        print("\n=== 多文件打包成功！ ===")
        app_name = config.config.get('app_name', '流放之路工具')
        exe_path = dist_dir / f"{app_name}.exe"
        if not exe_path.exists():
            raise FileNotFoundError(f"可执行文件未找到: {exe_path}")
        print(f"可执行文件: {exe_path}")
        print(f"文件大小: {exe_path.stat().st_size / (1024 * 1024):.1f} MB")
        _report_build_contents(config, python_files, data_dirs)
        _report_optimizations()
        _publish_executable(exe_path, config, target_dir_override)


def main(target_dir_override: str | None = None):
    """验证构建环境并在隔离目录完成发布。"""
    print("=== 流放之路工具多文件打包程序（优化版）===")
    try:
        if sys.version_info[:2] != (3, 14):
            raise RuntimeError("构建环境必须使用 Python 3.14.x")
        config = BuildConfig()
        print(f"配置已加载: {config.config_file}")
        python_files = get_python_files()
        data_dirs = get_data_directories(config.config.get('data_dirs'))
        print(f"发现Python文件: {', '.join(python_files)}")
        print(f"发现数据目录: {', '.join(data_dirs)}")
        _run_isolated_build(config, python_files, data_dirs, target_dir_override)
        if not Path(config.config_file).exists():
            config.save_config()
            print(f"已生成配置文件: {config.config_file}")
    except subprocess.CalledProcessError as e:
        print(f"\n=== 打包失败: {e} ===")
        print("请检查错误信息并重试")
        sys.exit(1)
    except Exception as e:
        print(f"\n=== 程序执行失败: {e} ===")
        sys.exit(1)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target-dir", help="覆盖发布输出目录")
    args = parser.parse_args()
    main(args.target_dir)
