"""Check a `promptfoo eval -o results.json` run of promptfooconfig.yaml against the expected pass/fail per test.

Used by CI to prove the MedTrace assertion works through the real Promptfoo CLI, not only when called directly.
Usage: python check_results.py results.json
"""
import json
import sys

EXPECTED = {
    "correct answer": True,
    "numeric hallucination": False,
    "outdated value": False,
    "structured claims from an extractor": True,
}


def rows(obj):
    if isinstance(obj, dict):
        if "success" in obj and ("testCase" in obj or "vars" in obj):
            yield obj
        for v in obj.values():
            yield from rows(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from rows(v)


def description(row):
    tc = row.get("testCase") or {}
    return tc.get("description") or row.get("description")


def main(path):
    data = json.load(open(path, encoding="utf-8"))
    got = {}
    for r in rows(data):
        d = description(r)
        if d in EXPECTED:
            got[d] = bool(r["success"])
    problems = [f"{d}: missing from results" for d in EXPECTED if d not in got]
    problems += [f"{d}: expected {'pass' if e else 'fail'}, got {'pass' if got[d] else 'fail'}"
                 for d, e in EXPECTED.items() if d in got and got[d] != e]
    for d in EXPECTED:
        print(f"{'OK ' if d in got and got[d] == EXPECTED[d] else 'BAD'} {d}: {got.get(d)}")
    if problems:
        print("\n".join(problems))
        return 1
    print(f"promptfoo CLI run matches expectations ({len(EXPECTED)} tests)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
