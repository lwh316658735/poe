import unittest
from types import SimpleNamespace

from poe_tool.domain.step_list import StepListModel
from poe_tool.ui.basic_step_dialogs import BasicStepDialogsMixin
from poe_tool.ui.step_clipboard_actions import StepClipboardActionsMixin
from poe_tool.ui.step_context_actions import StepContextActionsMixin
from poe_tool.ui.step_list_interactions import (
    CONTROL_MASK,
    SHIFT_MASK,
    StepListInteractionsMixin,
)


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

    def test_copying_end_boundary_expands_complete_nested_block(self) -> None:
        model = StepListModel([
            step("before"),
            step("loop_start"),
            step("delay"),
            step("item_detection"),
            step("click"),
            step("item_detection_end"),
            step("loop_end"),
            step("after"),
        ])

        copied_loop = model.copy_selection([6])
        copied_detection = model.copy_selection([5])

        self.assertEqual(
            [item["type"] for item in copied_loop],
            [
                "loop_start",
                "delay",
                "item_detection",
                "click",
                "item_detection_end",
                "loop_end",
            ],
        )
        self.assertEqual(
            [item["type"] for item in copied_detection],
            ["item_detection", "click", "item_detection_end"],
        )

    def test_copy_selection_is_ordered_deduplicated_and_independent(self) -> None:
        first = step("first")
        first["params"] = {"value": 1}
        model = StepListModel([first, step("second"), step("third")])

        copied = model.copy_selection([2, 0, 2])
        copied[0]["params"]["value"] = 9

        self.assertEqual([item["type"] for item in copied], ["first", "third"])
        self.assertEqual(model.steps[0]["params"]["value"], 1)

    def test_repeated_multi_paste_creates_independent_groups(self) -> None:
        first = step("first")
        first["params"] = {"value": 1}
        model = StepListModel([first, step("second")])
        clipboard = model.copy_selection([0, 1])

        model.paste_group(2, clipboard)
        model.steps[2]["params"]["value"] = 9
        model.paste_group(4, clipboard)

        self.assertEqual(model.steps[0]["params"]["value"], 1)
        self.assertEqual(model.steps[2]["params"]["value"], 9)
        self.assertEqual(model.steps[4]["params"]["value"], 1)

    def test_move_discontiguous_selection_preserves_relative_order(self) -> None:
        model = StepListModel([
            step("a"), step("b"), step("c"), step("d"), step("e")
        ])

        moved_indexes = model.move_selection([1, 3], 5)

        self.assertEqual(moved_indexes, [3, 4])
        self.assertEqual(
            [item["type"] for item in model.steps],
            ["a", "c", "e", "b", "d"],
        )

    def test_move_discontiguous_selection_to_start(self) -> None:
        model = StepListModel([
            step("a"), step("b"), step("c"), step("d"), step("e")
        ])

        moved_indexes = model.move_selection([1, 3], 0)

        self.assertEqual(moved_indexes, [0, 1])
        self.assertEqual(
            [item["type"] for item in model.steps],
            ["b", "d", "a", "c", "e"],
        )

    def test_move_inside_selected_range_is_noop(self) -> None:
        model = StepListModel([
            step("a"), step("b"), step("c"), step("d")
        ])

        moved_indexes = model.move_selection([1, 2], 2)

        self.assertEqual(moved_indexes, [])
        self.assertEqual(
            [item["type"] for item in model.steps],
            ["a", "b", "c", "d"],
        )

    def test_move_loop_end_moves_complete_block_and_collapse_state(self) -> None:
        model = StepListModel([
            step("loop_start"),
            step("click"),
            step("loop_end"),
            step("after"),
        ], {0: True})

        moved_indexes = model.move_selection([2], 4)

        self.assertEqual(moved_indexes, [1, 2, 3])
        self.assertEqual(
            [item["type"] for item in model.steps],
            ["after", "loop_start", "click", "loop_end"],
        )
        self.assertEqual(model.collapsed_states, {1: True})

    def test_delete_selection_keeps_existing_boundary_semantics(self) -> None:
        model = StepListModel([
            step("loop_start"),
            step("click"),
            step("loop_end"),
            step("after"),
        ])

        removed = model.delete_selection([0, 3])

        self.assertEqual(
            [item["type"] for item in removed],
            ["loop_start", "loop_end", "after"],
        )
        self.assertEqual([item["type"] for item in model.steps], ["click"])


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


