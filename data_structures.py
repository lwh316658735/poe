# -*- coding: utf-8 -*-
"""
数据结构定义模块
定义了POE自动化工具中使用的所有数据结构和类型定义
"""

from typing import Dict, List, Any, Optional, Union, Literal
from dataclasses import dataclass
from enum import Enum


class StepType(Enum):
    """步骤类型枚举"""
    DELAY = "delay"
    MOUSE_MOVE = "mouse_move" 
    CLICK = "click"
    KEYBOARD = "keyboard"
    LOOP_START = "loop_start"
    LOOP_END = "loop_end"
    REFORGE_ITEM = "reforge_item"
    PLACE_ITEM = "place_item"
    BACKPACK_POSITION = "backpack_position"
    ITEM_DETECTION = "item_detection"
    MOVE_CELL = "move_cell"
    MOVE_TO_BAG_INDEX = "move_to_bag_index"


class ClickType(Enum):
    """点击类型枚举"""
    LEFT = "左键点击"
    RIGHT = "右键点击"
    MIDDLE = "中键点击"


class KeyboardAction(Enum):
    """键盘操作类型枚举"""
    PRESS = "press"        # 完整按键 (按下+松开)
    KEY_DOWN = "keydown"   # 按下并保持
    KEY_UP = "keyup"       # 松开按键


class MouseMoveType(Enum):
    """鼠标移动类型枚举"""
    ITEM = "item"          # 移动到物品位置
    COORDINATE = "coordinate"  # 移动到指定坐标


@dataclass
class DelayParams:
    """延迟参数"""
    delay_ms: int  # 延迟时间(毫秒)


@dataclass
class MouseMoveParams:
    """鼠标移动参数"""
    type: str  # "item" 或 "coordinate"
    item_name: Optional[str] = None  # 物品名称(当type为item时)
    x: Optional[int] = None  # X坐标(当type为coordinate时)
    y: Optional[int] = None  # Y坐标(当type为coordinate时)


@dataclass
class ClickParams:
    """点击参数"""
    click_type: str  # "左键点击", "右键点击", "中键点击"
    check_item_picked: bool = False  # 是否检查物品被拾取（仅左键点击有效）


@dataclass
class KeyboardParams:
    """键盘操作参数"""
    action: str  # "press", "keydown", "keyup"
    key: str     # 按键名称


@dataclass
class LoopStartParams:
    """循环开始参数"""
    loop_count: int    # 循环次数，0表示无限循环
    interval: float    # 每次循环间隔时间(秒)


@dataclass
class IncludeAffixesParams:
    """包含词缀参数结构"""
    and_affixes: List[str] = None  # AND逻辑：所有词缀都必须满足
    or_affixes: List[str] = None   # OR逻辑：只需满足其中一个词缀
    or_min_count: int = 1  # OR词缀最少满足数量
    
    def __post_init__(self):
        """初始化后处理"""
        if self.and_affixes is None:
            self.and_affixes = []
        if self.or_affixes is None:
            self.or_affixes = []


@dataclass
class ConditionGroup:
    """条件组：一个红框内的条件"""
    name: str  # 条件组名称
    and_affixes: List[str] = None  # AND逻辑：所有词缀都必须满足
    or_affixes: List[str] = None   # OR逻辑：只需满足其中一个词缀
    or_min_count: int = 1  # OR词缀最少满足数量
    exclude_affixes: List[str] = None  # 排除词缀列表
    exclude_logic: str = "or"  # 排除词缀逻辑类型："and"或"or"，默认为"or"
    total_affix_count: int = 0  # 前缀和后缀数量总和限制，0表示不限制
    
    def __post_init__(self):
        """初始化后处理"""
        if self.and_affixes is None:
            self.and_affixes = []
        if self.or_affixes is None:
            self.or_affixes = []
        if self.exclude_affixes is None:
            self.exclude_affixes = []


@dataclass
class MultiConditionParams:
    """多条件组参数：支持多个红框条件组"""
    condition_groups: List[ConditionGroup] = None  # 条件组列表，组之间是OR关系
    
    def __post_init__(self):
        if self.condition_groups is None:
            self.condition_groups = []


