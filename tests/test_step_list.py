import unittest

from poe_tool.domain.step_list import StepListModel
from poe_tool.ui.basic_step_dialogs import BasicStepDialogsMixin


def step(step_type: str, number: int = 0, enabled: bool = True) -> dict:
    return {
        "step": number,
        "type": step_type,
        "params": {},
        "description": step_type,
        "enabled": enabled,
    }


class StepListModelTests(unittest.TestCase):
    def test_nested_loop_matching_and_levels(self) -> None:
        model = StepListModel([
            step("loop_start"),
            step("delay"),
            step("loop_start"),
            step("click"),
            step("loop_end"),
            step("loop_end"),
        ])

        self.assertEqual(model.find_loop_end(0), 5)
        self.assertEqual(model.find_loop_end(2), 4)
        self.assertEqual(model.find_loop_start(5), 0)
        self.assertEqual(model.loop_levels(), {0: 0, 1: 1, 2: 1, 3: 2, 4: 1, 5: 0})

    def test_mixed_blocks_match_and_share_nested_levels(self) -> None:
        model = StepListModel([
            step("loop_start"),
            step("item_detection"),
            step("click"),
            step("item_detection_end"),
            step("loop_end"),
        ])

        self.assertEqual(model.find_matching_end(0), 4)
        self.assertEqual(model.find_matching_end(1), 3)
        self.assertEqual(model.find_matching_start(3), 1)
        self.assertEqual(model.block_levels(), {0: 0, 1: 1, 2: 2, 3: 1, 4: 0})

    def test_collapsed_detection_hides_children_and_end(self) -> None:
        model = StepListModel([
            step("item_detection"),
            step("click"),
            step("item_detection_end"),
        ], {0: True})

        self.assertEqual(model.visible_steps(), {0: True, 1: False, 2: False})

    def test_collapsed_loop_hides_body_and_loop_end(self) -> None:
        model = StepListModel([step("loop_start"), step("delay"), step("loop_end")])
        model.collapsed_states[0] = True

        self.assertEqual(model.visible_steps(), {0: True, 1: False, 2: False})

    def test_insert_renumbers_and_moves_collapse_state(self) -> None:
        model = StepListModel([step("loop_start"), step("loop_end")], {0: True})

        model.insert(0, [step("delay")])

        self.assertEqual([item["step"] for item in model.steps], [1, 2, 3])
        self.assertEqual(model.collapsed_states, {1: True})

    def test_deleting_loop_boundary_deletes_pair(self) -> None:
        model = StepListModel([step("loop_start"), step("click"), step("loop_end")])

        removed = model.delete(2)

        self.assertEqual([item["type"] for item in removed], ["loop_start", "loop_end"])
        self.assertEqual([item["type"] for item in model.steps], ["click"])
        self.assertEqual(model.steps[0]["step"], 1)

    def test_toggle_loop_enabled_updates_both_boundaries(self) -> None:
        model = StepListModel([step("loop_start"), step("click"), step("loop_end")])

        enabled, indexes = model.toggle_enabled(0)

        self.assertFalse(enabled)
        self.assertEqual(indexes, [0, 2])
        self.assertFalse(model.steps[0]["enabled"])
        self.assertFalse(model.steps[2]["enabled"])

    def test_detection_block_toggle_preserves_child_state(self) -> None:
        model = StepListModel([
            step("item_detection"),
            step("click", enabled=False),
            step("item_detection_end"),
        ])

        enabled, indexes = model.toggle_enabled(0)

        self.assertFalse(enabled)
        self.assertEqual(indexes, [0, 2])
        self.assertFalse(model.steps[1]["enabled"])

    def test_detection_block_delete_removes_children(self) -> None:
        model = StepListModel([
            step("before"),
            step("item_detection"),
            step("click"),
            step("item_detection_end"),
            step("after"),
        ])

        removed = model.delete(3)

        self.assertEqual(
            [item["type"] for item in removed],
            ["item_detection", "click", "item_detection_end"],
        )
        self.assertEqual([item["type"] for item in model.steps], ["before", "after"])

    def test_detection_block_copy_and_move_are_atomic(self) -> None:
        model = StepListModel([
            step("before"),
            step("item_detection"),
            step("click"),
            step("item_detection_end"),
            step("after"),
        ], {1: True})

        copied = model.copy_group(1)
        moved_to = model.move_group(1, 4)

        self.assertEqual(
            [item["type"] for item in copied],
            ["item_detection", "click", "item_detection_end"],
        )
        self.assertEqual(
            [item["type"] for item in model.steps],
            ["before", "after", "item_detection", "click", "item_detection_end"],
        )
        self.assertEqual(moved_to, 2)
        self.assertEqual(model.collapsed_states, {2: True})

    def test_copy_and_paste_are_independent_and_renumbered(self) -> None:
        original = step("click", 1)
        original["params"] = {"button": "left"}
        model = StepListModel([original])

        copied = model.copy(0)
        self.assertIsNotNone(copied)
        copied["params"]["button"] = "right"
        model.paste(1, copied)

        self.assertEqual(model.steps[0]["params"]["button"], "left")
        self.assertEqual(model.steps[1]["params"]["button"], "right")
        self.assertEqual([item["step"] for item in model.steps], [1, 2])


class FakeTree:
    def __init__(self):
        self.items = {"first": 1, "second": 2}
        self.selected = ("first", "second")
        self.focused = "first"

    def selection(self):
        return self.selected

    def focus(self, item=None):
        if item is not None:
            self.focused = item
        return self.focused

    def item(self, item):
        return {"values": ("", self.items[item])}

    def get_children(self):
        return tuple(self.items)

    def selection_set(self, *items):
        self.selected = items

    def see(self, item):
        self.seen = item


class EditorHarness(BasicStepDialogsMixin):
    def __init__(self):
        self.execution_steps = [step("delay", 1), step("click", 2)]
        self.exec_tree = FakeTree()
        self.inserted_at = None

    @staticmethod
    def get_step_info(value):
        return value

    def insert_step_at_position(self, position, function_type):
        self.inserted_at = position
        self.execution_steps.insert(position, step(function_type))
        for index, value in enumerate(self.execution_steps, 1):
            value["step"] = index
        self.exec_tree.items = {"first": 1, "new": 2, "second": 3}
        return True


class StepInsertionFocusTests(unittest.TestCase):
    def test_add_function_inserts_after_focus_and_restores_selection(self):
        editor = EditorHarness()

        editor.add_function("keyboard")

        self.assertEqual(editor.inserted_at, 1)
        self.assertEqual(editor.exec_tree.selected, ("first", "second"))
        self.assertEqual(editor.exec_tree.focused, "first")


if __name__ == "__main__":
    unittest.main()
