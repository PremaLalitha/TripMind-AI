"""Automated tests for Phase 5: Frontend serving, static assets, and UI navigation."""

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_root_serves_html_for_browsers_and_json_for_api_clients() -> None:
    """GET / serves index.html when Accept includes text/html, and JSON otherwise."""
    api_res = client.get("/", headers={"Accept": "application/json"})
    assert api_res.status_code == 200
    assert api_res.json()["app_url"] == "/app"

    browser_res = client.get("/", headers={"Accept": "text/html,application/xhtml+xml"})
    assert browser_res.status_code == 200
    assert "text/html" in browser_res.headers["content-type"]
    assert "AI Travel Sidekick" in browser_res.text


def test_app_route_and_static_assets_accessible() -> None:
    """Verify /app and all CSS/JS static modules return 200 OK."""
    for path in (
        "/app",
        "/static/css/styles.css",
        "/static/js/api.js",
        "/static/js/views.js",
        "/static/js/app.js",
    ):
        res = client.get(path)
        assert res.status_code == 200, f"Expected 200 OK for {path}"


def test_all_twelve_ui_sections_present() -> None:
    """Verify Login, Registration, Dashboard, Profile, and all 12 page views exist."""
    html = client.get("/app").text
    views_js = client.get("/static/js/views.js").text

    # Auth forms (Pages 1 & 2) + 10 authenticated nav links (Pages 3–12)
    for marker in (
        'id="home-screen"',
        'class="site-footer"',
        'id="login-form"',
        'id="register-form"',
        'href="#dashboard"',
        'href="#assistant"',
        'href="#discover"',
        'href="#planner"',
        'href="#itinerary"',
        'href="#budget"',
        'href="#feedback"',
        'href="#memory"',
        'href="#history"',
        'href="#profile"',
    ):
        assert marker in html, f"Missing UI marker in index.html: {marker}"

    for key in (
        "dashboard:",
        "assistant:",
        "discover:",
        "planner:",
        "itinerary:",
        "budget:",
        "feedback:",
        "memory:",
        "history:",
        "profile:",
    ):
        assert key in views_js, f"Missing route renderer in views.js: {key}"
