# -*- coding: utf-8 -*-
"""UIComponents 进一步拆分的视图职责。"""

import tkinter as tk


class ItemListViewMixin:
    def refresh_item_list(self, items):
        """刷新物品坐标列表显示 - 增量更新，无闪烁"""
        parent_items, child_items = self._group_item_coordinates(items)
        current_items, current_structure = self._read_current_item_tree()
        for parent_name in sorted(parent_items):
            x, y = parent_items[parent_name]
            parent_id = self._upsert_parent(
                parent_name,
                x,
                y,
                parent_name in child_items,
                current_items,
            )
            self._sync_children(
                parent_name,
                parent_id,
                child_items.get(parent_name, []),
                current_items,
                current_structure,
            )
        self._remove_stale_parents(parent_items, current_items)

    @staticmethod
    def _group_item_coordinates(items):
        parent_items = {}
        child_items = {}
        for item_name, (x, y) in items.items():
            if '-' in item_name and item_name.split('-')[-1].isdigit():
                parent_name = '-'.join(item_name.split('-')[:-1])
                child_items.setdefault(parent_name, []).append((item_name, x, y))
            else:
                parent_items[item_name] = (x, y)
        for children in child_items.values():
            children.sort(key=lambda item: int(item[0].split('-')[-1]))
        return parent_items, child_items

    def _read_current_item_tree(self):
        current_items = {}
        current_structure = {}
        for item_id in self.item_tree.get_children():
            try:
                display_name = self.item_tree.item(item_id)['values'][0]
                real_name = self.extract_real_item_name(display_name)
                current_items[real_name] = item_id
                children = self.item_tree.get_children(item_id)
                if children:
                    current_structure[real_name] = []
                    for child_id in children:
                        child_display = self.item_tree.item(child_id)['values'][0]
                        child_real_name = self.extract_real_item_name(child_display)
                        current_structure[real_name].append(child_real_name)
                        current_items[child_real_name] = child_id
            except (IndexError, KeyError, tk.TclError, TypeError) as exc:
                print(f"读取物品列表项失败，已跳过: {exc}")
        return current_items, current_structure

    def _upsert_parent(self, name, x, y, has_children, current_items):
        display_name = f"📁 {name}" if has_children else f"📄 {name}"
        values = (display_name, x, y)
        if name not in current_items:
            item_id = self.item_tree.insert('', 'end', values=values, tags=('parent_item',))
            current_items[name] = item_id
            return item_id
        item_id = current_items[name]
        if self.item_tree.item(item_id)['values'] != values:
            self.item_tree.item(item_id, values=values)
        return item_id

    def _sync_children(self, parent, parent_id, children, current_items, structure):
        new_names = {child[0] for child in children}
        for child_name in structure.get(parent, []):
            if child_name not in new_names and child_name in current_items:
                self.item_tree.delete(current_items.pop(child_name))
        for child_name, child_x, child_y in children:
            child_index = child_name.split('-')[-1]
            display_name = f"    └── 📋 {parent}-{child_index}"
            values = (display_name, child_x, child_y)
            if child_name not in current_items:
                current_items[child_name] = self.item_tree.insert(
                    parent_id, 'end', values=values, tags=('child_item',)
                )
                continue
            child_id = current_items[child_name]
            if self.item_tree.item(child_id)['values'] != values:
                self.item_tree.item(child_id, values=values)

    def _remove_stale_parents(self, parent_items, current_items):
        for real_name, item_id in list(current_items.items()):
            is_child = '-' in real_name and real_name.split('-')[-1].isdigit()
            if not is_child and real_name not in parent_items:
                self.item_tree.delete(item_id)
    
    def extract_real_item_name(self, display_name):
        """从显示名称中提取真实的物品名称"""
        if display_name.startswith('📁 ') or display_name.startswith('📄 '):
            # 父项
            return display_name[2:]  # 去掉图标和空格
        elif display_name.startswith('    └── 📋 '):
            # 子项
            return display_name[10:]  # 去掉缩进、图标和空格
        else:
            # 如果没有特殊格式，直接返回
            return display_name
    
    def get_selected_task_id(self):
        """获取选中的定时任务ID"""
        selection = self.task_tree.selection()
        if not selection:
            return None
        item = selection[0]
        return int(self.task_tree.item(item)['values'][0])
    
    def get_selected_reforge_task_name(self):
        """获取选中的任务名称"""
        selection = self.reforge_task_tree.selection()
        if not selection:
            return None
        item = selection[0]
        display_name = self.reforge_task_tree.item(item)['values'][0]
        
        # 确保display_name是字符串类型
        display_name_str = str(display_name)
        
        # 如果是子任务（带🔗前缀），去掉前缀返回原始名称
        if display_name_str.startswith("🔗 "):
            return display_name_str[2:]  # 去掉"🔗 "前缀
        return display_name_str
    
    def on_task_tree_click(self, event):
        """处理定时任务列表点击事件"""
        # 检查点击的是否是空白区域
        item = self.task_tree.identify_row(event.y)
        if not item:
            # 点击空白处，取消所有选中
            self.task_tree.selection_remove(self.task_tree.selection())
    
    def on_reforge_task_tree_click(self, event):
        """处理任务列表点击事件"""
        # 检查点击的是否是空白区域
        item = self.reforge_task_tree.identify_row(event.y)
        if not item:
            # 点击空白处，取消所有选中
            self.reforge_task_tree.selection_remove(self.reforge_task_tree.selection())
            # 通知主程序清除任务面板选择
            if 'clear_task_panel_selection' in self.callbacks:
                self.callbacks['clear_task_panel_selection']()
    
    def on_reforge_task_selection_changed(self, event):
        """处理任务列表选择变化事件"""
        try:
            # 获取当前选中的任务
            selection = self.reforge_task_tree.selection()
            if selection:
                # 获取选中项的值
                item_values = self.reforge_task_tree.item(selection[0], 'values')
                if item_values:
                    task_name = str(item_values[0])  # 任务名称在第一列
                    # 通知主程序同步任务面板
                    if 'sync_task_panel_selection' in self.callbacks:
                        self.callbacks['sync_task_panel_selection'](task_name)
        except Exception as e:
            print(f"任务选择变化事件处理失败: {e}")
    
    def on_item_tree_single_click(self, event):
        """处理物品列表单击事件"""
        # 检查点击的是否是项目
        item = self.item_tree.identify_row(event.y)
        if item:
            # 点击了项目，选中并触发选择事件
            self.item_tree.selection_set(item)
            # 调用原来的双击回调函数来选择物品
            if 'item_tree_double_click' in self.callbacks:
                self.callbacks['item_tree_double_click'](event)
        else:
            # 点击空白处，取消所有选中
            self.item_tree.selection_remove(self.item_tree.selection())
    
