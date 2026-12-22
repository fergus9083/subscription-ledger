"""三种输出样式：终端表格、JSON、Markdown。"""

from __future__ import annotations

import json
import unicodedata

HEADERS = ("名称", "到期日", "周期", "剩余天数", "标签", "备注")


def display_width(text: str) -> int:
    """按字符在终端里的占位宽度算列宽，中文算两格。"""
    return sum(2 if unicodedata.east_asian_width(char) in ("W", "F") else 1 for char in text)


def _pad(text: str, width: int) -> str:
    return text + " " * max(0, width - display_width(text))


def _days_text(days_left: int) -> str:
    if days_left < 0:
        return f"逾期 {-days_left} 天"
    if days_left == 0:
        return "今天"
    return f"{days_left} 天"


def _rows(report: dict) -> list[tuple[str, ...]]:
    return [
        (
            item["name"],
            item["due_date"],
            item["cycle"],
            _days_text(item["days_left"]),
            "、".join(item["tags"]),
            item["note"],
        )
        for item in report["items"]
    ]


def _error_lines(report: dict) -> list[str]:
    lines: list[str] = []
    if not report["errors"]:
        return lines
    lines.append(f"有 {report['error_count']} 条没读进来：")
    for error in report["errors"]:
        label = error["name"] or "无名称"
        lines.append(f"- 第 {error['index']} 条（{label}）：{error['reason']}")
    return lines


def _summary(report: dict) -> str:
    tail = "这次没改提醒记录。" if report["dry_run"] else "新提醒已记进状态文件。"
    return (
        f"读取 {report['entries_read']} 条，窗口内 {report['due_count']} 条，"
        f"待提醒 {report['pending_count']} 条，已记过 {report['already_reminded_count']} 条。{tail}"
    )


def render_table(report: dict) -> str:
    rows = _rows(report)
    widths = [display_width(header) for header in HEADERS]
    for row in rows:
        for pos, cell in enumerate(row):
            widths[pos] = max(widths[pos], display_width(cell))

    lines = [" | ".join(_pad(header, widths[pos]) for pos, header in enumerate(HEADERS))]
    lines.append("-+-".join("-" * width for width in widths))
    if rows:
        for row in rows:
            lines.append(" | ".join(_pad(cell, widths[pos]) for pos, cell in enumerate(row)))
    else:
        lines.append("没有需要提醒的条目。")
    lines.append("")
    lines.append(_summary(report))
    errors = _error_lines(report)
    if errors:
        lines.append("")
        lines.extend(errors)
    return "\n".join(lines)


def render_json(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)


def _md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_markdown(report: dict) -> str:
    lines = [
        "# 订阅到期提醒",
        "",
        f"基准日期：{report['base_date']} · 到期窗口：{report['within_days']} 天",
        "",
        "| " + " | ".join(HEADERS) + " |",
        "| " + " | ".join("---" for _ in HEADERS) + " |",
    ]
    rows = _rows(report)
    if rows:
        for row in rows:
            lines.append("| " + " | ".join(_md_cell(cell) for cell in row) + " |")
    else:
        lines.append("| 没有需要提醒的条目。 | " + " | ".join("" for _ in HEADERS[1:]) + " |")
    lines.append("")
    lines.append(_summary(report))
    errors = _error_lines(report)
    if errors:
        lines.append("")
        lines.extend(errors)
    return "\n".join(lines)


RENDERERS = {
    "table": render_table,
    "json": render_json,
    "markdown": render_markdown,
}


def render(report: dict, fmt: str) -> str:
    return RENDERERS[fmt](report)
