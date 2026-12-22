"""台账条目的数据结构。"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

VALID_CYCLES = ("weekly", "monthly", "quarterly", "yearly", "once")


@dataclass(frozen=True)
class Entry:
    name: str
    due_date: dt.date
    cycle: str
    note: str = ""
    tags: tuple[str, ...] = ()

    @property
    def key(self) -> str:
        """同一名称（忽略大小写）加同一到期日视为同一条提醒。"""
        return f"{self.name.casefold()}|{self.due_date.isoformat()}"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "due_date": self.due_date.isoformat(),
            "cycle": self.cycle,
            "note": self.note,
            "tags": list(self.tags),
            "key": self.key,
        }


@dataclass(frozen=True)
class EntryError:
    index: int
    name: str
    reason: str

    def to_dict(self) -> dict:
        return {"index": self.index, "name": self.name, "reason": self.reason}


@dataclass(frozen=True)
class Reminder:
    entry: Entry
    days_left: int
    reminded: bool = False

    def to_dict(self) -> dict:
        data = self.entry.to_dict()
        data["days_left"] = self.days_left
        data["reminded"] = self.reminded
        return data
