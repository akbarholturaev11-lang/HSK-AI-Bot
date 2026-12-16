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
