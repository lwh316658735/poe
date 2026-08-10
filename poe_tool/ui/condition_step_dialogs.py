# -*- coding: utf-8 -*-
"""TaskEditor 的分组界面职责。"""

import tkinter as tk
from tkinter import ttk

from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


class ConditionStepDialogsMixin:
    def create_multi_condition_dialog(self, current_params=None):
        """创建多条件组洗物品对话框"""
        is_edit_mode = current_params is not None
        title = "编辑洗物品设置" if is_edit_mode else "洗物品设置"
        
        dialog = create_hidden_toplevel(self.edit_window)
        dialog.title(title)
        size = "800x830"
        dialog.transient(self.edit_window)
        dialog.resizable(True, True)
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_rowconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(main_frame, text="洗物品设置", font=("Microsoft YaHei", 12, "bold"))
        title_label.grid(row=0, column=0, pady=(0, 10))
        
        # 创建Notebook（标签页）
        notebook = ttk.Notebook(main_frame)
        notebook.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        # 存储条件组数据
        condition_groups = []
        
        # 初始化条件组数据
        if is_edit_mode and isinstance(current_params.get('include_affixes'), dict) and 'condition_groups' in current_params['include_affixes']:
            # 新格式：MultiConditionParams
            existing_groups = current_params['include_affixes']['condition_groups']
            for group in existing_groups:
                condition_groups.append({
                    'name': group.get('name', f'条件组{len(condition_groups)+1}'),
                    'and_affixes': group.get('and_affixes', []),
                    'or_affixes': group.get('or_affixes', []),
                    'or_min_count': group.get('or_min_count', 1),
                    'exclude_affixes': group.get('exclude_affixes', []),
                    'exclude_logic': group.get('exclude_logic', 'or'),
                    'total_affix_count': group.get('total_affix_count', 0)
                })
        else:
            # 默认创建一个条件组
            condition_groups.append({
                'name': '条件组1',
                'and_affixes': [],
                'or_affixes': [],
                'or_min_count': 1,
                'exclude_affixes': [],
                'exclude_logic': 'or',
                'total_affix_count': 0
            })
        
        # 创建条件组标签页
        tab_widgets = []
        
        def create_condition_tab(group_data, group_index):
            """创建单个条件组标签页"""
            tab_frame = ttk.Frame(notebook)
            notebook.add(tab_frame, text=group_data['name'])
            
            # 配置tab_frame的网格权重
            tab_frame.grid_columnconfigure(0, weight=1)
            tab_frame.grid_rowconfigure(0, weight=1)
            
            # 滚动框架
            canvas = tk.Canvas(tab_frame, highlightthickness=0)
            scrollbar = ttk.Scrollbar(tab_frame, orient="vertical", command=canvas.yview)
            scrollable_frame = ttk.Frame(canvas)
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            # 响应式宽度调整
            def configure_scroll_region(event):
                canvas.configure(scrollregion=canvas.bbox("all"))
                # 调整内容框架宽度以匹配画布宽度
                canvas_width = event.width
                canvas.itemconfig(canvas_window, width=canvas_width)
            
            canvas.bind('<Configure>', configure_scroll_region)
            
            # 鼠标滚轮支持
            def on_mousewheel(event):
                canvas.yview_scroll(int(-1*(event.delta/120)), "units")
            
            canvas.bind("<MouseWheel>", on_mousewheel)
            
            # 使用grid布局而非pack
            canvas.grid(row=0, column=0, sticky="nsew")
            scrollbar.grid(row=0, column=1, sticky="ns")
            
            # 主内容框架
            content_frame = ttk.Frame(scrollable_frame, padding="10")
            content_frame.pack(fill=tk.BOTH, expand=True)
            content_frame.grid_columnconfigure(0, weight=1)
            
            # 条件组名称设置
            name_frame = ttk.LabelFrame(content_frame, text="条件组名称", padding="10")
            name_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
            
            name_var = tk.StringVar(value=group_data['name'])
            name_entry = ttk.Entry(name_frame, textvariable=name_var, width=30)
            name_entry.pack()
            
            # 包含词缀框架
            include_frame = ttk.LabelFrame(content_frame, text="包含词缀设置", padding="10")
            include_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
            include_frame.grid_columnconfigure(0, weight=1)
            include_frame.grid_columnconfigure(1, weight=1)
            include_frame.grid_rowconfigure(1, weight=1)
            
            # AND词缀
            and_label = ttk.Label(include_frame, text="AND词缀 (所有必须满足, 一行一个)", font=('Microsoft YaHei', 9))
            and_label.grid(row=0, column=0, sticky=(tk.W,), padx=(0, 5))
            
            and_text_frame = ttk.Frame(include_frame)
            and_text_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
            and_text_frame.grid_columnconfigure(0, weight=1)
            and_text_frame.grid_rowconfigure(0, weight=1)
            
            and_text = tk.Text(and_text_frame, width=30, height=6, font=("Consolas", 10), wrap=tk.NONE)
            and_v_scrollbar = ttk.Scrollbar(and_text_frame, orient=tk.VERTICAL, command=and_text.yview)
            and_h_scrollbar = ttk.Scrollbar(and_text_frame, orient=tk.HORIZONTAL, command=and_text.xview)
            and_text.configure(yscrollcommand=and_v_scrollbar.set, xscrollcommand=and_h_scrollbar.set)
            
            and_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            and_v_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
            and_h_scrollbar.grid(row=1, column=0, sticky=(tk.W, tk.E))
            
            if group_data['and_affixes']:
                and_text.insert(tk.END, '\n'.join(group_data['and_affixes']))
            
            # OR词缀
            or_header_frame = ttk.Frame(include_frame)
            or_header_frame.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 0))
            
            or_label = ttk.Label(or_header_frame, text="OR词缀 (一行一个)", font=('Microsoft YaHei', 9))
            or_label.pack(side=tk.LEFT)
            
            or_count_frame = ttk.Frame(or_header_frame)
            or_count_frame.pack(side=tk.RIGHT)
            
            ttk.Label(or_count_frame, text="需满足:", font=('Microsoft YaHei', 8)).pack(side=tk.LEFT)
            or_min_count_var = tk.IntVar(value=group_data['or_min_count'])
            or_count_spinbox = ttk.Spinbox(or_count_frame, from_=1, to=20, width=5, textvariable=or_min_count_var)
            or_count_spinbox.pack(side=tk.LEFT, padx=(2, 2))
            ttk.Label(or_count_frame, text="个", font=('Microsoft YaHei', 8)).pack(side=tk.LEFT)
            
            or_text_frame = ttk.Frame(include_frame)
            or_text_frame.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(5, 0))
            or_text_frame.grid_columnconfigure(0, weight=1)
            or_text_frame.grid_rowconfigure(0, weight=1)
            
            or_text = tk.Text(or_text_frame, width=30, height=6, font=("Consolas", 10), wrap=tk.NONE)
            or_v_scrollbar = ttk.Scrollbar(or_text_frame, orient=tk.VERTICAL, command=or_text.yview)
            or_h_scrollbar = ttk.Scrollbar(or_text_frame, orient=tk.HORIZONTAL, command=or_text.xview)
            or_text.configure(yscrollcommand=or_v_scrollbar.set, xscrollcommand=or_h_scrollbar.set)
            
            or_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            or_v_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
            or_h_scrollbar.grid(row=1, column=0, sticky=(tk.W, tk.E))
            
            if group_data['or_affixes']:
                or_text.insert(tk.END, '\n'.join(group_data['or_affixes']))
            
            # 格式说明
            format_label = ttk.Label(include_frame, text="格式: 词缀名 操作符 数值 (例: 更多通货 >= 170, 物品数量 >= 120, 物品稀有度 >= 80)", 
                                    font=('Microsoft YaHei', 8), foreground='gray')
            format_label.grid(row=2, column=0, columnspan=2, sticky=(tk.W,), pady=(5, 0))
            
            # 排除词缀框架
            exclude_frame = ttk.LabelFrame(content_frame, text="排除词缀 (一行一个)", padding="10")
            exclude_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
            exclude_frame.grid_columnconfigure(0, weight=1)
            exclude_frame.grid_rowconfigure(1, weight=1)
            
            # 排除词缀逻辑选择
            exclude_logic_frame = ttk.Frame(exclude_frame)
            exclude_logic_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 5))
            
            ttk.Label(exclude_logic_frame, text="排除逻辑:", font=('Microsoft YaHei', 9)).pack(side=tk.LEFT)
            
            exclude_logic_var = tk.StringVar(value=group_data.get('exclude_logic', 'or'))
            exclude_or_radio = ttk.Radiobutton(exclude_logic_frame, text="或 (任一匹配即排除)", 
                                             variable=exclude_logic_var, value="or")
            exclude_or_radio.pack(side=tk.LEFT, padx=(10, 0))
            
            exclude_and_radio = ttk.Radiobutton(exclude_logic_frame, text="且 (全部匹配才排除)", 
                                              variable=exclude_logic_var, value="and")
            exclude_and_radio.pack(side=tk.LEFT, padx=(10, 0))
            
            exclude_text_frame = ttk.Frame(exclude_frame)
            exclude_text_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            exclude_text_frame.grid_columnconfigure(0, weight=1)
            exclude_text_frame.grid_rowconfigure(0, weight=1)
            
            exclude_text = tk.Text(exclude_text_frame, height=4, width=60, font=("Consolas", 10), wrap=tk.NONE)
            exclude_v_scrollbar = ttk.Scrollbar(exclude_text_frame, orient=tk.VERTICAL, command=exclude_text.yview)
            exclude_h_scrollbar = ttk.Scrollbar(exclude_text_frame, orient=tk.HORIZONTAL, command=exclude_text.xview)
            exclude_text.configure(yscrollcommand=exclude_v_scrollbar.set, xscrollcommand=exclude_h_scrollbar.set)
            
            exclude_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            exclude_v_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
            exclude_h_scrollbar.grid(row=1, column=0, sticky=(tk.W, tk.E))
            
            if group_data['exclude_affixes']:
                exclude_text.insert(tk.END, '\n'.join(group_data['exclude_affixes']))
            
            # 词缀数量总和设置框架
            affix_count_frame = ttk.LabelFrame(content_frame, text="词缀数量总和限制", padding="10")
            affix_count_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
            
            count_desc_frame = ttk.Frame(affix_count_frame)
            count_desc_frame.pack(fill=tk.X, pady=(0, 5))
            
            ttk.Label(count_desc_frame, text="前缀和后缀数量总和:", font=('Microsoft YaHei', 9)).pack(side=tk.LEFT)
            
            count_input_frame = ttk.Frame(affix_count_frame)
            count_input_frame.pack(fill=tk.X)
            
            total_affix_count_var = tk.IntVar(value=group_data['total_affix_count'])
            count_spinbox = ttk.Spinbox(count_input_frame, from_=0, to=20, width=8, textvariable=total_affix_count_var)
            count_spinbox.pack(side=tk.LEFT, padx=(0, 10))
            
            ttk.Label(count_input_frame, text="个 (0表示不限制数量，大于0时必须精确等于此值)", 
                     font=('Microsoft YaHei', 8), foreground='gray').pack(side=tk.LEFT)
            
            return {
                'frame': tab_frame,
                'name_var': name_var,
                'and_text': and_text,
                'or_text': or_text,
                'or_min_count_var': or_min_count_var,
                'exclude_text': exclude_text,
                'exclude_logic_var': exclude_logic_var,
                'total_affix_count_var': total_affix_count_var
            }
        
        # 创建初始标签页
        for i, group in enumerate(condition_groups):
            tab_widget = create_condition_tab(group, i)
            
            # 绑定名称变化事件来更新标签页标题
            def create_name_updater(tab_index, widget):
                def update_tab_name(event=None):
                    new_name = widget['name_var'].get().strip()
                    if new_name:
                        notebook.tab(tab_index, text=new_name)
                return update_tab_name
            
            tab_widget['name_var'].trace_add('write', lambda *args, idx=i, w=tab_widget: create_name_updater(idx, w)())
            tab_widgets.append(tab_widget)
        
        # 标签页管理按钮框架
        tab_control_frame = ttk.Frame(main_frame)
        tab_control_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        def add_condition_group():
            """添加新的条件组"""
            new_group = {
                'name': f'条件组{len(condition_groups)+1}',
                'and_affixes': [],
                'or_affixes': [],
                'or_min_count': 1,
                'exclude_affixes': [],
                'exclude_logic': 'or',
                'total_affix_count': 0
            }
            condition_groups.append(new_group)
            tab_widget = create_condition_tab(new_group, len(tab_widgets))
            
            # 绑定名称变化事件来更新标签页标题
            def update_tab_name(event=None):
                current_tab_index = len(tab_widgets)
                new_name = tab_widget['name_var'].get().strip()
                if new_name:
                    notebook.tab(current_tab_index, text=new_name)
            
            tab_widget['name_var'].trace_add('write', lambda *args: update_tab_name())
            tab_widgets.append(tab_widget)
            # 选中新添加的标签页
            notebook.select(len(tab_widgets) - 1)
        
        def remove_condition_group():
            """删除当前选中的条件组"""
            if len(condition_groups) <= 1:
                return  # 至少保留一个条件组
            
            current_tab = notebook.index(notebook.select())
            
            # 删除标签页
            notebook.forget(current_tab)
            
            # 删除数据
            condition_groups.pop(current_tab)
            tab_widgets.pop(current_tab)
        
        ttk.Button(tab_control_frame, text="添加条件组", command=add_condition_group).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(tab_control_frame, text="删除当前组", command=remove_condition_group).pack(side=tk.LEFT)
        ttk.Label(tab_control_frame, text="各条件组之间为OR关系（满足任一组即可）", 
                 font=('Microsoft YaHei', 9), foreground='blue').pack(side=tk.LEFT, padx=(20, 0))
        
        # 全局设置框架
        global_frame = ttk.LabelFrame(main_frame, text="全局设置", padding="10")
        global_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        stop_on_match_var = tk.BooleanVar(value=True)
        if is_edit_mode:
            stop_on_match_var.set(current_params.get('stop_on_match', True))
        
        stop_checkbox = ttk.Checkbutton(
            global_frame, 
            text="符合条件时停止循环（如在镶嵌循环中则停止循环，否则停止整个任务）", 
            variable=stop_on_match_var
        )
        stop_checkbox.pack(anchor=tk.W)
        
        result = [None]
        confirm = lambda: self._confirm_multi_conditions(
            tab_widgets,
            stop_on_match_var,
            is_edit_mode,
            result,
            dialog,
        )
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=4, column=0, pady=(10, 0))
        
        confirm_btn = ttk.Button(button_frame, text="确定 (Ctrl+Enter)", command=confirm, width=15)
        cancel_btn = ttk.Button(button_frame, text="取消 (Esc)", command=dialog.destroy, width=15)
        
        confirm_btn.pack(side=tk.LEFT, padx=(0, 10))
        cancel_btn.pack(side=tk.LEFT)
        
        # 绑定快捷键
        dialog.bind('<Control-Return>', lambda e: confirm())
        dialog.bind('<Escape>', lambda e: dialog.destroy())

        x = self.edit_window.winfo_x() + (self.edit_window.winfo_width() // 2) - 400
        y = self.edit_window.winfo_y() + (self.edit_window.winfo_height() // 2) - 415
        show_window_when_ready(dialog, f"{size}+{x}+{y}")
        dialog.grab_set()

        dialog.wait_window()
        return result[0]

    def _confirm_multi_conditions(
        self,
        tab_widgets,
        stop_on_match_var,
        is_edit_mode,
        result,
        dialog,
    ):
        groups = [
            group
            for index, widgets in enumerate(tab_widgets)
            if (group := self._collect_condition_group(index, widgets)) is not None
        ]
        if not groups:
            return
        stop_on_match = stop_on_match_var.get()
        params = {
            "include_affixes": {"condition_groups": groups},
            "stop_on_match": stop_on_match,
        }
        value = {
            "params": params,
            "description": self._multi_condition_description(groups, stop_on_match),
        }
        if not is_edit_mode:
            value.update({"step": self.step_counter, "type": "reforge_item"})
        result[0] = value
        dialog.destroy()

    def _collect_condition_group(self, index, widgets):
        and_affixes = self._condition_lines(widgets["and_text"])
        or_affixes = self._condition_lines(widgets["or_text"])
        if not and_affixes and not or_affixes:
            return None
        name = widgets["name_var"].get().strip() or f"条件组{index + 1}"
        return {
            "name": name,
            "and_affixes": and_affixes,
            "or_affixes": or_affixes,
            "or_min_count": widgets["or_min_count_var"].get(),
            "exclude_affixes": self._condition_lines(widgets["exclude_text"]),
            "exclude_logic": widgets["exclude_logic_var"].get(),
            "total_affix_count": widgets["total_affix_count_var"].get(),
        }

    @staticmethod
    def _condition_lines(text_widget):
        lines = text_widget.get("1.0", tk.END).strip().splitlines()
        return [line.strip() for line in lines if line.strip()]

    @staticmethod
    def _multi_condition_description(groups, stop_on_match):
        descriptions = []
        for group in groups:
            or_count = len(group["or_affixes"])
            required = group["or_min_count"]
            or_text = f"OR:{or_count}" if required == 1 else f"OR:{or_count}需{required}个"
            total = group["total_affix_count"]
            total_text = f"总数:{total}" if total > 0 else "总数:不限"
            descriptions.append(
                f"{group['name']}(AND:{len(group['and_affixes'])} {or_text} "
                f"排除:{len(group['exclude_affixes'])} {total_text})"
            )
        stop_text = "停止" if stop_on_match else "继续"
        return f"洗物品[多组] ({' OR '.join(descriptions)} 符合时:{stop_text})"