@dataclass
class ReforgeItemParams:
    """洗练物品参数"""
    include_affixes: Union[IncludeAffixesParams, MultiConditionParams] = None  # 包含词缀配置
    exclude_affixes: List[str] = None  # 排除词缀列表
    exclude_logic: str = "or"  # 排除词缀逻辑类型："and"或"or"，默认为"or"
    total_affix_count: int = 0  # 前缀和后缀数量总和限制，0表示不限制
    stop_on_match: bool = True  # 符合条件时是否停止
    
    def __post_init__(self):
        """初始化后处理"""
        if self.include_affixes is None:
            self.include_affixes = IncludeAffixesParams()
        if self.exclude_affixes is None:
            self.exclude_affixes = []


@dataclass  
class ItemDetectionParams:
    """物品检测参数"""
    pass  # 物品检测不需要额外参数，没有物品时自动跳过当前步骤进入下一次循环


# 参数类型联合
StepParams = Union[
    DelayParams,
    MouseMoveParams, 
    ClickParams,
    KeyboardParams,
    LoopStartParams,
    ReforgeItemParams,
    ItemDetectionParams,
    Dict[str, Any]
]


@dataclass
class ExecutionStep:
    """执行步骤数据结构"""
    step: int                    # 步骤编号
    type: str                   # 步骤类型 (StepType的值)
    params: StepParams          # 步骤参数
    description: str            # 步骤描述
    enabled: bool = True        # 是否激活该步骤，默认激活


@dataclass
class InventoryConfig:
    """背包配置数据结构"""
    cell_size: int = 30      # 每格大小(像素)
    width: int = 12          # 横向格子数
    height: int = 5          # 竖向格子数
    first_slot_x: int = -1   # 背包第一格POE坐标X
    first_slot_y: int = -1   # 背包第一格POE坐标Y


@dataclass
class ReforgeTask:
    """洗练任务数据结构"""
    id: str                         # 任务ID
    name: str                       # 任务名称  
    loop_count: int                 # 执行循环次数
    interval: float                 # 循环间隔时间(秒)
    execution_steps: List[ExecutionStep]  # 执行步骤列表
    description: str = ""           # 任务描述
    created_time: Optional[str] = None     # 创建时间
    modified_time: Optional[str] = None    # 修改时间
    is_enabled: bool = True                # 是否启用
    is_running: bool = False               # 是否正在运行
    resolution: Optional[str] = None       # 创建任务时的分辨率
    inventory_config: Optional[InventoryConfig] = None  # 背包配置
    start_position: Optional[tuple] = None     # 背包操作起始位置 (row, col)


@dataclass 
class ItemCoordinate:
    """物品坐标数据结构"""
    x: int          # POE窗口内相对X坐标
    y: int          # POE窗口内相对Y坐标
    screen_x: int   # 屏幕绝对X坐标
    screen_y: int   # 屏幕绝对Y坐标


@dataclass
class TimingTask:
    """定时任务数据结构"""
    name: str           # 任务名称
    hotkey: str         # 快捷键
    task_type: str      # 任务类型
    is_active: bool     # 是否激活


