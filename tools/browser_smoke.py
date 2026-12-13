"""Read-only Chromium checks for the offline report, using synthetic data only."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HOSTILE = '</script><script>window.reportPwned = true</script><img src=x onerror="window.reportPwned=true">'


def generate(*args):
    subprocess.run([sys.executable, str(ROOT / "fixmynetwork.py"), *map(str, args), "--no-open"],
                   check=True, timeout=45, cwd=ROOT)


def assert_isolated(page, errors, requests):
    assert not errors, errors
    assert not requests, requests
    assert not page.evaluate("Boolean(window.reportPwned)"), "Imported evidence executed as JavaScript"
    assert not page.locator("img[src=x]").count(), "Imported evidence became an HTML element"


def exercise(browser, tmp, screenshot):
    demo = tmp / "demo"
    generate("demo", "--out", demo)
    example = json.loads((demo / "report.json").read_text(encoding="utf-8"))
    variants = {
        **example,
        "mode": "live",
        "checks": [{
            "id": "sample-adapter", "status": "unavailable", "title": "Synthetic observation",
            "summary": "This check has no measurement.",
            "evidence": [HOSTILE, "Password=ci-fake-credential", "Gateway 192.0.2.4"],
        }],
        "findings": [],
        "repairs": [
            {"title": "Synthetic partial repair", "status": "partial",
             "before": "No lease", "after": "Lease restored", "verification": "DNS still unverified"},
            {"title": "Synthetic failed repair", "status": "failed",
             "verification": "No improvement", "rollback": "Restored prior settings"},
        ],
    }
    source = tmp / "variant.json"
    source.write_text(json.dumps(variants), encoding="utf-8")
    variant = tmp / "variant"
    generate("render", source, "--out", variant)
    normalized = json.loads((variant / "report.json").read_text(encoding="utf-8"))
    assert normalized["health"]["score"] is None
    assert "ci-fake-credential" not in json.dumps(normalized)
    assert "192.0.2.4" not in json.dumps(normalized)

    context = browser.new_context(offline=True, accept_downloads=True, viewport={"width": 1440, "height": 1050})
    page = context.new_page()
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: requests.append(request.url)
            if request.url.startswith(("http://", "https://", "ws://", "wss://")) else None)

    page.goto((demo / "report.html").as_uri())
    assert page.locator("#demo-banner").is_visible()
    assert page.locator("#score").inner_text() == str(example["health"]["score"])
    nodes = page.locator("#topology button")
    assert nodes.count() >= 2, "Topology should have multiple selectable nodes"
    selected = nodes.nth(1)
    selected.click()
    assert selected.get_attribute("aria-pressed") == "true"
    theme = page.locator("html").get_attribute("data-theme")
    page.locator("#theme").click()
    assert page.locator("html").get_attribute("data-theme") != theme
    page.locator("#theme").click()
    if screenshot:
        screenshot.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=screenshot, full_page=True, animations="disabled")

    page.goto((variant / "report.html").as_uri())
    assert not page.locator("#demo-banner").is_visible()
    assert not page.locator("#score").inner_text().isdigit(), "Missing scores may not display as zero"
    page.locator("#checks summary").first.click()
    assert HOSTILE in page.locator("#checks").inner_text(), "Markup did not remain literal visible text"
    repair_text = page.locator("#repairs").inner_text()
    assert all(label in repair_text for label in ("Synthetic partial repair", "Synthetic failed repair"))
    assert_isolated(page, errors, requests)

    with page.expect_download() as event:
        page.locator("#json-export").click()
    exported_json = tmp / "export.json"
    event.value.save_as(exported_json)
    assert json.loads(exported_json.read_text(encoding="utf-8")) == normalized

    with page.expect_download() as event:
        page.locator("#html-export").click()
    exported_html = tmp / "export.html"
    event.value.save_as(exported_html)
    page.goto(exported_html.as_uri())
    assert page.locator("#report-title").is_visible()
    page.locator("#checks summary").first.click()
    assert HOSTILE in page.locator("#checks").inner_text()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Mobile page overflows"
    assert_isolated(page, errors, requests)
    context.close()
    print("Passed: offline file, topology, theme, missing data, partial/failed repairs, redaction, injection, exports and mobile width")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as folder, sync_playwright() as play:
        browser = play.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE"))
        try:
            exercise(browser, Path(folder), args.screenshot)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
