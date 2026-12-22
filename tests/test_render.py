"""三种输出样式。"""

from __future__ import annotations

import json
import unittest

from subledger.core import build_report
from subledger.loader import load_entries
from subledger.render import display_width, render

from helpers import BASE, EXAMPLES


class RenderTests(unittest.TestCase):
    def setUp(self) -> None:
        entries, errors = load_entries(EXAMPLES / "ledger-with-errors.json")
        self.report, _ = build_report(
            entries,
            errors,
            base_date=BASE,
            within=30,
            source="examples/ledger-with-errors.json",
            dry_run=True,
            state={},
        )

    def test_display_width(self) -> None:
        self.assertEqual(display_width("abc"), 3)
        self.assertEqual(display_width("示例"), 4)

    def test_table_rows_align_and_show_errors(self) -> None:
        text = render(self.report, "table")
        lines = text.splitlines()
        self.assertEqual(display_width(lines[0]), display_width(lines[2]))
        self.assertTrue(any("示例图床" in line for line in lines))
        self.assertIn("有 5 条没读进来", text)
        self.assertIn("这次没改提醒记录", text)

    def test_json_is_parseable_and_stable(self) -> None:
        text = render(self.report, "json")
        self.assertEqual(json.loads(text), self.report)
        self.assertEqual(text, render(self.report, "json"))

    def test_markdown(self) -> None:
        text = render(self.report, "markdown")
        self.assertIn("# 订阅到期提醒", text)
        self.assertIn("基准日期：2026-12-22", text)
        self.assertIn(
            "| 示例图床 | 2026-12-25 | monthly | 3 天 | 图片 |  |",
            text,
        )
        self.assertIn(
            "- 第 2 条（日期写错的条目）：到期日要写成 YYYY-MM-DD",
            text,
        )

    def test_empty_report_table(self) -> None:
        empty, _ = build_report(
            [], [], base_date=BASE, within=30, source="x", dry_run=True, state={}
        )
        self.assertIn("没有需要提醒的条目。", render(empty, "table"))


if __name__ == "__main__":
    unittest.main()
