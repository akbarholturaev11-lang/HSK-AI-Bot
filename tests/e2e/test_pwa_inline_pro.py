"""Real-browser contract for the PWA inline Pro UX with controlled payment endpoints."""
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest

playwright = pytest.importorskip("playwright.sync_api")
STATIC = Path(__file__).resolve().parents[2] / "app/static"
ORIGIN = "https://hsk-inline-pro-qa.invalid"


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
@pytest.mark.parametrize("width", [320, 390, 430])
def test_owner_header_support_email_and_exit_offer(lang, width):
    from tests.e2e.test_pwa_inline_pro_routes import _serve, _markup
    messages = json.loads((STATIC.parents[1] / "localization/ui" / lang / "miniapp.json").read_text())["messages"]
    course = json.loads((STATIC.parents[1] / "localization/ui" / lang / "course.json").read_text())["messages"]
    offers, starts = [], []

    def serve(route):
        path = urlsplit(route.request.url).path
        if path == "/iphone-pwa/course":
            route.fulfill(content_type="text/html", body=_markup(path))
        elif path.endswith("/overview"):
            data = _overview(); data["lava"]["email"] = ""
            data["support_url"] = "https://support.example.invalid/contact"
            route.fulfill(json=data)
        elif path.endswith("/exit-offer"):
            offers.append(route.request.post_data_json["action"])
            route.fulfill(json={"ok":True,"available":True,"accepted":True,"percent":20})
        elif path.endswith("/lava/start"):
            starts.append(route.request.post_data_json)
            route.fulfill(status=500,json={"ok":False})
        else:
            _serve(route)

    with playwright.sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        page = browser.new_page(viewport={"width":width,"height":844}, reduced_motion="reduce")
        errors=[]; page.on("pageerror", lambda error:errors.append(str(error)))
        page.route("**/*", serve)
        page.goto(ORIGIN + "/iphone-pwa/course")
        page.evaluate("lang=>{window.open=(...args)=>{window.__supportOpen=args};HSKPwaInlinePro.open({source:'v3_locked_lesson',lang})}",lang)
        root=page.locator("#hsk-inline-pro")
        root.locator(".hip-plan").first.wait_for()
        root.locator(".hip-region").select_option("other")
        assert root.locator(".hip-close").is_visible()
        assert root.locator(".hip-back").is_hidden()
        metrics=root.evaluate("""node=>{
            const brand=node.querySelector('.hip-brand'),range=new Range();range.selectNodeContents(brand);
            const title=range.getBoundingClientRect(),left=node.querySelector('.hip-close').getBoundingClientRect(),
              right=node.querySelector('.hip-support').getBoundingClientRect(),bar=node.querySelector('.hip-toolbar').getBoundingClientRect();
            return {center:Math.abs((title.left+title.right)/2-(bar.left+bar.right)/2),
              clear:title.left>=left.right&&title.right<=right.left,hit:Math.min(left.width,left.height,right.width,right.height)}
        }""")
        assert metrics["center"]<1 and metrics["clear"] and metrics["hit"]>=44,metrics

        def shot(state):
            output=os.getenv("HSK_QA_SCREENSHOT_DIR")
            if output and width==390:
                Path(output).mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(Path(output)/f"pwa-{state}-{lang}.png"))

        shot("limit")
        root.locator(".hip-support").click()
        assert root.get_attribute("data-screen")=="support"
        assert root.locator(".hip-close").is_hidden()
        assert root.locator(".hip-back").is_visible()
        assert root.get_by_text(course["subscriptionPage.supportText"],exact=True).is_visible()
        assert page.evaluate("window.__supportOpen===undefined")
        root.locator(".hip-primary").click()
        assert page.evaluate("window.__supportOpen")==["https://support.example.invalid/contact","_blank","noopener,noreferrer"]
        shot("support");root.locator(".hip-back").click()
        root.locator('[data-plan="12_months"]').click()
        root.locator(".hip-primary").click()
        root.locator("input[type=email]").wait_for()
        assert root.locator(".hip-small").count()==0
        assert root.locator(".hip-close").is_hidden()
        shot("email");root.locator(".hip-back").click()
        assert root.locator('[data-plan="12_months"]').get_attribute("aria-pressed")=="true"
        root.locator(".hip-close").click()
        root.get_by_role("heading",name=messages["ui.subscription.inlinePro.exitTitle"]).wait_for()
        assert root.locator(".hip-close").is_hidden()
        assert root.locator(".hip-actions .hip-small").count()==0
        # The offer is a small sheet over the page: no toolbar, and «Later» leaves for good.
        assert root.locator(".hip-back").is_hidden()
        shot("exit");root.locator(".hip-secondary").click()
        root.wait_for(state="hidden")
        assert offers==["view"] and starts==[]
        assert not errors,errors
        browser.close()


