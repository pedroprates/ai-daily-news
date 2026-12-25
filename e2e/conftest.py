"""Builds the site from the real data, serves it locally and opens it in Chromium.

Nothing here touches AWS: it renders into a temp dir and listens on 127.0.0.1.
"""
import os
import threading
from datetime import date
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

import history
import render


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def site():
    """Dates with a daily page, oldest first, and the week of the newest one."""
    articles = render.load_articles(render.ARTICLES_PATH)
    dates = sorted({date.fromisoformat(a["scraped_at"]) for a in articles})
    year, week, _ = dates[-1].isocalendar()
    return {"articles": articles, "dates": dates, "week": f"{year}-W{week:02d}"}


@pytest.fixture(scope="session")
def build_dir(site, tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    # The newest data date, not today's, so the same data renders the same pages.
    latest = site["dates"][-1]
    render.render(today=latest, output_dir=out)
    env = render.build_jinja_env()
    for day in site["dates"][:-1]:
        render.render_daily(env, day, site["articles"], out)
    history.render_history(history.group_by_month(site["dates"]), out)
    return out


@pytest.fixture(scope="session")
def base_url(build_dir):
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(_QuietHandler, directory=str(build_dir)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        # CHROMIUM_PATH lets a machine reuse an already installed browser.
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
        yield browser
        browser.close()
