"""Command line: left-open run.jsonl --rules rules.json"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .core import Report, check, parse_log, parse_rules


def format_text(report: Report) -> str:
    count = len(report.left_open)
    lines = [f"{count} left open" + (", close in this order:" if count else "")]
    for number, item in enumerate(report.left_open, start=1):
        key = item.key if item.key is not None else "(no id)"
        maybe = "  [no result logged, check whether it happened]" if item.state == "unknown" else ""
        lines.append(f"  {number}. {item.close_with}  {key}   opened by {item.tool} on line {item.line}{maybe}")
    if report.notes:
        lines.append("notes:")
        lines.extend(f"  {note}" for note in report.notes)
    return "\n".join(lines)


def _read(path: str) -> str:
    with open(path, encoding="utf-8-sig", errors="replace") as handle:
        return handle.read()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="left-open",
        description="List what an agent run opened and never closed. Reads files only; runs nothing.",
        epilog="exit codes: 0 nothing left open, 1 something left open, 2 could not read the input",
    )
    parser.add_argument("log", help="run log, one JSON tool call per line")
    parser.add_argument("--rules", required=True, help="JSON file that pairs each open tool with its close tool")
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--version", action="version", version=f"left-open {__version__}")
    args = parser.parse_args(argv)
    try:
        report = check(parse_log(_read(args.log)), parse_rules(_read(args.rules)))
    except (OSError, ValueError) as error:
        print(f"left-open: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"left_open": [i.to_dict() for i in report.left_open], "notes": report.notes}, indent=2))
    else:
        print(format_text(report))
    return 1 if report.left_open else 0
