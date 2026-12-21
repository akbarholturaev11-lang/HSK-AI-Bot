"""Scoped Admin message QA (§5): real ASGI, SQLite, virtual WebAuthn.

PWA is switched on, Android is not, so the editor offers exactly Telegram and
PWA. A PWA-only broadcast reaches the two accounts that have a current PWA
installation (one without any Telegram link), writes PWA-only inbox notices,
never calls the Bot and shows per-destination counts in the job detail.
"""
import argparse
import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from playwright.async_api import async_playwright, expect
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.admin_api.pwa_bootstrap import create_admin_pwa_bootstrap_router
from app.admin_api.pwa_outbound import create_admin_pwa_outbound_router
from app.admin_api.pwa_read import create_admin_pwa_read_router
from app.admin_api.pwa_step_up_transport import create_admin_pwa_step_up_router
from app.admin_api.pwa_webauthn_login_transport import create_admin_pwa_passkey_login_router
from app.db.base import Base
from app.db.models.account_notice_delivery import AccountNoticeDelivery
from app.db.models.admin_pwa_outbound import AdminPwaOutboundDestinationClaim as Claim
from app.db.models.desktop import DesktopDevice, DesktopSession
from app.db.models.learner_pwa_push import LearnerPwaPushSubscription
from tests.e2e.admin_pwa_browser import ORIGIN, authenticate_fresh_launch, setup_fresh_login
from tests.e2e.admin_pwa_step_up_gate import finish_step_up, install_step_up_gate, wait_step_up
from tests.test_admin_pwa_payment_review import PaymentFixtures

NOW = datetime.now(timezone.utc)


