"""Record docs/assets/playground-demo.gif from the real Playground (real engine, no mock-ups).

python playground/record_demo.py   (needs playwright + a Chromium; ffmpeg on PATH)
Env: MEDTRACE_PYODIDE_DIR (serve Pyodide from disk), MEDTRACE_CHROME (browser binary).
"""
import functools
import http.server
import mimetypes
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CDN = "https://cdn.jsdelivr.net/pyodide/v0.27.2/full/"
OUT = ROOT / "docs" / "assets" / "playground-demo.gif"
mimetypes.add_type("application/wasm", ".wasm")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "playground")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    local = Path(os.environ["MEDTRACE_PYODIDE_DIR"]) if os.environ.get("MEDTRACE_PYODIDE_DIR") else None

    def route(r):
        u = r.request.url
        if u.startswith(base):
            return r.continue_()
        if u.startswith(CDN):
            if local is None:
                return r.continue_()
            f = local / u[len(CDN):].split("?")[0]
            return r.fulfill(status=200, body=f.read_bytes(), headers={"content-type": mimetypes.guess_type(str(f))[0] or "application/octet-stream"})
        return r.abort()

    tmp = Path(tempfile.mkdtemp())
    frames = []
    with sync_playwright() as p:
        exe = os.environ.get("MEDTRACE_CHROME")
        b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()
        pg = b.new_page(viewport={"width": 1180, "height": 1240}, color_scheme="light", device_scale_factor=1)
        pg.route("**/*", route)
        pg.goto(base + "index.html")
        pg.wait_for_function("() => window.MT && window.MT.ready", timeout=180_000)

        def snap(hold):
            path = tmp / f"f{len(frames):03d}.png"
            pg.screenshot(path=str(path))
            frames.append((path, hold))

        def example(label, hold=1.8):
            n = pg.evaluate("window.MT.runs")
            pg.get_by_role("button", name=label, exact=True).click()
            pg.wait_for_function(f"() => window.MT.runs > {n}")
            pg.mouse.move(5, 5)
            snap(hold)

        snap(2.2)
        for label in ("Wrong number", "Converted unit", "Future leakage", "Other patient's value", "Records disagree"):
            example(label)
        example("Several claims", 2.2)
        pg.click("#results li.res[data-i='1']")
        snap(1.8)
        pg.click("#results li.res[data-i='2']")
        snap(1.8)
        pg.click("#dcode summary")
        pg.eval_on_selector("#dcode", "e => e.scrollIntoView({block: 'center'})")
        snap(2.6)
        b.close()
    srv.shutdown()
    concat = tmp / "list.txt"
    concat.write_text("".join(f"file '{f}'\nduration {h}\n" for f, h in frames) + f"file '{frames[-1][0]}'\n")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    vf = "fps=10,scale=760:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat), "-vf", vf, str(OUT)], check=True)
    still = OUT.with_name("playground-several-claims.png")
    shutil.copy(frames[6][0], still)
    shutil.rmtree(tmp)
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.2f} MB, {len(frames)} frames) and {still.name}")


if __name__ == "__main__":
    sys.exit(main())
