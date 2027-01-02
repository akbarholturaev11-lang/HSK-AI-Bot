"""Synthetic browser QA with real SQL + WebAuthn server verification.

No network/provider calls: https://hskai.app requests are served by ASGI in
memory. Chromium's virtual authenticator is NOT physical biometric evidence.
Run: python -m tests.e2e.admin_pwa_browser --output /tmp/admin-pwa-browser
"""
import argparse
import asyncio
import base64
import io
import csv
import json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import socket
import uvicorn
from types import SimpleNamespace
from fastapi.responses import JSONResponse
from unittest.mock import AsyncMock, patch
from uuid import uuid4
from PIL import Image, ImageDraw

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from playwright.async_api import async_playwright, expect
from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.pool import StaticPool

from tests.e2e.admin_pwa_step_up_gate import install_step_up_gate, wait_step_up, finish_step_up

from app.db.base import Base
from app.db.models.ai_usage import AIUsageEvent
from app.db.models.bot_feedback import BotFeedback
from app.db.models.course_progress import CourseProgress
from app.db.models.payment import Payment
from app.db.models.release_feedback import ReleaseFeedbackCampaign, ReleaseFeedbackResponse
from app.db.models.user import User
from app.db.models.user_identity import UserIdentity
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.admin_pwa_enrollment_grant import AdminPwaEnrollmentGrant
from app.db.models.admin_pwa_native_report import AdminPwaNativeReport
from app.db.models.admin_pwa_inbox_triage import AdminPwaInboxTriage, AdminPwaInboxTriageAudit
from app.db.models.admin_pwa_payment_review import AdminPwaPaymentReview
from app.db.models.admin_pwa_webauthn import AdminPwaCredential
from app.admin_api.pwa_approval import start_pwa_approval, approve_pwa_approval
from app.admin_api.pwa_enrollment import finalize_google_admin_enrollment
from app.admin_api.pwa_enrollment_transport import create_admin_pwa_completion_router
from app.admin_api.pwa_webauthn_transport import create_admin_pwa_webauthn_router
from app.admin_api.pwa_bootstrap import create_admin_pwa_bootstrap_router
from app.admin_api.pwa_google_transport import create_admin_pwa_google_router
from app.admin_api.pwa_webauthn_login_transport import create_admin_pwa_passkey_login_router
from app.admin_api.pwa_step_up_transport import create_admin_pwa_step_up_router
from app.admin_api.pwa_passkey_management import create_admin_pwa_passkey_management_router
from app.admin_api.pwa_payment_review_transport import create_admin_pwa_payment_review_router
from app.admin_api.pwa_payment_receipts import create_admin_pwa_receipt_router, download_receipt_image
from app.admin_api.pwa_mcp_management import create_admin_pwa_mcp_management_router
from app.admin_api.pwa_mcp_oauth import begin_mcp_authorization, decide_mcp_consent, exchange_mcp_code, pkce_s256
from app.admin_api.pwa_mcp_resource import verify_readonly_mcp_bearer
from app.admin_api.pwa_read import create_admin_pwa_read_router
from app.admin_api.pwa_access_grants import create_admin_pwa_access_grant_router
from app.admin_api.pwa_course_access import create_admin_pwa_course_access_router
from app.admin_api.pwa_hsk30_settings import create_admin_pwa_hsk30_settings_router
from app.admin_api.pwa_limits import create_admin_pwa_limits_router
from app.admin_api.pwa_feedback_analytics import create_admin_pwa_feedback_analytics_router
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.admin_api.pwa_inbox_triage import create_admin_pwa_inbox_triage_router
from app.admin_api.pwa_inbox_attachments import create_admin_pwa_inbox_attachment_router
from app.api.monitoring_intake import create_monitoring_intake_router
from app.services.desktop_auth_service import DesktopAuthService
from tests.monitoring_chain import PG_URL, client_event, pg_sessions
from tests.test_pwa_browser_auth import settings as learner_settings
from tests.test_admin_pwa_payment_review import PaymentFixtures, COOKIE
from tests.test_admin_pwa_webauthn_crypto_vectors import CRED_ID, HANDLE, cose_es256_public_key
from tests.test_admin_pwa_receipts import png

ORIGIN='https://hskai.app'


async def wait_js(page, predicate):
    # Playwright 1.56 wait_for_function internally calls in-page eval, which
    # strict CSP correctly blocks on Linux. Direct debugger evaluation avoids
    # that helper path without changing/bypassing the app's CSP.
    async with asyncio.timeout(10):
        while not await page.evaluate(predicate):
            await asyncio.sleep(.025)


class Fixture(PaymentFixtures):
    pass


async def setup_fresh_login(context, page, fixture, *, with_authenticator=False, sign_count=0):
    """Use actual WebAuthn registration fixture key, never inject a session cookie."""
    cdp=await context.new_cdp_session(page)
    await cdp.send('WebAuthn.enable')
    auth=await cdp.send('WebAuthn.addVirtualAuthenticator',{'options':{
        'protocol':'ctap2','transport':'internal','hasResidentKey':True,
        'hasUserVerification':True,'isUserVerified':True,
        'automaticPresenceSimulation':True}})
    private_key=fixture.key.private_bytes(serialization.Encoding.DER,serialization.PrivateFormat.PKCS8,
                                         serialization.NoEncryption())
    await cdp.send('WebAuthn.addCredential',{'authenticatorId':auth['authenticatorId'],'credential':{
        'credentialId':base64.b64encode(CRED_ID).decode(),
        'isResidentCredential':True,'rpId':'hskai.app',
        'privateKey':base64.b64encode(private_key).decode(),
        'userHandle':base64.b64encode(HANDLE).decode(),'signCount':sign_count,
        'userName':'synthetic-admin','userDisplayName':'Synthetic QA'}})
    return (cdp,auth['authenticatorId']) if with_authenticator else cdp


async def authenticate_fresh_launch(page):
    """Require a new browser-backed assertion, with manual fallback if blocked."""
    try:
        # Chromium virtual UV normally accepts the launch-triggered ceremony
        # without a button. Safari can require a user activation on fallback.
        await expect(page.locator('.app')).to_be_visible(timeout=12000)
    except AssertionError:
        await expect(page.locator('[data-action=signin]')).to_be_visible(timeout=10000)
        await page.locator('[data-action=signin]').click()
        await expect(page.locator('.app')).to_be_visible(timeout=20000)


async def owner_login_browser_checks(output):
    """Real isolated passkey assertions; Telegram deliberately not configured."""
    fixture = Fixture()
    engine = create_async_engine('sqlite+aiosqlite:///:memory:', poolclass=StaticPool)
    try:
        fixture.sessions = async_sessionmaker(engine, expire_on_commit=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await fixture.seed_payment()
        settings = fixture.settings
        settings.ADMIN_PWA_CANONICAL_OWNER_ENABLED = True
        settings.ADMIN_PWA_LEGACY_OWNER_FALLBACK_ENABLED = False
        settings.admin_id_list = []
        settings.BOT_USERNAME = ""
        async with fixture.sessions.begin() as db:
            (await db.get(User, 101)).telegram_id = None
            db.add(AdminPwaAuthority(user_id=101, role="owner", granted_by_user_id=101,
                                     granted_at=datetime.now(timezone.utc)))
        app = FastAPI()
        for factory in (create_admin_pwa_bootstrap_router, create_admin_pwa_google_router,
                        create_admin_pwa_passkey_login_router, create_admin_pwa_read_router,
                        create_admin_pwa_step_up_router, create_admin_pwa_passkey_management_router,
                        create_admin_pwa_completion_router, create_admin_pwa_webauthn_router):
            app.include_router(factory(settings_obj=settings, session_factory=fixture.sessions))
        calls = []
        lose_registration_response = False
        # Every session here shares one in-memory connection: a page request that ends between
        # an insert of this test and its commit would roll the insert back.
        one_connection = asyncio.Lock()
        async def serve(route):
            nonlocal lose_registration_response
            request = route.request
            assert request.url.startswith(ORIGIN + '/'), 'Unexpected external browser request'
            path = request.url.removeprefix(ORIGIN)
            calls.append(path)
            headers = await request.all_headers()
            async with one_connection, AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
                response = await client.request(request.method, path, headers=headers,
                                                content=request.post_data_buffer)
            if lose_registration_response and path.endswith('/auth/passkey/register/verify') and response.status_code == 200:
                # Commit occurred. The simulated gateway failure conceals the
                # successful result, exactly the case the UI must not retry.
                lose_registration_response = False
                await route.fulfill(status=503, json={'ok': False, 'error': 'synthetic_gateway_unavailable'})
                return
            headers = dict(response.headers)
            headers.pop('content-length', None)
            cookies = response.headers.get_list('set-cookie')
            if cookies:
                headers['set-cookie'] = '\n'.join(cookies)
            await route.fulfill(status=response.status_code, headers=headers, body=response.content)

        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            context = await browser.new_context(service_workers='block')
            await context.route('**/*', serve)
            page = await context.new_page()
            await setup_fresh_login(context, page, fixture)
            await install_step_up_gate(page)
            # Simulate the browser needing a tap for its first request;
            # the next call uses the real virtual assertion and server.
            await page.add_init_script("""(() => {
                const nativeGet = navigator.credentials.get.bind(navigator.credentials);
                let requiresTap = true;
                navigator.credentials.get = function(options) {
                    if (requiresTap && options.publicKey) {
                        requiresTap = false;
                        return Promise.reject(new DOMException('Requires gesture', 'NotAllowedError'));
                    }
                    return nativeGet(options);
                };
            })();""")
            for width, height in ((390, 844), (1280, 800)):
                await page.set_viewport_size({'width': width, 'height': height})
                calls.clear()
                await page.goto(ORIGIN + '/admin/')
                button = page.locator('[data-action=signin]')
                await expect(button).to_be_visible()
                labels = await page.evaluate('window.HSKAI_ADMIN_I18N.uz')
                await expect(page.locator('.auth-telegram-status')).to_have_text(labels['telegramDown']+labels['telegramDownHint'])
                await expect(page.locator('.auth-panel button:visible')).to_have_count(1)
                await expect(page.locator('[data-action=google]')).to_have_count(0)
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(output / f'owner-login-no-telegram-{width}.png'))
                await button.click()
                await expect(page.locator('.app')).to_be_visible(timeout=15000)
                assert any(path.endswith('/auth/passkey/login/verify') for path in calls)
                assert not any('/auth/telegram/' in path or '/auth/google/' in path for path in calls), calls

                # The visible target is a synthetic second row. WebAuthn can
                # only use the other credential to sign its exact removal.
                target = str(uuid4())
                async with one_connection, fixture.sessions.begin() as db:
                    db.add(AdminPwaCredential(
                        id=target, user_id=101, credential_id=target.encode("ascii"),
                        public_key=cose_es256_public_key(ec.generate_private_key(ec.SECP256R1())),
                        user_handle=HANDLE, device_type="single_device", sign_count=0,
                        backed_up=False, created_at=datetime.now(timezone.utc),
                    ))
                    if width == 1280:
                        # Verify the existing approved setup link is offered
                        # when Bot pairing is configured, without opening it.
                        (await db.get(User, 101)).telegram_id = 9001
                        settings.admin_id_list = [9001]
                        settings.BOT_USERNAME = "syntheticQaBot"
                if width < 760:
                    more = page.locator('.mobile-tabs [data-action=more]')
                    await expect(more).to_be_enabled()
                    await more.click()
                    await page.locator('#overlay [data-route=system]').click()
                else:
                    await page.locator('.sidebar [data-route=system]').click()
                await page.locator('[data-action=ownerSecurity]').click()
                await expect(page.locator('.owner-key-row')).to_have_count(2)
                if width == 1280:
                    setup = page.locator('.owner-key-setup')
                    await setup.locator('summary').click()
                    await expect(setup.locator('input')).to_have_value(ORIGIN + '/admin/')
                else:
                    await expect(page.locator('.owner-key-setup')).to_have_text(labels['ownerBackupUnavailable'])
                await page.screenshot(path=str(output / f'owner-keys-before-{width}.png'))
                await page.locator(f'[data-owner-key-revoke="{target}"]').click()
                await wait_js(page, '() => window.stepUpWaiting === true')
                disclosure = page.locator('#drawerContent [role=status]')
                await expect(disclosure).to_be_visible()
                await expect(disclosure).to_have_text(labels['ownerKeySessionHint'])
                assert await disclosure.evaluate("(p) => p.scrollHeight <= p.clientHeight + 1 && !p.classList.contains('hint-fold')")
                await finish_step_up(page)
                await expect(page.locator('.saved-animation')).to_be_visible(timeout=15000)
                await expect(page.locator('#overlay')).to_be_hidden(timeout=6000)
                await page.locator('[data-action=ownerSecurity]').click()
                await expect(page.locator('.owner-key-row')).to_have_count(1)
                await expect(page.locator('[data-owner-key-revoke]')).to_be_disabled()
                await expect(page.locator('#drawerContent .source-note').first).to_have_text(labels['ownerLastKey'])
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(output / f'owner-last-key-{width}.png'))
                async with fixture.sessions() as db:
                    assert (await db.get(AdminPwaCredential, target)).revoked_at is not None
                await page.locator('.drawer-close').click()

            # Synthetic already-linked owner and private approval. All
            # registration and state reads still use the real server.
            subject_hash = '7' * 64
            settings.GOOGLE_DESKTOP_CLIENT_ID = 'synthetic-owner-recovery-client'
            settings.DESKTOP_AUTH_SIGNING_SECRET = 'S' * 64
            async with fixture.sessions.begin() as db:
                db.add(UserIdentity(id=str(uuid4()), user_id=101, provider='google', subject_hash=subject_hash,
                                    audience=settings.GOOGLE_DESKTOP_CLIENT_ID))

            async def create_recovery_handoff():
                async with fixture.sessions() as db:
                    return await start_pwa_approval(db, verified_google_subject_hash=subject_hash,
                                                   verified_google_audience=settings.GOOGLE_DESKTOP_CLIENT_ID)

            async def approve_handoff(handoff):
                async with fixture.sessions() as db:
                    assert await approve_pwa_approval(db, request_id=handoff.request_id,
                        verified_bot_telegram_id=9001, settings_obj=settings, recovery=True)

            async def recovery_page(hints):
                ctx = await browser.new_context(viewport={'width': 390, 'height': 844}, service_workers='block')
                await ctx.route('**/*', serve)
                await ctx.add_cookies([{'name': '__Host-hskai_admin_'+name, 'value': value, 'url': ORIGIN,
                                        'httpOnly': True, 'secure': True, 'sameSite': 'Lax'}
                                       for name, value in hints.items()])
                return ctx, await ctx.new_page()

            handoff = await create_recovery_handoff()
            pairing_ctx, pairing = await recovery_page({'request': handoff.request_id, 'approval': handoff.browser_proof})
            await pairing.goto(ORIGIN + '/admin/')
            await expect(pairing.locator('.pairing-code')).to_be_visible()
            await expect(pairing.locator('.approval-actions a')).to_have_attribute(
                'href', 'https://t.me/syntheticQaBot?start=admin_pwa_' + handoff.request_id)
            await approve_handoff(handoff)
            await pairing.locator('[data-action=approval]').click()
            await expect(pairing.locator('[data-action=enroll]')).to_be_visible()

            # Connection loss after grant issuance, before the single
            # registration challenge reaches the server. Resumption may not
            # issue a second challenge or repeat the approved grant.
            async def unavailable_options(route):
                await route.fulfill(status=503, json={'ok': False, 'error': 'synthetic_gateway_unavailable'})
            await pairing.route('**/auth/passkey/register/options', unavailable_options)
            await pairing.locator('[data-action=enroll]').click()
            await expect(pairing.locator('.auth-panel [role=alert]')).to_have_text(labels['error'])
            cookies = {row['name'].removeprefix('__Host-hskai_admin_'): row['value']
                       for row in await pairing_ctx.cookies() if row['name'] in
                       ('__Host-hskai_admin_approval', '__Host-hskai_admin_enroll')}
            assert set(cookies) == {'enroll', 'approval'}
            async with fixture.sessions() as db:
                grant = await db.scalar(select(AdminPwaEnrollmentGrant).where(
                    AdminPwaEnrollmentGrant.approval_id == handoff.request_id))
                assert (grant.expires_at - grant.created_at).total_seconds() == 900
                assert grant.consumed_at is None

            # Restore only the two existing grant cookies, not the original,
            # shorter-lived request cookie.
            resumed_ctx, resumed = await recovery_page(cookies)
            cdp = await resumed_ctx.new_cdp_session(resumed)
            await cdp.send('WebAuthn.enable')
            await cdp.send('WebAuthn.addVirtualAuthenticator', {'options': {
                'protocol': 'ctap2', 'transport': 'internal', 'hasResidentKey': True,
                'hasUserVerification': True, 'isUserVerified': True, 'automaticPresenceSimulation': True}})
            calls.clear()
            await resumed.goto(ORIGIN + '/admin/')
            await expect(resumed.locator('.auth-panel')).to_contain_text(labels['ownerResumeEnrollmentHint'])
            lose_registration_response = True
            await resumed.locator('[data-action=enroll]').click()
            await expect(resumed.locator('.auth-panel [role=status]')).to_have_text(labels['ownerEnrollmentUnknown'])
            await expect(resumed.locator('[data-action=enroll]')).to_have_count(0)
            await expect(resumed.locator('[data-action=google]')).to_have_text(labels['ownerRestartRecovery'])
            await resumed.locator('[data-action=signin]').click()
            await expect(resumed.locator('.app')).to_be_visible(timeout=15000)
            assert sum(path.endswith('/auth/passkey/register/verify') for path in calls) == 1, calls
            assert not any(path.endswith('/auth/telegram/complete') for path in calls), calls
            async with fixture.sessions() as db:
                grant = await db.scalar(select(AdminPwaEnrollmentGrant).where(
                    AdminPwaEnrollmentGrant.approval_id == handoff.request_id))
                assert grant.consumed_at is not None

            expired_handoff = await create_recovery_handoff()
            await approve_handoff(expired_handoff)
            async with fixture.sessions() as db:
                expired = await finalize_google_admin_enrollment(
                    db, request_id=expired_handoff.request_id, browser_proof=expired_handoff.browser_proof,
                    settings_obj=settings, issue_passkey_grant=True)
                assert expired.grant.recovery
            async with fixture.sessions.begin() as db:
                expired_row = await db.scalar(select(AdminPwaEnrollmentGrant).where(
                    AdminPwaEnrollmentGrant.approval_id == expired_handoff.request_id))
                expired_row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
                expired_row.created_at = expired_row.expires_at - timedelta(minutes=15)
            for case, hints in (('used', cookies), ('expired', {
                    'enroll': expired.grant.token, 'approval': expired_handoff.browser_proof})):
                _, blocked = await recovery_page(hints)
                calls.clear()
                await blocked.goto(ORIGIN + '/admin/')
                await blocked.locator('[data-action=enroll]').click()
                await expect(blocked.locator('.auth-panel [role=status]')).to_contain_text(labels['ownerRecoveryInvalid'])
                await expect(blocked.locator('[data-action=google]')).to_have_text(labels['ownerRestartRecovery'])
                assert not any(path.endswith('/auth/passkey/register/verify') for path in calls), calls
                await blocked.screenshot(path=str(output / f'owner-recovery-link-{case}.png'))
                await blocked.locator('[data-action=ownerReturnSignIn]').click()
                await expect(blocked.locator('[data-action=signin]')).to_be_visible()
            await browser.close()
    finally:
        await engine.dispose()
    print('Owner login/security/recovery: mobile and desktop, signed key removal, resumable single-use grant, invalid links', flush=True)


async def complete_telegram_lesson_through_route(sessions):
    """Audit #43: the Telegram completion that Course > Telegram shows below is
    written by the real signed Mini App lesson routes (start, then complete with
    its proof), so route -> stored row -> Admin analytics -> browser is one run.
    tests/test_analytics_platform_chain.py proves the same chain on PostgreSQL."""
    import hashlib, hmac, time
    from contextlib import ExitStack
    from urllib.parse import urlencode
    import app.main as main
    import tests.test_pwa_browser_auth as pwa
    from app.api.miniapp_entitlements import create_miniapp_entitlements_router
    learner_settings=pwa.settings()
    async with sessions() as db:
        # A learner placed at HSK 1, so the beginner Starter 0 gate does not apply.
        (await db.get(User,2)).level='hsk1'
        await db.commit()
    with ExitStack() as stack:
        for key,value in vars(learner_settings).items():
            stack.enter_context(patch.object(main.settings,key,value))
        for target in ('app.main.async_session_maker','app.services.conversion_funnel_service.async_session_maker',
                       'app.services.entitlements.shadow.async_session_maker'):
            stack.enter_context(patch(target,sessions))
        learner=FastAPI()
        learner.include_router(create_miniapp_entitlements_router(session_factory=sessions,settings_obj=learner_settings))
        learner.add_api_route('/api/v3/lesson/complete',main.v3_course_lesson_complete,methods=['POST'])
        # Account 2 (Pro trial) is the fixture's Telegram learner (ID 2002).
        values={'auth_date':str(int(time.time())),'user':json.dumps({'id':2002})}
        secret=hmac.new(b'WebAppData',learner_settings.BOT_TOKEN.encode(),hashlib.sha256).digest()
        check='\n'.join(f'{key}={value}' for key,value in sorted(values.items()))
        values['hash']=hmac.new(secret,check.encode(),hashlib.sha256).hexdigest()
        headers={'X-Telegram-Init-Data':urlencode(values)}
        body={'lesson_id':1,'level':'hsk1'}
        async with AsyncClient(transport=ASGITransport(app=learner),base_url=pwa.ORIGIN) as client:
            started=await client.post('/api/v3/lesson/start',headers=headers,json=body)
            assert started.status_code==200,started.text
            done=await client.post('/api/v3/lesson/complete',headers=headers,
                                   json={**body,'completion_proof':started.json()['completion_proof']})
            assert done.status_code==200,done.text
    from app.db.models.course_miniapp_event import CourseMiniAppEvent
    async with sessions() as db:
        payloads=(await db.execute(select(CourseMiniAppEvent.payload_json).where(
            CourseMiniAppEvent.event_name=='lesson_completed'))).scalars().all()
    # The route, not the caller, set the client as the payload's final key.
    assert len(payloads)==1 and payloads[0].endswith('"client":"telegram"}'),payloads


