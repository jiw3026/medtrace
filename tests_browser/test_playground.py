"""End-to-end tests of playground/index.html in real browsers (Pyodide running the bundled medtrace wheel)."""
import json
import zipfile

import pytest
from conftest import ROOT, SITE, open_page, wait_ready

import medtrace
from medtrace import Auditor

EXPECTED_STRICT = {
    "Correct": "SUPPORTED",
    "Wrong number": "CONTRADICTED",
    "Converted unit": "SUPPORTED",
    "Wrong unit": "CONTRADICTED",
    "Future leakage": "CONTRADICTED",
    "Outdated value": "CONTRADICTED",
    "Other patient's value": "CONTRADICTED",
    "Records disagree": "CONFLICTING_EVIDENCE",
    "Trend": "SUPPORTED",
    "Report time missing": "INSUFFICIENT_EVIDENCE",
    "Missing evidence": "INSUFFICIENT_EVIDENCE",
    "Hedged statement": "NOT_VERIFIABLE",
    "Several claims": ["SUPPORTED", "CONTRADICTED", "CONTRADICTED"],
}


def statuses(page):
    return page.eval_on_selector_all("#results li.res", "els => els.map(e => e.dataset.status)")


def click_example(page, label):
    before = page.evaluate("window.MT.runs")
    page.get_by_role("button", name=label, exact=True).click()
    page.wait_for_function(f"() => window.MT.runs > {before}")


def run(page):
    before = page.evaluate("window.MT.runs")
    page.click("#run")
    page.wait_for_function(f"() => window.MT.runs > {before}")


def payload(page):
    """The exact inputs the page sent to the engine, rebuilt from the form."""
    return page.evaluate("""() => {
      const t = document.getElementById('claim').value.trim();
      const claims = t.startsWith('{') || t.startsWith('[') ? JSON.parse(t)
        : t.split('\\n').map(s => s.trim()).filter(Boolean).map((x, i) => ({claim_id: 'c' + (i + 1), kind: 'text', text: x}));
      return {claims: Array.isArray(claims) ? claims : [claims], records: JSON.parse(document.getElementById('records').value),
              as_of: document.getElementById('asof').value.trim() || null, policy: document.getElementById('policy').value};
    }""")


def cpython(p):
    rep = Auditor(availability_policy=p["policy"]).verify(p["claims"], p["records"], patient_id="P001", as_of=p["as_of"])
    return [r.status.value for r in rep]


def test_boot_version_bundle_and_network(page):
    mt = page.evaluate("window.MT")
    bundle = json.loads((SITE / "medtrace_bundle.json").read_text(encoding="utf-8"))
    assert mt["version"] == medtrace.__version__
    assert mt["sha256"] == bundle["sha256"] and mt["wheel"] == bundle["wheel"]
    assert bundle["wheel"] == f"medtrace-{medtrace.__version__}-py3-none-any.whl"
    assert medtrace.__version__ in page.text_content("#loadmsg")
    net = page.medtrace_net
    assert net.external == [], f"unexpected third-party requests: {net.external}"
    assert net.cdn and all(u.startswith("https://cdn.jsdelivr.net/pyodide/v0.27.2/full/") for u in net.cdn)
    assert not [m for m in page.medtrace_console if "Content Security Policy" in m or m.startswith("pageerror")]
    assert statuses(page) == ["SUPPORTED", "CONTRADICTED", "CONTRADICTED"]  # default: the "find the errors" example
    assert page.get_attribute("#examples button[data-i='0']", "aria-pressed") == "true"


def test_bundle_matches_the_built_wheel():
    """The bundle's files must be the wheel's files byte for byte (run after `python -m build`). The wheel's own
    sha256 can differ between build machines (zlib build); see scripts/check_bundle.py."""
    bundle = json.loads((SITE / "medtrace_bundle.json").read_text(encoding="utf-8"))
    whl = ROOT / "dist" / bundle["wheel"]
    if not whl.exists():
        pytest.skip("dist/ wheel not built")
    assert len(bundle["sha256"]) == 64
    with zipfile.ZipFile(whl) as z:
        files = {n: z.read(n).decode("utf-8") for n in z.namelist() if not n.endswith("/")}
    assert files == bundle["files"]


@pytest.mark.parametrize("label", list(EXPECTED_STRICT))
def test_every_example_matches_expected_and_cpython(page, label):
    click_example(page, label)
    exp = EXPECTED_STRICT[label]
    got = statuses(page)
    assert got == (exp if isinstance(exp, list) else [exp])
    assert got == cpython(payload(page)), "browser (Pyodide) and CPython disagree"
    assert page.is_enabled("#dljson") and page.is_enabled("#copy")


