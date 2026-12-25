"""Uses the built site the way a reader does, and screenshots every page type."""
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import pytest
from playwright.sync_api import expect

SCREENSHOTS = Path(__file__).parent / "screenshots"

VIEWPORTS = {
    "desktop": {"width": 1280, "height": 800},
    "tablet": {"width": 820, "height": 1180},
    "phone": {"width": 390, "height": 844},
}

# These exist in the S3 bucket but not in the repository, so a local build
# cannot serve them. Remove each entry once the file is committed.
NOT_IN_REPO = {"/about.html", "/imgs/favicon.png"}

# Known bug: the nav is wider than a phone screen (30px with the fonts it was
# measured with; font width varies by machine). Set to 0 once it is fixed.
MAX_SIDEWAYS_SCROLL = {"desktop": 0, "tablet": 0, "phone": 40}


def page_paths(site):
    return {
        "home": "/",
        "daily": f"/{site['dates'][-1].isoformat()}.html",
        "archive": "/history.html",
        "weekly-index": "/weekly/index.html",
        "weekly": f"/weekly/{site['week']}/index.html",
    }


@pytest.fixture(params=list(VIEWPORTS))
def viewport(request):
    return request.param


@pytest.fixture
def page(browser, base_url, viewport):
    context = browser.new_context(viewport=VIEWPORTS[viewport], base_url=base_url)
    page = context.new_page()
    problems = []

    def on_response(response):
        if response.status >= 400 and urlsplit(response.url).path not in NOT_IN_REPO:
            problems.append(f"{response.status} {response.url}")

    page.on("response", on_response)
    page.on("pageerror", lambda error: problems.append(str(error)))
    page.on("requestfailed", lambda r: problems.append(f"failed {r.url}"))
    yield page
    context.close()
    assert not problems, problems


@pytest.mark.parametrize("name", ["home", "daily", "archive", "weekly-index", "weekly"])
def test_page_renders(page, site, viewport, name):
    response = page.goto(page_paths(site)[name], wait_until="networkidle")

    assert response.status == 200
    expect(page.locator("h1")).to_be_visible()
    expect(page.locator("nav.site-nav")).to_be_visible()

    SCREENSHOTS.mkdir(exist_ok=True)
    page.screenshot(path=SCREENSHOTS / f"{name}-{viewport}.png")

    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    assert overflow <= MAX_SIDEWAYS_SCROLL[viewport], f"page scrolls sideways by {overflow}px"


def test_reader_can_reach_archive_and_weekly(page, site):
    page.goto("/")
    nav = page.locator("nav.site-nav")

    nav.get_by_role("link", name="Archive").click()
    page.locator(".date-list a").first.click()
    expect(page).to_have_url(f"/{site['dates'][-1].isoformat()}.html")
    expect(page.locator(".story").first).to_be_visible()

    nav.get_by_role("link", name="Weekly").click()
    page.locator(".wi-week-link").first.click()
    expect(page).to_have_url(f"/weekly/{site['week']}/index.html")
    expect(page.locator(".wk-article-row").first).to_be_visible()


def test_stories_link_out_safely(page):
    page.goto("/")
    links = page.locator(".story a.source-link")
    expect(links.first).to_be_visible()
    for link in links.all():
        assert link.get_attribute("href").startswith("https://")
        assert link.get_attribute("target") == "_blank"
        assert "noopener" in link.get_attribute("rel")


def test_no_broken_internal_links(build_dir, base_url, browser):
    """Every internal href on every built page must point at a built file."""
    page = browser.new_page(base_url=base_url, java_script_enabled=False)
    broken = set()
    for html in sorted(build_dir.rglob("*.html")):
        path = "/" + html.relative_to(build_dir).as_posix()
        page.set_content(html.read_text(), wait_until="commit")
        hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
        for href in hrefs:
            target = urlsplit(urljoin(base_url + path, href))
            if target.netloc != urlsplit(base_url).netloc or target.path in NOT_IN_REPO:
                continue
            file = build_dir / target.path.lstrip("/")
            if file.is_dir():
                file = file / "index.html"
            if not file.exists():
                broken.add(f"{path} -> {target.path}")
    page.close()
    assert not broken, sorted(broken)[:20]
