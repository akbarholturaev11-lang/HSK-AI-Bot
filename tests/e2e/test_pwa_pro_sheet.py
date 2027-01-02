"""NXT-001 2.12: the PWA limit/Pro sheet opens with no loading text and settles in place.

The real course page (`course-v3.html` with the injected inline Pro assets) on
the PWA path, with controlled subscription endpoints. Payment start, return and
polling keep their own tests (test_pwa_inline_pro.py, test_pwa_lava_link.py).
"""
import json
from urllib.parse import urlsplit

import pytest

from tests.e2e.test_pwa_installed_trial import TrialPage, browser  # noqa: F401

OVERVIEW = "/api/v3/pwa/subscription/overview"
EVENT = "/api/v3/pwa/subscription/inline-event"
SESSION = "/api/v3/pwa-auth/session"
LOADING = ("Загружаем тарифы", "Tariflar yuklanmoqda", "Тарифҳо бор шуда")
SLOTS_KEY = "hsk_pwa_pro_plan_slots_v1"


def overview(price="10.00", terms=("1_month", "3_months", "6_months", "12_months")):
    amounts = {"1_month": price, "3_months": "27.00", "6_months": "50.00", "12_months": "90.00"}
    return {"ok": True, "lava": {"mode": "both", "email": "buyer@example.com", "plans": [
        {"plan_type": t, "currency": "USD", "amount": amounts[t]} for t in terms]}}


class ProPage(TrialPage):
    """The course with its inline Pro sheet; the overview can be held or failed."""

    def __init__(self, language="ru"):
        super().__init__(language)
        self.calls = []
        self.payloads = []
        self.held = []
        self.hold = False
        self.answer = overview()
        self.fail = False

    def serve(self, route):
        path = urlsplit(route.request.url).path
        if path.startswith("/api/"):
            self.calls.append(path)
        if path == OVERVIEW:
            self.payloads.append(route.request.post_data_json)
            assert route.request.headers["x-hsk-pwa-csrf"] == "test-csrf"
            if self.hold:
                self.held.append(route)
            elif self.fail:
                route.fulfill(status=503, json={"ok": False})
            else:
                route.fulfill(json=self.answer)
        elif path == EVENT:
            route.fulfill(json={"ok": True, "recorded": True})
        else:
            super().serve(route)

    def release(self, answer=None, status=200, page=None):
        for _ in range(100):
            if self.held or page is None:
                break
            page.wait_for_timeout(20)
        route = self.held.pop(0)
        route.fulfill(status=status, json=answer if answer is not None else self.answer)

    def since(self, mark):
        return self.calls[mark:]


# Every frame while the sheet is open: a visible loading text, the skeleton count,
# and whether plans or the active pay button were on screen.
PROBE_JS = """words => { const p = window.__pro = {text: 0, frames: 0, skeletons: [], plans: [], payOn: []};
  window.__proProbe = true;
  (function tick() {
    const root = document.getElementById('hsk-inline-pro');
    if (root && !root.hidden) {
      p.frames++;
      for (const el of root.querySelectorAll('*')) {
        if (el.children.length || !words.some(w => el.textContent.includes(w))) continue;
        const r = el.getBoundingClientRect();
        if (r.width > 1 && r.height > 1) p.text++;
      }
      p.skeletons.push(root.querySelectorAll('.hip-skeleton').length);
      p.plans.push(root.querySelectorAll('button.hip-plan').length);
      p.payOn.push(!!root.querySelector('.hip-actions .hip-primary:not([disabled])'));
    }
    if (window.__proProbe) requestAnimationFrame(tick);
  })(); }"""

BOXES_JS = """() => Object.fromEntries(Object.entries({
    title: '#hsk-inline-pro .hip-title', plans: '#hsk-inline-pro .hip-plans',
    pay: '#hsk-inline-pro .hip-actions .hip-primary', actions: '#hsk-inline-pro .hip-actions'
  }).map(([k, s]) => { const e = document.querySelector(s); if (!e) return [k, null];
    const r = e.getBoundingClientRect(); return [k, [r.top, r.height, r.left, r.width]]; }))"""


def assert_moved_at_most(before, after, limit=8):
    for name, box in before.items():
        assert box is not None and after[name] is not None, (name, before, after)
        assert all(abs(a - b) <= limit for a, b in zip(box, after[name])), (name, box, after[name])


