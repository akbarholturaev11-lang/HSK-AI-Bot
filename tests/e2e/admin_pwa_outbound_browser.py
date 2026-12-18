"""Actual ASGI/passkey outbound commands; synthetic provider, no external IO."""
import argparse
import asyncio
import json
from pathlib import Path

from fastapi import FastAPI
from httpx import ASGITransport,AsyncClient
from playwright.async_api import async_playwright,expect
from sqlalchemy import func,select
from sqlalchemy.ext.asyncio import async_sessionmaker,create_async_engine
from sqlalchemy.pool import StaticPool

from app.admin_api.pwa_bootstrap import create_admin_pwa_bootstrap_router
from app.admin_api.pwa_read import create_admin_pwa_read_router
from app.admin_api.pwa_outbound import MAX_AUDIENCE,create_admin_pwa_outbound_router
from app.admin_api.pwa_step_up_transport import create_admin_pwa_step_up_router
from app.admin_api.pwa_webauthn_login_transport import create_admin_pwa_passkey_login_router
from app.db.base import Base
from app.db.models.admin_pwa_command import AdminPwaCommandAudit
from app.db.models.admin_pwa_outbound import AdminPwaOutboundJob,AdminPwaOutboundRecipient
from app.db.models.admin_pwa_step_up import AdminPwaStepUp
from app.db.models.user import User
from tests.e2e.admin_pwa_browser import setup_fresh_login, authenticate_fresh_launch
from tests.test_admin_pwa_payment_review import PaymentFixtures

ORIGIN='https://hskai.app'
ROOT=Path(__file__).resolve().parents[2]


from tests.e2e.admin_pwa_step_up_gate import install_step_up_gate, wait_step_up, finish_step_up