async def browser_checks(output, *, learning_loop_only=False, learning_loop_final=False, receipt_only=False):
    fixture=Fixture()
    fixture.engine=create_async_engine('sqlite+aiosqlite:///:memory:',poolclass=StaticPool)
    async with fixture.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    fixture.sessions=async_sessionmaker(fixture.engine,expire_on_commit=False)
    await fixture.seed_payment()
    async with fixture.sessions() as db:
        user=await db.get(User,1)
        user.full_name='<img src=x onerror=alert(1)> QA account'
        user.created_at=datetime(2026,5,12,tzinfo=timezone.utc)
        user.payment_method='alipay'
        user.selected_plan_type='1_month'
        # Only these QA accounts cover visual entitlement badge variants.
        subscriber=await db.get(User,101)
        subscriber.status='active'
        subscriber.payment_status='approved'
        subscriber.end_date=datetime.now(timezone.utc)+timedelta(days=40)
        subscriber.selected_plan_type='3_months'
        trial=await db.get(User,2)
        trial.pro_trial_ends_at=datetime.now(timezone.utc)+timedelta(days=4)
        trial.selected_plan_type='10_days'
        db.add(CourseProgress(user_id=1,level='HSK1',completed_lessons_count=7))
        db.add(AIUsageEvent(user_id=1,source='qa',model='fixture',cost_usd=.025,total_tokens=123))
        db.add(BotFeedback(user_id=1,telegram_id=1001,status='completed',disliked_code='price',
                           disliked_text='<script>private QA feedback</script>',
                           completed_at=datetime.now(timezone.utc)))
        db.add(BotFeedback(user_id=2,telegram_id=2002,status='completed',disliked_text='other account QA feedback'))
        for index in range(11):
            db.add(Payment(user_id=1,amount=index+1,currency='TJS',plan_type='1_month',payment_status='approved'))
        # Task 4.2 UI half: PWA Pro stages as the inline-event and PWA Lava start
        # routes write them; tests/test_pwa_pro_funnel_chain.py proves the routes
        # and the provider-verified payment.
        from app.db.models.conversion_funnel_event import ConversionFunnelEvent
        for attempt,names in (('qa-pwa-browse',('pwa_pro_opened',)),
                              ('qa-pwa-buy',('pwa_pro_opened','pwa_pro_plan_selected','pwa_pro_checkout_started'))):
            for step,name in enumerate(names,1):
                db.add(ConversionFunnelEvent(user_id=2,telegram_id=2002,event_name=name,source='v3_locked_lesson',
                    payload_json=json.dumps({'event_id':f'{attempt}:{step}','attempt_id':attempt,'plan_type':'1_month',
                                             'payment_method':'lava','transport':'iphone_pwa'})))
        # Native UI/server stage shapes; actual bearer-to-ledger chain is tested
        # in test_android_pro_funnel_chain.py, including canonical native owner.
        for attempt,names in (('qa-native-browse',('android_pro_opened',)),
                              ('qa-native-buy',('android_pro_opened','android_pro_plan_selected','android_pro_checkout_started'))):
            for step,name in enumerate(names,1):
                db.add(ConversionFunnelEvent(user_id=1,event_name=name,source='course_limit',
                    payload_json=json.dumps({'event_id':f'{attempt}:{step}','attempt_id':attempt,'plan_type':'1_month',
                                             'payment_method':'lava','transport':'android'})))
        # R1 UI half: an Android lesson open as the bearer lesson route writes it;
        # tests/test_analytics_platform_chain.py proves the route.
        from app.db.models.course_miniapp_event import CourseMiniAppEvent
        db.add(CourseMiniAppEvent(user_id=1,telegram_id=1001,event_name='android_lesson_started',source='android_course',
                                  level='hsk1',lesson_order=1,dedupe_key='android-lesson-start:qa',
                                  payload_json='{"client":"android"}',created_at=datetime.now(timezone.utc)-timedelta(hours=1)))
        db.add(CourseMiniAppEvent(user_id=1,telegram_id=1001,event_name='onboarding_completed',source='course_onboarding',
                                  payload_json='{"activation_variant":"direct_start_v1","client":"android"}',
                                  created_at=datetime.now(timezone.utc)-timedelta(hours=1,minutes=1)))
        # R2 UI half: PWA rows as the PWA onboarding, event and handoff routes
        # write them; tests/test_analytics_platform_chain.py proves the routes.
        for name,hours,payload in (('test_completed',30,'{"score":1,"client":"iphone_pwa"}'),
                                   ('pwa_handoff_completed',26,'{"target_platform":"ios"}'),
                                   ('lesson_started',25,'{"lesson_order":1,"client":"iphone_pwa"}'),
                                   ('onboarding_completed',3,'{"activation_variant":"direct_start_v1","client":"iphone_pwa"}'),
                                   ('lesson_started',2.99,'{"lesson_order":1,"client":"iphone_pwa"}')):
            db.add(CourseMiniAppEvent(user_id=2,telegram_id=2002,event_name=name,source='pwa_course_v3',
                                      payload_json=payload,created_at=datetime.now(timezone.utc)-timedelta(hours=hours)))
        # ALR-01 UI half: SRS review evidence as CourseWordMasteryService writes it;
        # tests/test_course_review_evidence*.py prove the writer and the reader.
        # Quests hub Stage 1: two visitors of Practice, one of whom opened the dictionary on two days.
        for uid,section,entry,days in ((1,'hub','tab',1),(2,'hub','tab',1),(1,'dictionary','hub',1),(1,'dictionary','hub',2)):
            db.add(CourseMiniAppEvent(user_id=uid,event_name='practice_section_opened',source='practice_telegram',
                dedupe_key=uuid4().hex,created_at=datetime.now(timezone.utc)-timedelta(days=days),
                payload_json=json.dumps({'section':section,'entry':entry},separators=(',',':'))))
        from app.db.models.course_word_review_daily import CourseWordReviewDaily
        yesterday=(datetime.now(timezone.utc)-timedelta(days=1)).date()
        for uid,source,box,timing,correct,wrong in ((1,'practice',1,'due',3,1),(2,'voice',2,'due',1,0),(1,'practice',0,'new',2,1)):
            db.add(CourseWordReviewDaily(review_day=yesterday,user_id=uid,skill='recognition',source=source,
                                         box_before=box,timing=timing,correct_count=correct,wrong_count=wrong))
        # R3 UI half: an Android entry as the Android subscription routes write
        # it; tests/test_analytics_platform_chain.py proves the routes.
        from app.db.models.subscription_entry_event import SubscriptionEntryEvent
        # Course friends: one pair that agreed two days ago, asked from the rating.
        from app.db.models.course_friendship import CourseFriendship
        asked=datetime.now(timezone.utc)-timedelta(days=2)
        db.add(CourseFriendship(user_low_id=1,user_high_id=2,status='friends',requested_by_id=1,requested_at=asked,
            source='rating',accepted_at=asked+timedelta(hours=1)))
        # Lenta: one learner finished the first part and opened the second one, another only started.
        from app.db.models.story_series import StoryPartProgress
        for uid,part,client,ended in ((1,1,'android',True),(1,2,'android',False),(2,1,'telegram',False)):
            db.add(StoryPartProgress(user_id=uid,series='fire-mountain',part=part,platform=client,day=asked.date(),check_word='热',
                started_at=asked+timedelta(minutes=part),finished_at=asked+timedelta(minutes=3) if ended else None,
                correct=True if ended else None))
        # What one learner says about Lenta, and the day the new tabs opened for everybody: nine days ago.
        from app.db.models.bot_setting import BotSetting
        from app.services.course_training_hub import OPENED_AT
        db.add(BotFeedback(user_id=1,topic='stories',status='completed',language='uz',liked_code='stories_story',disliked_code='stories_fast',
            submitted_platform='android',completed_at=asked))
        db.add(BotSetting(key=OPENED_AT,value=(datetime.now(timezone.utc)-timedelta(days=9)).isoformat()))
        db.add(SubscriptionEntryEvent(user_id=1,telegram_id=1001,source='android_course_limit',client='android',
                                      created_at=datetime.now(timezone.utc)-timedelta(hours=2)))
        await db.execute(update(AdminPwaSession).values(revoked_at=__import__('datetime').datetime.now(__import__('datetime').timezone.utc)))
        await db.commit()
    await complete_telegram_lesson_through_route(fixture.sessions)
    if learning_loop_only:
        from app.db.models.course_xp_event import CourseXpEvent
        from app.services.course_learning_loop_service import Assignment, BusinessBaseline, assignment_bucket, ASSIGNMENT_KEY, RUN_SOURCE
        from app.db.models.course_miniapp_event import CourseMiniAppEvent
        enrolled=datetime.now(timezone.utc)-timedelta(days=9)
        bucket=assignment_bucket(1)
        loop_arm='treatment' if bucket<50 else 'control'
        assignment=Assignment(arm=loop_arm,bucket=bucket,cohort='existing',ab_enrolled_at=enrolled,
            activated_at=enrolled,client='android',access_state='free',version=2,purchase_eligibility='eligible',
            business=BusinessBaseline(history='retained_ledger',trial_used=False,sales_arm='unassigned'))
        async with fixture.sessions() as db:
            # Existing synthetic approvals are after this cohort's 7-day window.
            # Add one verified manual approval inside it, using its original time.
            await db.execute(update(Payment).where(Payment.user_id==1,Payment.payment_status=='approved')
                .values(reviewed_at=datetime.now(timezone.utc)))
            db.add(Payment(user_id=1,plan_type='1_month',amount=20,currency='USD',payment_status='approved',
                submitted_at=enrolled,reviewed_at=enrolled+timedelta(hours=1)))
            db.add(CourseMiniAppEvent(user_id=1,event_name='learning_loop_assigned',source=RUN_SOURCE,
                dedupe_key=ASSIGNMENT_KEY,payload_json=assignment.model_dump_json(),created_at=enrolled))
            studied=enrolled+timedelta(hours=25)
            db.add(CourseXpEvent(user_id=1,activity_type='lesson',activity_ref='loop-browser-study',xp=1,
                activity_date=studied.date(),week_start=studied.date(),created_at=studied))
            for stage in ('issued','shown','answered'):
                payload=dict(version=1,purpose='probe_immediate',probe_unit='1'*64,probe_window='immediate',
                    probe_anchor_us=int(enrolled.timestamp()*1000000),response_mode='recognition_choice')
                if stage=='answered':payload.update(correct=True,unaided=True,verified=True)
                db.add(CourseMiniAppEvent(user_id=1,event_name='learning_loop_receipt_'+stage,source=RUN_SOURCE,
                    dedupe_key='loop-browser-probe:'+stage,payload_json=json.dumps(payload,separators=(',',':')),created_at=studied))
            await db.commit()
    if learning_loop_final:
        from tests import test_course_learning_loop_outcomes as final_fixtures
        final_case=final_fixtures.FixedWindowOutcomesTests()
        final_case.sessions=fixture.sessions
        with patch.object(final_fixtures,'STAMP',datetime.now(timezone.utc)-timedelta(days=46)):
            await final_case.prepare()
    settings=fixture.settings
    settings.ADMIN_PWA_MCP_ENABLED=True
    settings.ADMIN_PWA_MCP_TRANSPORT_ENABLED=True
    settings.ADMIN_PWA_MCP_RESOURCE=ORIGIN+'/mcp'
    settings.ADMIN_PWA_MCP_CLIENT_ID='synthetic-browser-client'
    settings.ADMIN_PWA_MCP_REDIRECT_URI='https://registered-client.example/callback'
    settings.GOOGLE_DESKTOP_CLIENT_ID="synthetic-browser-client"
    settings.DESKTOP_AUTH_SIGNING_SECRET="H"*64
    app=FastAPI()
    common={'settings_obj':settings,'session_factory':fixture.sessions}
    for factory in (create_admin_pwa_bootstrap_router,create_admin_pwa_google_router,
                    create_admin_pwa_passkey_login_router,create_admin_pwa_step_up_router,
                    create_admin_pwa_payment_review_router,create_admin_pwa_read_router,
                    create_admin_pwa_feedback_analytics_router,create_admin_pwa_inbox_triage_router,
                    create_admin_pwa_completion_router,create_admin_pwa_webauthn_router,
                    create_admin_pwa_mcp_management_router,
                     create_admin_pwa_course_access_router,create_admin_pwa_hsk30_settings_router,
                     create_admin_pwa_limits_router):
        app.include_router(factory(**common))
    from app.admin_api.pwa_settings import create_admin_pwa_settings_router
    app.include_router(create_admin_pwa_settings_router(**common))
    receipt_failure=False
    receipt_waiting, release_receipt=asyncio.Event(),asyncio.Event()
    async def load_receipt(reference):
        if receipt_failure:
            receipt_waiting.set()
            await asyncio.wait_for(release_receipt.wait(),10)
            raise RuntimeError('synthetic receipt transport failure')
        return png(),'image/png'

    app.include_router(create_admin_pwa_receipt_router(**common,loader=load_receipt))
    calls=[];drop_review=False;fail_reads=False;fail_prepare=False
    hold_boot_unread=False
    srm_display_fixture=None
    unread_paused,release_unread=asyncio.Event(),asyncio.Event()
    async def serve(route):
        nonlocal drop_review,hold_boot_unread
        request=route.request
        path=request.url.removeprefix(ORIGIN)
        if not request.url.startswith(ORIGIN+'/'):
            raise AssertionError('Unexpected external browser request')
        if path=='/admin/sw.js':
            await route.abort();return
        calls.append((path,request.method,request.post_data_json if request.method=='POST' else None))
        if fail_reads and path in ('/api/admin/v1/statistics','/api/admin/v1/analytics'):
            await route.fulfill(status=503,json={'ok':False,'error':'synthetic_failure'});return
        if fail_prepare and path=='/api/admin/v1/payments/prepare-review':
            await route.fulfill(status=503,json={'ok':False,'error':'synthetic_failure'});return
        async with AsyncClient(transport=ASGITransport(app=app),base_url=ORIGIN) as client:
            response=await client.request(request.method,path,headers=await request.all_headers(),content=request.post_data_buffer)
        if hold_boot_unread and path=='/api/admin/v1/inbox/unread-count':
            hold_boot_unread=False
            unread_paused.set()
            await release_unread.wait()
        headers=dict(response.headers)
        headers.pop('content-length',None)
        cookies=response.headers.get_list('set-cookie')
        if cookies:headers['set-cookie']='\n'.join(cookies)
        if drop_review and path=='/api/admin/v1/payments/review':
            drop_review=False
            await route.abort();return
        if srm_display_fixture is not None and path=='/api/admin/v1/analytics' and response.status_code==200:
            payload=response.json()
            loop=payload.get('metrics',{}).get('learning_loop',{}).get('outcomes')
            if loop:
                # Display-only response fixture; real SQL/auth ran above and
                # the server snapshot and export endpoint remain untouched.
                loop['allocation_integrity']['overall'].update(srm_display_fixture)
                await route.fulfill(status=200,headers=headers,json=payload);return
        if response.status_code>=400 and '/auth/step-up/' in path:print('Step-up failure',response.status_code,response.text,flush=True)
        await route.fulfill(status=response.status_code,headers=headers,body=response.content)
    async def verify_receipt_presentation(page):
        nonlocal receipt_failure
        review=page.locator('[data-review]:visible')
        status=page.locator('#receiptStatus')
        image=page.locator('#receiptImage')
        approve=page.locator('#drawerFoot [data-action=approve]')
        reject=page.locator('#drawerFoot [data-action=reject]')
        reason=page.locator('#rejectReason')
        def protected_receipt(response):
            return response.url.startswith(f'{ORIGIN}/api/admin/v1/payments/{fixture.payment_id}/receipt?receipt_sha256=')
        def attempts():
            return [path for path,_,_ in calls
                    if path.endswith(('/prepare-review','/payments/review','/step-up/options'))]

        before=attempts()
        async with fixture.sessions() as db:
            source_reference=(await db.get(Payment,fixture.payment_id)).screenshot_file_id
            assert source_reference
        try:
            for width in (390,1440):
                await page.set_viewport_size({'width':width,'height':844 if width==390 else 1000})
                await expect(review).to_have_count(1)
                # Distinct signed references avoid reusing Chromium's decoded
                # image from the other viewport's success case.
                async with fixture.sessions() as db:
                    (await db.get(Payment,fixture.payment_id)).screenshot_file_id=f'{source_reference}-{width}'
                    await db.commit()
                requests_before=sum('/receipt?' in path for path,_,_ in calls)
                receipt_waiting.clear()
                release_receipt.clear()
                receipt_failure=True
                try:
                    async with page.expect_response(protected_receipt) as failure:
                        await review.click()
                        await asyncio.wait_for(receipt_waiting.wait(),10)
                        try:
                            await expect(status).to_have_attribute('role','status')
                            await expect(status).to_have_text('Юкланмоқда…')
                            await expect(image).to_be_hidden()
                            await expect(approve).to_be_disabled()
                            await expect(reject).to_be_disabled()
                        finally:
                            release_receipt.set()
                    response=await failure.value
                    assert response.status==503 and response.headers['cache-control']=='no-store'
                    await expect(status).to_have_text('Чекни ҳозир очиб бўлмади.')
                    await expect(image).to_be_hidden()
                    await expect(approve).to_be_disabled()
                    await expect(reject).to_be_disabled()
                    assert sum('/receipt?' in path for path,_,_ in calls)==requests_before+1
                    await page.screenshot(path=str(output/f'receipt-unavailable-{width}.png'))
                    await page.locator('.drawer-close').click()
                finally:
                    receipt_failure=False
                    release_receipt.set()

                async with fixture.sessions() as db:
                    payment=await db.get(Payment,fixture.payment_id)
                    reference=payment.screenshot_file_id
                    assert reference
                    payment.screenshot_file_id=None
                    await db.commit()
                try:
                    requests_before=sum('/receipt?' in path for path,_,_ in calls)
                    await review.click()
                    await expect(status).to_have_text('Чек бириктирилмаган.')
                    await expect(image).to_have_count(0)
                    await expect(approve).to_be_disabled()
                    await expect(reject).to_be_disabled()
                    assert sum('/receipt?' in path for path,_,_ in calls)==requests_before
                    await page.locator('.drawer-close').click()
                finally:
                    async with fixture.sessions() as db:
                        (await db.get(Payment,fixture.payment_id)).screenshot_file_id=reference
                        await db.commit()

                async with page.expect_response(protected_receipt) as loaded:
                    await review.click()
                response=await loaded.value
                assert response.status==200 and response.headers['content-type']=='image/png'
                await expect(image).to_be_visible()
                assert await image.evaluate('(img) => img.naturalWidth')>0
                await expect(status).to_be_hidden()
                await expect(approve).to_be_enabled()
                await expect(reject).to_be_enabled()
                await reject.click()
                await expect(reason).to_be_focused()
                assert attempts()==before, 'Receipt states and blank rejection must not prepare, sign, or submit'
                await page.locator('.drawer-close').click()
        finally:
            async with fixture.sessions() as db:
                (await db.get(Payment,fixture.payment_id)).screenshot_file_id=source_reference
                await db.commit()
        print('Receipt presentation: protected 503 and 200, no request without a reference, both decision gates and existing reject field at 390/1440 passed',flush=True)

    async with async_playwright() as pw:
        browser=await pw.chromium.launch()
        context=await browser.new_context(viewport={'width':1440,'height':1000},service_workers='block')
        await context.route('**/*',serve)
        page=await context.new_page()
        await install_step_up_gate(page)
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        await page.add_init_script("window.cspFailures=[];document.addEventListener('securitypolicyviolation',e=>window.cspFailures.push(e.violatedDirective));")
        cdp=await context.new_cdp_session(page)
        await cdp.send('WebAuthn.enable')
        auth=await cdp.send('WebAuthn.addVirtualAuthenticator',{'options':{
            'protocol':'ctap2','transport':'internal','hasResidentKey':True,
            'hasUserVerification':True,'isUserVerified':True,'automaticPresenceSimulation':True}})
        auth_id=auth['authenticatorId']
        b64=lambda value:base64.b64encode(value).decode()
        await cdp.send('WebAuthn.addCredential',{'authenticatorId':auth_id,'credential':{
            'credentialId':b64(CRED_ID),'isResidentCredential':True,'rpId':'hskai.app',
            'privateKey':b64(fixture.key.private_bytes(serialization.Encoding.DER,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())),
            'userHandle':b64(HANDLE),'signCount':0,'userName':'synthetic-admin','userDisplayName':'Synthetic QA'}})
        await page.goto(ORIGIN+'/admin/')
        await authenticate_fresh_launch(page)
        assert not any(path.endswith('step-up/options') for path,_,_ in calls)
        await expect(page.locator('.sidebar')).to_be_visible(timeout=20000)
        if receipt_only:
            await page.locator('.nav [data-route=payments]').click()
            await verify_receipt_presentation(page)
            assert not errors,errors
            assert not await page.evaluate("window.cspFailures")
            await browser.close()
            await fixture.engine.dispose()
            return
        if learning_loop_final:
            await page.locator('[data-route=stats]').first.click()
            await page.locator('[data-stats-tab=course]').click()
            for width in (1440,390):
                await page.set_viewport_size({'width':width,'height':1000})
                for language in ('uz',):
                    advanced=page.locator('[data-advanced-analytics]')
                    if not await advanced.evaluate('(details) => details.open'):
                        await advanced.locator('summary').click()
                    labels=await page.evaluate(f'window.HSKAI_ADMIN_I18N.{language}')
                    final=page.locator('#advancedAnalyticsBody .analytics-panel').first
                    await expect(final.locator('h2')).to_have_text(labels['analyticsLoopEvaluation'])
                    await expect(final.locator('tbody tr')).to_have_count(36)
                    first=final.locator('tbody tr').first
                    await expect(first.locator('td').nth(1)).to_have_text('2')
                    await expect(first.locator('td').nth(2)).to_have_text('2')
                    await expect(first.locator('td').nth(4)).to_have_text('3')
                    await page.locator('[data-menu-toggle=learningLoopExportMenu]').click()
                    async with page.expect_download() as downloaded:
                        await page.locator('[data-loop-export=json]').click()
                    exported=json.loads((await (await downloaded.value).path()).read_text())
                    assert exported['analysis']['primary']['overall']['effect']==3
                    assert exported['analysis']['shipping_decision'] is None
                    assert exported['period']=='weekly'
                    assert sum(g['assigned'] for a in exported['groups'].values() for g in a.values())==0
                    await page.screenshot(path=str(output/f'loop-final-{language}-{width}.png'),full_page=True)
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            await page.set_viewport_size({'width':1440,'height':1000})
            await page.locator('[data-route=system]').first.click()
            await page.locator('[data-setting-kind=learning_loop]').click()
            await expect(page.locator('#learningLoopMode')).to_have_value('ab')
            await expect(page.locator('#drawerContent .review-summary dd')).to_have_text(labels['learningLoopModeoff'])
            save=page.locator('[data-action=managementPrepare]')
            await expect(save).to_be_disabled()
            await page.locator('#learningLoopMode').select_option('off')
            await expect(save).to_be_enabled()
            await page.locator('#learningLoopMode').select_option('ab')
            await expect(save).to_be_disabled()
            await page.locator('#learningLoopVeto').select_option('true')
            await save.click();await wait_step_up(page);await finish_step_up(page)
            await expect(page.locator('.saved-animation')).to_be_visible()
            await expect(page.locator('#overlay')).to_be_hidden(timeout=5000)
            from app.services.course_learning_loop_service import CourseLearningLoopService
            async with fixture.sessions() as db:
                saved=await CourseLearningLoopService(db).get_settings()
                assert saved.mode=='ab' and saved.veto and saved.for_time(datetime.now(timezone.utc)).mode=='off'
            assert not errors,errors
            await browser.close();await fixture.engine.dispose()
            print('Learning Loop final: fixed SQL window/export, Uzbek Cyrillic mobile/desktop, dirty/revert and real signed veto passed',flush=True)
            return
        if learning_loop_only:
            await expect(page.locator('.metric')).to_have_count(4)
            await page.locator('[data-route=stats]').first.click()
            await expect(page.locator('.stats-category-metrics .metric')).to_have_count(8)
            await page.locator('[data-action=period]').click()
            await page.locator('[data-period=all_time]').click()
            await expect(page.locator('.stats-category-metrics .metric')).to_have_count(8)
            await page.locator('[data-stats-tab=course]').click()
            await expect(page.locator('.stats-category-metrics .metric')).to_have_count(11)
            for width in (1440,390):
                await page.set_viewport_size({'width':width,'height':1000})
                for language in ('uz',):
                    advanced=page.locator('[data-advanced-analytics]')
                    if not await advanced.evaluate('(details) => details.open'):
                        await advanced.locator('summary').click()
                    labels=await page.evaluate(f"window.HSKAI_ADMIN_I18N.{language}")
                    loop=page.locator('#advancedAnalyticsBody .analytics-panel').nth(1)
                    await expect(loop.locator('h2')).to_have_text(labels['analyticsLearningLoop'])
                    await expect(loop.locator('tbody tr')).to_have_count(4)
                    row=loop.locator('tbody tr',has_text=labels['analyticsArm'+loop_arm]+' · '+labels['analyticsLoopCohortexisting'])
                    await expect(row.locator('td')).to_have_text([labels['analyticsArm'+loop_arm]+' · '+labels['analyticsLoopCohortexisting'],'1','1'])
                    await expect(loop.locator('tbody tr td:nth-child(3)',has_text='—')).to_have_count(3)
                    probes=page.locator('#advancedAnalyticsBody .analytics-panel').nth(2)
                    await expect(probes.locator('h2')).to_have_text(labels['analyticsLoopProbes'])
                    await expect(probes.locator('tbody tr')).to_have_count(1)
                    await expect(probes.locator('tbody tr td').nth(1)).to_have_text('1')
                    await expect(probes.locator('tbody tr td').nth(2)).to_have_text('1')
                    await expect(probes.locator('tbody tr td').nth(4)).to_have_text('1')
                    await expect(probes.locator('tbody tr td').nth(5)).to_have_text('100% … 100%')
                    business=page.locator('#advancedAnalyticsBody .analytics-panel').nth(3)
                    await expect(business.locator('h2')).to_have_text(labels['analyticsLoopPro'])
                    paid=business.locator('tbody tr',has_text=labels['analyticsArm'+loop_arm]+' · '+labels['analyticsLoopCohortexisting'])
                    await expect(paid.locator('td')).to_have_text([labels['analyticsArm'+loop_arm]+' · '+labels['analyticsLoopCohortexisting'],
                        '1','1','1','0','0','100%','100% … 100%','0','0 / 0 / 0'])
                    balance=page.locator('#advancedAnalyticsBody .analytics-panel').nth(4)
                    await expect(balance.locator('h2')).to_have_text(labels['analyticsLoopBalance'])
                    frozen=balance.locator('tbody tr',has_text=labels['analyticsArm'+loop_arm]+' · '+labels['analyticsLoopCohortexisting'])
                    await expect(frozen.locator('td')).to_have_text([labels['analyticsArm'+loop_arm]+' · '+labels['analyticsLoopCohortexisting'],
                        '0','1','0','0','0','1','0','0'])
                    safety=page.locator('#advancedAnalyticsBody .analytics-panel').nth(5)
                    await expect(safety.locator('h2')).to_have_text(labels['analyticsLoopSafety'])
                    observed=safety.locator('tbody tr',has_text=labels['analyticsArm'+loop_arm]+' · '+labels['analyticsLoopCohortexisting'])
                    await expect(observed.locator('td')).to_have_text([labels['analyticsArm'+loop_arm]+' · '+labels['analyticsLoopCohortexisting'],
                        '1','1','0','0','0','—','0'])
                    allocation=page.locator('#advancedAnalyticsBody .analytics-panel').nth(6)
                    await expect(allocation.locator('h2')).to_have_text(labels['analyticsLoopAllocation'])
                    await expect(allocation.locator('tbody tr')).to_have_count(3)
                    overall=allocation.locator('tbody tr').first
                    await expect(overall.locator('td')).to_have_text([labels['all'],
                        '1' if loop_arm=='control' else '0','1' if loop_arm=='treatment' else '0','1',labels['analyticsLoopUncalibrated']])
                    for export_format in ('json','csv'):
                        trigger=page.locator('[data-menu-toggle=learningLoopExportMenu]')
                        await expect(trigger).to_be_enabled()
                        await trigger.click()
                        async with page.expect_download() as pending:
                            await page.locator(f'[data-loop-export={export_format}]').click()
                        download=await pending.value
                        assert download.suggested_filename==f'hskai-learning-loop-all_time.{export_format}'
                        destination=output/f'loop-export-{language}-{width}.{export_format}'
                        await download.save_as(destination)
                        raw=destination.read_bytes()
                        assert 0<len(raw)<=128*1024
                        assert b'user_id' not in raw and b'<img' not in raw
                        if export_format=='json':
                            exported=json.loads(raw)
                            assert exported['dataset']=='hskai_learning_loop'
                            assert exported['groups'][loop_arm]['existing']['business']['purchase']['verified_first_paid']==1
                            assert exported['analysis'] is None
                            assert exported['groups'][loop_arm]['existing']['safety']['progressed_accounts']==1
                            assert exported['safety_coverage']['total_cost'] is None
                            assert exported['allocation_integrity']['overall']['assigned']==1
                            assert exported['allocation_integrity']['shipping_decision'] is None
                        else:
                            exported=list(csv.DictReader(io.StringIO(raw.decode())))
                            assert next(row['value'] for row in exported if row['metric']=='dataset')=='hskai_learning_loop'
                    await expect(page.locator('[data-menu-toggle=learningLoopExportMenu]')).to_be_enabled()
                    async def reload_loop():
                        for selected in ('funnel','course'):
                            async with page.expect_response(lambda response,section=selected:
                                response.url==ORIGIN+'/api/admin/v1/analytics'
                                and (response.request.post_data_json or {}).get('section')==section):
                                await page.locator(f'[data-stats-tab={selected}]').click()
                        await expect(page.locator('.stats-category-metrics .metric')).to_have_count(11)
                        await page.locator('[data-advanced-analytics] summary').click()
                    # Check the real renderer through its response transport,
                    # without exposing or rewriting private application state.
                    probability=page.locator('#advancedAnalyticsBody .analytics-panel').nth(6).locator('tbody tr').first.locator('td').nth(3)
                    srm_display_fixture={'p_value':.00123,'mismatch':False}
                    await reload_loop()
                    await expect(probability).to_be_visible()
                    assert float((await probability.inner_text()).replace(',','.'))==.00123
                    srm_display_fixture={'p_value':.000123,'mismatch':True}
                    await reload_loop()
                    await expect(probability).to_have_text('< 0.001')
                    srm_display_fixture=None
                    await reload_loop()
                    await expect(probability).to_have_text('1')
                    await page.screenshot(path=str(output/f'loop-days-{language}-{width}.png'),full_page=True)
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not errors,errors
            await browser.close()
            await fixture.engine.dispose()
            print('Learning Loop qualified-day disclosure: three locales, mobile/desktop, real SQL, no JS errors',flush=True)
            return
        # Push flag defaults OFF: no button and no subscription/permission flow.
        await expect(page.locator('[data-action=pushSettings]')).to_have_count(0)
        assert not any('/push/' in path for path,_,_ in calls)
        assert any(path.endswith('login/verify') for path,_,_ in calls)
        cookies=await context.cookies()
        assert any(row['name']=='__Host-hskai_admin' and row['httpOnly'] and row['secure'] for row in cookies)
        assert '__Host-hskai_admin=' not in await page.evaluate('document.cookie')
        await expect(page.locator('.metric')).to_have_count(4)
        # Penpot «Бошқарув маркази»: four figures, one decision and the folded actions.
        await expect(page.locator('.home-spark')).to_have_count(1)
        await expect(page.locator('.analytics-panel,.activity-bar')).to_have_count(0)
        await expect(page.locator('[data-action=feedback]')).to_have_count(1)
        await expect(page.locator('.home-attention')).to_contain_text('1 та тўловни текшириш')
        await expect(page.locator('[data-home-cohort=expiring_pro]')).to_have_count(0)
        await page.locator('[data-action=homeActions]').click()
        await expect(page.locator('.home-actions [data-home-cohort]')).to_have_count(3)
        await expect(page.locator('.home-quick .tile-btn')).to_have_count(4)
        await page.locator('[data-home-cohort=expiring_pro]').click()
        await expect(page.locator('[data-user-filter-toggle]')).to_be_visible()
        assert any(path=='/api/admin/v1/users/search' and body['segment']=='expiring_pro' for path,method,body in calls if body)
        await page.locator('[data-route=home]').first.click()
        await expect(page.locator('.home-metric')).to_have_count(4)

        await page.screenshot(path=str(output/'desktop-statistics.png'),full_page=True)
        for width in (1280,390):
            await page.set_viewport_size({'width':width,'height':1000})
            await expect(page.locator('html')).to_have_attribute('lang','uz-Cyrl')
            await expect(page.locator('.locale-select,#locale,#drawerLocale')).to_have_count(0)
        await page.set_viewport_size({'width':1440,'height':1000})
        await page.locator('[data-action=platform]').click()
        await page.locator('[data-platform=iphone_pwa]').click()
        # Wait for the actual platform result before opening a menu that
        # settlement would replace.
        await expect(page.locator('#content .skeleton')).to_have_count(0)
        await expect(page.locator('#content .analytics-panel, #content .state-panel').first).to_be_visible()
        await expect(page.locator('.metric')).to_have_count(0)
        await page.locator('[data-action=platform]').click()
        await page.locator('[data-platform=overall]').click()
        await expect(page.locator('.metric')).to_have_count(4)
        await page.locator('[data-action=period]').click()
        await page.locator('[data-period=all_time]').click()
        await expect(page.locator('.metric')).to_have_count(4)
        label=await page.evaluate('window.HSKAI_ADMIN_I18N.uz.analyticsActivePro')
        await expect(page.locator('.metric').nth(1)).to_contain_text(label)
        fail_reads=True
        await page.locator('[data-route=stats]').first.click()
        await expect(page.locator('[data-action=reload]')).to_be_visible()
        fail_reads=False
        await page.locator('[data-action=reload]').click()
        await expect(page.locator('.activity-bar')).to_have_count(30)  # «Бутун давр» draws the last 30 days
        await page.locator('[data-route=users]').first.click()
        await expect(page.locator('.data-table tbody tr')).to_have_count(3)
        await expect(page.locator('.user-table thead th')).to_have_count(9)
        await expect(page.locator('.user-table thead')).to_contain_text('Кириш платформаси')
        await expect(page.locator('.user-table tr[data-user-row="1"] td')).to_have_count(9)
        await expect(page.locator('.user-table tr[data-user-row="1"] .user-age')).not_to_have_text('—')
        await expect(page.locator('.user-table tr[data-user-row="1"] .user-plan-method-cell')).to_have_text('1 ой · Alipay')
        await expect(page.locator('.user-table tr[data-user-row="1"] .user-status-pill')).to_have_text('Бепул')
        await expect(page.locator('.user-table tr[data-user-row="1"] .user-status-pill')).to_have_class('pill user-status-pill gray')
        await expect(page.locator('.user-table tr[data-user-row="2"] .user-status-pill')).to_have_text('Pro синови')
        await expect(page.locator('.user-table tr[data-user-row="2"] .user-status-pill')).to_have_class('pill user-status-pill amber')
        await expect(page.locator('.user-table tr[data-user-row="101"] .user-status-pill')).to_have_text('Pro')
        await expect(page.locator('.user-table tr[data-user-row="101"] .user-status-pill')).to_have_class('pill user-status-pill green')
        await expect(page.locator('.user-table tr[data-user-row="101"] .user-plan-method-cell')).to_contain_text('3 ой')
        await expect(page.locator('.data-table img')).to_have_count(0)
        await expect(page.locator('.user-search-icon svg')).to_have_count(1)
        await page.locator('[data-user-filter-toggle]').click()
        await expect(page.locator('#userFilterPanel .user-filter-choice[data-user-segment]')).to_have_count(11)
        # §7.1 Penpot: platforms live in their own chip and sheet, not in this panel.
        await expect(page.locator('#userFilterPanel [data-user-platform],#userFilterPanel [data-sheet-platform]')).to_have_count(0)
        await expect(page.locator('.user-platform-row [data-action=userPlatforms]')).to_be_visible()
        await page.locator('[data-user-segment="all"]').last.click()
        await expect(page.locator('#userFilterPanel')).to_be_hidden()
        # Unsaved search text must be applied with the selected filter, rather
        # than resetting to the last submitted query on rerender.
        await page.locator('#userQuery').fill('999999')
        await page.locator('[data-user-filter-toggle]').click()
        await page.locator('.user-filter-choice[data-user-segment="free"]').click()
        await expect(page.locator('#userQuery')).to_have_value('999999')
        await expect(page.locator('.data-table')).to_have_count(0)
        assert any(path.endswith('/users/search') and body.get('segment')=='free'
                   and body.get('query')=='999999'
                   for path,_,body in calls if isinstance(body,dict))
        await page.locator('#userQuery').fill('')
        await page.locator('[data-user-filter-toggle]').click()
        await page.locator('.user-filter-choice[data-user-segment="all"]').click()
        await expect(page.locator('.data-table tbody tr')).to_have_count(3)
        await page.locator('#userQuery').fill('999999')
        await page.locator('#searchForm button[type=submit]').click()
        await expect(page.locator('.data-table')).to_have_count(0)
        await page.locator('#userQuery').fill('1')
        await page.locator('#searchForm button[type=submit]').click()
        await expect(page.locator('.data-table tbody tr')).to_have_count(1)
        await page.locator('.user-table [data-user-detail="1"]').click()
        await expect(page.locator('#drawerTitle')).to_have_text('Аккаунт профили')
        await expect(page.locator('#drawerContent')).to_contain_text('<img src=x onerror=alert(1)> QA account')
        await expect(page.locator('#drawerContent img')).to_have_count(0)
        await expect(page.locator('#profilePayments')).to_be_hidden()
        await page.locator('[data-profile-details]>summary').click()
        await expect(page.locator('#profilePayments article')).to_have_count(10)
        await page.locator('[data-profile-payments]').click()
        await expect(page.locator('#profilePayments article')).to_have_count(2)
        await expect(page.locator('[data-profile-payments]')).to_have_count(0)
        await page.screenshot(path=str(output/'desktop-user-profile.png'),full_page=True)
        await page.locator('[data-user-feedback]').click()
        await expect(page.locator('.inbox-minimal-row')).not_to_have_count(0)
        assert await page.locator('#inboxSearchForm,#inboxSource,#inboxPriority').count()==0
        # A source-labelled preview is now visible in the authenticated list,
        # but any markup from a user must remain escaped and non-executable.
        bot_entry=page.locator('.inbox-minimal-row[data-inbox-open^="bot:"]').first
        await expect(bot_entry.locator('.inbox-row-preview')).to_contain_text('<script>private QA feedback</script>')
        await expect(page.locator('#drawerContent script')).to_have_count(0)
        await expect(page.locator('#drawerContent')).not_to_contain_text('other account QA feedback')
        await bot_entry.click()
        await expect(page.locator('.inbox-details')).to_contain_text('<script>private QA feedback</script>')
        await expect(page.locator('.inbox-details script')).to_have_count(0)
        await expect(page.locator('.inbox-details')).not_to_contain_text('other account QA feedback')
        assert any(path.endswith('/inbox/triage') and body.get('operation')=='mark_read'
                   for path,_,body in calls if isinstance(body,dict))
        await expect(page.locator('.inbox-back')).to_have_count(0)
        await page.locator('.drawer-close').click()
        await page.locator('[data-action=feedback]').click()
        await expect(page.locator('.inbox-minimal-row')).not_to_have_count(0)
        await page.locator('.drawer-close').click()
        await page.locator('[data-route=payments]').first.click()
        await expect(page.locator('.payment-table-wrap')).to_be_visible()
        await expect(page.locator('.payment-table thead th')).to_have_count(8)
        await expect(page.locator('.payment-cards')).to_be_hidden()
        # Financial review stays server-backed while the V10 tab layout moves
        # every existing financial editor out of the legacy System directory.
        await expect(page.locator('.finance-tabs [role="tab"]')).to_have_count(4)
        await page.locator('[data-finance-tab="prices"]').click()
        # No redundant title-only price tile: all nine tariffs appear immediately.
        await expect(page.locator('[data-price-target]')).to_have_count(9)
        await expect(page.locator('.finance-tile [data-action="priceSettings"]')).to_have_count(0)
        await page.locator('[data-finance-tab="methods"]').click()
        # Penpot «Реквизитлар»: two banks, two QR cards and one Lava.top card
        # that opens the settings and the payments.
        await expect(page.locator('.method-card')).to_have_count(2)
        await page.locator('[data-action="lavaMenu"]').click()
        await expect(page.locator('#overlay [data-action="lavaSettings"]')).to_have_count(1)
        await expect(page.locator('#overlay [data-action="lavaPayments"]')).to_have_count(1)
        await expect(page.locator('#drawerFoot')).to_be_hidden()
        await page.locator('.drawer-close').click()
        await expect(page.locator('[data-qr-tariff]')).to_have_count(6)
        await expect(page.locator('[data-payment-qr-target]')).to_have_count(12)
        await expect(page.locator('[data-qr-scope="subscription_20"]')).to_have_count(6)
        await expect(page.locator('[data-qr-tariff="alipay-1_month"] [data-qr-scope="subscription"]')).to_have_count(1)
        await expect(page.locator('[data-qr-tariff="alipay-1_month"] [data-qr-scope="subscription_20"]')).to_have_count(1)
        await expect(page.locator('[data-setting-kind="payment_details"]')).to_have_count(2)
        await page.locator('[data-finance-tab="portfolio"]').click()
        await expect(page.locator('.finance-portfolio-inline')).to_be_visible()
        await expect(page.locator('.finance-tile [data-action="portfolioHistory"]')).to_have_count(0)
        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        await page.locator('[data-finance-tab="payments"]').click()
        await expect(page.locator('.payment-table-wrap')).to_be_visible()
        await page.locator('[data-route=users]').first.click()
        await page.set_viewport_size({'width':390,'height':844})
        await expect(page.locator('.mobile-tabs button')).to_have_count(5)
        assert await page.locator('.mobile-tabs button').all_text_contents()==['Асосий','Таҳлил','Одамлар','Тўловлар','Яна']
        await expect(page.locator('.topbar [data-action=more]')).to_have_count(0)
        await expect(page.locator('.user-table-wrap')).to_be_hidden()
        await expect(page.locator('.user-cards .user-card')).not_to_have_count(0)
        await expect(page.locator('.user-cards [data-user-detail="1"]')).to_contain_text('1 ой · Alipay')
        await expect(page.locator('.user-cards [data-user-detail="1"] .user-status-pill')).to_have_text('Бепул')
        await expect(page.locator('.user-cards [data-user-detail="2"] .user-status-pill')).to_have_text('Pro синови')
        await expect(page.locator('.user-cards [data-user-detail="101"] .user-status-pill')).to_have_text('Pro')
        await expect(page.locator('.user-cards [data-user-detail="1"]')).to_contain_text('HSK AI’да')
        await page.locator('.mobile-tabs [data-action=more]').click()
        await expect(page.locator('.more-drawer')).to_be_visible()
        await expect(page.locator('.more-drawer [data-route=course]')).to_be_visible()
        sheet=await page.locator('.more-drawer').bounding_box()
        assert sheet and 0<sheet['height']<844 and abs(sheet['y']+sheet['height']-844)<3
        await page.locator('.more-drawer [data-route=course]').click()
        await expect(page.locator('.course-dashboard')).to_be_visible()
        await expect(page.locator('.course-subtabs [role="tab"]')).to_have_count(4)
        await page.locator('[data-course-tab="experiment"]').click()
        # Penpot «Сотув A / B»: the action card and the last thirty days.
        await expect(page.locator('.course-card')).to_have_count(2)
        await expect(page.locator('.course-card').last).to_contain_text('Охирги 30 кун')
        await expect(page.locator('[data-course-stats]')).to_have_count(0)
        await expect(page.locator('.course-card').last).not_to_contain_text('Статистикани очиш')
        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        await page.locator('[data-course-tab="access"]').click()
        await expect(page.locator('[data-course-window]')).not_to_have_count(0)
        await page.locator('[data-course-tab="tracks"]').click()
        await page.locator('.mobile-tabs [data-route=users]').click()
        await page.screenshot(path=str(output/'mobile-users.png'),full_page=True)
        for language in ('uz',):
            await page.locator('.user-cards [data-user-detail="1"]').click()
            await expect(page.locator('#profilePayments article')).to_have_count(10)
            await page.screenshot(path=str(output/f'mobile-user-profile-{language}.png'),full_page=True)
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            await page.locator('.drawer-close').click()
        await page.locator('[data-route=stats]').last.click()
        await expect(page.locator('.stats-category-tabs [data-stats-tab]')).to_have_count(7)
        await expect(page.locator('.activity-bar')).to_have_count(30)  # «Бутун давр» draws the last 30 days
        # Two cards per tab; the remaining tables open once and stay open.
        await expect(page.locator('.stats-category-content>.columns .analytics-panel')).to_have_count(2)
        await page.locator('[data-stats-more]>summary').click()
        await page.locator('[data-stats-tab=overview]').focus()
        await page.keyboard.press('End')
        await expect(page.locator('[data-stats-tab=report]')).to_have_attribute('aria-selected','true')
        await page.keyboard.press('Home')
        await expect(page.locator('[data-stats-tab=overview]')).to_have_attribute('aria-selected','true')
        # §7.2 (Penpot «Таҳлиллар · Платформалар»): one non-additive row per
        # platform for the measured period and a separate unknown row, never zero.
        uz=await page.evaluate("window.HSKAI_ADMIN_I18N.uz")
        await page.locator('[data-stats-tab=platform]').click()
        activity=page.locator('.analytics-panel',has=page.locator('h2',has_text=uz['analyticsPlatformActivity']))
        await expect(activity.locator('tbody tr')).to_have_count(6)
        await expect(activity.locator('thead th')).to_have_text([uz['platform'],uz['analyticsAccounts'],uz['analyticsPeriodShort']])
        await expect(activity.locator('tbody tr').first.locator('td').first).to_have_text(uz['analyticsAndroid'])
        await expect(activity.locator('tbody tr').last.locator('td')).to_have_text([uz['analyticsUnknown'],'—',uz['analyticsStateNoData']])
        await expect(activity).to_contain_text(uz['analyticsRowsNotAdditive'])
        await expect(activity).to_contain_text(uz['analyticsUnionOnce'])
        await page.screenshot(path=str(output/'stats-platform-activity.png'),full_page=True)
        await page.locator('[data-stats-tab=course]').click()
        lead=page.locator('.stats-category-content>.double .stat-info-row')
        await expect(lead).to_have_count(12)
        course_experiment_reads=sum(body.get('section')=='experiments' for path,method,body in calls if path=='/api/admin/v1/analytics' and body)
        # The Course > Sales A/B tab requests its own real metrics; the Stats disclosure
        # must remain lazy and issue exactly one *additional* read when expanded.
        assert course_experiment_reads==1
        await page.locator('[data-advanced-analytics] summary').click()
        await expect(page.locator('#advancedAnalyticsBody table')).to_have_count(7)
        loop=page.locator('#advancedAnalyticsBody .analytics-panel').nth(1)
        await expect(loop.locator('tbody tr')).to_have_count(4)
        await expect(loop.locator('tbody tr td:nth-child(3)')).to_have_text(['—']*4)
        business=page.locator('#advancedAnalyticsBody .analytics-panel').nth(3)
        await expect(business.locator('tbody tr td:nth-child(7)')).to_have_text(['—']*4)
        await expect(page.locator('[data-menu-toggle=learningLoopExportMenu]')).to_have_count(1)
        assert sum(body.get('section')=='experiments' for path,method,body in calls if path=='/api/admin/v1/analytics' and body)==course_experiment_reads+1
        await page.screenshot(path=str(output/'v10-advanced-uz-390.png'),full_page=True)

        await page.locator('[data-stats-tab=funnel]').click()
        await expect(lead).to_have_count(3)
        await page.locator('[data-stats-tab=money]').click()
        await expect(page.locator('.stats-category-content>.double .analytics-panel')).to_have_count(2)
        await expect(page.locator('.analytics-panel').last).to_contain_text(await page.evaluate("new Intl.NumberFormat('uz-Cyrl',{minimumFractionDigits:2,maximumFractionDigits:8}).format(0.025)+' USD'"))
        await page.locator('[data-stats-tab=sources]').click()
        await expect(page.locator('.stats-category-content .analytics-panel')).to_have_count(3)
        await page.locator('[data-stats-tab=report]').click()
        await expect(page.locator('.feedback-analysis')).to_contain_text('Фикрлар таҳлили')
        # Task 5.2: freshness per platform. A platform with no verified records
        # stays listed with a dash; only counts and dates reach the page.
        # Audit #40: the global quality table says it ignores filter and period.
        quality_title,quality_note=await page.evaluate("[window.HSKAI_ADMIN_I18N.uz.analyticsDataQuality,window.HSKAI_ADMIN_I18N.uz.analyticsQualityNote]")
        await expect(page.locator('.analytics-panel',has=page.locator('h2',has_text=quality_title))).to_contain_text(quality_note)
        fresh_title=await page.evaluate("window.HSKAI_ADMIN_I18N.uz.analyticsFreshness")
        fresh=page.locator('.analytics-panel',has=page.locator('h2',has_text=fresh_title))
        await expect(fresh.locator('tbody tr')).to_have_count(9)
        updated=[await fresh.locator('tbody tr').nth(i).locator('td').nth(2).inner_text() for i in range(9)]
        # Per platform: learning, payments, diagnostics. This fixture has no diagnostics.
        assert [value=='—' for value in updated]==[False,True,True,False,False,True,False,True,True], updated
        fresh_text=await fresh.inner_text()
        for secret in ('2002','"client"','telegram_bot'):
            assert secret not in fresh_text, secret
        await expect(page.locator('.feedback-analysis')).to_contain_text('Нарх')
        await page.screenshot(path=str(output/'mobile-statistics-details.png'),full_page=True)
        for width in (390,1440):
            await page.set_viewport_size({'width':width,'height':1000})
            for language in ('uz',):
                for section in ('overview','course','platform','funnel','money','sources','report'):
                    await page.locator('[data-stats-tab='+section+']').click()
                    await expect(page.locator('.stats-category-content')).to_be_visible()
                    if section=='course':
                        # Task 5.1: cross-app return and course-open series carry distinct labels.
                        names=await page.evaluate(f"[window.HSKAI_ADMIN_I18N.{language}.analyticsReturnD1,window.HSKAI_ADMIN_I18N.{language}.analyticsRetentionD1]")
                        assert names[0]!=names[1],names
                        for name in names:
                            await expect(lead.filter(has_text=name)).to_have_count(1)
                        # ALR-01: on-time recall 4/5 and the 1-day interval 3/4, in the active locale.
                        labels=await page.evaluate(f"window.HSKAI_ADMIN_I18N.{language}")
                        knowledge=page.locator('.analytics-panel',has=page.locator('h2',has_text=labels['analyticsKnowledgeRetention']))
                        await expect(knowledge).to_have_count(1)
                        await expect(knowledge.locator('tbody tr').first.locator('td')).to_have_text([labels['analyticsKnowOnTime'],'5','80%'])
                        await expect(knowledge.locator('tbody tr').nth(1).locator('td')).to_have_text([labels['analyticsKnowAfter'].replace('{days}','1'),'4','75%'])
                        await expect(lead.filter(has_text=labels['analyticsKnowledgeRetention'])).to_contain_text('80%')
                        # ALR-02: five states plus the declining subset, and D14/D30 cohort rows (Overall).
                        lifecycle=page.locator('.analytics-panel',has=page.locator('h2',has_text=labels['analyticsLifecycle']))
                        await expect(lifecycle.locator('tbody tr')).to_have_count(6)
                        await expect(lifecycle.locator('tbody tr').first.locator('td').first).to_have_text(labels['analyticsLifecyclenew'])
                        await expect(lifecycle.locator('.stat-info-row',has_text=labels['analyticsStickiness'])).to_have_count(1)
                        friends=page.locator('.analytics-panel',has=page.locator('h2',has_text=labels['analyticsFriends']))
                        await expect(friends.locator('tbody tr').first.locator('td')).to_have_text([labels['analyticsFriendsSourcerating'],'1','1','100%'])
                        await expect(friends.locator('.stat-info-row',has_text=labels['analyticsFriendsPairs'])).to_contain_text('1')
                        stories=page.locator('.analytics-panel',has=page.locator('h2',has_text=labels['analyticsStories']))
                        await expect(stories.locator('table').first.locator('tbody tr').first.locator('td')).to_have_text([labels['analyticsTelegram'],'1','1','0%','—'])
                        await expect(stories.locator('table').first.locator('tbody tr').nth(1).locator('td')).to_have_text([labels['analyticsAndroid'],'1','2','50%','100%'])
                        await expect(stories.locator('.stat-info-row',has_text=labels['analyticsStoriesContinued'])).to_contain_text('100%')
                        await expect(stories.locator('table').last.locator('tbody tr td').nth(2)).to_have_text('50%')
                        await expect(stories.locator('table').nth(1).locator('tbody td')).to_have_text([labels['analyticsStories_liked_story'],'1'])
                        await expect(stories.locator('table').nth(2).locator('tbody td')).to_have_text([labels['analyticsStories_disliked_fast'],'1'])
                        await stories.screenshot(path=str(output/f'stories-{width}.png'))
                        held=page.locator('.analytics-panel',has=page.locator('h2',has_text=labels['analyticsStoriesHeld']))
                        rows=held.locator('tbody tr')
                        assert await rows.count()>=20  # every series that is shown, also one that nobody has met
                        await expect(rows.first.locator('td').last).to_have_text(labels['analyticsStoriesState_new'])
                        await held.screenshot(path=str(output/f'stories-interest-{width}.png'))
                        look=page.locator('.analytics-panel',has=page.locator('h2',has_text=labels['analyticsNewLook']))
                        await expect(look.locator('.stat-info-row',has_text=labels['analyticsNewLookCompared'])).to_contain_text('7')
                        await expect(look.locator('table').first.locator('tbody tr')).to_have_count(7)
                        await expect(look.locator('table').first.locator('tbody tr').first.locator('td').first).to_have_text(labels['analyticsNewLook_per_day'])
                        await expect(look.locator('table').last.locator('tbody tr td:first-child')).to_have_text([labels['analyticsNewLook_hub'],labels['analyticsNewLook_stories']])
                        await look.screenshot(path=str(output/f'new-look-{width}.png'))
                        practice=page.locator('.analytics-panel',has=page.locator('h2',has_text=labels['analyticsPracticeSections']))
                        await expect(practice.locator('tbody tr')).to_have_count(12)  # nine of Practice, Quests, Friends and Lenta
                        await expect(practice.locator('tbody tr').nth(0).locator('td')).to_have_text([labels['analyticsPracticehub'],'2','2','0','—'])
                        await expect(practice.locator('tbody tr').nth(1).locator('td')).to_have_text([labels['analyticsPracticedictionary'],'1','2','1','50%'])
                        await expect(practice.locator('tbody tr').last.locator('td').last).to_have_text('—')
                        await practice.screenshot(path=str(output/f'practice-sections-{width}.png'))
                        for key in ('analyticsReturnD14','analyticsReturnD30'):
                            await expect(page.locator('.analytics-panel tr',has_text=labels[key])).to_have_count(1)
                    if section=='funnel':
                        # Overall shows the iPhone PWA Pro attempts beside the shared funnel.
                        title=await page.evaluate(f"window.HSKAI_ADMIN_I18N.{language}.analyticsPwaPro")
                        pro=page.locator('.analytics-panel',has=page.locator('h2',has_text=title))
                        await expect(pro.locator('.stat-step-label span')).to_have_text(['2','1','1','0'])
                        native_title=await page.evaluate(f"window.HSKAI_ADMIN_I18N.{language}.analyticsAndroidPro")
                        native=page.locator('.analytics-panel',has=page.locator('h2',has_text=native_title))
                        await expect(native.locator('.stat-step-label span')).to_have_text(['2','1','1','0'])
                    await page.screenshot(path=str(output/f'v10-{section}-{language}-{width}.png'),full_page=True)
                    wide=await page.evaluate("document.documentElement.scrollWidth<=innerWidth?[]:[...document.querySelectorAll('#root *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1&&!e.closest('.table-wrap,.stats-category-tabs')).slice(0,6).map(e=>e.tagName+'.'+e.className+' '+e.textContent.slice(0,40))")
                    assert not wide,(section,width,wide)
        # Task 3.3: each platform filter renders every tab; an unavailable or
        # not-applicable metric shows a localized state, never a number or zero.
        await page.set_viewport_size({'width':390,'height':844})
        state_cells="[...document.querySelectorAll('#content [data-state] .metric-value,#content [data-state].stat-info-row strong,#content .analytics-state')].map(e=>e.textContent)"
        for language in ('uz',):
            labels=await page.evaluate(f"window.HSKAI_ADMIN_I18N.{language}")
            states={labels[key] for key in ('analyticsStateNoData','analyticsStateNotInstrumented','analyticsStateNotAudited','analyticsStateNotApplicable','analyticsStateDetailLimited')}
            # Wait for each read to settle, or
            # its late render replaces the header and closes the next platform menu.
            loading=page.locator('#content .skeleton')
            for platform in ('android','telegram','iphone_pwa'):
                await page.locator('[data-action=platform]').click()
                await page.locator(f'[data-platform={platform}]').click()
                await expect(page.locator('[data-action=platform]')).not_to_contain_text(labels['allPlatforms'])
                await expect(loading).to_have_count(0)
                for section in ('overview','course','platform','funnel','money','sources','report'):
                    await page.locator('[data-stats-tab='+section+']').click()
                    await expect(page.locator(f'[data-stats-tab={section}]')).to_have_attribute('aria-selected','true')
                    await expect(loading).to_have_count(0)
                    # A metric the platform can never show is not a card, a row or a panel:
                    # it is named once, with its reason, in the closed list under the tab.
                    omitted=page.locator('#content .analytics-omitted')
                    if section=='money':
                        # AI cost, ARPU and the ledger have no platform; revenue and payments stay.
                        await expect(page.locator('.stats-category-content>.double .analytics-panel')).to_have_count(2)
                        await expect(page.locator('.analytics-panel h2',has_text=labels['aiSpend'])).to_have_count(0)
                        await expect(omitted.locator('summary')).to_have_text(labels['analyticsOmittedForPlatform']+' · 8')
                        await expect(omitted.locator('p[data-state=not_instrumented]')).to_contain_text(labels['analyticsStateNotInstrumented']+': '+labels['statsAiCost'])
                        await expect(omitted.locator('p[data-state=not_applicable]')).to_contain_text(labels['analyticsStateNotApplicable']+': '+labels['analyticsManualProfit'])
                    elif section=='course':
                        # Course open: Android not_applicable, Telegram not_instrumented, PWA not
                        # audited: listed below, not drawn. R4: D1/D7 return is attributed on
                        # every platform. Telegram and PWA add Starter 0; PWA and Android add activation.
                        await expect(lead).to_have_count({'android':3,'telegram':4,'iphone_pwa':5}[platform])
                        reasons={'android':{'not_instrumented':1,'attribution_not_audited':1,'not_applicable':1},
                            'telegram':{'not_instrumented':1},'iphone_pwa':{'not_instrumented':1,'attribution_not_audited':1}}[platform]
                        for reason in ('not_instrumented','attribution_not_audited','not_applicable'):
                            await expect(omitted.locator(f'p[data-state={reason}]')).to_have_count(reasons.get(reason,0))
                        await expect(omitted.locator('p[data-state=not_instrumented]')).to_contain_text(labels['analyticsVoiceMinutes'])
                        # The Telegram completion shows under Telegram only; Android is a real zero.
                        lessons=page.locator('.stat-info-row',has_text=labels['analyticsCompletedUserLessons']).locator('strong')
                        await expect(lessons).to_have_text({'telegram':'1','android':'0','iphone_pwa':'0'}[platform])
                        # R1: Android lessons carry their own boundary line, in the active locale.
                        lessons_since=page.locator('.analytics-since',has_text=labels['analyticsFeaturelessons']+' · ')
                        await expect(lessons_since).to_have_count(1 if platform=='android' else 0)
                        # R2: the Telegram -> PWA row and both cohort boundaries show under the PWA only.
                        handoff=page.locator('.analytics-panel tr',has_text=labels['analyticsHandoffActivation'])
                        await expect(handoff).to_have_count(1 if platform=='iphone_pwa' else 0)
                        await expect(page.locator('.analytics-since',has_text=labels['analyticsPlatformReturnNote']+' · ')).to_have_count(1)
                        for key in ('analyticsActivation','analyticsHandoffActivation'):
                            shown=platform=='iphone_pwa' or (platform=='android' and key=='analyticsActivation')
                            await expect(page.locator('.analytics-since',has_text=labels[key]+' · ')).to_have_count(1 if shown else 0)
                        if platform in ('android','iphone_pwa'):
                            activation=page.locator('.analytics-panel tr',has_text=labels['analyticsActivation'])
                            await expect(activation.locator('td')).to_have_text([labels['analyticsActivation'],'1','1'])
                        if platform=='iphone_pwa':
                            await expect(handoff.locator('td')).to_have_text([labels['analyticsHandoffActivation'],'1','1'])
                    elif section=='funnel':
                        # Registration conversion has no platform cohort: no card grid at all.
                        await expect(lead).to_have_count(0)
                        await expect(omitted.locator('summary')).to_have_text(labels['analyticsOmittedForPlatform']+' · 3')
                        # Task 4.2: the PWA Pro attempts panel shows under iPhone PWA only.
                        pro=page.locator('.analytics-panel',has=page.locator('h2',has_text=labels['analyticsPwaPro']))
                        await expect(pro).to_have_count(1 if platform=='iphone_pwa' else 0)
                        if platform=='iphone_pwa':
                            await expect(pro.locator('.stat-step-label span')).to_have_text(['2','1','1','0'])
                        native=page.locator('.analytics-panel',has=page.locator('h2',has_text=labels['analyticsAndroidPro']))
                        await expect(native).to_have_count(1 if platform=='android' else 0)
                        if platform=='android':
                            await expect(native.locator('.stat-step-label span')).to_have_text(['2','1','1','0'])
                    elif section=='sources':
                        # R3: entries and payments of this platform; public-site traffic is Overall-only.
                        panels=page.locator('.stats-category-content .analytics-panel')
                        await expect(panels).to_have_count(2)
                        await expect(panels.nth(1)).to_contain_text(labels['analyticsPlatformAttributionNote'])
                        await expect(page.locator('.stat-info-row',has_text='· '+labels['statsVisits'])).to_have_count(0)
                        if platform=='android':
                            await expect(panels.nth(0).locator('tbody tr td')).to_have_text([labels['analyticsSourceandroid_subscription'],'1','1'])
                            await expect(panels.nth(1).locator('tbody tr td')).to_have_text([labels['empty']])
                            await expect(page.locator('.analytics-since')).to_have_count(2)
                        else:
                            # No route-set entry yet: no data, never an empty table.
                            await expect(page.locator('.analytics-state[data-state=no_data]')).to_have_count(2)
                            await expect(page.locator('.analytics-since')).to_have_count(0)
                    elif section in ('overview','platform'):
                        await expect(page.locator('.analytics-platform-grid .analytics-panel')).to_have_count(1)
                        title={'android':'analyticsAndroid','telegram':'analyticsTelegram','iphone_pwa':'analyticsIphonePwa'}[platform]
                        await expect(page.locator('.analytics-platform-grid h2')).to_have_text(labels[title])
                        await expect(page.locator('.analytics-panel h2',has_text=labels['analyticsVersions'])).to_have_count(1 if platform=='android' else 0)
                    else:
                        await expect(page.locator('#content .stats-category-content')).to_be_visible()
                    cells=await page.evaluate(state_cells)
                    assert set(cells)<=states or section in ('overview','platform','sources','report'), (platform,section,cells)
                    drawn=await page.evaluate("[...document.querySelectorAll('#content [data-state]')].filter(e=>!e.closest('.analytics-omitted')).map(e=>e.dataset.state)")
                    assert set(drawn)<={'no_data','detail_limited'}, (platform,section,drawn)
                    if section in ('overview','platform','sources','report'):await expect(omitted).to_have_count(0)
                    if section=='report':
                        # One global Report under every filter, the iPhone PWA included.
                        await expect(page.locator('.analytics-panel h2',has_text=labels['analyticsDataQuality'])).to_have_count(1)
                        await expect(page.locator('.analytics-panel h2',has_text=labels['analyticsFreshness'])).to_have_count(1)
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth'), (language,platform,section)
                    if language=='tj':await page.screenshot(path=str(output/f'v10-{section}-{platform}-tj-390.png'),full_page=True)
        await page.locator('[data-action=platform]').click()
        await page.locator('[data-platform=overall]').click()
        await page.set_viewport_size({'width':390,'height':844})

        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        await page.locator('[data-route=payments]').last.click()
        await expect(page.locator('.payment-cards .payment-card')).to_have_count(1)
        await expect(page.locator('.payment-table-wrap')).to_be_hidden()
        await expect(page.locator('[data-review]:visible')).to_have_count(1)
        await verify_receipt_presentation(page)
        for width in (1440,390):
            await page.set_viewport_size({'width':width,'height':1000 if width==1440 else 844})
            await page.locator('[data-review]:visible').click()
            await expect(page.locator('[data-action=approve]')).to_be_enabled()
            # Penpot «Чекни текшириш»: the reason is one visible field, required only to reject.
            await expect(page.locator('#rejectReason')).to_be_visible()
            assert any(p.endswith('/payments/inspect-review') for p,_,_ in calls)
            assert not any(p.endswith('/payments/prepare-review') for p,_,_ in calls), 'Opening a receipt must not pre-authorize approval'
            await page.locator('[data-action=reject]').click()
            await expect(page.locator('#rejectReason')).to_be_focused()
            await expect(page.locator('#rejectReason')).to_have_attribute('aria-invalid','true')
            await expect(page.get_by_role('dialog')).to_have_count(1)
            assert not any(path.endswith('step-up/options') for path,_,_ in calls)
            if width==1440:
                await page.screenshot(path=str(output/'desktop-payment-reason.png'),full_page=True)
                await page.locator('.drawer-close').click()
        fail_prepare=True
        await page.locator('[data-action=approve]').click()
        await expect(page.locator('[data-action=execute]')).to_have_count(0)
        await expect(page.locator('[data-action=approve]')).to_be_enabled()
        await page.locator('.drawer-close').click()
        fail_prepare=False
        await page.locator('[data-review]:visible').click()
        await expect(page.locator('[data-action=approve]')).to_be_enabled()
        await page.screenshot(path=str(output/'mobile-payment-receipt.png'),full_page=True)
        await page.locator('[data-action=approve]').click()
        await wait_step_up(page)
        await expect(page.locator('.amount-value')).to_have_text('100,00 TJS')
        await page.screenshot(path=str(output/'mobile-payment-confirmation.png'),full_page=True)
        assert len([path for path,_,_ in calls if path.endswith('step-up/options')])==1
        await finish_step_up(page)
        try:await expect(page.locator('[data-review]:visible')).to_have_count(0,timeout=20000)
        except AssertionError:
            print(await page.locator('#dialogs').inner_text(),[p for p,_,_ in calls],flush=True)
            await page.screenshot(path=str(output/'failure.png'),full_page=True)
            raise
        async with fixture.sessions() as db:
            assert (await db.get(Payment,fixture.payment_id)).payment_status=='approved'
            assert await db.scalar(select(func.count()).select_from(AdminPwaPaymentReview))==1
            assert (await db.get(User,1)).end_date is not None
        writes=[body for path,_,body in calls if path.endswith('/payments/review')]
        operations=[body for path,_,body in calls if path.endswith('step-up/options')]
        assert len(writes)==len(operations)==1
        assert {k:v for k,v in writes[0].items() if k!='step_up_id'}==operations[0]['payload']
        assert writes[0]['reason'] is None
        await expect(page.locator('#drawerContent .state-panel h2')).to_contain_text('Тасдиқланган')
        await expect(page.locator('#drawerContent .state-panel p').last).to_have_text('Хабар юбориш ҳолати: Кутилаётган')
        if await page.locator('.save-success-drawer').count():
            await expect(page.locator('#overlay')).to_have_count(0,timeout=6500)
        elif await page.locator('#overlay').count():
            await page.locator('.drawer-close').click()
        # Rejected payment uses a new ceremony and the exact visible reason.
        async with fixture.sessions() as db:
            payment=Payment(user_id=2,amount=10,currency='USD',plan_type='10_days',payment_method='visa',payment_status='pending',screenshot_file_id='synthetic-receipt')
            db.add(payment);await db.flush();second_id=payment.id;await db.commit()
        await page.locator('[data-route=payments]').last.click()
        await expect(page.locator('[data-review]:visible')).to_have_count(1)
        await page.locator('[data-review]:visible').click()
        await expect(page.locator('[data-action=reject]')).to_be_enabled()
        await expect(page.locator('#rejectReason')).to_have_value('')
        await page.locator('[data-action=reject]').click()
        await expect(page.locator('#rejectReason')).to_be_focused()
        await page.locator('#rejectReason').fill('Synthetic QA duplicate')
        await page.locator('[data-action=reject]').click()
        await wait_step_up(page)
        await expect(page.locator('#rejectReason')).to_have_value('Synthetic QA duplicate')
        # A lost HTTP response AFTER a real commit must not resend the write.
        drop_review=True
        await finish_step_up(page)
        await expect(page.locator('[data-review]:visible')).to_have_count(0,timeout=20000)
        assert len([p for p,_,_ in calls if p.endswith('/payments/review')])==2
        actual_decisions=[b['decision'] for p,_,b in calls if p.endswith('/payments/review')]
        assert actual_decisions==['approve','reject'], actual_decisions
        async with fixture.sessions() as db:
            assert (await db.get(Payment,second_id)).payment_status=='rejected'
            assert await db.scalar(select(func.count()).select_from(AdminPwaPaymentReview))==2
        await page.locator('.drawer-close').click()
        async with fixture.sessions() as db:
            db.add(Payment(user_id=2,amount=10,currency='USD',plan_type='10_days',payment_method='visa',payment_status='pending',screenshot_file_id='synthetic-receipt'))
            await db.commit()
        await page.locator('[data-route=payments]').last.click()
        await expect(page.locator('[data-review]:visible')).to_have_count(1)
        await page.locator('[data-review]:visible').click()
        await expect(page.locator('[data-action=approve]')).to_be_enabled()
        await page.evaluate('window.holdStepUp=false')
        # Delay an OLD rejected native promise across a NEW prompt. Closing
        # the new drawer must still abort its own controller (not lose it to
        # the old promise's finally). Native signatures are never fabricated.
        await page.evaluate("""()=>{
            window.qaNativeGet=navigator.credentials.get.bind(navigator.credentials);
            window.qaAbortCount=0;window.qaNativeCalls=0;window.qaDelayFirst=true;window.qaRelease=null;
            navigator.credentials.get=async options=>{
                window.qaNativeCalls++;const delayed=window.qaDelayFirst;window.qaDelayFirst=false;
                options.signal.addEventListener('abort',()=>window.qaAbortCount++);
                try{return await window.qaNativeGet(options);}
                catch(error){if(delayed)await new Promise(resolve=>window.qaRelease=resolve);throw error;}
            };
        }""")
        await cdp.send('WebAuthn.setAutomaticPresenceSimulation',{'authenticatorId':auth_id,'enabled':False})
        async with page.expect_response('**/auth/step-up/options'):
            await page.locator('[data-action=approve]').click()
        await wait_js(page,'() => window.qaNativeCalls===1')
        await page.locator('.drawer-close').click()
        await expect(page.locator('[data-review]:visible')).to_have_count(1)
        await wait_js(page,'() => !!window.qaRelease')
        await page.locator('[data-review]:visible').click()
        await expect(page.locator('[data-action=approve]')).to_be_enabled()
        async with page.expect_response('**/auth/step-up/options'):
            await page.locator('[data-action=approve]').click()
        await wait_js(page,'() => window.qaNativeCalls===2')
        await page.evaluate('window.qaRelease()')
        await page.locator('.drawer-close').click()
        await wait_js(page,'() => window.qaAbortCount===2')
        await page.evaluate('()=>{navigator.credentials.get=window.qaNativeGet;window.holdStepUp=true;}')
        assert len([p for p,_,_ in calls if p.endswith('/payments/review')])==2
        await cdp.send('WebAuthn.setAutomaticPresenceSimulation',{'authenticatorId':auth_id,'enabled':True})
        await page.locator('[data-action=feedback]').click()
        # The existing review from Inbox returns to its originating list.
        pending=page.locator('.inbox-minimal-row[data-inbox-open^="payment:"]').first
        await expect(pending).to_be_visible()
        await pending.click()
        await expect(page.locator('[data-action=approve]')).to_be_enabled()
        await page.locator('.drawer-close').click()
        await expect(pending).to_be_visible()
        await expect(page.locator('.inbox-minimal-row')).not_to_have_count(0)
        assert not await page.locator('#inboxPriority,[data-inbox-op]').count()
        assert not await page.locator('.inbox-drawer .drawer-foot:visible').count()
        # The list is title-only: no manual resolve/assign/priority decisions.
        assert not await page.locator('[data-inbox-op]').count()
        await page.screenshot(path=str(output/'mobile-inbox-minimal.png'),full_page=True)
        # Receipts intentionally open payment review, not generic inbox details.
        unread=page.locator('.inbox-minimal-row.is-unread[data-inbox-open^="bot:"]').first
        assert await unread.count(), 'A fresh unread alert is expected'
        async with fixture.sessions() as db:
            previous_audit=await db.scalar(select(func.count()).select_from(AdminPwaInboxTriageAudit))
        await unread.click()
        await expect(page.locator('.inbox-details')).to_be_visible()
        async with fixture.sessions() as db:
            after_audit=await db.scalar(select(func.count()).select_from(AdminPwaInboxTriageAudit))
        assert after_audit == previous_audit + 1
        assert any(path.endswith('/inbox/triage') and body.get('operation')=='mark_read'
                   for path,_,body in calls if isinstance(body,dict))
        await expect(page.locator('.inbox-back')).to_have_count(0)
        await page.locator('.drawer-close').click()
        await page.locator('[data-action=feedback]').click()
        await expect(page.locator('.inbox-minimal-row')).not_to_have_count(0)
        await page.keyboard.press('Escape')
        # Every fresh app launch revokes even a still-valid cookie and requires
        # a new UV assertion. The private inbox opens only after that proof.
        prior_verifications=len([path for path,_,_ in calls if path.endswith('login/verify')])
        prior_logouts=len([path for path,_,_ in calls if path.endswith('/auth/logout')])
        await page.goto(ORIGIN+'/admin/?inbox=1')
        await authenticate_fresh_launch(page)
        await expect(page.locator('.inbox-shell')).to_be_visible(timeout=20000)
        assert len([path for path,_,_ in calls if path.endswith('login/verify')]) == prior_verifications+1
        assert len([path for path,_,_ in calls if path.endswith('/auth/logout')]) == prior_logouts+1
        assert page.url==ORIGIN+'/admin/'
        await page.keyboard.press('Escape')
        # Actual consent/code/token services seed one synthetic connection;
        # the V10 drawer calls real session-bound management and audit services.
        cookie=next(row['value'] for row in await context.cookies() if row['name']=='__Host-hskai_admin')
        async with fixture.sessions() as db:
            pending=await begin_mcp_authorization(db,session_cookie=cookie,
                client_id=settings.ADMIN_PWA_MCP_CLIENT_ID,
                redirect_uri=settings.ADMIN_PWA_MCP_REDIRECT_URI,
                resource=ORIGIN+'/mcp',scope='admin:analytics:read',state='state-'+'s'*44,
                code_challenge=pkce_s256('v'*64),code_challenge_method='S256',settings_obj=settings)
        assert pending
        async with fixture.sessions() as db:
            code=await decide_mcp_consent(db,request_id=pending.request_id,session_cookie=cookie,
                approved=True,csrf_proof=pending.csrf_proof,settings_obj=settings)
        async with fixture.sessions() as db:
            token=await exchange_mcp_code(db,code=code.code,code_verifier='v'*64,
                client_id=settings.ADMIN_PWA_MCP_CLIENT_ID,redirect_uri=settings.ADMIN_PWA_MCP_REDIRECT_URI,
                resource=ORIGIN+'/mcp',settings_obj=settings)
        async def open_connections(width):
            if width<760:
                await page.locator('[data-action=more]').click()
                await page.locator('#dialogs [data-action=mcpConnections]').click()
            else:
                await page.locator('.sidebar [data-action=mcpConnections]').click()
            await expect(page.locator('[data-mcp-revoke]')).to_be_visible()
        for width in (1440,390):
            await page.set_viewport_size({'width':width,'height':900})
            for locale in ('uz',):
                await open_connections(width)
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await expect(page.locator('.mcp-client-name')).to_contain_text('synthetic-browser-client')
                await page.screenshot(path=str(output/f'mcp-history-{width}-{locale}.png'),full_page=True)
                await page.keyboard.press('Escape')
        await open_connections(390)
        async with fixture.sessions() as db:
            assert await verify_readonly_mcp_bearer(db,authorization='Bearer '+token.token,settings_obj=settings)
        await page.locator('[data-mcp-revoke]').click()
        await expect(page.locator('[data-action=mcpRevokeConfirm]')).to_have_count(0)
        await expect(page.locator('[data-mcp-revoke]')).to_have_count(0)
        await expect(page.locator('.mcp-history')).to_contain_text('Рухсат бекор қилинган')
        async with fixture.sessions() as db:
            assert await verify_readonly_mcp_bearer(db,authorization='Bearer '+token.token,settings_obj=settings) is None
        await page.keyboard.press('Escape')
        await page.set_viewport_size({'width':390,'height':844})
        # Offline clears private DOM and return requires current session.
        await context.set_offline(True)
        await expect(page.locator('.sidebar')).to_have_count(0)
        await expect(page.locator('.auth-panel')).to_be_visible()
        await context.set_offline(False)
        await authenticate_fresh_launch(page)
        # Fresh login publishes the shell before its independent protected reads
        # finish. Settle them before this test revokes the new session: otherwise
        # a correct 401 from an outstanding read can remove the Users button
        # before the intended navigation is dispatched (Linux CI timing).
        await page.wait_for_load_state('networkidle')
        await expect(page.locator('.sidebar')).to_have_count(1)
        async with fixture.sessions() as db:
            await db.execute(update(AdminPwaSession).values(revoked_at=__import__('datetime').datetime.now(__import__('datetime').timezone.utc)));await db.commit()
        # The background unread/read refresh may already detect the revoked
        # session and replace the whole authenticated shell with login.
        # Otherwise click the *live* mobile Users nav to trigger an authorized
        # server request. A missing tab after revocation is not an error if the
        # app has already signed out; the security assertion remains mandatory.
        await page.evaluate("""() => {
            document.querySelector('.mobile-tabs [data-route="users"]')?.click();
        }""")
        await expect(page.locator('[data-action=signin]')).to_be_visible(timeout=15000)
        assert 'QA account' not in await page.locator('body').inner_text()
        assert await page.evaluate('Object.keys(localStorage)')==[]
        assert not await page.evaluate('window.cspFailures')
        assert not errors,errors
        # Synthetic approved OIDC/Bot proof is seeded by existing services;
        # Google and Telegram NETWORK/provider checks remain staging QA.
        async with fixture.sessions() as db:
            pending=await start_pwa_approval(db,verified_google_subject_hash='a'*64,
                verified_google_audience=settings.GOOGLE_DESKTOP_CLIENT_ID)
        async with fixture.sessions() as db:
            assert await approve_pwa_approval(db,request_id=pending.request_id,
                verified_bot_telegram_id=9001,settings_obj=settings)
        onboarding=await browser.new_context(viewport={'width':390,'height':844},service_workers='block')
        await onboarding.route('**/*',serve)
        await onboarding.add_cookies([{'name':name,'value':value,'url':ORIGIN,'httpOnly':True,'secure':True,'sameSite':'Lax'}
            for name,value in [('__Host-hskai_admin_request',pending.request_id),('__Host-hskai_admin_approval',pending.browser_proof)]])
        enrolled=await onboarding.new_page()
        enrolled.on('pageerror',lambda error:errors.append(str(error)))
        enroll_cdp=await onboarding.new_cdp_session(enrolled)
        await enroll_cdp.send('WebAuthn.enable')
        await enroll_cdp.send('WebAuthn.addVirtualAuthenticator',{'options':{
            'protocol':'ctap2','transport':'internal','hasResidentKey':True,
            'hasUserVerification':True,'isUserVerified':True,'automaticPresenceSimulation':True}})
        await enrolled.goto(ORIGIN+'/admin/')
        await expect(enrolled.locator('[data-action=enroll]')).to_be_visible()
        await enrolled.locator('[data-action=enroll]').click()
        await expect(enrolled.locator('[data-action=signin]')).to_be_visible(timeout=20000)
        async with fixture.sessions() as db:
            assert await db.scalar(select(func.count()).select_from(AdminPwaCredential))==2
        # A visible authenticated shell precedes the end of boot's last read.
        # Hold that response so the More click cannot be lost to busy=true.
        hold_boot_unread=True
        await enrolled.locator('[data-action=signin]').click()
        try:
            await asyncio.wait_for(unread_paused.wait(),20)
            await expect(enrolled.locator('.mobile-tabs')).to_be_visible(timeout=20000)
            await expect(enrolled.locator('[data-action=more]')).to_be_disabled()
        finally:
            release_unread.set()
        await expect(enrolled.locator('[data-action=more]')).to_be_enabled(timeout=20000)
        await enrolled.locator('[data-action=more]').click()
        await enrolled.locator('#dialogs [data-action=logout]').click()
        await expect(enrolled.locator('[data-action=signin]')).to_be_visible()
        assert not errors,errors
        await browser.close()
    await fixture.engine.dispose()
    print('Browser: real virtual WebAuthn registration/login + approval/rejection/cancellation, lost-response no-retry, receipt gating, Uzbek Cyrillic, mobile/desktop, XSS, offline/revocation passed')


