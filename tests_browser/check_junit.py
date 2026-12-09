"""CI gate: every listed browser ran the same, non-zero number of Playground tests; none skipped, failed or errored.

python tests_browser/check_junit.py browser-junit.xml chromium firefox webkit
"""
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter


def main(path, browsers):
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    ran, bad = Counter(), []
    for c in cases:
        m = re.search(r"\[(chromium|firefox|webkit)(?:-|\])", c.get("name", ""))
        who = m.group(1) if m else "browser-independent"
        outcome = next((child.tag for child in c if child.tag in ("skipped", "failure", "error")), "passed")
        if outcome != "passed":
            bad.append(f"{c.get('name')}: {outcome}")
        else:
            ran[who] += 1
    counts = {b: ran[b] for b in browsers}
    print("passed per browser:", counts, "| browser-independent:", ran["browser-independent"])
    problems = bad[:]
    if any(n == 0 for n in counts.values()):
        problems.append(f"a browser ran no tests: {counts}")
    if len(set(counts.values())) != 1:
        problems.append(f"browsers ran different numbers of tests: {counts}")
    for p in problems:
        print("PROBLEM", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