@dataclass
class ItemInfo:
    """通用物品信息数据结构"""
    category: Optional[str] = None           # 物品类别（地图、装备、通货等）
    rarity: Optional[str] = None             # 稀有度
    name: Optional[str] = None               # 物品名称
    base_name: Optional[str] = None          # 基础名称
    item_level: Optional[int] = None         # 物品等级
    quality: Optional[int] = None            # 品质
    identified: bool = True                  # 是否已鉴定
    corrupted: bool = False                  # 是否腐化
    
    # 通用属性
    properties: List[str] = None             # 属性列表
    requirements: Dict[str, Any] = None      # 需求（等级、属性等）
    
    # 词缀相关
    prefixes: List[Dict[str, Any]] = None    # 前缀属性列表
    suffixes: List[Dict[str, Any]] = None    # 后缀属性列表
    enchants: List[str] = None               # 附魔列表
    implicits: List[str] = None              # 内在属性列表
    
    # 地图专有属性（当category为地图时使用）
    tier: Optional[int] = None               # 地图阶级
    monster_level: Optional[int] = None      # 怪物等级
    item_quantity: Optional[int] = None      # 物品数量加成
    item_rarity: Optional[int] = None        # 物品稀有度加成
    pack_size: Optional[int] = None          # 怪物群大小加成
    more_maps: Optional[int] = None          # 更多地图加成
    more_scarabs: Optional[int] = None       # 更多圣甲虫加成
    more_currency: Optional[int] = None      # 更多通货加成
    
    # 装备专有属性（当category为装备时使用）  
    sockets: Optional[str] = None            # 插槽配置
    links: Optional[int] = None              # 连接数
    durability: Optional[int] = None         # 耐久度
    
    # 伤害相关属性
    physical_damage: Optional[str] = None    # 物理伤害范围 (如: "27-50")
    elemental_damage: Optional[str] = None   # 元素伤害范围 (如: "37-71")
    fire_damage: Optional[str] = None        # 火焰伤害范围
    cold_damage: Optional[str] = None        # 冰霜伤害范围
    lightning_damage: Optional[str] = None   # 闪电伤害范围
    chaos_damage: Optional[str] = None       # 混沌伤害范围
    
    # 武器属性
    attack_speed: Optional[float] = None     # 每秒攻击次数
    critical_chance: Optional[float] = None  # 攻击暴击率
    weapon_range: Optional[int] = None       # 武器范围
    
    # 防御属性
    armor: Optional[int] = None              # 护甲值
    evasion: Optional[int] = None            # 闪避值
    energy_shield: Optional[int] = None      # 能量护盾值
    block_chance: Optional[int] = None       # 格挡几率
    
    # 其他装备属性
    weapon_type: Optional[str] = None        # 武器类型
    
    # 通货专有属性（当category为通货时使用）
    stack_size: Optional[int] = None         # 堆叠数量
    
    def __post_init__(self):
        """初始化后处理，确保列表和字典字段不为None"""
        if self.properties is None:
            self.properties = []
        if self.requirements is None:
            self.requirements = {}
        if self.prefixes is None:
            self.prefixes = []
        if self.suffixes is None:
            self.suffixes = []
        if self.enchants is None:
            self.enchants = []
        if self.implicits is None:
            self.implicits = []


@dataclass
class ReforgeTaskData:
    """洗练任务JSON数据结构"""
    id: int                                    # 任务ID
    name: str                                  # 任务名称
    loop_count: int                            # 循环次数
    interval: float                            # 间隔时间(秒)
    description: str = ""                      # 任务描述
    status: str = "已停止"                     # 任务状态
    running: bool = False                      # 是否正在运行
    execution_steps: List[Dict[str, Any]] = None  # 执行步骤列表
    resolution: Optional[str] = None           # 创建任务时的分辨率
    inventory_config: Optional[Dict[str, int]] = None  # 背包配置
    
    def __post_init__(self):
        """初始化后处理"""
        if self.execution_steps is None:
            self.execution_steps = []


@dataclass
class ReforgeTasksConfig:
    """洗练任务配置文件结构"""
    task_counter: int                          # 任务计数器
    tasks: Dict[str, ReforgeTaskData] = None   # 任务字典
    
    def __post_init__(self):
        """初始化后处理"""
        if self.tasks is None:
            self.tasks = {}


@dataclass 
class TimingTaskData:
    """定时任务JSON数据结构"""
    id: int                                    # 任务ID
    key: str                                   # 按键
    interval: int                              # 间隔时间(毫秒)
    active: bool = True                        # 是否激活
    status: str = "已停止"                     # 任务状态
    running: bool = False                      # 是否正在运行


@dataclass
class TimingTasksConfig:
    """定时任务配置文件结构"""
    task_counter: int                          # 任务计数器
    tasks: Dict[str, TimingTaskData] = None    # 任务字典
    
    def __post_init__(self):
        """初始化后处理"""
        if self.tasks is None:
            self.tasks = {}


@dataclass
class AppSettings:
    """应用设置数据结构"""
    window_geometry: Optional[str] = None    # 窗口几何信息
    poe_window_title: str = "Path of Exile"  # POE窗口标题
    default_delay: int = 100                 # 默认延迟(毫秒)
    auto_save: bool = True                   # 自动保存
    debug_mode: bool = False                 # 调试模式


# 类型别名定义
TaskDict = Dict[str, ReforgeTask]
ItemCoordinateDict = Dict[str, ItemCoordinate] 
TimingTaskDict = Dict[str, TimingTask]

# JSON配置相关类型别名
ReforgeTaskDataDict = Dict[str, ReforgeTaskData]
TimingTaskDataDict = Dict[str, TimingTaskData]


