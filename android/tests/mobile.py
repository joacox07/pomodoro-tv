"""Run against the prepared Android web assets in a desktop Chromium."""
import functools
import http.server
import sys
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

assets = Path(sys.argv[1]).resolve()
assert (assets / "index.html").is_file(), "Run :app:prepareWeb first"


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


with http.server.ThreadingHTTPServer(
    ("127.0.0.1", 0), functools.partial(Handler, directory=assets)
) as server, sync_playwright() as playwright:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = playwright.chromium.launch(executable_path="/usr/bin/google-chrome")
    page = browser.new_page(viewport={"width": 393, "height": 851}, has_touch=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
    page.get_by_role("button", name="Transmitir a TV").wait_for()
    assert page.evaluate("QUOTES.flat().length") == 74

    for field, value in {"focusMin": "0", "focusSec": "3", "restMin": "0", "restSec": "4", "rounds": "2"}.items():
        page.locator("#" + field).fill(value)
    while "Silencio" not in page.locator("#bgSetup").inner_text():
        page.locator("#bgSetup").click()

    page.locator("#start").tap()
    expect(page.locator("#mobileTime")).not_to_be_empty()
    assert "Prepar" in page.locator("#mobilePhase").inner_text()
    page.locator("#forward").tap()
    expect(page.locator("#mobilePhase")).to_contain_text("Foco")
    expect(page.locator("#mobileQuote")).not_to_be_empty()
    first_quote = page.locator("#mobileQuote").inner_text()

    page.locator("#pause").tap()
    assert page.evaluate("PomodoroDebug.state().paused")
    assert page.locator("#mobileQuote").inner_text() == first_quote
    page.locator("#forward").tap()
    expect(page.locator("#mobilePhase")).to_contain_text("Descanso")
    assert page.locator("#mobileQuote").inner_text() != first_quote
    page.locator("#addRest").tap()
    assert page.evaluate("PomodoroDebug.state().stage.duration") == 304

    page.set_viewport_size({"width": 851, "height": 393})
    assert page.locator(".mobile-readout").is_hidden()
    assert page.locator("#canvas").is_visible()
    assert page.get_by_role("button", name="Transmitir a TV").is_visible()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    page.locator("#stop").tap()
    assert page.locator("#message").inner_text() == "Sesión terminada."
    page.reload()
    assert page.locator("#focusSec").input_value() == "3"
    assert not errors, errors
    print("Android web: controles táctiles, fases, citas, pausa, +5 min, orientación y preferencias OK")