def test_multiple_claims_show_all_results_and_summary(page):
    click_example(page, "Several claims")
    assert page.locator("#results li.res").count() == 3
    assert page.text_content("#sumh") == "3 claims checked"
    assert page.text_content("#sumc") == "1 supported · 2 contradicted"
    texts = page.eval_on_selector_all("#results li.res .cl", "els => els.map(e => e.textContent)")
    assert texts == ["Potassium is 5.8 mmol/L", "Glucose is 99 mmol/L", "Lactate is 2.4 mmol/L"]
    assert page.eval_on_selector_all("tr.used", "els => els.map(e => e.dataset.id)") == ["r2"]
    page.click("#results li.res[data-i='1']")
    assert page.eval_on_selector_all("tr.used", "els => els.map(e => e.dataset.id)") == ["r5"]
    page.focus("#results li.res[data-i='2']")
    page.keyboard.press("Enter")
    assert page.get_attribute("#results li.res[data-i='2']", "aria-selected") == "true"


def test_structured_json_claims(page):
    page.fill("#claim", json.dumps([
        {"claim_id": "a", "concept": "potassium", "operator": "=", "value": 5.8, "unit": "mmol/L"},
        {"claim_id": "b", "concept": "glucose", "operator": ">", "value": 200, "unit": "mg/dL"}]))
    run(page)
    assert statuses(page) == ["SUPPORTED", "CONTRADICTED"] == cpython(payload(page))


def test_policy_switch_assume_vs_strict(page):
    click_example(page, "Report time missing")
    assert statuses(page) == ["INSUFFICIENT_EVIDENCE"]
    page.select_option("#policy", "assume")
    run(page)
    assert statuses(page) == ["SUPPORTED"]
    assert "AVAILABILITY_ASSUMED" in page.text_content("#results")
    page.select_option("#policy", "strict")
    run(page)
    assert statuses(page) == ["INSUFFICIENT_EVIDENCE"]


@pytest.mark.parametrize("field,value,needle", [
    ("#claim", "", "Enter at least one claim"),
    ("#claim", "[{\"concept\": ", "Claim JSON is invalid"),
    ("#claim", "[1, 2]", "Each claim must be a JSON object"),
    ("#claim", "[]", "The claim list is empty"),
    ("#records", "{oops", "Records JSON is invalid"),
    ("#records", "{\"a\": 1}", "Records must be a JSON array"),
    ("#records", "", "Records are empty"),
    ("#asof", "yesterday", "Error"),
])
def test_bad_input_clears_previous_results(page, field, value, needle):
    click_example(page, "Several claims")
    assert page.locator("#results li.res").count() == 3
    if field == "#records":
        page.click("summary:has-text('Edit records')")
    page.fill(field, value)
    run(page)
    assert needle in page.text_content("#msg")
    assert page.locator("#results li.res").count() == 0
    assert page.locator("tr.used").count() == 0
    for b in ("#dljson", "#dlhtml", "#copy"):
        assert page.is_disabled(b)
    assert page.text_content("#sumh") == "No results"


def test_editing_marks_results_stale_and_reset_restores(page):
    click_example(page, "Wrong number")
    page.fill("#claim", "Potassium is 4.1 mmol/L")
    assert "press Verify" in page.text_content("#msg")
    assert page.is_disabled("#dljson") and page.is_disabled("#copy")
    page.select_option("#policy", "assume")
    page.click("summary:has-text('Edit records')")
    page.fill("#records", "[]")
    before = page.evaluate("window.MT.runs")
    page.click("#reset")
    page.wait_for_function(f"() => window.MT.runs > {before}")
    assert page.input_value("#claim") == "Potassium is 5.8 mmol/L\nGlucose is 99 mmol/L\nLactate is 2.4 mmol/L"
    assert page.input_value("#policy") == "strict"
    assert page.input_value("#asof") == "2026-01-01T12:00:00Z"
    assert len(json.loads(page.input_value("#records"))) == 10
    assert statuses(page) == ["SUPPORTED", "CONTRADICTED", "CONTRADICTED"]


def test_downloads(page, tmp_path):
    click_example(page, "Several claims")
    with page.expect_download() as d:
        page.click("#dljson")
    jpath = tmp_path / "r.json"
    d.value.save_as(jpath)
    assert d.value.suggested_filename == "medtrace-report.json"
    rep = json.loads(jpath.read_text(encoding="utf-8"))
    assert [r["status"] for r in rep["results"]] == ["SUPPORTED", "CONTRADICTED", "CONTRADICTED"]
    assert rep["metadata"]["medtrace_version"] == medtrace.__version__
    with page.expect_download() as d:
        page.click("#dlhtml")
    hpath = tmp_path / "r.html"
    d.value.save_as(hpath)
    html = hpath.read_text(encoding="utf-8")
    assert html.startswith("<!DOCTYPE html>") and "Content-Security-Policy" in html and "CONTRADICTED" in html


def test_copied_python_code_reproduces_results(page, tmp_path, monkeypatch):
    click_example(page, "Several claims")
    page.select_option("#policy", "assume")
    run(page)
    page.click("#copy")
    code = page.input_value("#code")
    if page.medtrace_net and page.context.browser.medtrace_name == "chromium":
        assert page.evaluate("navigator.clipboard.readText()") == code
        assert "copied" in page.text_content("#msg")
    assert f"pip install medtrace=={medtrace.__version__}" in code
    monkeypatch.chdir(tmp_path)
    ns = {}
    exec(compile(code, "playground_code.py", "exec"), ns)
    assert [r.status.value for r in ns["report"]] == statuses(page)
    assert (tmp_path / "medtrace-report.html").exists()


