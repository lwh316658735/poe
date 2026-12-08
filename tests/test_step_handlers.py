from __future__ import annotations

import unittest
from types import SimpleNamespace

from poe_tool.application.execution_control import StepOutcome
from poe_tool.application.step_handler_registry import StepHandlerRegistry
from poe_tool.domain.item_parser import DataParser
from poe_tool.domain.models import DEFAULT_STEP_TYPES, InventoryConfig, PoeCoordinate


class FakeInput:
    def __init__(self):
        self.actions = []

    def __getattr__(self, name):
        def record(*args, **kwargs):
            self.actions.append((name, args, kwargs))
        return record


class FakeClipboard:
    def __init__(self, value="item"):
        self.value = value

    def copy(self, value):
        self.value = value

    def paste(self):
        return self.value or "item"


class FakeWindow:
    @staticmethod
    def poe_to_screen_coordinates(x, y):
        return x + 100, y + 100


class FakeParser:
    def __init__(self, matched=False):
        self.matched = matched

    def parse_item_data(self, value, criteria=None):
        del value, criteria
        return {"comparison_result": {"overall_match": self.matched}}


class FakeManager:
    def __init__(self):
        self.input_backend = FakeInput()
        self.clipboard_backend = FakeClipboard()
        self.window_manager = FakeWindow()
        self.data_parser = FakeParser()
        self.item_coordinates = {"通货": PoeCoordinate(10, 20)}
        self.default_inventory_config = InventoryConfig()
        self._current_task = SimpleNamespace(
            inventory_config=InventoryConfig(
                cell_size=10,
                width=3,
                height=2,
                first_slot_x=50,
                first_slot_y=60,
            )
        )
        self.current_cell_row = 0
        self.current_cell_col = 0
        self.pressed_keys = set()
        self.logs = []

    def __getattr__(self, name):
        if name.startswith("log_"):
            return self.logs.append
        raise AttributeError(name)

    @staticmethod
    def check_poe_window_before_execution(check_mouse_position=True):
        del check_mouse_position
        return True

    @staticmethod
    def normalize_key_name(key):
        return key.lower()

    @staticmethod
    def wait_interruptibly(seconds):
        del seconds

    @staticmethod
    def check_item_quantity_with_subitems(item_name):
        return item_name, 20

    @staticmethod
    def execute_reference_task(params):
        return params.get("stop", False)


class StepHandlerTests(unittest.TestCase):
    def setUp(self):
        self.manager = FakeManager()
        self.registry = StepHandlerRegistry(self.manager)

    def execute(self, step_type, params=None, in_loop=False):
        return self.registry.execute(step_type, params or {}, in_loop)

    def test_every_declared_step_type_has_an_execution_path(self):
        registered = set(self.registry._handlers)
        registered.update({
            "loop_start",
            "loop_end",
            "item_detection_end",
            "reference_task",
        })

        self.assertEqual(registered, set(DEFAULT_STEP_TYPES))

    def test_basic_step_types(self):
        cases = (
            ("mouse_move", {"type": "coordinate", "x": 1, "y": 2}),
            ("delay", {"delay_ms": 1}),
            ("click", {"click_type": "左键点击"}),
            ("keyboard", {"action": "press", "key": "a"}),
            ("place_item", {}),
        )
        for step_type, params in cases:
            with self.subTest(step_type=step_type):
                self.assertIs(self.execute(step_type, params), StepOutcome.CONTINUE)

    def test_inventory_step_types(self):
        self.assertIs(
            self.execute("backpack_position", {"position": 1}),
            StepOutcome.CONTINUE,
        )
        self.assertIs(
            self.execute("move_cell", {"rows": 1, "cols": 0}),
            StepOutcome.CONTINUE,
        )
        self.assertIs(
            self.execute("move_to_bag_index"),
            StepOutcome.CONTINUE,
        )

    def test_detection_uses_block_skip_outcome(self):
        self.manager.clipboard_backend.paste = lambda: ""
        self.assertIs(
            self.execute("item_detection", in_loop=True),
            StepOutcome.SKIP_BLOCK,
        )
        self.assertIs(
            self.execute("item_detection", in_loop=False),
            StepOutcome.SKIP_BLOCK,
        )

    def test_detection_exception_releases_modifiers_and_skips_block(self):
        def fail_press(_key):
            raise RuntimeError("copy failed")

        self.manager.input_backend.press = fail_press

        outcome = self.execute("item_detection")

        self.assertIs(outcome, StepOutcome.SKIP_BLOCK)
        action_names = [name for name, _args, _kwargs in self.manager.input_backend.actions]
        self.assertEqual(action_names[-2:], ["key_up", "key_up"])
        self.assertTrue(any("跳过内部步骤" in message for message in self.manager.logs))

    def test_reforge_match_breaks_loop_or_stops_task(self):
        self.manager.data_parser.matched = True
        params = {"include_affixes": [], "stop_on_match": True}
        self.assertIs(
            self.execute("reforge_item", params, in_loop=True),
            StepOutcome.BREAK_LOOP,
        )
        self.assertIs(
            self.execute("reforge_item", params, in_loop=False),
            StepOutcome.STOP_TASK,
        )

    def test_reforge_stops_loop_at_the_threads_threshold(self):
        self.manager.data_parser = DataParser(log_enabled=False)
        params = {
            "include_affixes": {
                "condition_groups": [{"and_affixes": ["更多丝线 >= 30"]}],
            },
            "stop_on_match": True,
        }
        cases = (
            (29, StepOutcome.CONTINUE),
            (30, StepOutcome.BREAK_LOOP),
            (31, StepOutcome.BREAK_LOOP),
        )
        for value, outcome in cases:
            with self.subTest(value=value):
                clipboard = f"物品类别: 异界地图\n--------\n更多丝线: +{value}%"
                self.manager.clipboard_backend.paste = lambda text=clipboard: text
                self.assertIs(self.execute("reforge_item", params, in_loop=True), outcome)

    def test_reference_and_unknown_steps_stop_safely(self):
        self.assertIs(
            self.execute("reference_task", {"stop": True}),
            StepOutcome.STOP_TASK,
        )
        self.assertIs(self.execute("unknown"), StepOutcome.STOP_TASK)


if __name__ == "__main__":
    unittest.main()
