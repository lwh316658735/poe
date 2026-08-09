from __future__ import annotations

import ast
import importlib
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = PROJECT_ROOT / "poe_tool"
DECLARATIVE_UI_EXCEPTIONS = {
    "ConditionStepDialogsMixin",
    "TaskEditLayoutMixin",
}
DECLARATIVE_FUNCTION_EXCEPTIONS = {
    ("backpack_delay_dialogs.py", "create_backpack_position_dialog"),
    ("backpack_delay_dialogs.py", "create_delay_dialog"),
    ("basic_step_dialogs.py", "create_mouse_move_dialog"),
    ("batch_step_editor.py", "batch_add_delays"),
    ("click_step_dialog.py", "create_click_dialog"),
    ("condition_step_dialogs.py", "create_condition_tab"),
    ("condition_step_dialogs.py", "create_multi_condition_dialog"),
    ("loop_block_dialog.py", "create_loop_dialog"),
    ("loop_start_dialog.py", "create_loop_start_dialog"),
    ("loop_step_dialogs.py", "create_keyboard_dialog"),
    ("main_tab_layouts.py", "create_task_control"),
    ("move_cell_dialog.py", "create_move_cell_dialog"),
    ("reference_task_dialog.py", "create_reference_task_dialog"),
    ("reforge_tab_layouts.py", "create_currency_settings_tab"),
    ("reforge_tab_layouts.py", "create_item_reforge_tab"),
    ("settings_tab_layouts.py", "create_settings_tab"),
    ("special_step_dialogs.py", "create_item_detection_dialog"),
    ("task_edit_layout.py", "create_edit_window_content"),
    ("task_form.py", "open_task_create_window"),
}


