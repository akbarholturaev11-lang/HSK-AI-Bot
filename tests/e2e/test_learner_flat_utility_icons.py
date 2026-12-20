"""Utility icons render without decorative plates in each learner web host."""

import os
from urllib.parse import urlsplit

import pytest

from tests.e2e.test_ready_phrases import BASE_URL, STATIC_ROOT, _serve_static, sync_playwright


@pytest.mark.parametrize(("path", "alias", "open_selector", "selectors"), [
    ("/iphone-pwa/dictionary", "hsk-lugat.html", "#list .row", ("#audio-btn", ".detail-header .back-btn")),
    ("/hsk-lugat.html", None, "#list .row", ("#audio-btn", ".detail-header .back-btn")),
    ("/iphone-pwa/phrases", None, ".phrase-toggle", (".phrase-play", ".phrase-actions .save", ".phrase-details .copy")),
    # NXT-019: the Telegram path renders the same prepared phrase card.
    ("/hsk-gaplar.html", None, ".phrase-toggle", (".phrase-play", ".phrase-actions .save", ".phrase-details .copy")),
    ("/iphone-pwa/voice", "iphone-pwa-voice.html", None, ("#history", "#settings", "#micmuted", "#close")),
    ("/course_v3_voice.html", None, None, (".top .ic", "#ctrlRow button.sq", "#mic")),
    ("/course-v3.html", None, None, ("#vc-root .top .ic", "#vc-ctrlRow button.sq", "#vc-mic")),
])
def test_flat_icon_actions_keep_their_visible_hit_areas(path, alias, open_selector, selectors):
    def serve(route):
        url = urlsplit(route.request.url)
        if url.netloc != urlsplit(BASE_URL).netloc:
            return route.fulfill(status=200, body="")
        if alias and url.path == path:
            return route.fulfill(content_type="text/html", path=str(STATIC_ROOT / alias))
        return _serve_static(route)

    with sync_playwright() as playwright:
        browser = getattr(playwright, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            page.route("**/*", serve)
            page.goto(BASE_URL + path + "?lang=uz", wait_until="domcontentloaded")
            if path == "/course-v3.html":
                # NXT-019 package 4: AI Voice opens V8 in the practice layer (covered by
                # the iphone-pwa-voice.html row); this row checks the in-course fallback.
                page.wait_for_function("window.App && window.VOICE")
                page.evaluate("VOICE.open()")
            if open_selector:
                page.locator(open_selector).first.click(timeout=8000)
            for selector in selectors:
                action = page.locator(selector).first
                action.wait_for()
                assert action.evaluate("""el => {
                  const style = getComputedStyle(el), box = el.getBoundingClientRect();
                  return style.backgroundColor === 'rgba(0, 0, 0, 0)'
                    && style.backgroundImage === 'none' && style.boxShadow === 'none'
                    && style.borderTopWidth === '0px' && box.width >= 32 && box.height >= 32;
                }"""), selector
        finally:
            browser.close()
