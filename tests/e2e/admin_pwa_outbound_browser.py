"""Actual ASGI/passkey outbound commands; synthetic provider, no external IO."""
import argparse
import asyncio
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
from uuid import uuid4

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


async def browser_checks(output, *, bounds_only=False, detail_only=False, stale_audience_only=False,
                         prepare_body_only=False):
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
                        await page.locator(f'[data-message-tab={lang}]').click()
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
                        await page.locator('#messageFilter-languages').select_option(lang)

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
                        await expect(page.locator('#messageFilter-languages')).to_have_value('tj')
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
                        await expect(page.locator('#messageFilter-languages')).to_have_value('uz')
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

                async def verify_stale_audience():
                    # Two eligible Telegram-linked fixture accounts exchange
                    # language membership; the selected audience remains size 1.
                    async with fixture.sessions() as db:
                        db.add_all([User(id=201,telegram_id=3201,status='free',language='uz'),
                                    User(id=202,telegram_id=3202,status='free',language='tj')])
                        await db.commit()
                    await marketing()

                    def response_for(endpoint):
                        return lambda response: response.url==ORIGIN+'/api/admin/v1/'+endpoint and response.request.method=='POST'

                    async def open_and_prepare():
                        await page.locator('#drawerFoot [data-action=messageEditor]').click()
                        await fill_three()
                        await page.locator('#messageFilter-languages').select_option('uz')
                        async with page.expect_response(response_for('messages/prepare')) as prepared:
                            await page.locator('#drawerFoot [data-action=managementPrepare]').click()
                        reply=await prepared.value
                        assert reply.status==200 and reply.headers['cache-control']=='no-store'
                        review=await reply.json()
                        assert review['ok'] and review['proposed']['audience_count']==1
                        assert review['execute_payload']['audience_count']==1
                        await wait_step_up(page)
                        return review

                    for width,leave,enter in ((390,201,202),(1440,202,201)):
                        await page.set_viewport_size({'width':width,'height':844 if width==390 else 1000})
                        start=len(calls)
                        old=await open_and_prepare()
                        async with fixture.sessions() as db:
                            leaving,entering=await db.get(User,leave),await db.get(User,enter)
                            assert (leaving.language,entering.language)==('uz','tj')
                            leaving.language,entering.language='tj','uz'
                            await db.commit()
                        async with page.expect_response(response_for('messages/save')) as saved:
                            await finish_step_up(page)
                        reply=await saved.value
                        assert reply.status==409 and reply.headers['cache-control']=='no-store'
                        assert (await reply.json())=={'ok':False,'error':'confirmation_changed'}
                        saves=[body for path,body in calls[start:] if path.endswith('/messages/save')]
                        assert len(saves)==1
                        step_id=saves[0]['step_up_id']
                        assert saves[0]==old['execute_payload']|{'step_up_id':step_id}
                        async with fixture.sessions() as db:
                            step=await db.get(AdminPwaStepUp,step_id)
                            assert step.status=='verified' and step.consumed_at is None
                            for model in (AdminPwaOutboundJob,AdminPwaOutboundRecipient,AdminPwaCommandAudit):
                                assert await db.scalar(select(func.count()).select_from(model))==0

                        await expect(page.locator('#drawerContent')).to_contain_text(
                            'Маълумот ўзгарган. Амалдаги ҳолатни очиб, қайта текширинг.')
                        await expect(page.locator('#managementForm,.saved-animation,[data-action=managementPrepare]')).to_have_count(0)
                        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                        await page.screenshot(path=str(output/f'outbound-audience-conflict-{width}.png'))
                        read_current=page.locator('#drawerFoot [data-action=messageList]')
                        await expect(read_current).to_have_text('Амалдаги ҳолатни кўриш')
                        async with page.expect_response(response_for('messages/read')) as read:
                            await read_current.click()
                        current=await read.value
                        assert current.ok and (await current.json())['items']==[]
                        fresh=await open_and_prepare()
                        assert fresh['proposed']==old['proposed']
                        assert fresh['operation']['payload']['audience_hash']!=old['operation']['payload']['audience_hash']
                        await page.evaluate('window.cancelStepUp()')
                        await expect(page.locator('#drawerFoot [data-action=managementPrepare]')).to_be_enabled()
                        await page.locator('.drawer-close').click()
                        await page.set_viewport_size({'width':1440,'height':1000})
                        await marketing()
                        requests=[path for path,_ in calls[start:]]
                        assert sum(path.endswith('/messages/prepare') for path in requests)==2
                        assert sum(path.endswith('/step-up/options') for path in requests)==2
                        assert sum(path.endswith('/step-up/verify') for path in requests)==1
                        assert sum(path.endswith('/messages/save') for path in requests)==1
                        assert not any(path.endswith(('/messages/run','/messages/control')) for path in requests)
                        assert not sent
                    await page.locator('.drawer-close').click()
                    assert not errors,errors
                    assert not await page.evaluate('cspFailures')
                    print('Outbound stale audience: 390/1440 actual signed 409 despite unchanged count, fresh digest only after explicit review, zero jobs/claims/audits/emissions.',flush=True)

                async def verify_terminal_detail_counts():
                    # Seed only durable read snapshots in the disposable fixture.
                    # The browser must use the authenticated ASGI read, not a
                    # fabricated response, when first opened and refreshed.
                    cases={
                        'complete-390':('complete',['attempting','attempted','uncertain','skipped'],False),
                        'complete-1440':('complete',['attempting','attempted','uncertain','skipped'],False),
                        'closed':('closed',['attempting','skipped'],True),
                        'active':('running',['attempting','uncertain','pending'],False),
                        'zero':('complete',['attempted'],False),
                    }
                    now=datetime.now(timezone.utc)
                    ids={label:str(uuid4()) for label in cases}
                    async with fixture.sessions() as db:
                        for label,(status,states,campaign) in cases.items():
                            job_id=ids[label]
                            db.add(AdminPwaCommandAudit(id=job_id,step_up_id=str(uuid4()),actor_user_id=101,
                                action='marketing.update' if campaign else 'broadcast.send',
                                target='qa-campaign' if campaign else 'broadcast',payload_hash='a'*64,result_json='{}'))
                            await db.flush()
                            body={'texts':{lang:'Synthetic message '+lang for lang in ('uz','ru','tj')},'filters':{}}
                            if campaign:body['campaign']={'kind':'ad','campaign_id':1,'job_id':job_id}
                            db.add(AdminPwaOutboundJob(id=job_id,actor_user_id=101,session_id=fixture.session_id,
                                kind='broadcast',status=status,body_json=json.dumps(body),audience_hash='b'*64,
                                audience_count=len(states),created_at=now,expires_at=now+timedelta(hours=1),
                                started_at=now))
                            await db.flush()
                            db.add_all(AdminPwaOutboundRecipient(job_id=job_id,user_id=i+2,language='ru',
                                snapshot_hash='c'*64,status=state,attempted_at=None if state=='pending' else now,
                                finished_at=now if state in ('attempted','uncertain','skipped') else None)
                                for i,state in enumerate(states))
                        await db.commit()

                    summary=page.locator('#drawerContent .review-summary')
                    read_path='/api/admin/v1/messages/read'
                    keys={'pending':'Кутилаётган','attempting':'Натижаси кутилаётган уриниш',
                          'attempted':'Юборишга уриниш тугаган','uncertain':'Натижаси номаълум',
                          'skipped':'Ўтказиб юборилган'}
                    async def count(key,value):
                        field=summary.get_by_text(keys[key],exact=True).locator('xpath=following-sibling::dd[1]')
                        await expect(field).to_have_text(str(value))

                    async def read_job(job_id, *, refresh=False):
                        if not refresh:await marketing()
                        before=sum(path==read_path and body=={'job_id':job_id} for path,body in calls)
                        scope='#drawerFoot' if refresh else '#drawerContent'
                        button=page.locator(f'{scope} [data-message-job="{job_id}"]')
                        async with page.expect_response(lambda r:r.url==ORIGIN+read_path
                                and r.request.post_data_json=={'job_id':job_id}) as pending:
                            await button.click()
                        reply=await pending.value
                        payload=await reply.json()
                        assert reply.ok and reply.headers['cache-control']=='no-store'
                        assert payload['job']['job_id']==job_id
                        # Penpot "Хабар натижаси": exact counts sit under "Батафсил".
                        await expect(page.locator('#drawerContent .destination-card')).not_to_have_count(0)
                        more=page.locator('#drawerContent details.message-job-more')
                        if await more.get_attribute('open') is None:await more.locator('summary').click()
                        await expect(summary).to_be_visible()
                        assert sum(path==read_path and body=={'job_id':job_id} for path,body in calls)==before+1
                        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                        return payload['job']

                    async def bounded_display(attempting,unknown,attempted,skipped,*,pending=0):
                        for key,n in (('pending',pending),('attempting',attempting),('attempted',attempted),
                                      ('uncertain',unknown),('skipped',skipped)):
                            await count(key,n)
                        await expect(summary).not_to_contain_text('Етказилди')

                    for width in (390,1440):
                        job_id=ids[f'complete-{width}']
                        await page.set_viewport_size({'width':1440,'height':1000})
                        job=await read_job(job_id)
                        await page.set_viewport_size({'width':width,'height':844 if width==390 else 1000})
                        assert job['status']=='complete' and job['counts']=={
                            'attempting':1,'attempted':1,'uncertain':1,'skipped':1,'removed':0}
                        await bounded_display(0,2,1,1)
                        await expect(page.locator('[data-message-stop],[data-message-run],[data-message-control]')).to_have_count(0)
                        await page.screenshot(path=str(output/f'messages-terminal-unknown-{width}.png'))
                        # An updated durable status stands for an existing late
                        # write. It must not be read until explicit Read current.
                        async with fixture.sessions() as db:
                            row=await db.get(AdminPwaOutboundRecipient,(job_id,2))
                            row.status='attempted';row.finished_at=datetime.now(timezone.utc)
                            await db.commit()
                        await bounded_display(0,2,1,1)
                        job=await read_job(job_id,refresh=True)
                        assert job['counts']=={'attempted':2,'uncertain':1,'skipped':1,'removed':0}
                        await bounded_display(0,1,2,1)
                        await page.locator('.drawer-close').click()

                        for label,shown in (('closed',(0,1,0,1)),('active',(1,1,0,0)),('zero',(0,0,1,0))):
                            await page.set_viewport_size({'width':1440,'height':1000})
                            job=await read_job(ids[label])
                            await page.set_viewport_size({'width':width,'height':844 if width==390 else 1000})
                            assert job['status']==cases[label][0]
                            if label=='closed':
                                assert job['counts']=={'attempting':1,'skipped':1,'removed':0}
                                assert 'campaign' not in job
                            if label=='active':
                                assert job['counts']=={'attempting':1,'uncertain':1,'pending':1,'removed':0}
                                await expect(page.locator('[data-message-stop]')).to_have_count(1)
                            if label=='zero':assert job['counts']=={'attempted':1,'removed':0}
                            await bounded_display(*shown,pending=1 if label=='active' else 0)
                            await page.locator('.drawer-close').click()

                    assert not sent
                    assert not any(path.endswith(('/step-up/options','/step-up/verify','/messages/save',
                                                  '/messages/run','/messages/stop','/messages/control')) for path,_ in calls)
                    async with fixture.sessions() as db:
                        assert await db.scalar(select(func.count()).select_from(AdminPwaStepUp))==0
                        assert await db.scalar(select(func.count()).select_from(AdminPwaCommandAudit))==len(cases)
                        assert await db.scalar(select(func.count()).select_from(AdminPwaOutboundJob))==len(cases)
                        assert await db.scalar(select(func.count()).select_from(AdminPwaOutboundRecipient))==sum(
                            len(states) for _,states,_ in cases.values())
                    assert not errors,errors
                    assert not await page.evaluate('cspFailures')
                    print('Message detail: 390/1440 complete/closed/active/zero, late Read current and unchanged raw counts; zero proof, control or provider requests.',flush=True)

                async def verify_prepare_body_recovery():
                    # The real ASGI prepare completes and sends 200 headers.
                    # Change only the delivered stream, not response.json() or app JS.
                    await page.evaluate("""()=>{
                        const fetch=window.fetch;
                        window.qaRestorePrepareFetch=()=>{window.fetch=fetch;};
                        window.fetch=async (...args)=>{
                            const response=await fetch(...args);
                            const fault=window.qaPrepareBodyFault;
                            if(!fault||!response.url.endsWith('/api/admin/v1/messages/prepare')||!response.ok)return response;
                            window.qaPrepareBodyFault=null;
                            const reader=response.body.getReader();
                            let partial=false;
                            const body=new ReadableStream({async pull(controller){
                                if(!partial){
                                    partial=true;
                                    const first=await reader.read();
                                    controller.enqueue(first.value.slice(0,1));
                                    return;
                                }
                                await reader.cancel();
                                window.qaPrepareBodyOutcome=fault;
                                if(fault==='interrupted')controller.error(new TypeError('Synthetic response stream interrupted'));
                                else controller.close(); // successful transport, incomplete JSON protocol
                            }});
                            return new Response(body,{status:response.status,headers:response.headers});
                        };
                    }""")
                    submit=page.locator('[data-action=managementPrepare]')
                    endpoint=lambda r:r.url==ORIGIN+'/api/admin/v1/messages/prepare'
                    text=page.locator('#messageText')
                    phase_counts=lambda:tuple(sum(path==f'/api/admin/v1/{name}' for path,_ in calls)
                        for name in ('messages/prepare','auth/step-up/options','auth/step-up/verify','messages/save'))
                    async def durable_counts():
                        async with fixture.sessions() as db:
                            return tuple([await db.scalar(select(func.count()).select_from(model)) for model in
                                (AdminPwaStepUp,AdminPwaCommandAudit,AdminPwaOutboundJob,AdminPwaOutboundRecipient)])
                    proof_before=await durable_counts()
                    send_before=len(sent)
                    try:
                        for width in (390,1440):
                            await page.set_viewport_size({'width':1440,'height':1000})
                            await marketing()
                            await page.locator('[data-action=messageEditor]').click()
                            await page.locator('#messageKind').select_option('test')
                            await fill_three()
                            await page.set_viewport_size({'width':width,'height':844 if width==390 else 1000})
                            before=phase_counts()
                            for mode in ('interrupted','invalid_json'):
                                await page.evaluate('mode=>{window.qaPrepareBodyFault=mode;window.qaPrepareBodyOutcome=null;}',mode)
                                async with page.expect_response(endpoint) as prepared:
                                    await submit.click()
                                assert (await prepared.value).status==200
                                await page.wait_for_function('mode=>window.qaPrepareBodyOutcome===mode',arg=mode)
                                if mode=='interrupted':
                                    await expect(page.locator('#managementDraftStatus')).to_have_text(
                                        'Амал юборилмади. Ўзгаришлар шу ойнада қолди.')
                                    await expect(page.locator('#messageKind')).to_have_value('test')
                                    await expect(page.locator('[data-message-tab=tj]')).to_have_attribute('aria-selected','true')
                                    await expect(text).to_have_value('QA tj <b>你好</b>')
                                    await expect(submit).to_be_enabled()
                                    assert not await page.evaluate(
                                        "JSON.stringify(localStorage).includes('QA tj')||JSON.stringify(sessionStorage).includes('QA tj')")
                                    assert phase_counts()==(before[0]+1,*before[1:])
                                else:
                                    # One explicit retry; malformed complete JSON is not a transport retry.
                                    await expect(page.locator('#drawerContent')).to_contain_text(
                                        await page.evaluate('window.HSKAI_ADMIN_I18N.uz.error'))
                                    await expect(page.locator('#managementDraftStatus,#messageText,.saved-animation')).to_have_count(0)
                                    assert phase_counts()==(before[0]+2,*before[1:])
                            await page.locator('.drawer-close').click()
                    finally:
                        await page.evaluate('window.qaRestorePrepareFetch()')
                    assert await durable_counts()==proof_before
                    assert len(sent)==send_before
                    assert not errors,errors
                    assert not await page.evaluate('cspFailures')
                    print('Message prepare body: real ASGI 200, retained in-memory draft only on interrupted stream at 390/1440, no proofs/jobs/emits.',flush=True)

                await page.goto(ORIGIN+'/admin/');await page.wait_for_load_state('networkidle');await login()
                if prepare_body_only:
                    await verify_prepare_body_recovery()
                    return
                if bounds_only:
                    await verify_preview_bounds()
                    return
                if detail_only:
                    await verify_terminal_detail_counts()
                    return
                await verify_stale_audience()
                if stale_audience_only:
                    return
                await verify_prepare_body_recovery()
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
                await page.locator('#messageFilter-languages').select_option('ru')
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
                    await expect(page.locator('[data-message-tab=tj]')).to_have_attribute('aria-selected','true')
                    await expect(page.locator('#messageText')).to_have_value('QA tj <b>你好</b>')
                    await expect(page.locator('[data-action=managementPrepare]')).to_be_enabled()
                    assert sum(path.endswith('/messages/save') for path,_ in calls)==send_count
                    assert not await page.evaluate(
                        "JSON.stringify(localStorage).includes('QA tj')||JSON.stringify(sessionStorage).includes('QA tj')")
                before_effect=len(sent)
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
                assert sum(path.endswith('/messages/save') for path,_ in calls)==send_count+1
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
                assert sum(path.endswith('/messages/save') for path,_ in calls)==send_count+1
                assert len(sent)==before_status_errors
                assert not errors,errors
                assert not await page.evaluate('cspFailures')
            finally:await browser.close()
    finally:await fixture.engine.dispose()
    print('Outbound: real ASGI + fresh WebAuthn; Uzbek Cyrillic mobile review, self-test, bounded broadcast and signed cross-session resume passed')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--bounds-only',action='store_true',help='Test actual pre-Passkey message guard states without any outgoing job')
    mode.add_argument('--detail-only',action='store_true',help='Check outcome presentation and Read current without any dispatch')
    mode.add_argument('--stale-audience-only',action='store_true',help='Check the actual signed Save conflict after changed audience membership')
    mode.add_argument('--prepare-body-only',action='store_true',
                      help='Check a pre-send draft after interruption of the actual ASGI prepare response stream')
    args=parser.parse_args()
    asyncio.run(browser_checks(args.output,bounds_only=args.bounds_only,detail_only=args.detail_only,
                               stale_audience_only=args.stale_audience_only,prepare_body_only=args.prepare_body_only))
