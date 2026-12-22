"""台账读取与坏条目隔离。"""

from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from subledger.loader import LedgerError, load_entries, parse_iso_date

from helpers import EXAMPLES


class DateTests(unittest.TestCase):
    def test_accepts_iso_date(self) -> None:
        self.assertEqual(parse_iso_date("2026-12-22"), dt.date(2026, 12, 22))

    def test_rejects_bad_dates(self) -> None:
        for value in ("2026/12/22", "2026-02-30", "20261222", 20261222, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_iso_date(value)


class LoaderTests(unittest.TestCase):
    def test_json_example(self) -> None:
        entries, errors = load_entries(EXAMPLES / "ledger.json")
        self.assertEqual(errors, [])
        self.assertEqual(len(entries), 7)
        self.assertEqual(entries[0].name, "示例笔记")
        self.assertEqual(entries[0].cycle, "monthly")
        self.assertEqual(entries[0].tags, ("个人", "工具"))

    def test_csv_example_matches_json_data(self) -> None:
        json_entries, _ = load_entries(EXAMPLES / "ledger.json")
        csv_entries, errors = load_entries(EXAMPLES / "ledger.csv")
        self.assertEqual(errors, [])
        self.assertEqual(
            [entry.to_dict() for entry in json_entries],
            [entry.to_dict() for entry in csv_entries],
        )

    def test_bad_entries_are_isolated(self) -> None:
        entries, errors = load_entries(EXAMPLES / "ledger-with-errors.json")
        self.assertEqual([entry.name for entry in entries], ["示例图床", "示例云盘", "示例域名"])
        self.assertEqual(len(errors), 5)
        self.assertEqual({error.reason for error in errors}, {
            "到期日要写成 YYYY-MM-DD",
            "缺少名称",
            "周期不认识",
            "重复的条目（同名同到期日）",
            "这一条不是键值对象",
        })
        self.assertEqual(entries[2].cycle, "yearly")

    def test_bare_json_list_and_optional_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bare.json"
            path.write_text(
                json.dumps([{"name": "单项", "due_date": "2026-12-25", "cycle": "ONCE"}]),
                encoding="utf-8",
            )
            entries, errors = load_entries(path)
            self.assertEqual(errors, [])
            self.assertEqual(entries[0].cycle, "once")
            self.assertEqual(entries[0].note, "")
            self.assertEqual(entries[0].tags, ())

    def test_tag_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tags.json"
            path.write_text(
                json.dumps([{"name": "标签过多", "due_date": "2026-12-25", "cycle": "once",
                             "tags": [str(i) for i in range(11)]}]),
                encoding="utf-8",
            )
            entries, errors = load_entries(path)
            self.assertEqual(entries, [])
            self.assertEqual(errors[0].reason, "标签最多十个")

    def test_fatal_file_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            bad_json = base / "bad.json"
            bad_json.write_text("{oops", encoding="utf-8")
            with self.assertRaises(LedgerError):
                load_entries(bad_json)

            bad_suffix = base / "ledger.txt"
            bad_suffix.write_text("name", encoding="utf-8")
            with self.assertRaises(LedgerError):
                load_entries(bad_suffix)

            bad_csv = base / "bad.csv"
            bad_csv.write_text("name,cycle\n示例,monthly\n", encoding="utf-8")
            with self.assertRaises(LedgerError):
                load_entries(bad_csv)

            with self.assertRaises(LedgerError):
                load_entries(base / "missing.json")


if __name__ == "__main__":
    unittest.main()