class ArchitectureTests(unittest.TestCase):
    def test_build_script_functions_stay_below_review_threshold(self):
        path = PROJECT_ROOT / "build_multi_file.py"
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        oversized = [
            (node.name, node.end_lineno - node.lineno + 1)
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.end_lineno - node.lineno + 1 > 50
        ]
        self.assertEqual(oversized, [])

    def test_production_modules_stay_below_review_threshold(self):
        oversized = []
        for path in PACKAGE_ROOT.rglob("*.py"):
            if "experimental" in path.parts:
                continue
            lines = len(path.read_text(encoding="utf-8-sig").splitlines())
            if lines > 800:
                oversized.append((path.relative_to(PACKAGE_ROOT), lines))
        self.assertEqual(oversized, [])

    def test_production_classes_stay_below_review_threshold(self):
        oversized = []
        for path, tree in self._production_trees():
            for node in ast.walk(tree):
                if not isinstance(node, ast.ClassDef):
                    continue
                size = node.end_lineno - node.lineno + 1
                if size > 300 and node.name not in DECLARATIVE_UI_EXCEPTIONS:
                    oversized.append((path.name, node.name, size))
        self.assertEqual(oversized, [])

    def test_non_ui_functions_stay_below_review_threshold(self):
        oversized = []
        for path, tree in self._production_trees():
            if path.parent.name == "ui" or path.name == "app.py":
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    size = node.end_lineno - node.lineno + 1
                    if size > 50:
                        oversized.append((path.name, node.name, size))
        self.assertEqual(oversized, [])

    def test_only_declarative_ui_functions_exceed_hard_limit(self):
        oversized = set()
        for path, tree in self._production_trees():
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if node.end_lineno - node.lineno + 1 > 80:
                    oversized.add((path.name, node.name))
        self.assertEqual(oversized, DECLARATIVE_FUNCTION_EXCEPTIONS)

    def test_no_duplicate_methods_in_production_classes(self):
        duplicates = []
        for path, tree in self._production_trees():
            for node in ast.walk(tree):
                if not isinstance(node, ast.ClassDef):
                    continue
                methods = {}
                for child in node.body:
                    if isinstance(child, ast.FunctionDef):
                        methods.setdefault(child.name, []).append(child)
                for name, definitions in methods.items():
                    if len(definitions) > 1 and not self._property_pair(definitions):
                        duplicates.append((path.name, node.name, name))
        self.assertEqual(duplicates, [])

    def test_no_silent_or_bare_exception_handlers(self):
        violations = []
        for path, tree in self._production_trees():
            for node in ast.walk(tree):
                if not isinstance(node, ast.ExceptHandler):
                    continue
                has_pass = any(isinstance(statement, ast.Pass) for statement in node.body)
                if node.type is None or has_pass:
                    violations.append((path.name, node.lineno))
        self.assertEqual(violations, [])

    def test_no_blocking_sleep_in_production(self):
        violations = []
        for path, tree in self._production_trees():
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                    continue
                if (
                    isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "time"
                    and node.func.attr == "sleep"
                ):
                    violations.append((path.name, node.lineno))
        self.assertEqual(violations, [])

    def test_input_libraries_are_confined_to_automation_adapter(self):
        violations = []
        for path, tree in self._production_trees():
            if path.name == "automation.py":
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    modules = [node.module or ""]
                else:
                    continue
                if any(name in {"pyautogui", "pyperclip"} for name in modules):
                    violations.append((path.name, node.lineno))
        self.assertEqual(violations, [])

    def test_production_imports_are_used_and_module_scoped(self):
        unused = []
        local_imports = []
        for path, tree in self._production_trees():
            loaded_names = {
                node.id
                for node in ast.walk(tree)
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
            }
            top_level_imports = {
                id(node)
                for node in tree.body
                if isinstance(node, (ast.Import, ast.ImportFrom))
            }
            for node in ast.walk(tree):
                if not isinstance(node, (ast.Import, ast.ImportFrom)):
                    continue
                if id(node) not in top_level_imports:
                    module = node.module if isinstance(node, ast.ImportFrom) else ""
                    if module != "poe_tool.experimental.flow.process_editor":
                        local_imports.append((path.name, node.lineno))
                if isinstance(node, ast.Import):
                    names = [alias.asname or alias.name.split(".")[0] for alias in node.names]
                elif node.module == "__future__":
                    names = []
                else:
                    names = [alias.asname or alias.name for alias in node.names]
                for name in names:
                    if name != "*" and name not in loaded_names:
                        unused.append((path.name, name))
        self.assertEqual(unused, [])
        self.assertEqual(local_imports, [])

    def test_no_cross_component_private_attribute_access(self):
        violations = []
        component_names = {"manager", "task_manager", "window_manager", "data_parser"}
        for path, tree in self._production_trees():
            for node in ast.walk(tree):
                if not isinstance(node, ast.Attribute) or not node.attr.startswith("_"):
                    continue
                owner = node.value
                if (
                    isinstance(owner, ast.Attribute)
                    and isinstance(owner.value, ast.Name)
                    and owner.value.id == "self"
                    and owner.attr in component_names
                ):
                    violations.append((path.name, node.lineno, owner.attr, node.attr))
        self.assertEqual(violations, [])

    def test_domain_and_application_do_not_import_ui_or_infrastructure(self):
        violations = []
        for layer in ("domain", "application"):
            for path in (PACKAGE_ROOT / layer).glob("*.py"):
                tree = ast.parse(path.read_text(encoding="utf-8-sig"))
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom):
                        module = node.module or ""
                        if module.startswith(("poe_tool.ui", "poe_tool.infrastructure")):
                            violations.append((path.name, module))
        self.assertEqual(violations, [])

    def test_experimental_editor_is_lazy(self):
        module_name = "poe_tool.experimental.flow.process_editor"
        sys.modules.pop(module_name, None)
        importlib.import_module("poe_tool.app")
        self.assertNotIn(module_name, sys.modules)

    @staticmethod
    def _property_pair(definitions):
        decorators = [
            decorator
            for definition in definitions
            for decorator in definition.decorator_list
        ]
        has_property = any(
            isinstance(decorator, ast.Name) and decorator.id == "property"
            for decorator in decorators
        )
        has_setter = any(
            isinstance(decorator, ast.Attribute) and decorator.attr == "setter"
            for decorator in decorators
        )
        return len(definitions) == 2 and has_property and has_setter

    @staticmethod
    def _production_trees():
        for path in PACKAGE_ROOT.rglob("*.py"):
            if "experimental" in path.parts:
                continue
            yield path, ast.parse(path.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()
