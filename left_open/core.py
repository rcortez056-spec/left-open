"""Match every "open" call in a run log with the call that closed it."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Item:
    """One thing that is still open."""

    tool: str
    key: str | None
    line: int
    state: str  # "open": the call worked. "unknown": the log has no result for it.
    close_with: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Report:
    left_open: list = field(default_factory=list)  # newest first: the order to close them in
    notes: list = field(default_factory=list)


def parse_rules(text: str) -> list:
    """Read [{"open": name, "close": name or [names], "id": field}, ...]."""
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("pairs")
    if not isinstance(data, list) or not data:
        raise ValueError("rules need a non-empty list of pairs")
    rules, seen = [], set()
    for number, pair in enumerate(data, start=1):
        if not isinstance(pair, dict):
            raise ValueError(f"pair {number} is not an object")
        opener, closers, key = pair.get("open"), pair.get("close"), pair.get("id")
        if isinstance(closers, str):
            closers = [closers]
        if not (isinstance(opener, str) and opener):
            raise ValueError(f'pair {number} needs "open"')
        if not (isinstance(closers, list) and closers and all(isinstance(c, str) and c for c in closers)):
            raise ValueError(f'pair {number} needs "close"')
        if not (isinstance(key, str) and key):
            raise ValueError(f'pair {number} needs "id"')
        if opener in seen:
            raise ValueError(f'"{opener}" is listed as "open" twice')
        seen.add(opener)
        rules.append({"open": opener, "close": closers, "id": key})
    return rules


def parse_log(text: str) -> list:
    """Read JSON Lines: one tool call per line. Returns (line number, call) pairs."""
    calls = []
    for number, line in enumerate(text.split("\n"), start=1):
        if not line.strip():
            continue
        try:
            call = json.loads(line)
        except json.JSONDecodeError:
            # A run that crashed can leave half a last line behind.
            calls.append((number, None))
            continue
        if not isinstance(call, dict) or not isinstance(call.get("tool"), str):
            raise ValueError(f'line {number} has no "tool" name')
        calls.append((number, call))
    return calls


def _find_id(call: dict, key: str, order: tuple) -> str | None:
    for part in order:
        source = call.get(part)
        if isinstance(source, dict):
            value = source.get(key)
            if isinstance(value, (str, int)) and not isinstance(value, bool) and value != "":
                return str(value)
    return None


def check(calls: list, rules: list) -> Report:
    """Walk the calls in order, keeping a stack of what is still open."""
    openers = {rule["open"]: rule for rule in rules}
    report, stack = Report(), []
    for line, call in calls:
        if call is None:
            report.notes.append(f"line {line}: not valid JSON, skipped")
            continue
        tool, ok = call["tool"], call.get("ok")
        for rule in rules:
            if tool not in rule["close"]:
                continue
            key = _find_id(call, rule["id"], ("args", "result"))
            match = next(
                (i for i in range(len(stack) - 1, -1, -1)
                 if stack[i][0] is rule and key is not None and stack[i][1].key == key),
                None,
            )
            if match is not None:
                if ok is True:
                    del stack[match]
                else:
                    why = "failed" if ok is False else "has no result"
                    report.notes.append(f"line {line}: {tool} {why}, so {key} still counts as open")
                break
        else:
            if any(tool in rule["close"] for rule in rules):
                report.notes.append(f"line {line}: {tool} did not match anything that was open")
        rule = openers.get(tool)
        if rule is None or ok is False:
            continue
        key = _find_id(call, rule["id"], ("result", "args"))
        if key is None:
            report.notes.append(f'line {line}: {tool} has no "{rule["id"]}", so nothing can be matched to it')
        state = "open" if ok is True else "unknown"
        stack.append((rule, Item(tool, key, line, state, rule["close"][0])))
    report.left_open = [item for _, item in reversed(stack)]
    return report
