# -*- coding: utf-8 -*-
"""TaskManager 提取服务。"""

from poe_tool.application.manager_service import ManagerBoundService
from poe_tool.domain.models import PoeCoordinate
from poe_tool.application.ports import ConfigError


class TaskConfigurationService(ManagerBoundService):
    def set_log_level(self, level):
        """设置日志级别"""
        self.log_level = level
        # 同时更新DataParser的日志设置
        self.data_parser.log_enabled = (level > 0)
        self.save_app_settings()  # 保存设置到配置文件
        if level > 0:  # 只有级别大于0时才输出设置确认信息
            self.log_info(f"日志级别已设置为: {level} ({'错误' if level == 1 else '警告' if level == 2 else '信息' if level == 3 else '详细'})")
        
    def save_app_settings(self):
        """保存应用设置。"""
        try:
            self.app_settings['log_level'] = self.log_level
            self.config_repository.save_settings(self.app_settings)
            return True
        except ConfigError as e:
            print(f"保存应用设置失败: {str(e)}")
            return False
    
    def load_app_settings(self):
        """加载应用设置；损坏文件不会被默认值覆盖。"""
        try:
            self.app_settings = self.config_repository.load_settings()
            self.log_level = int(self.app_settings.log_level)
            self.data_parser.log_enabled = self.log_level > 0
        except ConfigError as e:
            print(f"加载应用设置失败: {str(e)}")
    
    def load_item_coordinates(self):
        """加载物品坐标数据"""
        try:
            width, height = self.window_manager.get_poe_resolution()
            self.current_resolution = f"{width}x{height}" if width and height else "default"
            loaded = self.config_repository.load_coordinates(self.current_resolution)
            if loaded is None:
                self.item_coordinates = {}
                self.initialize_default_items_for_resolution()
            else:
                self.item_coordinates = loaded
            self.log_info(f"物品坐标已加载 ({self.current_resolution})")
        except ConfigError as e:
            self.log_error(f"加载物品坐标失败: {str(e)}")
            self.item_coordinates = {}
            self.initialize_default_items_for_resolution(save=False)
    
    def initialize_default_items_for_resolution(self, save=True):
        """为当前分辨率初始化默认物品列表"""
        item_names = [
            "通货框",
            "重铸石", 
            "点金石", 
            "混沌石",
            "改造石", 
            "富豪石",
            "制图钉",
            "蜕变石",        
            "剥离石", 
            "机会石", 
            "崇高石", 
            "祝福石", 
            "增幅石", 
            "神圣石", 
            "远古石" , 
            "瓦尔宝珠",
            "背包第一格"
        ]
        
        # 初始化内存中的坐标数据
        for item_name in item_names:
            self.item_coordinates[item_name] = PoeCoordinate(0, 0)
        
        if save:
            self.save_item_coordinates()
    
    def save_item_coordinates(self):
        """保存物品坐标数据"""
        try:
            if not hasattr(self, 'current_resolution') or not self.current_resolution:
                width, height = self.window_manager.get_poe_resolution()
                self.current_resolution = f"{width}x{height}" if width and height else "default"
            normalized = {
                name: coords if isinstance(coords, PoeCoordinate) else PoeCoordinate(*coords)
                for name, coords in self.item_coordinates.items()
            }
            self.item_coordinates = normalized
            self.config_repository.save_coordinates(self.current_resolution, normalized)
            self.log_info(f"物品坐标已保存 ({self.current_resolution})")
            return True
        except (ConfigError, TypeError, ValueError) as e:
            self.log_error(f"保存物品坐标失败: {str(e)}")
            return False
    
    # =========================== 定时任务管理 ===========================
    
    def validate_task_coordinates(self, execution_steps, task=None):
        """返回可能导致未知窗口输入或无效坐标的问题。"""
        available, status = self.window_manager.is_poe_window_available()
        if not available:
            return [f"POE窗口不可用({status}) - 请确保POE游戏已启动且窗口可见"]
        problems = []
        for step in execution_steps:
            step_type = step.type if hasattr(step, "type") else step.get("type", "")
            params = step.params if hasattr(step, "params") else step.get("params", {})
            problem = self._validate_step(step_type, params, task)
            if problem:
                problems.append(problem)
        return problems

    def _validate_step(self, step_type, params, task):
        if step_type == "mouse_move":
            return self._validate_mouse_move(params)
        if step_type == "backpack_position":
            return self._validate_backpack(task)
        if step_type == "move_cell":
            if params.get("rows") is None or params.get("cols") is None:
                return "移动单元格步骤：缺少行数或列数参数"
        return None

    def _validate_mouse_move(self, params):
        if params.get("type") == "coordinate":
            return self._validate_coordinate(
                params.get("x", 0),
                params.get("y", 0),
                "鼠标移动步骤",
            )
        if params.get("type") != "item":
            return None
        item_name = params.get("item_name")
        if not item_name:
            return None
        coordinate = self.item_coordinates.get(item_name)
        if coordinate is None:
            return f"物品移动步骤：物品'{item_name}'未配置坐标"
        return self._validate_coordinate(
            coordinate.x,
            coordinate.y,
            f"物品移动步骤：物品'{item_name}'",
        )

    def _validate_coordinate(self, poe_x, poe_y, label):
        if poe_x == 0 and poe_y == 0:
            return f"{label}POE坐标为(0,0) - 请重新设置坐标"
        screen_x, screen_y = self.window_manager.poe_to_screen_coordinates(poe_x, poe_y)
        if screen_x == 0 and screen_y == 0:
            return f"{label}坐标({poe_x}, {poe_y})转换后为(0,0)"
        return None

    @staticmethod
    def _validate_backpack(task):
        if task is None:
            return "背包位置步骤：无法获取任务信息"
        config = getattr(task, "inventory_config", None)
        if config is None:
            return "背包位置步骤：任务未配置背包设置"
        if config.first_slot_x == -1 or config.first_slot_y == -1:
            return "背包位置步骤：背包第一格坐标未设置"
        return None
