"""Fixtures for the Playground browser tests (not part of the default `pytest` run).

Run:  python -m pytest tests_browser -v
Env:
  MEDTRACE_PYODIDE_DIR  directory with the Pyodide 0.27.2 "full" files (pyodide.js, pyodide.asm.*, python_stdlib.zip,
                        pyodide-lock.json). When set, requests to the jsDelivr CDN are answered from it, so the tests
                        run without internet. `npm pack pyodide@0.27.2` gives these files under package/.
  MEDTRACE_BROWSERS     comma list of chromium,firefox,webkit (default: all three; unavailable ones are skipped).
  MEDTRACE_CHROME       path to a Chrome/Chromium binary to use instead of Playwright's bundled Chromium.
  MEDTRACE_REQUIRE_BROWSERS=1  fail (instead of skip) when a requested browser cannot start - set in CI.
"""
import functools
import http.server
import mimetypes
import os
import threading
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "playground"
CDN = "https://cdn.jsdelivr.net/pyodide/v0.27.2/full/"
mimetypes.add_type("application/wasm", ".wasm")


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@pytest.fixture(scope="session")
def site_url():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(SITE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


@pytest.fixture(scope="session")
def playwright_obj():
    with pw.sync_playwright() as p:
        yield p


def _launch(p, name):
    if name == "chromium":
        exe = os.environ.get("MEDTRACE_CHROME")
        return p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()
    return getattr(p, name).launch()


BROWSERS = [b.strip() for b in os.environ.get("MEDTRACE_BROWSERS", "chromium,firefox,webkit").split(",") if b.strip()]


@pytest.fixture(scope="session", params=BROWSERS)
def browser(request, playwright_obj):
    try:
        b = _launch(playwright_obj, request.param)
    except Exception as exc:  # browser binary not installed in this environment
        msg = f"{request.param} not available: {str(exc).splitlines()[0][:160]}"
        if os.environ.get("MEDTRACE_REQUIRE_BROWSERS") == "1":
            pytest.fail(msg + " (MEDTRACE_REQUIRE_BROWSERS=1: browsers must run, not skip)")
        pytest.skip(msg)
    b.medtrace_name = request.param
    yield b
    b.close()


class Net:
    """Routes every request: local site passes, the Pyodide CDN is served from disk (if configured), anything else is
    recorded and blocked. `fail` makes chosen URLs fail to simulate a blocked network."""

    def __init__(self, site_url):
        self.site_url = site_url
        self.local = Path(os.environ["MEDTRACE_PYODIDE_DIR"]) if os.environ.get("MEDTRACE_PYODIDE_DIR") else None
        self.external = []
        self.cdn = []
        self.fail = ()

    def __call__(self, route):
        url = route.request.url
        if any(f in url for f in self.fail):
            return route.abort()
        if url.startswith(self.site_url):
            return route.continue_()
        if url.startswith(CDN):
            self.cdn.append(url)
            if self.local is None:
                return route.continue_()
            f = self.local / url[len(CDN):].split("?")[0]
            if not f.is_file():
                return route.fulfill(status=404, body="")
            ct = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
            return route.fulfill(status=200, body=f.read_bytes(),
                                 headers={"content-type": ct, "access-control-allow-origin": "*"})
        self.external.append(url)
        return route.abort()


def open_page(browser, site_url, fail=(), **ctx):
    perms = ["clipboard-read", "clipboard-write"] if browser.medtrace_name == "chromium" else []
    context = browser.new_context(accept_downloads=True, permissions=perms, **ctx)
    page = context.new_page()
    net = Net(site_url)
    net.fail = fail
    page.medtrace_net = net
    page.medtrace_console = []
    page.on("console", lambda m: page.medtrace_console.append(f"{m.type}: {m.text}"))
    page.on("pageerror", lambda e: page.medtrace_console.append(f"pageerror: {e}"))
    page.route("**/*", net)
    page.goto(site_url + "index.html")
    return page


def wait_ready(page, timeout=180_000):
    page.wait_for_function("() => window.MT && (window.MT.ready || window.MT.failed)", timeout=timeout)


@pytest.fixture
def page(browser, site_url):
    pg = open_page(browser, site_url)
    wait_ready(pg)
    assert pg.evaluate("window.MT.ready"), pg.text_content("#loadmsg")
    yield pg
    pg.context.close()
