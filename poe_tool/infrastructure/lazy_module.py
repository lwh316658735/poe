"""将可选运行时依赖推迟到真实功能首次使用时加载。"""

from __future__ import annotations

from importlib import import_module
from types import ModuleType


class LazyModule:
    def __init__(self, module_name: str) -> None:
        self._module_name = module_name
        self._module: ModuleType | None = None

    def __getattr__(self, name: str):
        if self._module is None:
            self._module = import_module(self._module_name)
        return getattr(self._module, name)
