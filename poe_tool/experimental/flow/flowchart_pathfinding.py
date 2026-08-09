# -*- coding: utf-8 -*-
"""
流程图路径寻找模块
使用改进的A*算法实现智能避障路径规划
"""

import heapq
from typing import List, Tuple, Dict, Set, Optional
from dataclasses import dataclass
import math


@dataclass
class Point:
    """点坐标"""
    x: float
    y: float
    
    def __hash__(self):
        return hash((self.x, self.y))
    
    def __eq__(self, other):
        return self.x == other.x and self.y == other.y


@dataclass
class PathNode:
    """A*算法中的路径节点"""
    point: Point
    g_cost: float  # 从起点到当前点的实际成本
    h_cost: float  # 从当前点到终点的估计成本
    f_cost: float  # 总成本 f = g + h
    parent: Optional['PathNode'] = None
    direction: Optional[str] = None  # 进入该点的方向
    
    def __lt__(self, other):
        return self.f_cost < other.f_cost


class FlowchartPathfinder:
    """流程图路径寻找器"""
    
    def __init__(self, grid_size: int = 10):
        self.grid_size = grid_size  # 网格大小，用于路径规划
        self.turn_penalty = 50      # 转弯惩罚，减少不必要的转折
        self.straight_bonus = -5    # 直线奖励，鼓励直线连接
        
    def find_path(self, start: Point, end: Point, obstacles: List[Dict]) -> List[Point]:
        """
        使用A*算法寻找从起点到终点的最优路径
        
        Args:
            start: 起点坐标
            end: 终点坐标
            obstacles: 障碍物列表，每个障碍物是包含left,right,top,bottom的字典
            
        Returns:
            路径点列表
        """
        # 扩展障碍物边界，增加安全距离
        expanded_obstacles = self._expand_obstacles(obstacles)
        
        # 生成关键点（障碍物角点 + 起点终点）
        key_points = self._generate_key_points(start, end, expanded_obstacles)
        
        # 构建可见性图
        visibility_graph = self._build_visibility_graph(key_points, expanded_obstacles)
        
        # 使用A*在可见性图上搜索路径
        raw_path = self._astar_on_graph(start, end, visibility_graph)
        
        # 优化路径，使其符合流程图规范
        optimized_path = self._optimize_flowchart_path(raw_path, obstacles)
        
        return optimized_path
    
    def _expand_obstacles(self, obstacles: List[Dict], margin: float = 20) -> List[Dict]:
        """扩展障碍物边界"""
        expanded = []
        for obs in obstacles:
            expanded.append({
                'left': obs['left'] - margin,
                'right': obs['right'] + margin,
                'top': obs['top'] - margin,
                'bottom': obs['bottom'] + margin,
                'is_start': obs.get('is_start', False),
                'is_end': obs.get('is_end', False)
            })
        return expanded
    
    def _generate_key_points(self, start: Point, end: Point, obstacles: List[Dict]) -> List[Point]:
        """生成关键点（路径可能经过的点）"""
        points = [start, end]
        
        # 添加障碍物的四个角点及其延伸点
        for obs in obstacles:
            # 四个角点
            corners = [
                Point(obs['left'], obs['top']),
                Point(obs['right'], obs['top']),
                Point(obs['left'], obs['bottom']),
                Point(obs['right'], obs['bottom'])
            ]
            
            # 为每个角点添加8个方向的延伸点
            for corner in corners:
                for dx, dy in [(0, -30), (30, -30), (30, 0), (30, 30), 
                               (0, 30), (-30, 30), (-30, 0), (-30, -30)]:
                    ext_point = Point(corner.x + dx, corner.y + dy)
                    if not self._point_in_obstacles(ext_point, obstacles):
                        points.append(ext_point)
            
            points.extend(corners)
        
        # 添加一些辅助点，用于生成更直的路径
        # 垂直和水平对齐的点
        for obs in obstacles:
            if not obs.get('is_start') and not obs.get('is_end'):
                # 左右两侧的垂直通道
                points.append(Point(obs['left'] - 50, start.y))
                points.append(Point(obs['right'] + 50, start.y))
                points.append(Point(obs['left'] - 50, end.y))
                points.append(Point(obs['right'] + 50, end.y))
                
                # 上下两侧的水平通道
                points.append(Point(start.x, obs['top'] - 50))
                points.append(Point(start.x, obs['bottom'] + 50))
                points.append(Point(end.x, obs['top'] - 50))
                points.append(Point(end.x, obs['bottom'] + 50))
        
        # 去重
        return list(set(points))
    
    def _build_visibility_graph(self, points: List[Point], obstacles: List[Dict]) -> Dict[Point, List[Tuple[Point, float]]]:
        """构建可见性图"""
        graph = {point: [] for point in points}
        
        # 检查每对点之间是否可见
        for i, p1 in enumerate(points):
            for j, p2 in enumerate(points):
                if i >= j:
                    continue
                    
                if self._is_visible(p1, p2, obstacles):
                    # 计算边的权重
                    distance = self._calculate_distance(p1, p2)
                    
                    # 对垂直和水平连线给予奖励
                    if abs(p1.x - p2.x) < 1 or abs(p1.y - p2.y) < 1:
                        distance *= 0.8  # 20%的奖励
                    
                    graph[p1].append((p2, distance))
                    graph[p2].append((p1, distance))
        
        return graph
    
    def _is_visible(self, p1: Point, p2: Point, obstacles: List[Dict]) -> bool:
        """检查两点之间是否可见（不穿过障碍物）"""
        # 检查线段是否与任何障碍物相交
        for obs in obstacles:
            if self._line_intersects_rect(p1.x, p1.y, p2.x, p2.y, obs):
                return False
        return True
    
    def _line_intersects_rect(self, x1: float, y1: float, x2: float, y2: float, rect: Dict) -> bool:
        """检查线段是否与矩形相交"""
        # 快速边界检查
        if max(x1, x2) < rect['left'] or min(x1, x2) > rect['right']:
            return False
        if max(y1, y2) < rect['top'] or min(y1, y2) > rect['bottom']:
            return False
        
        # 详细相交检查
        # 检查线段是否完全在矩形内部
        if (rect['left'] <= x1 <= rect['right'] and rect['top'] <= y1 <= rect['bottom'] and
            rect['left'] <= x2 <= rect['right'] and rect['top'] <= y2 <= rect['bottom']):
            return True
        
        # 检查线段与矩形四条边的相交
        # 使用参数方程检查相交
        dx = x2 - x1
        dy = y2 - y1
        
        # 与左边相交
        if dx != 0:
            t = (rect['left'] - x1) / dx
            if 0 <= t <= 1:
                y = y1 + t * dy
                if rect['top'] <= y <= rect['bottom']:
                    return True
        
        # 与右边相交
        if dx != 0:
            t = (rect['right'] - x1) / dx
            if 0 <= t <= 1:
                y = y1 + t * dy
                if rect['top'] <= y <= rect['bottom']:
                    return True
        
        # 与上边相交
        if dy != 0:
            t = (rect['top'] - y1) / dy
            if 0 <= t <= 1:
                x = x1 + t * dx
                if rect['left'] <= x <= rect['right']:
                    return True
        
        # 与下边相交
        if dy != 0:
            t = (rect['bottom'] - y1) / dy
            if 0 <= t <= 1:
                x = x1 + t * dx
                if rect['left'] <= x <= rect['right']:
                    return True
        
        return False
    
    def _point_in_obstacles(self, point: Point, obstacles: List[Dict]) -> bool:
        """检查点是否在障碍物内"""
        for obs in obstacles:
            if (obs['left'] <= point.x <= obs['right'] and 
                obs['top'] <= point.y <= obs['bottom']):
                return True
        return False
    
    def _calculate_distance(self, p1: Point, p2: Point) -> float:
        """计算两点之间的距离"""
        return math.sqrt((p2.x - p1.x) ** 2 + (p2.y - p1.y) ** 2)
    
    def _astar_on_graph(self, start: Point, end: Point, graph: Dict[Point, List[Tuple[Point, float]]]) -> List[Point]:
        """在可见性图上运行A*算法"""
        # 开放列表（待探索的节点）
        open_list = []
        # 已探索的节点
        closed_set = set()
        # 节点映射
        node_map = {}
        
        # 创建起始节点
        start_node = PathNode(start, 0, self._calculate_distance(start, end), self._calculate_distance(start, end))
        node_map[start] = start_node
        heapq.heappush(open_list, start_node)
        
        while open_list:
            current = heapq.heappop(open_list)
            
            if current.point == end:
                # 找到路径，回溯构建路径
                path = []
                while current:
                    path.append(current.point)
                    current = current.parent
                return list(reversed(path))
            
            closed_set.add(current.point)
            
            # 探索邻居
            for neighbor_point, edge_cost in graph.get(current.point, []):
                if neighbor_point in closed_set:
                    continue
                
                g_cost = current.g_cost + edge_cost
                
                # 添加转弯惩罚
                if current.parent:
                    prev_dir = self._get_direction(current.parent.point, current.point)
                    new_dir = self._get_direction(current.point, neighbor_point)
                    if prev_dir != new_dir:
                        g_cost += self.turn_penalty
                    else:
                        g_cost += self.straight_bonus
                
                h_cost = self._calculate_distance(neighbor_point, end)
                f_cost = g_cost + h_cost
                
                if neighbor_point in node_map:
                    neighbor_node = node_map[neighbor_point]
                    if g_cost < neighbor_node.g_cost:
                        neighbor_node.g_cost = g_cost
                        neighbor_node.f_cost = f_cost
                        neighbor_node.parent = current
                else:
                    neighbor_node = PathNode(neighbor_point, g_cost, h_cost, f_cost, current)
                    node_map[neighbor_point] = neighbor_node
                    heapq.heappush(open_list, neighbor_node)
        
        # 没找到路径，返回直线
        return [start, end]
    
    def _get_direction(self, p1: Point, p2: Point) -> str:
        """获取从p1到p2的方向"""
        dx = p2.x - p1.x
        dy = p2.y - p1.y
        
        if abs(dx) < 1:  # 垂直
            return "vertical"
        elif abs(dy) < 1:  # 水平
            return "horizontal"
        else:
            return "diagonal"
    
    def _optimize_flowchart_path(self, path: List[Point], obstacles: List[Dict]) -> List[Point]:
        """优化路径使其符合流程图规范"""
        if len(path) <= 2:
            return self._create_flowchart_segments(path[0], path[-1])
        
        # 简化路径，移除不必要的中间点
        simplified = self._simplify_path(path, obstacles)
        
        # 将路径转换为流程图风格（垂直和水平线段）
        flowchart_path = []
        
        for i in range(len(simplified) - 1):
            p1 = simplified[i]
            p2 = simplified[i + 1]
            
            # 生成垂直/水平线段
            segments = self._create_flowchart_segments(p1, p2)
            
            # 避免重复点
            if flowchart_path and segments[0] == flowchart_path[-1]:
                flowchart_path.extend(segments[1:])
            else:
                flowchart_path.extend(segments)
        
        # 最终优化：合并共线点
        return self._merge_collinear_points(flowchart_path)
    
    def _simplify_path(self, path: List[Point], obstacles: List[Dict]) -> List[Point]:
        """简化路径，移除不必要的中间点"""
        if len(path) <= 2:
            return path
        
        simplified = [path[0]]
        i = 0
        
        while i < len(path) - 1:
            j = len(path) - 1
            
            # 尝试找到最远的可直达点
            while j > i + 1:
                if self._is_visible(path[i], path[j], obstacles):
                    break
                j -= 1
            
            simplified.append(path[j])
            i = j
        
        return simplified
    
    def _create_flowchart_segments(self, p1: Point, p2: Point) -> List[Point]:
        """创建流程图风格的线段（垂直+水平）"""
        # 优先选择先垂直后水平的路径（标准流程图风格）
        if abs(p2.y - p1.y) > abs(p2.x - p1.x):
            # 垂直距离更大，先垂直移动
            mid_y = p1.y + (p2.y - p1.y) * 0.7  # 70%的垂直距离
            return [p1, Point(p1.x, mid_y), Point(p2.x, mid_y), p2]
        else:
            # 水平距离更大，先水平移动
            mid_x = p1.x + (p2.x - p1.x) * 0.7  # 70%的水平距离
            return [p1, Point(mid_x, p1.y), Point(mid_x, p2.y), p2]
    
    def _merge_collinear_points(self, path: List[Point]) -> List[Point]:
        """合并共线的点"""
        if len(path) <= 2:
            return path
        
        merged = [path[0]]
        
        for i in range(1, len(path) - 1):
            prev = merged[-1]
            curr = path[i]
            next = path[i + 1]
            
            # 检查三点是否共线
            if self._are_collinear(prev, curr, next):
                continue  # 跳过中间点
            else:
                merged.append(curr)
        
        merged.append(path[-1])
        return merged
    
    def _are_collinear(self, p1: Point, p2: Point, p3: Point) -> bool:
        """检查三点是否共线"""
        # 使用叉积判断共线
        cross_product = (p2.x - p1.x) * (p3.y - p1.y) - (p2.y - p1.y) * (p3.x - p1.x)
        return abs(cross_product) < 1e-6


def create_beautified_path(start_x: float, start_y: float, end_x: float, end_y: float, 
                          obstacles: List[Dict], connection_type: str = "normal") -> List[Tuple[float, float]]:
    """
    创建美化的连接路径
    
    Args:
        start_x, start_y: 起点坐标
        end_x, end_y: 终点坐标
        obstacles: 障碍物列表
        connection_type: 连接类型 ("normal", "conditional_true", "conditional_false")
        
    Returns:
        路径点列表（元组格式）
    """
    pathfinder = FlowchartPathfinder()
    
    # 根据连接类型调整起点位置
    if connection_type == "conditional_true":
        start_x -= 15  # True分支从左侧出发
    elif connection_type == "conditional_false":
        start_x += 15  # False分支从右侧出发
    
    # 查找路径
    path_points = pathfinder.find_path(
        Point(start_x, start_y),
        Point(end_x, end_y),
        obstacles
    )
    
    # 转换为元组格式
    return [(p.x, p.y) for p in path_points]