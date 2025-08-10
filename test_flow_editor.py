#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
流程编辑器测试脚本
"""
import tkinter as tk
from process_editor import ProcessEditor

def main():
    """主函数"""
    root = tk.Tk()
    root.title("流程编辑器测试")
    root.geometry("400x300")
    
    # 创建流程编辑器
    editor = ProcessEditor(root)
    
    # 创建打开编辑器的按钮
    open_button = tk.Button(root, text="打开流程编辑器", 
                           command=editor.open_editor,
                           font=("Microsoft YaHei", 12),
                           bg="#4CAF50", fg="white",
                           padx=20, pady=10)
    open_button.pack(expand=True)
    
    # 添加说明文本
    info_text = tk.Text(root, height=10, width=50, font=("Microsoft YaHei", 10))
    info_text.pack(padx=20, pady=20)
    
    instructions = """使用说明：

1. 点击"打开流程编辑器"按钮打开编辑器
2. 从左侧面板拖拽节点到右侧画板
3. 右键点击节点可以选中并显示调整手柄
4. 拖拽节点边缘的蓝色小方块可以调整节点大小
5. 点击输出点（红色圆圈）开始连接
6. 点击输入点（蓝色圆圈）完成连接
7. 使用Ctrl+鼠标滚轮可以缩放画板

功能特点：
- 支持8个方向的大小调整（四个角+四个边中点）
- 节点有最小和最大尺寸限制
- 调整大小时连接点会自动重新定位
- 支持网格对齐和缩放
"""
    
    info_text.insert(tk.END, instructions)
    info_text.config(state=tk.DISABLED)
    
    root.mainloop()

if __name__ == "__main__":
    main()