def open_sheet(page):
    page.evaluate(PROBE_JS, list(LOADING))
    # The tap's own task: what the sheet shows before any network answer.
    return page.evaluate("""() => { App.openPaywall('lockedLesson');
      const root = document.getElementById('hsk-inline-pro');
      return {open: !root.hidden, skeletons: root.querySelectorAll('.hip-skeleton').length,
              plans: root.querySelectorAll('button.hip-plan').length,
              payOn: !!root.querySelector('.hip-actions .hip-primary:not([disabled])')}; }""")


def close_sheet(page):
    page.evaluate("HSKPwaInlinePro.close()")
    page.wait_for_function("document.getElementById('hsk-inline-pro').hidden")


def stop_probe(page):
    page.evaluate("window.__proProbe = false")
    return page.evaluate("window.__pro")


@pytest.mark.parametrize("width", [320, 390, 430])
def test_first_open_reuses_the_course_actor_and_never_shows_loading_text(browser, width):
    fixture = ProPage("ru")
    page = fixture.open(browser, width)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    fixture.hold = True
    mark = len(fixture.calls)
    shown = open_sheet(page)
    assert shown == {"open": True, "skeletons": 2, "plans": 0, "payOn": False}, shown
    page.wait_for_function("document.querySelector('#hsk-inline-pro .hip-skeleton')")
    skeleton = page.evaluate(BOXES_JS)
    page.wait_for_timeout(300)
    assert fixture.since(mark).count(OVERVIEW) == 1
    assert SESSION not in fixture.since(mark), "the sheet reuses the course's verified actor"
    # Screen readers keep the status; it is never drawn.
    assert page.evaluate("document.querySelector('#hsk-inline-pro [role=status]').textContent") == "Загружаем тарифы…"
    fixture.release()
    page.locator("#hsk-inline-pro button.hip-plan").first.wait_for()
    page.wait_for_function("!!document.querySelector('#hsk-inline-pro .hip-actions .hip-primary:not([disabled])')")
    assert page.locator("#hsk-inline-pro button.hip-plan").count() == 2
    assert_moved_at_most(skeleton, page.evaluate(BOXES_JS))
    probe = stop_probe(page)
    assert probe["frames"] > 0 and probe["text"] == 0, probe
    assert page.evaluate(f"localStorage.getItem('{SLOTS_KEY}')") == "2"
    assert fixture.since(mark).count(SESSION) == 0
    assert not errors


def test_skeleton_has_as_many_plans_as_the_server_last_returned(browser):
    fixture = ProPage("uz")
    page = fixture.open(browser)
    fixture.answer = overview(terms=("1_month",))
    open_sheet(page)
    page.locator("#hsk-inline-pro button.hip-plan").first.wait_for()
    assert page.locator("#hsk-inline-pro button.hip-plan").count() == 1
    assert page.evaluate(f"localStorage.getItem('{SLOTS_KEY}')") == "1"
    stop_probe(page)
    close_sheet(page)
    # Another source has nothing remembered: its skeleton follows the stored count.
    fixture.hold = True
    first = page.evaluate("""() => { HSKPwaInlinePro.open({source: 'v3_test_limit', lang: 'uz'});
      return document.querySelectorAll('#hsk-inline-pro .hip-skeleton').length; }""")
    assert first == 1
    skeleton = page.evaluate(BOXES_JS)
    fixture.release(page=page)
    page.wait_for_function("!document.querySelector('#hsk-inline-pro .hip-skeleton')")
    assert_moved_at_most(skeleton, page.evaluate(BOXES_JS))


@pytest.mark.parametrize("width", [320, 390, 430])
def test_repeat_open_shows_plans_at_once_and_pay_waits_for_the_fresh_answer(browser, width):
    fixture = ProPage("tj")
    page = fixture.open(browser, width)
    open_sheet(page)
    page.wait_for_function("!!document.querySelector('#hsk-inline-pro .hip-actions .hip-primary:not([disabled])')")
    stop_probe(page)
    close_sheet(page)

    fixture.hold = True
    mark = len(fixture.calls)
    shown = open_sheet(page)
    assert shown == {"open": True, "skeletons": 0, "plans": 2, "payOn": False}, shown
    kept = page.evaluate(BOXES_JS)
    page.wait_for_timeout(200)
    assert fixture.since(mark).count(OVERVIEW) == 1
    assert "10.00" in page.locator("#hsk-inline-pro .hip-plans").inner_text()
    # A changed price updates in place, and only then can the learner pay.
    fixture.release(overview(price="9.00"))
    page.wait_for_function("!!document.querySelector('#hsk-inline-pro .hip-actions .hip-primary:not([disabled])')")
    assert "9.00" in page.locator("#hsk-inline-pro .hip-plans").inner_text()
    assert "10.00" not in page.locator("#hsk-inline-pro .hip-plans").inner_text()
    assert_moved_at_most(kept, page.evaluate(BOXES_JS))
    probe = stop_probe(page)
    assert max(probe["skeletons"]) == 0, "no skeleton frame on a repeat open"
    assert all(n == 2 for n in probe["plans"]), probe["plans"]
    assert probe["payOn"][0] is False and probe["text"] == 0, probe
    assert page.evaluate("document.querySelector('#hsk-inline-pro .hip-actions .hip-primary').disabled") is False


