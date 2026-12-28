# left-open

[![CI](https://github.com/rcortez056-spec/left-open/actions/workflows/ci.yml/badge.svg)](https://github.com/rcortez056-spec/left-open/actions/workflows/ci.yml)

An agent holds a room, drafts an invoice, locks a record, then crashes. What is still hanging?

left-open reads the run log and lists everything that was opened and never closed, newest first, which is the order to clean it up in. Python 3.10+, standard library only. It reads files and runs nothing.

**[Go ahead, crash my agent](https://rcortez056-spec.github.io/left-open/)**: a live demo where you pull the plug mid-task and watch what is left open. It runs the same Python in your browser.

## Try it

```
pip install .
left-open examples/crashed-run.jsonl --rules examples/rules.json
```

Real output:

```
3 left open, close in this order:
  1. unlock_record  cust-9   opened by lock_record on line 5  [no result logged, check whether it happened]
  2. cancel_invoice  INV-55   opened by create_draft_invoice on line 4
  3. release_hold  H-102   opened by hold_room on line 2
```

## The rules

You say which tool opens something, which tool or tools close it, and the field that identifies it.

```json
{ "open": "create_draft_invoice", "close": ["cancel_invoice", "send_invoice"], "id": "invoice_id" }
```

The first name under `close` is the one suggested in the report.

## The log

One tool call per line, as JSON:

```json
{"tool": "hold_room", "args": {"room": "A"}, "ok": true, "result": {"hold_id": "H-102"}}
```

| In the log | Counts as |
| --- | --- |
| Open call with `"ok": true` | Open |
| Open call with `"ok": false` | Nothing was opened |
| Open call with no `ok` | Unknown: listed, so you can check |
| Close call with `"ok": true` and the same id | Closed |
| Close call that failed or has no result | Still open |

The id is looked up in `result` then `args` for an open, and in `args` then `result` for a close. A half-written line is skipped and noted.

Exit codes: `0` nothing left open, `1` something left open, `2` the input could not be read. `--json` prints the same report as JSON.

## Honest limits

- It only knows what the log and your rules say. It does not check the real system.
- It does not close anything. It tells you what to close.
- A tool that is not in your rules is ignored.

## Tests

```
python -m unittest discover -s tests -t .
```

## License

MIT
