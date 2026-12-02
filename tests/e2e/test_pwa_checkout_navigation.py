"""Real learner checkout remains dismissible while its overview is pending."""
from urllib.parse import urlsplit

import pytest
from tests.e2e.test_pwa_installed_trial import browser  # noqa: F401
from tests.e2e.test_pwa_screen_alignment import ScreenPage
from tests.e2e.test_pwa_learning_parity import STATIC


class PendingCheckoutPage(ScreenPage):
    def __init__(self):
        super().__init__("uz", eligible=False)
        self.documents=[]
        self.overviews=[]

    def serve(self, route):
        path=urlsplit(route.request.url).path
        if path=="/api/v3/pwa/subscription/overview":
            assert route.request.headers["x-hsk-pwa-csrf"]=="test-csrf"
            self.overviews.append(route)
        elif path=="/iphone-pwa/checkout":
            self.documents.append(path)
            route.fulfill(path=str(STATIC/"subscription.html"),content_type="text/html",
                headers={"Cache-Control":"no-store","X-Frame-Options":"SAMEORIGIN",
                         "Content-Security-Policy":"frame-ancestors 'self'"})
        else:
            if path=="/iphone-pwa/course":self.documents.append(path)
            super().serve(route)


@pytest.mark.parametrize("return_action",["back","swipe"])
def test_checkout_return_keeps_profile_interactive_while_overview_is_pending(browser,return_action):
    fixture=PendingCheckoutPage()
    page=fixture.open(browser)
    errors=[];page.on("pageerror",lambda error:errors.append(str(error)))
    page.locator('#nav [data-s="profile"]').click()
    page.evaluate("HskProfileCarousel.select('pro');HskProfileCarousel.pause()")
    with page.expect_request("**/api/v3/pwa/subscription/overview"):
        page.locator('.hp-promo-slide[data-promo-kind="pro"] .hp-promo-action').click()
    frame=page.frame_locator("#pwa-checkout-layer iframe")
    frame.locator("#countries [role=status]").wait_for()
    assert fixture.overviews
    # Until the prices answer, the course's cover (the checkout's own header and
    # plans-shaped bars) is on top; its close sits where the checkout's own is.
    cover=page.locator("#pwa-checkout-layer .pco-cover")
    assert cover.count()==1
    if return_action=="back":
        cover.locator(".pco-back").click()
    else:
        frame.locator("body").evaluate("""node=>{
            const emit=(type,x)=>{
              const t={clientX:x,clientY:150,screenX:x,screenY:150},e=new Event(type,{bubbles:true,cancelable:true});
              Object.defineProperties(e,{touches:{value:type==='touchend'?[]:[t]},changedTouches:{value:[t]}});
              node.dispatchEvent(e);
            };
            emit('touchstart',40);emit('touchmove',145);emit('touchend',145);
        }""")
    page.locator("#pwa-checkout-layer").wait_for(state="detached")
    assert page.locator("#s-profile.on").is_visible()
    assert not page.locator(".wrap").evaluate("node=>node.inert")
    assert fixture.documents==["/iphone-pwa/course","/iphone-pwa/checkout"]
    assert not errors,errors
    page.context.close()


class AnsweredCheckoutPage(PendingCheckoutPage):
    def serve(self, route):
        from tests.e2e.test_pwa_inline_pro_routes import _regional_overview
        path=urlsplit(route.request.url).path
        if path=="/api/v3/pwa/subscription/overview":
            route.fulfill(json=_regional_overview())
        elif path=="/api/v3/pwa/subscription/quote":
            route.fulfill(json={"ok":True,"quote":{"pay_amount":"10","pay_currency":"TJS",
                                                    "payment_details":"QA requisites"}})
        elif path=="/api/v3/pwa/subscription/exit-offer":
            route.fulfill(json={"ok":True,"available":False})
        else:
            super().serve(route)


# A finger on the checkout page: it hands the drag to the course's NavBack.
DRAG_JS="""(node,[x0,x1,lift])=>{
  const emit=(type,x)=>{
    const t={clientX:x,clientY:300,screenX:x,screenY:300},e=new Event(type,{bubbles:true,cancelable:true});
    Object.defineProperties(e,{touches:{value:type==='touchend'?[]:[t]},changedTouches:{value:[t]}});
    node.dispatchEvent(e);
  };
  if(x0!==null){emit('touchstart',x0);for(let i=1;i<=6;i++)emit('touchmove',x0+(x1-x0)*i/6)}
  if(lift)emit('touchend',x1);
}"""
LAYER_X="() => new DOMMatrix(getComputedStyle(document.getElementById('pwa-checkout-layer')).transform).m41"


def test_checkout_swipe_on_an_inner_step_goes_back_in_place(browser):
    # Owner, 2026-11-30: a swipe on any checkout step slid the whole checkout
    # away, as if it closed. A step inside goes back where it is; only the
    # first step's swipe takes the checkout with the finger and closes it.
    fixture=AnsweredCheckoutPage()
    page=fixture.open(browser)
    errors=[];page.on("pageerror",lambda error:errors.append(str(error)))
    page.locator('#nav [data-s="profile"]').click()
    page.evaluate("HskProfileCarousel.select('pro');HskProfileCarousel.pause()")
    page.locator('.hp-promo-slide[data-promo-kind="pro"] .hp-promo-action').click()
    page.locator("#pwa-checkout-layer .pco-cover").wait_for(state="detached")
    frame=page.frame_locator("#pwa-checkout-layer iframe")
    body=frame.locator("body")
    frame.locator("[data-screen].active select").select_option("tj")
    first=frame.locator("[data-screen].active").get_attribute("data-screen")
    frame.locator("#nextBtn").click()
    page.wait_for_function("""s => document.querySelector('#pwa-checkout-layer iframe').contentDocument
      .querySelector('[data-screen].active').dataset.screen !== s""",arg=first)
    body.evaluate(DRAG_JS,[40,260,False])
    assert page.evaluate("NavBack._s && NavBack._s.hold")
    assert page.evaluate(LAYER_X)==0,"an inner step does not take the checkout with the finger"
    body.evaluate(DRAG_JS,[None,260,True])
    frame.locator(f'[data-screen="{first}"].active').wait_for()
    page.wait_for_timeout(300)
    assert page.locator("#pwa-checkout-layer").count()==1
    assert page.evaluate(LAYER_X)==0
    # The first step's swipe leaves: the checkout follows the finger and closes.
    body.evaluate(DRAG_JS,[40,260,False])
    assert page.evaluate("NavBack._s && !NavBack._s.hold")
    assert page.evaluate(LAYER_X)>100
    body.evaluate(DRAG_JS,[None,260,True])
    page.locator("#pwa-checkout-layer").wait_for(state="detached")
    assert page.locator("#s-profile.on").is_visible()
    assert not errors,errors
    page.context.close()