async def check(output):
    fixture = PaymentFixtures()
    fixture.engine = create_async_engine('sqlite+aiosqlite:///:memory:', poolclass=StaticPool)
    async with fixture.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    fixture.sessions = async_sessionmaker(fixture.engine, expire_on_commit=False)
    await fixture.seed_payment()
    for name in ('PWA_AUTH_ENABLED', 'PWA_PUSH_ENABLED', 'PWA_PUSH_SEND_ENABLED'):
        setattr(fixture.settings, name, True)
    async with fixture.sessions() as db:
        for user_id in (1, 2):
            device = 'pwa-' + str(uuid4())
            db.add(DesktopDevice(id=device, user_id=user_id, platform='pwa', installation_key_hash=device,
                                 app_version='synthetic', last_seen_at=NOW))
            await db.flush()
            db.add(DesktopSession(id=str(uuid4()), device_id=device, refresh_token_hash=(device * 2)[:64],
                                  expires_at=NOW + timedelta(days=1)))
            db.add(LearnerPwaPushSubscription(id=str(uuid4()), device_id=device, endpoint_hash=(device * 2)[-64:],
                                              encrypted_payload='synthetic-only', created_at=NOW, updated_at=NOW))
        await db.commit()
    common = dict(settings_obj=fixture.settings, session_factory=fixture.sessions)
    sent = []

    async def emit(message):
        sent.append(message.user_id)
    app = FastAPI()
    for factory in (create_admin_pwa_bootstrap_router, create_admin_pwa_read_router,
                    create_admin_pwa_passkey_login_router, create_admin_pwa_step_up_router):
        app.include_router(factory(**common))
    app.include_router(create_admin_pwa_outbound_router(**common, emit=emit))
    calls = []
    slow = {'segment': None}

    async def serve(route):
        request = route.request
        assert request.url.startswith(ORIGIN + '/'), request.url
        path = request.url.removeprefix(ORIGIN)
        if path == '/admin/sw.js':
            await route.abort()
            return
        calls.append(path)
        if path == '/api/admin/v1/users/search' and slow['segment']:
            body = json.loads(request.post_data or '{}')
            if body.get('segment') == slow['segment']:
                await asyncio.sleep(1.5)
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
            response = await client.request(request.method, path, headers=await request.all_headers(),
                                            content=request.post_data_buffer)
        headers = dict(response.headers)
        headers.pop('content-length', None)
        cookies = response.headers.get_list('set-cookie')
        if cookies:
            headers['set-cookie'] = '\n'.join(cookies)
        await route.fulfill(status=response.status_code, headers=headers, body=response.content)

    copy = lambda page, key: page.evaluate('(key)=>HSKAI_ADMIN_I18N.uz[key]', key)
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            context = await browser.new_context(viewport={'width': 390, 'height': 844}, service_workers='block')
            await context.route('**/*', serve)
            page = await context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            await install_step_up_gate(page)
            await setup_fresh_login(context, page, fixture)
            await page.goto(ORIGIN + '/admin/')
            await authenticate_fresh_launch(page)
            await page.locator('.mobile-tabs [data-action=more]').click()
            await page.locator('#drawerContent [data-route=marketing]').click()
            await page.locator('[data-action=messageList]').click()
            await page.locator('#drawerFoot [data-action=messageEditor]').click()
            boxes = page.locator('.message-destinations [data-message-destination]')
            assert await boxes.evaluate_all('(b)=>b.map(x=>x.dataset.messageDestination)') == ['pwa', 'telegram']
            await expect(page.locator('#messageDest-telegram')).to_be_checked()
            # Penpot layout: kind in the header, four audience chips, tabs, count card.
            await expect(page.locator('.drawer-top #messageKind')).to_have_value('broadcast')
            await expect(page.locator('.message-chip-grid select')).to_have_count(4)
            await expect(page.locator('#messagePreview [data-preview=matched]')).to_have_text('3')
            await expect(page.locator('#messagePreview [data-preview=deliverable]')).to_have_text('1')
            await page.screenshot(path=str(output / 'message-editor-telegram-390.png'), full_page=True)
            for lang in ('uz', 'ru', 'tj'):
                await page.locator(f'[data-message-tab={lang}]').click()
                await expect(page.locator(f'[data-message-tab={lang}]')).to_have_attribute('aria-selected', 'true')
                await page.locator('#messageText').fill('PWA QA ' + lang)
            await page.locator('[data-message-tab=uz]').click()
            await expect(page.locator('#messageText')).to_have_value('PWA QA uz')
            # No destination selected: inline refusal, no server request.
            await page.locator('label:has(#messageDest-telegram)').click()
            before = len(calls)
            await page.locator('[data-action=managementPrepare]').click()
            await expect(page.locator('#messageValidation')).to_have_text(await copy(page, 'messageDestinationsRequired'))
            assert not [p for p in calls[before:] if p.endswith('messages/prepare')], calls[before:]
            await page.locator('label:has(#messageDest-pwa)').click()
            await expect(page.locator('#messageDest-pwa')).to_be_checked()
            await expect(page.locator('#messagePreview [data-preview=deliveries]')).to_have_text('2')
            await expect(page.locator('#messagePreview [data-preview=excluded]')).to_have_text('1')
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            await page.screenshot(path=str(output / 'message-destinations-390.png'), full_page=True)
            async with page.expect_response(lambda r: r.url.endswith('/api/admin/v1/messages/prepare')) as prepared:
                await page.locator('[data-action=managementPrepare]').click()
            proposal = (await (await prepared.value).json())['proposed']
            assert (proposal['destinations'], proposal['destination_counts'], proposal['audience_count']) == (
                ['pwa'], {'pwa': 2}, 2), proposal
            await wait_step_up(page)
            async with page.expect_response(lambda r: r.url.endswith('/api/admin/v1/messages/save')) as saved:
                await finish_step_up(page)
            job_id = (await (await saved.value).json())['job']['job_id']
            await expect(page.locator('.saved-animation')).to_be_visible(timeout=15000)
            async with asyncio.timeout(15):
                while True:
                    async with fixture.sessions() as db:
                        done = await db.scalar(select(func.count()).select_from(Claim).where(
                            Claim.job_id == job_id, Claim.status == 'attempted'))
                    if done == 2:
                        break
                    await asyncio.sleep(.1)
            assert not sent, sent
            async with fixture.sessions() as db:
                keys = (await db.scalars(select(AccountNoticeDelivery.key).order_by(AccountNoticeDelivery.user_id))).all()
            assert keys == ['admin_message_pwa', 'admin_message_pwa'], keys
            await expect(page.locator('#overlay')).to_have_count(0, timeout=6500)
            await page.locator('[data-action=messageList]').click()
            await page.locator(f'[data-message-job="{job_id}"]').click()
            card = page.locator('#drawerContent .destination-card[data-destination=pwa]')
            await expect(card).to_contain_text(await copy(page, 'destPwa'))
            await expect(card).to_contain_text((await copy(page, 'messageDestAttempted')) + ' · 2')
            await expect(page.locator('#drawerContent .message-result-note')).to_have_text(
                await copy(page, 'messageReadNotConfirmed'))
            await expect(page.locator('#drawerContent .message-result-title')).to_have_text('PWA QA uz')
            await page.screenshot(path=str(output / 'message-destinations-detail-390.png'), full_page=True)
            await page.locator('.drawer-close').click()
            # §7.1 Users platform filter: OR inside, panel stays open, reset clears it.
            await page.locator('.mobile-tabs [data-route=users]').click()
            cards = page.locator('.user-cards [data-user-detail]')
            listed = lambda: cards.evaluate_all('(b)=>b.map(x=>Number(x.dataset.userDetail))')
            await expect(cards).to_have_count(3)
            # Penpot "Танланган платформалар": chip under the search opens the sheet.
            chip = page.locator('.user-platform-row [data-action=userPlatforms]')
            await expect(chip).to_have_text((await copy(page, 'userPlatformsAll')) + '⌄')
            await chip.click()
            await expect(page.locator('#userPlatformAll')).to_be_checked()
            await page.locator('label:has([data-sheet-platform=pwa])').click()
            await expect(page.locator('#userPlatformAll')).not_to_be_checked()
            await expect(page.locator('#userPlatformSummary')).to_have_text('PWA')
            await page.screenshot(path=str(output / 'users-platform-sheet-390.png'))
            async with page.expect_response(lambda r: r.url.endswith('/api/admin/v1/users/search')) as searched:
                await page.locator('[data-action=applyUserPlatforms]').click()
            assert (await searched.value).request.post_data_json['platforms'] == ['pwa']
            await expect(cards).to_have_count(2)
            assert await listed() == [2, 1], await listed()
            await expect(chip).to_have_text('PWA⌄')
            # "Хабар етказиш мумкин" disables "Номаълум манба" and uses delivery reach.
            await chip.click()
            await page.locator('#userPlatformCriterion').select_option('reachable')
            await expect(page.locator('[data-sheet-platform=unknown]')).to_be_disabled()
            await page.locator('label:has([data-sheet-platform=telegram_bot])').click()
            await expect(page.locator('#userPlatformSummary')).to_have_text('PWA + Telegram бот')
            async with page.expect_response(lambda r: r.url.endswith('/api/admin/v1/users/search')) as searched:
                await page.locator('[data-action=applyUserPlatforms]').click()
            body = (await searched.value).request.post_data_json
            assert (body['platforms'], body['platform_criterion']) == (['pwa', 'telegram_bot'], 'reachable'), body
            await expect(cards).to_have_count(3)
            # Segment filter still ANDs with platforms.
            await page.locator('[data-user-filter-toggle]').click()
            await page.locator('[data-user-segment=blocked]:not([data-user-filter-reset])').click()
            await expect(cards).to_have_count(0)
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            await page.screenshot(path=str(output / 'users-platform-filter-390.png'))
            # §7.3: the status is one removable chip; the platform scope is required
            # context. No match explains the scope and offers the other platforms.
            blocked_label = await copy(page, 'userFilterBlocked')
            status_chip = page.locator('.active-filter-row .filter-chip')
            await expect(status_chip).to_have_text(blocked_label + '×')
            await expect(status_chip).to_have_attribute('aria-label', (await copy(page, 'removeFilter')) + ': ' + blocked_label)
            empty = page.locator('.users-no-match')
            await expect(empty.locator('h2')).to_have_text(await copy(page, 'usersNoMatch'))
            await expect(empty).to_contain_text(await copy(page, 'usersFiltersKept'))
            widen = empty.locator('[data-action=userSearchAllPlatforms]')
            await expect(widen).to_have_text(await copy(page, 'usersOtherPlatforms'))
            await page.screenshot(path=str(output / 'users-no-match-390.png'), full_page=True)
            async with page.expect_response(lambda r: r.url.endswith('/api/admin/v1/users/search')) as searched:
                await widen.click()
            body = (await searched.value).request.post_data_json
            assert body['segment'] == 'blocked' and 'platforms' not in body, body
            await expect(chip).to_have_text((await copy(page, 'userPlatformsAll')) + '⌄')
            await expect(status_chip).to_have_text(blocked_label + '×')
            await expect(page.locator('[data-action=userSearchAllPlatforms]')).to_have_count(0)
            # «Clear optional filters» only appears while one is applied and keeps the platform scope.
            await chip.click()
            await page.locator('label:has([data-sheet-platform=pwa])').click()
            await page.locator('[data-action=applyUserPlatforms]').click()
            await expect(chip).to_have_text('PWA⌄')
            await page.locator('[data-user-filter-toggle]').click()
            clear = page.locator('[data-user-filter-reset]')
            await expect(clear).to_have_text(await copy(page, 'clearOptionalFilters'))
            async with page.expect_response(lambda r: r.url.endswith('/api/admin/v1/users/search')) as searched:
                await clear.click()
            body = (await searched.value).request.post_data_json
            assert body['segment'] == 'all' and body['platforms'] == ['pwa'], body
            await expect(status_chip).to_have_count(0)
            await expect(chip).to_have_text('PWA⌄')
            await expect(cards).to_have_count(2)
            await page.locator('[data-user-filter-toggle]').click()
            await expect(page.locator('[data-user-filter-reset]')).to_have_count(0)
            await page.locator('[data-user-filter-toggle]').click()
            await chip.click()
            await page.locator('label:has(#userPlatformAll)').click()
            await page.locator('[data-action=applyUserPlatforms]').click()
            await expect(cards).to_have_count(3)
            # Removing the chip clears only the status.
            await page.locator('[data-user-filter-toggle]').click()
            await page.locator('.user-filter-choice[data-user-segment=blocked]').click()
            await expect(status_chip).to_have_count(1)
            await status_chip.click()
            await expect(status_chip).to_have_count(0)
            await expect(cards).to_have_count(3)
            # A late answer for a superseded read never replaces the newer screen.
            slow['segment'] = 'free'
            await page.locator('[data-user-filter-toggle]').click()
            await page.locator('.user-filter-choice[data-user-segment=free]').click()
            await page.locator('.mobile-tabs [data-route=payments]').click()
            await expect(page.locator('.topbar .page-title')).to_have_text(await copy(page, 'payments'))
            await page.wait_for_timeout(2000)
            await expect(page.locator('.topbar .page-title')).to_have_text(await copy(page, 'payments'))
            await expect(page.locator('.user-cards')).to_have_count(0)
            slow['segment'] = None
            await page.locator('.mobile-tabs [data-route=users]').click()
            await expect(cards).to_have_count(3)
            await chip.click()
            await page.locator('label:has(#userPlatformAll)').click()
            await page.locator('[data-action=applyUserPlatforms]').click()
            await expect(cards).to_have_count(3)
            assert not errors, errors
            # Assertions are complete; a section read still in flight after the
            # last switch must not turn teardown into a failure (seen on Linux CI).
            await context.unroute_all(behavior='ignoreErrors')
            await browser.close()
        print('Scoped messages: server-offered Telegram/PWA choice, empty-choice refusal, signed PWA-only broadcast '
              'to a Telegram-less account, PWA inbox rows without any Bot call and per-destination detail and the Users platform filter at 390 passed')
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