def test_failed_refresh_of_a_remembered_overview_is_never_paid_from(browser):
    fixture = ProPage("ru")
    page = fixture.open(browser)
    open_sheet(page)
    page.wait_for_function("!!document.querySelector('#hsk-inline-pro .hip-actions .hip-primary:not([disabled])')")
    stop_probe(page)
    close_sheet(page)
    fixture.hold = True
    open_sheet(page)
    fixture.release({"ok": False}, status=503, page=page)
    page.locator("#hsk-inline-pro .hip-error").wait_for()
    assert page.locator("#hsk-inline-pro button.hip-plan").count() == 0
    assert page.get_by_role("button", name="Повторить").is_visible()
    stop_probe(page)
    assert page.locator("#hsk-inline-pro .hip-actions .hip-primary").first.inner_text() == "Повторить"


def test_owner_switch_leaves_the_course_and_its_remembered_plans(browser):
    fixture = ProPage("ru")
    page = fixture.open(browser)
    open_sheet(page)
    page.wait_for_function("!!document.querySelector('#hsk-inline-pro .hip-actions .hip-primary:not([disabled])')")
    stop_probe(page)
    # Back from another tab where account 32 signed in: the course's own check leaves.
    fixture.owner_id = 32
    with page.expect_navigation(url="**/iphone-pwa"):
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    page.get_by_text("Sign in").wait_for()
    assert page.locator("#hsk-inline-pro").count() == 0


def test_preview_lesson_prefetch_records_no_analytics_and_the_half_opens_at_once(browser):
    fixture = ProPage("ru")
    page = fixture.open(browser)
    mark = len(fixture.calls)
    assert page.evaluate("HSKPwaInlinePro.prefetch({source: 'v3_locked_lesson'})") is True
    page.wait_for_timeout(400)
    calls = fixture.since(mark)
    assert calls.count(OVERVIEW) == 1 and EVENT not in calls and SESSION not in calls, calls
    assert fixture.payloads[-1]["inline_preview"] is True
    assert fixture.payloads[-1]["source"] == "v3_locked_lesson"
    fixture.hold = True
    mark = len(fixture.calls)
    shown = open_sheet(page)
    # The prefetched answer is this opening's answer: plans and pay at once.
    assert shown == {"open": True, "skeletons": 0, "plans": 2, "payOn": True}, shown
    page.wait_for_timeout(300)
    assert fixture.since(mark).count(OVERVIEW) == 0
    stop_probe(page)
    close_sheet(page)
    # Used once: the next open revalidates.
    open_sheet(page)
    page.wait_for_timeout(200)
    assert len(fixture.held) == 1
    fixture.release()
    stop_probe(page)


def test_course_prefetches_only_at_a_preview_lesson_start_on_profile_and_before_lentas_limit():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[2] / "app/static/course-v3.html").read_text(encoding="utf-8")
    assert source.count("HSKPwaInlinePro.prefetch(") == 1
    assert source.count(".prefetch({source:") == 3
    # Lenta: the day's last free part is playing, so the limit screen comes next (owner, 2026-12-27).
    assert source.count('.prefetch({source:"v3_story_limit"') == 1
    assert ('Flow.previewHalf=!!l.preview_half;if(Flow.previewHalf&&PWA_COURSE_HOST&&window.HSKPwaInlinePro'
            '&&HSKPwaInlinePro.prefetch)HSKPwaInlinePro.prefetch({source:"v3_locked_lesson"});') in source
    # Owner decision (2026-11-30): Profile fetches the checkout's prices for a
    # learner without Pro, at most once in two minutes (test_pwa_checkout_prefetch).
    # NXT-019 8.3: on both web hosts (PWA: the server-injected sheet; Telegram loads it first)
    # (tests/e2e/test_miniapp_pro_checkout_layer.py).
    assert ('if(checkoutOwner()&&MAP&&MAP.user&&["FREE","EXPIRED","TRIAL_ACTIVE","TEMP_ACCESS"].indexOf(MAP.user.state)>=0)'
            'setTimeout(function(){if(SCREEN!=="profile")return;CHECKOUT_LAYER_HOST.sheet().then(function(pro){'
            'if(SCREEN==="profile"&&pro&&pro.prefetch)pro.prefetch({source:"profile_subscription",maxAge:120000})})'
            '.catch(function(){})},800);') in source
    # The half opens the sheet with the same source.
    assert 'App.exitFlow();App.openPaywall("lockedLesson")' in source
    # NXT-019 (package 3): the shared course code sends that limit to the same
    # sheet with the same source on both hosts (no longer the PWA bridge). When
    # the server sent an offer, its small sheet comes first (pro-conversion-journey).
    assert 'var source=ctx==="pronLimit"?"v3_pronunciation_limit":"v3_locked_lesson";' in source
    assert 'if(ctx!=="pronLimit"&&window.HskProOffer&&HskProOffer.open(ctx)||openLimitPro(source))return;' in source


