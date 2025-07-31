# -*- coding: utf-8 -*-
"""
数据解析模块
负责解析物品数据、地图数据等功能
"""
import re
from data_structures import ItemInfo, create_item_info


class DataParser:
    """数据解析器类，负责解析各种游戏数据"""
    
    def parse_item_data(self, clipboard_data, reforge_criteria=None):
        """解析物品数据，提取物品类别等信息，可选择与洗物品条件对比"""
        if not clipboard_data:
            return None
        
        try:
            lines = clipboard_data.strip().split('\n')
            item_info = {
                'category': None,
                'name': None,
                'rarity': None,
                'base_type': None,
                'properties': [],
                'requirements': {},
                'affixes': []
            }
            
            # 解析物品基本信息
            for i, line in enumerate(lines):
                line = line.strip()
                if not line:
                    continue
                
                # 物品类别在第一行
                if i == 0:
                    item_info['category'] = line
                    print(f"[物品解析] 发现物品类别: {line}")
                    data = None
                    # 如果是地图类别，调用专门的地图解析函数
                    if '地图' in line or 'Map' in line:
                        data = self.parse_map_data(clipboard_data)
                    if data and reforge_criteria:
                        # 进行词缀对比
                        include_affixes = reforge_criteria.get('include_affixes', [])
                        exclude_affixes = reforge_criteria.get('exclude_affixes', [])
                        comparison_result = self.compare_with_reforge_criteria(data, include_affixes, exclude_affixes)              
                        # 打印对比结果
                        self.print_comparison_result(comparison_result)                 
                        # 为了兼容现有代码，转换为字典格式并添加对比结果
                        if hasattr(data, '__dict__'):
                            # 如果是ItemInfo对象，转换为字典
                            data_dict = data.__dict__.copy()
                        else:
                            # 如果已经是字典，直接使用
                            data_dict = data.copy()
                        data_dict['comparison_result'] = comparison_result
                        return data_dict
                    if data:
                            return data                  
                    break
            return item_info
            
        except Exception as e:
            print(f"[物品解析] 解析失败: {str(e)}")
            return None
    
    def parse_map_data(self, clipboard_data):
        """解析地图数据，提取地图具体信息"""
        if not clipboard_data:
            return None
        
        try:
            lines = clipboard_data.strip().split('\n')
            item_info = create_item_info(category='地图')
            
            #print(f"[地图解析] 开始解析地图数据")
            
            in_prefix = False
            in_suffix = False
            current_affix = None
            
            for i, line in enumerate(lines):
                line = line.strip()
                if not line:
                    continue
                
                # 处理分隔符 - 如果在解析词缀时遇到分隔符，结束当前词缀
                if line == '--------':
                    if current_affix and (in_prefix or in_suffix):
                        if in_prefix:
                            item_info.prefixes.append(current_affix)
                        else:
                            item_info.suffixes.append(current_affix)
                        in_prefix = False
                        in_suffix = False
                        current_affix = None
                    continue
                
                # 稀有度 (第二行)
                if '稀 有 度:' in line or 'Rarity:' in line:
                    item_info.rarity = line.split(':')[1].strip()
                    #print(f"[地图解析] 稀有度: {item_info.rarity}")
                
                # 地图阶级
                elif '地图阶级:' in line or 'Map Tier:' in line:
                    item_info.tier = int(line.split(':')[1].strip())
                    #print(f"[地图解析] 地图阶级: T{item_info.tier}")
                
                # 物品数量
                elif '物品数量:' in line or 'Item Quantity:' in line:
                    quantity_text = line.split(':')[1].strip()
                    if '+' in quantity_text and '%' in quantity_text:
                        # 提取数字
                        numbers = re.findall(r'\d+', quantity_text)
                        if numbers:
                            item_info.item_quantity = int(numbers[0])
                            #print(f"[地图解析] 物品数量: {item_info.item_quantity}%")
                
                # 物品稀有度
                elif '物品稀有度:' in line or 'Item Rarity:' in line:
                    rarity_text = line.split(':')[1].strip()
                    if '+' in rarity_text and '%' in rarity_text:
                        # 提取数字
                        numbers = re.findall(r'\d+', rarity_text)
                        if numbers:
                            item_info.item_rarity = int(numbers[0])
                            #print(f"[地图解析] 物品稀有度: {item_info.item_rarity}%")
                
                # 怪物群大小
                elif '怪物群大小:' in line or 'Monster Pack Size:' in line:
                    pack_text = line.split(':')[1].strip()
                    if '+' in pack_text and '%' in pack_text:
                        # 提取数字
                        numbers = re.findall(r'\d+', pack_text)
                        if numbers:
                            item_info.pack_size = int(numbers[0])
                            #print(f"[地图解析] 怪物群大小: {item_info.pack_size}%")
                
                # 品质
                elif '品质:' in line or 'Quality:' in line:
                    quality_text = line.split(':')[1].strip()
                    if '+' in quality_text and '%' in quality_text:
                        # 提取数字
                        numbers = re.findall(r'\d+', quality_text)
                        if numbers:
                            item_info.quality = int(numbers[0])
                            #print(f"[地图解析] 品质: {item_info.quality}%")
                
                # 更多地图
                elif '更多地图:' in line or 'More Maps:' in line:
                    maps_text = line.split(':')[1].strip()
                    if '+' in maps_text and '%' in maps_text:
                        numbers = re.findall(r'\d+', maps_text)
                        if numbers:
                            item_info.more_maps = int(numbers[0])
                            print(f"[地图解析] 更多地图: {item_info.more_maps}%")
                
                # 更多圣甲虫
                elif '更多圣甲虫:' in line or 'More Scarabs:' in line:
                    scarabs_text = line.split(':')[1].strip()
                    if '+' in scarabs_text and '%' in scarabs_text:
                        numbers = re.findall(r'\d+', scarabs_text)
                        if numbers:
                            item_info.more_scarabs = int(numbers[0])
                            print(f"[地图解析] 更多圣甲虫: {item_info.more_scarabs}%")
                
                # 更多通货
                elif '更多通货:' in line or 'More Currency:' in line:
                    currency_text = line.split(':')[1].strip()
                    if '+' in currency_text and '%' in currency_text:
                        numbers = re.findall(r'\d+', currency_text)
                        if numbers:
                            item_info.more_currency = int(numbers[0])
                            print(f"[地图解析] 更多通货: {item_info.more_currency}%")
                
                # 未鉴定状态
                elif line == '未鉴定' or line == 'Unidentified':
                    item_info.identified = False
                    #print(f"[地图解析] 状态: 未鉴定")
                
                # 前缀属性
                elif '{ 前缀属性' in line or '{ Prefix' in line:
                    # 如果当前已有词缀，先保存它
                    if current_affix:
                        if in_prefix:
                            item_info.prefixes.append(current_affix)
                            #print(f"[地图解析] 前缀完成(遇到新前缀): {current_affix['name']}, 效果数: {len(current_affix['effects'])}")
                        elif in_suffix:
                            item_info.suffixes.append(current_affix)
                            #print(f"[地图解析] 后缀完成(遇到新前缀): {current_affix['name']}, 效果数: {len(current_affix['effects'])}")
                    
                    in_prefix = True
                    in_suffix = False
                    # 提取前缀名称和等阶
                    if '"' in line:
                        prefix_name = line.split('"')[1]
                        if '等阶：' in line:
                            tier = line.split('等阶：')[1].split(')')[0]
                            current_affix = {'name': prefix_name, 'tier': tier, 'effects': []}
                        else:
                            current_affix = {'name': prefix_name, 'effects': []}
                        #print(f"[地图解析] 前缀属性: {prefix_name}")
                
                # 后缀属性
                elif '{ 后缀属性' in line or '{ Suffix' in line:
                    # 如果当前已有词缀，先保存它
                    if current_affix:
                        if in_prefix:
                            item_info.prefixes.append(current_affix)
                            #print(f"[地图解析] 前缀完成(遇到后缀): {current_affix['name']}, 效果数: {len(current_affix['effects'])}")
                        elif in_suffix:
                            item_info.suffixes.append(current_affix)
                            #print(f"[地图解析] 后缀完成(遇到新后缀): {current_affix['name']}, 效果数: {len(current_affix['effects'])}")
                    
                    in_prefix = False
                    in_suffix = True
                    # 提取后缀名称和等阶
                    if '"' in line:
                        suffix_name = line.split('"')[1]
                        if '等阶：' in line:
                            tier = line.split('等阶：')[1].split(')')[0]
                            current_affix = {'name': suffix_name, 'tier': tier, 'effects': []}
                        else:
                            current_affix = {'name': suffix_name, 'effects': []}
                        #print(f"[地图解析] 后缀属性: {suffix_name}")        
                # 词缀效果
                elif (in_prefix or in_suffix) and current_affix and not line.startswith('{') and not line.startswith('（'):
                    current_affix['effects'].append(line)
                    #print(f"[地图解析] {'前缀' if in_prefix else '后缀'}效果: {line}")
                
                # 基底属性效果
                elif current_affix and current_affix.get('name') == '基底属性' and not line.startswith('{'):
                    item_info.implicits.append(line)
            
            # 处理最后一个词缀
            if current_affix:
                if in_prefix:
                    item_info.prefixes.append(current_affix)
                elif in_suffix:
                    item_info.suffixes.append(current_affix)
            
            # 打印解析摘要
            #print(f"[地图解析] 解析完成")
            #print(f"[地图解析] 前缀: {len(item_info.prefixes)}个, 后缀: {len(item_info.suffixes)}个")
            
            # 返回字典格式以保持向后兼容
            return item_info.__dict__
            
        except Exception as e:
            print(f"[地图解析] 解析失败: {str(e)}")
            return None

    def compare_with_reforge_criteria(self, data, include_affixes, exclude_affixes):
        """对比解析结果与洗物品的包含/排除词缀条件"""
        if not data:
            return {"status": "no_map_data", "message": "没有地图数据"}
        
        # 收集所有词缀名称（前缀+后缀）
        all_affixes = []
        for prefix in data.get('prefixes', []):
            all_affixes.append(prefix['name'])
        for suffix in data.get('suffixes', []):
            all_affixes.append(suffix['name'])
        
        result = {
            "status": "success",
            "map_affixes": all_affixes,
            "include_results": [],
            "exclude_results": [],
            "meet_include_criteria": True,
            "meet_exclude_criteria": True,
            "overall_match": True
        }
        
        # 检查包含词缀条件 - 支持新的AND/OR结构

        # 新格式：IncludeAffixesParams结构
        and_affixes = include_affixes.get('and_affixes', [])
        or_affixes = include_affixes.get('or_affixes', [])
        
        # 检查AND条件：所有条件都必须满足
        and_results = []
        and_satisfied = True
        for and_condition in and_affixes:
            if data.get('category') == "地图":
                if "更多地图" in and_condition or "更多圣甲虫" in and_condition or "更多通货" in and_condition:
                    continue
            and_result = self.check_affix_condition(data, and_condition, "include")
            and_results.append(and_result)
            if not and_result["matched"]:
                and_satisfied = False
        
        # 检查OR条件：至少一个条件满足即可
        or_results = []
        or_satisfied = True
        #是否只有地图特有的词缀
        or_map_only_affixes = True
        if or_affixes:  # 只有当有OR条件时才检查
            or_satisfied = False  # 默认不满足，需要至少一个匹配
            for or_condition in or_affixes:
                if data.get('category') == "地图":
                    if "更多地图" in or_condition or "更多圣甲虫" in or_condition or "更多通货" in or_condition:
                        continue
                or_result = self.check_affix_condition(data, or_condition, "include")
                or_map_only_affixes = False
                or_results.append(or_result)
                if or_result["matched"]:
                    or_satisfied = True  # 找到一个匹配就满足OR条件
        if or_map_only_affixes:
            or_satisfied = True
        # 合并结果
        result["include_results"] = and_results + or_results
        print(f"and_results: {and_satisfied}, or_results: {or_satisfied}")
        result["meet_include_criteria"] = and_satisfied and or_satisfied         
        
        # 检查排除词缀条件
        for exclude_condition in exclude_affixes:
            exclude_result = self.check_affix_condition(data, exclude_condition, "exclude")
            if data.get('category') == "地图":
                if "更多地图" in exclude_condition or "更多圣甲虫" in exclude_condition or "更多通货" in exclude_condition:
                    continue
            result["exclude_results"].append(exclude_result)
            if exclude_result["matched"]:  # 如果找到了排除的词缀，说明不符合条件
                result["meet_exclude_criteria"] = False
        and_map_result = False
        or_map_result = False
        if data.get('category') == "地图":
            moreMaps = data.get('more_maps', 0)
            moreScarabs = data.get('more_scarabs', 0)
            moreCurrency = data.get('more_currency', 0)
            if moreMaps is not None:
                moreMaps = int(moreMaps)
            else:
                moreMaps = 0
            if moreScarabs is not None:
                moreScarabs = int(moreScarabs)
            else:
                moreScarabs = 0
            if moreCurrency is not None:
                moreCurrency = int(moreCurrency)
            else:
                moreCurrency = 0
            
            # 获取需要检查的条件列表
            conditions_to_check_and = include_affixes.get('and_affixes', [])
            conditions_to_check_or = include_affixes.get('or_affixes', [])
            if len(conditions_to_check_and) == 0:
                and_map_result = True
            if len(conditions_to_check_or) == 0:
                or_map_result = True

            for item in conditions_to_check_and:
                values = item.split(" ")
                if len(values) < 3:
                    continue
                name = values[0]
                operator = values[1]
                if operator == "":
                    continue
                value = int(values[2])
                if value <= 0:
                    continue
                if name == "更多地图":
                    if operator == ">":
                        if moreMaps > value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "<":
                        if moreMaps < value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "=":
                        if moreMaps == value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "!=":
                        if moreMaps != value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == ">=":
                        if moreMaps >= value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "<=":
                        if moreMaps <= value:
                            pass
                        else:
                            and_map_result = False
                elif name == "更多圣甲虫":
                    if operator == ">":
                        if moreScarabs > value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "<":
                        if moreScarabs < value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "=":
                        if moreScarabs == value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "!=":
                        if moreScarabs != value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == ">=":
                        if moreScarabs >= value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "<=":
                        if moreScarabs <= value:
                            pass
                        else:
                            and_map_result = False
                elif name == "更多通货":
                    if operator == ">":
                        if moreCurrency > value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "<":
                        if moreCurrency < value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "=":
                        if moreCurrency == value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "!=":
                        if moreCurrency != value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == ">=":
                        if moreCurrency >= value:
                            pass
                        else:
                            and_map_result = False
                    elif operator == "<=":
                        if moreCurrency <= value:
                            pass
                        else:
                            and_map_result = False
            for item in conditions_to_check_or:
                values = item.split(" ")
                if len(values) < 3:
                    continue
                name = values[0]
                operator = values[1]
                if operator == "":
                    continue
                value = int(values[2])
                if value <= 0:
                    continue
                if name == "更多地图":
                    if operator == ">":
                        if moreMaps > value:
                           or_map_result = True
                    elif operator == "<":
                        if moreMaps < value:
                           or_map_result = True
                    elif operator == "=":
                        if moreMaps == value:
                            or_map_result = True
                    elif operator == "!=":
                        if moreMaps != value:
                            or_map_result = True
                    elif operator == ">=":
                        if moreMaps >= value:
                            or_map_result = True
                    elif operator == "<=":
                        if moreMaps <= value:
                            or_map_result = True
                elif name == "更多圣甲虫":
                    if operator == ">":
                        if moreScarabs > value:
                            or_map_result = True
                    elif operator == "<":
                        if moreScarabs < value:
                            or_map_result = True
                    elif operator == "=":
                        if moreScarabs == value:
                            or_map_result = True
                    elif operator == "!=":
                        if moreScarabs != value:
                            or_map_result = True
                    elif operator == ">=":
                        if moreScarabs >= value:
                            or_map_result = True
                    elif operator == "<=":
                        if moreScarabs <= value:
                            or_map_result = True
                elif name == "更多通货":
                    if operator == ">":
                        if moreCurrency > value:
                            or_map_result = True
                    elif operator == "<":
                        if moreCurrency < value:
                            or_map_result = True
                    elif operator == "=":
                        if moreCurrency == value:
                            or_map_result = True
                    elif operator == "!=":
                        if moreCurrency != value:
                            or_map_result = True
                    elif operator == ">=":
                        if moreCurrency >= value:
                            or_map_result = True
                    elif operator == "<=":
                        if moreCurrency <= value:
                            or_map_result = True
        else:
            and_map_result = True
            or_map_result = True
        # 总体匹配结果
        print(f"and_map_result: {and_map_result}, or_map_result: {or_map_result}")
        result["overall_match"] = result["meet_include_criteria"] and result["meet_exclude_criteria"] and and_map_result and or_map_result    
        return result
    
    def check_affix_condition(self, data, condition, condition_type):
        """检查单个词缀条件"""
        # 解析条件字符串
        parts = condition.strip().split()
        if len(parts) == 1:
            # 只有词缀名称
            affix_name = parts[0]
            operator = None
            target_value = None
        elif len(parts) == 2:
            # 词缀名称 + 操作符
            affix_name = parts[0]
            operator = parts[1]
            target_value = None
        elif len(parts) >= 3:
            # 词缀名称 + 操作符 + 数值
            affix_name = parts[0]
            operator = parts[1]
            try:
                target_value = float(parts[2])
            except ValueError:
                target_value = None
        else:
            return {"matched": False, "message": f"无效的条件格式: {condition}"}
        
        # 在地图词缀中查找匹配的词缀（检查词缀名称和效果）
        matched_affix = None
        all_affixes = data.get('prefixes', []) + data.get('suffixes', [])
        match_type = None  # 记录匹配类型：'name' 或 'effect'
        matched_effect = None  # 记录匹配的效果
        
        for affix in all_affixes:
            # 首先检查词缀名称匹配
            if affix_name in affix['name'] or affix['name'] in affix_name:
                matched_affix = affix
                match_type = 'name'
                break
            
            # 如果词缀名称不匹配，检查词缀效果
            for effect in affix.get('effects', []):
                if affix_name in effect or effect in affix_name:
                    matched_affix = affix
                    match_type = 'effect'
                    matched_effect = effect
                    break
            
            if matched_affix:
                break
        
        if not matched_affix:
            return {
                "matched": False,
                "condition": condition,
                "message": f"未找到词缀: {affix_name}",
                "affix_name": affix_name
            }
        
        # 如果只是检查词缀存在性
        if not operator or not target_value:
            if match_type == 'name':
                message = f"找到词缀: {matched_affix['name']}"
            else:
                message = f"在词缀 {matched_affix['name']} 的效果中找到: {matched_effect}"
            
            return {
                "matched": True,
                "condition": condition,
                "message": message,
                "affix_name": affix_name,
                "found_affix": matched_affix['name'],
                "match_type": match_type,
                "matched_effect": matched_effect
            }
        
        # 如果需要检查数值条件，从词缀效果中提取数值
        affix_values = []
        for effect in matched_affix.get('effects', []):
            # 使用正则表达式提取数值
            numbers = re.findall(r'[\+\-]?\d+(?:\.\d+)?', effect)
            for num_str in numbers:
                try:
                    affix_values.append(float(num_str))
                except ValueError:
                    continue
        
        if not affix_values:
            return {
                "matched": False,
                "condition": condition,
                "message": f"词缀 {matched_affix['name']} 中未找到数值",
                "affix_name": affix_name,
                "found_affix": matched_affix['name']
            }
        
        # 检查数值条件（使用第一个找到的数值）
        affix_value = affix_values[0]
        condition_met = False
        
        if operator == ">":
            condition_met = affix_value > target_value
        elif operator == ">=":
            condition_met = affix_value >= target_value
        elif operator == "=":
            condition_met = abs(affix_value - target_value) < 0.01  # 浮点数比较
        elif operator == "!=":
            condition_met = abs(affix_value - target_value) >= 0.01
        elif operator == "<":
            condition_met = affix_value < target_value
        elif operator == "<=":
            condition_met = affix_value <= target_value
        
        # 构建消息，包含匹配类型信息
        if match_type == 'name':
            base_message = f"词缀 {matched_affix['name']}"
        else:
            base_message = f"词缀 {matched_affix['name']} (效果: {matched_effect})"
        
        return {
            "matched": condition_met,
            "condition": condition,
            "message": f"{base_message}: {affix_value} {operator} {target_value} = {condition_met}",
            "affix_name": affix_name,
            "found_affix": matched_affix['name'],
            "affix_value": affix_value,
            "target_value": target_value,
            "operator": operator,
            "match_type": match_type,
            "matched_effect": matched_effect
        }

    def print_comparison_result(self, comparison_result):
        """打印词缀对比结果"""
        if not comparison_result:
            return
        
        print(f"\n[词缀对比] ==================== 词缀对比结果 ====================")
        print(f"[词缀对比] 词缀: {', '.join(comparison_result.get('map_affixes', []))}")
        
        # 包含词缀检查结果
        print(f"[词缀对比] 包含词缀检查:")
        include_results = comparison_result.get('include_results', [])
        if not include_results:
            print(f"[词缀对比]   无包含词缀条件")
        else:
            for result in include_results:
                status = "✓" if result['matched'] else "✗"
                print(f"[词缀对比]   {status} {result['message']}")
        
        # 排除词缀检查结果
        print(f"[词缀对比] 排除词缀检查:")
        exclude_results = comparison_result.get('exclude_results', [])
        if not exclude_results:
            print(f"[词缀对比]   无排除词缀条件")
        else:
            for result in exclude_results:
                status = "✗" if result['matched'] else "✓"  # 排除词缀：匹配到=不符合条件
                print(f"[词缀对比]   {status} {result['message']}")
        
        # 总体结果
        overall_match = comparison_result.get('overall_match', False)
        match_status = "符合条件 ✓" if overall_match else "不符合条件 ✗"
        print(f"[词缀对比] 总体匹配结果: {match_status}")
        print(f"[词缀对比] ================================================")