async def worker_checks(output):
    """Real loopback HTTP (secure-context localhost) SW; no auth bypass in app."""
    public=FastAPI()
    settings=SimpleNamespace(ADMIN_PWA_ENABLED=True,ADMIN_PWA_PUBLIC_ORIGIN=ORIGIN)
    public.include_router(create_admin_pwa_bootstrap_router(settings_obj=settings,session_factory=None))
    @public.api_route('/api/admin/v1/cache-probe',methods=['GET','POST'])
    async def probe():
        return JSONResponse({'synthetic_private':'must-never-cache'},headers={'Cache-Control':'no-store'})
    @public.get('/admin.html')
    async def legacy():return JSONResponse({'synthetic_legacy':True})
    revision=0
    async def local_fixture(scope,receive,send):
        # Test-only bridge: canonical gate still runs. This app is NEVER
        # imported by production; localhost is used only for public SW QA.
        scope={**scope,'scheme':'https','server':('hskai.app',443),
               'headers':[(k,v) for k,v in scope.get('headers',[]) if k!=b'host']+[(b'host',b'hskai.app')]}
        async def respond(message):
            if scope['path']=='/admin/sw.js' and revision:
                if message['type']=='http.response.start':
                    message={**message,'headers':[(k,v) for k,v in message['headers'] if k!=b'content-length']}
                if message['type']=='http.response.body':
                    message={**message,'body':message.get('body',b'').replace(b"const VERSION = '",b"const VERSION = 'qa-update-")}
            await send(message)
        await public(scope,receive,respond)
    sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(local_fixture,log_level='error',lifespan='off'))
    task=asyncio.create_task(server.serve(sockets=[sock]))
    try:
        async with asyncio.timeout(10):
            while not server.started:await asyncio.sleep(.01)
        async with async_playwright() as pw:
            browser=await pw.chromium.launch()
            context=await browser.new_context(viewport={'width':390,'height':844})
            page=await context.new_page()
            await page.goto(f'http://127.0.0.1:{port}/admin/')
            await page.evaluate('navigator.serviceWorker.ready')
            await page.reload()
            await wait_js(page,'() => !!navigator.serviceWorker.controller')
            assert (await page.evaluate('navigator.serviceWorker.getRegistration().then(r=>new URL(r.scope).pathname)'))=='/admin/'
            await page.evaluate("""async()=>{
                await fetch('/api/admin/v1/cache-probe');
                await fetch('/api/admin/v1/cache-probe',{method:'POST',body:'synthetic'});
                await fetch('/admin.html');
                await fetch('/admin/?sensitive=synthetic');
            }""")
            cached=await page.evaluate("""async()=>{const rows=[];for(const name of await caches.keys())for(const req of await (await caches.open(name)).keys())rows.push(new URL(req.url).pathname+new URL(req.url).search);return rows;}""")
            assert set(cached)=={'/admin/','/admin/assets/styles.css','/admin/assets/catalog.js',
                '/admin/assets/app.js','/admin/assets/shop.js','/admin/assets/icon.png','/admin/assets/icon-large.png'},cached
            cdp=await context.new_cdp_session(page)
            install=await cdp.send('Page.getInstallabilityErrors')
            assert not install['installabilityErrors'],install
            # Public shell works offline; no private response is available.
            await context.set_offline(True)
            await page.reload()
            await expect(page.locator('.auth-panel')).to_be_visible()
            # Reapply page emulation after the service-worker-controlled reload:
            # this Chromium build resets the new document's navigator state.
            await cdp.send('Network.emulateNetworkConditions',{
                'offline':True,'latency':0,'downloadThroughput':-1,'uploadThroughput':-1})
            await wait_js(page,'() => navigator.onLine === false')
            assert await page.evaluate("fetch('/api/admin/v1/cache-probe').then(()=>false,()=>true)")
            await page.screenshot(path=str(output/'mobile-offline.png'),full_page=True)
            await context.set_offline(False)
            await wait_js(page,'() => navigator.onLine')
            revision=1
            await page.evaluate('navigator.serviceWorker.getRegistration().then(r=>r.update())')
            await expect(page.locator('[data-action=update]')).to_be_visible(timeout=10000)
            async with page.expect_navigation():
                await page.locator('[data-action=update]').click()
            names=await page.evaluate('caches.keys()')
            assert len(names)==1 and names[0].startswith('hsk-admin-public-qa-update-'),names
            # Connecting the Shop changes no file, only the CSP header cached with
            # the shell: the installed PWA must be offered that new shell too.
            cached_csp="caches.match('/admin/').then(r=>r.headers.get('content-security-policy'))"
            assert "connect-src 'self';" in await page.evaluate(cached_csp)
            settings.ADMIN_PWA_SHOP_BRIDGE_ENABLED=True
            settings.ADMIN_PWA_SHOP_API_ORIGIN='https://shop.example.test'
            settings.ADMIN_PWA_SHOP_BRIDGE_PRIVATE_KEY=base64.urlsafe_b64encode(bytes(range(32))).decode()
            await page.evaluate('navigator.serviceWorker.getRegistration().then(r=>r.update())')
            await expect(page.locator('[data-action=update]')).to_be_visible(timeout=10000)
            async with page.expect_navigation():
                await page.locator('[data-action=update]').click()
            assert "connect-src 'self' https://shop.example.test;" in await page.evaluate(cached_csp)
            await browser.close()
        print('Service worker: installable manifest, narrow scope, public-only cache, offline shell, explicit update passed')
    finally:
        server.should_exit=True
        await task
        sock.close()


