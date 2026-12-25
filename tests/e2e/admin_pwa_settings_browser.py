"""V10 management QA with real SQL commands and native virtual WebAuthn proofs.

No providers/network: shell and settings/price/auth requests use the actual
ASGI routes. Only the unrelated initial statistics response is a UI fixture.
Run: python -m tests.e2e.admin_pwa_settings_browser --output /tmp/admin-settings
"""
import argparse
import asyncio
import base64
import json
import hashlib
import tempfile
from collections import deque
from io import BytesIO
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from playwright.async_api import TimeoutError as PlaywrightTimeoutError, async_playwright, expect
from tests.e2e.admin_pwa_browser import authenticate_fresh_launch
from sqlalchemy import func, select, update
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from PIL import Image

from app.admin_api.pwa_bootstrap import create_admin_pwa_bootstrap_router
from app.admin_api.pwa_read import create_admin_pwa_read_router
from app.admin_api.pwa_settings import create_admin_pwa_settings_router
from app.admin_api.pwa_course_access import create_admin_pwa_course_access_router
from app.admin_api.pwa_hsk30_settings import create_admin_pwa_hsk30_settings_router
from app.admin_api.pwa_limits import create_admin_pwa_limits_router
from app.services.entitlements.limits_config import LimitConfigService
from app.services.ad_placement_service import AdPlacementService, default_settings
from app.services.partner_service import PartnerService
from app.admin_api.pwa_marketing import create_admin_pwa_marketing_router
from app.admin_api import pwa_marketing as pwa_marketing_api
from app.admin_api.pwa_user_management import create_admin_pwa_user_management_router
from app.admin_api.pwa_channels import create_admin_pwa_channels_router
from app.admin_api.pwa_partner_payouts import create_admin_pwa_partner_payouts_router
from app.admin_api.pwa_partners import create_admin_pwa_partners_router
from app.admin_api.pwa_notifications import create_admin_pwa_notifications_router
from app.admin_api.pwa_portfolio import create_admin_pwa_portfolio_router
from app.admin_api.pwa_campaigns import create_admin_pwa_campaigns_router
from app.admin_api.pwa_outbound import create_admin_pwa_outbound_router
from app.admin_api.pwa_step_up_transport import create_admin_pwa_step_up_router
from app.admin_api.pwa_webauthn_login_transport import create_admin_pwa_passkey_login_router
from app.admin_api.pwa_payment_reconciliation import create_admin_pwa_payment_reconciliation_router
from app.admin_api.pwa_subscription_prices import create_admin_pwa_subscription_prices_router
from app.admin_api.pwa_payment_qr import create_admin_pwa_payment_qr_router
from app.db.base import Base
from app.db.models.admin_pwa import AdminPwaSession
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.admin_pwa_payment_review import AdminPwaPaymentReview,AdminPwaPaymentOutbox
from app.db.models.partner import Partner, PartnerPayout
from app.db.models.portfolio import PortfolioTransaction
from app.db.models.admin_pwa_outbound import AdminPwaOutboundJob
from app.db.models.course_miniapp_profile import CourseMiniAppProfile
from app.db.models.desktop import DesktopDevice
from app.db.models.user import User
from app.db.models.user_client_presence import UserClientPresence
from app.db.models.trial_risk_event import TrialRiskEvent
from app.bot.utils.i18n import t
from app.db.models.course_ad import CourseAdCreative, CourseAdView
from app.db.models.payment_qr_code import PaymentQrCode
from app.db.models.ad_campaign import AdCampaign
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services.subscription_miniapp_service import PAYMENT_DETAILS_KEY
from app.services.desktop_app_promo_settings_service import get_desktop_app_promo_settings
from app.services.subscription_price_service import SubscriptionPriceService
from app.services.subscription_currency_service import SubscriptionCurrencyService
from app.services import course_ad_service
from app.services.support_contact_service import ADMIN_CONTACT_KEY
from app.services.android_update_policy_service import ANDROID_UPDATE_ALLOWED_VERSIONS_KEY
from app.services.broadcast_translation_service import decode_localized_broadcast_text
from tests.test_admin_pwa_payment_review import COOKIE, PaymentFixtures
from tests.test_admin_pwa_webauthn_crypto_vectors import CRED_ID, HANDLE
from tests.e2e.admin_pwa_step_up_gate import install_step_up_gate, wait_step_up, finish_step_up

ORIGIN = "https://hskai.app"
ROOT = Path(__file__).resolve().parents[2]
COURSE_AD_TEST_VIDEO = (ROOT / "tests/fixtures/admin_pwa_course_ad_test.mp4").read_bytes()


class BrowserQrBot:
    def __init__(self):
        self.sent = []
        self.deleted = []

    async def send_photo(self, *, chat_id, photo):
        self.sent.append((chat_id, photo))
        return SimpleNamespace(message_id=800 + len(self.sent),
            photo=[SimpleNamespace(file_id=f"browser-qr-{len(self.sent)}")])

    async def delete_message(self, *, chat_id, message_id):
        self.deleted.append((chat_id, message_id))


