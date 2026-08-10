"""tkinter 窗口的无闪烁创建与显示工具。"""

import tkinter as tk


def create_hidden_toplevel(parent: tk.Misc) -> tk.Toplevel:
    """创建保持隐藏的子窗口，等待布局和定位完成后再显示。"""
    window = tk.Toplevel(parent)
    window.withdraw()
    return window


def show_window_when_ready(
    window: tk.Misc,
    geometry: str | None = None,
) -> None:
    """在隐藏状态刷新布局并应用最终位置，然后一次性显示窗口。"""
    window.update_idletasks()
    if geometry is not None:
        window.geometry(geometry)
    window.deiconify()