async def attachment_browser_checks(output):
    """Actual image routes + Telegram image decoder + V10 lifecycle, offline QA."""
    fixture=Fixture()
    fixture.engine=create_async_engine('sqlite+aiosqlite:///:memory:',poolclass=StaticPool)
    async with fixture.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    fixture.sessions=async_sessionmaker(fixture.engine,expire_on_commit=False)
    await fixture.seed_payment()
    image=Image.new('RGB',(320,420),'#e9f1f3')
    ImageDraw.Draw(image).text((35,190),'SYNTHETIC QA IMAGE',fill='#1d2c36')
    raw=io.BytesIO();image.save(raw,format='JPEG')
    remote_images={}
    for reference,format,kind in (('private-file-never-returned','WEBP','image/webp'),
                                  ('private-release-image','PNG','image/png')):
        data=io.BytesIO();image.save(data,format=format)
        remote_images[reference]=(data.getvalue(),kind)
    async def get_file(reference):
        assert reference in remote_images
        return SimpleNamespace(file_path=reference,file_size=len(remote_images[reference][0]))
    async def download_file(path,*,destination,timeout):
        destination.write(remote_images[path][0])
    telegram=SimpleNamespace(get_file=AsyncMock(side_effect=get_file),download_file=download_file)
    now=datetime.now(timezone.utc)
    async with fixture.sessions() as db:
        (await db.get(User,1)).telegram_id=1001
        db.add(ReleaseFeedbackCampaign(id=777,title='Synthetic screenshot campaign',send_at=now))
        await db.flush()
        report=AdminPwaNativeReport(user_id=1,deduplication_key='c'*64,
            description='Synthetic Android screenshot report',app_version='qa',screen='course',
            attachment_bytes=raw.getvalue(),notification_state='sent',created_at=now,
            last_attempt_at=now,expires_at=now+timedelta(days=1))
        db.add(report)
        bot_report=BotFeedback(user_id=1,telegram_id=1001,status='completed',disliked_text='Synthetic Bot media',
            disliked_attachment_file_id='private-file-never-returned',disliked_attachment_type='photo')
        release_report=ReleaseFeedbackResponse(campaign_id=777,user_telegram_id=1001,rating=4,
            comment_text='Synthetic release image',attachment_file_id='private-release-image',attachment_type='document')
        db.add_all([bot_report,release_report,BotFeedback(user_id=2,telegram_id=2002,status='completed',
            disliked_text='Unsupported media',disliked_attachment_file_id='never-download-audio',disliked_attachment_type='voice')])
        await db.commit();report_id=report.id;bot_report_id=bot_report.id;release_report_id=release_report.id
    app=FastAPI()
    for factory in (create_admin_pwa_bootstrap_router,create_admin_pwa_read_router,
                    create_admin_pwa_passkey_login_router,create_admin_pwa_inbox_triage_router):
        app.include_router(factory(settings_obj=fixture.settings,session_factory=fixture.sessions))
    app.include_router(create_admin_pwa_inbox_attachment_router(settings_obj=fixture.settings,
        session_factory=fixture.sessions,loader=lambda reference:download_receipt_image(telegram,reference)))
    attachment_path=f'/api/admin/v1/inbox/android/{report_id}/attachment'
    calls=[];mode=None;started=asyncio.Event();release=asyncio.Event();finished=asyncio.Event()
    async def serve(route):
        request=route.request
        assert request.url.startswith(ORIGIN+'/'), 'Unexpected external request'
        path=request.url.removeprefix(ORIGIN)
        if path=='/admin/sw.js':
            await route.abort();return
        if path==attachment_path:
            calls.append(await request.all_headers())
            if mode=='unavailable':
                await route.fulfill(status=503,json={'ok':False});return
            if mode=='wrong_type':
                await route.fulfill(status=200,json={'ok':True});return
        async with AsyncClient(transport=ASGITransport(app=app),base_url=ORIGIN) as client:
            response=await client.request(request.method,path,headers=await request.all_headers(),
                                          content=request.post_data_buffer)
        delayed=path==attachment_path and mode=='delayed'
        if delayed:
            started.set();await release.wait()
        headers=dict(response.headers);headers.pop('content-length',None)
        # Preserve the separate assertion-cookie deletion and new session
        # cookie. A comma-folded Set-Cookie hides the WebAuthn session from
        # Chromium and makes the subsequent authenticated /me return 401.
        cookies=response.headers.get_list('set-cookie')
        if cookies:headers['set-cookie']='\n'.join(cookies)
        await route.fulfill(status=response.status_code,headers=headers,body=response.content)
        if delayed:finished.set()
    try:
        async with async_playwright() as pw:
            browser=await pw.chromium.launch()
            context=await browser.new_context(viewport={'width':1440,'height':1000},service_workers='block')
            await context.route('**/*',serve)
            await context.add_init_script("""window.qaURLs=[];window.qaRevoked=[];
                const create=URL.createObjectURL.bind(URL),revoke=URL.revokeObjectURL.bind(URL);
                URL.createObjectURL=blob=>{const url=create(blob);qaURLs.push(url);return url;};
                URL.revokeObjectURL=url=>{qaRevoked.push(url);return revoke(url);};
                window.cspFailures=[];document.addEventListener('securitypolicyviolation',e=>cspFailures.push(e.violatedDirective));""")
            page=await context.new_page();errors=[]
            await setup_fresh_login(context,page,fixture)
            native_button=page.locator('[data-inbox-attachment][data-attachment-source=android]')
            page.on('pageerror',lambda error:errors.append(str(error)))
            await page.goto(ORIGIN+'/admin/');await authenticate_fresh_launch(page)
            assert not calls, 'Private images must not preload'
            telegram.get_file.assert_not_awaited()
            async def open_inbox():
                # The duplicate in-drawer back control was removed.
                # Close the detail and reopen the Inbox with the toolbar bell.
                if not await page.locator('.inbox-minimal-row').count():
                    if await page.locator('#overlay').count():
                        await page.locator('.drawer-close').click()
                    await page.locator('[data-action=feedback]').click()
                await expect(page.locator('.inbox-minimal-row')).not_to_have_count(0)
                assert not await page.locator('[data-inbox-attachment]').count(), 'No media may preload in the list'
            async def view_source(source):
                await open_inbox()
                # The newest bot record can be a voice-only report. Open the
                # fixture with an actual image, never assume the first source
                # row is eligible for image preview.
                source_id={'bot':bot_report_id,'release':release_report_id,'android':report_id}[source]
                await page.locator(f'[data-inbox-open="{source}:{source_id}"]').click()
                await expect(page.locator(f'[data-inbox-attachment][data-attachment-source={source}]')).to_have_count(1)
            async def loaded():
                await wait_js(page,"() => {const i=document.querySelector('.inbox-attachment-image');return i?.complete&&i.naturalWidth===320;}")
            for locale in ('uz',):
                await page.set_viewport_size({'width':1440,'height':1000})
                assert await page.locator('.inbox-attachment-image').count()==0
                for source in ('bot','release','android'):
                    await view_source(source)
                    await page.locator(f'[data-inbox-attachment][data-attachment-source={source}]').click()
                    await loaded()
                    await expect(page.locator('.inbox-attachment-image')).to_have_count(1)
                    if locale=='uz' and source in ('bot','release'):
                        await page.screenshot(path=str(output/f'desktop-feedback-{source}.png'),full_page=True)
                        await page.set_viewport_size({'width':390,'height':844})
                        await page.locator('.inbox-attachment-image').scroll_into_view_if_needed()
                        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                        await page.screenshot(path=str(output/f'mobile-feedback-{source}.png'),full_page=True)
                        await page.set_viewport_size({'width':1440,'height':1000})
                # ASGI route interception omits Chromium's network-generated
                # Fetch Metadata. Explicit cross-site rejection is API-tested.
                assert calls[-1].get('accept')=='image/jpeg'
                await page.screenshot(path=str(output/f'desktop-inbox-image-{locale}.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844})
                assert await native_button.evaluate('(e)=>e.getBoundingClientRect().height>=44')
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.locator('.inbox-attachment-image').scroll_into_view_if_needed()
                await page.screenshot(path=str(output/f'mobile-inbox-image-{locale}.png'),full_page=True)
                document=await page.content()
                assert all(value not in document for value in ('private-file-never-returned','private-release-image','never-download-audio'))
                await native_button.click()
                await expect(page.locator('.inbox-attachment-image')).to_have_count(0)
                assert await page.evaluate('qaURLs.length===qaRevoked.length')
                await page.keyboard.press('Escape')
            assert [call.args[0] for call in telegram.get_file.await_args_list]==[
                'private-file-never-returned','private-release-image']
            # Server retention is rechecked after the list was loaded.
            await view_source('android')
            async with fixture.sessions() as db:
                await db.execute(update(AdminPwaNativeReport).values(expires_at=now-timedelta(seconds=1)))
                await db.commit()
            await native_button.click()
            await expect(page.locator('.inbox-attachment [role=status]')).to_have_text('Бу маълумот ҳали мавжуд эмас')
            assert await page.locator('.inbox-attachment-image').count()==0
            async with fixture.sessions() as db:
                await db.execute(update(AdminPwaNativeReport).values(expires_at=now+timedelta(days=1)))
                await db.commit()
            # Network/media failures never render private fallback content.
            for failure in ('unavailable','wrong_type'):
                await native_button.click();mode=failure
                await native_button.click()
                await expect(page.locator('.inbox-attachment [role=status]')).to_have_text('Бу маълумот ҳали мавжуд эмас')
                assert await page.locator('.inbox-attachment-image').count()==0
            await native_button.click();mode='delayed'
            await native_button.click();await asyncio.wait_for(started.wait(),10)
            await page.keyboard.press('Escape');mode=None
            await view_source('bot');await page.locator('[data-inbox-attachment][data-attachment-source=bot]').click();await loaded()
            current_url=await page.locator('.inbox-attachment-image').get_attribute('src')
            release.set();await asyncio.wait_for(finished.wait(),10)
            assert await page.locator('.inbox-attachment-image').get_attribute('src')==current_url
            # Offline/pagehide clear object URLs, as well as the current drawer.
            for event in ('offline','pagehide'):
                await page.evaluate('(event)=>window.dispatchEvent(new Event(event))',event)
                assert await page.locator('.inbox-attachment-image').count()==0
                assert await page.evaluate('qaURLs.length===qaRevoked.length')
                await page.reload();await authenticate_fresh_launch(page)
                await view_source('android')
                await native_button.click();await loaded()
            await page.keyboard.press('Escape');await view_source('android')
            async with fixture.sessions() as db:
                await db.execute(update(AdminPwaSession).values(revoked_at=now))
                await db.commit()
            await native_button.click()
            await expect(page.locator('.auth-panel')).to_be_visible()
            assert await page.locator('.inbox-attachment-image').count()==0
            assert await page.evaluate('qaURLs.length===qaRevoked.length')
            assert await page.evaluate('Object.keys(localStorage)')==[]
            assert not errors,errors
            assert not await page.evaluate('cspFailures')
            await browser.close()
        print('Private Inbox images: Android JPEG + Bot WebP + Release PNG through actual decoder, Uzbek Cyrillic 1440/390, failure/cancel/offline/pagehide cleanup passed')
    finally:
        release.set()
        await fixture.engine.dispose()


async def export_browser_checks(output):
    """Actual aggregate file downloads, bounded errors and stale-response cleanup."""
    fixture=Fixture()
    fixture.engine=create_async_engine('sqlite+aiosqlite:///:memory:',poolclass=StaticPool)
    async with fixture.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    fixture.sessions=async_sessionmaker(fixture.engine,expire_on_commit=False)
    await fixture.seed_payment()
    async with fixture.sessions() as db:
        (await db.get(User,1)).full_name='private-export-canary@example.invalid'
        await db.commit()
    app=FastAPI()
    common={'settings_obj':fixture.settings,'session_factory':fixture.sessions}
    for factory in (create_admin_pwa_bootstrap_router,create_admin_pwa_read_router,
                    create_admin_pwa_passkey_login_router,create_admin_pwa_feedback_analytics_router):
        app.include_router(factory(**common))
    mode='normal';calls=[];downloads=[]
    started,release,finished=asyncio.Event(),asyncio.Event(),asyncio.Event()
    feedback_started,feedback_release=asyncio.Event(),asyncio.Event()
    hold_feedback=True
    async def serve(route):
        request=route.request;path=request.url.removeprefix(ORIGIN)
        if path=='/admin/sw.js':await route.abort();return
        if path=='/api/admin/v1/feedback/categories' and hold_feedback:
            feedback_started.set();await feedback_release.wait()
        is_export=path=='/api/admin/v1/statistics/export'
        if is_export:
            calls.append((request.post_data_json,await request.all_headers()))
            if mode=='failure':await route.fulfill(status=503,json={'ok':False});return
            if mode=='wrong_type':await route.fulfill(status=200,content_type='text/html',body='invalid');return
            if mode=='oversized':await route.fulfill(status=200,content_type='application/json',body='x'*(128*1024+1));return
        async with AsyncClient(transport=ASGITransport(app=app),base_url=ORIGIN) as client:
            response=await client.request(request.method,path,headers=await request.all_headers(),content=request.post_data_buffer)
        delayed=is_export and mode=='delayed'
        if delayed:started.set();await release.wait()
        headers=dict(response.headers);headers.pop('content-length',None)
        # Preserve the separate assertion-cookie deletion and new session
        # cookie. A comma-folded Set-Cookie hides the WebAuthn session from
        # Chromium and makes the subsequent authenticated /me return 401.
        cookies=response.headers.get_list('set-cookie')
        if cookies:headers['set-cookie']='\n'.join(cookies)
        await route.fulfill(status=response.status_code,headers=headers,body=response.content)
        if delayed:finished.set()
    try:
        async with async_playwright() as pw:
            browser=await pw.chromium.launch()
            context=await browser.new_context(viewport={'width':1440,'height':1000},service_workers='block')
            await context.route('**/*',serve)
            await context.add_init_script("""window.qaURLs=[];window.qaRevoked=[];
                const create=URL.createObjectURL.bind(URL),revoke=URL.revokeObjectURL.bind(URL);
                URL.createObjectURL=blob=>{const url=create(blob);qaURLs.push(url);return url;};
                URL.revokeObjectURL=url=>{qaRevoked.push(url);return revoke(url);};""")
            page=await context.new_page();errors=[]
            await setup_fresh_login(context,page,fixture)
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.on('download',lambda download:downloads.append(download))
            await page.goto(ORIGIN+'/admin/');await authenticate_fresh_launch(page)
            assert not calls,'Exports must only run after an explicit tap'
            await page.locator('[data-route=stats]').first.click()
            await page.locator('[data-stats-tab=report]').click()
            await expect(page.locator('[data-export-format]')).to_have_count(2)
            await expect(page.locator('.feedback-analysis')).to_be_visible()
            await asyncio.wait_for(feedback_started.wait(),5)
            await page.locator('[data-export-format=json]').focus()
            await expect(page.locator('[data-export-format=json]')).to_be_visible()
            hold_feedback=False;feedback_release.set()
            await expect(page.locator('[data-feedback-export]')).to_have_count(2)
            # A late independent feedback response must keep the focused
            # export button; no re-tap or test-only retry.
            await expect(page.locator('[data-export-format=json]')).to_be_visible()
            await expect(page.locator('[data-export-format=json]')).to_be_focused()
            original_time=None
            for width in (1440,390):
                await page.set_viewport_size({'width':width,'height':1000 if width==1440 else 844})
                for language in ('uz',):
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    # A viewport update can asynchronously re-render the button:
                    # a one-shot evaluate may catch a detached node (height 0).
                    # Wait for a connected, visible 44px hit target instead of
                    # weakening the accessibility requirement.
                    await expect(page.locator('[data-export-format=json]')).to_be_visible()
                    await wait_js(page,"""() => {
                        const el=document.querySelector('[data-export-format=json]');
                        return !!el && el.isConnected && el.getBoundingClientRect().height >= 44;
                    }""")
                    await page.screenshot(path=str(output/f'statistics-export-{width}-{language}.png'),full_page=True)
                    async with page.expect_download() as pending:
                        await page.locator('[data-export-format=json]').click()
                    download=await pending.value
                    assert download.suggested_filename=='hskai-statistics-overall-weekly.json'
                    text=Path(await download.path()).read_text()
                    data=json.loads(text)
                    assert 'private-export-canary' not in text and COOKIE not in text
                    assert data['dataset']=='hskai_statistics' and data['metrics'][0]['value']==3
                    original_time=original_time or data['generated_at']
                    assert data['generated_at']==original_time
                    await wait_js(page,'() => qaURLs.length===qaRevoked.length')
            async with page.expect_download() as pending:
                await page.locator('[data-export-format=csv]').click()
            download=await pending.value
            rows=list(csv.DictReader(io.StringIO(Path(await download.path()).read_text())))
            assert rows and all(row['generated_at']==original_time for row in rows)
            assert 'denominator' in next(row['definition'] for row in rows if row['metric']=='registration_conversion.percent')
            await wait_js(page,'() => qaURLs.length===qaRevoked.length')
            assert len(calls)==len(downloads)==3  # Two viewport JSON exports and one CSV.
            assert all(headers['origin']==ORIGIN and headers['content-type']=='application/json' for _,headers in calls)
            baseline=len(downloads)
            for mode in ('failure','wrong_type','oversized'):
                await page.locator('[data-export-format=json]').click()
                await expect(page.locator('[data-export-format=json]')).to_be_enabled()
                assert len(downloads)==baseline
            await page.set_viewport_size({'width':1440,'height':1000})
            for cancel in ('route','offline','pagehide'):
                mode='normal'
                await page.reload();await authenticate_fresh_launch(page)
                await page.locator('[data-route=stats]').first.click()
                await page.locator('[data-stats-tab=report]').click()
                await expect(page.locator('[data-export-format=json]')).to_be_visible()
                mode='delayed';started.clear();release.clear();finished.clear()
                await page.locator('[data-export-format=json]').click()
                await asyncio.wait_for(started.wait(),5)
                await expect(page.locator('[data-export-format=json]')).to_be_disabled()
                if cancel=='route':await page.locator('[data-route=users]').first.click()
                else:await page.evaluate('(name) => window.dispatchEvent(new Event(name))',cancel)
                release.set();await asyncio.wait_for(finished.wait(),5)
                assert len(downloads)==baseline
                assert await page.evaluate('qaURLs.length===qaRevoked.length')
            # Feedback export is an explicit first-party action, independent
            # of the longer cached statistics window.
            await page.reload();await authenticate_fresh_launch(page)
            await page.locator('[data-route=stats]').first.click()
            await page.locator('[data-stats-tab=report]').click()
            await expect(page.locator('[data-menu-toggle=feedbackExportMenu]')).to_be_visible()
            await page.locator('#feedbackSource').select_option('bot')
            await expect(page.locator('.feedback-analysis-source')).to_have_count(1)
            await page.locator('#feedbackPeriod').select_option('monthly')
            await expect(page.locator('#feedbackPeriod')).to_have_value('monthly')
            async with page.expect_download() as pending:
                await page.locator('[data-menu-toggle=feedbackExportMenu]').click()
                await page.locator('[data-feedback-export=json]').click()
            fb=await pending.value
            assert fb.suggested_filename=='hskai-feedback-categories-bot-monthly.json'
            raw=Path(await fb.path()).read_text()
            parsed=json.loads(raw)
            assert parsed['schema']=='hskai_feedback_categories_v1'
            assert parsed['source']=='bot' and parsed['period']=='monthly'
            assert 'private-export-canary' not in raw
            await wait_js(page,'() => qaURLs.length===qaRevoked.length')
            assert not errors,errors
            await browser.close()
        print('Statistics and feedback downloads: ASGI, WebAuthn, Uzbek Cyrillic, PII limits and cancellation passed')
    finally:
        release.set()
        await fixture.engine.dispose()


async def paged_payment_inbox_browser_checks(output):
    """Preserve a later-page scoped receipt anchor with a real query and review."""
    fixture=Fixture()
    fixture.engine=create_async_engine('sqlite+aiosqlite:///:memory:',poolclass=StaticPool)
    fixture.sessions=async_sessionmaker(fixture.engine,expire_on_commit=False)
    try:
        async with fixture.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await fixture.seed_payment()
        stamp=datetime.now(timezone.utc)-timedelta(hours=1)
        async with fixture.sessions.begin() as db:
            def pending(user_id,index):
                return Payment(user_id=user_id,amount=10,currency='USD',plan_type='10_days',
                    payment_method='visa',payment_status='pending',screenshot_file_id='synthetic-receipt',
                    submitted_at=stamp-timedelta(seconds=index))
            rows=[pending(1,index) for index in range(112)]
            other=pending(2,37)
            db.add_all(rows+[other]);await db.flush()
            ids=[row.id for row in rows];other_id=other.id
            # Pagination uses real stable read/priority/timestamp/source keys.
            db.add_all([AdminPwaInboxTriage(source='payment',source_id=id,status='read',priority='important',
                revision=1,read_at=stamp,updated_at=stamp) for id in ids])
        app=FastAPI();common={'settings_obj':fixture.settings,'session_factory':fixture.sessions}
        for factory in (create_admin_pwa_bootstrap_router,create_admin_pwa_read_router,
                        create_admin_pwa_passkey_login_router,create_admin_pwa_step_up_router,
                        create_admin_pwa_payment_review_router,create_admin_pwa_inbox_triage_router):
            app.include_router(factory(**common))
        app.include_router(create_admin_pwa_receipt_router(**common,loader=AsyncMock(return_value=(png(),'image/png'))))
        inbox_calls=[];review_calls=[]
        async def serve(route):
            request=route.request
            assert request.url.startswith(ORIGIN+'/'), 'Unexpected external browser request'
            path=request.url.removeprefix(ORIGIN)
            if path=='/admin/sw.js':await route.abort();return
            if path=='/api/admin/v1/inbox/list':inbox_calls.append(request.post_data_json)
            if path=='/api/admin/v1/payments/review':review_calls.append(request.post_data_json)
            async with AsyncClient(transport=ASGITransport(app=app),base_url=ORIGIN) as client:
                response=await client.request(request.method,path,headers=await request.all_headers(),
                                              content=request.post_data_buffer)
            headers=dict(response.headers);headers.pop('content-length',None)
            cookies=response.headers.get_list('set-cookie')
            if cookies:headers['set-cookie']='\n'.join(cookies)
            await route.fulfill(status=response.status_code,headers=headers,body=response.content)

        async with async_playwright() as pw:
            browser=await pw.chromium.launch()
            for width, mode in ((1440,'escape'),(390,'swipe')):
                mobile=width==390
                anchor_index=41 if mobile else 37
                if mobile:
                    # A read receipt now moves beyond >30 still-unread rows.
                    # All other receipt states and the selected user stay real SQL.
                    async with fixture.sessions.begin() as db:
                        await db.execute(update(AdminPwaInboxTriage).where(
                            AdminPwaInboxTriage.source=='payment',
                            AdminPwaInboxTriage.source_id.in_(ids)).values(status='new',read_at=None))
                context=await browser.new_context(viewport={'width':width,'height':844},
                    service_workers='block',has_touch=mobile,
                    **({'user_agent':'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1'} if mobile else {}))
                if mobile:await context.add_init_script("Object.defineProperty(navigator,'standalone',{value:true});")
                await context.route('**/*',serve)
                page=await context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
                async with fixture.sessions() as db:
                    sign_count=await db.scalar(select(AdminPwaCredential.sign_count))
                await setup_fresh_login(context,page,fixture,sign_count=sign_count)
                await page.goto(ORIGIN+'/admin/');await authenticate_fresh_launch(page)
                await page.locator('[data-route="users"]:visible').click()
                await page.locator('[data-user-detail="1"]:visible').click()
                before_scope=len(inbox_calls)
                await page.locator('[data-profile-details]>summary').click()
                await page.locator('[data-user-feedback="1"]').click()
                origin=page.locator(f'[data-inbox-open="payment:{ids[anchor_index]}"]')
                neighbor=page.locator(f'[data-inbox-open="payment:{ids[anchor_index+1]}"]')
                closed=page.locator(f'[data-inbox-open="payment:{ids[4]}"]')
                await expect(page.locator('.inbox-minimal-row')).to_have_count(30)
                await expect(origin).to_have_count(0)
                await expect(closed).to_have_count(0 if mobile else 1)
                await page.locator('#drawerContent').evaluate('e=>e.scrollTop=e.scrollHeight')
                await expect(origin).to_have_count(1)
                await origin.evaluate("e=>e.scrollIntoView({block:'center'})")
                offset_js="e=>e.getBoundingClientRect().top-document.querySelector('#drawerContent').getBoundingClientRect().top"
                offset=await origin.evaluate(offset_js)
                await origin.click()
                await expect(page.locator('[data-action=approve]')).to_be_enabled()
                if not mobile:
                    # Another legitimate decision closes a row seen on the
                    # earlier page while the operator is reading this receipt.
                    async with fixture.sessions.begin() as db:
                        other_visible_payment=await db.get(Payment,ids[4])
                        other_visible_payment.payment_status='rejected'
                expected_reads=len(inbox_calls)+(2 if mobile else 1)
                if mobile:
                    await page.locator('#drawerTitle').evaluate("""target=>{
                      const send=(kind,x,ending)=>{const touch=new Touch({identifier:1,target,clientX:x,clientY:90});
                        target.dispatchEvent(new TouchEvent(kind,{bubbles:true,touches:ending?[]:[touch],changedTouches:[touch]}));};
                      send('touchstart',60,false);send('touchmove',185,false);send('touchend',205,true);
                    }""")
                else:await page.keyboard.press('Escape')
                await expect(origin).to_be_focused()
                assert len(inbox_calls)==expected_reads and inbox_calls[-1]['before'], inbox_calls
                await expect(closed).to_have_count(0)
                await expect(page.locator(f'[data-inbox-open="payment:{other_id}"]')).to_have_count(0)
                if mobile:
                    assert inbox_calls[-2]['before']['unread'] is True
                    assert inbox_calls[-1]['before']['unread'] is False
                    assert inbox_calls[-1]['before']['source_id']==ids[anchor_index]+1
                    # The swipe's protective tap fence expires before this new
                    # deliberate tap. Reopening this exact window keeps its
                    # starting key rather than snapping to the newest page.
                    await page.wait_for_timeout(450)
                    await origin.click()
                    await expect(page.locator('[data-action=approve]')).to_be_enabled()
                    expected_reads=len(inbox_calls)+1
                    await page.locator('.drawer-close').click()
                    await expect(origin).to_be_focused()
                    assert len(inbox_calls)==expected_reads and inbox_calls[-1]['before']['unread'] is False
                else:
                    assert abs(await origin.evaluate(offset_js)-offset)<=2
                    await origin.click()
                    await expect(page.locator('[data-action=reject]')).to_be_enabled()
                    await page.locator('[data-action=reject]').click()
                    await page.locator('#rejectReason').fill('Synthetic later-page check')
                    await page.locator('[data-action=reject]').click()
                    await expect(page.locator('#drawerContent .state-panel h2')).to_have_text('Рад этилган')
                    expected_reads=len(inbox_calls)+1
                    await page.locator('.drawer-close').click()
                    await expect(origin).to_have_count(0)
                    await expect(neighbor).to_be_focused()
                    assert abs(await neighbor.evaluate(offset_js)-offset)<=2
                    assert len(inbox_calls)==expected_reads and inbox_calls[-1]['before'], inbox_calls
                await expect(closed).to_have_count(0)
                await expect(page.locator(f'[data-inbox-open="payment:{other_id}"]')).to_have_count(0)
                assert all(call['user_id']==1 and call['source']=='all' and call['limit']==30
                           for call in inbox_calls[before_scope:]), inbox_calls
                assert not errors,errors
                await page.screenshot(path=str(output/f'payment-inbox-return-{mode}.png'),full_page=True)
                await context.close()
            await browser.close()
        async with fixture.sessions() as db:
            assert (await db.get(Payment,ids[37])).payment_status=='rejected'
            assert (await db.get(Payment,ids[41])).payment_status=='pending'
            assert (await db.get(Payment,other_id)).payment_status=='pending'
            assert await db.scalar(select(func.count()).select_from(AdminPwaPaymentReview))==1
        assert len(review_calls)==1 and review_calls[0]['payment_id']==ids[37]
        print('Scoped payment Inbox: fresh later page, closed old row, unread reorder, Escape/swipe/X and exact/nearest anchor passed')
    finally:
        await fixture.engine.dispose()


async def access_grant_browser_checks(output):
    fixture=Fixture();fixture.engine=create_async_engine('sqlite+aiosqlite:///:memory:',poolclass=StaticPool)
    async with fixture.engine.begin() as conn:await conn.run_sync(Base.metadata.create_all)
    fixture.sessions=async_sessionmaker(fixture.engine,expire_on_commit=False)
    await fixture.seed_payment()
    app=FastAPI();common={'settings_obj':fixture.settings,'session_factory':fixture.sessions}
    for factory in (create_admin_pwa_bootstrap_router,create_admin_pwa_read_router,
                    create_admin_pwa_passkey_login_router,create_admin_pwa_step_up_router,
                    create_admin_pwa_access_grant_router):
        app.include_router(factory(**common))
    drop=False;calls=[]
    async def serve(route):
        nonlocal drop
        request=route.request;path=request.url.removeprefix(ORIGIN)
        if path=='/admin/sw.js':await route.abort();return
        calls.append((path,request.post_data_json if request.method=='POST' else None))
        async with AsyncClient(transport=ASGITransport(app=app),base_url=ORIGIN) as client:
            response=await client.request(request.method,path,headers=await request.all_headers(),content=request.post_data_buffer)
        if drop and path=='/api/admin/v1/users/grant-access':drop=False;await route.abort();return
        headers=dict(response.headers);headers.pop('content-length',None)
        # Preserve the separate assertion-cookie deletion and new session
        # cookie. A comma-folded Set-Cookie hides the WebAuthn session from
        # Chromium and makes the subsequent authenticated /me return 401.
        cookies=response.headers.get_list('set-cookie')
        if cookies:headers['set-cookie']='\n'.join(cookies)
        await route.fulfill(status=response.status_code,headers=headers,body=response.content)
    try:
        async with async_playwright() as pw:
            browser=await pw.chromium.launch();context=await browser.new_context(viewport={'width':1440,'height':1000},service_workers='block')
            await context.route('**/*',serve)
            page=await context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            await install_step_up_gate(page)
            cdp=await context.new_cdp_session(page);await cdp.send('WebAuthn.enable')
            auth=await cdp.send('WebAuthn.addVirtualAuthenticator',{'options':{'protocol':'ctap2','transport':'internal','hasResidentKey':True,'hasUserVerification':True,'isUserVerified':True,'automaticPresenceSimulation':True}})
            auth_id=auth['authenticatorId'];b64=lambda value:base64.b64encode(value).decode()
            await cdp.send('WebAuthn.addCredential',{'authenticatorId':auth_id,'credential':{'credentialId':b64(CRED_ID),'isResidentCredential':True,'rpId':'hskai.app','privateKey':b64(fixture.key.private_bytes(serialization.Encoding.DER,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())),'userHandle':b64(HANDLE),'signCount':0}})
            await page.goto(ORIGIN+'/admin/');await authenticate_fresh_launch(page)
            await page.locator('[data-route=users]').first.click()
            async def prepare():
                await page.locator('[data-user-detail="1"]:visible').first.click()
                await page.locator('[data-profile-actions]>summary').click()
                await expect(page.locator('.profile-access-editor #accessDays')).to_be_visible()
                await expect(page.locator('[data-user-operation=delete]')).to_be_visible()
                await page.locator('[data-user-days="10"]').click()
                await expect(page.locator('#accessDays')).to_have_value('10')
                await page.locator('[data-prepare-access="1"]').click()
                await wait_step_up(page)
            for width in (1440,390):
                await page.set_viewport_size({'width':width,'height':1000 if width==1440 else 844})
                for language in ('uz',):
                    await prepare()
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.screenshot(path=str(output/f'access-confirm-{width}-{language}.png'),full_page=True)
                    await page.locator('.drawer-close').click()
            assert not any(path.endswith('/users/grant-access') for path,_ in calls)
            await prepare();await finish_step_up(page)
            # Inline profile already displays the "10 days" preset; it cannot
            # signal a completed write. Wait for the server-backed success drawer.
            granted_title = await page.evaluate('window.HSKAI_ADMIN_I18N.uz.accessGranted')
            await expect(page.locator('#drawerTitle')).to_have_text(granted_title)
            await expect(page.locator('.save-success-drawer .saved-animation')).to_be_visible(timeout=15000)
            await expect(page.locator('[data-action=executeAccess]')).to_have_count(0)
            async with fixture.sessions() as db:
                assert await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit))==1
                assert (await db.get(User,1)).payment_status=='approved'
            await expect(page.locator('#overlay')).to_have_count(0,timeout=6500)
            await prepare()
            async with fixture.sessions() as db:
                (await db.get(User,1)).end_date=datetime.now(timezone.utc)+timedelta(days=40);await db.commit()
            await finish_step_up(page)
            await expect(page.locator('#drawerFoot [data-user-detail="1"]')).to_be_visible()
            await expect(page.locator('[data-action=executeAccess]')).to_have_count(0)
            async with fixture.sessions() as db:assert await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit))==1
            await page.locator('.drawer-close').click()
            await prepare();drop=True
            await finish_step_up(page)
            await expect(page.locator('#drawerFoot [data-user-detail="1"]')).to_be_visible()
            assert len([path for path,_ in calls if path.endswith('/users/grant-access')])==3
            async with fixture.sessions() as db:assert await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit))==2
            assert not errors,errors
            await browser.close()
        print('Manual access: real WebAuthn signatures, canonical native target, Uzbek Cyrillic 1440/390 confirmations/cancel, stale snapshot and lost-response no-retry passed')
    finally:await fixture.engine.dispose()


