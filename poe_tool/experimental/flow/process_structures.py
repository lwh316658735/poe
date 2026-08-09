# -*- coding: utf-8 -*-
"""
流程数据结构模块
定义流程图相关的数据结构
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum
import json
import uuid


class NodeType(Enum):
    """节点类型枚举"""
    # 基础节点
    START = "start"
    END = "end" 
    PROCESS = "process"
    DECISION = "decision"
    DELAY = "delay"
    
    # 游戏操作节点
    CLICK = "click"
    KEYPRESS = "keypress"
    MOVE = "move"
    WAIT = "wait"
    CHECK_ITEM = "check_item"
    
    # 循环控制节点
    LOOP_START = "loop_start"
    LOOP_END = "loop_end"
    BREAK = "break"
    CONTINUE = "continue"


@dataclass
class ProcessNode:
    """流程节点数据结构"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: NodeType = NodeType.PROCESS
    name: str = ""
    x: float = 0.0
    y: float = 0.0
    parameters: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'id': self.id,
            'type': self.type.value,
            'name': self.name,
            'x': self.x,
            'y': self.y,
            'parameters': self.parameters
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ProcessNode':
        """从字典创建节点"""
        return cls(
            id=data.get('id', str(uuid.uuid4())),
            type=NodeType(data.get('type', 'process')),
            name=data.get('name', ''),
            x=data.get('x', 0.0),
            y=data.get('y', 0.0),
            parameters=data.get('parameters', {})
        )


