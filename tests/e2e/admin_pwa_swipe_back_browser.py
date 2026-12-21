"""iPhone swipe back in the Admin PWA: real ASGI, real WebAuthn, real touch events.

One real screen chain first (Home → Users with a filter → Payments, then
back twice), then the drawer layers: the current screen follows the finger,
the previous screen is revealed underneath, a short slow release springs
back, a long or fast one goes exactly one step back and restores the tab,
filter and scroll. Vertical scroll, text fields, horizontal lists and
Safari's own edge (outside standalone mode) are left alone.
"""
import argparse
import asyncio
from pathlib import Path

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from playwright.async_api import async_playwright, expect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.admin_api.pwa_inbox_triage import create_admin_pwa_inbox_triage_router
from app.admin_api.pwa_payment_review_transport import create_admin_pwa_payment_review_router
from app.db.base import Base
from app.db.models.admin_pwa_webauthn import AdminPwaCredential
from app.db.models.payment import Payment
from app.db.models.user import User
from tests.e2e.admin_pwa_browser import (
    Fixture, ORIGIN, authenticate_fresh_launch, setup_fresh_login,
    create_admin_pwa_bootstrap_router, create_admin_pwa_read_router,
    create_admin_pwa_passkey_login_router, create_admin_pwa_step_up_router,
)

IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
          '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
TOUCH_JS = """async ([points, gap, end, selector]) => {
  const target = selector ? document.querySelector(selector) : document.elementFromPoint(points[0][0], points[0][1]);
  const make = (x, y) => new Touch({identifier: 7, target, clientX: x, clientY: y});
  const fire = (type, [x, y], ending) => { const touch = make(x, y);
    target.dispatchEvent(new TouchEvent(type, {bubbles: true, cancelable: true,
      touches: ending ? [] : [touch], targetTouches: ending ? [] : [touch], changedTouches: [touch]})); };
  const wait = () => new Promise(resolve => setTimeout(resolve, gap));
  fire('touchstart', points[0], false);
  for (const point of points.slice(1)) { await wait(); fire('touchmove', point, false); }
  if (end) { await wait(); fire('touchend', points.at(-1), true); }
}"""


def drag(x0, x1, y=420, steps=8, dy=0):
    return [[x0 + (x1 - x0) * i / steps, y + dy * i / steps] for i in range(steps + 1)]


async def swipe(page, points, *, gap=40, end=True, selector=None):
    # A screen that is still loading deliberately refuses the gesture.
    loading = await page.evaluate("HSKAI_ADMIN_I18N.uz.loading")
    await expect(page.locator('#content .state-panel h2, #drawerContent .state-panel h2')
                 .filter(has_text=loading)).to_have_count(0)
    await page.wait_for_load_state('networkidle')
    await page.evaluate(TOUCH_JS, [points, gap, end, selector])


