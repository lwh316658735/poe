import unittest
from types import SimpleNamespace

from poe_tool.ui.backpack_editor_tools import BackpackEditorToolsMixin


class FakeValue:
    def __init__(self, value: str) -> None:
        self.value = value

    def get(self) -> str:
        return self.value


class FakeLabel:
    def __init__(self) -> None:
        self.text = ""

    def config(self, *, text: str) -> None:
        self.text = text


class BackpackEditorHarness(BackpackEditorToolsMixin):
    def __init__(self) -> None:
        self.selected_start_position = (0, 0)
        self.edit_bag_height_var = FakeValue("5")
        self.start_position_label = FakeLabel()
        self.current_edit_task = SimpleNamespace(start_position=(0, 0))
        self.preview_params = {
            "start_x": 0,
            "start_y": 0,
            "cell_size": 10,
            "width": 12,
            "height": 5,
        }
        self.preview_updates = 0
        self.status = ""

    def update_bag_preview(self) -> None:
        self.preview_updates += 1

    def update_status(self, message: str) -> None:
        self.status = message


class BackpackEditorToolsTests(unittest.TestCase):
    def test_first_position_label_is_the_default(self) -> None:
        harness = BackpackEditorHarness()

        harness.update_start_position_label()

        self.assertEqual(
            harness.start_position_label.text,
            "当前起始位置: 第1格 (第1行第1列)",
        )

    def test_clicking_another_cell_updates_task_position(self) -> None:
        harness = BackpackEditorHarness()

        harness.on_bag_preview_click(SimpleNamespace(x=25, y=15))

        self.assertEqual(harness.selected_start_position, (1, 2))
        self.assertEqual(harness.current_edit_task.start_position, (1, 2))
        self.assertEqual(harness.preview_updates, 1)
        self.assertIn("第12格", harness.status)


if __name__ == "__main__":
    unittest.main()
