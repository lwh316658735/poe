"""领域解析组件共享宿主状态的轻量适配器。"""

from __future__ import annotations

from typing import Any


class ParserComponent:
    def __init__(self, parser: Any) -> None:
        object.__setattr__(self, "_parser", parser)

    def __getattr__(self, name: str):
        return getattr(self._parser, name)
