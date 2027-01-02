"""PWA inline Pro opens at each authenticated limit entry point.

Synthetic pages focus on the runtime bridge contract. Full PWA/Telegram
HTML remains separately source-guarded; real iOS payments require device QA.
"""
import json
import ast
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlsplit, quote

import pytest

playwright = pytest.importorskip("playwright.sync_api")
STATIC = Path(__file__).resolve().parents[2] / "app/static"
ORIGIN = "https://inline-route-qa.invalid"
PRACTICES = ("voice", "recognition", "memorize", "pronunciation", "test", "mistakes")


def _regional_overview():
    return {"ok": True, "mode": "subscription", "language": "ru", "analytics_user_id": 1,
            "prices": {"visa": {plan: {"base_amount": 10, "final_amount": 10, "currency": "TJS"}
                                for plan in ["1_month", "10_days", "3_months"]}},
            "lava": {"mode": "both", "currency": "USD", "plans": [
                {"plan_type": "1_month", "amount": "10.00", "currency": "USD"},
                {"plan_type": "12_months", "amount": "90.00", "currency": "USD"},
                {"plan_type": "3_months", "amount": "27.00", "currency": "USD"},
            ]}}


def _markup(path):
    if path == "/iphone-pwa/course":
        stub = "window.oldCalls=0;window.App={openPaywall:function(){oldCalls++},goPay:function(){oldCalls++}};"
    elif path.endswith("/voice"):
        stub = "window.oldCalls=0;window.showPaywall=function(){oldCalls++};window.goPremium=function(){oldCalls++};"
    else:
        stub = "window.oldCalls=0;window.showLimitNow=function(){oldCalls++};window.goPremium=function(){oldCalls++};window.goPay=function(){oldCalls++};"
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">
      <link rel="stylesheet" href="/course_v3_data/iphone-pwa-inline-pro.css?v=e2e">
      </head><body><div id="secov"></div><button id="go">Start</button>
      <script>{stub}</script>
      <script src="/course_v3_data/hsk-miniapp-i18n.js?v=qa"></script>
                <script src="/course_v3_data/hsk-course-i18n.js?v=qa"></script>
                <script src="/course_v3_data/hsk-subscription-presentation.js?v=e2e"></script>
                <script src="/course_v3_data/iphone-pwa-inline-pro.js?v=e2e"></script>
      <script src="/course_v3_data/iphone-pwa-inline-pro-bridge.js?v=e2e"></script>
      </body></html>"""


def _serve(route):
    path = urlsplit(route.request.url).path
    if path == "/iphone-pwa/course" or path in (
        "/iphone-pwa/practice/" + name for name in PRACTICES
    ):
        route.fulfill(status=200, body=_markup(path), content_type="text/html; charset=utf-8")
        return
    if path == "/iphone-pwa/checkout":
        route.fulfill(status=200, body="<html><body>Manual checkout<script>parent.HSKPwaInlinePro.manualReady(window)</script></body></html>",
                      content_type="text/html; charset=utf-8")
        return
    if path == "/api/v3/pwa-auth/session":
        route.fulfill(status=200, json={"ok":True,"csrf":"testcsrf","user_id":1})
        return
    if path == "/api/v3/pwa/subscription/overview":
        request = json.loads(route.request.post_data or "{}")
        assert request.get("inline_preview") is True
        route.fulfill(status=200, json=_regional_overview())
        return
    if path == "/api/v3/pwa/subscription/exit-offer":
        route.fulfill(status=200,json={"ok":True,"available":False})
        return
    if path == "/api/v3/pwa/subscription/inline-event":
        route.fulfill(status=200,json={"ok":True,"recorded":True})
        return
    file = STATIC / path.lstrip("/")
    if file.is_file():
        mime, _ = mimetypes.guess_type(file)
        route.fulfill(path=str(file), content_type=mime or "application/octet-stream")
        return
    route.fulfill(status=404, body="")


@pytest.mark.parametrize('lang',['uz','ru','tj'])
@pytest.mark.parametrize('pathname,filename',[
    ('/iphone-pwa/course','course-v3.html'),
    ('/iphone-pwa/practice/recognition','course_v3_recognition.html'),
])
def test_real_learner_documents_keep_named_country_and_visible_other_plans(lang,pathname,filename):
    # Use the real learner document and exactly the route's inline module tags.
    # The backend renderer separately proves catalog pinning/old-tag rollover.
    api_source=(STATIC.parents[1]/'app/api/pwa_auth.py').read_text()
    tree=ast.parse(api_source)
    injection=next(ast.literal_eval(node.value.func.value) for node in tree.body
                   if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name)
                   and target.id=='_PWA_INLINE_PRO_HTML' for target in node.targets))
    html=(STATIC/filename).read_text().replace('</body>',
        '<script src="/course_v3_data/hsk-subscription-presentation.js?v=qa"></script>'
        +injection+'</body>')
    messages=json.loads((STATIC.parents[1]/f'localization/ui/{lang}/miniapp.json').read_text())['messages']
    more=messages['ui.subscription.regional.more']
    with playwright.sync_playwright() as pw:
        browser=getattr(pw,os.getenv('PWA_E2E_ENGINE','chromium')).launch()
        context=browser.new_context(**pw.devices['iPhone 13'])
        page=context.new_page();errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        def serve(route):
            if urlsplit(route.request.url).path==pathname:
                route.fulfill(body=html,content_type='text/html; charset=utf-8')
            else:_serve(route)
        context.route('**/*',serve)
        page.goto(ORIGIN+pathname,wait_until='domcontentloaded')
        page.evaluate('(lang)=>HSKPwaInlinePro.open({source:"v3_locked_lesson",lang})',lang)
        other=page.get_by_role('button',name=more,exact=True)
        other.wait_for(state='visible')
        box=other.bounding_box()
        assert box and box['y']>=0 and box['y']+box['height']<=page.viewport_size['height']
        select=page.locator('#hsk-inline-pro .hip-region')
        for country in ['tj','uz','ru','cn','other']:
            assert messages['ui.subscription.regional.'+country] in select.locator('option[value="'+country+'"]').inner_text()
        other.click()
        page.get_by_role('heading',name=more,exact=True).wait_for()
        assert page.locator('#hsk-inline-pro .hip-plan').count()==3
        assert not errors,errors
        browser.close()


@pytest.mark.parametrize("pathname,invoke,original,title", [
    ("/iphone-pwa/practice/voice","showPaywall()",0,"Бесплатный разговор закончился"),
    ("/iphone-pwa/practice/recognition","showLimitNow()",0,"Иероглифы на сегодня закончились"),
    ("/iphone-pwa/practice/memorize","showLimitNow()",0,"Заучивание на сегодня закончилось"),
    ("/iphone-pwa/practice/pronunciation","showLimitNow()",0,"Произношение на сегодня закончилось"),
    ("/iphone-pwa/practice/test","showLimitNow()",0,"Бесплатный тест закончился"),
    ("/iphone-pwa/practice/mistakes","showLimitNow()",0,"Бесплатная попытка закончилась"),
])
def test_inline_offer_is_entered_from_each_limit(pathname,invoke,original,title):
    with playwright.sync_playwright() as pw:
        browser = getattr(pw,os.getenv("PWA_E2E_ENGINE","chromium")).launch()
        page = browser.new_context(**pw.devices["iPhone 13"]).new_page()
        page.route("**/*",_serve)
        errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.goto(ORIGIN+pathname)
        page.evaluate(invoke)
        page.locator("#hsk-inline-pro button.hip-plan").first.wait_for()
        assert page.get_by_role("heading",name=title).is_visible()
        assert page.locator("#hsk-inline-pro .hip-benefit").count()==3
        assert page.evaluate("oldCalls")==original
        page.locator("#hsk-inline-pro .hip-close").click()
        page.wait_for_url(ORIGIN + "/iphone-pwa/course?lang=ru")
        assert not errors
        browser.close()


def test_inline_manual_skips_card_question_without_modifying_shared_checkout():
    # The hosted manual checkout normally starts with a Visa/Lava question
    # whenever two payment methods exist. Here the parent chose manual.
    with playwright.sync_playwright() as pw:
        browser = getattr(pw,os.getenv("PWA_E2E_ENGINE","chromium")).launch()
        page = browser.new_context(**pw.devices["iPhone 13"]).new_page()
        page.route("**/*",_serve)
        page.goto(ORIGIN+"/iphone-pwa/course")
        # Exercise the exact PWA checkout bridge against the canonical
        # function signature and state names used in subscription.html.
        js=(STATIC/"course_v3_data/iphone-pwa-inline-pro-bridge.js").read_text("utf-8")
        page.evaluate("""() => {
          history.replaceState({}, '', '/iphone-pwa/checkout?inline_manual=1&plan=1_month');
          window.state={path:'',lavaStatus:null};
          window.flow=function(){return ['card','country','plans','pay']};
          window.renderPlans=function(){return 1};
        }""")
        page.evaluate(js)
        assert page.evaluate("flow()") == ["country","plans","pay"]
        assert page.evaluate("state.path") == "manual"
        page.evaluate("state.mode='subscription';state.plan='1_month';state.overview={checkout_allowed:true};window.hasCurrentPrice=()=>true")
        assert page.evaluate("flow()") == ["country","pay"]
        for guard in ["state.pending=true", "state.offerExpired=true", "state.overview.checkout_allowed=false", "state.mode='hsk30_unlock'", "state.plan='3_months'", "window.hasCurrentPrice=()=>false"]:
            page.evaluate("state.pending=false;state.offerExpired=false;state.overview.checkout_allowed=true;state.mode='subscription';state.plan='1_month';window.hasCurrentPrice=()=>true")
            page.evaluate(guard)
            assert page.evaluate("flow()") == ["country","plans","pay"], guard
        page.evaluate("state.path='lava'")
        assert page.evaluate("flow()") == ["card","country","plans","pay"]
        browser.close()


# NXT-019 (package 3): the course's own limits open the sheet from the shared
# course code; the former legacy-screen observer is gone (real course test in
# test_pwa_practice_entry.py).


def test_manual_flow_stays_in_same_pwa_modal():
    with playwright.sync_playwright() as pw:
        browser = getattr(pw,os.getenv("PWA_E2E_ENGINE","chromium")).launch()
        page = browser.new_context(**pw.devices["iPhone 13"]).new_page()
        page.route("**/*",_serve)
        page.goto(ORIGIN+"/iphone-pwa/course")
        page.evaluate("HSKPwaInlinePro.open({source:'v3_locked_lesson',lang:'ru'})")  # as openLimitPro does
        page.locator('#hsk-inline-pro .hip-region').select_option('tj')
        assert page.get_by_role("button",name="Другие тарифы").is_visible()
        page.locator('#hsk-inline-pro .hip-primary').click()
        frame=page.locator("#hsk-inline-pro iframe")
        frame.wait_for()
        assert frame.get_attribute("src").startswith("/iphone-pwa/checkout?")
        assert "inline_manual=1" in frame.get_attribute("src")
        # The embedded checkout owns its header X and bottom button; the parent
        # Back/X are not stacked on top of it.
        assert page.locator("#hsk-inline-pro .hip-back").is_hidden()
        assert page.locator("#hsk-inline-pro .hip-close").is_hidden()
        page.evaluate("HSKPwaInlinePro.closeEmbeddedCheckout(document.querySelector('#hsk-inline-pro iframe').contentWindow)")
        assert page.get_by_role("heading",name="Уроки на сегодня закончились").is_visible()
        assert page.locator('#hsk-inline-pro .hip-region').input_value() == 'tj'
        assert page.locator("#hsk-inline-pro iframe").count()==0
        browser.close()


@pytest.mark.parametrize("selected_plan,region", [("1_month","tj"),("3_months","tj"),("1_month","cn")])
def test_real_manual_checkout_fills_screen_with_stepwise_back_and_bottom_button(selected_plan,region):
    held_overview=[]
    real_attempts=[]
    writes=[]
    """Real subscription.html in the PWA iframe, injected like the auth route."""
    inject = "".join(
        '<script src="/course_v3_data/iphone-pwa-inline-pro-bridge.js?v=e2e"></script>'
        for _ in range(1))
    checkout = (STATIC / "subscription.html").read_text("utf-8").replace("</body>", inject + "</body>", 1)
    qr_fixture="data:image/svg+xml,"+quote('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><rect width="8" height="8" fill="white"/>'+''.join(
        f'<rect x="{x}" y="{y}" width="1" height="1"/>' for x in range(8) for y in range(8) if (x+y)%2==0)+'</svg>')

    def serve(route):
        path = urlsplit(route.request.url).path
        if path == "/iphone-pwa/course":
            route.fulfill(status=200, body=_markup(path), content_type="text/html; charset=utf-8")
            return
        if path == "/iphone-pwa/checkout":
            route.fulfill(status=200, body=checkout, content_type="text/html; charset=utf-8")
            return
        if path == "/api/v3/pwa-auth/session":
            route.fulfill(status=200, json={"ok": True, "csrf": "testcsrf", "user_id": 1})
            return
        if path == "/api/v3/pwa/subscription/overview":
            payload=route.request.post_data_json
            if not payload.get("inline_preview"):
                real_attempts.append(payload["attempt_id"])
                if not held_overview:
                    held_overview.append(route)
                    return
            overview=_regional_overview()
            overview["prices"].update({key:{"1_month":{"base_amount":66,"final_amount":66,"currency":"CNY"}}
                                       for key in ("alipay","wechat")})
            route.fulfill(status=200, json=overview)
            return
        if path.endswith(("/lava/start","/receipt","/submit")):
            writes.append(path)
        if path == "/api/v3/pwa/subscription/quote":
            route.fulfill(json={"ok":True,"quote":{"pay_amount":"10","pay_currency":"TJS",
                "payment_details":"QA requisites","qr":{"available":True,
                "image_data_url":qr_fixture}}})
            return
        if path.startswith("/api/"):
            route.fulfill(status=200, json={"ok": True})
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
        page.set_default_timeout(10000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route("**/*", serve)
        page.goto(ORIGIN + "/iphone-pwa/course")
        # Playwright has no notch: stand in for the measured iPhone insets.
        page.evaluate("HSKPwaInlinePro.safeArea=function(){return {top:47,bottom:34}}")
        page.evaluate("HSKPwaInlinePro.open({source:'v3_locked_lesson',lang:'ru'})")  # as openLimitPro does
        page.locator('#hsk-inline-pro .hip-region').select_option(region)
        assert page.get_by_role("button", name="Другие тарифы").is_visible()
        if selected_plan == "3_months":
            page.get_by_role("button", name="Другие тарифы").click()
            page.locator('#hsk-inline-pro .hip-plan[data-plan="3_months"]').click()
        page.locator('#hsk-inline-pro .hip-primary').click()
        frame_el = page.locator("#hsk-inline-pro iframe")
        frame_el.wait_for(state="attached")
        for _ in range(100):
            if held_overview: break
            page.wait_for_timeout(20)
        assert len(held_overview)==1
        assert frame_el.is_hidden() and page.locator(".hip-manual-cover").is_visible()
        final=_regional_overview()
        final["prices"].update({k:{"1_month":{"base_amount":66,"final_amount":66,"currency":"CNY"}}
                                for k in ("alipay","wechat")})
        if selected_plan=="3_months":
            # Retry only the manual overview; no new attempt or payment operation.
            # Wait for the deliberate manual cover deadline, not a page reload.
            page.locator(".hip-manual-cover .hip-primary").wait_for(timeout=16000)
            page.locator(".hip-manual-cover .hip-primary").click()
            frame_el.wait_for(state="visible")
            assert len(real_attempts)==2 and real_attempts[0]==real_attempts[1]
            assert real_attempts[0].startswith("inline-") and writes==[]
        else:
            held_overview[0].fulfill(json=final)
            assert len(real_attempts)==1 and real_attempts[0].startswith("inline-")
        frame_el.wait_for(state="visible")
        assert page.locator(".hip-manual-cover").count()==0
        frame = page.frame_locator("#hsk-inline-pro iframe")
        frame.locator('[data-screen="method"].active').wait_for()
        assert not frame.locator('[data-screen="plans"]').is_visible()
        assert page.frames[1].evaluate("state.plan") == selected_plan
        frame.locator("#nextBtn").wait_for()
        box = frame_el.bounding_box()
        vw, vh = page.viewport_size["width"], page.viewport_size["height"]
        # Edge to edge: no parent toolbar band above, no strip below.
        assert abs(box["y"]) <= 1 and abs(box["x"]) <= 1
        assert abs(box["height"] - vh) <= 1 and abs(box["width"] - vw) <= 1
        assert page.locator("#hsk-inline-pro .hip-close").is_hidden()
        assert page.locator("#hsk-inline-pro .hip-back").is_hidden()
        metrics = page.frames[1].evaluate("""() => {
            const b=document.getElementById('bottom').getBoundingClientRect();
            const x=document.getElementById('pwaCheckoutBackBtn');
            return {bottomEdge:Math.round(b.bottom), height:innerHeight,
              pad:getComputedStyle(document.getElementById('bottom')).paddingBottom,
              top:getComputedStyle(document.querySelector('.app')).paddingTop,
              back:x && !x.hidden && !x.innerHTML.includes('M6 6l12 12'), label:x && x.getAttribute('aria-label')};
        }""")
        assert metrics["bottomEdge"] == metrics["height"]  # button bar sits on the bottom edge
        assert metrics["pad"] == "45px"                    # 11px + home indicator
        assert metrics["top"] == "63px"                    # 16px + status bar
        assert metrics["back"] and metrics["label"] == "Назад"
        # Requisites return to the bank step before leaving the manual child.
        frame.locator("#nextBtn").click()
        frame.locator('[data-screen="pay"].active').wait_for()
        if region=="cn":
            frame.locator("[data-qr-toggle]").click()
            frame.locator("[data-open-qr-preview]").click()
            frame.locator("#qrPreview.show").wait_for()
            frame.locator("#qrPreviewImg").evaluate("img=>img.decode()")
            assert frame.locator("#qrPreviewBackBtn").is_hidden()
            assert frame.locator("header.top #title").inner_text()=="HSK AI PRO"
            assert frame.locator("#helpBtn").is_visible()
            output=os.getenv("HSK_QA_SCREENSHOT_DIR")
            if output:
                Path(output).mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(Path(output)/"pwa-manual-qr-preview.png"))
            frame.locator("#helpBtn").click()
            assert frame.locator("#supportSheet.show").is_visible()
            page.frames[1].evaluate("hskPwaCheckoutBack()")
            assert not frame.locator("#supportSheet").is_visible()
            assert frame.locator("#qrPreview.show").is_visible()
            frame.locator("#pwaCheckoutBackBtn").click()
            assert not frame.locator("#qrPreview").is_visible()
            assert frame.locator('[data-screen="pay"].active').is_visible()
        frame.locator("#pwaCheckoutBackBtn").click()
        frame.locator('[data-screen="method"].active').wait_for()
        assert page.locator("#hsk-inline-pro iframe").count() == 1
        frame.locator("#pwaCheckoutBackBtn").click()
        page.get_by_role("heading", name="Другие тарифы" if selected_plan == "3_months" else "Уроки на сегодня закончились").wait_for()
        assert page.locator("#hsk-inline-pro iframe").count() == 0
        assert not errors, errors
        browser.close()


@pytest.mark.parametrize("pwa, saved_email", [
    (True, "receipt@example.com"),
    (False, "learner@example.com"),
    (True, None),
])
@pytest.mark.parametrize("lang", ["uz", "ru", "tj"])
def test_shared_checkout_only_prompts_when_email_is_missing(pwa, saved_email, lang):
    starts = []
    prefix = "/api/v3/pwa/subscription" if pwa else "/api/subscription-miniapp"
    checkout_path = "/iphone-pwa/checkout" if pwa else "/subscription.html"
    checkout_file = STATIC / "subscription.html"

    def serve(route):
        path = urlsplit(route.request.url).path
        if path == checkout_path:
            route.fulfill(path=str(checkout_file), content_type="text/html; charset=utf-8")
        elif path == "/api/v3/pwa-auth/session":
            route.fulfill(json={"ok": True, "csrf": "synthetic", "user_id": 7})
        elif path == prefix + "/overview":
            route.fulfill(json={"ok": True, "language": lang, "mode": "subscription", "lava": {
                "mode": "lava_only", "currency": "USD", "email": saved_email,
                "plans": [{"plan_type": "1_month", "amount": "10.00", "currency": "USD"}],
            }})
        elif path == prefix + "/lava/start":
            starts.append(json.loads(route.request.post_data or "{}"))
            route.fulfill(json={"ok": True, "checkout_id": 81, "payment_url": "https://app.lava.top/test"})
        elif path == prefix + "/lava/status":
            route.fulfill(json={"ok": True, "status": "pending"})
        elif path.startswith("/api/"):
            route.fulfill(json={"ok": True})
        else:
            _serve(route)

    with playwright.sync_playwright() as pw:
        browser = getattr(pw, os.getenv("PWA_E2E_ENGINE", "chromium")).launch()
        page = browser.new_context(**pw.devices["iPhone 13"]).new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route("**/*", serve)
        page.add_init_script("window.open=()=>null")
        suffix = "" if pwa else "#tgWebAppData=synthetic-telegram-init-data"
        page.goto(ORIGIN + checkout_path + "?lang=" + lang + suffix)
        page.locator("#lavaPlans [data-lava-plan='1_month']").wait_for()
        if pwa:
            assert page.locator("#lavaPlansNote").is_hidden()
            assert page.locator("#lavaPlansNote").inner_text()==""
        else:
            assert page.locator("#lavaPlansNote").is_visible()
        page.locator("#nextBtn").click()
        if saved_email is None:
            assert not starts
            page.locator("#lavaEmail").fill("first@example.com")
            page.locator("#nextBtn").click()
        page.locator('[data-screen="lavaWait"].active').wait_for()
        assert not page.locator("#lavaEmail").is_visible()
        assert [row["email"] for row in starts] == [saved_email or "first@example.com"]
        assert not errors
        browser.close()


@pytest.mark.parametrize('saved_email', [None, 'saved@example.com'])
@pytest.mark.parametrize('from_more', [False, True])
def test_limit_selected_lava_plan_goes_to_email_or_invoice_without_reopening_limit(saved_email, from_more):
    starts = []
    reads = []
    def serve(route):
        path = urlsplit(route.request.url).path
        if path == '/api/v3/pwa/subscription/overview':
            reads.append(path)
            data = _regional_overview()
            data['lava']['email'] = saved_email
            route.fulfill(json=data)
        elif path == '/api/v3/pwa/subscription/lava/start':
            starts.append(json.loads(route.request.post_data or '{}'))
            route.fulfill(json={'ok': True, 'checkout_id': 81, 'payment_url': 'https://app.lava.top/fixture-invoice'})
        elif path == '/api/v3/pwa/subscription/lava/status':
            route.fulfill(json={'ok': True, 'status': 'pending'})
        else:
            _serve(route)
    with playwright.sync_playwright() as pw:
        browser = getattr(pw, os.getenv('PWA_E2E_ENGINE', 'chromium')).launch()
        page = browser.new_context(**pw.devices['iPhone 13']).new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.route('**/*', serve)
        page.add_init_script('window.open=()=>null')
        page.goto(ORIGIN + '/iphone-pwa/course')
        page.evaluate("HSKPwaInlinePro.open({source:'v3_locked_lesson',lang:'ru'})")  # as openLimitPro does
        plan = '3_months' if from_more else '1_month'
        if from_more:
            page.get_by_role('button', name='Другие тарифы').click()
        page.locator('#hsk-inline-pro .hip-plan[data-plan="' + plan + '"]').click()
        page.locator('#hsk-inline-pro .hip-actions .hip-primary').click()
        if saved_email is None:
            page.locator('#hsk-inline-pro[data-screen="email"] input[type=email]').wait_for()
            assert not starts
            assert page.locator('#hsk-inline-pro .hip-plan').count() == 0
            page.locator('#hsk-inline-pro input[type=email]').fill('new@example.com')
            page.locator('#hsk-inline-pro .hip-body .hip-primary').click()
        page.locator('#hsk-inline-pro[data-screen="waiting"]').wait_for()
        assert page.locator('#hsk-inline-pro input[type=email],#hsk-inline-pro .hip-plan').count() == 0
        assert page.locator('#hsk-inline-pro a.hip-primary').get_attribute('href') == 'https://app.lava.top/fixture-invoice'
        assert len(reads) == 1 and len(starts) == 1
        assert starts[0]['plan_type'] == plan
        assert starts[0]['email'] == (saved_email or 'new@example.com')
        assert starts[0]['attempt_id']
        assert not errors, errors
        browser.close()


@pytest.mark.parametrize('lang', ['uz', 'ru', 'tj'])
@pytest.mark.parametrize('width', [320, 390, 430])
def test_real_expiry_sheet_keeps_concerned_panda_and_reachable_choices(lang, width):
    from tests.e2e.test_pwa_screen_alignment import ScreenPage
    with playwright.sync_playwright() as pw:
        browser = getattr(pw, os.getenv('PWA_E2E_ENGINE', 'chromium')).launch()
        fixture = ScreenPage(lang, eligible=False)
        fixture.data['user'].update(plan='free', state='EXPIRED', is_paid=False)
        fixture.data['pro_expiry_notice'] = 'a' * 64
        page = fixture.open(browser, width)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        sheet = page.locator('#sheet.pro-expiry-sheet.on')
        sheet.wait_for(state='visible')
        panda = sheet.locator('.pro-expiry-panda .hsk-character--panda.hsk-mood-wrong')
        assert panda.is_visible()
        assert sheet.locator('.hc-spark').count() == 0
        restore = sheet.locator('.scta')
        dismiss = sheet.locator('.pro-expiry-skip')
        for height in (568, 844):
            page.set_viewport_size({'width': width, 'height': height})
            for button in (restore, dismiss):
                button.scroll_into_view_if_needed()
                box = button.bounding_box()
                assert button.is_visible() and box['height'] >= 44
                assert box['y'] >= 0 and box['y'] + box['height'] <= height
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        if lang == 'ru':
            assert sheet.locator('h2').inner_text() == 'Срок действия подписки HSK AI Pro истёк.'
            assert restore.inner_text() == 'ВОССТАНОВИТЬ PRO'
            assert dismiss.inner_text() == 'ПОТЕРЯТЬ БЕЗЛИМИТ'
        dismiss.click()
        assert not sheet.is_visible()
        assert not fixture.starts and not fixture.onboarding_writes and not errors
        browser.close()
