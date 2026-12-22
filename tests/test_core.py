"""窗口筛选、排序与幂等计算。"""

from __future__ import annotations

import unittest

from subledger.core import build_report
from subledger.loader import load_entries

from helpers import BASE, EXAMPLES


class CoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.entries, self.errors = load_entries(EXAMPLES / "ledger.json")

    def _report(self, within: int = 30, state: dict | None = None):
        return build_report(
            self.entries,
            self.errors,
            base_date=BASE,
            within=within,
            source="examples/ledger.json",
            dry_run=True,
            state=state or {},
        )

    def test_window_and_order(self) -> None:
        report, merged = self._report()
        self.assertEqual(report["entries_read"], 7)
        self.assertEqual(report["due_count"], 5)
        self.assertEqual(report["pending_count"], 5)
        self.assertEqual([item["name"] for item in report["items"]], [
            "示例笔记", "示例域名", "示例图床", "示例云盘", "示例代码托管",
        ])
        self.assertEqual([item["days_left"] for item in report["items"]], [-7, 0, 3, 14, 30])
        self.assertEqual(len(merged), 5)
        self.assertEqual(merged["示例域名|2026-12-22"]["first_reminded"], "2026-12-22")

    def test_idempotent_second_run(self) -> None:
        _, first_state = self._report()
        report, second_state = self._report(state=first_state)
        self.assertEqual(report["items"], [])
        self.assertEqual(report["pending_count"], 0)
        self.assertEqual(report["already_reminded_count"], 5)
        self.assertEqual(second_state, first_state)

    def test_zero_window_keeps_overdue_and_today(self) -> None:
        report, merged = self._report(within=0)
        self.assertEqual([item["name"] for item in report["items"]], ["示例笔记", "示例域名"])
        self.assertEqual([item["days_left"] for item in report["items"]], [-7, 0])
        self.assertEqual(len(merged), 2)

    def test_empty_ledger(self) -> None:
        report, merged = build_report(
            [], [], base_date=BASE, within=30, source="empty", dry_run=True, state={}
        )
        self.assertEqual(report["due_count"], 0)
        self.assertEqual(report["items"], [])
        self.assertEqual(merged, {})

    def test_include_reminded(self) -> None:
        _, first_state = self._report()
        report, second_state = build_report(
            self.entries,
            self.errors,
            base_date=BASE,
            within=30,
            source="examples/ledger.json",
            dry_run=True,
            state=first_state,
            include_reminded=True,
        )
        self.assertEqual(report["due_count"], 5)
        self.assertEqual(len(report["items"]), 5)
        self.assertTrue(all(item["reminded"] for item in report["items"]))
        self.assertEqual(second_state, first_state)


if __name__ == "__main__":
    unittest.main()