async def passkey_privacy_browser_checks():
    """Hold real ASGI requests and signed virtual browser assertions independently."""
    for width in (390,1440):
        fixture=Fixture();database=TemporaryDirectory(prefix='hsk-admin-passkey-privacy-')
        fixture.engine=create_async_engine(f'sqlite+aiosqlite:///{Path(database.name) / "isolated.sqlite"}')
        async with fixture.engine.begin() as conn:await conn.run_sync(Base.metadata.create_all)
        fixture.sessions=async_sessionmaker(fixture.engine,expire_on_commit=False)
        await fixture.seed_payment()
        app=FastAPI();common={'settings_obj':fixture.settings,'session_factory':fixture.sessions}
        for factory in (create_admin_pwa_bootstrap_router,create_admin_pwa_read_router,
                        create_admin_pwa_passkey_login_router,create_admin_pwa_step_up_router,
                        create_admin_pwa_payment_review_router):
            app.include_router(factory(**common))

        async def receipt(_):return png(),'image/png'
        app.include_router(create_admin_pwa_receipt_router(**common,loader=receipt))
        calls,held=[],{}
        prefix='/api/admin/v1/'

        def pause(path, *, after_response=False):
            reached,release,served=asyncio.Event(),asyncio.Event(),asyncio.Event()
            held[prefix+path]=(reached,release,served,after_response)
            return reached,release,served

        async def serve(route):
            request=route.request
            if not request.url.startswith(ORIGIN+'/'):raise AssertionError('unexpected external request')
            path=request.url.removeprefix(ORIGIN)
            calls.append(path)
            gate=held.pop(path,None)
            try:
                if gate and not gate[3]:
                    gate[0].set()
                    await asyncio.wait_for(gate[1].wait(),10)
                async with AsyncClient(transport=ASGITransport(app=app),base_url=ORIGIN) as client:
                    response=await client.request(request.method,path,headers=await request.all_headers(),content=request.post_data_buffer)
                if gate and gate[3]:
                    gate[0].set()
                    await asyncio.wait_for(gate[1].wait(),10)
                headers=dict(response.headers);headers.pop('content-length',None)
                cookies=response.headers.get_list('set-cookie')
                if cookies:headers['set-cookie']='\n'.join(cookies)
                await route.fulfill(status=response.status_code,headers=headers,body=response.content)
            finally:
                if gate:gate[2].set()

        try:
            async with async_playwright() as pw:
                browser=await pw.chromium.launch()
                context=await browser.new_context(viewport={'width':width,'height':844},service_workers='block')
                await context.route('**/*',serve)
                page=await context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
                await page.add_init_script("""(()=>{
                  let hidden=false;
                  Object.defineProperty(document,'hidden',{get:()=>hidden});
                  Object.defineProperty(document,'visibilityState',{get:()=>hidden?'hidden':'visible'});
                  window.qaSetHidden=value=>{hidden=value;document.dispatchEvent(new Event('visibilitychange'));};
                  const get=navigator.credentials.get.bind(navigator.credentials);
                  window.qaStepPromises=0;
                  navigator.credentials.get=async options=>{
                    if(!options.publicKey?.allowCredentials?.length)return get(options);
                    const cancel=new AbortController();
                    window.qaCancelNative=()=>cancel.abort();
                    const promise=get({...options,signal:AbortSignal.any([options.signal,cancel.signal])});
                    window.qaStepPromises++;
                    const credential=await promise;
                    if(window.qaDelayNativeResult)
                      await new Promise(resolve=>{window.qaReleaseNativeResult=resolve;});
                    return credential;
                  };
                })()""")
                cdp,auth_id=await setup_fresh_login(context,page,fixture,with_authenticator=True)
                await page.goto(ORIGIN+'/admin/')
                await authenticate_fresh_launch(page)

                async def set_hidden(hidden):
                    await page.evaluate('value=>window.qaSetHidden(value)',hidden)

                async def open_receipt():
                    await page.locator('[data-route=payments]:visible').first.click()
                    await page.locator('[data-review]:visible').click()
                    await expect(page.locator('[data-action=approve]')).to_be_enabled()

                async def assert_cleared():
                    await expect(page.locator('.app,#overlay')).to_have_count(0)
                    await expect(page.locator('.admin-launch-screen')).to_be_visible()

                async def recover():
                    n=calls.count(prefix+'auth/logout')
                    reached,release,served=pause('auth/passkey/login/verify')
                    await set_hidden(False)
                    try:
                        await asyncio.wait_for(reached.wait(),10)
                        await assert_cleared()
                        assert calls.count(prefix+'auth/logout')==n+1
                    finally:
                        release.set()
                        await asyncio.wait_for(served.wait(),10)
                    await authenticate_fresh_launch(page)

                for path in ('payments/prepare-review','auth/step-up/options','auth/step-up/verify'):
                    await open_receipt()
                    reached,release,served=pause(path)
                    await page.locator('[data-action=approve]').click()
                    try:
                        await asyncio.wait_for(reached.wait(),10)
                        await set_hidden(True)
                        # Check DOM removal immediately, not merely rendered
                        # invisibility, while the network remains held.
                        assert await page.locator('.app,#overlay').count()==0, path
                        await assert_cleared()
                    finally:
                        release.set()
                        await asyncio.wait_for(served.wait(),10)
                    await assert_cleared()
                    assert prefix+'payments/review' not in calls
                    await recover()

                await open_receipt()
                reason='Synthetic passkey cancellation'
                reject=page.locator('[data-action=reject]')
                await reject.click()
                await page.locator('#rejectReason').fill(reason)

                async def hold_native():
                    await cdp.send('WebAuthn.setAutomaticPresenceSimulation',{'authenticatorId':auth_id,'enabled':False})
                    started=await page.evaluate('window.qaStepPromises')
                    await reject.click()
                    await wait_js(page,f'() => window.qaStepPromises==={started+1}')
                    await set_hidden(True)
                    for selector in ('#root','#dialogs','#notice'):
                        await expect(page.locator(selector)).to_be_hidden()
                    assert await page.locator('.app,#overlay').count()==2

                logout_before=calls.count(prefix+'auth/logout')
                verify_before=calls.count(prefix+'auth/step-up/verify')
                await hold_native()
                await set_hidden(False) # same native promise remains pending
                await expect(page.locator('#dialogs')).to_be_hidden()
                await page.evaluate('window.qaCancelNative()') # abort an actual browser get()
                await expect(page.locator('#rejectReason')).to_have_value(reason)
                await expect(reject).to_be_enabled()
                cancelled=await page.evaluate('window.HSKAI_ADMIN_I18N.uz.passkeyCancelled')
                await expect(page.locator('#notice.show')).to_have_text(cancelled)
                assert calls.count(prefix+'auth/logout')==logout_before
                assert calls.count(prefix+'auth/step-up/verify')==verify_before
                assert prefix+'payments/review' not in calls

                # Browser-specific OS return order cannot be forced. Hold a
                # genuine virtual browser signature at the JS promise boundary
                # to exercise the application receiving it before foreground.
                await cdp.send('WebAuthn.setAutomaticPresenceSimulation',{'authenticatorId':auth_id,'enabled':True})
                await page.evaluate('window.qaDelayNativeResult=true')
                await reject.click()
                await wait_js(page,'() => !!window.qaReleaseNativeResult')
                await set_hidden(True)
                await expect(page.locator('#dialogs')).to_be_hidden()
                await page.evaluate('()=>{window.qaDelayNativeResult=false;window.qaReleaseNativeResult();}')
                await assert_cleared()
                assert calls.count(prefix+'auth/step-up/verify')==verify_before
                assert prefix+'payments/review' not in calls
                await recover()

                # One explicit retry really commits. Hiding before the final
                # response must clear the UI; it may not undo or repeat the write.
                await open_receipt()
                await page.locator('[data-action=reject]').click()
                await page.locator('#rejectReason').fill(reason)
                reached,release,served=pause('payments/review',after_response=True)
                async with page.expect_response('**/payments/review') as saved:
                    await reject.click()
                    try:
                        await asyncio.wait_for(reached.wait(),10)
                        await set_hidden(True)
                        assert await page.locator('.app,#overlay').count()==0
                        await assert_cleared()
                        async with fixture.sessions() as db:
                            assert (await db.get(Payment,fixture.payment_id)).payment_status=='rejected'
                            assert await db.scalar(select(func.count()).select_from(AdminPwaPaymentReview))==1
                    finally:
                        release.set()
                        await asyncio.wait_for(served.wait(),10)
                assert (await saved.value).status==200
                await assert_cleared()
                await recover()
                assert calls.count(prefix+'payments/review')==1
                assert not errors,errors
                await browser.close()
            print(f'Admin Passkey privacy {width}px: deferred prepare/verify/receipt clear; native return, cancel, hidden settlement and signed recovery passed')
        finally:
            await fixture.engine.dispose()
            database.cleanup()


