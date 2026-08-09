# -*- coding: utf-8 -*-
"""UIComponents 提取的界面职责。"""

import datetime
import tkinter as tk
from tkinter import filedialog, messagebox

from poe_tool.infrastructure.lazy_module import LazyModule


keyboard = LazyModule("keyboard")


class StatusLogViewMixin:
    def append_status_log(self, message):
        """添加状态日志到文本区域"""
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        log_message = f"[{timestamp}] {message}\n"
        
        # 临时启用编辑模式
        self.status_text.configure(state='normal')
        
        self.status_text.insert(tk.END, log_message)
        self.status_text.see(tk.END)  # 自动滚动到最新内容
        
        # 限制日志行数，避免内存占用过多
        lines = self.status_text.get("1.0", tk.END).count('\n')
        if lines > 1000:  # 保留最新1000行
            self.status_text.delete("1.0", "100.0")  # 删除前100行
        
        # 重新设置为只读模式
        self.status_text.configure(state='disabled')
    
    def clear_status_log(self):
        """清空状态日志"""
        # 确认对话框
        result = messagebox.askyesno(
            "确认清空", 
            "确定要清空所有状态日志吗？\n此操作不可撤销。",
            icon='warning'
        )
        
        if result:
            # 临时启用编辑模式
            self.status_text.configure(state='normal')
            
            # 清空所有内容
            self.status_text.delete("1.0", tk.END)
            
            # 添加清空日志的记录
            timestamp = datetime.datetime.now().strftime("%H:%M:%S")
            self.status_text.insert(tk.END, f"[{timestamp}] 日志已清空\n")
            
            # 重新设置为只读模式
            self.status_text.configure(state='disabled')
    
    def save_status_log(self):
        """保存状态日志到本地文件"""
        try:
            # 获取当前日志内容
            log_content = self.status_text.get("1.0", tk.END)
            
            if not log_content.strip():
                messagebox.showinfo("提示", "日志为空，无需保存")
                return
            
            # 生成默认文件名（包含时间戳）
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            default_filename = f"状态日志_{timestamp}.txt"
            
            # 打开保存对话框
            file_path = filedialog.asksaveasfilename(
                title="保存状态日志",
                defaultextension=".txt",
                filetypes=[
                    ("文本文件", "*.txt"), 
                    ("日志文件", "*.log"),
                    ("所有文件", "*.*")
                ],
                initialname=default_filename
            )
            
            if file_path:
                # 保存日志到文件
                with open(file_path, 'w', encoding='utf-8') as f:
                    # 写入文件头
                    f.write("# POE自动化工具 - 状态日志\n")
                    f.write(f"# 导出时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"# 文件路径: {file_path}\n")
                    f.write(f"# 总行数: {log_content.count(chr(10))}\n")
                    f.write("#" + "="*60 + "\n\n")
                    
                    # 写入日志内容
                    f.write(log_content)
                    
                    # 写入文件尾
                    f.write("\n" + "#" + "="*60 + "\n")
                    f.write("# 日志文件结束\n")
                
                # 添加保存成功的日志记录
                self.append_status_log(f"日志已保存到: {file_path}")
                
                messagebox.showinfo("成功", f"日志已成功保存到:\n{file_path}")
                
        except Exception as e:
            messagebox.showerror("错误", f"保存日志失败: {str(e)}")
            
            # 添加失败记录
            self.append_status_log(f"保存日志失败: {str(e)}")
    
    # =========================== 快捷键捕获相关 ===========================
    