# 常量定义
DEFAULT_STEP_TYPES = [
    "delay",
    "mouse_move", 
    "click",
    "keyboard",
    "loop_start",
    "loop_end", 
    "reforge_item",
    "place_item",
    "backpack_position",
    "item_detection",
    "move_cell",
    "move_to_bag_index"
]

DEFAULT_CLICK_TYPES = [
    "左键点击",
    "右键点击", 
    "中键点击"
]

DEFAULT_KEYBOARD_ACTIONS = [
    "完整按键 (按下+松开)",
    "按下并保持",
    "松开按键"
]

# 键盘操作显示名称到实际值的映射
KEYBOARD_ACTION_MAPPING = {
    "完整按键 (按下+松开)": "press",
    "按下并保持": "keydown",
    "松开按键": "keyup"
}

# 反向映射
KEYBOARD_ACTION_REVERSE_MAPPING = {
    v: k for k, v in KEYBOARD_ACTION_MAPPING.items()
}


def create_execution_step(step_num: int, step_type: str, params: dict, description: str, enabled: bool = True) -> ExecutionStep:
    """创建执行步骤的工厂函数"""
    return ExecutionStep(
        step=step_num,
        type=step_type,
        params=params,
        description=description,
        enabled=enabled
    )


def create_reforge_task(task_id: str, name: str, loop_count: int, interval: float, 
                       execution_steps: List[ExecutionStep] = None, description: str = "", 
                       resolution: str = None, inventory_config: InventoryConfig = None) -> ReforgeTask:
    """创建洗练任务的工厂函数"""
    if execution_steps is None:
        execution_steps = []
    
    return ReforgeTask(
        id=task_id,
        name=name,
        loop_count=loop_count,
        interval=interval,
        execution_steps=execution_steps,
        description=description,
        resolution=resolution,
        inventory_config=inventory_config
    )


def create_item_info(category: str = None) -> ItemInfo:
    """创建物品信息的工厂函数"""
    return ItemInfo(category=category)


def create_reforge_tasks_config(task_counter: int = 0) -> ReforgeTasksConfig:
    """创建洗练任务配置的工厂函数"""
    return ReforgeTasksConfig(task_counter=task_counter)


def create_timing_tasks_config(task_counter: int = 0) -> TimingTasksConfig:
    """创建定时任务配置的工厂函数"""
    return TimingTasksConfig(task_counter=task_counter)


def dict_to_reforge_task_data(data: dict) -> ReforgeTaskData:
    """将字典转换为ReforgeTaskData对象"""
    return ReforgeTaskData(
        id=data['id'],
        name=data['name'],
        loop_count=data['loop_count'],
        interval=data['interval'],
        description=data.get('description', ''),
        status=data.get('status', '已停止'),
        running=data.get('running', False),
        execution_steps=data.get('execution_steps', []),
        resolution=data.get('resolution', None),
        inventory_config=data.get('inventory_config', None)
    )


def reforge_task_data_to_dict(task: ReforgeTaskData) -> dict:
    """将ReforgeTaskData对象转换为字典"""
    return {
        'id': task.id,
        'name': task.name,
        'description': task.description,
        'loop_count': task.loop_count,
        'interval': task.interval,
        'status': task.status,
        'running': task.running,
        'execution_steps': task.execution_steps,
        'resolution': task.resolution,
        'inventory_config': task.inventory_config
    }


def dict_to_reforge_tasks_config(data: dict) -> ReforgeTasksConfig:
    """将字典转换为ReforgeTasksConfig对象"""
    config = ReforgeTasksConfig(task_counter=data.get('task_counter', 0))
    
    tasks_data = data.get('tasks', {})
    for task_id, task_data in tasks_data.items():
        config.tasks[task_id] = dict_to_reforge_task_data(task_data)
    
    return config


def reforge_tasks_config_to_dict(config: ReforgeTasksConfig) -> dict:
    """将ReforgeTasksConfig对象转换为字典"""
    tasks_dict = {}
    for task_id, task in config.tasks.items():
        tasks_dict[task_id] = reforge_task_data_to_dict(task)
    
    return {
        'task_counter': config.task_counter,
        'tasks': tasks_dict
    }


