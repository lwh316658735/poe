"""真实鼠标键盘与剪贴板适配器。"""

from __future__ import annotations

from importlib import import_module


class PyAutoGuiBackend:
    def __init__(self) -> None:
        self._pyautogui = import_module("pyautogui")
        self._pyautogui.FAILSAFE = True
        self._pyautogui.PAUSE = 0
        self._pressed_keys: set[str] = set()
        self._pressed_buttons: set[str] = set()

    def move_to(self, x: int, y: int) -> None:
        self._pyautogui.moveTo(x, y)

    def click(self, button: str = "left") -> None:
        self._pyautogui.click(button=button)

    def press(self, key: str) -> None:
        self._pyautogui.press(key)

    def key_down(self, key: str) -> None:
        normalized = key.lower()
        self._pyautogui.keyDown(normalized)
        self._pressed_keys.add(normalized)

    def key_up(self, key: str) -> None:
        normalized = key.lower()
        self._pyautogui.keyUp(normalized)
        self._pressed_keys.discard(normalized)

    def mouse_down(self, button: str = "left") -> None:
        self._pyautogui.mouseDown(button=button)
        self._pressed_buttons.add(button)

    def mouse_up(self, button: str = "left") -> None:
        self._pyautogui.mouseUp(button=button)
        self._pressed_buttons.discard(button)

    def hotkey(self, *keys: str) -> None:
        self._pyautogui.hotkey(*keys)

    def position(self) -> tuple[int, int]:
        point = self._pyautogui.position()
        return int(point.x), int(point.y)

    def release_all(self) -> None:
        for key in list(self._pressed_keys):
            try:
                self._pyautogui.keyUp(key)
            finally:
                self._pressed_keys.discard(key)
        for button in list(self._pressed_buttons):
            try:
                self._pyautogui.mouseUp(button=button)
            finally:
                self._pressed_buttons.discard(button)


class PyperclipBackend:
    def __init__(self) -> None:
        self._pyperclip = import_module("pyperclip")

    def copy(self, value: str) -> None:
        self._pyperclip.copy(value)

    def paste(self) -> str:
        return self._pyperclip.paste()