def wait_for_reads(page,fixture,count):
    for _ in range(250):
        if len(fixture.held)>=count:return
        page.wait_for_timeout(20)
    raise AssertionError(f"waiting for {count} requests: {fixture.payloads}")


def test_pending_preview_does_not_cross_owner_or_source(browser):
    fixture=ProPage("ru")
    page=fixture.open(browser)
    fixture.hold=True
    assert page.evaluate("HSKPwaInlinePro.prefetch({source:'v3_locked_lesson'})")
    wait_for_reads(page,fixture,1)
    assert len(fixture.held)==1
    page.evaluate("HSKPwaInlinePro.open({source:'v3_story_limit',fromOffer:true})")
    wait_for_reads(page,fixture,2)
    assert len(fixture.held)==2, "sources use distinct overview reads"
    fixture.release(overview("666.00"))
    assert page.locator("#hsk-inline-pro button.hip-plan").count()==0
    # Inspect the cache in the same task as the owner change. The course's
    # independent identity fence may navigate to sign-in immediately afterwards.
    assert page.evaluate("""() => { window.PWA_COURSE_USER_ID=912;
        return HSKPwaInlinePro.prefetched('v3_locked_lesson'); }""") is None
    fixture.release()
    page.locator("#hsk-inline-pro").wait_for(state="hidden")
    assert page.locator("#hsk-inline-pro button.hip-plan:visible").count()==0


def test_pending_preview_times_out_with_local_retry(browser):
    fixture=ProPage("ru")
    page=fixture.open(browser)
    fixture.hold=True
    page.clock.install()
    page.evaluate("HSKPwaInlinePro.prefetch({source:'v3_locked_lesson'})")
    page.wait_for_timeout(100)
    page.evaluate("HSKPwaInlinePro.open({source:'v3_locked_lesson',fromOffer:true})")
    wait_for_reads(page,fixture,1)
    assert len(fixture.held)==1
    page.clock.fast_forward(10001)
    root=page.locator("#hsk-inline-pro")
    root.get_by_role("button",name="Повторить",exact=True).wait_for()
    assert not root.locator("button.hip-plan").count()
    fixture.hold=False
    root.get_by_role("button",name="Повторить",exact=True).click()
    root.locator("button.hip-plan").first.wait_for()
    assert len(fixture.payloads)==2


def test_joined_preview_deadline_includes_rechecking_the_actor(browser):
    fixture=ProPage("ru")
    page=fixture.open(browser)
    fixture.hold=True
    page.clock.install()
    page.evaluate("HSKPwaInlinePro.prefetch({source:'v3_locked_lesson'})")
    wait_for_reads(page,fixture,1)
    page.evaluate("""() => { const actor=pwaCourseActor; window.__useActor=()=>{pwaCourseActor=actor};
        pwaCourseActor=()=>new Promise(()=>{}); HSKPwaInlinePro.open({source:'v3_locked_lesson',fromOffer:true}); }""")
    fixture.release()
    page.clock.fast_forward(10001)
    root=page.locator("#hsk-inline-pro")
    root.get_by_role("button",name="Повторить",exact=True).wait_for()
    assert not root.locator("button.hip-plan").count()
    page.evaluate("window.__useActor()")
    fixture.hold=False
    root.get_by_role("button",name="Повторить",exact=True).click()
    root.locator("button.hip-plan").first.wait_for()
    assert len(fixture.payloads)==2