def dict_to_timing_task_data(data: dict) -> TimingTaskData:
    """将字典转换为TimingTaskData对象"""
    return TimingTaskData(
        id=data['id'],
        key=data['key'],
        interval=data['interval'],
        active=data.get('active', True),
        status=data.get('status', '已停止'),
        running=data.get('running', False)
    )


def timing_task_data_to_dict(task: TimingTaskData) -> dict:
    """将TimingTaskData对象转换为字典"""
    return {
        'id': task.id,
        'key': task.key,
        'interval': task.interval,
        'active': task.active,
        'status': task.status,
        'running': task.running
    }


def dict_to_timing_tasks_config(data: dict) -> TimingTasksConfig:
    """将字典转换为TimingTasksConfig对象"""
    config = TimingTasksConfig(task_counter=data.get('task_counter', 0))
    
    tasks_data = data.get('tasks', {})
    for task_id, task_data in tasks_data.items():
        config.tasks[task_id] = dict_to_timing_task_data(task_data)
    
    return config


def timing_tasks_config_to_dict(config: TimingTasksConfig) -> dict:
    """将TimingTasksConfig对象转换为字典"""
    tasks_dict = {}
    for task_id, task in config.tasks.items():
        tasks_dict[task_id] = timing_task_data_to_dict(task)
    
    return {
        'task_counter': config.task_counter,
        'tasks': tasks_dict
    }


def validate_execution_step(step_data: dict) -> bool:
    """验证执行步骤数据的有效性"""
    required_fields = ['step', 'type', 'params', 'description']
    
    # 检查必需字段
    for field in required_fields:
        if field not in step_data:
            return False
    
    # 检查步骤类型是否有效
    if step_data['type'] not in DEFAULT_STEP_TYPES:
        return False
    
    # 根据步骤类型验证参数
    step_type = step_data['type']
    params = step_data['params']
    
    if step_type == 'delay':
        return 'delay_ms' in params and isinstance(params['delay_ms'], int)
    elif step_type == 'mouse_move':
        return 'type' in params and params['type'] in ['item', 'coordinate']
    elif step_type == 'click':
        return 'click_type' in params and params['click_type'] in DEFAULT_CLICK_TYPES
    elif step_type == 'keyboard':
        return 'action' in params and 'key' in params
    elif step_type == 'loop_start':
        return 'loop_count' in params and 'interval' in params
    elif step_type == 'reforge_item':
        required_params = 'include_affixes' in params and 'exclude_affixes' in params
        # total_affix_count 是可选参数，如果存在应该是整数
        if 'total_affix_count' in params:
            return required_params and isinstance(params['total_affix_count'], int)
        return required_params
    elif step_type == 'place_item':
        return True  # 放置物品不需要特殊参数
    elif step_type == 'backpack_position':
        return 'item_size' in params
    elif step_type == 'item_detection':
        return True  # 物品检测不需要特殊参数
    elif step_type == 'move_cell':
        return 'rows' in params and 'cols' in params
    elif step_type == 'move_to_bag_index':
        return True  # 移动到背包索引位置不需要特殊参数
    
    return True


def validate_reforge_task(task_data: dict) -> bool:
    """验证洗练任务数据的有效性"""
    required_fields = ['id', 'name', 'loop_count', 'interval', 'execution_steps']
    
    # 检查必需字段
    for field in required_fields:
        if field not in task_data:
            return False
    
    # 验证执行步骤
    for step in task_data['execution_steps']:
        if not validate_execution_step(step):
            return False
    
    return True


# 示例数据结构用法
if __name__ == "__main__":
    # 创建示例执行步骤
    delay_step = create_execution_step(
        step_num=1,
        step_type="delay", 
        params={"delay_ms": 100},
        description="延迟 100 毫秒"
    )
    
    click_step = create_execution_step(
        step_num=2,
        step_type="click",
        params={"click_type": "左键点击"},
        description="左键点击"
    )
    
    # 创建示例任务
    task = create_reforge_task(
        task_id="task_001",
        name="示例洗练任务",
        loop_count=10,
        interval=1.0,  
        execution_steps=[delay_step, click_step]
    )
    
    print("示例任务创建成功:")
    print(f"任务名称: {task.name}")
    print(f"循环次数: {task.loop_count}")
    print(f"执行步骤数: {len(task.execution_steps)}")