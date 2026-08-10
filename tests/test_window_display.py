from __future__ import annotations

import ast
import unittest
from pathlib import Path
from unittest.mock import patch

from poe_tool.ui.window_display import (
    create_hidden_toplevel,
    show_window_when_ready,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = PROJECT_ROOT / "poe_tool"


class _WindowStub:
    def __init__(self, events):
        self.events = events

    def withdraw(self):
        self.events.append("withdraw")

    def update_idletasks(self):
        self.events.append("update_idletasks")

    def geometry(self, value):
        self.events.append(("geometry", value))

    def deiconify(self):
        self.events.append("deiconify")


class WindowDisplayTests(unittest.TestCase):
    def test_toplevel_stays_hidden_until_final_geometry_is_ready(self):
        events = []
        window = _WindowStub(events)
        parent = object()

        def create_window(actual_parent):
            self.assertIs(actual_parent, parent)
            events.append("create")
            return window

        with patch(
            "poe_tool.ui.window_display.tk.Toplevel",
            side_effect=create_window,
        ):
            created = create_hidden_toplevel(parent)
            show_window_when_ready(created, "400x300+20+30")

        self.assertIs(created, window)
        self.assertEqual(
            events,
            [
                "create",
                "withdraw",
                "update_idletasks",
                ("geometry", "400x300+20+30"),
                "deiconify",
            ],
        )

    def test_showing_existing_geometry_does_not_replace_it(self):
        events = []
        show_window_when_ready(_WindowStub(events))
        self.assertEqual(events, ["update_idletasks", "deiconify"])

    def test_toplevel_creation_is_centralized(self):
        violations = []
        for path in PACKAGE_ROOT.rglob("*.py"):
            if path.name == "window_display.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                if isinstance(node.func, ast.Attribute):
                    is_toplevel = node.func.attr == "Toplevel"
                else:
                    is_toplevel = (
                        isinstance(node.func, ast.Name)
                        and node.func.id == "Toplevel"
                    )
                if is_toplevel:
                    violations.append((path.relative_to(PROJECT_ROOT), node.lineno))
        self.assertEqual(violations, [])


if __name__ == "__main__":
    unittest.main()
