---
title: MedTrace Playground
emoji: 🧪
colorFrom: red
colorTo: gray
sdk: static
app_file: index.html
pinned: false
license: apache-2.0
short_description: Check AI clinical claims against lab records in the browser
---

# MedTrace Playground

A static page that runs the real `medtrace` package **inside the visitor's browser** with
[Pyodide](https://pyodide.org). No server, no account, no API key, and nothing the visitor types is uploaded.
Synthetic data only — the page tells visitors not to paste real patient data.

* `index.html` – the page. Its only third-party request is the Python runtime (Pyodide v0.27.2 from
  cdn.jsdelivr.net); a Content-Security-Policy blocks every other outside connection, so input cannot leave the tab.
  No web fonts, analytics or cookies.
* `medtrace_bundle.json` – every file of the released wheel, unchanged, plus the wheel's sha256 (shown on the page).
* `build_bundle.py` – regenerates the bundle: `python playground/build_bundle.py dist/medtrace-X.Y.Z-py3-none-any.whl`.
  For a release, use the `medtrace_bundle.json` attached to the GitHub Release: it is built from the published wheel.
* `record_demo.py` – records `docs/assets/playground-demo.gif` from the real page.

Features: opens on a "find the errors" example (three AI statements, two wrong); several claims at once (one
sentence per line or JSON), all results with a summary, deciding records highlighted, strict availability policy by
default, English/한국어 interface (`?lang=ko`; only the interface is translated — claims are parsed in English or
given as JSON, and Korean sentences are reported NOT_VERIFIABLE), Reset, JSON/HTML report download, and "Copy Python code" that
reproduces the run with `pip install medtrace`. Browser tests: `python -m pytest tests_browser` (see
`tests_browser/conftest.py`; CI runs Chromium, Firefox and WebKit).

The online page needs the internet once to download Pyodide (~13 MB, cached afterwards). The `medtrace` library
itself needs no network at all.

## Deploy as a Hugging Face Space (static, free)

1. Create a Space `jiw3026/MedTrace` with SDK **Static HTML**.
2. Upload `README.md` (this file, including the YAML header), `index.html` and `medtrace_bundle.json`.
3. After each release, rebuild the bundle from the released wheel and upload it again.

The same three files also work on GitHub Pages or any static host.