async def browser_checks(output, *, bounds_only=False):
    output.mkdir(parents=True,exist_ok=True)
    fixture=PaymentFixtures();fixture.engine=create_async_engine('sqlite+aiosqlite:///:memory:',poolclass=StaticPool)
    async with fixture.engine.begin() as connection:await connection.run_sync(Base.metadata.create_all)
    fixture.sessions=async_sessionmaker(fixture.engine,expire_on_commit=False);await fixture.seed_payment()
    async with fixture.sessions() as db:
        user=await db.get(User,2);user.full_name='Outbound QA';user.language='ru'
        db.add_all([User(id=i,telegram_id=2000+i,status='free',language='ru') for i in range(3,14)])
        await db.commit()
    app=FastAPI();common=dict(settings_obj=fixture.settings,session_factory=fixture.sessions)
    sent=[]
    async def emit(message):sent.append((message.user_id,message.language,message.text))
    for factory in (create_admin_pwa_bootstrap_router,create_admin_pwa_read_router,
                    create_admin_pwa_passkey_login_router,create_admin_pwa_step_up_router):
        app.include_router(factory(**common))
    app.include_router(create_admin_pwa_outbound_router(**common,emit=emit,drain_batches=1))
    calls=[];errors=[];dropped_jobs=[]
    interrupted_request=None;save_fault=None;prepare_fault=None
    hold_preview=False;preview_waiting,release_preview=asyncio.Event(),asyncio.Event()
    async def serve(route):
        nonlocal interrupted_request,save_fault,prepare_fault,hold_preview
        request=route.request;assert request.url.startswith(ORIGIN+'/')
        path=request.url.removeprefix(ORIGIN)
        if path=='/admin/sw.js':await route.abort();return
        calls.append((path,request.post_data_json if request.method=='POST' else None))
        if path==interrupted_request:
            interrupted_request=None
            await route.abort();return
        if path.endswith('/messages/prepare') and prepare_fault is not None:
            code,error_code=prepare_fault
            prepare_fault=None
            if error_code:
                await route.fulfill(status=code,json={'ok':False,'error':error_code})
            else:
                await route.fulfill(status=code,content_type='text/plain',body='not JSON' if code==403 else '')
            return
        if path.endswith('/messages/save') and save_fault=='conflict':
            save_fault=None
            await route.fulfill(status=409,json={'ok':False,'error':'confirmation_changed'});return
        if path=='/api/admin/v1/statistics':
            await route.fulfill(status=200,json={'ok':True,'available':False});return
        async with AsyncClient(transport=ASGITransport(app=app),base_url=ORIGIN) as client:
            response=await client.request(request.method,path,headers=await request.all_headers(),content=request.post_data_buffer)
        if path.endswith('/messages/prepare') and hold_preview:
            hold_preview=False
            assert response.status_code==200,response.text
            preview_waiting.set()
            await asyncio.wait_for(release_preview.wait(),20)
        if path.endswith('/messages/save') and save_fault=='lost_response':
            save_fault=None
            assert response.status_code==200,response.text
            dropped_jobs.append(response.json()['job']['job_id'])
            await route.abort();return
        headers=dict(response.headers);headers.pop('content-length',None)
        cookies=response.headers.get_list('set-cookie')
        if cookies:headers['set-cookie']='\n'.join(cookies)
        await route.fulfill(status=response.status_code,headers=headers,body=response.content)
    try:
        async with async_playwright() as pw:
            browser=await pw.chromium.launch()
            try:
                context=await browser.new_context(viewport={'width':1440,'height':1000},service_workers='block')
                await context.route('**/*',serve);page=await context.new_page();await install_step_up_gate(page)
                page.on('pageerror',lambda error:errors.append(str(error)))
                await page.add_init_script("window.cspFailures=[];document.addEventListener('securitypolicyviolation',e=>cspFailures.push(e.violatedDirective))")
                await setup_fresh_login(context,page,fixture)
                async def login():
                    await authenticate_fresh_launch(page)
                    await expect(page.locator('.sidebar')).to_be_visible(timeout=15000)
                async def marketing():
                    await page.locator('.nav [data-route=marketing]').click()
                    await page.locator('[data-action=messageList]').click()
                async def fill_three():
                    for lang in ('uz','ru','tj'):
                        await page.locator('#messageLanguage').select_option(lang)
                        await page.locator('#messageText').fill('QA '+lang+' <b>你好</b>')
                async def finish_and_open_exact_job(endpoint='messages/save'):
                    # Job IDs are random UUIDs. Neither .first nor .last in a
                    # list ordered by Job.id DESC identifies the newest job!
                    # Bind this navigation to the actual signed server result.
                    async with page.expect_response(
                        lambda r: r.url.endswith('/api/admin/v1/'+endpoint)
                        and r.request.method=='POST',timeout=15000
                    ) as result_wait:
                        await finish_step_up(page)
                    response=await result_wait.value
                    assert response.ok,(endpoint,response.status)
                    result=await response.json()
                    assert result['ok'] and result['job']['job_id'],result
                    job_id=result['job']['job_id']
                    await expect(page.locator('.saved-animation')).to_be_visible(timeout=15000)
                    await expect(page.locator('#overlay')).to_have_count(0,timeout=6500)
                    await marketing()
                    exact_job=page.locator(f'#drawerContent [data-message-job="{job_id}"]')
                    await expect(exact_job).to_be_visible(timeout=15000)
                    for width in (390,1440):
                        await page.set_viewport_size({'width':width,'height':1000 if width==1440 else 844})
                        await expect(exact_job.locator('.pill')).to_have_text(
                            'Навбат тайёр' if result['job']['kind']=='broadcast' and endpoint=='messages/save'
                            else 'Уринишлар тугаган')
                        await expect(exact_job.locator('strong')).to_contain_text(
                            'Тасдиқланган олувчилар: '+str(result['job']['audience_count']))
                        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    await exact_job.click()
                    return job_id
                async def confirm(control=False):
                    await page.locator('[data-action=managementPrepare]').click()
                    await wait_step_up(page)
                    return await finish_and_open_exact_job('messages/control' if control else 'messages/save')
                async def verify_preview_bounds():
                    nonlocal hold_preview
                    submit=page.locator('[data-action=managementPrepare]')
                    validation=page.locator('#messageValidation')
                    message=page.locator('#messageText')
                    history=page.locator('[data-action=messageList]')
                    def preview_reply(response):
                        return response.url==ORIGIN+'/api/admin/v1/messages/prepare'

                    async def open_editor(width):
                        # Find the existing route in its stable desktop menu,
                        # then prove the same live drawer on both viewports.
                        await page.set_viewport_size({'width':1440,'height':1000})
                        await page.locator('.nav [data-route=marketing]').click()
                        await history.click()
                        await page.locator('[data-action=messageEditor]').click()
                        await page.set_viewport_size({'width':width,'height':844 if width==390 else 1000})

                    async def audience_language(lang):
                        await page.locator('#messageFilters summary').click()
                        await page.locator(f'[data-message-language={lang}]').check()

                    async def rejected(status, code, label):
                        async with page.expect_response(preview_reply) as caught:
                            await submit.click()
                        reply=await caught.value
                        assert reply.status==status and 'no-store' in reply.headers['cache-control']
                        assert (await reply.json())['error']==code
                        await expect(validation).to_have_text(label)
                        await expect(validation).to_have_attribute('role','alert')
                        await expect(submit).to_be_enabled()
                        await expect(page.locator('.saved-animation')).to_have_count(0)

                    for width in (390,1440):
                        await open_editor(width)
                        await message.fill('Synthetic Uzbek copy only')
                        await rejected(400,'admin_pwa_invalid_payload','Учала тилдаги матн ва филтрларни текширинг. Ҳар бир матн 2–3500 белгидан иборат бўлсин.')
                        await expect(message).to_have_value('Synthetic Uzbek copy only')
                        await fill_three()
                        # Existing fixture learners are RU, not TJ. The default
                        # admin account cannot enter the broadcast population.
                        await audience_language('tj')
                        await rejected(409,'admin_pwa_message_no_targets','Юбориш мумкин бўлган олувчи топилмади. Ҳисобнинг Telegram уланиши, блок ҳолати ёки филтрларни текширинг.')
                        await expect(page.locator('[data-message-language=tj]')).to_be_checked()
                        await expect(message).to_have_value('QA tj <b>你好</b>')
                        await page.screenshot(path=str(output/f'outbound-zero-{width}.png'))
                        await page.locator('.drawer-close').click()

                    async with fixture.sessions() as db:
                        db.add_all(User(telegram_id=610000+i,status='free',language='uz') for i in range(MAX_AUDIENCE))
                        await db.commit()
                    assert MAX_AUDIENCE==1000
                    await open_editor(390)
                    await fill_three()
                    await audience_language('uz')
                    hold_preview=True
                    try:
                        async with page.expect_response(preview_reply,timeout=20000) as accepted:
                            await submit.click()
                            await asyncio.wait_for(preview_waiting.wait(),10)
                            await expect(submit).to_be_disabled()
                            await page.locator('.drawer-close').click()
                            await open_editor(390)
                            await message.fill('Fresh synthetic unsent copy')
                            release_preview.set()
                        reply=await accepted.value
                        data=await reply.json()
                        assert reply.status==200 and data['proposed']['audience_count']==1000
                        assert data['execute_payload']['audience_count']==1000
                        # Allow the late response to finish in the browser,
                        # not just the ASGI wrapper, before asserting no effect.
                        await page.wait_for_load_state('networkidle')
                        await expect(message).to_have_value('Fresh synthetic unsent copy')
                        await expect(page.locator('#managementDraftStatus,.saved-animation')).to_have_count(0)
                        await page.locator('.drawer-close').click()
                    finally:
                        release_preview.set()
                    async with fixture.sessions() as db:
                        db.add(User(telegram_id=611001,status='free',language='uz'))
                        await db.commit()
                    for width in (390,1440):
                        await open_editor(width)
                        await fill_three();await audience_language('uz')
                        await rejected(400,'admin_pwa_message_too_many_targets','1000 дан ортиқ олувчи танланди. Филтрлар билан гуруҳни торайтиринг.')
                        await expect(page.locator('[data-message-language=uz]')).to_be_checked()
                        await expect(message).to_have_value('QA tj <b>你好</b>')
                        await page.screenshot(path=str(output/f'outbound-cap-{width}.png'))
                        await page.locator('.drawer-close').click()

                    assert not sent
                    assert not any(path.endswith(('/step-up/options','/step-up/verify','/messages/save','/messages/run'))
                                   for path,_ in calls)
                    async with fixture.sessions() as db:
                        for model in (AdminPwaStepUp,AdminPwaOutboundJob,AdminPwaOutboundRecipient,AdminPwaCommandAudit):
                            assert await db.scalar(select(func.count()).select_from(model))==0
                    assert not errors,errors
                    assert not await page.evaluate('cspFailures')
                    print('Outbound preview only: 390/1440 missing-language/zero/1,001 guards; actual 1,000-row late response discarded after close; zero proofs/jobs/recipients/audits/emissions.',flush=True)

                await page.goto(ORIGIN+'/admin/');await page.wait_for_load_state('networkidle');await login()
                if bounds_only:
                    await verify_preview_bounds()
                    return
                for language in ('uz',):
                    await page.locator('.nav [data-route=users]').click()
                    await page.locator('[data-user-detail="2"]:visible').click()
                    await page.locator('.profile-more-actions summary').click()
                    await page.locator('[data-message-user="2"]').click()
                    await page.locator('#messageText').fill('QA <img src=x onerror=alert(1)>')
                    await page.set_viewport_size({'width':390,'height':844})
                    before=len([p for p,_ in calls if p.endswith('step-up/options')])
                    await page.locator('[data-action=managementPrepare]').click()
                    await wait_step_up(page)
                    assert await page.locator('#drawerContent img').count()==0
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    assert len([p for p,_ in calls if p.endswith('step-up/options')])==before+1
                    await page.screenshot(path=str(output/f'direct-message-confirm-{language}-390.png'))
                    await page.locator('.drawer-close').click()
                    await page.set_viewport_size({'width':1440,'height':1000})
                await marketing()
                await page.locator('[data-action=messageEditor]').click()
                await page.locator('#messageKind').select_option('test');await fill_three();await confirm()
                assert len(sent)==1 and sent[0][0]==101
                await page.locator('.drawer-close').click();await marketing()
                await page.locator('[data-action=messageEditor]').click();await fill_three()
                await page.locator('#messageFilters summary').click()
                await page.locator('[data-message-language=ru]').check()
                await page.locator('[data-action=managementPrepare]').click()
                await wait_step_up(page)
                await page.screenshot(path=str(output/'broadcast-confirm-uz.png'))
                baseline=len(sent)
                saved_job=await finish_and_open_exact_job()
                await expect(page.locator('[data-message-run]')).to_be_visible(timeout=15000)
                assert len(sent)-baseline==10
                job=await page.locator('[data-message-run]').get_attribute('data-message-run')
                assert job==saved_job,(job,saved_job)
                # Reload revokes the current browser session; reopening
                # verifies a fresh passkey, and broadcast continuation needs
                # an explicit transaction-bound signed resume.
                prior_verifications=len([p for p,_ in calls if p.endswith('login/verify')])
                prior_logouts=len([p for p,_ in calls if p.endswith('/auth/logout')])
                await page.reload();await login();await marketing()
                assert len([p for p,_ in calls if p.endswith('login/verify')])==prior_verifications+1
                assert len([p for p,_ in calls if p.endswith('/auth/logout')])==prior_logouts+1
                await page.locator(f'[data-message-job="{job}"]').click()
                await expect(page.locator('[data-message-run]')).to_have_count(0)
                await expect(page.locator('[data-message-control=resume]')).to_be_visible()
                await page.locator('[data-message-control=resume]').click()
                resumed_job=await confirm(control=True)
                assert resumed_job==job
                assert len(sent)-baseline==12
                assert len({row[0] for row in sent[baseline:]})==12
                await expect(page.locator('[data-message-run]')).to_have_count(0)
                await page.locator('.drawer-close').click();await marketing()
                await page.locator('[data-action=messageEditor]').click()
                await page.locator('#messageKind').select_option('test');await fill_three()
                send_count=sum(path.endswith('/messages/save') for path,_ in calls)
                for phase in ('/messages/prepare','/auth/step-up/options'):
                    interrupted_request='/api/admin/v1'+phase
                    await page.locator('[data-action=managementPrepare]').click()
                    await expect(page.locator('#managementDraftStatus')).to_have_text(
                        'Амал юборилмади. Ўзгаришлар шу ойнада қолди.')
                    await expect(page.locator('#messageKind')).to_have_value('test')
                    await expect(page.locator('#messageLanguage')).to_have_value('tj')
                    await expect(page.locator('#messageText')).to_have_value('QA tj <b>你好</b>')
                    await expect(page.locator('[data-action=managementPrepare]')).to_be_enabled()
                    assert sum(path.endswith('/messages/save') for path,_ in calls)==send_count
                    assert not await page.evaluate(
                        "JSON.stringify(localStorage).includes('QA tj')||JSON.stringify(sessionStorage).includes('QA tj')")
                before_effect=len(sent)
                save_fault='conflict'
                await page.locator('[data-action=managementPrepare]').click()
                await wait_step_up(page);await finish_step_up(page)
                await expect(page.locator('#drawerContent')).to_contain_text('Маълумот ўзгарган.')
                await expect(page.locator('.saved-animation')).to_have_count(0)
                await expect(page.locator('#drawerFoot [data-action=managementPrepare]')).to_have_count(0)
                assert len(sent)==before_effect
                await page.locator('#drawerFoot [data-action=messageList]').click()
                await page.locator('[data-action=messageEditor]').click()
                await page.locator('#messageKind').select_option('test');await fill_three()
                save_fault='lost_response'
                await page.locator('[data-action=managementPrepare]').click()
                await wait_step_up(page);await finish_step_up(page)
                await expect(page.locator('#drawerContent')).to_contain_text('Натижа олинмади.')
                await expect(page.locator('.saved-animation')).to_have_count(0)
                await expect(page.locator('#drawerFoot [data-action=managementPrepare]')).to_have_count(0)
                dropped,=dropped_jobs
                await page.locator('#drawerFoot [data-action=messageList]').click()
                await expect(page.locator(f'[data-message-job="{dropped}"] .pill')).to_have_text('Уринишлар тугаган')
                assert len(sent)==before_effect+1
                assert sum(path.endswith('/messages/save') for path,_ in calls)==send_count+2
                before_status_errors=len(sent)
                proof_before=sum(path.endswith('/step-up/options') for path,_ in calls)
                for code, wire_code, expected in (
                    (403,None,'Рад этилган'),
                    (409,None,'Маълумот ўзгарган.'),
                    (409,'confirmation_changed','Маълумот ўзгарган.'),
                ):
                    await page.locator('[data-action=messageEditor]').click()
                    await page.locator('#messageKind').select_option('test');await fill_three()
                    prepare_fault=(code,wire_code)
                    await page.locator('[data-action=managementPrepare]').click()
                    await expect(page.locator('#drawerContent')).to_contain_text(expected)
                    await expect(page.locator('#managementDraftStatus,.saved-animation')).to_have_count(0)
                    await expect(page.locator('[data-action=managementPrepare]')).to_have_count(0)
                    await page.locator('#drawerFoot [data-action=messageList]').click()
                await page.locator('[data-action=messageEditor]').click()
                await page.locator('#messageKind').select_option('test');await fill_three()
                prepare_fault=(503,None)
                await page.locator('[data-action=managementPrepare]').click()
                await expect(page.locator('#managementDraftStatus')).to_have_text(
                    'Амал юборилмади. Ўзгаришлар шу ойнада қолди.')
                await expect(page.locator('#messageText')).to_have_value('QA tj <b>你好</b>')
                prepare_fault=(401,None)
                await page.locator('[data-action=managementPrepare]').click()
                await expect(page.locator('.auth-wrap')).to_contain_text('Сессия тугади. Қайта киринг.')
                await expect(page.locator('#managementForm,.saved-animation,[data-action=sectionSearch]')).to_have_count(0)
                assert sum(path.endswith('/step-up/options') for path,_ in calls)==proof_before
                assert sum(path.endswith('/messages/save') for path,_ in calls)==send_count+2
                assert len(sent)==before_status_errors
                assert not errors,errors
                assert not await page.evaluate('cspFailures')
            finally:await browser.close()
    finally:await fixture.engine.dispose()
    print('Outbound: real ASGI + fresh WebAuthn; Uzbek Cyrillic mobile review, self-test, bounded broadcast and signed cross-session resume passed')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--bounds-only',action='store_true',help='Test actual pre-Passkey message guard states without any outgoing job')
    args=parser.parse_args()
    asyncio.run(browser_checks(args.output,bounds_only=args.bounds_only))
