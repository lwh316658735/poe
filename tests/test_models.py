import unittest

from poe_tool.domain.models import (
    DEFAULT_STEP_TYPES,
    ExecutionStep,
    create_reforge_task,
    execution_step_from_dict,
    execution_step_to_dict,
    reforge_task_from_dict,
    reforge_task_to_dict,
    validate_execution_step,
)


class ExecutionStepModelTests(unittest.TestCase):
    def test_reference_task_is_a_supported_step(self) -> None:
        self.assertIn("reference_task", DEFAULT_STEP_TYPES)
        self.assertTrue(validate_execution_step({
            "step": 1,
            "type": "reference_task",
            "params": {"task_id": "2"},
            "description": "引用",
        }))

    def test_item_detection_end_is_a_supported_structural_step(self) -> None:
        self.assertIn("item_detection_end", DEFAULT_STEP_TYPES)
        self.assertTrue(validate_execution_step({
            "step": 2,
            "type": "item_detection_end",
            "params": {},
            "description": "结束物品检测",
        }))

    def test_step_codec_preserves_enabled_and_extra_fields(self) -> None:
        step = execution_step_from_dict({
            "step": 3,
            "type": "delay",
            "params": {"delay_ms": 20},
            "description": "等待",
            "enabled": False,
            "future": 42,
        })

        encoded = execution_step_to_dict(step)

        self.assertIsInstance(step, ExecutionStep)
        self.assertFalse(encoded["enabled"])
        self.assertEqual(encoded["future"], 42)


class ReforgeTaskModelTests(unittest.TestCase):
    def test_new_task_defaults_to_first_backpack_position(self) -> None:
        task = create_reforge_task("1", "测试", 1, 1.0)

        self.assertEqual(task.start_position, (0, 0))
        self.assertEqual(reforge_task_to_dict(task)["start_position"], [0, 0])

    def test_missing_null_and_invalid_positions_default_to_first_position(self) -> None:
        for position in (None, [2], ["错误", 1]):
            data = {"start_position": position} if position is not None else {}
            with self.subTest(position=position):
                task = reforge_task_from_dict(data, "1")
                self.assertEqual(task.start_position, (0, 0))

        explicit_null = reforge_task_from_dict({"start_position": None}, "2")
        self.assertEqual(explicit_null.start_position, (0, 0))

    def test_valid_position_is_preserved(self) -> None:
        task = reforge_task_from_dict({"start_position": [2, 3]}, "1")

        self.assertEqual(task.start_position, (2, 3))
        self.assertEqual(reforge_task_to_dict(task)["start_position"], [2, 3])


if __name__ == "__main__":
    unittest.main()
