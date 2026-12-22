"""按基准日期和到期窗口筛选条目，并对照状态算出待提醒项。"""

from __future__ import annotations

import datetime as dt

from .models import Entry, EntryError, Reminder


def build_report(
    entries: list[Entry],
    errors: list[EntryError],
    *,
    base_date: dt.date,
    within: int,
    source: str,
    dry_run: bool,
    state: dict[str, dict[str, str]],
    include_reminded: bool = False,
) -> tuple[dict, dict[str, dict[str, str]]]:
    """返回 (报告字典, 合并后的提醒状态)；调用方决定是否落盘。"""
    due = [entry for entry in entries if (entry.due_date - base_date).days <= within]
    due.sort(
        key=lambda entry: (
            (entry.due_date - base_date).days,
            entry.name.casefold(),
            entry.key,
        )
    )

    pending = [entry for entry in due if entry.key not in state]
    new_records = {
        entry.key: {
            "due_date": entry.due_date.isoformat(),
            "first_reminded": base_date.isoformat(),
        }
        for entry in pending
    }
    merged_state = {**state, **new_records}

    items = [
        Reminder(entry, (entry.due_date - base_date).days, entry.key in state).to_dict()
        for entry in due
        if include_reminded or entry.key not in state
    ]
    report = {
        "base_date": base_date.isoformat(),
        "within_days": within,
        "source": source,
        "dry_run": dry_run,
        "entries_read": len(entries),
        "error_count": len(errors),
        "due_count": len(due),
        "pending_count": len(pending),
        "already_reminded_count": len(due) - len(pending),
        "items": items,
        "errors": [error.to_dict() for error in errors],
    }
    return report, merged_state
