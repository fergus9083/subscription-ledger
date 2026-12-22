"""命令行端到端：离线演示、原子写、重复运行不重复提醒。"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from helpers import EXAMPLES, run_cli


class CliTests(unittest.TestCase):
    def test_demo_formats_without_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                for fmt in ("table", "json", "markdown"):
                    with self.subTest(fmt=fmt):
                        code, out, err = run_cli(["demo", "--format", fmt])
                        self.assertEqual(code, 0, err)
                        self.assertEqual(err, "")
                        self.assertTrue(out.strip())
                        if fmt == "json":
                            data = json.loads(out)
                            self.assertEqual(data["base_date"], "2026-12-22")
                            self.assertEqual(data["pending_count"], 5)
                self.assertEqual(list(Path(tmp).rglob("*")), [])
            finally:
                os.chdir(cwd)

    def test_dry_run_then_commit_then_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state" / "reminders.json"
            ledger = str(EXAMPLES / "ledger.json")
            base = ["ledger", "--input", ledger, "--date", "2026-12-22", "--format", "json"]

            code, out, err = run_cli(base + ["--dry-run", "--state", str(state)])
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["pending_count"], 5)
            self.assertFalse(state.exists())

            code, out, err = run_cli(base + ["--commit", "--state", str(state)])
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["pending_count"], 5)
            first_bytes = state.read_bytes()
            first_mtime = state.stat().st_mtime_ns
            self.assertEqual(len(json.loads(first_bytes)["reminders"]), 5)

            code, out, err = run_cli(base + ["--commit", "--state", str(state)])
            self.assertEqual(code, 0, err)
            report = json.loads(out)
            self.assertEqual(report["pending_count"], 0)
            self.assertEqual(report["items"], [])
            self.assertEqual(report["already_reminded_count"], 5)
            self.assertEqual(state.read_bytes(), first_bytes)
            self.assertEqual(state.stat().st_mtime_ns, first_mtime)

            code, out, err = run_cli(base + ["--commit", "--all", "--state", str(state)])
            self.assertEqual(code, 0, err)
            self.assertEqual(len(json.loads(out)["items"]), 5)
            self.assertEqual(state.stat().st_mtime_ns, first_mtime)

    def test_isolated_errors_go_to_stderr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "reminders.json"
            code, out, err = run_cli([
                "ledger",
                "--input", str(EXAMPLES / "ledger-with-errors.json"),
                "--date", "2026-12-22",
                "--format", "json",
                "--state", str(state),
                "--dry-run",
            ])
            self.assertEqual(code, 0)
            report = json.loads(out)
            self.assertEqual(report["pending_count"], 3)
            self.assertEqual(report["error_count"], 5)
            self.assertEqual(len(err.strip().splitlines()), 5)
            self.assertFalse(state.exists())

    def test_csv_input_and_existing_example_state(self) -> None:
        code, out, err = run_cli([
            "ledger",
            "--input", str(EXAMPLES / "ledger.csv"),
            "--date", "2026-12-22",
            "--format", "json",
            "--state", str(EXAMPLES / "state" / "reminders.json"),
            "--dry-run",
        ])
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["pending_count"], 4)
        self.assertEqual(report["already_reminded_count"], 1)

    def test_bad_flags_and_dates(self) -> None:
        cases = [
            ["ledger", "--input", str(EXAMPLES / "ledger.json"), "--commit", "--dry-run"],
            ["ledger", "--input", str(EXAMPLES / "ledger.json"), "--within", "-1"],
            ["ledger", "--input", str(EXAMPLES / "ledger.json"), "--date", "2026/12/22"],
        ]
        for argv in cases:
            with self.subTest(argv=argv):
                code, _, err = run_cli(argv)
                self.assertEqual(code, 1)
                self.assertIn("出错：", err)

    def test_broken_state_fails_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "broken.json"
            state.write_text("{oops", encoding="utf-8")
            code, out, err = run_cli([
                "ledger",
                "--input", str(EXAMPLES / "ledger.json"),
                "--state", str(state),
                "--dry-run",
            ])
            self.assertEqual(code, 1)
            self.assertEqual(out, "")
            self.assertIn("出错：", err)


if __name__ == "__main__":
    unittest.main()
