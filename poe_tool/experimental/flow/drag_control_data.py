# -*- coding: utf-8 -*-
"""
拖动控件数据结构模块
定义拖动控件系统中使用的数据结构
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum


class NodeType(Enum):
    """节点类型枚举"""
    # 基础操作
    DELAY = "delay"                    # 延迟
    MOUSE_MOVE = "mouse_move"          # 鼠标移动
    CLICK = "click"                    # 点击
    KEYBOARD = "keyboard"              # 键盘操作
    
    # 流程控制
    LOOP_START = "loop_start"          # 循环开始
    LOOP_END = "loop_end"              # 循环结束
    
    # POE特定功能
    REFORGE_ITEM = "reforge_item"      # 洗练物品
    PLACE_ITEM = "place_item"          # 放置物品
    BACKPACK_POSITION = "backpack_position"  # 背包位置
    ITEM_DETECTION = "item_detection"  # 物品检测
    
    # 逻辑判断
    CONDITION = "condition"            # 条件判断
    IF_ELSE = "if_else"               # 分支判断
    
    # 特殊节点
    START = "start"                   # 开始节点
    END = "end"                       # 结束节点


class NodeCategory(Enum):
    """节点分类枚举"""
    BASIC = "基础操作"
    FLOW_CONTROL = "流程控制"
    POE_SPECIFIC = "POE功能"
    LOGIC = "逻辑判断"
    SPECIAL = "特殊节点"


@dataclass
class NodePosition:
    """节点位置"""
    x: int
    y: int


@dataclass
class ConnectionPoint:
    """连接点"""
    node_id: str      # 节点ID
    point_type: str   # 连接点类型: "input", "output", "true", "false"
    point_index: int = 0  # 连接点索引（一个节点可能有多个输入/输出）


@dataclass
class Connection:
    """连接线"""
    from_point: ConnectionPoint  # 起始连接点
    to_point: ConnectionPoint    # 目标连接点


@dataclass
class DragNode:
    """拖动节点"""
    id: str                      # 节点唯一ID
    node_type: NodeType          # 节点类型
    category: NodeCategory       # 节点分类
    name: str                    # 节点显示名称
    description: str             # 节点描述
    position: NodePosition       # 节点位置
    params: Dict[str, Any]       # 节点参数
    width: int = 120             # 节点宽度
    height: int = 60             # 节点高度
    color: str = "#E3F2FD"       # 节点颜色
    
    # 连接点配置
    input_points: int = 1        # 输入连接点数量
    output_points: int = 1       # 输出连接点数量
    has_condition_outputs: bool = False  # 是否有条件输出（true/false）


@dataclass
class FlowChart:
    """流程图"""
    id: str                      # 流程图ID
    name: str                    # 流程图名称
    description: str             # 流程图描述
    nodes: Dict[str, DragNode]   # 节点字典
    connections: List[Connection] # 连接线列表
    created_time: Optional[str] = None
    modified_time: Optional[str] = None


# 预定义的节点模板
NODE_TEMPLATES = {
    NodeType.DELAY: {
        "name": "延迟",
        "description": "等待指定时间",
        "category": NodeCategory.BASIC,
        "color": "#FFECB3",
        "params": {"delay_ms": 1000},
        "input_points": 1,
        "output_points": 1
    },
    
    NodeType.MOUSE_MOVE: {
        "name": "鼠标移动",
        "description": "移动鼠标到指定位置",
        "category": NodeCategory.BASIC,
        "color": "#C8E6C9",
        "params": {"type": "coordinate", "x": 0, "y": 0, "item_name": ""},
        "input_points": 1,
        "output_points": 1
    },
    
    NodeType.CLICK: {
        "name": "点击",
        "description": "执行鼠标点击",
        "category": NodeCategory.BASIC,
        "color": "#C8E6C9",
        "params": {"click_type": "左键点击"},
        "input_points": 1,
        "output_points": 1
    },
    
    NodeType.KEYBOARD: {
        "name": "键盘操作",
        "description": "执行键盘按键",
        "category": NodeCategory.BASIC,
        "color": "#C8E6C9",
        "params": {"action": "press", "key": ""},
        "input_points": 1,
        "output_points": 1
    },
    
    NodeType.LOOP_START: {
        "name": "循环开始",
        "description": "开始循环",
        "category": NodeCategory.FLOW_CONTROL,
        "color": "#FFD54F",
        "params": {"loop_count": 1, "interval": 1.0},
        "input_points": 1,
        "output_points": 1
    },
    
    NodeType.LOOP_END: {
        "name": "循环结束",
        "description": "结束循环",
        "category": NodeCategory.FLOW_CONTROL,
        "color": "#FFD54F",
        "params": {},
        "input_points": 1,
        "output_points": 1
    },
    
    NodeType.REFORGE_ITEM: {
        "name": "洗练物品",
        "description": "检查物品词缀并洗练",
        "category": NodeCategory.POE_SPECIFIC,
        "color": "#F8BBD9",
        "params": {
            "include_affixes": [],
            "exclude_affixes": [],
            "exclude_logic": "or",
            "total_affix_count": 0,
            "stop_on_match": True
        },
        "input_points": 1,
        "output_points": 1,
        "has_condition_outputs": True
    },
    
    NodeType.PLACE_ITEM: {
        "name": "放置物品",
        "description": "将物品放置到背包",
        "category": NodeCategory.POE_SPECIFIC,
        "color": "#F8BBD9",
        "params": {},
        "input_points": 1,
        "output_points": 1
    },
    
    NodeType.ITEM_DETECTION: {
        "name": "物品检测",
        "description": "检测物品是否存在",
        "category": NodeCategory.POE_SPECIFIC,
        "color": "#F8BBD9",
        "params": {},
        "input_points": 1,
        "output_points": 1,
        "has_condition_outputs": True
    },
    
    NodeType.CONDITION: {
        "name": "条件判断",
        "description": "根据条件分支执行",
        "category": NodeCategory.LOGIC,
        "color": "#FFAB91",
        "params": {"condition_type": "custom", "condition_value": ""},
        "input_points": 1,
        "output_points": 0,
        "has_condition_outputs": True
    },
    
    NodeType.START: {
        "name": "开始",
        "description": "流程开始",
        "category": NodeCategory.SPECIAL,
        "color": "#A5D6A7",
        "params": {},
        "input_points": 0,
        "output_points": 1
    },
    
    NodeType.END: {
        "name": "结束",
        "description": "流程结束",
        "category": NodeCategory.SPECIAL,
        "color": "#FFCDD2",
        "params": {},
        "input_points": 1,
        "output_points": 0
    }
}


def create_node_from_template(node_type: NodeType, node_id: str, position: NodePosition) -> DragNode:
    """从模板创建节点"""
    template = NODE_TEMPLATES.get(node_type)
    if not template:
        raise ValueError(f"Unknown node type: {node_type}")
    
    return DragNode(
        id=node_id,
        node_type=node_type,
        category=template["category"],
        name=template["name"],
        description=template["description"],
        position=position,
        params=template["params"].copy(),
        color=template["color"],
        input_points=template["input_points"],
        output_points=template["output_points"],
        has_condition_outputs=template.get("has_condition_outputs", False)
    )