class FakeInteractiveTree:
    def __init__(self, count):
        self.configure_items(count)
        self.selected = ()
        self.focused = ""
        self.cursor = ""

    def configure_items(self, count):
        self.items = {f"item{index}": index + 1 for index in range(count)}

    def selection(self):
        return self.selected

    def selection_set(self, *items):
        self.selected = tuple(items)

    def selection_remove(self, item):
        self.selected = tuple(value for value in self.selected if value != item)

    def focus(self, item=None):
        if item is not None:
            self.focused = item
        return self.focused

    def focus_set(self):
        return None

    def item(self, item):
        return {"values": ("", self.items[item], "")}

    def get_children(self):
        return tuple(self.items)

    def identify_row(self, y):
        index = y // 20
        item = f"item{index}"
        return item if item in self.items else ""

    def bbox(self, item):
        index = int(item.removeprefix("item"))
        return 0, index * 20, 300, 20

    def winfo_height(self):
        return max(20, len(self.items) * 20)

    def configure(self, **options):
        self.cursor = options.get("cursor", self.cursor)

    def see(self, item):
        self.seen = item


class FakeMenu:
    def __init__(self):
        self.labels = []

    def add_command(self, **options):
        self.labels.append(options.get("label", ""))

    def add_separator(self):
        return None

    def add_cascade(self, **options):
        self.labels.append(options.get("label", ""))


class InteractionHarness(
    StepListInteractionsMixin,
    StepContextActionsMixin,
    StepClipboardActionsMixin,
    BasicStepDialogsMixin,
):
    def __init__(self, steps):
        self.step_model = StepListModel(steps)
        self.step_model.renumber()
        self.execution_steps = self.step_model.steps
        self.loop_collapsed_states = self.step_model.collapsed_states
        self.exec_tree = FakeInteractiveTree(len(steps))
        self.drag_data = self._new_drag_data()
        self.clipboard_step = None
        self.status = ""
        self.step_counter = len(steps)

    @staticmethod
    def get_step_info(value):
        return value

    def handle_collapse_click(self, item, click_x):
        return False

    def refresh_execution_list(self):
        self.exec_tree.configure_items(len(self.execution_steps))
        self.exec_tree.selected = ()
        self.exec_tree.focused = ""

    def update_status(self, message):
        self.status = message

    def _create_insert_menu(self, parent, step_index):
        return FakeMenu()

    def _show_drop_indicator(self, y_position):
        self.indicator_y = y_position


