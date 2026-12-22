"""状态文件的读取与原子写入。"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from subledger.state import StateError, load_state, save_state


class StateTests(unittest.TestCase):
    def test_missing_file_returns_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(load_state(Path(tmp) / "none.json"), {})

    def test_atomic_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "reminders.json"
            records = {
                "示例域名|2026-12-22": {"due_date": "2026-12-22", "first_reminded": "2026-12-22"},
            }
            save_state(path, records)
            self.assertEqual(load_state(path), records)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["schema_version"], 1)
            self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_rejects_broken_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.json"
            for content in ("{oops", "{}", json.dumps({"schema_version": 99, "reminders": {}})):
                with self.subTest(content=content):
                    path.write_text(content, encoding="utf-8")
                    with self.assertRaises(StateError):
                        load_state(path)


if __name__ == "__main__":
    unittest.main()
