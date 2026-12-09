# Playground browser test report — v0.1.0

Tests: [`tests_browser/test_playground.py`](../tests_browser/test_playground.py) (Playwright). Run with
`python -m pytest tests_browser -v`. CI job `browser` runs them in Chromium, Firefox and WebKit on every push.

## Where they were run

| browser | where | result |
|---|---|---|
| Chromium (Chrome for Testing 158, headless) | developer container, 2026-12-09, release-candidate bundle | **36 passed, 0 failed** |
| Firefox | developer container | **not run** — Playwright's browser download and the distribution package are not available there; runs in CI |
| WebKit (Safari engine) | developer container | **not run** — same reason; runs in CI |
| Real iPhone / Android devices | — | **not run**; phone layouts were tested with Chromium mobile emulation (375 × 740 and 320 × 640, touch, DPR 2). The owner checks a real phone after deploying the Space |
| Real CDN (cdn.jsdelivr.net) | CI | in the container the CDN was blocked, so the identical Pyodide 0.27.2 files (from the official `pyodide` npm package) were served from disk at the same URLs; CI uses the real CDN |

## What is tested (36 tests per browser)

| area | tests | checks |
|---|---|---|
| Startup | 1 | Pyodide loads, medtrace imports from the bundle; version and wheel sha256 shown and equal to the package/bundle; **no request to any host except the page and the Pyodide CDN**; no CSP violations or page errors; the default "find the errors" example runs (1 supported, 2 contradicted) |
| Bundle integrity | 1 | the bundle's 22 files are byte-identical to the built wheel, and its sha256 equals the wheel's |
| Every built-in example | 13 | expected status per example (strict policy), **and the same statuses as CPython** for the exact same input |
| Several claims | 1 | 3 results listed with summary "1 supported · 2 contradicted"; clicking / keyboard selection changes the highlighted deciding record |
| Structured JSON claims | 1 | JSON array input; agrees with CPython |
| Policy switch | 1 | strict → INSUFFICIENT_EVIDENCE, assume → SUPPORTED with `AVAILABILITY_ASSUMED`, back to strict |
| Bad input | 8 | empty claim, invalid claim JSON, non-object claims, empty list, invalid / non-array / empty records, invalid `as_of`: error shown, **previous results, highlights and downloads removed** |
| Edit and reset | 1 | editing marks results stale and disables downloads; Reset restores records, claim, `as_of` and strict policy |
| Downloads | 1 | JSON report parses and has the right statuses and version; HTML report is a complete page with its CSP |
| Copy Python code | 1 | clipboard holds the code; the code is **executed** and reproduces the page's statuses |
| Escaping | 1 | an `<img onerror>` claim is shown as text, no element or script is created |
| Runtime download blocked | 1 | clear message naming the CDN and `pip install medtrace`; Verify disabled |
| Bundle missing | 1 | clear message; engine not started |
| Language | 2 | English ↔ 한국어 switch translates the interface only: statuses, counts and engine output unchanged and equal to CPython; a Korean sentence is NOT_VERIFIABLE; stale state survives switching; browser locale `ko-KR`, `?lang=ko` and the saved choice select the language |
| Phone layout | 2 | at 375 px and 320 px: no horizontal page overflow, long statuses ("INSUFFICIENT EVIDENCE", "CONFLICTING EVIDENCE") fit, verdicts appear before the record table; screenshots saved |

## Issues found and fixed during this testing

* With several claims only the first result was displayed (reported by the owner's review; confirmed and fixed).
* Invalid input left the previous successful result on screen; non-array records JSON was silently treated as an
  empty record list (which would give INSUFFICIENT_EVIDENCE instead of an error).
* The page loaded Google Fonts (a third-party request); removed, and a Content-Security-Policy now limits all
  connections to the page itself and the Pyodide CDN.
* In the desktop demo recording the verdicts were below the fold; the policy label was truncated.

## CI gate

In CI, `MEDTRACE_REQUIRE_BROWSERS=1` turns "browser could not start" into a failure, and
`tests_browser/check_junit.py` fails the job unless Chromium, Firefox and WebKit each passed the same non-zero number
of tests with nothing skipped. A run where a browser is silently skipped therefore cannot be green.

## Privacy

The page has no analytics, cookies, web fonts or server. The CSP (`connect-src 'self' https://cdn.jsdelivr.net`)
prevents scripts from sending input elsewhere; the test suite fails if any other host is requested.