async def browser_checks(output, *, media_only=False, placement_only=False, trial_risk_only=False, partner_rates_only=False, fx_only=False, ledger_only=False, profile_only=False, contact_only=False):
    output.mkdir(parents=True, exist_ok=True)
    image_buffer=BytesIO()
    Image.new('RGB',(320,180),(22,108,119)).save(image_buffer,format='PNG')
    promo_image=image_buffer.getvalue()
    media_directory=tempfile.TemporaryDirectory(prefix='admin-pwa-promo-browser-')
    course_media_directory=tempfile.TemporaryDirectory(prefix='admin-pwa-course-ad-browser-')
    media_root_patch=patch.object(pwa_marketing_api,'DESKTOP_APP_PROMO_MEDIA_ROOT',media_directory.name)
    media_path_patch=patch.object(pwa_marketing_api,'desktop_app_promo_media_full_path',
        lambda name:str(Path(media_directory.name)/name) if name else None)
    course_media_root_patch=patch.object(pwa_marketing_api,'COURSE_AD_MEDIA_ROOT',course_media_directory.name)
    course_service_media_root_patch=patch.object(course_ad_service,'COURSE_AD_MEDIA_ROOT',course_media_directory.name)
    media_root_patch.start();media_path_patch.start();course_media_root_patch.start();course_service_media_root_patch.start()
    fx_samples=[]
    fx_market={"available":True}
    async def test_fx_market(service):
        assert not service.setting_repo.session.in_transaction()
        fx_samples.append("observed")
        return ({"tjs":Decimal("9.4200"),"uzs":Decimal("12500"),"rub":Decimal("78.12"),"cny":Decimal("6.80")},
                frozenset(("cny",))) if fx_market["available"] else None
    fx_market_patch=patch.object(SubscriptionCurrencyService,"observe_live_usd_rates",test_fx_market)
    fx_market_patch.start()
    fixture = PaymentFixtures()
    database_directory = tempfile.TemporaryDirectory(prefix="admin-pwa-settings-db-")
    # QR readbacks and signed writes can overlap. A single in-memory SQLite
    # connection lets one fixture session commit or roll back another session.
    fixture.engine = create_async_engine(URL.create(
        "sqlite+aiosqlite", database=str(Path(database_directory.name) / "settings.sqlite3"),
    ))
    async with fixture.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    fixture.sessions = async_sessionmaker(fixture.engine, expire_on_commit=False)
    await fixture.seed_payment()
    async with fixture.sessions() as db:
        await BotSettingRepository(db).set(PAYMENT_DETAILS_KEY, 'QA bank <img src=x onerror=alert(1)>')
        db.add(CourseAdCreative(id=1, title='QA ad <img src=x onerror=alert(1)>',
                               media_path='synthetic/no-local-file.png', media_type='photo'))
        db.add_all([Partner(id=i,user_telegram_id=7100+i,status='pending',
            promotion_channel='QA promotion <img src=x onerror=alert(1)>',
            audience_size='1000',contact_username='@qa_partner') for i in (1,2)])
        db.add_all([User(id=303,telegram_id=7101,status='free',language='uz'),
                    User(id=304,telegram_id=7102,status='free',language='ru')])
        await db.flush()
        db.add_all([PartnerPayout(id=i,partner_id=i,amount_usd=10,exchange_rate=10.9,local_amount=109,
            local_currency='TJS',status='pending',payment_method='bank',account_details='QA account <img src=x onerror=alert(1)>') for i in (1,2)])
        await db.flush()
        db.add(AdminPwaPaymentReview(id='00000000-0000-0000-0000-000000000001',step_up_id='00000000-0000-0000-0000-000000000002',payment_id=999,actor_user_id=101,target_user_id=1,action='payments.review',decision='approve',payload_hash='0'*64,payload_json='{}',status='applied'))
        await db.flush()
        db.add(AdminPwaPaymentOutbox(review_id='00000000-0000-0000-0000-000000000001',status='uncertain',effects_json='{}',attempted_at=datetime.now(timezone.utc)))
        await db.commit()
    app = FastAPI()
    common = dict(settings_obj=fixture.settings, session_factory=fixture.sessions)
    for factory in (create_admin_pwa_bootstrap_router, create_admin_pwa_read_router,
                    create_admin_pwa_passkey_login_router, create_admin_pwa_step_up_router, create_admin_pwa_settings_router,
                    create_admin_pwa_subscription_prices_router, create_admin_pwa_marketing_router,
                    create_admin_pwa_campaigns_router,create_admin_pwa_outbound_router,
                    create_admin_pwa_course_access_router, create_admin_pwa_hsk30_settings_router,create_admin_pwa_limits_router,
                    create_admin_pwa_user_management_router,create_admin_pwa_channels_router,
                    create_admin_pwa_portfolio_router,create_admin_pwa_notifications_router,create_admin_pwa_partners_router,create_admin_pwa_partner_payouts_router,create_admin_pwa_payment_reconciliation_router):
        app.include_router(factory(**common))
    qr_bot = BrowserQrBot()
    app.include_router(create_admin_pwa_payment_qr_router(
        **common, bot_client=qr_bot,
    ))
    calls, errors = [], []
    qr_trace = deque(maxlen=12)
    qr_trace_paths = {
        "/api/admin/v1/payment-qr/read", "/api/admin/v1/payment-qr/prepare",
        "/api/admin/v1/payment-qr/media/save", "/api/admin/v1/auth/step-up/options",
        "/api/admin/v1/auth/step-up/verify",
    }
    drop_save = False
    fail_trial_read = False
    fail_fx_read = False
    fail_contact_read = False

    async def audit_count():
        async with fixture.sessions() as db:
            return await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit))

    async def serve(route):
        nonlocal drop_save, fail_trial_read, fail_fx_read, fail_contact_read
        request = route.request
        assert request.url.startswith(ORIGIN + "/"), request.url
        path = request.url.removeprefix(ORIGIN)
        if path == "/admin/sw.js":
            await route.abort()
            return
        try:body = request.post_data_json if request.method == "POST" else None
        except Exception:body = None
        calls.append((path, body))
        if path == "/api/admin/v1/limits/read" and (body or {}).get("kind") == "trial_risk" and fail_trial_read:
            fail_trial_read = False
            await route.fulfill(status=503, json={"ok": False, "error": "synthetic_unavailable"})
            return
        if path=="/api/admin/v1/subscription-prices/read" and (body or {}).get("kind")=="fx" and fail_fx_read:
            fail_fx_read=False
            await route.fulfill(status=503,json={"ok":False,"error":"synthetic_unavailable"})
            return
        if path == "/api/admin/v1/settings/read" and fail_contact_read:
            fail_contact_read = False
            await route.fulfill(status=503, json={"ok": False, "error": "synthetic_unavailable"})
            return
        if path == "/api/admin/v1/statistics":
            await route.fulfill(status=200, json={"ok": True, "available": False})
            return
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
            response = await client.request(request.method, path, headers=await request.all_headers(),
                                            content=request.post_data_buffer)
        if path in qr_trace_paths:
            # The real response may explain a failed save even when the UI
            # subsequently shows only the result of its authoritative read.
            try:
                payload = response.json()
            except ValueError:
                payload = {}
            qr = payload.get("qr") or payload.get("current") or {}
            qr_trace.append((path, response.status_code, payload.get("error"),
                             qr.get("scope"), qr.get("amount"), qr.get("qr_set")))
        if drop_save and path.endswith("/save"):
            assert response.status_code == 200, response.text
            drop_save = False
            await route.abort()
            return
        headers = dict(response.headers)
        headers.pop("content-length", None)
        cookies=response.headers.get_list("set-cookie")
        if cookies:headers["set-cookie"]="\n".join(cookies)
        await route.fulfill(status=response.status_code, headers=headers, body=response.content)

    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            try:
                context = await browser.new_context(viewport={"width": 1440, "height": 1000}, service_workers="block")
                await context.route("**/*", serve)
                page = await context.new_page()
                await install_step_up_gate(page)
                page.on("pageerror", lambda error: errors.append(str(error)))
                await page.add_init_script("""window.cspFailures=[];window.webauthnErrors=[];
                  document.addEventListener('securitypolicyviolation',e=>window.cspFailures.push(e.violatedDirective));
                  const credentialGet=navigator.credentials.get.bind(navigator.credentials);
                  navigator.credentials.get=async options=>{try{return await credentialGet(options)}catch(error){
                    window.webauthnErrors.push({name:error.name,message:error.message});throw error;}};""")
                cdp = await context.new_cdp_session(page)
                await cdp.send("WebAuthn.enable")
                authenticator = await cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {
                    "protocol": "ctap2", "transport": "internal", "hasResidentKey": True,
                    "hasUserVerification": True, "isUserVerified": True, "automaticPresenceSimulation": True}})
                b64 = lambda data: base64.b64encode(data).decode()
                await cdp.send("WebAuthn.addCredential", {"authenticatorId": authenticator["authenticatorId"], "credential": {
                    "credentialId": b64(CRED_ID), "isResidentCredential": True, "rpId": "hskai.app",
                    "privateKey": b64(fixture.key.private_bytes(serialization.Encoding.DER,
                        serialization.PrivateFormat.PKCS8, serialization.NoEncryption())),
                    "userHandle": b64(HANDLE), "signCount": 0, "userName": "settings-qa"}})

                async def close_or_wait():
                    # A verified write now shows a short drawn check and
                    # auto-dismisses; ordinary editors still close via X.
                    overlay=page.locator('#overlay')
                    if not await overlay.count():
                        return
                    if await page.locator('.save-success-drawer').count():
                        await expect(overlay).to_have_count(0, timeout=6500)
                    else:
                        await page.locator('.drawer-close').click()

                async def navigate(route_name, width):
                    if width == 390:
                        if route_name=="payments":
                            await page.locator('.mobile-tabs [data-route="payments"]').click()
                        else:
                            await page.locator('[data-action="more"]').click()
                            await page.locator(f'.more-sheet-list [data-route="{route_name}"]').click()
                    else:
                        await page.locator(f'.nav [data-route="{route_name}"]').click()
                    await expect(page.locator(".course-dashboard" if route_name=="course" else ".finance-page" if route_name=="payments" else ".management-page")).to_be_visible()

                async def begin_management():
                    label=await page.locator('[data-action="managementPrepare"]').inner_text()
                    assert label not in await page.evaluate("() => Object.values(window.HSKAI_ADMIN_I18N).flatMap(c=>[c.next,c.confirmPasskey])")
                    await page.locator('[data-action="managementPrepare"]').click()
                    await wait_step_up(page)

                async def prepare_and_save(language, label=None):
                    # Native-cancel scenarios now create real pending proofs.
                    # Retire earlier independent scenarios from the quota window;
                    # dedicated server tests exercise that quota itself.
                    async with fixture.sessions() as db:
                        await db.execute(update(AdminPwaStepUp).values(
                            created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                        await db.commit()
                    before = await audit_count()
                    ceremonies = len([path for path, _ in calls if path.endswith("step-up/options")])
                    await begin_management()
                    assert await audit_count() == before
                    assert len([path for path, _ in calls if path.endswith("step-up/options")]) == ceremonies + 1
                    if label:
                        await page.screenshot(path=str(output / label))
                    await finish_step_up(page)
                    expected = json.loads((ROOT / f"localization/ui/{language}/miniapp.json").read_text())["messages"]["ui.admin_pwa.changesSaved"]
                    try:
                        await expect(page.locator("#drawerTitle")).to_have_text(expected, timeout=15000)
                    except AssertionError as exc:
                        await page.screenshot(path=str(output / f"failed-{label or 'command'}.png"))
                        recent_paths=[path for path,_ in calls[-8:]]
                        raise AssertionError(
                            f"{label or 'command'} did not save; drawer="
                            f"{await page.locator('#drawerContent').inner_text()} calls={recent_paths} "
                            f"errors={errors[-8:]} webauthn={await page.evaluate('window.webauthnErrors')}"
                        ) from exc
                    assert await audit_count() == before + 1
                    await close_or_wait()

                async def verify_trial_risk():
                    nonlocal fail_trial_read
                    options_path="/api/admin/v1/auth/step-up/options"
                    bound_read={"kind":"trial_risk","days":7,"limit":20}
                    risk_reads=lambda:[body for path,body in calls
                        if path=="/api/admin/v1/limits/read" and (body or {}).get("kind")=="trial_risk"]
                    baseline_audits=await audit_count()
                    await page.set_viewport_size({"width":1280,"height":844})
                    if not await page.locator(".course-dashboard").count():
                        await navigate("course",1280)
                    await page.locator('[data-course-tab="tracks"]').click()
                    reads_before=len(risk_reads())
                    await page.locator('[data-course-tab="access"]').click()
                    await expect(page.locator('#courseLimitPlan')).to_be_visible()
                    assert len(risk_reads())==reads_before
                    fail_trial_read=True
                    await page.locator('[data-course-tab="trial"]').click()
                    await expect(page.locator('#courseTrialRisk')).to_contain_text("Синовлар рўйхатини юклаб бўлмади.")
                    assert len(risk_reads())==reads_before+1
                    await page.locator('#courseTrialRisk [data-action="trialRiskRefresh"]').click()
                    await expect(page.locator('#courseTrialRisk')).to_contain_text("Хавф белгиси қайд этилмаган.")
                    assert len(risk_reads())==reads_before+2

                    now=datetime.now(timezone.utc)
                    first,second,inactive,stale=6101,6102,6103,6104
                    async with fixture.sessions() as db:
                        db.add_all(User(id=user_id,telegram_id=None,trial_used=True,language="uz",
                            pro_trial_started_at=now-timedelta(days=2),
                            pro_trial_ends_at=now+timedelta(days=-1 if user_id==inactive else 5),
                            status="active" if user_id==first else "free",
                            payment_status="approved" if user_id==first else None,
                            start_date=now-timedelta(days=2) if user_id==first else None,
                            end_date=now+timedelta(days=20) if user_id==first else None)
                            for user_id in (first,second,inactive,stale))
                        await db.flush()
                        db.add_all(TrialRiskEvent(user_id=user_id,telegram_id=9898760000+user_id,
                            client="pwa" if offset!=1 else "android",source="local_only",
                            account_age_minutes=9+offset,prior_device_trial_users=2 if offset==0 else 0,
                            prior_ip_trial_users_24h=2 if offset==1 else 0,ip_hash="b"*64,
                            installation_key_hash="a"*64 if offset==0 else None,
                            created_at=now-timedelta(minutes=offset))
                            for offset,user_id in enumerate((first,second,inactive,stale)))
                        await db.commit()

                    # The risk request updates only its section, never clears an
                    # unsaved global duration or sends a global limits change.
                    await page.locator('#courseTrialDays').fill("11")
                    await page.locator('[data-course-tab="access"]').click()
                    await page.locator('[data-course-tab="trial"]').click()
                    panel=page.locator('#courseTrialRisk')
                    await expect(panel.locator('[data-trial-risk-row]')).to_have_count(4)
                    await expect(page.locator('#courseTrialDays')).to_have_value("11")
                    assert len(risk_reads())==reads_before+3
                    row=lambda user_id:panel.locator('[data-trial-risk-row]').filter(has_text=f"#{user_id}")
                    await expect(row(first)).to_contain_text("Аккаунт ёши: 9 дақиқа")
                    await expect(row(first)).to_contain_text("Қурилмада аввал синаган аккаунтлар: 2")
                    await expect(row(first)).to_contain_text("Бир қурилмада такрорий синов")
                    await expect(row(second)).to_contain_text("24 соатда бир тармоқдан бир нечта синов")
                    await expect(row(inactive)).to_contain_text("Қурилмада аввал синаган аккаунтлар: Номаълум")
                    panel_text=await panel.inner_text()
                    assert "a"*64 not in panel_text and "b"*64 not in panel_text and "989876" not in panel_text

                    await row(inactive).click()
                    await expect(page.locator('#drawerTitle')).to_have_text("Синов тафсилотлари")
                    await expect(page.locator('#drawerContent')).to_contain_text("Фаол синов йўқ")
                    await expect(page.locator('#drawerFoot [data-action="managementPrepare"]')).to_have_count(0)
                    await close_or_wait()

                    for width,user_id in ((1280,first),(390,second)):
                        await page.set_viewport_size({"width":width,"height":844})
                        await row(user_id).scroll_into_view_if_needed()
                        await page.screenshot(path=str(output/f"trial-risk-list-{width}.png"))
                        await row(user_id).click()
                        await expect(page.locator('#overlay .drawer')).to_have_count(1)
                        await expect(page.locator('#drawerContent')).to_contain_text(f"#{user_id}")
                        button=page.locator('#drawerFoot [data-action="managementPrepare"]')
                        await expect(button).to_have_text("Синовни ёпиш")
                        await expect(button).to_have_class("btn danger")
                        await expect(button).to_be_disabled()
                        before_calls=len(calls)
                        before_reads=len(risk_reads())
                        before_audits=await audit_count()
                        reason=page.locator("#trialRiskReason")
                        await expect(reason).to_have_attribute("maxlength","200")
                        await reason.fill("    ")
                        await expect(button).to_be_disabled()
                        assert not [path for path,_ in calls[before_calls:] if path in (
                            options_path,"/api/admin/v1/limits/prepare","/api/admin/v1/limits/save")]
                        await reason.fill("  Қайд этилган белгилар текширилди.  ")
                        await expect(button).to_be_enabled()
                        assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                        await page.screenshot(path=str(output/f"trial-risk-editor-{width}.png"))
                        async with fixture.sessions() as db:
                            await db.execute(update(AdminPwaStepUp).values(created_at=now-timedelta(minutes=11)))
                            await db.commit()
                        await begin_management()
                        await expect(page.locator("#overlay .drawer")).to_have_count(1)
                        assert await audit_count()==before_audits
                        signed=[body for path,body in calls[before_calls:] if path==options_path]
                        assert len(signed)==1
                        assert signed[0]["action"]=="limits.update" and signed[0]["target"]==f"trial-user-{user_id}"
                        assert signed[0]["payload"]["user_id"]==user_id
                        assert signed[0]["payload"]["reason"]=="Қайд этилган белгилар текширилди."
                        assert not [path for path,_ in calls[before_calls:] if path=="/api/admin/v1/limits/save"]
                        await finish_step_up(page)
                        await expect(page.locator("#drawerTitle")).to_have_text("Синов ёпилди")
                        await expect(page.locator("#overlay")).to_have_count(0,timeout=6500)
                        await expect(row(user_id)).to_contain_text("Фаол синов йўқ")
                        await expect(page.locator("#courseTrialDays")).to_have_value("11")
                        assert await audit_count()==before_audits+1 and len(risk_reads())==before_reads+1
                        assert len([path for path,_ in calls[before_calls:] if path=="/api/admin/v1/limits/save"])==1
                        async with fixture.sessions() as db:
                            target=await db.get(User,user_id)
                            paid=await db.get(User,first)
                            untouched=await db.get(User,stale)
                            assert target.pro_trial_revoked_at is not None and target.trial_used is True
                            assert paid.status=="active" and paid.payment_status=="approved"
                            assert paid.end_date.replace(tzinfo=timezone.utc)==now+timedelta(days=20)
                            assert untouched.pro_trial_revoked_at is None

                    # A reread after the selected trial expires never opens
                    # another modal or sends a second revoke automatically.
                    await row(stale).click()
                    await page.locator("#trialRiskReason").fill("Синовни қайта текшириш")
                    async with fixture.sessions() as db:
                        (await db.get(User,stale)).pro_trial_ends_at=now-timedelta(hours=1)
                        await db.commit()
                    cursor=len(calls)
                    await page.locator('#drawerFoot [data-action="managementPrepare"]').click()
                    await expect(page.locator("#drawerContent")).to_contain_text("Фаол синов йўқ")
                    assert not any(path==options_path or path=="/api/admin/v1/limits/save" for path,_ in calls[cursor:])
                    before_reads=len(risk_reads())
                    await page.locator('#drawerFoot [data-action="trialRiskRefresh"]').click()
                    await expect(row(stale)).to_contain_text("Фаол синов йўқ")
                    assert len(risk_reads())==before_reads+1
                    assert risk_reads()[reads_before:]==[bound_read]*6
                    assert await audit_count()==baseline_audits+2
                    assert not errors,errors
                    print("Trial risk: one on-demand panel and one signed drawer at 390/1280; age, reasons, device evidence, retry, stale, no global or paid-entitlement change.",flush=True)

                async def verify_partner_rates():
                    settings_read=lambda:[body for path,body in calls if path=="/api/admin/v1/partners/read"
                                          and (body or {}).get("kind")=="settings"]
                    options_path="/api/admin/v1/auth/step-up/options"
                    baseline=len(settings_read())
                    baseline_audits=await audit_count()
                    async with fixture.sessions() as db:
                        before_jobs=await db.scalar(select(func.count()).select_from(AdminPwaOutboundJob))
                    open_rates=page.locator('#overlay .drawer-top [data-action="partnerRates"]')
                    save=page.locator('#drawerFoot [data-action="managementPrepare"]')
                    for index,(width,key,new_value) in enumerate((
                            (1280,'usd_tjs_rate','10.9012'),(390,'usd_cny_rate','6.8011'))):
                        await page.set_viewport_size({"width":width,"height":844})
                        await navigate('marketing',width)
                        await page.locator('[data-action="partnerList"]').click()
                        await expect(open_rates).to_have_text("Ставкалар")
                        assert await open_rates.evaluate("button=>button.getBoundingClientRect().height>=44")
                        assert len(settings_read())==baseline+index
                        await open_rates.click()
                        await expect(page.locator('#drawerTitle')).to_have_text("Ҳамкорлик ставкалари")
                        await expect(page.locator('#overlay .drawer')).to_have_count(1)
                        await expect(page.locator('#managementForm .input')).to_have_count(7)
                        assert len(settings_read())==baseline+index+1
                        await expect(save).to_be_disabled()
                        mode=page.locator("#partnerRate-commission_mode")
                        await mode.select_option("fixed")
                        await expect(save).to_be_enabled()
                        await mode.select_option("percent")
                        await expect(save).to_be_disabled()

                        min_amount=page.locator("#partnerRate-min_payout_usd")
                        await min_amount.fill("0")
                        await expect(save).to_be_disabled()
                        await expect(min_amount).to_have_attribute("aria-invalid","true")
                        await expect(page.locator("#partnerRatesValidation")).to_contain_text("нолдан катта")
                        await min_amount.fill("5.0")
                        await expect(page.locator("#partnerRatesValidation")).to_be_hidden()
                        await expect(save).to_be_disabled()  # Formatting-only edit is not a write.
                        rate=page.locator("#partnerRate-"+key)
                        old=await rate.input_value()
                        await rate.fill(old+",01")
                        await expect(save).to_be_disabled()
                        await expect(page.locator("#partnerRatesValidation")).to_be_visible()
                        await rate.fill(new_value.replace(".",","))
                        await expect(save).to_be_enabled()
                        await expect(page.locator("#partnerRatesValidation")).to_be_hidden()
                        assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                        y=await page.evaluate("""() => ["commission_percent","commission_fixed_usd"]
                          .map(key=>document.getElementById("partnerRate-"+key).getBoundingClientRect().top)""")
                        assert abs(y[0]-y[1])<1
                        if width==390:
                            await page.set_viewport_size({"width":320,"height":700})
                            assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                            await page.set_viewport_size({"width":390,"height":844})
                        await page.screenshot(path=str(output/f"partner-rates-editor-{width}.png"))

                        cursor=len(calls)
                        await prepare_and_save('uz',f"partner-rates-sign-{width}.png")
                        await expect(page.locator('#overlay')).to_have_count(0)
                        steps=[body for path,body in calls[cursor:] if path==options_path]
                        assert len(steps)==1 and steps[0]["action"]=="partners.update" and steps[0]["target"]=="settings"
                        assert steps[0]["payload"]["settings"][key]==new_value
                        assert len([p for p,_ in calls[cursor:] if p=="/api/admin/v1/partners/save"])==1
                        async with fixture.sessions() as db:
                            service=PartnerService(db)
                            assert await service.get_usdt_tjs_rate()==Decimal('10.9012')
                            assert await service.get_usd_cny_rate()==Decimal(new_value if index else '6.8000')
                            assert await service.get_min_payout_usd()==Decimal('5.00')

                    # Real legacy setter wins if it changes the already-open
                    # editor's snapshot. Read Current reloads, it never retries.
                    await page.locator('[data-action="partnerList"]').click()
                    await open_rates.click()
                    await expect(page.locator("#partnerRate-commission_fixed_usd")).to_have_value("1.00")
                    await page.locator("#partnerRate-commission_fixed_usd").fill("2.00")
                    async with fixture.sessions() as legacy:
                        await PartnerService(legacy).set_usd_cny_rate(Decimal("7.1200"))
                        await legacy.commit()
                    before=len(calls)
                    await save.click()
                    await expect(page.locator('#drawerFoot [data-action="partnerRates"]')).to_be_visible()
                    assert not [path for path,_ in calls[before:] if path in (options_path,"/api/admin/v1/partners/save")]
                    await page.locator('#drawerFoot [data-action="partnerRates"]').click()
                    await expect(page.locator("#partnerRate-usd_cny_rate")).to_have_value("7.1200")
                    await expect(save).to_be_disabled()
                    await close_or_wait()
                    assert len(settings_read())==baseline+4
                    assert settings_read()[baseline:]==[{"kind":"settings"}]*4
                    assert await audit_count()==baseline_audits+2
                    async with fixture.sessions() as db:
                        assert await PartnerService(db).get_commission_usd()==Decimal('1.00')
                        assert await db.scalar(select(func.count()).select_from(AdminPwaOutboundJob))==before_jobs
                    assert not errors, errors
                    assert not await page.evaluate("window.cspFailures"), await page.evaluate("window.cspFailures")
                    print("Partner rates: existing header and one seven-field signed drawer at 390/1280; true dirty state, precision/positive bounds, lazy read and legacy stale reload verified.",flush=True)

                async def verify_fx():
                    nonlocal fail_fx_read
                    observed=lambda:[body for path,body in calls if path=="/api/admin/v1/subscription-prices/read"
                                      and (body or {}).get("kind")=="fx"]
                    paths=("/api/admin/v1/auth/step-up/options","/api/admin/v1/subscription-prices/save")
                    before_calls=len(observed())
                    before_audit=await audit_count()
                    sample_count=len(fx_samples)
                    save=page.locator('#drawerFoot [data-action="managementPrepare"]')
                    fx=page.locator('[data-action="subscriptionFx"]')
                    await page.set_viewport_size({"width":1280,"height":844})
                    await navigate('payments',1280)
                    await expect(fx).to_have_count(0)
                    await page.locator('[data-finance-tab="prices"]').click()
                    await expect(page.locator('[data-price-target]')).to_have_count(9)
                    assert len(observed())==before_calls
                    fail_fx_read=True
                    await fx.click()
                    await expect(page.locator('#drawerFoot [data-action="subscriptionFx"]')).to_be_visible()
                    await page.locator('#drawerFoot [data-action="subscriptionFx"]').click()
                    await expect(page.locator('#drawerTitle')).to_have_text('Валюта курси')
                    await expect(page.locator('#fxRate')).to_have_value('9.2464')
                    await expect(page.locator('#fxSourceNow')).to_have_text('Захира курс')
                    assert len(observed())==before_calls+2 and len(fx_samples)==sample_count
                    await expect(save).to_be_disabled()
                    await page.locator('#fxCode').select_option('cny')
                    await expect(page.locator('#fxRate')).to_have_value('6.8000')
                    await expect(save).to_be_disabled()
                    await page.locator('#fxRate').fill('6,8')
                    await expect(save).to_be_disabled()
                    await page.locator('#fxRate').fill('0')
                    await expect(save).to_be_disabled()
                    await expect(page.locator('#fxRateValidation')).to_be_visible()
                    await page.locator('#fxRate').fill('6,8012')
                    await expect(save).to_be_enabled()
                    await expect(page.locator('#fxAuto')).to_be_disabled()
                    await page.screenshot(path=str(output/'fx-editor-1280.png'))
                    offset=len(calls)
                    await prepare_and_save('uz')
                    await expect(page.locator('#overlay')).to_have_count(0)
                    sent=[body for path,body in calls[offset:] if path==paths[0]]
                    assert len(sent)==1 and sent[0]["target"]=="fx-rate-cny"
                    assert sent[0]["payload"]["rate"]=="6.8012"
                    assert sum(path==paths[1] for path,_ in calls[offset:])==1

                    await page.set_viewport_size({"width":390,"height":844})
                    await fx.click()
                    await expect(page.locator('#fxRate')).to_have_value('9.2464')
                    await page.locator('#fxCode').select_option('cny')
                    await expect(page.locator('#fxSourceNow')).to_have_text('Қўлда')
                    await expect(page.locator('#fxRate')).to_have_value('6.8012')
                    await page.locator('#fxAuto').check()
                    await expect(page.locator('#fxRate')).to_be_disabled()
                    await expect(save).to_be_enabled()
                    await page.screenshot(path=str(output/'fx-editor-390.png'))
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    offset=len(calls)
                    await prepare_and_save('uz')
                    await expect(page.locator('#overlay')).to_have_count(0)
                    sent=[body for path,body in calls[offset:] if path==paths[0]]
                    assert len(sent)==1 and sent[0]["target"]=="fx-auto" and sent[0]["payload"]["enabled"] is True
                    assert sum(path==paths[1] for path,_ in calls[offset:])==1
                    assert len(fx_samples)==sample_count
                    await fx.click()
                    await expect(page.locator('#fxSourceNow')).to_have_text('Автоматик')
                    await expect(page.locator('#fxValueNow')).to_have_text('1 USD = 9.4200 TJS')
                    await page.locator('#fxCode').select_option('cny')
                    await expect(page.locator('#fxSourceNow')).to_have_text('Захира курс')
                    await expect(page.locator('#fxValueNow')).to_have_text('1 USD = 6.8000 CNY')
                    await expect(page.locator('#fxRate')).to_have_value('6.8012')
                    assert len(fx_samples)==sample_count+1
                    await page.set_viewport_size({"width":320,"height":700})
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.set_viewport_size({"width":390,"height":844})
                    await close_or_wait()
                    fx_market["available"]=False
                    try:
                        await fx.click()
                        await expect(page.locator('#fxSourceNow')).to_have_text('Захира курс')
                        await page.locator('#fxCode').select_option('cny')
                        await expect(page.locator('#fxValueNow')).to_have_text('1 USD = 6.8012 CNY')
                        assert len(fx_samples)==sample_count+2
                        await close_or_wait()
                    finally:
                        fx_market["available"]=True
                    assert observed()[before_calls:]==[{"kind":"fx","observe":True}]*5
                    assert await audit_count()==before_audit+2
                    assert not errors,errors
                    print("FX: one Prices drawer, 1280/390/320; signed exact mode and rate, real SQL, lazy/fallback and retry, no provider call on auto off.",flush=True)

                async def verify_ledger_adjustments():
                    booked=datetime.now(timezone.utc)-timedelta(days=34)
                    async with fixture.sessions() as db:
                        db.add_all([PortfolioTransaction(id=870,transaction_type='expense',source='manual_expense',
                            amount_usd=20,original_amount=20,original_currency='USD',created_at=booked,
                            note='Synthetic marketing ledger item'),PortfolioTransaction(id=871,
                            transaction_type='profit',source='subscription_profit',amount_usd=45,original_amount=45,
                            original_currency='USD',payment_id=999,created_at=booked,note='Synthetic provider ledger item')])
                        await db.commit()
                    async def effective(id):
                        async with fixture.sessions() as db:
                            row=await db.get(PortfolioTransaction,id)
                            return row.created_at.replace(tzinfo=timezone.utc),row.amount_usd
                    opts=lambda offset:[body for path,body in calls[offset:] if path=="/api/admin/v1/auth/step-up/options"]
                    before=await audit_count()
                    save=page.locator('#drawerFoot [data-action="managementPrepare"]')
                    await page.set_viewport_size({"width":1280,"height":844})
                    await navigate('payments',1280)
                    await page.locator('[data-finance-tab="portfolio"]').click()
                    # §9.4: read-only economics above the ledger; every line labelled.
                    uz=await page.evaluate('() => window.HSKAI_ADMIN_I18N.uz')
                    panels=page.locator('.economics-panel')
                    await expect(panels).to_have_count(4)
                    await expect(panels.nth(0).locator('h2')).to_have_text(uz['economicsCashFlow']+' · '+uz['monthly'])
                    await expect(panels.nth(0).locator('thead th')).to_have_text([uz['economicsCurrency'],uz['economicsReceipts'],
                        uz['economicsExpenses'],uz['economicsPartnerPayouts'],uz['economicsNet']])
                    await expect(panels.nth(0)).to_contain_text(uz['economicsAiEstimate'])
                    await expect(panels.nth(0)).to_contain_text(uz['economicsNotRecorded'])
                    await expect(panels.nth(1).locator('h2')).to_have_text(uz['economicsProfitability'])
                    await expect(panels.nth(2)).to_contain_text(uz['economicsCostPerCustomer'])
                    await expect(panels.nth(3).locator('tbody tr')).to_have_count(3)
                    assert [b for p,b in calls if p=='/api/admin/v1/economics/read'][-1]=={'days':30}
                    await page.screenshot(path=str(output/'economics-1280.png'),full_page=True)
                    provider=page.locator('[data-ledger-entry="871"]')
                    await expect(provider).to_contain_text('Обунанинг ўзгармас ёзуви')
                    await provider.click()
                    await expect(page.locator('#ledgerEntryState')).to_have_text('Обунанинг ўзгармас ёзуви')
                    await expect(save).to_have_count(0)
                    await close_or_wait()

                    await page.locator('[data-ledger-entry="870"]').click()
                    await expect(page.locator('#portfolioAmount')).to_have_value('20.0')
                    await expect(save).to_be_disabled()
                    await page.locator('#portfolioAmount').fill('20.00')
                    await expect(save).to_be_disabled()
                    await page.locator('#portfolioAmount').fill('12.00')
                    # §9.3: an expense needs its category; a legacy row has none, so save waits for it.
                    await expect(page.locator('#portfolioCategoryField')).to_be_visible()
                    await expect(save).to_be_disabled()
                    await page.locator('#portfolioCategory').select_option('fixed')
                    await expect(save).to_be_enabled()
                    await page.screenshot(path=str(output/'ledger-correct-1280.png'))
                    offset=len(calls)
                    await prepare_and_save('uz')
                    await expect(page.locator('#overlay')).to_have_count(0)
                    shot=opts(offset)
                    assert len(shot)==1 and shot[0]["target"]=="manual-correction-870"
                    assert shot[0]["payload"]["kind"]=="correct" and shot[0]["payload"]["replacement"]["amount_minor"]==1200
                    assert shot[0]["payload"]["replacement"]["category"]=="fixed"
                    async with fixture.sessions() as db:
                        audit=await db.scalar(select(AdminPwaCommandAudit).where(
                            AdminPwaCommandAudit.target=="manual-correction-870"))
                        ids=json.loads(audit.result_json)
                    assert await effective(ids["reversal_id"])==(booked,-20)
                    assert await effective(ids["replacement_id"])==(booked,12)
                    await expect(page.locator('[data-ledger-entry="870"]')).to_contain_text('Асл ёзув сақланган')
                    await expect(page.locator(f'[data-ledger-entry="{ids["reversal_id"]}"]')).to_contain_text('Тескари ёзув')
                    async with fixture.sessions() as db:
                        categories=((await db.get(PortfolioTransaction,ids["replacement_id"])).expense_category,
                                    (await db.get(PortfolioTransaction,ids["reversal_id"])).expense_category)
                    assert categories==('fixed',None), categories
                    await page.locator('[data-ledger-entry="870"]').click()
                    await expect(save).to_have_count(0)
                    await close_or_wait()

                    # §9.3: non-cash owner time for this week, through the same signed command.
                    await page.locator('[data-action="ownerTimeEditor"]').click()
                    await page.locator('#ownerTimeHours').fill('12.5')
                    await page.locator('#ownerTimeValue').fill('40')
                    await page.locator('#ownerTimeCurrency').select_option('TJS')
                    offset=len(calls)
                    await prepare_and_save('uz')
                    await expect(page.locator('#overlay')).to_have_count(0)
                    shot=opts(offset)
                    assert len(shot)==1 and shot[0]["target"]=="owner_time", shot
                    assert (shot[0]["payload"]["hours_centi"],shot[0]["payload"]["hourly_minor"],shot[0]["payload"]["currency"])==(1250,4000,'TJS')
                    async with fixture.sessions() as db:
                        time_row=await db.scalar(select(PortfolioTransaction).where(PortfolioTransaction.source=='owner_time'))
                    assert time_row.transaction_type=='time' and float(time_row.hours)==12.5
                    profit=page.locator('.economics-panel').filter(has_text=uz['economicsProfitability'])
                    await expect(profit).to_contain_text(uz['economicsOwnerHours'])
                    await expect(profit).to_contain_text('12.50 · 500.00 TJS')
                    await page.screenshot(path=str(output/'economics-time-1280.png'),full_page=True)
                    # §9.4: the same figures as a file through the shared download menu.
                    await page.locator('[data-menu-toggle=economicsExportMenu]').click()
                    async with page.expect_download() as downloaded:
                        await page.locator('[data-economics-export=csv]').click()
                    exported=(await (await downloaded.value).path()).read_text(encoding='utf-8').splitlines()
                    assert (await downloaded.value).suggested_filename=='hskai-economics-30d.csv'
                    assert exported[0]=='metric,value' and 'period.owner_time.hours,12.50' in exported, exported[:5]
                    assert [b for p,b in calls if p=='/api/admin/v1/economics/export'][-1]=={'days':30,'format':'csv'}
                    await page.locator('[data-menu-toggle=economicsExportMenu]').click()
                    async with page.expect_download() as downloaded:
                        await page.locator('[data-economics-export=json]').click()
                    exported=json.loads((await (await downloaded.value).path()).read_text())
                    assert exported['days']==30 and exported['period']['owner_time']['hours']=='12.50'

                    await page.set_viewport_size({"width":390,"height":844})
                    replacement=ids["replacement_id"]
                    await page.locator(f'[data-ledger-entry="{replacement}"]').click()
                    await page.locator('#ledgerOperation').select_option('reverse')
                    await expect(page.locator('#ledgerReplacement')).to_be_hidden()
                    await expect(page.locator('#ledgerReverseHint')).to_contain_text('Тарих ўчмайди')
                    await expect(save).to_have_text('Ёзувни бекор қилиш')
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.set_viewport_size({"width":320,"height":680})
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.set_viewport_size({"width":390,"height":844})
                    await page.screenshot(path=str(output/'ledger-reverse-390.png'))
                    offset=len(calls)
                    await prepare_and_save('uz')
                    await expect(page.locator('#overlay')).to_have_count(0)
                    shot=opts(offset)
                    assert len(shot)==1 and shot[0]["target"]==f"manual-correction-{replacement}"
                    assert shot[0]["payload"]["kind"]=="reverse" and shot[0]["payload"]["replacement"] is None
                    await expect(page.locator(f'[data-ledger-entry="{replacement}"]')).to_contain_text('Асл ёзув сақланган')
                    assert await effective(870)==(booked,20)
                    assert await effective(871)==(booked,45)
                    assert await effective(replacement)==(booked,12)
                    # Correction, owner time and reversal: three signed commands.
                    assert await audit_count()==before+3
                    async with fixture.sessions() as db:
                        undo=await db.scalar(select(PortfolioTransaction).where(PortfolioTransaction.source=='manual_expense',PortfolioTransaction.amount_usd<0)
                            .order_by(PortfolioTransaction.id.desc()))
                    assert undo.expense_category=='fixed', undo.expense_category
                    assert not errors,errors
                    assert not await page.evaluate("window.cspFailures")
                    print("Ledger: one drawer at 1280/390/320; native signed correction and reversal, provider/original read-only and same booked date preserved.",flush=True)

                async def verify_profile_header():
                    now=datetime.now(timezone.utc)
                    async with fixture.sessions() as db:
                        user=await db.get(User,2)
                        user.created_at=now-timedelta(days=2)
                        user.full_name="Азиза Нурова"
                        user.username="qa_profile_user"
                        db.add(CourseMiniAppProfile(user_id=2,current_streak=4,longest_streak=4,
                            last_activity_date=now.date()))
                        db.add(DesktopDevice(id="profile-qa-android",user_id=2,platform="android",
                            app_version="qa",installation_key_hash="synthetic-profile-device",last_seen_at=now))
                        db.add(UserClientPresence(user_id=2,telegram_id=2002,platform="ios",
                            surface="telegram_miniapp",last_foreground_at=now))
                        await db.commit()
                    before=await audit_count()
                    for width in (1280,390,320):
                        await page.set_viewport_size({"width":width,"height":844})
                        nav=page.locator(('.nav' if width>760 else '.mobile-tabs')+' [data-route="users"]')
                        await nav.click()
                        await page.locator('[data-user-detail="2"]:visible').click()
                        header=page.locator('.user-profile-drawer .profile-overview')
                        await expect(header.get_by_role('heading',name='Азиза Нурова',exact=True)).to_be_visible()
                        await expect(header.locator('.profile-overview-identity p')).to_have_text('#2 · qa_profile_user')
                        await expect(header.locator('[data-profile-lifecycle]')).to_have_text('Янги')
                        await expect(header.locator('[data-profile-streak]')).to_have_text('Кетма-кет ўқиш: 4 кун')
                        await expect(header.locator('[data-profile-platforms]')).to_have_text(
                            'Платформалар: Android · Telegram Mini App')
                        action=header.get_by_role('button',name='Хабар юбориш',exact=True)
                        await expect(action).to_be_visible()
                        assert (await action.bounding_box())['height']>=44
                        await expect(page.locator('.user-profile-drawer [data-message-user]')).to_have_count(1)
                        await expect(page.locator('.profile-more-actions [data-message-user]')).to_have_count(0)
                        assert await header.evaluate('(el)=>el.scrollWidth<=el.clientWidth+1')
                        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                        if width!=320:
                            await page.screenshot(path=str(output/f'profile-header-{width}.png'))
                        # Opening the existing editor does not prepare, approve,
                        # queue or deliver a message.
                        offset=len(calls)
                        await action.click()
                        await expect(page.locator('#messageText')).to_be_visible()
                        await expect(page.locator('#managementForm .review-summary dd')).to_have_text('2')
                        assert not any('/messages/' in path or '/step-up/' in path for path,_ in calls[offset:])
                        await close_or_wait()
                    await page.locator('[data-user-detail="1"]:visible').click()
                    await expect(page.locator('[data-profile-platforms]')).to_have_text('Платформалар: Номаълум')
                    await expect(page.locator('[data-profile-streak]')).to_have_text('Кетма-кет ўқиш: 0 кун')
                    await close_or_wait()
                    assert await audit_count()==before
                    assert not errors,errors
                    assert not await page.evaluate("window.cspFailures")
                    print("Profile: 1280/390/320; verified lifecycle, local streak and platforms, one direct-editor entry, no delivery/audit.",flush=True)

                async def verify_help_contact_conflicts(*, isolate_lifecycle=False):
                    nonlocal drop_save,fail_contact_read
                    save=page.locator('#drawerFoot [data-action="managementPrepare"]')
                    field=page.locator('#settingValue')
                    reset=page.locator('#drawerFoot [data-setting-kind="help_contact"]')
                    comparison=page.locator('#managementForm .review-summary')
                    options=lambda:sum(path.endswith('step-up/options') for path,_ in calls)
                    writes=lambda:[body for path,body in calls if path=='/api/admin/v1/settings/save']
                    reads=lambda:sum(path=='/api/admin/v1/settings/read' for path,_ in calls)
                    async def stored():
                        async with fixture.sessions() as db:
                            return await BotSettingRepository(db).get(ADMIN_CONTACT_KEY)
                    async def concurrent(value):
                        async with fixture.sessions() as db:
                            await BotSettingRepository(db).set(ADMIN_CONTACT_KEY,value)
                            await db.commit()
                    async def start(width,value):
                        await page.set_viewport_size({'width':width,'height':844 if width==390 else 1000})
                        await navigate('system',width)
                        await expect(page.locator('[data-setting-kind="help_video"]')).to_have_count(0)
                        await page.locator('[data-setting-kind="help_contact"]').click()
                        await expect(save).to_be_disabled()
                        await field.fill(value)
                    async def retry_read(latest,proposed):
                        before=options(),len(writes()),await audit_count(),reads()
                        await reset.click()
                        await expect(comparison).to_contain_text(latest)
                        await expect(field).to_have_value(proposed)
                        await expect(page.get_by_text('Янги қиймат',exact=True)).to_be_visible()
                        assert (options(),len(writes()),await audit_count(),reads())==(*before[:3],before[3]+1)
                        assert await stored()==latest
                    async with fixture.sessions() as db:
                        await db.execute(update(AdminPwaStepUp).values(
                            created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                        await db.commit()
                    await concurrent('@initial_contact')
                    # The normal prepare detects that another editor changed
                    # the field before any native Passkey is requested.
                    await start(390,'@my_mobile_contact')
                    await concurrent('@other_mobile_contact')
                    baseline=options(),len(writes()),await audit_count()
                    await save.click()
                    await expect(page.locator('#drawerContent')).to_contain_text('@my_mobile_contact')
                    await expect(save).to_have_count(0)
                    assert (options(),len(writes()),await audit_count())==baseline
                    fail_contact_read=True
                    await reset.click()
                    await expect(page.locator('#drawerContent')).to_contain_text('@my_mobile_contact')
                    await expect(save).to_have_count(0)
                    await retry_read('@other_mobile_contact','@my_mobile_contact')
                    await expect(save).to_be_enabled()
                    await page.screenshot(path=str(output/'help-contact-conflict-390.png'))
                    assert not await page.evaluate("JSON.stringify(localStorage).includes('my_mobile_contact')||JSON.stringify(sessionStorage).includes('my_mobile_contact')")
                    await close_or_wait()
                    # Re-opening independently does not resurrect the closed
                    # draft. A second operator may change it after signing.
                    await start(1280,'@my_desktop_contact')
                    await begin_management()
                    await concurrent('@other_desktop_contact')
                    await finish_step_up(page)
                    await expect(page.locator('#drawerContent')).to_contain_text('@my_desktop_contact')
                    await expect(page.locator('.saved-animation')).to_have_count(0)
                    assert (options(),len(writes()),await audit_count())==(baseline[0]+1,baseline[1]+1,baseline[2])
                    failed_id=writes()[-1]['step_up_id']
                    async with fixture.sessions() as db:
                        assert (await db.get(AdminPwaStepUp,failed_id)).status=='verified'
                    await retry_read('@other_desktop_contact','@my_desktop_contact')
                    await expect(save).to_be_enabled()
                    await page.screenshot(path=str(output/'help-contact-conflict-1280.png'))
                    await begin_management();await finish_step_up(page)
                    await expect(page.locator('.saved-animation')).to_be_visible()
                    assert await stored()=='@my_desktop_contact' and await audit_count()==baseline[2]+1
                    assert options()==baseline[0]+2 and len(writes())==baseline[1]+2
                    assert writes()[-1]['step_up_id']!=failed_id
                    await close_or_wait()
                    # Identical newly saved text does not prove our previous
                    # operation succeeded and creates no fresh proof or write.
                    await start(390,'@matching_contact')
                    await concurrent('@matching_contact')
                    before=options(),len(writes()),await audit_count()
                    await save.click()
                    await retry_read('@matching_contact','@matching_contact')
                    await expect(save).to_be_disabled()
                    await expect(page.locator('.saved-animation')).to_have_count(0)
                    assert (options(),len(writes()),await audit_count())==before
                    await close_or_wait()
                    if not isolate_lifecycle:return
                    # This URL contains a private-looking value and cannot be
                    # carried by this allowlist, even though saving it is a
                    # separate existing Settings capability.
                    await start(390,'https://example.invalid/support?key=qa_unretained')
                    await concurrent('@latest_public_contact')
                    before=options(),len(writes()),await audit_count()
                    await save.click()
                    await expect(reset).to_be_visible()
                    assert 'qa_unretained' not in await page.content()
                    await reset.click()
                    await expect(field).to_have_value('@latest_public_contact')
                    await expect(comparison).to_have_count(0)
                    assert (options(),len(writes()),await audit_count())==before
                    await close_or_wait()
                    # Actual committed Save with a dropped HTTP response:
                    # no conflict recovery, no retry and no optimistic success.
                    await start(1280,'@lost_response_contact')
                    drop_save=True
                    before=options(),len(writes()),await audit_count()
                    await begin_management();await finish_step_up(page)
                    await expect(page.locator('#drawerContent')).to_contain_text('Натижа олинмади.')
                    await expect(page.locator('.saved-animation')).to_have_count(0)
                    await expect(save).to_have_count(0)
                    await reset.click()
                    await expect(field).to_have_value('@lost_response_contact')
                    await expect(comparison).to_have_count(0)
                    await expect(save).to_be_disabled()
                    assert (options(),len(writes()),await audit_count())==tuple(x+1 for x in before)
                    await close_or_wait()
                    # A 401 on explicit refresh purges the preserved contact
                    # instead of displaying it under stale authority.
                    await start(390,'@expire_my_contact')
                    await concurrent('@current_public_contact')
                    await save.click()
                    await expect(page.locator('#drawerContent')).to_contain_text('@expire_my_contact')
                    live_cookie=next(cookie['value'] for cookie in await context.cookies()
                        if cookie['name']=='__Host-hskai_admin')
                    async with fixture.sessions() as db:
                        sess=await db.scalar(select(AdminPwaSession).where(
                            AdminPwaSession.token_hash==hashlib.sha256(live_cookie.encode()).hexdigest()))
                        assert sess is not None
                        sess.revoked_at=datetime.now(timezone.utc)
                        await db.commit()
                    await reset.click()
                    await expect(page.locator('.auth-wrap')).to_contain_text('Сессия тугади.')
                    assert '@expire_my_contact' not in await page.content()
                    await expect(page.locator('#managementForm,.saved-animation')).to_have_count(0)
                    assert not errors,errors
                    assert not await page.evaluate("window.cspFailures")
                    print("Contact conflicts: actual prepare and signed CAS staleness (390/1280), failed refresh, fresh proof, same-value no-op, unsafe URL exclusion, lost ACK and 401 erase passed.",flush=True)

                await page.goto(ORIGIN + "/admin/")
                await page.wait_for_load_state("networkidle")
                await authenticate_fresh_launch(page)
                await expect(page.locator(".sidebar")).to_be_visible(timeout=20000)
                if contact_only:
                    # An existing record must not reintroduce the retired editor.
                    async with fixture.sessions() as db:
                        await BotSettingRepository(db).set("help_video_course_hsk_uz", "https://example.invalid/old-tutorial")
                        await db.commit()
                    await verify_help_contact_conflicts(isolate_lifecycle=True)
                    async with fixture.sessions() as db:
                        assert await BotSettingRepository(db).get("help_video_course_hsk_uz") == "https://example.invalid/old-tutorial"
                    return
                if profile_only:
                    await verify_profile_header()
                    return
                if ledger_only:
                    assert not any(path=="/api/admin/v1/portfolio/read" for path,_ in calls)
                    await verify_ledger_adjustments()
                    return
                if fx_only:
                    assert not any(path=="/api/admin/v1/subscription-prices/read" for path,_ in calls)
                    await verify_fx()
                    return
                if partner_rates_only:
                    assert not any(path=="/api/admin/v1/partners/read" for path,_ in calls)
                    await verify_partner_rates()
                    return
                if trial_risk_only:
                    assert not any(path=="/api/admin/v1/limits/read" for path,_ in calls)
                    await verify_trial_risk()
                    return
                if not media_only:
                    baseline=default_settings().public_payload()
                    baseline["placements"]["screen_center"]["clients"]=["pwa"]
                    async with fixture.sessions() as db:
                        await AdPlacementService(db).save_settings(baseline)
                        db.add(CourseAdView(level="hsk1",lesson_order=1,placement="lesson_end",
                                            client=None,completed=True))
                        await db.commit()
                    initial_audits=await audit_count()
                    initial_options=len([path for path,_ in calls if path.endswith("step-up/options")])

                    for width,placement in ((1280,"lesson_end"),(390,"screen_center")):
                        await page.set_viewport_size({"width":width,"height":844})
                        await navigate("marketing",width)
                        await expect(page.get_by_role("heading",name="Реклама жойлари")).to_be_visible()
                        await page.locator(f'.management-list [data-ad-placement="{placement}"]').click()
                        expected_title="Дарс якуни" if placement=="lesson_end" else "Экран маркази"
                        await expect(page.locator("#drawerTitle")).to_have_text(expected_title)
                        await expect(page.locator("#overlay .drawer")).to_have_count(1)
                        await expect(page.locator("#adPlacementDailyCapHint")).to_have_text("0 = чегара йўқ.")
                        await expect(page.locator("#adPlacementSkipAfterHint")).to_have_text("0 = дарҳол.")
                        save=page.locator('#drawerFoot [data-action="managementPrepare"]')
                        await expect(save).to_be_disabled()
                        toggle=page.locator("#adPlacementEnabled")
                        assert await toggle.evaluate("n=>n.getBoundingClientRect().width>=36")
                        await toggle.uncheck()
                        await expect(save).to_be_enabled()
                        await toggle.check()
                        await expect(save).to_be_disabled()
                        desktop=page.locator('[data-ad-placement-client="desktop"]')
                        await expect(desktop).to_be_disabled()
                        await page.locator('#drawerContent summary').filter(has_text="Кўришлар · 7 кун").click()
                        views=page.locator(".ad-placement-stats")
                        await expect(views).to_be_visible()
                        missing=views.get_by_role("row").filter(has_text="Номаълум")
                        # The third column: videos watched for a lesson at the limit.
                        assert await missing.get_by_role("cell").all_text_contents()==["1","0","0"]
                        await views.scroll_into_view_if_needed()
                        await page.screenshot(path=str(output/f"ad-placement-views-{width}.png"))
                        assert await page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")
                        if placement=="lesson_end":
                            await expect(desktop).to_be_checked()
                            cap=page.locator("#adPlacementDailyCap")
                            writes=lambda:sum(path.endswith(("/settings/prepare","/step-up/options","/settings/save"))
                                              for path,_ in calls)
                            before=writes()
                            for key in ("miniapp","pwa","android"):
                                await page.locator(f'[data-ad-placement-client="{key}"]').uncheck()
                            await expect(desktop).to_be_checked()
                            await cap.fill("7")
                            await expect(page.locator("#adPlacementScopeValidation")).to_be_visible()
                            await expect(save).to_be_disabled()
                            await toggle.uncheck()
                            await expect(save).to_be_disabled()
                            assert writes()==before
                            await toggle.check()
                            for key in ("miniapp","pwa","android"):
                                await page.locator(f'[data-ad-placement-client="{key}"]').check()
                            await expect(page.locator("#adPlacementScopeValidation")).to_be_hidden()
                            await cap.fill("2")
                            await expect(save).to_be_enabled()
                            await cap.fill("1")
                            await expect(save).to_be_disabled()
                            await cap.fill("2")
                        else:
                            await expect(desktop).not_to_be_checked()
                            await page.locator('[data-ad-placement-client="pwa"]').uncheck()
                            await expect(page.locator("#adPlacementScopeValidation")).to_be_visible()
                            await expect(save).to_be_disabled()
                            await page.locator('[data-ad-placement-client="android"]').check()
                            await expect(page.locator("#adPlacementScopeValidation")).to_be_hidden()
                            await page.locator("#adPlacementSkipAfter").fill("6")
                        await expect(save).to_be_enabled()
                        await page.screenshot(path=str(output/f"ad-placement-editor-{width}.png"))
                        await prepare_and_save("uz",f"ad-placement-sign-{width}.png")
                        await expect(page.locator("#overlay")).to_have_count(0)

                    async with fixture.sessions() as db:
                        config=(await AdPlacementService(db).get_settings()).public_payload()
                    assert config["placements"]=={
                        "lesson_end":{**baseline["placements"]["lesson_end"],"daily_cap":2},
                        "screen_center":{**baseline["placements"]["screen_center"],
                                         "clients":["android"],"skip_after_seconds":6},
                    }
                    assert sum(path=="/api/admin/v1/settings/read" and body=={"kind":"ad_placements"}
                               for path,body in calls)==2
                    assert not any(path.startswith("/api/admin-miniapp/") for path,_ in calls)
                    assert len([path for path,_ in calls if path.endswith("step-up/options")])==initial_options+2
                    assert await audit_count()==initial_audits+2
                    assert not errors,errors
                    assert not await page.evaluate("window.cspFailures"), await page.evaluate("window.cspFailures")
                    print("Ad placements: one drawer + virtual Passkey at 390/1280, known/unknown view counts, Desktop-only and empty scope blocked.",flush=True)
                    if placement_only:
                        # A historical Desktop-only placement can still be explicitly stopped;
                        # its membership, shared rule fields and other placement stay untouched.
                        config["placements"]["lesson_end"]["clients"]=["desktop"]
                        async with fixture.sessions() as db:
                            await AdPlacementService(db).save_settings(config)
                            await db.commit()
                        await navigate("marketing",390)
                        await page.locator('.management-list [data-ad-placement="lesson_end"]').click()
                        await expect(page.locator('[data-ad-placement-client="desktop"]')).to_be_checked()
                        await expect(page.locator("#adPlacementScopeValidation")).to_be_visible()
                        await page.locator("#adPlacementEnabled").uncheck()
                        await expect(page.locator("#adPlacementScopeValidation")).to_be_hidden()
                        await expect(save).to_be_enabled()
                        await cap.fill("7")
                        await expect(save).to_be_disabled()
                        await cap.fill("2")
                        await expect(save).to_be_enabled()
                        await prepare_and_save("uz","ad-placement-explicit-off-390.png")
                        await expect(page.locator("#overlay")).to_have_count(0)
                        async with fixture.sessions() as db:
                            stopped=(await AdPlacementService(db).get_settings()).public_payload()["placements"]
                        config["placements"]["lesson_end"]["enabled"]=False
                        assert stopped==config["placements"]
                        assert await audit_count()==initial_audits+3
                        assert len([path for path,_ in calls if path.endswith("step-up/options")])==initial_options+3
                        print("Historical Desktop-only global OFF: one exact signed flag change, no membership or rule edits.",flush=True)
                        return
                    await page.set_viewport_size({"width":1440,"height":1000})

                live_cookie=next(cookie['value'] for cookie in await context.cookies()
                    if cookie['name']=='__Host-hskai_admin')
                async with fixture.sessions() as db:
                    fixture.session_id=await db.scalar(select(AdminPwaSession.id).where(
                        AdminPwaSession.token_hash==hashlib.sha256(live_cookie.encode()).hexdigest()))

                # Course tabs load read-only global state; the other management pages stay lazy.
                configuration_reads = lambda: [path for path, _ in calls
                    if path in ('/api/admin/v1/settings/read', '/api/admin/v1/subscription-prices/read')]
                initial = list(configuration_reads())
                await navigate("course", 1440)
                await expect(page.locator('[data-action="hsk30Settings"]').first).to_be_visible()
                await page.locator('[data-course-tab="access"]').click()
                await expect(page.locator('[data-action="courseSettings"]')).to_be_visible()
                await expect(page.locator('[data-course-window] >> option')).to_have_count(20)
                before_policy=await audit_count()
                await page.locator('[data-action="courseSettings"]').click()
                await page.locator('#courseMode').select_option('free_until')
                deadline=await page.evaluate("() => {const d=new Date(Date.now()+86400000);d.setMinutes(d.getMinutes()-d.getTimezoneOffset());return d.toISOString().slice(0,16)}")
                await page.locator('#courseUntil').fill(deadline)
                # §8.2: a network failure before anything is submitted keeps the
                # editor and its unsent values; the next tap starts cleanly.
                kept=await page.evaluate('() => window.HSKAI_ADMIN_I18N.uz.configDraftKept')
                async def offline(route):
                    await route.abort('internetdisconnected')
                await page.route('**/api/admin/v1/course-access/prepare', offline, times=1)
                await page.locator('[data-action="coursePrepare"]').click()
                await expect(page.locator('#managementDraftStatus')).to_have_text(kept)
                await expect(page.locator('#courseMode')).to_have_value('free_until')
                await expect(page.locator('#courseUntil')).to_have_value(deadline)
                await expect(page.locator('[data-action="coursePrepare"]')).to_be_enabled()
                assert await audit_count()==before_policy
                await page.locator('[data-action="coursePrepare"]').click()
                await wait_step_up(page)
                await expect(page.locator('#managementDraftStatus')).to_have_count(0)
                await expect(page.locator('#courseUntil')).to_be_disabled()
                await finish_step_up(page)
                await expect(page.locator('#drawerTitle')).to_have_text(await page.evaluate('() => window.HSKAI_ADMIN_I18N.uz.courseSaved'))
                assert await audit_count()==before_policy+1
                await close_or_wait()
                await page.locator('[data-course-tab="tracks"]').click()
                await page.locator('[data-action="hsk30Settings"]').first.click()
                await page.locator('#hsk30Price').fill('101')
                # The Passkey request itself fails offline: still nothing submitted.
                await page.route('**/api/admin/v1/auth/step-up/options', offline, times=1)
                await page.locator('[data-action="hsk30Prepare"]').click()
                await expect(page.locator('#managementDraftStatus')).to_have_text(kept)
                await expect(page.locator('#hsk30Price')).to_have_value('101')
                await expect(page.locator('[data-action="hsk30Prepare"]')).to_be_enabled()
                assert await audit_count()==before_policy+1
                await page.locator('[data-action="hsk30Prepare"]').click()
                await wait_step_up(page)
                await finish_step_up(page)
                await expect(page.locator('#drawerTitle')).to_have_text(await page.evaluate('() => window.HSKAI_ADMIN_I18N.uz.hsk30Saved'))
                assert await audit_count()==before_policy+2
                await close_or_wait()
                # The new limits editor sends the exact daily/lifetime schema
                # through the same virtual WebAuthn proof, not the Telegram API.
                await page.locator('[data-course-tab="access"]').click()
                await expect(page.locator('#courseLimitSave')).to_be_disabled()
                await page.locator('[data-course-window="ai.text"]').select_option('lifetime')
                await page.locator('[data-course-limit="ai.text"]').fill('6')
                await expect(page.locator('#courseLimitSave')).to_be_enabled()
                await page.locator('#courseLimitSave').click()
                await wait_step_up(page)
                await finish_step_up(page)
                try:
                    await expect(page.locator('.save-success-drawer')).to_be_visible(timeout=15000)
                except AssertionError as exc:
                    raise AssertionError(
                        f"Limits save did not confirm: drawer={await page.locator('#drawerContent').inner_text()} "
                        f"calls={calls[-10:]} page_errors={errors[-5:]}"
                    ) from exc
                await close_or_wait()
                await expect(page.locator('[data-course-tab="access"]')).to_be_visible()
                await expect(page.locator('#courseLimitSave')).to_be_disabled()
                async with fixture.sessions() as db:
                    policy=await LimitConfigService(db).get_payload()
                    assert policy["plans"]["FREE"]["ai.text"]=={"limit":6,"window":"lifetime"}
                assert await audit_count()==before_policy+3
                await page.locator('[data-course-tab="trial"]').click()
                await expect(page.locator('#courseTrialSave')).to_be_disabled()
                await page.locator('#courseTrialDays').fill('8')
                await page.locator('#courseTrialSave').click()
                await wait_step_up(page)
                await finish_step_up(page)
                try:
                    await expect(page.locator('.save-success-drawer')).to_be_visible(timeout=15000)
                except AssertionError as exc:
                    raise AssertionError(
                        f"Trial save did not confirm: drawer={await page.locator('#drawerContent').inner_text()} "
                        f"calls={calls[-10:]} page_errors={errors[-5:]}"
                    ) from exc
                await close_or_wait()
                await expect(page.locator('#courseTrialSave')).to_be_disabled()
                async with fixture.sessions() as db:
                    policy=await LimitConfigService(db).get_payload()
                    assert policy["trial"]["days"]==8
                assert await audit_count()==before_policy+4
                await verify_trial_risk()
                await page.set_viewport_size({"width":1440,"height":1000})
                await navigate("system", 1440)
                assert configuration_reads() == initial
                for width in (1440, 390):
                    await page.set_viewport_size({"width": width, "height": 1000 if width == 1440 else 844})
                    for index in range(3):
                        await navigate("payments", width)
                        await page.locator('[data-finance-tab="prices"]').click()
                        await page.screenshot(path=str(output / f"finance-prices-case-{index}-{width}.png"))
                        await expect(page.locator('[data-price-target]')).to_have_count(9)
                        await expect(page.locator('[data-action="priceSettings"]')).to_have_count(0)
                        await page.locator('[data-price-target="visa-10_days"]').click()
                        await expect(page.locator("#priceAmount")).to_have_value("29")
                        await expect(page.locator('#priceDiscountAction')).to_have_count(0)
                        await expect(page.locator('#priceQrField')).to_be_hidden()
                        await page.locator("#pricePlan").select_option("3_months")
                        await expect(page.locator('#priceDiscountAction')).to_have_count(0)
                        await page.locator("#pricePlan").select_option("1_month")
                        await page.locator("#priceMethod").select_option("alipay")
                        await expect(page.locator('#priceQrField')).to_be_visible()
                        await page.locator("#priceAmount").fill("79")
                        await expect(page.locator("#priceQrBaseFile")).to_be_visible()
                        await expect(page.locator("#priceQrDiscountFile")).to_be_visible()
                        await expect(page.locator('#priceQrBaseFileStatus')).to_contain_text('79 ¥')
                        await expect(page.locator('#priceQrDiscountFileStatus')).to_contain_text('63 ¥')
                        await expect(page.locator('#priceQrAction')).to_have_count(0)
                        await expect(page.locator('#priceQrDiscountAction')).to_have_count(0)
                        await expect(page.locator('#drawerFoot [data-action="managementPrepare"]')).to_be_disabled()
                        await close_or_wait()
                        await page.locator('[data-price-target="visa-10_days"]').click()
                        await page.locator("#pricePlan").select_option("1_month")
                        await page.locator("#priceAmount").fill(str(300 + index + (10 if width == 390 else 0)))
                        await prepare_and_save("uz", f"price-confirm-case-{index}-{width}.png")
                        assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")

                await page.set_viewport_size({"width": 1440, "height": 1000})
                # Start the next logical scenario outside the fixed ten-proof
                # window. Rate limits have their own regression suite; all
                # browser signatures above still used the real server quota.
                async with fixture.sessions() as db:
                    await db.execute(update(AdminPwaStepUp).values(
                        created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                    await db.commit()
                # An edited China price requires two signed, exact-amount QR uploads
                # from THIS SAME editor. Save must remain locked after only one.
                # No second drawer or duplicate create-discount button may appear.
                if not media_only:
                    await navigate("payments", 1440)
                    await page.locator('[data-finance-tab="prices"]').click()
                    await page.locator('[data-price-target="visa-10_days"]').click()
                    await page.locator('#priceMethod').select_option('alipay')
                    await page.locator('#pricePlan').select_option('1_month')
                    await page.locator('#priceAmount').fill('79')
                    price_save=page.locator('#drawerFoot [data-action="managementPrepare"]')
                    await expect(price_save).to_be_disabled()
                    async def install_inline_qr(field, filename, scope, amount):
                        qr_trace.clear()
                        try:
                            await page.locator(f'#{field}').set_input_files({
                                'name': filename, 'mimeType': 'image/png', 'buffer': promo_image})
                            await wait_step_up(page)
                            await finish_step_up(page)
                            await expect(page.locator(f'#{field}Status')).to_contain_text(
                                await page.evaluate('() => window.HSKAI_ADMIN_I18N.uz.paymentQrSet'),timeout=20000)
                        except (AssertionError, PlaywrightTimeoutError) as exc:
                            try:
                                async with fixture.sessions() as db:
                                    stored = await db.scalar(select(PaymentQrCode.id).where(
                                        PaymentQrCode.scope == scope, PaymentQrCode.payment_method == 'alipay',
                                        PaymentQrCode.plan_type == '1_month', PaymentQrCode.amount == amount,
                                        PaymentQrCode.currency == '¥',
                                    ))
                                db_row = stored is not None
                            except SQLAlchemyError:
                                db_row = 'unavailable'
                            raise AssertionError(
                                f"Inline QR {scope}/{amount} ¥ did not confirm; DB row={db_row}; "
                                f"route/status/error/scope/amount/qr_set: {list(qr_trace)}"
                            ) from exc
                    await install_inline_qr('priceQrBaseFile', 'price-standard.png', 'subscription', 79)
                    await expect(price_save).to_be_disabled()
                    assert await page.locator('#drawerTitle').inner_text() == (
                        await page.evaluate('() => window.HSKAI_ADMIN_I18N.uz.subscriptionPrices'))
                    await install_inline_qr('priceQrDiscountFile', 'price-discount-20.png', 'subscription_20', 63)
                    await expect(price_save).to_be_enabled()
                    await prepare_and_save('uz','price-inline-qr-confirm.png')
                    async with fixture.sessions() as db:
                        actual=await SubscriptionPriceService(db).get_price('alipay','1_month')
                        base=await db.scalar(select(PaymentQrCode).where(
                            PaymentQrCode.scope=='subscription',PaymentQrCode.payment_method=='alipay',
                            PaymentQrCode.plan_type=='1_month',PaymentQrCode.amount==79))
                        discount=await db.scalar(select(PaymentQrCode).where(
                            PaymentQrCode.scope=='subscription_20',PaymentQrCode.payment_method=='alipay',
                            PaymentQrCode.plan_type=='1_month',PaymentQrCode.amount==63))
                    assert actual.amount==79 and base and discount
                    assert len(qr_bot.sent)==2
                # Bank details now live solely under Finance > Payment details.
                await navigate("payments", 1440)
                await page.locator('[data-finance-tab="methods"]').click()
                # Cancel has no proof/command side effects and never persists an edit.
                before = await audit_count()
                await page.locator('[data-setting-kind="payment_details"][data-bank="dc_city"]').click()
                await expect(page.locator('#drawerContent [data-campaign-list="discount"]')).to_have_count(0)
                await page.locator("#settingValue").fill("QA cancellation")
                await begin_management()
                assert await page.locator("#drawerContent img").count() == 0
                await page.evaluate("window.cancelStepUp()")
                await expect(page.locator('#settingValue')).to_be_enabled()
                await expect(page.locator('#settingValue')).to_have_value('QA cancellation')
                await expect(page.locator('[data-action="managementPrepare"]')).to_be_enabled()
                await close_or_wait()
                assert await audit_count() == before
                for bank in ("dc_city", "alif"):
                    await page.locator(f'[data-setting-kind="payment_details"][data-bank="{bank}"]').click()
                    await page.locator("#settingValue").fill(f"QA {bank} bank\nAccount 1234")
                    await prepare_and_save("uz")
                await navigate("system", 1440)
                # Real native browser flow: setting renders, save enables only
                # on a changed choice, WebAuthn signs the command, DB persists.
                await expect(page.locator('[data-setting-kind="android_update"]')).to_be_visible()
                await page.locator('[data-setting-kind="android_update"]').click()
                await expect(page.locator("#androidAllowedVersions")).to_be_visible()
                assert await page.locator("#androidAllowedVersions option").count() == 4
                assert await page.locator("#androidAllowedVersions").input_value() == "4"
                await expect(page.locator('[data-action="managementPrepare"]')).to_be_disabled()
                await page.locator("#androidAllowedVersions").select_option("2")
                await expect(page.locator('[data-action="managementPrepare"]')).to_be_enabled()
                await page.locator("#androidAllowedVersions").select_option("4")
                await expect(page.locator('[data-action="managementPrepare"]')).to_be_disabled()
                await page.locator("#androidAllowedVersions").select_option("2")
                await prepare_and_save("uz")
                async with fixture.sessions() as db:
                    assert await BotSettingRepository(db).get(ANDROID_UPDATE_ALLOWED_VERSIONS_KEY) == "2"
                await page.locator('[data-setting-kind="android_update"]').click()
                assert await page.locator("#androidAllowedVersions").input_value() == "2"
                await close_or_wait()
                await page.locator('[data-setting-kind="ai_model"]').click()
                await expect(page.locator("#settingModel")).to_be_visible()
                models = await page.locator("#settingModel option").evaluate_all("rows=>rows.map(r=>r.value)")
                await page.locator("#settingModel").select_option(models[-1])
                await prepare_and_save("uz")
                await page.locator('[data-setting-kind="help_contact"]').click()
                # Every ordinary edit starts with a disabled Save; changing
                # then restoring the original value disables it again.
                save=page.locator('[data-action="managementPrepare"]')
                await expect(save).to_be_disabled()
                original_value=await page.locator('#settingValue').input_value()
                await page.locator('#settingValue').fill('@temporary_not_saved')
                await expect(save).to_be_enabled()
                await page.locator('#settingValue').fill(original_value)
                await expect(save).to_be_disabled()
                assert not await page.locator('#drawerFoot [data-action=close]').count()
                await page.locator("#settingValue").fill("@synthetic_support")
                await prepare_and_save("uz")
                await verify_help_contact_conflicts()
                # That scenario ends on mobile and saves one independent contact edit.
                await page.set_viewport_size({"width": 1440, "height": 1000})
                before = await audit_count()
                # A lost response AFTER the command commits exposes only a reread action.
                await navigate("payments", 1440)
                await page.locator('[data-finance-tab="prices"]').click()
                await page.locator('[data-price-target="visa-10_days"]').click()
                await page.locator("#priceAmount").fill("101")
                await begin_management()
                saves = len([path for path, _ in calls if path.endswith("subscription-prices/save")])
                drop_save = True
                await finish_step_up(page)
                await expect(page.locator('#drawerFoot [data-action="priceSettings"]')).to_be_visible()
                await expect(page.locator('[data-action="managementExecute"]')).to_have_count(0)
                assert await audit_count() == before + 1
                assert len([path for path, _ in calls if path.endswith("subscription-prices/save")]) == saves + 1
                await page.locator('#drawerFoot [data-action="priceSettings"]').click()
                await expect(page.locator("#priceAmount")).to_have_value("101")
                assert len([path for path, _ in calls if path.endswith("subscription-prices/save")]) == saves + 1
                await close_or_wait()
                # Marketing is the same exact passkey flow over shared real
                # configuration services. Read each localized editor before
                # exercising saved changes and a single creative deletion.
                async with fixture.sessions() as db:
                    await db.execute(update(AdminPwaStepUp).values(
                        created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                    await db.commit()
                for width in (1440, 390):
                    await page.set_viewport_size({'width':width, 'height':1000 if width==1440 else 844})
                    for language in ('uz',):
                        await navigate('marketing', width)
                        for kind in ('desktop_promo','course_ad'):
                            await page.locator(f'[data-marketing-kind="{kind}"]').click()
                            await expect(page.locator('#salesMode' if kind=='sales_experiment' else '#promoEnabled' if kind=='desktop_promo' else '[data-course-ad="1"]')).to_be_visible()
                            assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                            assert await page.locator('#drawerContent img').count() == 0
                            await page.screenshot(path=str(output / f'marketing-{kind}-{language}-{width}.png'))
                            await close_or_wait()
                        await page.locator('[data-campaign-list="ad"]').click()
                        await page.locator('[data-marketing-kind="campaign_draft"]').click()
                        await expect(page.locator('#campaignTitle')).to_be_visible()
                        assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                        await page.screenshot(path=str(output / f'campaign-create-{language}-{width}.png'))
                        await close_or_wait()
                await page.set_viewport_size({'width':1440,'height':1000})
                await page.locator('[data-campaign-list="ad"]').click()
                await page.locator('[data-marketing-kind="campaign_draft"]').click()
                await page.locator('#campaignTitle').fill('QA campaign')
                await page.locator('#campaignText-uz').fill('Yangi kurs <img src=x onerror=alert(1)>')
                await page.locator('.campaign-locale-copy').nth(1).locator('summary').click()
                await page.locator('#campaignText-ru').fill('Новый курс <b>без HTML</b>')
                await page.locator('.campaign-locale-copy').nth(2).locator('summary').click()
                await page.locator('#campaignText-tj').fill('Курси нав')
                await page.locator('[data-campaign-language="uz"]').check()
                await page.locator('[data-campaign-language="ru"]').check()
                await page.locator('#campaignTrack').select_option('hsk30')
                await page.locator('#campaignDuration').fill('72')
                await begin_management()
                assert await page.locator('#drawerContent .notice-languages').count()==3
                assert await page.locator('#drawerContent img').count()==0
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(output/'campaign-draft-confirm-uz.png'))
                await finish_step_up(page)
                saved_title=json.loads((ROOT/'localization/ui/uz/miniapp.json').read_text())['messages']['ui.admin_pwa.changesSaved']
                await expect(page.locator('#drawerTitle')).to_have_text(saved_title, timeout=15000)
                async with fixture.sessions() as db:
                    campaign=await db.scalar(select(AdCampaign).order_by(AdCampaign.id.desc()).limit(1))
                    assert campaign and campaign.title=='QA campaign' and campaign.is_active is False
                    assert campaign.next_send_at is None and campaign.target_languages=='ru,uz'
                    copies=decode_localized_broadcast_text(campaign.message_text)
                    assert copies['uz']=='Yangi kurs &lt;img src=x onerror=alert(1)&gt;'
                await close_or_wait()
                # Sales A/B now has one entry point: Kurs → Sotuv A/B.
                await navigate('course', 1440)
                await page.locator('[data-course-tab="experiment"]').click()
                await page.locator('[data-marketing-kind="sales_experiment"]').click()
                await page.locator('#salesMode').select_option('ab')
                await page.locator('#salesPercent').select_option('50')
                await prepare_and_save('uz','sales-experiment-confirm.png')
                await navigate('marketing', 1440)
                await page.set_viewport_size({'width':390,'height':844})
                for language in ('uz',):
                    await page.locator('[data-marketing-kind="desktop_promo"]').click()
                    await page.locator('#promoMediaFile').set_input_files({
                        'name':'qa-promo.png','mimeType':'image/png','buffer':promo_image})
                    assert await page.locator('#promoMediaPreview img').evaluate('(img)=>img.naturalWidth===320&&img.naturalHeight===180')
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.screenshot(path=str(output/f'desktop-promo-image-{language}-390.png'))
                    await close_or_wait()
                await page.locator('[data-marketing-kind="desktop_promo"]').click()
                await page.locator('#promoEnabled').select_option('true')
                await page.locator('#promoLimit').fill('2')
                await page.locator('#promoMediaFile').set_input_files({
                    'name':'qa-promo.png','mimeType':'image/png','buffer':promo_image})
                await expect(page.locator('#promoMediaPreview img')).to_be_visible()
                assert await page.locator('#promoMediaPreview img').evaluate('(img)=>img.naturalWidth===320&&img.naturalHeight===180')
                await begin_management()
                assert await page.locator('#drawerContent img').count()==1
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(output/'desktop-promo-image-confirm-390.png'))
                await finish_step_up(page)
                saved_title=json.loads((ROOT/'localization/ui/uz/miniapp.json').read_text())['messages']['ui.admin_pwa.changesSaved']
                await expect(page.locator('#drawerTitle')).to_have_text(saved_title,timeout=15000)
                async with fixture.sessions() as db:
                    promo=await get_desktop_app_promo_settings(db)
                    assert promo.media_type=='photo' and promo.media_path.startswith('desktop_app_promo_pwa_')
                    assert (Path(media_directory.name)/promo.media_path).read_bytes()==promo_image
                assert any(path=='/api/admin/v1/marketing/media/save' for path,_ in calls)
                await close_or_wait()
                await page.locator('[data-marketing-kind="desktop_promo"]').click()
                await page.locator('#promoMediaClear').check()
                await begin_management()
                await expect(page.locator('#drawerContent img')).to_have_count(0)
                await page.screenshot(path=str(output/'desktop-promo-image-clear-confirm.png'))
                await finish_step_up(page)
                await expect(page.locator('#drawerTitle')).to_have_text(saved_title,timeout=15000)
                async with fixture.sessions() as db:
                    cleared_promo=await get_desktop_app_promo_settings(db)
                    assert cleared_promo.media_path is None and cleared_promo.media_type is None
                assert not (Path(media_directory.name)/promo.media_path).exists()
                await close_or_wait()
                # Google Play destination: one field in the same editor. A foreign
                # listing never reaches the passkey sheet; ours is stored canonically.
                await page.locator('[data-marketing-kind="desktop_promo"]').click()
                assert await page.locator('#promoPlayUrl').input_value()==''
                assert await page.locator('[data-action="managementPrepare"]').is_disabled()
                await page.locator('#promoPlayUrl').fill('https://play.google.com/store/apps/details?id=com.other.app')
                prepares=sum(path=='/api/admin/v1/marketing/prepare' for path,_ in calls)
                await page.locator('[data-action="managementPrepare"]').click()
                await expect(page.locator('#promoPlayUrlValidation')).to_be_visible()
                assert sum(path=='/api/admin/v1/marketing/prepare' for path,_ in calls)==prepares
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(output/'desktop-promo-play-url-invalid-390.png'))
                play_url='https://play.google.com/store/apps/details?id=com.pomp.hskai'
                await page.locator('#promoPlayUrl').fill(play_url+'&hl=ru')
                await begin_management()
                await finish_step_up(page)
                await expect(page.locator('#drawerTitle')).to_have_text(saved_title,timeout=15000)
                async with fixture.sessions() as db:
                    assert (await get_desktop_app_promo_settings(db)).android_play_url==play_url
                await close_or_wait()
                await page.locator('[data-marketing-kind="desktop_promo"]').click()
                assert await page.locator('#promoPlayUrl').input_value()==play_url
                await page.locator('#promoPlayUrl').fill('')
                await begin_management()
                await finish_step_up(page)
                await expect(page.locator('#drawerTitle')).to_have_text(saved_title,timeout=15000)
                async with fixture.sessions() as db:
                    assert (await get_desktop_app_promo_settings(db)).android_play_url==''
                await close_or_wait()
                await page.set_viewport_size({'width':1440,'height':1000})
                if media_only:
                    await page.locator('[data-marketing-kind="course_ad"]').click()
                    await page.locator('[data-course-ad="1"]').click()
                    await page.set_viewport_size({'width':390,'height':844})
                    await page.locator('#adOperation').select_option('replace_image')
                    await page.locator('#courseAdMediaFile').set_input_files({
                        'name':'qa-course-banner.png','mimeType':'image/png','buffer':promo_image})
                    await expect(page.locator('#courseAdMediaPreview img')).to_be_visible()
                    await begin_management()
                    assert await page.locator('#drawerContent img').count()==1
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.screenshot(path=str(output/'course-ad-image-confirm-390.png'))
                    await finish_step_up(page)
                    saved_title=json.loads((ROOT/'localization/ui/uz/miniapp.json').read_text())['messages']['ui.admin_pwa.changesSaved']
                    await expect(page.locator('#drawerTitle')).to_have_text(saved_title,timeout=15000)
                    async with fixture.sessions() as db:
                        course_ad=await db.get(CourseAdCreative,1)
                        assert course_ad and course_ad.media_type=='photo'
                        assert course_ad.media_path.startswith('course_ad_pwa_')
                        assert course_ad.media_size is None
                        assert await db.scalar(select(CourseAdCreative.media_blob).where(
                            CourseAdCreative.id==1)) is None
                        assert (Path(course_media_directory.name)/course_ad.media_path).read_bytes()==promo_image
                    assert any(path=='/api/admin/v1/marketing/media/save' for path,_ in calls)
                    await close_or_wait()
                    await page.locator('[data-marketing-kind="course_ad"]').click()
                    await page.locator('[data-course-ad="1"]').click()
                    await page.locator('#adOperation').select_option('replace_video')
                    await page.locator('#courseAdMediaFile').set_input_files({
                        'name':'qa-course-video.mp4','mimeType':'video/mp4','buffer':COURSE_AD_TEST_VIDEO})
                    await expect(page.locator('#courseAdMediaPreview video')).to_be_visible()
                    await begin_management()
                    assert await page.locator('#drawerContent video').count()==1
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.screenshot(path=str(output/'course-ad-video-confirm-390.png'))
                    video_filename='course_ad_pwa_0123456789abcdef0123456789abcdef.mp4'
                    def fake_video_transcode(data, *, raw_ext, media_root):
                        assert data==COURSE_AD_TEST_VIDEO and raw_ext=='.mp4'
                        (Path(media_root)/video_filename).write_bytes(data)
                        return video_filename
                    with patch.object(pwa_marketing_api,'prepare_pwa_course_ad_video_file',
                                      side_effect=fake_video_transcode) as video_transcode:
                        before_video_audit=await audit_count()
                        await finish_step_up(page)
                        await expect(page.locator('#drawerTitle')).to_have_text(saved_title,timeout=15000)
                    video_transcode.assert_called_once()
                    async with fixture.sessions() as db:
                        course_ad=await db.get(CourseAdCreative,1)
                        assert course_ad and course_ad.media_type=='video'
                        assert course_ad.media_path==video_filename
                        assert (Path(course_media_directory.name)/video_filename).read_bytes()==COURSE_AD_TEST_VIDEO
                    assert await audit_count()==before_video_audit+1
                    assert len([path for path,_ in calls if path.endswith('step-up/options')])>=2
                    await close_or_wait()
                    async with fixture.sessions() as db:
                        await db.execute(update(AdminPwaStepUp).values(
                            created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                        await db.commit()
                    for language in ('uz','ru','tj'):
                        await page.set_viewport_size({'width':1440,'height':1000})
                        await page.locator('[data-marketing-kind="course_ad"]').click()
                        await page.locator('[data-marketing-kind="course_ad_create"]').click()
                        await expect(page.locator('#newAdLanguage')).to_have_value('uz')
                        await page.locator('#newAdLanguage').select_option(language)
                        await expect(page.locator('#newAdLanguage')).to_have_value(language)
                        await page.locator('#newAdTitle-'+language).fill('QA 中文 '+language)
                        await page.locator('#courseAdMediaFile').set_input_files({
                            'name':'new-ad.png','mimeType':'image/png','buffer':promo_image})
                        await page.set_viewport_size({'width':390,'height':844})
                        await begin_management()
                        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                        await page.screenshot(path=str(output/f'course-ad-create-{language}-390.png'))
                        await page.evaluate('window.cancelStepUp()')
                        await expect(page.locator('#newAdTitle-'+language)).to_be_enabled()
                        await expect(page.locator('#newAdTitle-'+language)).to_have_value('QA 中文 '+language)
                        await close_or_wait()
                    await page.set_viewport_size({'width':1440,'height':1000})
                    await page.locator('[data-marketing-kind="course_ad"]').click()
                    await page.locator('[data-marketing-kind="course_ad_create"]').click()
                    await page.locator('#newAdLanguage').select_option('all')
                    for language,title,button in (('uz','中文 kursi','O‘rganish'),
                                                   ('ru','Курс китайского','Учиться'),
                                                   ('tj','Курси чинӣ','Омӯхтан')):
                        section=page.locator('#newAdCopy-'+language)
                        if await section.get_attribute('open') is None:
                            await section.locator('summary').click()
                        await page.locator('#newAdTitle-'+language).fill(title)
                        await page.locator('#newAdButton-'+language).fill(button)
                    await page.locator('[data-course-ad-placement="lesson_end"]').check()
                    await page.locator('#newAdDuration').fill('12')
                    await page.locator('#newAdLink').fill('https://example.invalid/course')
                    await page.locator('#courseAdMediaFile').set_input_files({
                        'name':'new-ad-all.png','mimeType':'image/png','buffer':promo_image})
                    before_creation=await audit_count()
                    await begin_management()
                    await finish_step_up(page)
                    await expect(page.locator('#drawerTitle')).to_have_text(saved_title,timeout=15000)
                    assert await audit_count()==before_creation+1
                    async with fixture.sessions() as db:
                        created=await db.get(CourseAdCreative,2)
                        assert created and created.language=='all' and created.title=='Курси чинӣ'
                        assert created.is_active is False and created.duration_seconds==12
                        assert created.placements=='lesson_end,screen_center'
                        assert set(json.loads(created.localized_copy))=={'uz','ru','tj'}
                        assert (Path(course_media_directory.name)/created.media_path).read_bytes()==promo_image
                        assert await db.scalar(select(CourseAdCreative.media_blob).where(CourseAdCreative.id==2)) is None
                    await page.set_viewport_size({'width':390,'height':844})
                    async with fixture.sessions() as db:
                        await db.execute(update(AdminPwaStepUp).values(
                            created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                        price_before=await SubscriptionPriceService(db).get_price("alipay", "1_month")
                        await db.commit()
                    await close_or_wait()
                    await navigate('payments',390)
                    await page.locator('[data-finance-tab="methods"]').click()
                    # Both scopes belong inside ONE tariff card.
                    # No duplicate 20% cards or second category section.
                    await expect(page.locator('[data-qr-tariff]')).to_have_count(6)
                    await expect(page.locator('[data-qr-scope="subscription_20"]')).to_have_count(6)
                    await expect(page.locator('.finance-group h3')).to_have_count(0)
                    await expect(page.locator('[data-finance-discount]')).to_have_count(0)
                    for method in ('alipay','wechat'):
                        for plan in ('10_days','1_month','3_months'):
                            tariff=page.locator(f'[data-qr-tariff="{method}-{plan}"]')
                            await expect(tariff).to_have_count(1)
                            await expect(tariff.locator('[data-payment-qr-target]')).to_have_count(2)
                            await expect(tariff.locator('[data-qr-scope="subscription"]')).to_have_count(1)
                            await expect(tariff.locator('[data-qr-scope="subscription_20"]')).to_have_count(1)
                    await page.locator('[data-qr-tariff="alipay-10_days"] [data-qr-scope="subscription_20"]').click()
                    await expect(page.locator('#paymentQrMediaFile')).to_be_visible()
                    await expect(page.locator('#drawerContent')).to_contain_text('23 ¥')
                    await close_or_wait()
                    await page.locator('[data-qr-tariff="alipay-3_months"] [data-qr-scope="subscription_20"]').click()
                    await expect(page.locator('#paymentQrMediaFile')).to_be_visible()
                    await expect(page.locator('#drawerContent [data-campaign-list="discount"]')).to_have_count(0)
                    await close_or_wait()
                    await page.locator('[data-qr-tariff="alipay-1_month"] [data-qr-scope="subscription"]').click()
                    await expect(page.locator('#paymentQrMediaFile')).to_be_visible()
                    await page.locator('#paymentQrMediaFile').set_input_files({
                        'name':'payment-qr.png','mimeType':'image/png','buffer':promo_image})
                    await expect(page.locator('#paymentQrMediaPreview img')).to_be_visible()
                    qr_ceremonies=len([path for path,_ in calls if path.endswith('step-up/options')])
                    await begin_management()
                    assert await page.locator('#drawerContent img').count()==1
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    assert len([path for path,_ in calls if path.endswith('step-up/options')])==qr_ceremonies+1
                    await page.screenshot(path=str(output/'payment-qr-confirm-390.png'))
                    before_qr_audit=await audit_count()
                    await finish_step_up(page)
                    await expect(page.locator('#drawerTitle')).to_have_text(saved_title,timeout=15000)
                    assert len([path for path,_ in calls if path.endswith('step-up/options')])==qr_ceremonies+1
                    async with fixture.sessions() as db:
                        qr=await db.scalar(select(PaymentQrCode).where(
                            PaymentQrCode.scope=='subscription',
                            PaymentQrCode.payment_method=='alipay',
                            PaymentQrCode.plan_type=='1_month',
                            PaymentQrCode.amount==price_before.amount,
                            PaymentQrCode.currency==price_before.currency,
                        ))
                        price_after=await SubscriptionPriceService(db).get_price("alipay", "1_month")
                    assert qr and qr.file_id=='browser-qr-1'
                    assert (price_after.amount,price_after.currency)==(price_before.amount,price_before.currency)
                    assert len(qr_bot.sent)==1 and qr_bot.sent[0][0]==9001
                    assert any(path=='/api/admin/v1/payment-qr/media/save' for path,_ in calls)
                    assert await audit_count()==before_qr_audit+1
                    assert not errors, errors
                    print('Course-ad image/video + payment QR media: ASGI + virtual WebAuthn; disk-only creative media, unchanged price and single signed QR replacement passed at 390px')
                    return
                for operation in ('set_active','delete'):
                    await page.locator('[data-marketing-kind="course_ad"]').click()
                    await page.locator('[data-course-ad="1"]').click()
                    await page.locator('#adOperation').select_option(operation)
                    if operation == 'set_active':
                        await page.locator('#adActive').select_option('false')
                    else:
                        await expect(page.locator('#adDeleteHint')).to_be_visible()
                    await prepare_and_save('uz',f'course-ad-{operation}-confirm.png')
                async with fixture.sessions() as db:
                    self_ad = await db.get(CourseAdCreative,1)
                    assert self_ad is None
                await verify_profile_header()
                # Account actions now live inside the profile: block is visible,
                # deletion stays in the expandable additional-actions group.
                for language in ('uz',):
                    await page.set_viewport_size({'width':390,'height':844})
                    await page.locator('.mobile-tabs [data-route="users"]').click()
                    await page.locator('[data-user-detail="2"]:visible').click()
                    await page.locator('[data-user-management="2"][data-user-operation="block"]').click()
                    await begin_management()
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.screenshot(path=str(output/f'account-block-confirm-{language}-390.png'))
                    await close_or_wait()
                    await page.set_viewport_size({'width':1440,'height':1000})
                for operation,user_id in (('block',2),('unblock',2),('delete',1)):
                    await page.locator('[data-user-detail="'+str(user_id)+'"]:visible').click()
                    if operation == 'delete':
                        await page.locator('.profile-more-actions summary').click()
                    await page.locator(f'[data-user-management="{user_id}"][data-user-operation="{operation}"]').click()
                    if operation=='delete':
                        before_prepare=len([p for p,_ in calls if p.endswith('prepare-management')])
                        await page.locator('#manageConfirm').fill('2')
                        await page.locator('[data-action="managementPrepare"]').click()
                        assert len([p for p,_ in calls if p.endswith('prepare-management')])==before_prepare
                        await page.locator('#manageConfirm').fill('1')
                    await prepare_and_save('uz',f'account-{operation}-confirm.png')
                await navigate('system',1440)
                # Fixed channel settings are read only on an explicit editor
                # tap; these are DB commands and never Telegram API requests.
                async with fixture.sessions() as db:
                    await db.execute(update(AdminPwaStepUp).values(
                        created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                    await db.commit()
                for language in ('uz',):
                    await page.locator('[data-channels-kind="mode"]').click()
                    await expect(page.locator('#channelEnabled')).to_be_visible()
                    await page.set_viewport_size({'width':390,'height':844})
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.screenshot(path=str(output/f'channel-mode-{language}-390.png'))
                    await close_or_wait()
                    await page.set_viewport_size({'width':1440,'height':1000})
                await page.locator('[data-channels-kind="list"]').click()
                await page.locator('[data-channels-kind="add"]').click()
                await page.locator('#channelChat').fill('@qa_channel')
                await page.locator('#channelTitle').fill('QA channel <img src=x onerror=alert(1)>')
                await prepare_and_save('uz','channel-add-confirm.png')
                await page.locator('[data-channels-kind="mode"]').click()
                await page.locator('#channelEnabled').select_option('true')
                await prepare_and_save('uz')
                for operation in ('state','delete'):
                    await page.locator('[data-channels-kind="list"]').click()
                    await page.locator('[data-channel-id]').click()
                    await page.locator('#channelOperation').select_option(operation)
                    if operation=='state':await page.locator('#channelActive').select_option('false')
                    await prepare_and_save('uz',f'channel-{operation}-confirm.png')
                await navigate('payments',1440)
                await page.locator('[data-finance-tab="portfolio"]').click()
                await expect(page.locator('.finance-portfolio-inline')).to_be_visible()
                await expect(page.locator('[data-action="portfolioHistory"]')).to_have_count(0)
                for language in ('uz',):
                    await expect(page.locator('.finance-portfolio-inline')).to_be_visible()
                    await page.locator('[data-action="portfolioEditor"]').click()
                    await page.locator('#portfolioCurrency').select_option('TJS')
                    await page.locator('#portfolioAmount').fill('12.99')
                    await page.locator('#portfolioNote').fill('QA expense <img src=x onerror=alert(1)>')
                    await page.set_viewport_size({'width':390,'height':844})
                    await begin_management()
                    assert await page.locator('#drawerContent img').count()==0
                    await page.screenshot(path=str(output/f'ledger-confirm-{language}-390.png'))
                    await close_or_wait()
                    await page.set_viewport_size({'width':1440,'height':1000})
                await page.locator('[data-action="portfolioEditor"]').click()
                await page.locator('#portfolioType').select_option('expense')
                # §9.3: an expense is saved only with its category.
                await expect(page.locator('#portfolioCategoryField')).to_be_visible()
                await page.locator('#portfolioCategory').select_option('variable')
                await page.locator('#portfolioCurrency').select_option('TJS')
                await page.locator('#portfolioAmount').fill('12.99')
                await page.locator('#portfolioNote').fill('QA committed expense')
                await prepare_and_save('uz')
                await expect(page.locator('.finance-portfolio-inline')).to_contain_text('QA committed expense',timeout=20000)
                await expect(page.locator('#overlay')).to_have_count(0,timeout=6500)
                await navigate('system',1440)
                async with fixture.sessions() as db:
                    await db.execute(update(AdminPwaStepUp).values(
                        created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                    await db.commit()
                for language in ('uz',):
                    await page.locator('[data-action="noticeList"]').click()
                    await expect(page.locator('[data-notice-key]')).to_have_count(2)  # D38: the rating template and Smart only
                    await page.locator('[data-notice-key="rating_overtaken"]').click()
                    await page.set_viewport_size({'width':390,'height':844})
                    await expect(page.locator('#noticeText')).to_be_visible()
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.screenshot(path=str(output/f'notice-editor-{language}-390.png'))
                    # Drafts survive language switches and invalid placeholders.
                    await page.locator('#noticeLanguage').select_option('uz')
                    await page.locator('#noticeText').fill('QA {unsafe}')
                    await page.locator('[data-action="managementPrepare"]').click()
                    await expect(page.locator('#noticeValidation')).to_be_visible()
                    await expect(page.locator('#noticeText')).to_have_value('QA {unsafe}')
                    await page.locator('#noticeText').fill('QA <b>{rank}</b> <img src=x onerror=alert(1)>')
                    await page.locator('#noticeLanguage').select_option('ru')
                    await page.locator('#noticeText').fill('Минуты: {rank}')
                    await page.locator('#noticeLanguage').select_option('tj')
                    await page.locator('#noticeText').fill('Дақиқа: {rank}')
                    await page.locator('#noticeLanguage').select_option('uz')
                    await expect(page.locator('#noticeText')).to_have_value('QA <b>{rank}</b> <img src=x onerror=alert(1)>')
                    await begin_management()
                    assert await page.locator('#drawerContent img').count()==0
                    await page.screenshot(path=str(output/f'notice-confirm-{language}-390.png'))
                    await close_or_wait()
                    await page.set_viewport_size({'width':1440,'height':1000})
                await page.locator('[data-action="noticeList"]').click()
                await page.locator('[data-notice-key="rating_overtaken"]').click()
                await page.locator('#noticeEnabled').select_option('false')
                await page.locator('#noticeText').fill('Saved {rank}')
                await prepare_and_save('uz')
                await page.locator('[data-action="noticeList"]').click()
                await page.locator('[data-notice-key="rating_overtaken"]').click()
                await expect(page.locator('#noticeText')).to_have_value('Saved {rank}')
                await expect(page.locator('#noticeEnabled')).to_have_value('false')
                await close_or_wait()
                await verify_partner_rates()
                async with fixture.sessions() as db:
                    await db.execute(update(AdminPwaStepUp).values(
                        created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                    await db.commit()
                await verify_fx()
                async with fixture.sessions() as db:
                    await db.execute(update(AdminPwaStepUp).values(
                        created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                    await db.commit()
                await verify_ledger_adjustments()
                await page.set_viewport_size({'width':1440,'height':1000})
                await navigate('marketing',1440)
                async with fixture.sessions() as db:
                    await db.execute(update(AdminPwaStepUp).values(
                        created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                    await db.commit()
                for language in ('uz',):
                    await page.locator('[data-action="partnerList"]').click()
                    await page.locator('[data-partner-id="1"]').click()
                    await page.set_viewport_size({'width':390,'height':844})
                    await expect(page.locator('#partnerOperation')).to_have_value('approve')
                    await begin_management()
                    assert await page.locator('#partnerOperation').input_value()=='approve'
                    assert await page.locator('#drawerContent img').count()==0
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.screenshot(path=str(output/f'partner-confirm-{language}-390.png'))
                    await close_or_wait()
                    await page.set_viewport_size({'width':1440,'height':1000})
                for partner_id,operation in ((1,'approve'),(1,'block'),(1,'unblock'),(2,'reject')):
                    await page.locator('[data-action="partnerList"]').click()
                    await page.locator(f'[data-partner-id="{partner_id}"]').click()
                    await page.locator('#partnerOperation').select_option(operation)
                    await prepare_and_save('uz')
                async with fixture.sessions() as db:
                    jobs=(await db.scalars(select(AdminPwaOutboundJob).where(
                        AdminPwaOutboundJob.target_user_id.in_([303,304])).order_by(AdminPwaOutboundJob.id))).all()
                    assert len(jobs)==2
                    assert {job.target_user_id for job in jobs}=={303,304}
                    assert all(job.status=='ready' and job.audience_count==1 for job in jobs)
                async with fixture.sessions() as db:
                    await db.execute(update(AdminPwaStepUp).values(
                        created_at=datetime.now(timezone.utc)-timedelta(minutes=11)))
                    await db.commit()
                for language in ('uz',):
                    await page.locator('[data-action="payoutList"]').click()
                    await page.locator('[data-payout-id="1"]').click()
                    await page.locator('#payoutDays').select_option('3')
                    await page.set_viewport_size({'width':390,'height':844})
                    await expect(page.locator('#managementForm')).to_be_visible()
                    await expect(page.locator('[data-action="managementExecute"]')).to_have_count(0)
                    assert await page.locator('#managementForm img').count()==0
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.screenshot(path=str(output/f'payout-confirm-{language}-390.png'))
                    await close_or_wait()
                    await page.set_viewport_size({'width':1440,'height':1000})
                for payout_id,operation in ((1,'deadline'),(1,'claim'),(1,'release'),(2,'reject')):
                    await page.locator('[data-action="payoutList"]').click()
                    await page.locator(f'[data-payout-id="{payout_id}"]').click()
                    await page.locator('#payoutOperation').select_option(operation)
                    await prepare_and_save('uz')
                await navigate('payments',1440)
                for language in ('uz',):
                    await page.locator('[data-action="deliveryList"]').click()
                    await page.locator('[data-delivery-id]').click()
                    await page.locator('#deliveryResolution').select_option('no_retry')
                    await page.locator('#deliveryReason').fill('QA reviewed <img src=x onerror=alert(1)>')
                    await page.set_viewport_size({'width':390,'height':844})
                    await begin_management()
                    assert await page.locator('#drawerContent img').count()==0
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await page.screenshot(path=str(output/f'reconciliation-confirm-{language}-390.png'))
                    await close_or_wait()
                    await page.set_viewport_size({'width':1440,'height':1000})
                await page.locator('[data-action="deliveryList"]').click()
                await page.locator('[data-delivery-id]').click()
                await page.locator('#deliveryResolution').select_option('no_retry')
                await page.locator('#deliveryReason').fill('Synthetic operator check')
                await prepare_and_save('uz')
                await page.locator('[data-action="deliveryList"]').click()
                await expect(page.locator('[data-delivery-id]')).to_have_count(0)
                await close_or_wait()
                await navigate('system',1440)
                # Revocation between confirmation and proof fails before any write.
                before = await audit_count()
                await page.locator('[data-setting-kind="help_contact"]').click()
                await page.locator("#settingValue").fill("@revoked_session")
                await begin_management()
                async with fixture.sessions() as db:
                    (await db.get(AdminPwaSession, fixture.session_id)).revoked_at = datetime.now(timezone.utc)
                    await db.commit()
                await finish_step_up(page)
                # Step-up deliberately returns 403 without disclosing session
                # status. A read-current tap revalidates the session with 401.
                # The periodic Inbox refresh may reach the same 401 first; both
                # orders end at sign-in with nothing written.
                reread=page.locator('#drawerFoot [data-setting-kind="help_contact"]')
                signin=page.locator('[data-action="signin"]')
                await expect(reread.or_(signin)).to_be_visible()
                if await reread.is_visible():
                    await reread.click()
                await expect(signin).to_be_visible()
                assert await audit_count() == before
                assert not errors, errors
                assert not await page.evaluate("window.cspFailures"), await page.evaluate("window.cspFailures")
            finally:
                await browser.close()
    finally:
        await fixture.engine.dispose()
        database_directory.cleanup()
        course_service_media_root_patch.stop();course_media_root_patch.stop()
        fx_market_patch.stop();media_path_patch.stop();media_root_patch.stop();course_media_directory.cleanup();media_directory.cleanup()
    print("Management: real SQL + WebAuthn; Uzbek Cyrillic 390/1440; settings/prices/marketing/course-ad state+delete/account state+delete; cancel/CAS/lost-response/revoke passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("/tmp/hsk-admin-pwa-settings"))
    parser.add_argument("--media-only", action="store_true", help="Stop after the first-party course-ad image/video and payment QR upload scenarios")
    parser.add_argument("--placement-only", action="store_true", help="Check only the two ad placement editors")
    parser.add_argument("--trial-risk-only", action="store_true", help="Check only the Course Trial signed risk actions")
    parser.add_argument("--partner-rates-only", action="store_true", help="Check only the signed Partner Rates editor")
    parser.add_argument('--fx-only',action='store_true',help='Check only the FX drawer')
    parser.add_argument('--ledger-only',action='store_true',help='Check only ledger correction and reversal')
    parser.add_argument('--profile-only',action='store_true',help='Check the first-party profile header and direct editor link')
    parser.add_argument('--contact-conflict-only', dest='contact_only', action='store_true',
                        help='Check Help/contact D25.2 conflict recovery')
    args = parser.parse_args()
    if sum((args.media_only,args.placement_only,args.trial_risk_only,args.partner_rates_only,args.fx_only,args.ledger_only,args.profile_only,args.contact_only))>1:
        parser.error("choose only one focused suite")
    asyncio.run(browser_checks(args.output, media_only=args.media_only, placement_only=args.placement_only,
                              trial_risk_only=args.trial_risk_only, partner_rates_only=args.partner_rates_only, fx_only=args.fx_only, ledger_only=args.ledger_only, profile_only=args.profile_only, contact_only=args.contact_only))
