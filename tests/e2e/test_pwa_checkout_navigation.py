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
    if return_action=="back":
        frame.locator("#pwaCheckoutBackBtn").click()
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
