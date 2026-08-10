import unittest
from unittest.mock import patch

from poe_tool.domain.models import ExecutionStep
from poe_tool.domain.step_list import StepListModel
from poe_tool.ui.batch_step_editor import BatchStepEditorMixin


def step(step_type: str, enabled: bool = True) -> dict:
    return {
        "step": 0,
        "type": step_type,
        "params": {},
        "description": step_type,
        "enabled": enabled,
    }


class FakeVariable:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class FakeDialog:
    def __init__(self):
        self.destroyed = False

    def destroy(self):
        self.destroyed = True


class BatchEditorHarness(BatchStepEditorMixin):
    def __init__(self, steps, collapsed_states=None):
        self.step_model = StepListModel(list(steps), dict(collapsed_states or {}))
        self.step_model.renumber()
        self.step_counter = len(steps)
        self.edit_window = object()
        self.refresh_count = 0
        self.status = ""

    @property
    def execution_steps(self):
        return self.step_model.steps

    def get_step_info(self, value):
        return self.step_model.info(value)

    def refresh_execution_list(self):
        self.refresh_count += 1

    def update_status(self, message):
        self.status = message


class BatchDelayDeletionTests(unittest.TestCase):
    def test_delete_all_delays_handles_disabled_and_nested_steps(self):
        editor = BatchEditorHarness(
            [
                step("delay"),
                step("loop_start"),
                ExecutionStep(0, "delay", {"delay_ms": 50}, "延迟", False),
                step("click"),
                step("loop_end"),
                step("item_detection"),
                step("delay", enabled=False),
                step("item_detection_end"),
            ],
            {1: True, 5: True},
        )

        with patch(
            "poe_tool.ui.batch_step_editor.messagebox.askyesno",
            return_value=True,
        ) as confirm:
            editor.delete_all_delays()

        self.assertEqual(
            [editor.get_step_info(value)["type"] for value in editor.execution_steps],
            [
                "loop_start",
                "click",
                "loop_end",
                "item_detection",
                "item_detection_end",
            ],
        )
        self.assertEqual(
            [editor.get_step_info(value)["step"] for value in editor.execution_steps],
            [1, 2, 3, 4, 5],
        )
        self.assertEqual(editor.step_model.collapsed_states, {0: True, 3: True})
        self.assertEqual(editor.step_counter, 5)
        self.assertEqual(editor.refresh_count, 1)
        self.assertEqual(editor.status, "已删除 3 个延迟步骤")
        confirm.assert_called_once_with(
            "确认删除",
            "确定要删除所有 3 个延迟步骤吗？",
            parent=editor.edit_window,
        )

    def test_delete_all_delays_cancel_keeps_steps_unchanged(self):
        editor = BatchEditorHarness([step("click"), step("delay")])
        original_ids = [id(value) for value in editor.execution_steps]

        with patch(
            "poe_tool.ui.batch_step_editor.messagebox.askyesno",
            return_value=False,
        ):
            editor.delete_all_delays()

        self.assertEqual([id(value) for value in editor.execution_steps], original_ids)
        self.assertEqual(editor.refresh_count, 0)
        self.assertEqual(editor.status, "")

    def test_delete_all_delays_without_delay_only_shows_tip(self):
        editor = BatchEditorHarness([step("click")])

        with patch(
            "poe_tool.ui.batch_step_editor.messagebox.showinfo"
        ) as showinfo, patch(
            "poe_tool.ui.batch_step_editor.messagebox.askyesno"
        ) as confirm:
            editor.delete_all_delays()

        showinfo.assert_called_once_with(
            "提示",
            "当前执行列表中没有延迟步骤",
            parent=editor.edit_window,
        )
        confirm.assert_not_called()
        self.assertEqual(editor.refresh_count, 0)


