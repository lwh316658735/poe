from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from build_multi_file import copy_exe_to_target


class BuildMultiFileTests(unittest.TestCase):
    def test_copy_exe_overwrites_existing_file_without_renaming(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source_dir = root / "source"
            target_dir = root / "release"
            source_dir.mkdir()
            target_dir.mkdir()
            source = source_dir / "流放之路工具.exe"
            target = target_dir / source.name
            source.write_bytes(b"new executable")
            target.write_bytes(b"old executable")

            copied_path = copy_exe_to_target(str(source), str(target_dir))

            self.assertEqual(Path(copied_path), target)
            self.assertEqual(target.read_bytes(), b"new executable")
            self.assertEqual(list(target_dir.iterdir()), [target])


if __name__ == "__main__":
    unittest.main()
