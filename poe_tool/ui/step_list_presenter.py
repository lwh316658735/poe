# -*- coding: utf-8 -*-
"""TaskEditor 的分组界面职责。"""

class StepListPresenterMixin:
    def refresh_execution_list(self):
        """刷新执行列表显示"""
        # 清空现有项
        for item in self.exec_tree.get_children():
            self.exec_tree.delete(item)
        
        # 计算每个步骤的循环层级和可见性
        loop_levels = self.calculate_loop_levels()
        visible_steps = self.calculate_visible_steps()
        
        # 添加可见的步骤
        for i, step in enumerate(self.execution_steps):
            # 跳过被折叠隐藏的步骤
            if not visible_steps[i]:
                continue
            
            # 获取步骤信息
            step_info = self.get_step_info(step)
            step_type = step_info['type']
            params = step_info['params']
            step_num = step_info['step']
            description = step_info['description']
            
            # 获取激活状态
            enabled = getattr(step, 'enabled', True) if hasattr(step, 'enabled') else step.get('enabled', True)
            
            # 获取当前步骤的循环层级
            loop_level = loop_levels.get(i, 0)
            
            # 旧任务仍保留原始数据，但键盘步骤始终使用新的自然描述。
            if step_type == 'keyboard':
                description = self.format_keyboard_description(
                    params.get('action', ''),
                    params.get('key', '')
                )
            
            # 将循环层级和折叠状态合并到描述列。
            display_description = self.format_step_description(
                step_type, loop_level, i, description
            )
            
            # 确定激活状态显示文本
            enabled_text = "✓" if enabled else "✗"
            
            # 插入条目到树形控件
            item_id = self.exec_tree.insert('', 'end', values=(
                enabled_text,
                step_num,
                display_description
            ))
            
            # 为未激活的步骤设置灰色显示
            if not enabled:
                self.exec_tree.set(item_id, '激活', '✗')
                # 使用tag设置灰色样式
                self.exec_tree.item(item_id, tags=('disabled',))
        
        # 更新统计信息
        if hasattr(self, 'update_task_statistics'):
            self.update_task_statistics()
        
        # 更新背包预览
        if hasattr(self, 'update_bag_preview'):
            self.update_bag_preview()
    
    def calculate_loop_levels(self):
        """计算每个步骤的循环嵌套层级"""
        return self.step_model.loop_levels()
    
    def calculate_visible_steps(self):
        """计算哪些步骤应该显示（考虑折叠状态）"""
        return self.step_model.visible_steps()
    
    def toggle_loop_collapse(self, loop_start_index):
        """切换循环块的折叠状态"""
        current_state = self.loop_collapsed_states.get(loop_start_index, False)
        self.loop_collapsed_states[loop_start_index] = not current_state
        self.refresh_execution_list()
        
        # 显示状态信息
        state_text = "折叠" if not current_state else "展开"
        step_info = self.get_step_info(self.execution_steps[loop_start_index])
        self.update_status(f"已{state_text}循环: {step_info['description']}")
    
    def format_step_description(self, step_type, loop_level, step_index, description):
        """将循环层级和折叠标记合并到步骤描述中。"""
        description = str(description or step_type)
        if step_type == 'loop_start':
            # 循环开始：生成前缀连接线
            prefix = self.generate_loop_prefix(loop_level)
            
            # 检查是否有匹配的循环结束，如果有则显示折叠状态
            loop_end_index = self.find_matching_loop_end_index(step_index)
            if loop_end_index != -1:
                # 有完整循环块，显示折叠指示符
                is_collapsed = self.loop_collapsed_states.get(step_index, False)
                if is_collapsed:
                    return f"[+]{description}"
                return f"{prefix}┌─[-]{description}"
            else:
                # 不完整的循环，不显示折叠指示符
                return f"{prefix}┌─{description}"
                
        elif step_type == 'loop_end':
            # 循环结束：生成前缀连接线
            prefix = self.generate_loop_prefix(loop_level)
            return f"{prefix}└─{description}"
            
        else:
            # 普通步骤：在循环内显示连接线
            if loop_level > 0:
                prefix = self.generate_loop_prefix(loop_level)
                return f"{prefix}{description}"
            else:
                # 顶层步骤：无前缀
                return description
    
    def generate_loop_prefix(self, level):
        """为每一层外部循环生成一段竖向连接线。"""
        return "│ " * max(0, level)
    
    def handle_collapse_click(self, item, click_x):
        """处理折叠指示符点击"""
        try:
            # 获取步骤编号和对应的步骤索引
            step_num = int(self.exec_tree.item(item)['values'][1])  # 步骤编号现在在第2列
            step_index = None
            for i, step in enumerate(self.execution_steps):
                step_info = self.get_step_info(step)
                if step_info['step'] == step_num:
                    step_index = i
                    break
            
            if step_index is None:
                return False
                
            step_info = self.get_step_info(self.execution_steps[step_index])
            
            # 只有循环开始步骤才能折叠
            if step_info['type'] == 'loop_start':
                # 检查是否有匹配的循环结束
                loop_end_index = self.find_matching_loop_end_index(step_index)
                if loop_end_index != -1:
                    # 折叠标记现在位于第3列（描述列）。
                    if self.exec_tree.identify_column(click_x) != '#3':
                        return False
                    description_text = str(self.exec_tree.item(item)['values'][2])
                    
                    if '[' in description_text and ']' in description_text:
                        cell_bbox = self.exec_tree.bbox(item, '描述')
                        if cell_bbox:
                            cell_x, _, cell_width, _ = cell_bbox
                            indicator_area_end = min(cell_x + 160, cell_x + cell_width)
                            if cell_x <= click_x <= indicator_area_end:
                                self.toggle_loop_collapse(step_index)
                                return True
                            
        except (ValueError, IndexError, KeyError, TypeError) as e:
            print(f"处理步骤折叠点击失败: {e}")
            
        return False
    
    def toggle_step_enabled(self, item):
        """切换步骤的激活状态"""
        values = self.exec_tree.item(item)['values']
        step_num = int(values[1])  # 步骤列现在是第2列
        
        # 找到对应的步骤
        step_index = None
        for i, step in enumerate(self.execution_steps):
            step_info = self.get_step_info(step)
            if step_info['step'] == step_num:
                step_index = i
                break
        
        if step_index is not None:
            step = self.execution_steps[step_index]
            step_info = self.get_step_info(step)
            step_type = step_info['type']
            
            # 获取当前激活状态
            current_enabled = getattr(step, 'enabled', True) if hasattr(step, 'enabled') else step.get('enabled', True)
            
            # 切换激活状态
            new_enabled = not current_enabled
            
            # 检查是否为循环块，需要成对处理
            steps_to_update = [step_index]
            status_desc = step_info['description']
            
            if step_type == 'loop_start':
                # 找到对应的loop_end
                loop_end_index = self.find_matching_loop_end_index(step_index)
                if loop_end_index != -1:
                    steps_to_update.append(loop_end_index)
                    status_desc = f"循环块({step_info['description']})"
            elif step_type == 'loop_end':
                # 找到对应的loop_start
                loop_start_index = self.find_matching_loop_start_index(step_index)
                if loop_start_index != -1:
                    steps_to_update.insert(0, loop_start_index)  # 添加到前面
                    loop_start_info = self.get_step_info(self.execution_steps[loop_start_index])
                    status_desc = f"循环块({loop_start_info['description']})"
            
            # 更新所有相关步骤的激活状态
            for idx in steps_to_update:
                target_step = self.execution_steps[idx]
                if hasattr(target_step, 'enabled'):
                    target_step.enabled = new_enabled
                else:
                    target_step['enabled'] = new_enabled
            
            # 刷新显示
            self.refresh_execution_list()
            
            # 更新状态信息
            status_text = "激活" if new_enabled else "禁用"
            self.update_status(f"已{status_text}步骤: {status_desc}")
    