class BatchDelayAdditionTests(unittest.TestCase):
    def test_candidates_exclude_delays_and_steps_already_followed_by_delay(self):
        editor = BatchEditorHarness([
            step("click"),
            ExecutionStep(0, "delay", {"delay_ms": 10}, "延迟", False),
            step("keyboard"),
            step("mouse_move"),
            step("delay"),
            step("place_item"),
        ])

        candidates = editor._batch_delay_candidates()

        self.assertEqual([index for index, _info in candidates], [2, 5])
        self.assertEqual(
            [info["type"] for _index, info in candidates],
            ["keyboard", "place_item"],
        )

    def test_skip_consecutive_types_keeps_last_candidate_in_each_run(self):
        editor = BatchEditorHarness([
            step("click"),
            step("click"),
            step("keyboard"),
        ])
        candidates = editor._batch_delay_candidates()

        skipped = editor._batch_delay_targets(candidates, True)
        unfiltered = editor._batch_delay_targets(candidates, False)

        self.assertEqual([index for index, _info in skipped], [1, 2])
        self.assertEqual([index for index, _info in unfiltered], [0, 1, 2])

    def test_skip_consecutive_types_does_not_bridge_existing_delay(self):
        editor = BatchEditorHarness([
            step("click"),
            step("click"),
            step("delay"),
            step("click"),
        ])

        targets = editor._batch_delay_targets(
            editor._batch_delay_candidates(),
            True,
        )

        self.assertEqual([index for index, _info in targets], [0, 3])

    def test_confirm_add_uses_candidates_and_preserves_collapsed_state(self):
        editor = BatchEditorHarness(
            [
                step("keyboard"),
                step("loop_start"),
                step("click"),
                step("loop_end"),
            ],
            {1: True},
        )
        candidates = editor._batch_delay_candidates()
        dialog = FakeDialog()

        with patch(
            "poe_tool.ui.batch_step_editor.messagebox.showinfo"
        ) as showinfo:
            editor._confirm_batch_delay_add(
                candidates,
                FakeVariable("25"),
                FakeVariable(False),
                dialog,
            )

        self.assertEqual(
            [editor.get_step_info(value)["type"] for value in editor.execution_steps],
            [
                "keyboard",
                "delay",
                "loop_start",
                "delay",
                "click",
                "delay",
                "loop_end",
                "delay",
            ],
        )
        self.assertEqual(editor.step_model.collapsed_states, {2: True})
        self.assertEqual(
            [editor.get_step_info(value)["step"] for value in editor.execution_steps],
            list(range(1, 9)),
        )
        self.assertEqual(editor.step_counter, 8)
        self.assertEqual(editor.refresh_count, 1)
        self.assertTrue(dialog.destroyed)
        showinfo.assert_called_once_with("成功", "已添加 4 个延迟步骤")

    def test_confirm_add_does_not_duplicate_an_existing_disabled_delay(self):
        editor = BatchEditorHarness([
            step("click"),
            step("delay", enabled=False),
            step("keyboard"),
        ])
        candidates = editor._batch_delay_candidates()

        with patch("poe_tool.ui.batch_step_editor.messagebox.showinfo"):
            editor._confirm_batch_delay_add(
                candidates,
                FakeVariable("100"),
                FakeVariable(False),
                FakeDialog(),
            )

        self.assertEqual(
            [editor.get_step_info(value)["type"] for value in editor.execution_steps],
            ["click", "delay", "keyboard", "delay"],
        )

    def test_batch_add_with_no_candidate_stops_before_opening_dialog(self):
        editor = BatchEditorHarness([step("click"), step("delay")])

        with patch(
            "poe_tool.ui.batch_step_editor.messagebox.showinfo"
        ) as showinfo, patch(
            "poe_tool.ui.batch_step_editor.create_hidden_toplevel"
        ) as toplevel:
            editor.batch_add_delays()

        showinfo.assert_called_once_with(
            "提示",
            "当前执行列表中没有可以添加延迟的步骤",
        )
        toplevel.assert_not_called()


if __name__ == "__main__":
    unittest.main()
