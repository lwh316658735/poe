# -*- coding: utf-8 -*-
"""
数据解析模块
负责解析物品数据、地图数据等功能
"""
import re
from data_structures import ItemInfo, create_item_info


class DataParser:
    """数据解析器类，负责解析各种游戏数据"""
    
    def __init__(self, log_enabled=True):
        """初始化数据解析器
        
        Args:
            log_enabled (bool): 是否启用日志输出，默认为True
        """
        self.log_enabled = log_enabled
    
    def parse_item_data(self, clipboard_data, reforge_criteria=None):
        """解析物品数据，提取物品类别等信息，可选择与洗练物品条件对比"""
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
                    if self.log_enabled:
                        print(f"[物品解析] 发现物品类别: {line}")
                    data = None
                    # 如果是地图类别，调用专门的地图解析函数
                    if '地图' in line or 'Map' in line:
                        data = self.parse_map_data(clipboard_data)
                    # 如果是可堆叠通货，调用专门的通货解析函数
                    elif '可堆叠通货' in line:
                        data = self.parse_currency_data(clipboard_data)
                    # 如果是装备类别，调用专门的装备解析函数
                    elif ('物品类别:' in line and any(equip_type in line for equip_type in [
                                 '爪', '匕首', '法杖', '单手剑', '细剑', '单手斧', '单手锤', '短杖', '符文匕首',
                                 '弓', '长杖', '双手剑', '双手斧', '双手锤', '战杖', '鱼竿', '箭袋', '盾',
                                 '手套', '鞋子', '胸甲', '头部', '项链', '戒指', '腰带', '饰品',
                                 '药剂', '生命药剂', '魔力药剂', '复合药剂', '功能药剂', '酊剂',
                                 '珠宝', '深渊珠宝', '星团珠宝', '永恒珠宝'])) or line in [
                                 '爪', '匕首', '法杖', '单手剑', '细剑', '单手斧', '单手锤', '短杖', '符文匕首',
                                 '弓', '长杖', '双手剑', '双手斧', '双手锤', '战杖', '鱼竿', '箭袋', '盾',
                                 '手套', '鞋子', '胸甲', '头部', '项链', '戒指', '腰带', '饰品',
                                 '药剂', '生命药剂', '魔力药剂', '复合药剂', '功能药剂', '酊剂',
                                 '珠宝', '深渊珠宝', '星团珠宝', '永恒珠宝']:
                        data = self.parse_equipment_data(clipboard_data)
                    if data:
                        if reforge_criteria:
                            # 进行词缀对比
                            if self.log_enabled:
                                print(f"[调试] 完整的reforge_criteria: {reforge_criteria}")
                            include_affixes = reforge_criteria.get('include_affixes', [])
                            exclude_affixes = reforge_criteria.get('exclude_affixes', [])
                            exclude_logic = reforge_criteria.get('exclude_logic', 'or')
                            total_affix_count = reforge_criteria.get('total_affix_count', 0)
                            if self.log_enabled:
                                print(f"[调试] 获取到的前后缀总数限制: {total_affix_count}")
                            comparison_result = self.compare_with_reforge_criteria(data, include_affixes, exclude_affixes, total_affix_count, exclude_logic)              
                            # 打印对比结果
                            self.print_comparison_result(comparison_result, exclude_logic)                 
                            # 转换为字典格式并添加对比结果
                            if hasattr(data, '__dict__'):
                                # 如果是ItemInfo对象，转换为字典
                                data_dict = data.__dict__.copy()
                            else:
                                # 如果已经是字典，直接使用
                                data_dict = data.copy()
                            data_dict['comparison_result'] = comparison_result
                            return data_dict
                        else:
                            return data                  
                    break
            return item_info
            
        except Exception as e:
            if self.log_enabled:
                print(f"[物品解析] 解析失败: {str(e)}")
            return None
    
    def parse_equipment_data(self, clipboard_data):
        """解析装备数据，提取装备具体信息"""
        if not clipboard_data:
            return None
        
        try:
            lines = clipboard_data.strip().split('\n')
            item_info = create_item_info(category='装备')
            
            in_prefix = False
            in_suffix = False
            current_affix = None
            
            for i, line in enumerate(lines):
                line = line.strip()
                if not line:
                    continue
                
                # 处理分隔符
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
                
                # 物品类别 (第一行)
                if i == 0:
                    item_info.category = line
                
                # 稀有度
                elif '稀 有 度:' in line or 'Rarity:' in line:
                    item_info.rarity = line.split(':')[1].strip()
                
                # 物品名称和基底类型需要跳过分隔符
                elif (item_info.rarity and not item_info.name and line and 
                      not line.startswith('-') and not line.startswith('{') and 
                      line not in ['爪', '匕首', '法杖', '单手剑', '细剑', '单手斧', '单手锤', '短杖', '符文匕首', 
                                  '弓', '长杖', '双手剑', '双手斧', '双手锤', '战杖', '鱼竿', '箭袋']):
                    item_info.name = line
                
                # 基底类型 (物品名称后的第一行)
                elif (item_info.name and not item_info.base_name and line and 
                      not line.startswith('-') and not line.startswith('{') and
                      line not in ['爪', '匕首', '法杖', '单手剑', '细剑', '单手斧', '单手锤', '短杖', '符文匕首', 
                                  '弓', '长杖', '双手剑', '双手斧', '双手锤', '战杖', '鱼竿', '箭袋']):
                    item_info.base_name = line
                
                # 武器类型标识
                elif line in ['爪', '匕首', '法杖', '单手剑', '细剑', '单手斧', '单手锤', '短杖', '符文匕首', 
                             '弓', '长杖', '双手剑', '双手斧', '双手锤', '战杖', '鱼竿', '箭袋']:
                    item_info.weapon_type = line
                
                # 品质
                elif '品质:' in line or 'Quality:' in line:
                    quality_text = line.split(':')[1].strip()
                    if '+' in quality_text and '%' in quality_text:
                        numbers = re.findall(r'\d+', quality_text)
                        if numbers:
                            item_info.quality = int(numbers[0])
                
                # 物理伤害
                elif '物理伤害:' in line or 'Physical Damage:' in line:
                    damage_text = line.split(':')[1].strip()
                    item_info.physical_damage = damage_text
                
                # 元素伤害
                elif '火焰，冰霜，闪电伤害:' in line or 'Elemental Damage:' in line:
                    damage_text = line.split(':')[1].strip()
                    item_info.elemental_damage = damage_text
                
                # 攻击暴击率
                elif '攻击暴击率:' in line or 'Critical Strike Chance:' in line:
                    crit_text = line.split(':')[1].strip()
                    if '%' in crit_text:
                        numbers = re.findall(r'\d+\.?\d*', crit_text)
                        if numbers:
                            item_info.critical_chance = float(numbers[0])
                
                # 每秒攻击次数
                elif '每秒攻击次数:' in line or 'Attacks per Second:' in line:
                    speed_text = line.split(':')[1].strip()
                    numbers = re.findall(r'\d+\.?\d*', speed_text)
                    if numbers:
                        item_info.attack_speed = float(numbers[0])
                
                # 护甲值
                elif '护甲:' in line or 'Armour:' in line:
                    armor_text = line.split(':')[1].strip()
                    numbers = re.findall(r'\d+', armor_text)
                    if numbers:
                        item_info.armor = int(numbers[0])
                
                # 闪避值
                elif '闪避值:' in line or 'Evasion Rating:' in line:
                    evasion_text = line.split(':')[1].strip()
                    numbers = re.findall(r'\d+', evasion_text)
                    if numbers:
                        item_info.evasion = int(numbers[0])
                
                # 能量护盾
                elif '能量护盾:' in line or 'Energy Shield:' in line:
                    es_text = line.split(':')[1].strip()
                    numbers = re.findall(r'\d+', es_text)
                    if numbers:
                        item_info.energy_shield = int(numbers[0])
                
                # 格挡几率
                elif '格挡几率:' in line or 'Chance to Block:' in line:
                    block_text = line.split(':')[1].strip()
                    if '%' in block_text:
                        numbers = re.findall(r'\d+', block_text)
                        if numbers:
                            item_info.block_chance = int(numbers[0])
                
                # 插槽配置
                elif '插槽:' in line or 'Sockets:' in line:
                    sockets_text = line.split(':')[1].strip()
                    item_info.sockets = sockets_text
                
                # 物品等级
                elif '物品等级:' in line or 'Item Level:' in line:
                    level_text = line.split(':')[1].strip()
                    numbers = re.findall(r'\d+', level_text)
                    if numbers:
                        item_info.item_level = int(numbers[0])
                
                # 需求等级
                elif '等级:' in line and '需求:' in lines[max(0, i-1)]:
                    level_text = line.split(':')[1].strip()
                    numbers = re.findall(r'\d+', level_text)
                    if numbers:
                        if 'requirements' not in item_info.requirements:
                            item_info.requirements = {}
                        item_info.requirements['level'] = int(numbers[0])
                
                # 基底属性 (implicit)
                elif '{ 基底属性' in line or '{ Implicit' in line:
                    if current_affix and (in_prefix or in_suffix):
                        if in_prefix:
                            item_info.prefixes.append(current_affix)
                        elif in_suffix:
                            item_info.suffixes.append(current_affix)
                    in_prefix = False
                    in_suffix = False
                    current_affix = {'name': '基底属性', 'effects': []}
                
                # 前缀属性
                elif '{ 前缀属性' in line or '{ Prefix' in line:
                    if current_affix and (in_prefix or in_suffix):
                        if in_prefix:
                            item_info.prefixes.append(current_affix)
                        elif in_suffix:
                            item_info.suffixes.append(current_affix)
                    
                    in_prefix = True
                    in_suffix = False
                    if '"' in line:
                        prefix_name = line.split('"')[1]
                        if '等阶：' in line:
                            tier = line.split('等阶：')[1].split(')')[0]
                            current_affix = {'name': prefix_name, 'tier': tier, 'effects': []}
                        else:
                            current_affix = {'name': prefix_name, 'effects': []}
                
                # 后缀属性
                elif '{ 后缀属性' in line or '{ Suffix' in line:
                    if current_affix and (in_prefix or in_suffix):
                        if in_prefix:
                            item_info.prefixes.append(current_affix)
                        elif in_suffix:
                            item_info.suffixes.append(current_affix)
                    
                    in_prefix = False
                    in_suffix = True
                    if '"' in line:
                        suffix_name = line.split('"')[1]
                        if '等阶：' in line:
                            tier = line.split('等阶：')[1].split(')')[0]
                            current_affix = {'name': suffix_name, 'tier': tier, 'effects': []}
                        else:
                            current_affix = {'name': suffix_name, 'effects': []}
                
                # 附魔属性
                elif '(enchant)' in line:
                    enchant_text = line.replace('(enchant)', '').strip()
                    item_info.enchants.append(enchant_text)
                
                # 内在属性 (implicit)
                elif '(implicit)' in line:
                    implicit_text = line.replace('(implicit)', '').strip()
                    if current_affix and current_affix.get('name') == '基底属性':
                        current_affix['effects'].append(implicit_text)
                    else:
                        item_info.implicits.append(implicit_text)
                
                # 词缀效果
                elif (in_prefix or in_suffix) and current_affix and not line.startswith('{') and not line.startswith('（'):
                    if not line.endswith('(implicit)') and not line.endswith('(enchant)'):
                        current_affix['effects'].append(line)
            
            # 处理最后一个词缀
            if current_affix:
                if current_affix.get('name') == '基底属性':
                    # 基底属性的效果已经添加到 implicits 中
                    pass
                elif in_prefix:
                    item_info.prefixes.append(current_affix)
                elif in_suffix:
                    item_info.suffixes.append(current_affix)
            
            # 打印解析结果
            self.print_equipment_parsing_result(item_info)
            
            return item_info.__dict__
            
        except Exception as e:
            if self.log_enabled:
                print(f"[装备解析] 解析失败: {str(e)}")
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
                            if self.log_enabled:
                                print(f"[地图解析] 更多地图: {item_info.more_maps}%")
                
                # 更多圣甲虫
                elif '更多圣甲虫:' in line or 'More Scarabs:' in line:
                    scarabs_text = line.split(':')[1].strip()
                    if '+' in scarabs_text and '%' in scarabs_text:
                        numbers = re.findall(r'\d+', scarabs_text)
                        if numbers:
                            item_info.more_scarabs = int(numbers[0])
                            if self.log_enabled:
                                print(f"[地图解析] 更多圣甲虫: {item_info.more_scarabs}%")
                
                # 更多通货
                elif '更多通货:' in line or 'More Currency:' in line:
                    currency_text = line.split(':')[1].strip()
                    if '+' in currency_text and '%' in currency_text:
                        numbers = re.findall(r'\d+', currency_text)
                        if numbers:
                            item_info.more_currency = int(numbers[0])
                            if self.log_enabled:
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
            
            # 返回字典格式
            return item_info.__dict__
            
        except Exception as e:
            print(f"[地图解析] 解析失败: {str(e)}")
            return None

    def parse_currency_data(self, clipboard_data):
        """解析可堆叠通货数据"""
        try:
            lines = clipboard_data.strip().split('\n')
            
            # 初始化通货信息
            currency_info = {
                'category': None,
                'rarity': None,
                'name': None,
                'stack_count': None,
                'max_stack': None,
                'description': None
            }
            
            for i, line in enumerate(lines):
                line = line.strip()
                if not line or line == '--------':
                    continue
                
                # 第一行是物品类别
                if i == 0:
                    currency_info['category'] = line
                    continue
                
                # 第二行是稀有度
                if '稀 有 度:' in line or line in ['通货', '普通', '魔法', '稀有', '传奇']:
                    if '稀 有 度:' in line:
                        currency_info['rarity'] = line.split(':', 1)[1].strip()
                    else:
                        currency_info['rarity'] = line
                    continue
                
                # 获取通货名称（稀有度后的第一个非空行）
                if currency_info['rarity'] and not currency_info['name']:
                    if line and '堆叠数量:' not in line and 'Shift' not in line and '右键' not in line:
                        currency_info['name'] = line
                        continue
                
                # 解析堆叠数量
                if '堆叠数量:' in line:
                    # 格式：堆叠数量: 4,394 / 20
                    stack_info = line.split(':', 1)[1].strip()
                    if '/' in stack_info:
                        current, maximum = stack_info.split('/')
                        # 移除逗号并转换为整数
                        currency_info['stack_count'] = int(current.strip().replace(',', ''))
                        currency_info['max_stack'] = int(maximum.strip().replace(',', ''))
                    continue
                
                # 保存物品描述（功能说明）
                if currency_info['name'] and not currency_info['description']:
                    if '右键' not in line and 'Shift' not in line and line:
                        currency_info['description'] = line
                        continue
            
            if self.log_enabled:
                print(f"[通货解析] 通货名称: {currency_info['name']}")
                print(f"[通货解析] 堆叠数量: {currency_info['stack_count']}/{currency_info['max_stack']}")
                print(f"[通货解析] 描述: {currency_info['description']}")
            
            return currency_info
            
        except Exception as e:
            if self.log_enabled:
                print(f"[通货解析] 解析失败: {str(e)}")
            return None

    def compare_with_multi_condition_criteria(self, data, multi_condition_params):
        """对比解析结果与多条件组洗练物品条件"""
        if not data:
            return {"status": "no_map_data", "message": "没有地图数据"}
        
        condition_groups = multi_condition_params.get('condition_groups', [])
        if not condition_groups:
            return {"status": "no_conditions", "message": "没有条件组"}
        
        # 收集所有词缀名称（前缀+后缀）
        all_affixes = []
        for prefix in data.get('prefixes', []):
            all_affixes.append(prefix['name'])
        for suffix in data.get('suffixes', []):
            all_affixes.append(suffix['name'])
        
        result = {
            "status": "success",
            "map_affixes": all_affixes,
            "group_results": [],
            "overall_match": False
        }
        
        # 检查每个条件组
        group_match_results = []
        for i, group in enumerate(condition_groups):
            group_name = group.get('name', f'条件组{i+1}')
            
            # 构建包含词缀参数
            group_include_affixes = {
                'and_affixes': group.get('and_affixes', []),
                'or_affixes': group.get('or_affixes', []),
                'or_min_count': group.get('or_min_count', 1)
            }
            
            # 使用现有的单条件组检查逻辑
            group_result = self.compare_with_reforge_criteria(
                data,
                group_include_affixes,
                group.get('exclude_affixes', []),
                group.get('total_affix_count', 0),
                group.get('exclude_logic', 'or')
            )
            
            # 记录条件组结果
            group_info = {
                "group_name": group_name,
                "group_index": i,
                "match": group_result["overall_match"],
                "include_results": group_result["include_results"],
                "exclude_results": group_result["exclude_results"],
                "affix_count_check": group_result.get("total_affix_count_check", {})
            }
            
            result["group_results"].append(group_info)
            group_match_results.append(group_result["overall_match"])
        
        # 条件组之间是OR关系：任何一个条件组满足即可
        result["overall_match"] = any(group_match_results)
        
        # 输出调试信息
        matched_groups = [group['group_name'] for group in result["group_results"] if group['match']]
        if matched_groups:
            print(f"匹配的条件组: {', '.join(matched_groups)}")
        else:
            print("没有匹配的条件组")
        
        return result

    def compare_with_reforge_criteria(self, data, include_affixes, exclude_affixes, total_affix_count=0, exclude_logic="or"):
        """对比解析结果与洗练物品的包含/排除词缀条件"""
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
        
        # 检查包含词缀条件
        and_affixes = include_affixes.get('and_affixes', [])
        or_affixes = include_affixes.get('or_affixes', [])
        
        # 检查普通词缀的AND条件
        and_results, and_satisfied = self._check_regular_affixes(data, and_affixes, "include")
        
        # 检查普通词缀的OR条件
        or_min_count = include_affixes.get('or_min_count', 1)
        or_results, or_satisfied, or_map_only = self._check_regular_affixes_or(data, or_affixes, "include", or_min_count)
        
        # 合并结果
        result["include_results"] = and_results + or_results
        # 如果没有OR条件，则只需要满足AND条件
        if not or_affixes:
            result["meet_include_criteria"] = and_satisfied
        else:
            result["meet_include_criteria"] = and_satisfied and or_satisfied
        
        # 检查排除词缀条件
        if exclude_logic == "or":
            # OR逻辑：任何一个排除词缀匹配就不满足条件
            exclude_results, exclude_satisfied = self._check_regular_affixes(data, exclude_affixes, "exclude")
        else:
            # AND逻辑：所有排除词缀都匹配才不满足条件
            exclude_results, exclude_satisfied = self._check_exclude_affixes_and(data, exclude_affixes)
        result["exclude_results"] = exclude_results
        result["meet_exclude_criteria"] = exclude_satisfied
        
        # 检查词缀数量总和条件
        prefix_count = len(data.get('prefixes', []))
        suffix_count = len(data.get('suffixes', []))
        actual_total_count = prefix_count + suffix_count
        
        affix_count_satisfied = True
        if total_affix_count > 0:
            affix_count_satisfied = actual_total_count == total_affix_count
            result["total_affix_count_check"] = {
                "required": total_affix_count,
                "actual": actual_total_count,
                "prefix_count": prefix_count,
                "suffix_count": suffix_count,
                "satisfied": affix_count_satisfied
            }
        else:
            result["total_affix_count_check"] = {
                "required": 0,
                "actual": actual_total_count,
                "prefix_count": prefix_count,
                "suffix_count": suffix_count,
                "satisfied": True  # 0表示不限制
            }
        
        # 计算最终结果
        result["overall_match"] = (
            result["meet_include_criteria"] and 
            result["meet_exclude_criteria"] and
            affix_count_satisfied
        )
        
        print(f"Regular affixes - AND: {and_satisfied}, OR: {or_satisfied}")
        print(f"Final result - Include: {result['meet_include_criteria']}, Exclude: {result['meet_exclude_criteria']}, Overall: {result['overall_match']}")
        
        # 打印地图特殊属性值（用于调试）
        if data.get('category') == "地图":
            map_attrs = []
            more_maps = self._safe_int(data.get('more_maps', 0))
            more_scarabs = self._safe_int(data.get('more_scarabs', 0))
            more_currency = self._safe_int(data.get('more_currency', 0))
            item_quantity = self._safe_int(data.get('item_quantity', 0))
            item_rarity = self._safe_int(data.get('item_rarity', 0))
            
            if more_maps > 0:
                map_attrs.append(f"更多地图: {more_maps}%")
            if more_scarabs > 0:
                map_attrs.append(f"更多圣甲虫: {more_scarabs}%")
            if more_currency > 0:
                map_attrs.append(f"更多通货: {more_currency}%")
            if item_quantity > 0:
                map_attrs.append(f"物品数量: {item_quantity}%")
            if item_rarity > 0:
                map_attrs.append(f"物品稀有度: {item_rarity}%")
            if map_attrs:
                print(f"地图特殊属性: {', '.join(map_attrs)}")
        
        return result
    
    def _check_regular_affixes(self, data, affixes, condition_type):
        """检查普通词缀条件（AND逻辑）"""
        results = []
        satisfied = True
        
        for condition in affixes:
            # 跳过地图特殊属性
            if self._is_map_special_attribute(condition):
                continue
                
            result = self.check_affix_condition(data, condition, condition_type)
            results.append(result)
            
            if condition_type == "include" and not result["matched"]:
                satisfied = False
            elif condition_type == "exclude" and result["matched"]:
                satisfied = False
        
        return results, satisfied
    
    def _check_exclude_affixes_and(self, data, affixes):
        """检查排除词缀条件（AND逻辑）- 所有排除词缀都匹配才不满足条件"""
        results = []
        satisfied = True
        
        if not affixes:
            return results, satisfied
        
        matched_count = 0
        
        for condition in affixes:
            # 跳过地图特殊属性
            if self._is_map_special_attribute(condition):
                continue
                
            result = self.check_affix_condition(data, condition, "exclude")
            results.append(result)
            
            if result["matched"]:
                matched_count += 1
        
        # AND逻辑：只有当所有排除词缀都匹配时，才不满足条件
        if matched_count == len([a for a in affixes if not self._is_map_special_attribute(a)]):
            satisfied = False
        
        return results, satisfied
    
    def _check_regular_affixes_or(self, data, affixes, condition_type, min_count=1):
        """检查普通词缀条件（OR逻辑）"""
        results = []
        satisfied = True
        map_only = True
        
        if not affixes:
            return results, satisfied, map_only
            
        satisfied = False  # OR条件默认不满足
        matched_count = 0  # 匹配的条件数量
        
        for condition in affixes:
            if self._is_map_special_attribute(condition):
                # 地图特殊属性通过地图属性检查
                map_values = {
                    "更多地图": self._safe_int(data.get('more_maps', 0)),
                    "更多圣甲虫": self._safe_int(data.get('more_scarabs', 0)),
                    "更多通货": self._safe_int(data.get('more_currency', 0)),
                    "物品数量": self._safe_int(data.get('item_quantity', 0)),
                    "物品稀有度": self._safe_int(data.get('item_rarity', 0))
                }
                
                try:
                    parts = condition.split()
                    if len(parts) >= 3:
                        attr_name = parts[0]
                        operator = parts[1]
                        target_value = int(parts[2])
                        
                        if attr_name in map_values:
                            current_value = map_values[attr_name]
                            map_result = self._evaluate_condition(current_value, operator, target_value)
                            # 创建完整的result结构
                            message = f"{attr_name}: {current_value} {operator} {target_value} → {'✓' if map_result else '✗'}"
                            result = {
                                "matched": map_result, 
                                "condition": condition,
                                "message": message,
                                "affix_name": attr_name
                            }
                            results.append(result)
                            
                            if map_result:
                                matched_count += 1
                except (ValueError, IndexError):
                    pass
            else:
                map_only = False  # 找到了非地图特殊属性
                result = self.check_affix_condition(data, condition, condition_type)
                results.append(result)
                
                if result["matched"]:
                    matched_count += 1
        
        # 检查是否满足最小匹配数量要求
        if matched_count >= min_count:
            satisfied = True
        else:
            satisfied = False
            
        print(f"OR条件检查: 匹配数量 {matched_count}/{len(affixes)}, 需要 {min_count}, 满足: {satisfied}")
            
        return results, satisfied, map_only
    
    def _is_map_special_attribute(self, condition):
        """判断是否为地图特殊属性"""
        map_attributes = ["更多地图", "更多圣甲虫", "更多通货", "物品数量", "物品稀有度"]
        return any(attr in condition for attr in map_attributes)
    
    def _check_map_special_attributes(self, data, and_affixes, or_affixes):
        """检查地图特殊属性（更多地图、更多圣甲虫、更多通货、物品数量、物品稀有度）"""
        if data.get('category') != "地图":
            return True, True
            
        # 获取地图特殊属性值
        map_values = {
            "更多地图": self._safe_int(data.get('more_maps', 0)),
            "更多圣甲虫": self._safe_int(data.get('more_scarabs', 0)),
            "更多通货": self._safe_int(data.get('more_currency', 0)),
            "物品数量": self._safe_int(data.get('item_quantity', 0)),
            "物品稀有度": self._safe_int(data.get('item_rarity', 0))
        }
        
        # 检查AND条件
        and_result = self._check_map_conditions(and_affixes, map_values, logic_type="and")
        
        # 检查OR条件
        or_result = self._check_map_conditions(or_affixes, map_values, logic_type="or")
        
        return and_result, or_result
    
    def _check_map_conditions(self, conditions, map_values, logic_type="and"):
        """检查地图条件"""
        if not conditions:
            return True
            
        # 过滤出地图特殊属性条件
        map_conditions = [cond for cond in conditions if self._is_map_special_attribute(cond)]
        
        if not map_conditions:
            return True
            
        results = []
        for condition in map_conditions:
            try:
                parts = condition.split()
                if len(parts) < 3:
                    continue
                    
                attr_name = parts[0]
                operator = parts[1]
                target_value = int(parts[2])
                
                if attr_name not in map_values or target_value <= 0:
                    continue
                    
                current_value = map_values[attr_name]
                result = self._evaluate_condition(current_value, operator, target_value)
                results.append(result)
                
            except (ValueError, IndexError):
                continue
        
        if not results:
            return True
            
        # 根据逻辑类型返回结果
        if logic_type == "and":
            return all(results)
        else:  # or
            return any(results)
    
    def _evaluate_condition(self, current_value, operator, target_value):
        """评估条件表达式"""
        # 确保current_value不是None
        if current_value is None:
            return False
            
        operators = {
            ">": lambda x, y: x > y,
            "<": lambda x, y: x < y,
            "=": lambda x, y: x == y,
            "==": lambda x, y: x == y,
            "!=": lambda x, y: x != y,
            ">=": lambda x, y: x >= y,
            "<=": lambda x, y: x <= y
        }
        
        if operator in operators:
            try:
                return operators[operator](current_value, target_value)
            except (TypeError, ValueError):
                return False
        return False
    
    def _safe_int(self, value):
        """安全转换为整数"""
        try:
            return int(value) if value is not None else 0
        except (ValueError, TypeError):
            return 0
    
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

    def print_comparison_result(self, comparison_result, exclude_logic="or"):
        """打印词缀对比结果"""
        if not comparison_result or not self.log_enabled:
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
        logic_desc = "任一匹配即排除" if exclude_logic == "or" else "全部匹配才排除"
        print(f"[词缀对比] 排除词缀检查 ({logic_desc}):")
        exclude_results = comparison_result.get('exclude_results', [])
        if not exclude_results:
            print(f"[词缀对比]   无排除词缀条件")
        else:
            for result in exclude_results:
                status = "✗" if result['matched'] else "✓"  # 排除词缀：匹配到=不符合条件
                print(f"[词缀对比]   {status} {result['message']}")
        
        # 词缀数量总和检查结果
        affix_count_check = comparison_result.get('total_affix_count_check')
        if affix_count_check:
            print(f"[词缀对比] 词缀数量总和检查:")
            required = affix_count_check['required']
            actual = affix_count_check['actual']
            prefix_count = affix_count_check['prefix_count']
            suffix_count = affix_count_check['suffix_count']
            satisfied = affix_count_check['satisfied']
            
            if required > 0:
                status = "符合" if satisfied else "不符合"
                print(f"[词缀对比]   {status} 要求总数:{required} 实际总数:{actual} (前缀:{prefix_count} + 后缀:{suffix_count})")
            else:
                print(f"[词缀对比]   符合 无数量限制 实际总数:{actual} (前缀:{prefix_count} + 后缀:{suffix_count})")
        
        # 总体结果
        overall_match = comparison_result.get('overall_match', False)
        match_status = "符合条件 ✓" if overall_match else "不符合条件 ✗"
        print(f"[词缀对比] 总体匹配结果: {match_status}")
        print(f"[词缀对比] ================================================")

    def print_equipment_parsing_result(self, item_info):
        """打印装备解析结果"""
        if not self.log_enabled:
            return
        print(f"\n[装备解析] ==================== 装备解析结果 ====================")
        print(f"[装备解析] 物品类别: {item_info.category}")
        print(f"[装备解析] 稀有度: {item_info.rarity}")
        print(f"[装备解析] 物品名称: {item_info.name}")
        print(f"[装备解析] 基底类型: {item_info.base_name}")
        print(f"[装备解析] 武器类型: {item_info.weapon_type}")
        print(f"[装备解析] 物品等级: {item_info.item_level}")
        print(f"[装备解析] 品质: {item_info.quality}%")
        
        # 伤害信息
        if item_info.physical_damage:
            print(f"[装备解析] 物理伤害: {item_info.physical_damage}")
        if item_info.elemental_damage:
            print(f"[装备解析] 元素伤害: {item_info.elemental_damage}")
        if item_info.fire_damage:
            print(f"[装备解析] 火焰伤害: {item_info.fire_damage}")
        if item_info.cold_damage:
            print(f"[装备解析] 冰霜伤害: {item_info.cold_damage}")
        if item_info.lightning_damage:
            print(f"[装备解析] 闪电伤害: {item_info.lightning_damage}")
        if item_info.chaos_damage:
            print(f"[装备解析] 混沌伤害: {item_info.chaos_damage}")
        
        # 武器属性
        if item_info.attack_speed:
            print(f"[装备解析] 每秒攻击次数: {item_info.attack_speed}")
        if item_info.critical_chance:
            print(f"[装备解析] 攻击暴击率: {item_info.critical_chance}%")
        if item_info.weapon_range:
            print(f"[装备解析] 武器范围: {item_info.weapon_range}")
        
        # 防御属性
        if item_info.armor:
            print(f"[装备解析] 护甲值: {item_info.armor}")
        if item_info.evasion:
            print(f"[装备解析] 闪避值: {item_info.evasion}")
        if item_info.energy_shield:
            print(f"[装备解析] 能量护盾: {item_info.energy_shield}")
        if item_info.block_chance:
            print(f"[装备解析] 格挡几率: {item_info.block_chance}%")
        
        # 其他属性
        if item_info.sockets:
            print(f"[装备解析] 插槽配置: {item_info.sockets}")
        if item_info.requirements:
            print(f"[装备解析] 需求: {item_info.requirements}")
        
        # 内在属性
        if item_info.implicits:
            print(f"[装备解析] 内在属性 ({len(item_info.implicits)}个):")
            for i, implicit in enumerate(item_info.implicits, 1):
                print(f"[装备解析]   {i}. {implicit}")
        
        # 附魔属性
        if item_info.enchants:
            print(f"[装备解析] 附魔属性 ({len(item_info.enchants)}个):")
            for i, enchant in enumerate(item_info.enchants, 1):
                print(f"[装备解析]   {i}. {enchant}")
        
        # 前缀属性
        if item_info.prefixes:
            print(f"[装备解析] 前缀属性 ({len(item_info.prefixes)}个):")
            for i, prefix in enumerate(item_info.prefixes, 1):
                tier_info = f" (等阶: {prefix.get('tier')})" if prefix.get('tier') else ""
                print(f"[装备解析]   {i}. {prefix['name']}{tier_info}")
                for j, effect in enumerate(prefix.get('effects', []), 1):
                    print(f"[装备解析]      {j}) {effect}")
        
        # 后缀属性
        if item_info.suffixes:
            print(f"[装备解析] 后缀属性 ({len(item_info.suffixes)}个):")
            for i, suffix in enumerate(item_info.suffixes, 1):
                tier_info = f" (等阶: {suffix.get('tier')})" if suffix.get('tier') else ""
                print(f"[装备解析]   {i}. {suffix['name']}{tier_info}")
                for j, effect in enumerate(suffix.get('effects', []), 1):
                    print(f"[装备解析]      {j}) {effect}")
        
        print(f"[装备解析] ================================================")