def test_output_is_escaped(page):
    page.fill("#claim", '<img src=x onerror="window.PWNED=1"> is 5 mmol/L')
    run(page)
    assert page.locator("#results img").count() == 0
    assert page.evaluate("window.PWNED") is None
    assert "<img" in page.text_content("#results")


def test_cdn_failure_shows_clear_error(browser, site_url):
    pg = open_page(browser, site_url, fail=("pyodide.js",))
    wait_ready(pg, timeout=60_000)
    assert pg.evaluate("window.MT.failed") is True
    msg = pg.text_content("#loadmsg")
    assert "Could not start the engine" in msg and "pip install medtrace" in msg
    assert pg.is_disabled("#run") and pg.text_content("#run") == "Engine unavailable"
    pg.context.close()


def test_missing_bundle_shows_clear_error(browser, site_url):
    pg = open_page(browser, site_url, fail=("medtrace_bundle.json",))
    wait_ready(pg)
    assert pg.evaluate("window.MT.failed") is True
    assert "Could not start the engine" in pg.text_content("#loadmsg")
    pg.context.close()


@pytest.mark.parametrize("vw,vh", [(375, 740), (320, 640)])
def test_mobile_layout(browser, site_url, vw, vh, tmp_path):
    pg = open_page(browser, site_url, viewport={"width": vw, "height": vh}, is_mobile=browser.medtrace_name != "firefox",
                   has_touch=True, device_scale_factor=2)
    wait_ready(pg)
    for label in ("Several claims", "Records disagree", "Report time missing"):
        click_example(pg, label)
        overflow = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert overflow <= 0, f"horizontal overflow {overflow}px at {vw}px for {label}"
        for box in pg.eval_on_selector_all("#results .st", "els => els.map(e => e.getBoundingClientRect().right)"):
            assert box <= vw
    res_top = pg.eval_on_selector("#results", "e => e.getBoundingClientRect().top")
    rec_top = pg.eval_on_selector("#rtable", "e => e.getBoundingClientRect().top")
    assert res_top < rec_top, "on phones the verdicts should come before the record table"
    out = ROOT / "tests_browser" / "screenshots"
    out.mkdir(exist_ok=True)
    pg.screenshot(path=str(out / f"mobile-{browser.medtrace_name}-{vw}.png"), full_page=True)
    pg.context.close()


def test_korean_ui_switch_keeps_engine_output(page):
    click_example(page, "Several claims")
    before = statuses(page)
    page.click(".lang button[data-lang='ko']")
    assert page.evaluate("document.documentElement.lang") == "ko"
    assert page.text_content("#claim-h") == "AI의 진술"
    assert page.text_content("#reset") == "초기화" and page.text_content("#run") == "검증"
    assert page.text_content("#sumh") == "주장 3개 검증"
    assert page.text_content("#sumc") == "SUPPORTED 1 · CONTRADICTED 2"
    assert page.is_visible("#kohint") and "영어 또는 JSON" in page.text_content("#kohint")
    assert statuses(page) == before, "statuses must not depend on the UI language"
    assert page.get_attribute("#examples button[data-i='0']", "aria-pressed") == "true"
    assert page.text_content("#examples button[data-i='0']") == "여러 주장"
    page.fill("#claim", "")
    run(page)
    assert "주장을 하나 이상 입력하세요" in page.text_content("#msg")
    page.fill("#claim", "칼륨은 5.8 mmol/L입니다")
    run(page)
    assert statuses(page) == ["NOT_VERIFIABLE"] == cpython(payload(page)), "Korean sentences are not parsed and never count as verified"
    page.fill("#claim", "Potassium is 4.1 mmol/L")
    page.click(".lang button[data-lang='en']")
    assert "press Verify" in page.text_content("#msg") and page.is_disabled("#dljson"), "switching language must keep stale state"
    assert page.text_content("#claim-h") == "AI statements" and page.is_hidden("#kohint")


def test_language_choice_persists_and_follows_browser_locale(browser, site_url):
    pg = open_page(browser, site_url, locale="ko-KR")
    wait_ready(pg)
    assert pg.evaluate("document.documentElement.lang") == "ko"
    assert pg.text_content("#run") == "검증"
    assert "로컬로 실행 중" in pg.text_content("#loadmsg")
    pg.click(".lang button[data-lang='en']")
    pg.reload()
    wait_ready(pg)
    assert pg.evaluate("document.documentElement.lang") == "en"
    pg.goto(pg.url.split("?")[0] + "?lang=ko")
    wait_ready(pg)
    assert pg.text_content("#claim-h") == "AI의 진술"
    pg.context.close()
