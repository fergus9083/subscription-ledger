"""读取本地 JSON / CSV 台账，坏条目单独记录下来，不拖垮整张表。"""

from __future__ import annotations

import csv
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

from .models import VALID_CYCLES, Entry, EntryError

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_NAME = 120
MAX_NOTE = 300
MAX_TAG = 40
MAX_TAGS = 10


class LedgerError(Exception):
    """整个文件读不了或格式不对时使用。"""


def parse_iso_date(value: Any) -> dt.date:
    if not isinstance(value, str) or not ISO_DATE_RE.match(value.strip()):
        raise ValueError("到期日要写成 YYYY-MM-DD")
    try:
        return dt.date.fromisoformat(value.strip())
    except ValueError:
        raise ValueError("到期日不是有效日期") from None


def _clean_tags(value: Any) -> tuple[str, ...]:
    if value is None or value == "":
        return ()
    if isinstance(value, str):
        pieces = [piece.strip() for piece in value.split(";")]
    elif isinstance(value, list):
        if not all(isinstance(piece, str) for piece in value):
            raise ValueError("标签只能是文字")
        pieces = [piece.strip() for piece in value]
    else:
        raise ValueError("标签只能是文字列表")
    pieces = [piece for piece in pieces if piece]
    if len(pieces) > MAX_TAGS:
        raise ValueError("标签最多十个")
    for piece in pieces:
        if len(piece) > MAX_TAG:
            raise ValueError("单个标签太长")
    return tuple(pieces)


def parse_entry(raw: Any, index: int) -> tuple[Entry | None, EntryError | None]:
    """把一行原始数据变成 Entry；失败时返回 EntryError。"""
    name_hint = ""
    try:
        if not isinstance(raw, dict):
            return None, EntryError(index, "", "这一条不是键值对象")
        name = raw.get("name")
        if not isinstance(name, str) or not name.strip():
            return None, EntryError(index, "", "缺少名称")
        name = name.strip()
        name_hint = name
        if len(name) > MAX_NAME:
            return None, EntryError(index, name, "名称太长")

        if "due_date" not in raw or raw["due_date"] is None:
            return None, EntryError(index, name, "缺少到期日")
        due_date = parse_iso_date(raw["due_date"])

        cycle_raw = raw.get("cycle")
        if not isinstance(cycle_raw, str) or not cycle_raw.strip():
            return None, EntryError(index, name, "缺少周期")
        cycle = cycle_raw.strip().lower()
        if cycle not in VALID_CYCLES:
            return None, EntryError(index, name, "周期不认识")

        note_raw = raw.get("note")
        if note_raw is None:
            note = ""
        elif isinstance(note_raw, str):
            note = note_raw.strip()
        else:
            return None, EntryError(index, name, "备注只能是文字")
        if len(note) > MAX_NOTE:
            return None, EntryError(index, name, "备注太长")

        tags = _clean_tags(raw.get("tags"))
        return Entry(name, due_date, cycle, note, tags), None
    except ValueError as exc:
        return None, EntryError(index, name_hint, str(exc))


def _load_json(path: Path) -> list[Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LedgerError(f"读不了 JSON 文件：{exc}") from None
    if isinstance(data, dict):
        data = data.get("entries")
    if not isinstance(data, list):
        raise LedgerError("JSON 顶层要是一个列表，或是有 entries 列表的对象")
    return data


def _load_csv(path: Path) -> list[dict[str, str]]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            fields = set(reader.fieldnames or [])
            if not {"name", "due_date", "cycle"}.issubset(fields):
                raise LedgerError("CSV 表头至少要有 name、due_date、cycle")
            return list(reader)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise LedgerError(f"读不了 CSV 文件：{exc}") from None


def load_entries(path: Path) -> tuple[list[Entry], list[EntryError]]:
    """读一个 JSON 或 CSV 台账，返回 (有效条目, 坏条目)。"""
    suffix = path.suffix.lower()
    if suffix == ".json":
        rows: list[Any] = _load_json(path)
    elif suffix == ".csv":
        rows = _load_csv(path)
    else:
        raise LedgerError("只支持 .json 或 .csv 台账文件")

    entries: list[Entry] = []
    errors: list[EntryError] = []
    seen: set[str] = set()
    for index, raw in enumerate(rows, start=1):
        entry, error = parse_entry(raw, index)
        if error is not None:
            errors.append(error)
            continue
        assert entry is not None
        if entry.key in seen:
            errors.append(EntryError(index, entry.name, "重复的条目（同名同到期日）"))
            continue
        seen.add(entry.key)
        entries.append(entry)
    return entries, errors
