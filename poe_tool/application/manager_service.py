"""TaskManager 组合服务的受控状态代理。"""

from __future__ import annotations

from typing import Any


class ManagerBoundService:
    """将服务状态写回门面，迁移期间保持既有公开字段兼容。"""

    def __init__(self, manager: Any) -> None:
        object.__setattr__(self, "_manager", manager)

    def __getattr__(self, name: str):
        return getattr(self._manager, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self._manager, name, value)