def _overview(discount=False):
    terms = (
        ("1_month", "10.00"),
        ("3_months", "27.00"),
        ("6_months", "50.00"),
        ("12_months", "90.00"),
    )
    plans = []
    for code, value in terms:
        row = {"plan_type": code, "currency": "USD",
               "amount": f"{float(value)*0.8:.2f}" if discount else value}
        if discount:
            row.update(base_amount=value, discount_percent=20)
        plans.append(row)
    return {"ok": True, "lava": {"mode": "both", "plans": plans, "email": "buyer@example.com"}}


def test_limit_keeps_other_terms_and_real_exit_discount():
    seen = []
    def respond(route):
        path = urlsplit(route.request.url).path
        if path == "/iphone-pwa/course":
            route.fulfill(status=200, content_type="text/html", body="""
                <!DOCTYPE html><html lang="ru"><head>
                <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="/course_v3_data/iphone-pwa-inline-pro.css?v=qa">
                <link rel="stylesheet" href="/assets/characters/hsk-pro-panda.css?v=qa">
                <script src="/assets/characters/hsk-character-pack.js?v=qa"></script>
                <script src="/assets/characters/hsk-pro-panda.js?v=qa"></script>
                </head><body><button id="starter">open</button>
                <script src="/course_v3_data/hsk-miniapp-i18n.js?v=qa"></script>
                <script src="/course_v3_data/hsk-course-i18n.js?v=qa"></script>
                <script src="/course_v3_data/hsk-subscription-presentation.js?v=qa"></script>
                <script src="/course_v3_data/iphone-pwa-inline-pro.js?v=qa"></script>
                </body></html>""")
            return
        if path == "/api/v3/pwa-auth/session":
            route.fulfill(status=200, json={"ok": True, "user_id": 7, "csrf": "qa-csrf"})
            return
        if path == "/api/v3/pwa/subscription/inline-event":
            payload = json.loads(route.request.post_data or "{}")
            assert route.request.headers["x-hsk-pwa-csrf"] == "qa-csrf"
            seen.append(("event", payload["event"]))
            route.fulfill(status=200, json={"ok": True,"recorded": True})
            return
        if path == "/api/v3/pwa/subscription/overview":
            payload = json.loads(route.request.post_data or "{}")
            assert route.request.headers["x-hsk-pwa-csrf"] == "qa-csrf"
            assert payload["inline_preview"] is True
            seen.append(("overview", payload["mode"]))
            route.fulfill(status=200, json=_overview(payload.get("mode") == "exit_discount"))
            return
        if path == "/api/v3/pwa/subscription/exit-offer":
            payload = json.loads(route.request.post_data or "{}")
            seen.append(("offer", payload["action"]))
            route.fulfill(status=200, json={"ok": True, "available": True, "percent": 20})
            return
        if path.startswith("/api/"):
            route.fulfill(status=404, json={"error": "unknown"})
            return
        file = STATIC / path.lstrip("/")
        if file.is_file():
            mime, _ = mimetypes.guess_type(file)
            route.fulfill(path=str(file), content_type=mime or "application/octet-stream")
            return
        route.fulfill(status=404, body="")

    with playwright.sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        page = browser.new_context(**pw.devices["iPhone 13"]).new_page()
        page.set_default_timeout(8000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route("**/*", respond)
        page.goto(ORIGIN + "/iphone-pwa/course")
        page.evaluate("HSKPwaInlinePro.open({source:'v3_locked_lesson',lang:'ru'})")
        assert page.get_by_role("heading", name="Уроки на сегодня закончились").is_visible()
        assert page.locator("#hsk-inline-pro .hip-panda svg").is_visible()
        assert page.locator("#hsk-inline-pro .hip-benefit").count() == 3
        # Ordinary Pro uses the same canonical head with a gold card, never a red ticket.
        panda = page.locator("#hsk-inline-pro .hip-panda")
        assert panda.locator("svg.hpp-char.hp-pro").get_attribute("viewBox") == "-6 -8 112 116"
        assert panda.locator(".hp-head circle[cx='50'][cy='40'][r='29']").count() == 1
        assert panda.locator("svg text").text_content() == "PRO"
        assert page.locator("#hsk-inline-pro .hip-panda").get_attribute("data-pose") == "pro"
        # Opening focuses the dialog itself, never a button with a focus ring.
        assert page.evaluate("document.activeElement.classList.contains('hip-sheet')")
        # iPhone full viewport, not a partial-height bottom sheet.
        layout = page.evaluate("""() => {
            const r=document.getElementById("hsk-inline-pro").getBoundingClientRect();
            const s=document.querySelector("#hsk-inline-pro .hip-sheet").getBoundingClientRect();
            return {rootW:r.width,rootH:r.height,sheetW:s.width,sheetH:s.height,
              vw:window.innerWidth,vh:window.innerHeight,
              background:getComputedStyle(document.getElementById("hsk-inline-pro")).backgroundColor};
        }""")
        assert abs(layout["rootW"] - layout["vw"]) <= 2
        assert abs(layout["rootH"] - layout["vh"]) <= 2
        assert abs(layout["sheetH"] - layout["vh"]) <= 2
        assert layout["background"] == "rgb(253, 249, 240)"
        assert page.locator("#hsk-inline-pro").evaluate(
            "(node) => getComputedStyle(node).animationName"
        ) != "none"
        page.locator("#hsk-inline-pro button.hip-plan").first.wait_for()
        assert page.locator("#hsk-inline-pro button.hip-plan").count() == 2
        assert "1 месяц" in page.locator("#hsk-inline-pro .hip-body").inner_text()
        assert "1 год" in page.locator("#hsk-inline-pro .hip-body").inner_text()
        assert "12.99" in page.locator("#hsk-inline-pro .hip-body").inner_text()
        assert page.locator("#hsk-inline-pro .hip-region").is_visible()
        assert page.locator("#hsk-inline-pro .hip-reference-note").count() == 0
        assert page.get_by_role("button", name="Другие тарифы").is_visible()
        # One centered brand sits between the left navigation and right support.
        no_overlap=page.evaluate("""() => {
            const h=document.querySelector("#hsk-inline-pro .hip-brand").getBoundingClientRect();
            const a=document.querySelector("#hsk-inline-pro .hip-close").getBoundingClientRect();
            const b=document.querySelector("#hsk-inline-pro .hip-support").getBoundingClientRect();
            return h.width-128 <= b.left-a.right && Math.abs((h.left+h.right)/2-innerWidth/2)<1;
        }""")
        assert no_overlap
        # The limit retains More, which lists all enabled terms without a provider detour.
        page.get_by_role("button", name="Другие тарифы").click()
        assert page.get_by_role("heading", name="Другие тарифы").is_visible()
        assert page.locator("#hsk-inline-pro button.hip-plan").count() == 4
        assert page.locator("#hsk-inline-pro .hip-method").count() == 0
        assert "lava" not in page.locator("#hsk-inline-pro").inner_text().lower()
        assert page.locator("#hsk-inline-pro .hip-plan .per").count() == 0
        page.locator("#hsk-inline-pro button.hip-plan").nth(1).click()
        assert page.locator("#hsk-inline-pro button.hip-plan").nth(1).get_attribute("aria-pressed") == "true"
        page.locator("#hsk-inline-pro .hip-back").click()
        page.locator("#hsk-inline-pro .hip-close").click()
        page.get_by_role("button", name="Оформить сейчас").wait_for()
        assert panda.get_attribute("data-pose") == "gift"
        assert panda.locator("svg.hip-pd-char.hp-pro text").text_content() == "−20%"
        assert panda.locator(".hp-head circle[cx='50'][cy='40'][r='29']").count() == 1
        assert panda.locator(".hp-scarf").count() == 0
        page.get_by_role("button", name="Оформить сейчас").click()
        page.locator("#hsk-inline-pro button.hip-plan").first.wait_for()
        assert page.locator("#hsk-inline-pro button.hip-plan").count() == 2
        assert "8.00 USD" in page.locator("#hsk-inline-pro .hip-body").inner_text()
        assert page.locator("#hsk-inline-pro button.hip-plan .comparison").first.inner_text() == "10.00"
        assert ("offer", "view") in seen
        assert ("offer", "claim") in seen
        assert ("overview", "exit_discount") in seen
        page.wait_for_load_state("networkidle")
        assert ("event", "pwa_pro_opened") in seen
        assert ("event", "pwa_pro_more_opened") in seen
        assert ("event", "pwa_pro_plan_selected") in seen
        assert ("event", "pwa_pro_exit_offered") in seen
        assert ("event", "pwa_pro_exit_claimed") in seen
        page.locator("#hsk-inline-pro .hip-back").click()
        assert page.locator("#hsk-inline-pro").is_hidden()
        assert not errors
        browser.close()


def _serve_static(route, path):
    file = STATIC / path.lstrip("/")
    if file.is_file():
        mime, _ = mimetypes.guess_type(file)
        route.fulfill(path=str(file), content_type=mime or "application/octet-stream")
        return
    route.fulfill(status=404, body="")


@pytest.mark.parametrize("lava,expected", [
    (None, "manual"),
    ({"mode": "both", "plans": [{"plan_type": "1_month", "currency": "USD", "amount": "10.00"}],
      "blocked_reason": "subscription_active"}, "status"),
])
def test_inline_pro_manual_only_and_blocked_states_are_honest(lava, expected):
    def respond(route):
        path = urlsplit(route.request.url).path
        if path == "/iphone-pwa/course":
            route.fulfill(status=200, content_type="text/html", body="""
                <!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="/course_v3_data/iphone-pwa-inline-pro.css?v=qa">
                </head><body><script src="/course_v3_data/hsk-subscription-presentation.js?v=qa"></script>
                <script src="/course_v3_data/iphone-pwa-inline-pro.js?v=qa"></script>
                </body></html>""")
            return
        if path == "/api/v3/pwa-auth/session":
            route.fulfill(status=200, json={"ok": True, "user_id": 7, "csrf": "qa-csrf"})
            return
        if path == "/api/v3/pwa/subscription/overview":
            route.fulfill(status=200, json={"ok": True, "lava": lava})
            return
        if path == "/api/v3/pwa/subscription/inline-event":
            route.fulfill(status=200, json={"ok": True})
            return
        if path.startswith("/iphone-pwa/checkout"):
            route.fulfill(status=200, content_type="text/html", body="<body>manual</body>")
            return
        if path.startswith("/api/"):
            route.fulfill(status=404, json={"error": "unknown"})
            return
        _serve_static(route, path)

    with playwright.sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        page = browser.new_context(**pw.devices["iPhone 13"]).new_page()
        page.set_default_timeout(8000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route("**/*", respond)
        page.goto(ORIGIN + "/iphone-pwa/course")
        page.evaluate("HSKPwaInlinePro.open({source:'v3_locked_lesson',lang:'ru'})")
        if expected == "manual":
            # Card checkout off: no fake "unavailable" error, the one CTA opens
            # the regular receipt checkout inside the same Pro surface.
            cta = page.get_by_role("button", name="Получить Pro")
            cta.wait_for()
            assert page.locator("#hsk-inline-pro .hip-error").count() == 0
            assert "недоступны" not in page.locator("#hsk-inline-pro").inner_text()
            assert page.get_by_role("button", name="Другие тарифы").count() == 0
            cta.click()
            frame = page.locator("#hsk-inline-pro iframe")
            frame.wait_for(state='attached')
            assert "inline_manual=1" in frame.get_attribute("src")
            assert page.locator("#hsk-inline-pro .hip-back").is_hidden()
            page.evaluate("HSKPwaInlinePro.closeEmbeddedCheckout(document.querySelector('#hsk-inline-pro iframe').contentWindow)")
            assert page.get_by_role("heading", name="Лимит исчерпан").is_visible()
        else:
            heading = page.get_by_role("heading", name="Проверьте текущий платёж или действующую подписку")
            heading.wait_for()
            assert page.locator("#hsk-inline-pro button.hip-plan").count() == 0
            assert page.locator("#hsk-inline-pro .hip-panda").get_attribute("data-pose") == "read"
            page.get_by_role("button", name="Вернуться к обучению").click()
            assert page.locator("#hsk-inline-pro").is_hidden()
        assert not errors, errors
        browser.close()


# One limit screen for the whole app; each section says its own words (owner, 2026-12-27).
LIMIT_SECTIONS = {
    "v3_locked_lesson": "lesson", "v3_lesson_icon": "crown", "v3_story_limit": "story", "v3_qa_limit": "ask",
    "v3_voice_limit": "voice", "v3_recognition_limit": "recognition", "v3_memorize_limit": "memorize",
    "v3_pronunciation_limit": "pronunciation", "v3_test_limit": "test", "v3_mistake_review": "mistakes",
}


@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_the_limit_screen_says_the_words_of_the_section(lang):
    catalog = json.loads((Path(__file__).resolve().parents[2] / f"localization/ui/{lang}/course.json").read_text(encoding="utf-8"))["messages"]
    prices = {"answer": True}

    def respond(route):
        path = urlsplit(route.request.url).path
        if path == "/iphone-pwa/course":
            route.fulfill(status=200, content_type="text/html", body="""
                <!DOCTYPE html><html><head><meta charset="utf-8">
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="/course_v3_data/iphone-pwa-inline-pro.css?v=qa">
                <script src="/course_v3_data/hsk-course-i18n.js?v=qa"></script>
                </head><body><script src="/course_v3_data/hsk-subscription-presentation.js?v=qa"></script>
                <script src="/course_v3_data/iphone-pwa-inline-pro.js?v=qa"></script>
                </body></html>""")
        elif path == "/api/v3/pwa-auth/session":
            route.fulfill(status=200, json={"ok": True, "user_id": 7, "csrf": "qa-csrf"})
        elif path == "/api/v3/pwa/subscription/overview":
            if prices["answer"]:
                route.fulfill(status=200, json=_overview())
        elif path.startswith("/api/"):
            route.fulfill(status=200, json={"ok": True, "available": False})
        else:
            _serve_static(route, path)

    def said():
        return page.evaluate("""() => {
            const all = s => [...document.querySelectorAll('#hsk-inline-pro ' + s)].map(e => e.textContent);
            return [all('h2')[0], all('.hip-summary')[0], ...all('.hip-benefit')]}""")

    with playwright.sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        page = browser.new_context(is_mobile=True, has_touch=True, viewport={"width": 320, "height": 568}).new_page()
        page.set_default_timeout(8000)
        errors, seen = [], set()
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route("**/*", respond)
        for source, section in {**LIMIT_SECTIONS, "v3_paywall": None}.items():
            for prices["answer"] in (False, True):  # the same words before and after the prices come
                page.goto(ORIGIN + "/iphone-pwa/course")
                page.evaluate("opts => HSKPwaInlinePro.open(opts)", {"source": source, "lang": lang})
                screen = "main" if prices["answer"] else "loading"
                page.locator(f'#hsk-inline-pro[data-screen="{screen}"]').wait_for()
                words = said()
                if section is None:
                    assert words[0] == {"uz": "Limit tugadi", "ru": "Лимит исчерпан", "tj": "Лимит тамом шуд"}[lang]
                else:
                    assert words == [catalog[f"limitPro.{section}.title"], catalog[f"limitPro.{section}.text"],
                                     *catalog[f"limitPro.{section}.lines"].split("|")]
                assert len(words) == 5 and all(words)
                # On the smallest phone a line stays one line and the prices are in sight above the button.
                assert page.evaluate("""() => {
                    const all = s => [...document.querySelectorAll('#hsk-inline-pro ' + s)].map(e => e.getBoundingClientRect());
                    return all('.hip-benefit').every(r => r.height < 30 && r.right <= innerWidth) &&
                        all('.hip-plan').every(r => r.bottom <= all('.hip-actions')[0].top)}"""), (source, lang)
            seen.add(tuple(words))
        assert len(seen) == len(LIMIT_SECTIONS) + 1, "no two sections say the same"
        assert not errors
        browser.close()


def test_inline_region_changes_use_verified_prices_without_overview_reload():
    seen = []
    owner = 7
    usd = [{"plan_type": "1_month", "currency": "USD", "amount": "10.00"}]
    rub = [{"plan_type": "1_month", "currency": "RUB", "amount": "900.00"}]
    overview = {
        "ok": True,
        "prices": {
            "visa": {"1_month": {"currency": "TJS", "final_amount": 49, "base_amount": 49}},
            "alipay": {"1_month": {"currency": "CNY", "final_amount": 35, "base_amount": 35}},
        },
        "card_prices": {
            "uz": {"1_month": {"currency": "UZS", "final_amount": 55000, "base_amount": 55000}},
            "ru": {"1_month": {"currency": "RUB", "final_amount": 500, "base_amount": 500}},
            "other": {"1_month": {"currency": "USD", "final_amount": 5, "base_amount": 5}},
        },
        "lava": {"mode": "both", "currency": "USD", "plans": usd,
                 "plans_by_currency": {"USD": usd, "RUB": rub}, "email": "test@example.com"},
    }

    def respond(route):
        path = urlsplit(route.request.url).path
        if path == "/iphone-pwa/course":
            route.fulfill(status=200, content_type="text/html", body="""
                <!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="/course_v3_data/iphone-pwa-inline-pro.css?v=qa">
                </head><body>
                <script src="/course_v3_data/hsk-miniapp-i18n.js?v=qa"></script>
                <script src="/course_v3_data/hsk-course-i18n.js?v=qa"></script>
                <script src="/course_v3_data/hsk-subscription-presentation.js?v=qa"></script>
                <script src="/course_v3_data/iphone-pwa-inline-pro.js?v=qa"></script>
                </body></html>""")
        elif path == "/api/v3/pwa-auth/session":
            route.fulfill(status=200, json={"ok": True, "user_id": owner, "csrf": f"qa-csrf-{owner}"})
        elif path == "/api/v3/pwa/subscription/overview":
            assert route.request.headers["x-hsk-pwa-csrf"] == f"qa-csrf-{owner}"
            seen.append("overview")
            route.fulfill(status=200, json={**overview, "lava": {
                **overview["lava"], "email": f"learner{owner}@example.com",
            }})
        elif path == "/iphone-pwa/checkout":
            seen.append(route.request.url)
            route.fulfill(status=200, content_type="text/html", body="<html><body>Manual checkout</body></html>")
        elif path == "/api/v3/pwa/subscription/inline-event":
            route.fulfill(status=200, json={"ok": True, "recorded": True})
        else:
            _serve_static(route, path)

    with playwright.sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        page = browser.new_context(**pw.devices["iPhone 13"]).new_page()
        page.set_default_timeout(8000)
        page.route("**/*", respond)
        page.goto(ORIGIN + "/iphone-pwa/course")
        page.evaluate("localStorage.setItem('hsk_sub_region_v1:pwa:7','tj')")
        page.evaluate("HSKPwaInlinePro.open({source:'v3_locked_lesson',lang:'ru'})")
        region = page.locator("#hsk-inline-pro .hip-region")
        region.wait_for()
        assert region.input_value() == "tj"
        assert "49.00 TJS" in page.locator("#hsk-inline-pro .hip-plan").first.inner_text()
        region.select_option("ru")
        assert "900.00 RUB" in page.locator("#hsk-inline-pro .hip-plan").first.inner_text()
        region.select_option("uz")
        assert "10.00 USD" in page.locator("#hsk-inline-pro .hip-plan").first.inner_text()
        region.select_option("cn")
        assert "35.00 CNY" in page.locator("#hsk-inline-pro .hip-plan").first.inner_text()
        assert seen.count("overview") == 1
        assert page.evaluate("localStorage.getItem('hsk_sub_region_v1:pwa:7')") == "cn"
        assert page.evaluate("document.characterSet") == "UTF-8"
        cta = page.locator("#hsk-inline-pro .hip-actions button.hip-primary")
        assert cta.count() == 1, page.locator("#hsk-inline-pro").inner_text()
        assert "Получить Pro" in cta.inner_text(), cta.inner_text()
        cta.click()
        frame = page.locator("#hsk-inline-pro iframe")
        frame.wait_for(state='attached')
        assert "country=cn" in frame.get_attribute("src")
        assert "plan=1_month" in frame.get_attribute("src")
        page.evaluate("HSKPwaInlinePro.closeEmbeddedCheckout(document.querySelector('#hsk-inline-pro iframe').contentWindow)")
        assert page.get_by_role("heading", name="Уроки на сегодня закончились").is_visible()
        assert page.locator("#hsk-inline-pro .hip-region").input_value() == "cn"

        # Browser cookies can change while the mounted checkout is hidden.
        # The foreground recheck must discard the old owner's live UI and
        # must not issue another overview or start a payment on their behalf.
        page.evaluate("localStorage.setItem('hsk_sub_region_v1:pwa:8','ru')")
        owner = 8
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        page.locator("#hsk-inline-pro").wait_for(state="hidden")
        assert seen.count("overview") == 1
        page.evaluate("HSKPwaInlinePro.open({source:'v3_locked_lesson',lang:'ru'})")
        region.wait_for()
        assert region.input_value() == "ru"
        assert "900.00 RUB" in page.locator("#hsk-inline-pro .hip-plan").first.inner_text()
        assert page.evaluate("localStorage.getItem('hsk_sub_region_v1:pwa:7')") == "cn"
        assert seen.count("overview") == 2
        browser.close()


def test_expiry_notice_uses_server_period_and_existing_checkout_once():
    # Execute the actual course helper with the canonical localized bundle.
    source = (STATIC / "course-v3.html").read_text(encoding="utf-8")
    key_start = source.index("function proExpirySeenKey(){")
    key_end = source.index(" function showBlockedCourseExpiry", key_start)
    start = source.index("function maybeShowProExpiryNotice(){")
    end = source.index("\nfunction flushPendingCenterAd()", start)
    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.route("**/*", lambda route: route.fulfill(status=200, content_type="text/html",
                                                        body='<div id="sheet"></div>'))
        page.goto(ORIGIN + "/expiry-test")
        page.add_script_tag(path=str(STATIC / "course_v3_data/hsk-course-i18n.js"))
        page.evaluate("""() => {
            window.MAP={authenticated:true,pro_expiry_notice:null}; window.SCREEN='course';
            window.PRO_EXPIRY_BOOT_READY=true; window.PRO_EXPIRY_DEFER_UNTIL=0;
            window.PRO_EXPIRY_SEEN=Object.create(null); window.PWA_CHECKOUT_FRAME=null;
            window.CHECKOUT_NAVIGATING=false; window.busy=false; window.shown=0;
            window.centerAdBusy=()=>window.busy; window.foundationBlocksCourse=()=>false;
            window.studySetupPending=()=>false; window.localUserScope=()=> 'pwa:test';
            window.courseMessage=(k,f)=>HSKAI_COURSE_I18N.ru[k]||f;
            window.pandaChar=()=>'<svg></svg>'; window.esc=x=>x;
            window.$=x=>document.querySelector(x);
            window.App={openSheet:html=>{document.querySelector('#sheet').innerHTML=html;shown++},
              closeSheet:()=>{},goPay:s=>{window.checkoutSource=s}};
        }""")
        page.add_script_tag(path=str(STATIC / "assets/characters/hsk-character-pack.js"))
        character_start = source.index("function lessonCharacterHtml(id,mood){")
        character_end = source.index("function lessonCharacterLabel(id){", character_start)
        page.add_script_tag(content=source[character_start:character_end] + source[key_start:key_end] + source[start:end])
        assert page.evaluate("maybeShowProExpiryNotice()") is False
        page.evaluate("MAP.pro_expiry_notice='a'.repeat(64); busy=true")
        assert page.evaluate("maybeShowProExpiryNotice()") is False
        page.evaluate("busy=false")
        assert page.evaluate("maybeShowProExpiryNotice()") is True
        assert page.get_by_text("Срок действия подписки HSK AI Pro истёк.").is_visible()
        page.get_by_role("button", name="ВОССТАНОВИТЬ PRO").click()
        assert page.evaluate("checkoutSource") == "course_expired"
        page.evaluate("PRO_EXPIRY_SEEN=Object.create(null)")
        assert page.evaluate("maybeShowProExpiryNotice()") is False
        page.evaluate("MAP.pro_expiry_notice='b'.repeat(64)")
        assert page.evaluate("maybeShowProExpiryNotice()") is True
        assert page.evaluate("shown") == 2
        browser.close()
