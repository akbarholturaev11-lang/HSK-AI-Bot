"""The Pro offer at the lesson limit, in a real browser, on both web hosts.

The server's `offer` alone opens it: without one the learner sees the Pro
window that was there before. The same module serves the Telegram Mini App
(`telegram`) and the learner PWA (`pwa`).
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from tests.e2e.test_miniapp_smoke import (
    _mock_drill_environment, app_url, json_response, mock_course_map, mock_learning_audio, mock_price_preview,
    mock_telegram_ready, route_static_files,
)
from tests.e2e.test_limit_and_release_regressions import _checkpoint_map, _promo_status
from tests.e2e.test_pwa_installed_trial import browser  # noqa: F401  (fixture)
from tests.e2e.test_pwa_screen_alignment import ScreenPage

ROOT = Path(__file__).resolve().parents[2]
SHEET = "#hsk-pro-offer .po-sheet"


def words(lang):
    return json.loads((ROOT / f"localization/ui/{lang}/course.json").read_text())["messages"]


def offered(offer, *, practice=True, opens=None):
    data = _checkpoint_map("hsk1", allowed=False)
    opens = opens or datetime.now(timezone.utc) + timedelta(days=1)
    data["lesson_limit"].update(error="free_feature_limit_reached", state="FREE", reset_at=opens.isoformat())
    if offer:
        data["lesson_limit"]["offer"] = {"door": "lesson_limit", "offer": offer, "opens_at": opens.isoformat(),
                                         "free_path": "wait", "back_to": "lesson", "practice": practice}
    return data


class Host:
    """One course page with a spent lesson limit and every new request recorded."""

    def __init__(self, page, prefix, data, *, trial=200, discount=False):
        self.page, self.prefix, self.data = page, prefix, data
        self.trial, self.discount = trial, discount
        self.reports, self.trials, self.discounts, self.starts, self.errors = [], [], [], [], []
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        page.route(re.compile(r".*/api/v3/(pwa/)?(preferences|trial/start|lesson/start)$"), self.serve)
        page.route(re.compile(r".*/(exit-offer)$"), self.exit_offer)

    def serve(self, route):
        path, body = urlsplit(route.request.url).path, route.request.post_data_json or {}
        assert path.startswith(self.prefix), path
        if path.endswith("/preferences"):
            if "pro_offer" in body:
                self.reports.append((body["pro_offer"]["offer"], body["pro_offer"]["action"]))
            route.fulfill(json={"ok": True})
        elif path.endswith("/trial/start"):
            self.trials.append(route.request.headers.get("x-hsk-offer-door"))
            ends = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
            route.fulfill(status=self.trial, json={"ok": self.trial == 200, "ends_at": ends})
        else:
            self.starts.append(body)
            route.fulfill(json={"ok": True, "allowed": True, "lesson_session_id": "qa"})

    def exit_offer(self, route):
        self.discounts.append(route.request.post_data_json)
        route.fulfill(json={"ok": True, "available": self.discount, "accepted": True, "percent": 20})

    def tap(self):
        self.page.wait_for_function("!!window.HskProOffer")
        self.page.locator('.node[data-lesson-order="3"]').click()
        self.page.locator(SHEET).wait_for()
        return self.page.locator("#hsk-pro-offer")


class PwaCourse(ScreenPage):
    data = None

    def serve(self, route):
        if urlsplit(route.request.url).path == "/api/v3/pwa/course/map":
            route.fulfill(json=self.data)
        else:
            super().serve(route)


@pytest.fixture(params=["telegram", "pwa"])
def course(request, browser):  # noqa: F811
    def build(data, lang="uz", width=390, **options):
        data["user"]["language"] = lang
        if request.param == "telegram":
            page = browser.new_context(viewport={"width": width, "height": 844}, is_mobile=True,
                                       reduced_motion="reduce").new_page()
            page.set_default_timeout(12000)
            route_static_files(page)
            _mock_drill_environment(page, level="hsk1")
            mock_telegram_ready(page, user_id=1001)
            mock_price_preview(page)
            mock_course_map(page, level="hsk1")
            mock_learning_audio(page)
            page.route("**/api/v3/course-tracks", lambda r: json_response(r, _promo_status()))
            page.add_init_script("localStorage.setItem('hsk_v3_onb','1');")
            page.route(re.compile(r".*/api/v3/map(\?.*)?$"), lambda r: json_response(r, data))
            host = Host(page, "/api/v3/", data, **options)
            page.goto(app_url(f"/course-v3.html?lang={lang}&level=hsk1&onboarded=1"), wait_until="networkidle")
        else:
            fixture = PwaCourse(lang, eligible=True)
            fixture.data = data
            opened = fixture.open(browser, width)
            host = Host(opened, "/api/v3/pwa/", data, **options)
        host.name = request.param
        return host
    return build


def shot(host, name):
    folder = os.getenv("HSK_QA_SCREENSHOT_DIR")
    if folder:
        Path(folder).mkdir(parents=True, exist_ok=True)
        host.page.screenshot(path=str(Path(folder) / f"{host.name}-{name}.png"))


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
@pytest.mark.parametrize("width", [390, 320])
def test_the_free_pro_opens_and_leads_back_to_the_lesson(course, lang, width):
    host, text = course(offered("trial"), lang, width), words(lang)
    sheet = host.tap()
    assert sheet.get_by_role("heading").inner_text() == text["proOffer.title"]
    assert sheet.locator(".po-card").count() == 3
    assert sheet.locator(".po-go").inner_text().lower() == text["proOffer.start"].lower()
    assert sheet.locator(".po-later").inner_text().lower() == text["proOffer.laterTomorrow"].lower()
    assert sheet.locator(".po-wait span").inner_text().lower() == text["proOffer.tomorrow"].lower()
    # Every line of text stays inside its own card or button, and a card has the drawn size.
    fit = sheet.evaluate("""node => [...node.querySelectorAll('.po-card, button')].filter(box => {
        const outer = box.getBoundingClientRect(), text = new Range(); text.selectNodeContents(box);
        return [...text.getClientRects()].some(r => r.width && (r.left < outer.left - 13 || r.right > outer.right + 13)) ||
          [...box.querySelectorAll('b, span')].some(el => { text.selectNodeContents(el); const r = text.getBoundingClientRect();
            return r.left < outer.left + 4 || r.right > outer.right - 4 || r.bottom > outer.bottom - 4; });
      }).map(box => box.textContent)""")
    assert fit == [], fit
    widths = sheet.locator(".po-card").evaluate_all("cards => cards.map(card => Math.round(card.offsetWidth))")
    assert max(widths) - min(widths) <= 1, widths
    shot(host, f"trial-{lang}-{width}")
    sheet.locator(".po-go").click()
    host.page.locator("#hsk-pro-opened").wait_for()
    shot(host, f"opened-{lang}-{width}")
    assert sheet.count() == 0
    assert host.trials == ["lesson_limit"]
    host.page.wait_for_function("document.querySelector('#flow.on,#sheet.on')")
    assert host.reports == [("trial", "shown"), ("trial", "accept")]
    assert host.discounts == []
    assert host.errors == []


@pytest.mark.parametrize("way", ["button", "back", "escape", "outside"])
def test_putting_it_off_closes_at_once_and_never_shows_the_discount_for_a_free_pro(course, way):
    host = course(offered("trial", practice=False), discount=True)
    sheet = host.tap()
    assert sheet.locator(".po-card").count() == 2
    assert host.page.evaluate("NavBack.top().id") == "hsk-pro-offer"
    if way == "button":
        sheet.locator(".po-later").click()
    elif way == "back":
        host.page.evaluate("NavBack.pop?NavBack.pop():history.back()")
    elif way == "escape":
        host.page.keyboard.press("Escape")
    else:
        host.page.mouse.click(200, 20)
    host.page.wait_for_function("!document.querySelector('#hsk-pro-offer')")
    host.page.wait_for_timeout(250)
    assert host.reports == [("trial", "shown"), ("trial", "later")]
    assert host.discounts == [] and host.starts == []
    assert host.page.locator("#hsk-inline-pro:visible").count() == 0
    # The next tap offers it again: putting it off ends nothing.
    host.tap()
    assert host.errors == []


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_the_price_offer_brings_the_discount_only_after_it_is_put_off(course, lang):
    host, text = course(offered("price"), lang, discount=True), words(lang)
    sheet = host.tap()
    assert sheet.locator(".po-go").inner_text().lower() == text["proOffer.buy"].lower()
    shot(host, f"price-{lang}")
    sheet.locator(".po-later").click()
    root = host.page.locator("#hsk-inline-pro")
    root.locator(".hip-primary").wait_for()
    assert root.get_attribute("data-screen") == "exit"
    mini = json.loads((ROOT / f"localization/ui/{lang}/miniapp.json").read_text())["messages"]
    assert root.get_by_role("heading", name=mini["ui.subscription.inlinePro.exitTitle"]).is_visible()
    assert host.discounts == [{"action": "view", "source": "v3_locked_lesson"}]
    shot(host, f"discount-{lang}")
    root.locator(".hip-secondary, .hip-actions button:not(.hip-primary)").first.click()
    root.wait_for(state="hidden")
    assert host.errors == []


def test_a_word_is_never_broken_on_a_small_phone(course):
    sheet = course(offered("trial"), "ru", 320).tap()
    lines = sheet.locator(".po-card b").evaluate_all("""names => names.map(name => {
        const text = new Range(); text.selectNodeContents(name);
        return new Set([...text.getClientRects()].map(r => Math.round(r.top))).size - name.textContent.trim().split(' ').length; })""")
    assert max(lines) <= 0, lines


def test_a_wide_window_shows_the_offer_in_its_middle(course):
    host = course(offered("trial"))
    host.tap()
    host.page.set_viewport_size({"width": 1280, "height": 720})
    host.page.wait_for_function("""() => { const box = document.querySelector('#hsk-pro-offer .po-sheet').getBoundingClientRect();
        return box.width === 560 && Math.abs(box.left + box.right - innerWidth) < 2 && Math.abs(box.top + box.bottom - innerHeight) < 2 && box.top > 0; }""")
    shot(host, "wide-offer")
    assert host.errors == []


def test_buying_opens_the_existing_pro_window(course):
    host = course(offered("price"))
    host.tap().locator(".po-go").click()
    host.page.locator("#hsk-inline-pro:visible").wait_for()
    assert host.reports == [("price", "shown"), ("price", "accept")]
    assert host.discounts == [] and host.errors == []


@pytest.mark.parametrize("width,lang",[(320,"uz"),(390,"ru"),(430,"tj")])
def test_price_offer_first_frame_joins_pending_preview_and_never_paints_old_plans(course,width,lang):
    host=course(offered("price"),lang,width)
    page=host.page
    page.set_viewport_size({"width":width,"height":568 if width==320 else 844})
    pending=[]
    opens=[]
    def record(route):
        payload=route.request.post_data_json
        if route.request.url.endswith("/inline-opened") or payload.get("event")=="pwa_pro_opened":
            opens.append(payload)
        route.fulfill(json={"ok":True})
    page.route(re.compile(r".*/(?:inline-opened|inline-event)$"),record)
    page.route(re.compile(r".*/(?:subscription-miniapp|pwa/subscription)/overview$"),lambda r:pending.append(r))
    sheet=host.tap()
    for _ in range(100):
        if pending: break
        page.wait_for_timeout(20)
    assert len(pending)==1 and pending[0].request.post_data_json["inline_preview"]
    # Sample the actual click task before any network response or timer.
    first=sheet.locator(".po-go").evaluate("""btn=>{const start=performance.now();btn.click();
      const root=document.querySelector("#hsk-inline-pro"), css=getComputedStyle(root);
      return {dark:root.classList.contains("hip-pricing"),opaque:css.opacity,
        loading:root.dataset.screen,covered:!document.querySelector("#hsk-pro-offer"),
        images:root.querySelector(".hip-panda").getBoundingClientRect().width,
        payDisabled:root.querySelector(".hip-primary").disabled,ms:performance.now()-start}}""")
    assert first["dark"] and first["opaque"]=="1" and first["loading"]=="loading"
    assert first["covered"] and first["images"]==0 and first["payDisabled"]
    root=page.locator("#hsk-inline-pro")
    page.wait_for_timeout(300)
    assert len(pending)==1, "the tap must join the verified same-source preview"
    assert root.locator("button.hip-plan").count()==0
    from tests.e2e.test_pwa_pro_sheet import overview
    data=overview()
    data["prices"]={"visa":{t:{"currency":"TJS","base_amount":p,"final_amount":p}
                             for t,p in [("10_days",19),("1_month",49),("3_months",99)]}}
    pending[0].fulfill(json=data)
    real=root.locator("button.hip-plan")
    real.first.wait_for()
    assert real.first.get_attribute("data-plan")=="12_months"
    assert root.locator('[data-plan="1_month"]').get_attribute("aria-pressed")=="true"
    assert len(opens)==1 and opens[0]["source"]=="v3_locked_lesson" and opens[0]["attempt_id"]
    assert len(pending)==1 and not root.locator(".hip-primary").is_disabled()
    region=root.locator(".hip-region")
    region.select_option("tj")
    assert real.first.get_attribute("data-plan")=="3_months"
    real.first.click()
    assert root.locator('[data-plan="3_months"]').get_attribute("aria-pressed")=="true"
    assert "99.00 TJS" in real.first.inner_text()
    region.select_option("other")
    assert real.first.get_attribute("data-plan")=="12_months" and len(pending)==1
    assert root.locator(".hip-actions > .hip-region + .hip-primary").count()==1
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert root.locator(".hip-actions").bounding_box()["y"]>=0
    assert host.discounts==[] and host.errors==[]
    print(f"{host.name} {width}: click-to-shell {first['ms']:.1f}ms; overview=1")
    shot(host,f"limit-prices-{lang}-{width}")


def test_the_practice_card_opens_practice(course):
    host = course(offered("trial"))
    host.tap().locator(".po-practice").click()
    host.page.wait_for_function("SCREEN==='mashq'&&!document.querySelector('#hsk-pro-offer')")
    assert host.errors == []


def test_a_refused_trial_turns_into_the_price(course):
    host, text = course(offered("trial"), trial=409), words("uz")
    sheet = host.tap()
    sheet.locator(".po-go").click()
    sheet.get_by_role("alert").wait_for()
    assert sheet.locator(".po-go").inner_text().lower() == text["proOffer.buy"].lower()
    assert host.starts == [] and host.errors == []


@pytest.mark.parametrize("offer", [None, "none", "expired"])
def test_without_an_offer_the_old_window_opens(course, offer):
    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    data = offered("trial", opens=past) if offer == "expired" else offered(offer)
    host = course(data)
    if offer is None:
        host.page.wait_for_timeout(300)
        assert host.page.evaluate("!window.HskProOffer")
    else:
        host.page.wait_for_function("!!window.HskProOffer")
    host.page.locator('.node[data-lesson-order="3"]').click()
    host.page.locator("#hsk-inline-pro:visible, #paywall.on").first.wait_for()
    assert host.page.locator("#hsk-pro-offer").count() == 0
    assert host.reports == [] and host.errors == []


def test_a_phone_with_a_wrong_clock_and_zone_shows_the_learners_own_hour(course):
    # The phone runs two days ahead: by its own clock the lessons would be open already.
    ahead, home = timedelta(days=2), timezone(timedelta(hours=14))
    today = (datetime.now(timezone.utc) - ahead).astimezone(home).replace(hour=5, minute=30, second=0, microsecond=0)
    host = course(offered("trial", opens=(today + timedelta(days=2)).astimezone(timezone.utc)))
    host.page.evaluate("ahead => { SERVER_AHEAD = -ahead; LEARNER_ZONE = {phone: phoneZone(), zone: 'Etc/GMT-14'}; }",
                       ahead.total_seconds() * 1000)
    sheet = host.tap()
    assert sheet.locator(".po-wait span").inner_text() == "05:30"
    assert sheet.locator(".po-later").inner_text().lower() == words("uz")["proOffer.later"].lower()
    assert host.errors == []


def crowned(offer, left=2):
    """The course while lessons are still left: the server shows the crown and what is behind it."""
    data = _checkpoint_map("hsk1", allowed=True)
    data["lesson_limit"].update(allowed=True, state="FREE", limit=2, remaining=left, reset_at=None, icon=True)
    data["lesson_limit"]["offer"] = {"door": "lesson_icon", "offer": offer, "opens_at": None, "free_path": "wait",
                                     "back_to": "course", "practice": True, "left": left}
    return data


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
@pytest.mark.parametrize("width", [390, 320])
def test_the_crown_opens_the_limit_while_lessons_are_left(course, lang, width):
    host, text = course(crowned("trial"), lang, width), words(lang)
    crown = host.page.locator("#limicon")
    title = text["proOffer.left"].replace("{count}", "2")
    assert crown.get_attribute("aria-label") == title and crown.locator("rect").count() == 2
    box = crown.bounding_box()
    assert box["width"] >= 44 and box["height"] >= 44 and box["x"] + box["width"] <= width
    assert host.page.locator("#goalring").count() == 0
    look = host.page.locator(".htop .p45-progress-chip").evaluate_all(
        "chips => chips.map(chip => [getComputedStyle(chip).backgroundColor, getComputedStyle(chip).borderTopWidth])")
    assert look == [["rgba(0, 0, 0, 0)", "0px"]]
    shot(host, f"crown-{lang}-{width}")
    crown.click()
    sheet = host.page.locator("#hsk-pro-offer")
    sheet.locator(".po-sheet").wait_for()
    assert sheet.get_by_role("heading").inner_text() == title
    assert sheet.locator(".po-wait span").inner_text() == "2"
    assert sheet.locator(".po-later").inner_text().lower() == text["proOffer.later"].lower()
    shot(host, f"crown-sheet-{lang}-{width}")
    sheet.locator(".po-go").click()
    host.page.locator("#hsk-pro-opened").wait_for()
    host.page.wait_for_timeout(250)
    # It stopped no lesson, so the learner stays on the course.
    assert host.trials == ["lesson_icon"] and host.starts == []
    assert host.page.evaluate("SCREEN") == "course"
    assert host.errors == []


def test_leaving_a_lesson_reads_the_lessons_left_again(course):
    host = course(crowned("trial"))
    host.page.wait_for_function("!!window.HskProOffer")
    # The server counted the lesson when it opened; the learner stops half way.
    host.data["lesson_limit"].update(remaining=1)
    host.page.evaluate("App.exitFlow()")
    host.page.wait_for_function("document.querySelectorAll('#limicon rect[fill=\"#2FA06A\"]').length === 1")
    # The free Pro came on meanwhile: its answer has no crown.
    host.data["lesson_limit"].update(allowed=True, state="TRIAL_ACTIVE", remaining=None, limit=None, icon=False)
    host.data["lesson_limit"].pop("offer")
    host.page.evaluate("App.exitFlow()")
    host.page.locator("#limicon").wait_for(state="detached")
    assert host.errors == []


def test_the_bars_under_the_crown_count_the_lessons(course):
    host = course(crowned("trial"))
    bars = """([left, limit]) => { MAP.lesson_limit.remaining = left; MAP.lesson_limit.limit = limit; renderCourse();
        return [...document.querySelectorAll('#limicon rect')].map(bar => bar.getAttribute('fill') + ' ' + bar.getAttribute('width')); }"""
    green, grey, red = "#2FA06A", "#E2D8C5", "#E04A40"
    assert host.page.evaluate(bars, [2, 2]) == [f"{green} 21.5"] * 2
    assert host.page.evaluate(bars, [1, 2]) == [f"{green} 21.5", f"{grey} 21.5"]
    assert host.page.evaluate(bars, [0, 2]) == [f"{red} 21.5"] * 2
    assert host.page.evaluate(bars, [5, 10]) == [f"{grey} 46", f"{green} 23"]  # the free Pro has ten
    assert host.page.evaluate(bars, [0, 10]) == [f"{red} 46"]
    assert host.errors == []


def test_leaving_the_crown_brings_no_discount_and_buying_opens_the_plans(course):
    host = course(crowned("price", left=1), discount=True)
    host.page.locator("#limicon").click()
    host.page.locator("#hsk-pro-offer .po-later").click()
    host.page.wait_for_timeout(300)
    assert host.discounts == [] and host.page.locator("#hsk-inline-pro:visible, #hsk-pro-offer").count() == 0
    host.page.locator("#limicon").click()
    host.page.locator("#hsk-pro-offer .po-go").click()
    host.page.locator("#hsk-inline-pro:visible").wait_for()
    assert host.reports == [("price", "shown"), ("price", "later"), ("price", "shown"), ("price", "accept")]
    assert host.errors == []


def test_the_crown_of_a_spent_day_opens_the_same_window_as_the_lesson(course):
    data = offered("trial")
    data["lesson_limit"].update(icon=True, limit=2, remaining=0)
    host, title = course(data), words("uz")["proOffer.title"]
    crown = host.page.locator("#limicon")
    assert crown.get_attribute("aria-label") == title
    crown.click()
    host.page.locator(SHEET).wait_for()
    assert host.page.locator("#hsk-pro-offer").get_by_role("heading").inner_text() == title
    assert host.errors == []


def test_without_the_servers_word_there_is_no_crown(course):
    host = course(offered(None))
    assert [chip.get_attribute("data-progress") for chip in host.page.locator("#s-course .htop [data-progress]").all()] == ["streak"]
    assert host.page.locator("#limicon, #goalring").count() == 0
    assert host.errors == []


def test_the_window_opens_without_a_network(course):
    host = course(offered("trial"))
    host.page.wait_for_function("!!window.HskProOffer")
    host.page.context.set_offline(True)
    host.page.unroute_all(behavior="ignoreErrors")
    assert host.tap().locator(".po-card").count() == 3


def test_pending_price_module_keeps_back_and_cannot_open_after_cancellation(course):
    host=course(offered("price"))
    sheet=host.tap()
    page=host.page
    # An offered price is already on screen; hold the module needed by Buy.
    # Telegram starts installing its real lazy script as soon as the offer is
    # shown. Settle that install before we hold the Buy loader; otherwise the
    # untouched script can restore the global between setup and the user's tap.
    page.evaluate("""async () => { const pro=await CHECKOUT_LAYER_HOST.sheet();window.HSKPwaInlinePro=null;
      window.__heldBuyLoads=0;
      const loading=new Promise(resolve=>window.__releasePro=()=>{window.HSKPwaInlinePro=pro;resolve(pro)});
      CHECKOUT_LAYER_HOST.sheet=()=>{window.__heldBuyLoads++;return loading}; }""")
    sheet.locator(".po-go").click()
    assert page.evaluate("window.__heldBuyLoads")==1
    assert sheet.locator(".po-go").is_disabled()
    assert sheet.locator(".po-go").text_content()==words("uz")["subscriptionPage.pricesLoading"]
    sheet.locator(".po-later").click()
    sheet.wait_for(state="detached")
    page.evaluate("window.__releasePro()")
    page.wait_for_timeout(150)
    assert not page.locator("#hsk-inline-pro:visible").count()
    assert not host.discounts
