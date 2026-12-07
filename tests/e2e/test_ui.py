"""Browser E2E against a running installation.

    JMI_E2E_URL=http://127.0.0.1:8740 JMI_E2E_USER=admin JMI_E2E_PASSWORD=... pytest tests/e2e -p no:django

Runs the real UI: login → import wizard → wait for NLP → dashboard charts → every page,
failing on any console error or CSP violation.
"""
import os
import re

import pytest

URL = os.environ.get("JMI_E2E_URL")
pytestmark = pytest.mark.skipif(not URL, reason="set JMI_E2E_URL to run browser E2E tests")
FIXTURE = os.path.join(os.path.dirname(__file__), "..", "fixtures", "jobs_semicolon.csv")
SHOTS = os.environ.get("JMI_E2E_SHOTS")


@pytest.fixture(scope="module")
def browser_page():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1400, "height": 950})
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.errors = errors
        yield page
        b.close()


def shot(page, name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        page.screenshot(path=os.path.join(SHOTS, f"{name}.png"), full_page=True)


def test_login(browser_page):
    page = browser_page
    page.goto(URL)
    page.get_by_label("Username").fill(os.environ.get("JMI_E2E_USER", "admin"))
    page.get_by_label("Password").fill(os.environ["JMI_E2E_PASSWORD"])
    page.get_by_role("button", name="Sign in").click()
    page.get_by_role("heading", name="Dashboard").wait_for(timeout=15000)
    assert page.get_by_text("Offline mode").is_visible()
    shot(page, "01-dashboard-before-import")


def test_import_wizard(browser_page):
    page = browser_page
    page.goto(f"{URL}/import")
    page.locator("input[type=file]").set_input_files(FIXTURE)
    page.get_by_text("Map file columns to fields").wait_for(timeout=15000)
    shot(page, "02-mapping")
    page.get_by_role("button", name="Validate all rows").click()
    page.get_by_text("Problems").first.wait_for(timeout=15000)
    shot(page, "03-validation")
    if page.get_by_text("Nothing to import").is_visible():
        # file already imported on a previous run: duplicates must be detected, nothing re-imported
        assert page.get_by_text("already in database").first.is_visible()
        return
    page.get_by_role("button", name=re.compile(r"Import \d+ rows")).click()
    page.get_by_role("button", name="View import details").click()
    page.get_by_text("done", exact=True).first.wait_for(timeout=120000)
    shot(page, "04-import-done")


def test_dashboard_charts(browser_page):
    page = browser_page
    page.goto(URL)
    page.get_by_text("Top 10 skills").wait_for(timeout=15000)
    page.locator(".js-plotly-plot").first.wait_for(timeout=15000)
    assert page.locator(".js-plotly-plot").count() >= 1
    shot(page, "05-dashboard")


@pytest.mark.parametrize("path,text", [
    ("/jobs", "Search and filter"), ("/skills", "Top 20 demanded skills"), ("/skill-gap", "Skill Gap Analysis"),
    ("/salary", "Salary & Experience"), ("/locations", "Jobs by country"), ("/reports", "New report"),
    ("/settings", "Settings"), ("/admin", "Administration"), ("/account", "Change password"),
])
def test_pages_render(browser_page, path, text):
    page = browser_page
    page.goto(URL + path)
    page.get_by_text(text).first.wait_for(timeout=15000)
    page.wait_for_timeout(800)
    shot(page, "page" + path.replace("/", "-"))


def test_job_detail_and_dark_mode(browser_page):
    page = browser_page
    page.goto(URL + "/jobs")
    page.get_by_text("Machine Learning Engineer").first.click()
    page.get_by_text("Extracted skills").wait_for(timeout=10000)
    page.get_by_label("Toggle dark mode").click()
    page.wait_for_timeout(300)
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    shot(page, "job-detail-dark")
    page.goto(URL + "/locations")
    page.locator(".js-plotly-plot").first.wait_for(timeout=15000)
    page.wait_for_timeout(1500)
    shot(page, "locations-dark")


def test_no_console_errors(browser_page):
    # the initial session probe (/auth/me before login) legitimately returns 401
    errs = [e for e in browser_page.errors if "favicon" not in e and "status of 401" not in e]
    assert not errs, errs