@dataclass
class ProcessConnection:
    """流程连接数据结构"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    from_node_id: str = ""
    to_node_id: str = ""
    condition: Optional[str] = None  # 连接条件，用于决策节点
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'id': self.id,
            'from_node_id': self.from_node_id,
            'to_node_id': self.to_node_id,
            'condition': self.condition
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ProcessConnection':
        """从字典创建连接"""
        return cls(
            id=data.get('id', str(uuid.uuid4())),
            from_node_id=data.get('from_node_id', ''),
            to_node_id=data.get('to_node_id', ''),
            condition=data.get('condition')
        )


@dataclass
class ProcessFlow:
    """流程图数据结构"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    description: str = ""
    version: str = "1.0"
    created_time: str = ""
    modified_time: str = ""
    nodes: List[ProcessNode] = field(default_factory=list)
    connections: List[ProcessConnection] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def add_node(self, node: ProcessNode) -> None:
        """添加节点"""
        self.nodes.append(node)
    
    def remove_node(self, node_id: str) -> None:
        """移除节点"""
        self.nodes = [node for node in self.nodes if node.id != node_id]
        # 同时移除相关连接
        self.connections = [conn for conn in self.connections 
                          if conn.from_node_id != node_id and conn.to_node_id != node_id]
    
    def add_connection(self, connection: ProcessConnection) -> None:
        """添加连接"""
        self.connections.append(connection)
    
    def remove_connection(self, connection_id: str) -> None:
        """移除连接"""
        self.connections = [conn for conn in self.connections if conn.id != connection_id]
    
    def get_node_by_id(self, node_id: str) -> Optional[ProcessNode]:
        """根据ID获取节点"""
        for node in self.nodes:
            if node.id == node_id:
                return node
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'version': self.version,
            'created_time': self.created_time,
            'modified_time': self.modified_time,
            'nodes': [node.to_dict() for node in self.nodes],
            'connections': [conn.to_dict() for conn in self.connections],
            'metadata': self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ProcessFlow':
        """从字典创建流程"""
        flow = cls(
            id=data.get('id', str(uuid.uuid4())),
            name=data.get('name', ''),
            description=data.get('description', ''),
            version=data.get('version', '1.0'),
            created_time=data.get('created_time', ''),
            modified_time=data.get('modified_time', ''),
            metadata=data.get('metadata', {})
        )
        
        # 添加节点
        for node_data in data.get('nodes', []):
            flow.add_node(ProcessNode.from_dict(node_data))
        
        # 添加连接
        for conn_data in data.get('connections', []):
            flow.add_connection(ProcessConnection.from_dict(conn_data))
        
        return flow
    
    def save_to_file(self, filepath: str) -> None:
        """保存到文件"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
    
    @classmethod
    def load_from_file(cls, filepath: str) -> 'ProcessFlow':
        """从文件加载"""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return cls.from_dict(data)


# 节点参数模板
NODE_PARAMETER_TEMPLATES = {
    NodeType.CLICK: {
        'x': {'type': 'int', 'default': 0, 'description': 'X坐标'},
        'y': {'type': 'int', 'default': 0, 'description': 'Y坐标'},
        'button': {'type': 'choice', 'default': 'left', 'choices': ['left', 'right', 'middle'], 'description': '鼠标按键'},
        'clicks': {'type': 'int', 'default': 1, 'description': '点击次数'},
        'interval': {'type': 'float', 'default': 0.1, 'description': '点击间隔(秒)'}
    },
    NodeType.KEYPRESS: {
        'key': {'type': 'str', 'default': '', 'description': '按键'},
        'hold_time': {'type': 'float', 'default': 0.1, 'description': '按住时间(秒)'}
    },
    NodeType.MOVE: {
        'x': {'type': 'int', 'default': 0, 'description': '目标X坐标'},
        'y': {'type': 'int', 'default': 0, 'description': '目标Y坐标'},
        'duration': {'type': 'float', 'default': 0.2, 'description': '移动时间(秒)'}
    },
    NodeType.WAIT: {
        'duration': {'type': 'float', 'default': 1.0, 'description': '等待时间(秒)'}
    },
    NodeType.DELAY: {
        'duration': {'type': 'float', 'default': 0.1, 'description': '延迟时间(秒)'}
    },
    NodeType.CHECK_ITEM: {
        'item_name': {'type': 'str', 'default': '', 'description': '物品名称'},
        'check_type': {'type': 'choice', 'default': 'exists', 'choices': ['exists', 'not_exists'], 'description': '检查类型'},
        'timeout': {'type': 'float', 'default': 5.0, 'description': '超时时间(秒)'}
    },
    NodeType.LOOP_START: {
        'loop_count': {'type': 'int', 'default': 0, 'description': '循环次数(0表示无限循环)'}
    },
    NodeType.DECISION: {
        'condition_type': {'type': 'choice', 'default': 'item_check', 'choices': ['item_check', 'custom'], 'description': '条件类型'},
        'condition': {'type': 'str', 'default': '', 'description': '条件表达式'}
    }
}


def get_node_color(node_type: NodeType) -> str:
    """获取节点颜色"""
    color_map = {
        NodeType.START: "#90EE90",
        NodeType.END: "#FFB6C1", 
        NodeType.PROCESS: "#87CEEB",
        NodeType.DECISION: "#FFD700",
        NodeType.DELAY: "#DDA0DD",
        NodeType.CLICK: "#FFA07A",
        NodeType.KEYPRESS: "#98FB98",
        NodeType.MOVE: "#F0E68C",
        NodeType.WAIT: "#D3D3D3",
        NodeType.CHECK_ITEM: "#FFE4E1",
        NodeType.LOOP_START: "#FFEFD5",
        NodeType.LOOP_END: "#FFEFD5",
        NodeType.BREAK: "#F5DEB3",
        NodeType.CONTINUE: "#F5DEB3"
    }
    return color_map.get(node_type, "#CCCCCC")


def get_node_display_name(node_type: NodeType) -> str:
    """获取节点显示名称"""
    name_map = {
        NodeType.START: "开始",
        NodeType.END: "结束",
        NodeType.PROCESS: "流程",
        NodeType.DECISION: "决策",
        NodeType.DELAY: "延迟",
        NodeType.CLICK: "点击",
        NodeType.KEYPRESS: "按键",
        NodeType.MOVE: "移动",
        NodeType.WAIT: "等待",
        NodeType.CHECK_ITEM: "检查物品",
        NodeType.LOOP_START: "循环开始",
        NodeType.LOOP_END: "循环结束",
        NodeType.BREAK: "跳出循环",
        NodeType.CONTINUE: "继续循环"
    }
    return name_map.get(node_type, str(node_type.value))