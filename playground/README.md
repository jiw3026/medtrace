---
title: MedTrace Playground
emoji: 🧪
colorFrom: red
colorTo: gray
sdk: static
app_file: index.html
pinned: false
license: apache-2.0
short_description: Check AI clinical statements against lab records in your browser
---

# MedTrace Playground

A static page that runs the real `medtrace` package **inside the visitor's browser** with
[Pyodide](https://pyodide.org). No server, no account, no API key, and nothing the visitor types is uploaded.
Synthetic data only — the page tells visitors not to paste real patient data.

* `index.html` – the page (Pyodide from cdn.jsdelivr.net, pinned to v0.27.2).
* `medtrace_bundle.json` – every file of the released wheel, unchanged, plus the wheel's sha256 (shown on the page).
* `build_bundle.py` – regenerates the bundle: `python playground/build_bundle.py dist/medtrace-X.Y.Z-py3-none-any.whl`.

## Deploy as a Hugging Face Space (static, free)

1. Create a Space `jiw3026/MedTrace` with SDK **Static HTML**.
2. Upload `README.md` (this file, including the YAML header), `index.html` and `medtrace_bundle.json`.
3. After each release, rebuild the bundle from the released wheel and upload it again.

The same three files also work on GitHub Pages or any static host.