@asynccontextmanager
async def diagnostic_browser_sessions():
    if PG_URL:
        async with pg_sessions(PG_URL, users=()) as sessions:
            yield sessions
        return
    engine = create_async_engine('sqlite+aiosqlite:///:memory:', poolclass=StaticPool)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()


async def diagnostic_browser_checks(output):
    """Bearer intake → database → browser passkey Inbox → Fixed → reopen."""
    async with diagnostic_browser_sessions() as sessions:
        await diagnostic_browser_chain(output, sessions)
    print('Diagnostic Inbox: real Android bearer intake, ' + ('PostgreSQL' if PG_URL else 'SQLite') +
          ', virtual WebAuthn, Fixed and reopened detail in Uzbek Cyrillic passed')


async def diagnostic_browser_chain(output, sessions):
    fixture = Fixture()
    fixture.sessions = sessions
    await fixture.seed_payment(legacy=True)
    app = FastAPI()
    auth_settings = learner_settings(MONITORING_MODE="all", admin_id_list=[])
    async with sessions() as db:
        auth = DesktopAuthService(db, auth_settings)
        link = await auth.start_link(platform="android", app_version="1.8.0", installation_key=uuid4().hex * 2)
        await auth.approve_link(display_code=link["display_code"], telegram_id=1001)
        linked = await auth.poll_link(link_request_id=link["link_request_id"], polling_secret=link["polling_secret"])
    bearer = {"Authorization": "Bearer " + linked["access_token"]}
    app.include_router(create_monitoring_intake_router(session_factory=sessions, settings_obj=auth_settings))
    common = dict(settings_obj=fixture.settings, session_factory=sessions)
    for factory in (create_admin_pwa_bootstrap_router, create_admin_pwa_google_router,
                    create_admin_pwa_passkey_login_router, create_admin_pwa_read_router,
                    create_admin_pwa_inbox_triage_router):
        app.include_router(factory(**common))
    calls = []

    async def serve(route):
        request = route.request
        assert request.url.startswith(ORIGIN + '/')
        path = request.url.removeprefix(ORIGIN)
        calls.append((path, request.post_data_json if request.method == 'POST' else None))
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
            reply = await client.request(request.method, path, headers=await request.all_headers(),
                                         content=request.post_data_buffer)
        headers = dict(reply.headers)
        headers.pop('content-length', None)
        cookies = reply.headers.get_list('set-cookie')
        if cookies:
            headers['set-cookie'] = '\n'.join(cookies)
        await route.fulfill(status=reply.status_code, headers=headers, body=reply.content)

    async def occurrence():
        raw = client_event('lessons', 'api_5xx', 'lesson_complete')
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as learner:
            path = "/api/v3/android/diagnostics"
            body = {"schema": "diag.v1", "events": [raw]}
            response = await learner.post(path, json=body, headers=bearer)
            assert response.status_code == 200 and response.json()["accepted"] == 1, response.text
            retry = await learner.post(path, json=body, headers=bearer)
            assert retry.status_code == 200 and retry.json()["duplicates"] == 1, retry.text

    await occurrence()
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        context = await browser.new_context(viewport={'width':390,'height':844}, service_workers='block')
        await context.route('**/*', serve)
        page = await context.new_page()
        errors, dialogs = [], []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('dialog', lambda dialog: (dialogs.append(dialog.type), asyncio.create_task(dialog.dismiss())))
        await setup_fresh_login(context, page, fixture)
        await page.goto(ORIGIN + '/admin/?inbox=diagnostic')
        await authenticate_fresh_launch(page)
        row = page.locator('[data-inbox-open^="diagnostic:"]')
        await expect(row).to_have_count(1)
        assert any(path.endswith('/inbox/list') and body['source'] == 'diagnostic' for path, body in calls)
        await row.click()
        await expect(page.locator('.inbox-details')).to_be_visible()
        await expect(page.locator('#overlay button:visible')).to_have_count(2)
        await page.locator('[data-inbox-fixed]').click()
        await expect(page.locator('.saved-animation')).to_be_visible()
        await expect(page.locator('#overlay')).to_have_count(0, timeout=6000)
        assert not dialogs
        resolves = [body for path, body in calls if path.endswith('/inbox/triage') and body['operation'] == 'resolve']
        assert len(resolves) == 1 and 'fix_kind' not in resolves[0]
        await occurrence()
        label='Тузатилган хато яна такрорланди'
        for legacy_locale in ('ru','tj'):
            await page.evaluate('(lang) => localStorage.setItem("hsk-admin-locale", lang)', legacy_locale)
            await page.goto(ORIGIN + '/admin/?inbox=diagnostic')
            await authenticate_fresh_launch(page)
            await expect(page.locator('html')).to_have_attribute('lang','uz-Cyrl')
            await expect(page.locator('.locale-select,#locale,#drawerLocale')).to_have_count(0)
            await expect(row).to_contain_text(label)
            await page.screenshot(path=str(output / f'diagnostic-list-saved-{legacy_locale}.png'))
            await row.click()
            await expect(page.locator('.inbox-details')).to_contain_text(label)
            await expect(page.locator('#overlay button:visible')).to_have_count(2)
            await page.screenshot(path=str(output / f'diagnostic-detail-saved-{legacy_locale}.png'))
        assert not errors, errors
        await browser.close()


