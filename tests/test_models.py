import unittest

from poe_tool.domain.models import (
    DEFAULT_STEP_TYPES,
    ExecutionStep,
    execution_step_from_dict,
    execution_step_to_dict,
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


if __name__ == "__main__":
    unittest.main()
