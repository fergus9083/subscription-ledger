"""提醒记录：同目录临时文件加 os.replace 原子落盘。"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

SCHEMA_VERSION = 1


class StateError(Exception):
    """状态文件损坏或版本不认识时使用。"""


def load_state(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StateError(f"读不了状态文件：{exc}") from None
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        raise StateError("状态文件格式不对或版本不认识")
    reminders = data.get("reminders")
    if not isinstance(reminders, dict):
        raise StateError("状态文件缺少 reminders 对象")
    for key, record in reminders.items():
        if not isinstance(key, str) or not isinstance(record, dict):
            raise StateError("状态文件里有坏记录")
    return reminders


def save_state(path: Path, reminders: dict[str, dict[str, str]]) -> None:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "reminders": {key: reminders[key] for key in sorted(reminders)},
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".subledger-",
            suffix=".tmp",
            delete=False,
        )
        temp_path = Path(handle.name)
        try:
            with handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, path)
        except BaseException:
            temp_path.unlink(missing_ok=True)
            raise
    except OSError as exc:
        raise StateError(f"写不了状态文件：{exc}") from None