class StepListInteractionTests(unittest.TestCase):
    def test_left_press_preserves_multi_selection_until_release(self):
        editor = InteractionHarness([step("a"), step("b")])
        editor.exec_tree.selection_set("item0", "item1")
        event = SimpleNamespace(x=120, y=5, state=0)

        result = editor.on_drag_start(event)

        self.assertEqual(result, "break")
        self.assertEqual(editor.exec_tree.selection(), ("item0", "item1"))

        release_result = editor.on_drag_release(event)

        self.assertEqual(release_result, "break")
        self.assertEqual(editor.exec_tree.selection(), ("item0",))

    def test_right_click_selected_row_preserves_selection_and_updates_focus(self):
        editor = InteractionHarness([step("a"), step("b")])
        editor.exec_tree.selection_set("item0", "item1")
        menu = FakeMenu()

        editor._populate_step_context_menu(menu, "item1")

        self.assertEqual(editor.exec_tree.selection(), ("item0", "item1"))
        self.assertEqual(editor.exec_tree.focus(), "item1")
        self.assertIn("📋 复制 2 个步骤 (Ctrl+C)", menu.labels)
        self.assertIn("× 删除 2 个所选步骤", menu.labels)

    def test_control_press_keeps_selection_for_drag_and_click_deselects(self):
        editor = InteractionHarness([step("a"), step("b")])
        editor.exec_tree.selection_set("item0", "item1")
        event = SimpleNamespace(x=120, y=5, state=CONTROL_MASK)

        result = editor.on_drag_start(event)

        self.assertEqual(result, "break")
        self.assertEqual(editor.exec_tree.selection(), ("item0", "item1"))

        editor.on_drag_release(event)

        self.assertEqual(editor.exec_tree.selection(), ("item1",))

    def test_shift_press_keeps_existing_focus_as_range_anchor(self):
        editor = InteractionHarness([step("a"), step("b"), step("c")])
        editor.exec_tree.selection_set("item0")
        editor.exec_tree.focus("item0")
        event = SimpleNamespace(x=120, y=45, state=SHIFT_MASK)

        result = editor.on_drag_start(event)

        self.assertIsNone(result)
        self.assertEqual(editor.exec_tree.focus(), "item0")

    def test_motion_below_threshold_does_not_start_drag(self):
        editor = InteractionHarness([step("a"), step("b")])
        editor.exec_tree.selection_set("item0", "item1")
        editor.on_drag_start(SimpleNamespace(x=120, y=5, state=0))

        result = editor.on_drag_motion(SimpleNamespace(x=126, y=10, state=0))

        self.assertEqual(result, "break")
        self.assertFalse(editor.drag_data['is_dragging'])

    def test_dragging_selected_row_moves_entire_multi_selection(self):
        editor = InteractionHarness([
            step("a"), step("b"), step("c"), step("d"), step("e")
        ])
        editor.exec_tree.selection_set("item0", "item2")
        editor.on_drag_start(SimpleNamespace(x=120, y=5, state=0))

        editor.on_drag_motion(SimpleNamespace(x=132, y=95, state=0))
        editor.on_drag_release(SimpleNamespace(x=132, y=95, state=0))

        self.assertEqual(
            [item["type"] for item in editor.execution_steps],
            ["b", "d", "e", "a", "c"],
        )
        self.assertEqual(editor.exec_tree.selection(), ("item3", "item4"))

    def test_drop_after_collapsed_start_targets_after_complete_block(self):
        editor = InteractionHarness([
            step("loop_start"), step("click"), step("loop_end"), step("after")
        ])
        editor.loop_collapsed_states[0] = True

        insertion_index = editor._position_after_step(0)

        self.assertEqual(insertion_index, 3)

    def test_shortcuts_copy_multiple_steps_and_paste_before_focus(self):
        editor = InteractionHarness([step("a"), step("b"), step("c")])
        editor.exec_tree.selection_set("item0", "item2")
        editor.exec_tree.focus("item2")

        editor.on_copy_shortcut(None)
        editor.on_paste_shortcut(None)

        self.assertEqual(
            [item["type"] for item in editor.execution_steps],
            ["a", "b", "a", "c", "c"],
        )
        self.assertEqual(editor.exec_tree.selection(), ("item2", "item3"))
        self.assertEqual(editor.exec_tree.focus(), "item2")

    def test_copy_shortcut_on_loop_end_copies_complete_loop(self):
        editor = InteractionHarness([
            step("loop_start"), step("click"), step("loop_end")
        ])
        editor.exec_tree.selection_set("item2")

        editor.on_copy_shortcut(None)

        self.assertEqual(
            [item["type"] for item in editor.clipboard_step],
            ["loop_start", "click", "loop_end"],
        )

    def test_move_selected_steps_restores_all_moved_rows_and_focus(self):
        editor = InteractionHarness([
            step("a"), step("b"), step("c"), step("d"), step("e")
        ])
        focused_step = editor.execution_steps[3]

        editor.move_selected_steps([1, 3], 5, focused_step)

        self.assertEqual(
            [item["type"] for item in editor.execution_steps],
            ["a", "c", "e", "b", "d"],
        )
        self.assertEqual(editor.exec_tree.selection(), ("item3", "item4"))
        self.assertEqual(editor.exec_tree.focus(), "item4")


if __name__ == "__main__":
    unittest.main()
