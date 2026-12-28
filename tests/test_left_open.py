import contextlib
import io
import json
import os
import tempfile
import unittest

from left_open import check, parse_log, parse_rules
from left_open.cli import main

RULES = parse_rules('[{"open": "hold", "close": ["release", "confirm"], "id": "id"}]')


def run(*calls):
    return check(parse_log("\n".join(json.dumps(c) for c in calls)), RULES)


def hold(key, ok=True):
    return {"tool": "hold", "ok": ok, "result": {"id": key}}


def close(key, ok=True, tool="release"):
    return {"tool": tool, "ok": ok, "args": {"id": key}}


def keys(report):
    return [item.key for item in report.left_open]


class CheckTests(unittest.TestCase):
    def test_closed_things_are_not_listed(self):
        self.assertEqual(keys(run(hold("a"), close("a"))), [])
        self.assertEqual(keys(run(hold("a"), close("a", tool="confirm"))), [])

    def test_newest_comes_first(self):
        self.assertEqual(keys(run(hold("a"), hold("b"), hold("c"), close("b"))), ["c", "a"])

    def test_failed_open_opened_nothing(self):
        self.assertEqual(keys(run(hold("a", ok=False))), [])

    def test_failed_close_leaves_it_open(self):
        report = run(hold("a"), close("a", ok=False))
        self.assertEqual(keys(report), ["a"])
        self.assertIn("failed", report.notes[0])

    def test_missing_result_is_unknown(self):
        report = run({"tool": "hold", "args": {"id": "a"}})
        self.assertEqual([(i.key, i.state) for i in report.left_open], [("a", "unknown")])
        report = run(hold("b"), {"tool": "release", "args": {"id": "b"}})
        self.assertEqual(keys(report), ["b"])

    def test_close_with_wrong_id_is_noted(self):
        report = run(hold("a"), close("zzz"))
        self.assertEqual(keys(report), ["a"])
        self.assertIn("did not match", report.notes[0])

    def test_closing_twice_is_noted(self):
        report = run(hold("a"), close("a"), close("a"))
        self.assertEqual(keys(report), [])
        self.assertEqual(len(report.notes), 1)

    def test_open_without_id_is_still_listed(self):
        report = run({"tool": "hold", "ok": True})
        self.assertEqual(keys(report), [None])
        self.assertTrue(report.notes)

    def test_half_written_last_line(self):
        report = check(parse_log(json.dumps(hold("a")) + '\n{"tool": "rel'), RULES)
        self.assertEqual(keys(report), ["a"])
        self.assertIn("line 2", report.notes[0])

    def test_line_without_tool_is_an_error(self):
        with self.assertRaises(ValueError):
            parse_log('{"ok": true}')

    def test_bad_rules(self):
        for text in ("[]", "{}", '[{"open": "a"}]', '[{"open": "a", "close": "b"}]',
                     '[{"open": "a", "close": "b", "id": "x"}, {"open": "a", "close": "c", "id": "x"}]'):
            with self.assertRaises(ValueError, msg=text):
                parse_rules(text)


class CliTests(unittest.TestCase):
    def call(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue()

    def test_examples(self):
        code, out = self.call("examples/crashed-run.jsonl", "--rules", "examples/rules.json")
        self.assertEqual(code, 1)
        self.assertIn("3 left open", out)
        self.assertEqual(self.call("examples/clean-run.jsonl", "--rules", "examples/rules.json")[0], 0)

    def test_json_and_errors(self):
        code, out = self.call("examples/crashed-run.jsonl", "--rules", "examples/rules.json", "--json")
        self.assertEqual([i["key"] for i in json.loads(out)["left_open"]], ["cust-9", "INV-55", "H-102"])
        self.assertEqual(self.call("nope.jsonl", "--rules", "examples/rules.json")[0], 2)
        with tempfile.TemporaryDirectory() as folder:
            bad = os.path.join(folder, "rules.json")
            with open(bad, "w", encoding="utf-8") as handle:
                handle.write("{nope")
            self.assertEqual(self.call("examples/clean-run.jsonl", "--rules", bad)[0], 2)


if __name__ == "__main__":
    unittest.main()
