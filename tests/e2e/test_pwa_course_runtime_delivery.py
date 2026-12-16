"""Drive the production HTML/compiler with the existing HTTP learner lab."""
import os
import threading
from urllib.parse import urlsplit

import pytest

from scripts import measure_pwa_lab as lab

pw = pytest.importorskip("playwright.sync_api")
RUNTIME = "/course_v3_data/hsk-course-runtime.js"


@pytest.mark.parametrize("language", ["uz", "ru", "tj"])
def test_full_html_repeat_reuses_code_and_revalidates_course(language):
    fixture = lab.flow_fixture(language)
    fixture.force_course_html_200 = True
    with pw.sync_playwright() as playwright, lab.LabServer(fixture) as server:
        browser = getattr(playwright, os.environ.get("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            url = server.origin + "/iphone-pwa/course?lang=" + language
            for index in range(2):
                server.take_log()
                page.goto(url)
                page.wait_for_function("window.MAP && MAP.authenticated === true", timeout=20000)
                assert page.evaluate("LANG") == language
                assert page.locator("#s-course .node[data-lesson-order]").count() > 0
                page.wait_for_function("""() => {
                    const styles = [...document.querySelectorAll('link[rel=stylesheet]')];
                    const hints = [...document.querySelectorAll('link[rel=preload][as=style]')];
                    return hints.length > 0 && hints.every(h => styles.some(s => s.href === h.href))
                        && styles.some(s => s.href.includes('profile-carousel.css') && s.media === 'all')
                        && styles.every(s => s.media !== 'print');
                }""", timeout=10000)
                reads = server.take_log()
                assert any(row["path"] == "/iphone-pwa/course" and row["status"] == 200 for row in reads)
                assert sum(row["path"] == RUNTIME + "?v" for row in reads) == (1 if index == 0 else 0)
                page.goto("about:blank")
            assert errors == []
        finally:
            browser.close()


def test_failed_runtime_has_the_existing_localized_error_and_retry():
    fixture = lab.flow_fixture("uz")
    serve = fixture.serve
    failed = [True]

    def fail_runtime(route):
        if failed[0] and urlsplit(route.request.url).path == RUNTIME:
            route.fulfill(status=503, body="", headers={"Cache-Control": "no-store"})
        else:
            serve(route)

    fixture.serve = fail_runtime
    with pw.sync_playwright() as playwright, lab.LabServer(fixture) as server:
        browser = getattr(playwright, os.environ.get("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = browser.new_page(viewport={"width": 320, "height": 844})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(server.origin + "/iphone-pwa/course?lang=uz", wait_until="commit")
            retry = page.locator("#s-course .rt-invite button")
            pw.expect(retry).to_have_text("Qayta urinish")
            pw.expect(page.locator("#s-course [role=alert]")).to_contain_text("Kurs yuklanmadi")
            assert page.evaluate("!window.MAP || !MAP.authenticated")
            failed[0] = False
            retry.click()
            page.wait_for_function("window.MAP && MAP.authenticated === true", timeout=20000)
            assert page.locator("#s-course .node[data-lesson-order]").count() > 0
            assert errors == []
        finally:
            browser.close()


def test_stalled_runtime_releases_skeleton_to_retry_without_claiming_access():
    fixture = lab.flow_fixture("ru")
    serve = fixture.serve
    started, release = threading.Event(), threading.Event()
    first = [True]

    def stall_once(route):
        if first[0] and urlsplit(route.request.url).path == RUNTIME:
            first[0] = False
            started.set()
            release.wait(20)
            route.fulfill(status=503, body="", headers={"Cache-Control": "no-store"})
        else:
            serve(route)

    fixture.serve = stall_once
    with pw.sync_playwright() as playwright, lab.LabServer(fixture) as server:
        browser = getattr(playwright, os.environ.get("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = browser.new_page(viewport={"width": 430, "height": 844})
            page.clock.install()
            page.goto(server.origin + "/iphone-pwa/course?lang=ru", wait_until="commit")
            page.wait_for_function("typeof window.hskCourseRuntimeFailed === 'function'")
            assert started.wait(2)
            page.clock.fast_forward(10000)
            retry = page.locator("#s-course .rt-invite button")
            pw.expect(retry).to_have_text("Попробовать снова")
            assert page.evaluate("!window.MAP || !MAP.authenticated")
            with page.expect_response(lambda response: RUNTIME in response.url and response.status == 503):
                release.set()
            retry.click()
            page.wait_for_function("window.MAP && MAP.authenticated === true", timeout=20000)
        finally:
            release.set()
            browser.close()


# NXT-019 (package 2): the Telegram Mini App page is built by the server the
# same way (app/main.py -> pwa_auth.miniapp_course_response) and loads the same
# runtime asset; a failed runtime shows the same localized error and retry.
def telegram_runtime_fixture(language, fail_first=False):
    from types import SimpleNamespace
    from starlette.datastructures import QueryParams
    from app.api import pwa_auth
    from tests.e2e.test_pwa_layer_cover import TelegramLayerPage

    page_body = pwa_auth.miniapp_course_response(
        SimpleNamespace(headers={}, query_params=QueryParams("")),
        {"Cache-Control": "no-cache, must-revalidate"}).body
    _, script, version = pwa_auth._pwa_course_runtime()
    assert pwa_auth._pwa_runtime_tag(version) in page_body

    class TelegramRuntimePage(TelegramLayerPage):
        def __init__(self):
            super().__init__(language)
            self.runtime_reads = []
            self.fail = fail_first

        def serve(self, route):
            parts = urlsplit(route.request.url)
            if parts.path == "/course-v3.html":
                route.fulfill(content_type="text/html; charset=utf-8", body=page_body)
            elif parts.path == RUNTIME:
                self.runtime_reads.append(parts.query)
                if self.fail:
                    route.fulfill(status=503, body="", headers={"Cache-Control": "no-store"})
                else:
                    route.fulfill(content_type="application/javascript", body=script,
                                  headers={"Cache-Control": "public, max-age=31536000, immutable"})
            else:
                super().serve(route)

    return TelegramRuntimePage(), version


@pytest.mark.parametrize("language", ["uz", "ru", "tj"])
def test_telegram_course_boots_from_the_shared_runtime(language):
    fixture, version = telegram_runtime_fixture(language)
    with pw.sync_playwright() as playwright:
        browser = getattr(playwright, os.environ.get("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            page = fixture.open(browser, 390)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            assert page.evaluate("LANG") == language
            page.locator("#s-course .node[data-lesson-order]").first.wait_for()
            assert fixture.runtime_reads == ["v=" + version]
            assert page.evaluate("window.hskCourseRuntimeBroken") is False
            assert errors == []
        finally:
            browser.close()


def test_telegram_failed_runtime_has_the_localized_error_and_retry():
    fixture, _ = telegram_runtime_fixture("uz", fail_first=True)
    with pw.sync_playwright() as playwright:
        browser = getattr(playwright, os.environ.get("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            context = browser.new_context(viewport={"width": 320, "height": 844}, is_mobile=True,
                                          reduced_motion="reduce")
            page = context.new_page()
            page.route("**/*", fixture.serve)
            page.goto("http://hsk-ai.local/course-v3.html?lang=uz&onboarded=1", wait_until="commit")
            retry = page.locator("#s-course .rt-invite button")
            pw.expect(retry).to_have_text("Qayta urinish")
            pw.expect(page.locator("#s-course [role=alert]")).to_contain_text("Kurs yuklanmadi")
            fixture.fail = False
            retry.click()
            page.wait_for_function("window.MAP && Array.isArray(MAP.units) && MAP.units.length > 0", timeout=20000)
            assert page.locator("#s-course .node[data-lesson-order]").count() > 0
        finally:
            browser.close()
