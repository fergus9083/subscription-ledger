"""命令行入口：ledger 查自己的台账，demo 用随仓示例离线跑一遍。"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

from .core import build_report
from .loader import LedgerError, load_entries, parse_iso_date
from .render import RENDERERS, render
from .state import StateError, load_state, save_state

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEMO_DATE = "2026-12-22"
DEMO_LEDGER = "examples/ledger.json"
DEFAULT_STATE = "state/reminders.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="subscription-ledger", description="整理本地订阅到期台账")
    sub = parser.add_subparsers(dest="command", required=True)

    ledger = sub.add_parser("ledger", help="读本地台账并算待提醒项")
    ledger.add_argument("--input", required=True, help="台账文件（.json 或 .csv）")
    ledger.add_argument("--date", help="基准日期 YYYY-MM-DD，默认今天")
    ledger.add_argument("--within", type=int, default=30, help="到期窗口天数，默认 30")
    ledger.add_argument("--format", choices=sorted(RENDERERS), default="table", help="输出样式")
    ledger.add_argument("--state", default=DEFAULT_STATE, help="提醒记录文件位置")
    ledger.add_argument("--commit", action="store_true", help="把新提醒写进状态文件")
    ledger.add_argument("--dry-run", action="store_true", help="只算不写（默认就是如此）")
    ledger.add_argument("--all", action="store_true", help="连已记过的到期条目也一起列出来")

    demo = sub.add_parser("demo", help="用随仓合成示例离线演示，不写状态")
    demo.add_argument("--format", choices=sorted(RENDERERS), default="table", help="输出样式")
    demo.add_argument("--within", type=int, default=30, help="到期窗口天数，默认 30")
    demo.add_argument("--all", action="store_true", help="连已记过的到期条目也一起列出来")
    return parser


def _run(
    args: argparse.Namespace,
    *,
    input_path: Path,
    source: str,
    base_date: dt.date,
    state_path: Path | None,
) -> int:
    commit = getattr(args, "commit", False)
    if args.within < 0:
        print("出错：--within 不能是负数", file=sys.stderr)
        return 1
    if commit and getattr(args, "dry_run", False):
        print("出错：--commit 和 --dry-run 不能一起用", file=sys.stderr)
        return 1

    dry_run = not commit
    try:
        entries, errors = load_entries(input_path)
        state = load_state(state_path) if state_path is not None else {}
        report, merged_state = build_report(
            entries,
            errors,
            base_date=base_date,
            within=args.within,
            source=source,
            dry_run=dry_run,
            state=state,
            include_reminded=args.all,
        )
        if commit and state_path is not None and len(merged_state) != len(state):
            save_state(state_path, merged_state)
    except (LedgerError, StateError, ValueError) as exc:
        print(f"出错：{exc}", file=sys.stderr)
        return 1

    for error in errors:
        label = error.name or "无名称"
        print(f"跳过第 {error.index} 条（{label}）：{error.reason}", file=sys.stderr)

    print(render(report, args.format))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "demo":
        return _run(
            args,
            input_path=PROJECT_ROOT / DEMO_LEDGER,
            source=DEMO_LEDGER,
            base_date=parse_iso_date(DEMO_DATE),
            state_path=None,
        )

    try:
        base_date = parse_iso_date(args.date) if args.date else dt.date.today()
    except ValueError as exc:
        print(f"出错：{exc}", file=sys.stderr)
        return 1
    return _run(
        args,
        input_path=Path(args.input),
        source=args.input,
        base_date=base_date,
        state_path=Path(args.state),
    )