async def check(output):
    fixture = Fixture()
    fixture.engine = create_async_engine('sqlite+aiosqlite:///:memory:', poolclass=StaticPool)
    async with fixture.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    fixture.sessions = async_sessionmaker(fixture.engine, expire_on_commit=False)
    await fixture.seed_payment()
    async with fixture.sessions() as db:
        db.add_all([User(id=200 + index, telegram_id=50_000 + index, status='free') for index in range(45)])
        await db.commit()
    app = FastAPI()
    for factory in (create_admin_pwa_bootstrap_router, create_admin_pwa_read_router,
                    create_admin_pwa_passkey_login_router, create_admin_pwa_step_up_router,
                    create_admin_pwa_inbox_triage_router, create_admin_pwa_payment_review_router):
        app.include_router(factory(settings_obj=fixture.settings, session_factory=fixture.sessions))
    failures = []
    receipt_requests = []

    async def serve(route):
        request = route.request
        assert request.url.startswith(ORIGIN + '/'), request.url
        path = request.url.removeprefix(ORIGIN)
        if path == '/admin/sw.js':
            await route.abort()
            return
        if path.startswith('/api/admin/v1/payments/') and '/receipt?' in path:
            # The private receipt image is not part of navigation; the review
            # drawer already shows its own «receipt unavailable» state.
            receipt_requests.append(path)
            await route.fulfill(status=404, body='{}', headers={'Content-Type': 'application/json'})
            return
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
            response = await client.request(request.method, path, headers=await request.all_headers(),
                                            content=request.post_data_buffer)
        if response.status_code >= 400:
            failures.append((path, response.status_code))
        headers = dict(response.headers)
        headers.pop('content-length', None)
        cookies = response.headers.get_list('set-cookie')
        if cookies:
            headers['set-cookie'] = '\n'.join(cookies)
        await route.fulfill(status=response.status_code, headers=headers, body=response.content)

    async def open_page(browser, *, standalone):
        context = await browser.new_context(viewport={'width': 390, 'height': 844}, service_workers='block',
                                            has_touch=True, is_mobile=True, user_agent=IPHONE)
        if standalone:
            await context.add_init_script("Object.defineProperty(navigator,'standalone',{value:true});")
        await context.route('**/*', serve)
        page = await context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        async with fixture.sessions() as db:
            sign_count = await db.scalar(select(AdminPwaCredential.sign_count))
        await setup_fresh_login(context, page, fixture, sign_count=sign_count)
        await page.goto(ORIGIN + '/admin/')
        await authenticate_fresh_launch(page)
        # The fresh launch's first identity read is 401 before the Passkey.
        failures.clear()
        errors.clear()
        return context, page, errors

    title = lambda page: page.locator('.topbar .page-title')
    copy = lambda page, key: page.evaluate('(key)=>HSKAI_ADMIN_I18N.uz[key]', key)

    async def settled(page):
        await expect(page.locator('.app.swipe-page, .canvas-overlay.swiping, .swipe-underlay')).to_have_count(0)
        assert await page.evaluate("!document.documentElement.classList.contains('swipe-back-active')")

    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            context, page, errors = await open_page(browser, standalone=True)

            # Home, scrolled, then the Users tab with a filter, scrolled.
            await expect(title(page)).to_have_text(await copy(page, 'workspace'))
            await expect(page.locator('#content .state-panel')).to_have_count(0)
            await page.wait_for_load_state('networkidle')
            await page.evaluate('window.scrollTo(0,260)')
            home_scroll = await page.evaluate('window.scrollY')
            assert home_scroll > 100, home_scroll
            await page.locator('.mobile-tabs [data-route=users]').click()
            await expect(page.locator('[data-user-detail]:visible')).to_have_count(30)
            await page.locator('[data-user-filter-toggle]').click()
            await page.locator('#userFilterPanel [data-user-segment=free]').click()
            await expect(page.locator('[data-user-detail]:visible')).to_have_count(30)
            await expect(page.locator('.user-filter-choice[data-user-segment=free]')).to_have_attribute('aria-pressed','true')
            await page.evaluate('window.scrollTo(0,640)')
            users_scroll = await page.evaluate('window.scrollY')
            assert users_scroll > 300, users_scroll
            await page.locator('.mobile-tabs [data-route=payments]').click()
            await expect(title(page)).to_have_text(await copy(page, 'payments'))
            payments_title = await copy(page, 'payments')
            users_title = await copy(page, 'users')

            # Mid-gesture: the page follows the finger over the Users copy.
            await swipe(page, drag(200, 350), end=False)
            await expect(page.locator('.app.swipe-page')).to_have_count(1)
            transform = await page.locator('#root .workspace').evaluate('e=>e.style.transform')
            assert transform.startswith('translate3d(150px'), transform
            underlay = page.locator('.swipe-underlay')
            await expect(underlay).to_have_count(1)
            await expect(underlay.locator('.page-title')).to_have_text(users_title)
            assert await underlay.evaluate("e=>e.hasAttribute('inert')&&!e.querySelector('[id]')")
            await page.screenshot(path=str(output / 'swipe-page-mid-390.png'))
            # Lift the finger near where it was going: not far enough and slow.
            await swipe(page, [[350, 420], [300, 420], [290, 420]], gap=80, selector='#root .workspace')
            await settled(page)
            await expect(title(page)).to_have_text(payments_title)
            assert await page.locator('#root .workspace').evaluate('e=>e.style.transform') == ''

            # A short slow drag springs back.
            await swipe(page, drag(200, 300, steps=5), gap=90)
            await settled(page)
            await expect(title(page)).to_have_text(payments_title)

            # A long drag goes exactly one step back and restores filter and scroll.
            await swipe(page, drag(120, 340, steps=8), gap=40)
            await settled(page)
            await expect(title(page)).to_have_text(users_title)
            await expect(page.locator('.user-filter-choice[data-user-segment=free]')).to_have_attribute('aria-pressed','true')
            await expect(page.locator('[data-user-detail]:visible')).to_have_count(30)
            assert abs(await page.evaluate('window.scrollY') - users_scroll) <= 4
            await page.screenshot(path=str(output / 'swipe-page-restored-390.png'))

            # A quick flick also completes and lands on scrolled Home.
            await swipe(page, [[160, 400], [190, 400], [230, 400]], gap=16)
            await settled(page)
            await expect(title(page)).to_have_text(await copy(page, 'workspace'))
            assert abs(await page.evaluate('window.scrollY') - home_scroll) <= 4
            # Home is the root: nothing further back, no gesture starts.
            await swipe(page, drag(120, 340), gap=30)
            await settled(page)
            await expect(title(page)).to_have_text(await copy(page, 'workspace'))

            # Vertical scroll, text fields and horizontal lists keep their own gestures.
            # (A completed swipe fences taps for 440 ms so it never presses a button.)
            await page.wait_for_timeout(460)
            await page.locator('.mobile-tabs [data-route=users]').click()
            await expect(page.locator('[data-user-detail]:visible')).to_have_count(30)
            await swipe(page, drag(200, 215, y=600, dy=-180), gap=30)
            await settled(page)
            await expect(title(page)).to_have_text(users_title)
            await swipe(page, drag(60, 300, y=0), gap=30, selector='#userQuery')
            await settled(page)
            await expect(title(page)).to_have_text(users_title)
            await page.evaluate("""()=>{const row=document.createElement('div');row.id='qaScroller';
              row.style.cssText='overflow-x:auto;white-space:nowrap;width:300px';
              // The admin CSP blocks inline style attributes; CSSOM styles are allowed.
              const item=document.createElement('div');item.textContent='QA';
              item.style.cssText='width:900px;min-width:900px;height:40px';row.append(item);
              document.querySelector('#content').prepend(row);
              if(row.scrollWidth<=row.clientWidth+8)throw Error('not a horizontal list');}""")
            await swipe(page, drag(60, 300, y=0), gap=30, selector='#qaScroller div')
            await settled(page)
            await expect(title(page)).to_have_text(users_title)

            # Drawer layer: the sheet follows the finger over the live page.
            await page.locator('[data-user-detail]:visible').first.click()
            await expect(page.locator('#overlay .drawer')).to_be_visible()
            await swipe(page, drag(150, 290), end=False, selector='#drawerTitle')
            await expect(page.locator('.canvas-overlay.swiping')).to_have_count(1)
            moved = await page.locator('#overlay .drawer').evaluate('e=>e.style.transform')
            assert moved.startswith('translate3d(140px'), moved
            await expect(page.locator('.swipe-underlay-panel')).to_have_count(0)
            await page.screenshot(path=str(output / 'swipe-drawer-mid-390.png'))
            await swipe(page, [[290, 420], [250, 420], [240, 420]], gap=80, selector='#drawerTitle')
            await settled(page)
            await expect(page.locator('#overlay .drawer')).to_be_visible()
            await page.wait_for_timeout(460)
            await swipe(page, drag(120, 340), gap=35, selector='#drawerTitle')
            await expect(page.locator('#overlay')).to_have_count(0)
            await settled(page)
            await expect(title(page)).to_have_text(users_title)
            await expect(page.locator('.user-filter-choice[data-user-segment=all]')).to_have_attribute('aria-pressed','true')

            # Nested drawers: Inbox list → payment review. The list copy is underneath.
            await page.wait_for_timeout(460)
            await page.locator('.topbar [data-action=feedback]').click()
            row = page.locator('#overlay [data-inbox-open="payment:1"]')
            await expect(row).to_have_count(1)
            inbox_title = await page.locator('#drawerTitle').text_content()
            await row.click()
            await expect(page.locator('#drawerTitle')).to_have_text(await copy(page, 'review'))
            # The review's own receipt read happens first (it ends «unavailable» here).
            await expect(page.locator('#receiptStatus')).to_have_text(await copy(page, 'receiptPreviewUnavailable'))
            await page.wait_for_load_state('networkidle')
            receipts_before = len(receipt_requests)
            assert receipts_before >= 1, receipt_requests
            await swipe(page, drag(150, 290), end=False, selector='#drawerTitle')
            under = page.locator('#overlay .swipe-underlay-panel')
            await expect(under).to_have_count(1)
            await expect(under.locator('[data-inbox-open="payment:1"]')).to_have_count(1)
            assert await under.evaluate("e=>e.hasAttribute('inert')&&!e.querySelector('[id]')")
            await page.screenshot(path=str(output / 'swipe-nested-drawer-mid-390.png'))
            await swipe(page, [[290, 420], [340, 420], [380, 420]], gap=16, selector='#drawerTitle')
            await expect(page.locator('#drawerTitle')).to_have_text(inbox_title)
            await expect(page.locator('.swipe-cover')).to_have_count(0)
            await settled(page)
            await expect(page.locator('[data-inbox-open="payment:1"]')).to_have_count(1)
            async with fixture.sessions() as db:
                assert (await db.get(Payment, fixture.payment_id)).payment_status == 'pending'
            # Copies of screens never fetch media again (the private receipt included).
            await page.wait_for_load_state('networkidle')
            assert len(receipt_requests) == receipts_before, receipt_requests
            assert await page.evaluate("[...document.querySelectorAll('.swipe-underlay img[src],.swipe-underlay-panel img[src]')].length") == 0
            await page.wait_for_timeout(460)
            await swipe(page, drag(120, 340), gap=35, selector='#drawerTitle')
            await expect(page.locator('#overlay')).to_have_count(0)
            await settled(page)

            # Home cohort row → Users; swiping back lands on the same Home scroll.
            await page.wait_for_timeout(460)
            await page.locator('.mobile-tabs [data-route=home]').click()
            await expect(title(page)).to_have_text(await copy(page, 'workspace'))
            await expect(page.locator('#content .state-panel')).to_have_count(0)
            cohort = page.locator('[data-home-cohort=expiring_pro]')
            await cohort.scroll_into_view_if_needed()
            cohort_scroll = await page.evaluate('window.scrollY')
            await cohort.click()
            await expect(title(page)).to_have_text(users_title)
            await expect(page.locator('.user-filter-choice[data-user-segment=expiring_pro]')).to_have_attribute('aria-pressed','true')
            await swipe(page, drag(120, 340), gap=35)
            await settled(page)
            await expect(title(page)).to_have_text(await copy(page, 'workspace'))
            assert abs(await page.evaluate('window.scrollY') - cohort_scroll) <= 4

            # No Shop bridge here: the name still opens the choice, but the Shop is
            # shown as not connected and cannot be chosen.
            await page.wait_for_timeout(460)
            await page.locator('.mobile-tabs [data-action=more]').click()
            name = page.locator('#drawerContent .brand-switch')
            await expect(name.locator('.brand-title')).to_have_text(await copy(page, 'contextHsk'))
            await name.click()
            shop = page.locator('#contextMenu-sheet [data-workspace-context=shop]')
            await expect(shop).to_be_disabled()
            await expect(shop.locator('.context-status')).to_have_text(await copy(page, 'contextNotConnected'))
            await expect(page.locator('#contextMenu-sheet [data-workspace-context=hsk]')).to_have_attribute('aria-checked', 'true')
            await page.screenshot(path=str(output / 'context-not-connected-390.png'))
            await shop.click(force=True)
            await expect(name.locator('.brand-title')).to_have_text(await copy(page, 'contextHsk'))
            await page.locator('.drawer-close').click()
            await expect(page.locator('.mobile-tabs [data-route=shopProducts]')).to_have_count(0)
            assert not errors, errors
            assert not failures, failures
            await context.close()

            # Safari (not standalone) keeps its own left-edge swipe.
            context, page, errors = await open_page(browser, standalone=False)
            await page.locator('.mobile-tabs [data-route=users]').click()
            await expect(page.locator('[data-user-detail]:visible')).to_have_count(30)
            await swipe(page, drag(10, 260), gap=30)
            await settled(page)
            await expect(title(page)).to_have_text(await copy(page, 'users'))
            await swipe(page, drag(130, 360), gap=30)
            await settled(page)
            await expect(title(page)).to_have_text(await copy(page, 'workspace'))
            assert not errors, errors
            assert not failures, failures
            await context.close()
            await browser.close()
        print('Swipe back: page follows the finger over an inert copy of the previous screen, '
              'slow short release springs back, long drag and flick go one step back with tab, filter '
              'and scroll restored, drawer layer, vertical scroll, text field, horizontal list and '
              'Safari edge untouched at 390')
    finally:
        await fixture.engine.dispose()


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    output = Path(parser.parse_args().output)
    output.mkdir(parents=True, exist_ok=True)
    await check(output)


if __name__ == '__main__':
    asyncio.run(main())