async def diagnostic_precision_checks(output):
    """Real learner page failure → cookie + CSRF intake → database → Admin detail."""
    async with diagnostic_browser_sessions() as sessions:
        await diagnostic_precision_chain(output, sessions)
    print('Diagnostic precision: real handoff page and first-party script error, ' +
          ('PostgreSQL' if PG_URL else 'SQLite') +
          ', verified source link and last-sample detail in Uzbek Cyrillic at 390 px passed')


async def diagnostic_precision_chain(output, sessions):
    import hashlib
    import tests.test_pwa_browser_auth as pwa
    from app.api.pwa_auth import create_pwa_auth_router
    from app.db.models.desktop import DesktopLinkRequest
    from app.db.models.diagnostic import DiagnosticReceipt
    from app.services.pwa_auth_service import PWA_SESSION_COOKIE, PwaAuthService

    learner_origin = pwa.ORIGIN
    commit = '0123456789abcdef0123456789abcdef01234567'
    guide = Path('app/static/course_v3_data/li-onboarding-install.js')
    guide_source = guide.read_text(encoding='utf-8').split('\n')
    # The line the forced failure happens on, found in the repository file.
    failing_line = next(n for n, line in enumerate(guide_source, 1) if 'global.matchMedia("(display-mode' in line)
    fixture = Fixture()
    fixture.sessions = sessions
    await fixture.seed_payment(legacy=True)
    settings = learner_settings(MONITORING_MODE='all', admin_id_list=[], MONITORING_SOURCE_COMMIT=commit)
    async with sessions() as db, db.begin():
        learner = pwa.user(71, 7100071)
        db.add(learner)
        await db.flush()
        cookie = await PwaAuthService(db, settings)._mint_session(
            learner, DesktopLinkRequest(installation_key_hash=uuid4().hex * 2))
    app = FastAPI()
    app.include_router(create_pwa_auth_router(session_factory=sessions, settings_obj=settings))
    app.include_router(create_monitoring_intake_router(session_factory=sessions, settings_obj=settings))
    common = dict(settings_obj=fixture.settings, session_factory=sessions)
    for factory in (create_admin_pwa_bootstrap_router, create_admin_pwa_google_router,
                    create_admin_pwa_passkey_login_router, create_admin_pwa_read_router,
                    create_admin_pwa_inbox_triage_router):
        app.include_router(factory(**common))
    posts = []

    async def serve(route):
        request = route.request
        origin = next((base for base in (ORIGIN, learner_origin) if request.url.startswith(base + '/')), None)
        assert origin, request.url
        path = request.url.removeprefix(origin)
        static = Path('app/static' + path.split('?')[0].split('#')[0])
        if origin == learner_origin and path.startswith(('/course_v3_data/', '/assets/')):
            # Shared assets are app.main routes; serve the same repository bytes.
            if not static.is_file():
                return await route.fulfill(status=404, body='')
            kind = 'application/javascript' if static.suffix == '.js' else 'text/css' if static.suffix == '.css' else 'application/octet-stream'
            return await route.fulfill(body=static.read_bytes(), content_type=kind)
        if path == '/api/v3/pwa/diagnostics':
            posts.append(request.post_data_json)
        async with AsyncClient(transport=ASGITransport(app=app), base_url=origin) as client:
            reply = await client.request(request.method, path, headers=await request.all_headers(),
                                         content=request.post_data_buffer)
        headers = dict(reply.headers)
        headers.pop('content-length', None)
        cookies = reply.headers.get_list('set-cookie')
        if cookies:
            headers['set-cookie'] = '\n'.join(cookies)
        await route.fulfill(status=reply.status_code, headers=headers, body=reply.content)

    ios = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 '
           '(KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1')
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        # 1. A verified learner on the real handoff page, with unmodified scripts.
        phone = await browser.new_context(viewport={'width': 390, 'height': 844}, user_agent=ios,
                                          service_workers='block')
        await phone.route('**/*', serve)
        await phone.add_cookies([{'name': PWA_SESSION_COOKIE, 'value': cookie, 'url': learner_origin}])
        landing = await phone.new_page()
        await landing.goto(learner_origin + '/iphone-pwa/handoff')
        await expect(landing.locator('.li-install-overlay')).to_be_visible()
        assert landing.url == learner_origin + '/iphone-pwa/handoff'
        async with landing.expect_response(learner_origin + '/api/v3/pwa/diagnostics') as delivery:
            # A browser API answering with an unexpected value breaks real
            # first-party code; nothing in the script itself is changed.
            await landing.evaluate("""() => {
                window.matchMedia = () => null;
                setTimeout(() => window.HSKAILiInstallGuide.standalone(), 0);
            }""")
        reply = await delivery.value
        assert reply.status == 200 and (await reply.json())['accepted'] == 1
        event, = posts[0]['events']
        token = hashlib.sha256(guide.read_bytes()).hexdigest()[:12]
        assert (event['feature_code'], event['failure_code'], event['site_code']) == (
            'distribution_handoff', 'js_uncaught', 'pwa_handoff')
        assert (event['error_name'], event['reason_code'], event['category']) == ('TypeError', 'null_access', 'type')
        assert (event['location']['asset_id'], event['location']['line'], event['location']['asset_version']) == (
            'li_onboarding_install', failing_line, token)
        wire = json.dumps(posts)
        for private in ('matchMedia', 'Cannot read', 'standalone', 'api.example.test', 'http', '?v=', cookie):
            assert private not in wire, private
        await phone.close()
        # A second incident from a client without the new fields: nothing is invented.
        async with AsyncClient(transport=ASGITransport(app=app), base_url=learner_origin,
                               cookies={PWA_SESSION_COOKIE: cookie}) as client:
            csrf = (await client.get('/api/v3/pwa-auth/session')).json()['csrf']
            old = client_event('lessons', 'js_uncaught', 'course_v3', 'iphone_pwa', category='reference')
            plain = await client.post('/api/v3/pwa/diagnostics', json={'schema': 'diag.v1', 'events': [old]},
                                      headers={'Origin': learner_origin, 'X-HSK-PWA-CSRF': csrf})
            assert plain.status_code == 200 and plain.json()['accepted'] == 1, plain.text
        async with sessions() as db:
            receipts = (await db.scalars(select(DiagnosticReceipt).order_by(DiagnosticReceipt.id))).all()
        first, second = receipts
        assert (first.user_id, first.error_name, first.reason_code, first.source_commit) == (
            71, 'TypeError', 'null_access', commit)
        assert first.locations[0]['verified'] is True and first.locations[0]['line'] == failing_line
        assert (second.category, second.error_name, second.locations, second.source_commit) == (
            'reference', None, None, None)

        # 2. The authenticated Admin detail, at phone width, in three languages.
        context = await browser.new_context(viewport={'width': 390, 'height': 844}, service_workers='block')
        await context.route('**/*', serve)
        page = await context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        await setup_fresh_login(context, page, fixture)
        link = (f'https://github.com/akbarholturaev11-lang/HSK-AI-Bot/blob/{commit}/'
                f'app/static/course_v3_data/li-onboarding-install.js#L{failing_line}')
        place = f'app/static/course_v3_data/li-onboarding-install.js:{failing_line}:{event["location"]["column"]}'
        copy = {
            'uz': ('Охирги юборилган намуна', 'Хато номи', 'Тур хатоси',
                   'Мавжуд бўлмаган ёки аниқланмаган қийматнинг хоссасига мурожаат', 'Код манзили', 'Қайд этилмаган', 'Ҳавола хатоси'),
        }
        unknown = {'uz': 'Номаълум'}
        for lang, (sample, name, category, reason, where, missing, old_category) in copy.items():
            await page.goto(ORIGIN + '/admin/?inbox=diagnostic')
            await authenticate_fresh_launch(page)
            rows = page.locator('[data-inbox-open^="diagnostic:"]')
            await expect(rows).to_have_count(2)
            # NXT-011: the row names the exception identity it groups; a
            # failure reported without one is the page-level "unknown" group.
            exact = page.locator(f'[data-inbox-open="diagnostic:{first.incident_id}"] .inbox-row-meta')
            await expect(exact).to_contain_text('TypeError · li-onboarding-install.js')
            await expect(exact).not_to_contain_text(str(failing_line))
            await expect(page.locator(f'[data-inbox-open="diagnostic:{second.incident_id}"] .inbox-row-meta')
                         ).to_contain_text(unknown[lang])
            await page.screenshot(path=str(output / f'diagnostic-precision-list-{lang}.png'))
            await page.locator(f'[data-inbox-open="diagnostic:{first.incident_id}"]').click()
            details = page.locator('.inbox-details')
            await expect(details).to_be_visible()
            for text in (sample, name, 'TypeError', category, reason, where, place):
                await expect(details).to_contain_text(text)
            await expect(details).not_to_contain_text(missing)
            anchor = details.locator('a')
            await expect(anchor).to_have_count(1)
            assert await anchor.get_attribute('href') == link
            assert (await anchor.get_attribute('target'), await anchor.get_attribute('rel')) == (
                '_blank', 'noopener noreferrer')
            assert (await anchor.inner_text()).strip() == place
            # No new control: the drawer still has only its X and "Fixed".
            await expect(page.locator('#overlay button:visible')).to_have_count(2)
            fits = await page.evaluate("""() => {
                const drawer = document.querySelector('.inbox-details');
                return document.documentElement.scrollWidth <= window.innerWidth &&
                    drawer.scrollWidth <= drawer.clientWidth;
            }""")
            assert fits, 'the detail must not scroll sideways at 390 px'
            await page.screenshot(path=str(output / f'diagnostic-precision-detail-{lang}.png'), full_page=True)
            await page.goto(ORIGIN + '/admin/?inbox=diagnostic')
            await authenticate_fresh_launch(page)
            await page.locator(f'[data-inbox-open="diagnostic:{second.incident_id}"]').click()
            await expect(details).to_be_visible()
            for text in (sample, old_category, missing):
                await expect(details).to_contain_text(text)
            await expect(details.locator('a')).to_have_count(0)
            await expect(details).not_to_contain_text('li-onboarding-install')
            await page.screenshot(path=str(output / f'diagnostic-precision-missing-{lang}.png'), full_page=True)
        assert guide_source[failing_line - 1].strip().startswith('return !!((global.matchMedia')
        assert not errors, errors
        await browser.close()


async def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',default='/tmp/admin-pwa-browser')
    parser.add_argument('--receipt-only',action='store_true',help='Check the receipt drawer with synthetic media at 390/1440')
    parser.add_argument('--passkey-privacy-only',action='store_true',help='Check the foreground/signing boundary using a virtual authenticator')
    args=parser.parse_args();output=Path(args.output);output.mkdir(parents=True,exist_ok=True)
    with patch('app.services.ai_usage_budget_service.AIUsageBudgetService._live_or_manual_usd_rates',new=AsyncMock(return_value={'tjs':10,'cny':7})):
        if args.passkey_privacy_only:
            await passkey_privacy_browser_checks()
            return
        if not args.receipt_only:
            await owner_login_browser_checks(output)
        await browser_checks(output,receipt_only=args.receipt_only)
        if args.receipt_only:return
        await passkey_privacy_browser_checks()
        await browser_checks(output/'loop-final',learning_loop_final=True)
        await export_browser_checks(output)
        await access_grant_browser_checks(output)
        await paged_payment_inbox_browser_checks(output)
        await attachment_browser_checks(output)
        await diagnostic_browser_checks(output)
        await diagnostic_precision_checks(output)
        await worker_checks(output)

if __name__=='__main__':asyncio.run(main())
