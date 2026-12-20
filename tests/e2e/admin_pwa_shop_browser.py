"""S41 Shop context QA: real Admin ASGI + owner bridge, fake Shop owner API.

The parent Admin PWA signs the bridge assertion itself (real Ed25519 key and
real WebAuthn session). The Shop Worker is replaced by a fixed in-browser
fixture so the four sections, unknown counts, section failure and context
switch are checked without any network call.
"""
import argparse
import asyncio
import base64
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from playwright.async_api import async_playwright, expect
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.admin_api.pwa_shop_bridge import create_admin_pwa_shop_bridge_router
from app.db.base import Base
from tests.e2e.admin_pwa_browser import (
    Fixture, ORIGIN, authenticate_fresh_launch, setup_fresh_login, wait_js,
    create_admin_pwa_bootstrap_router, create_admin_pwa_read_router,
    create_admin_pwa_passkey_login_router, create_admin_pwa_step_up_router,
)

SHOP='https://shop.example.test'
NOW=datetime.now(timezone.utc).replace(microsecond=0)


def shop_overview():
    return {
        'generated_at':NOW.isoformat(),
        'sections':[
            {'section':'products','available':True,'as_of':NOW.isoformat(),'counts':{
                'products_draft':1,'products_published':2,'products_unpublished':0,
                'offers_published':3,'offers_stale':1,'sources_need_check':0,'unreviewed_new_key':9}},
            {'section':'orders','available':False,'as_of':None,
             'counts':{'needs_action':None,'open':None,'batches_open':None}},
            {'section':'finance','available':False,'as_of':None,
             'counts':{'payments_to_confirm':None,'refunds_due':None,'payouts_pending':None}},
            {'section':'demand','available':False,'as_of':None,
             'counts':{'requests_open':None,'unmet_searches':None}},
        ],
        'queue':{'total':1,'items':[{
            'action_id':'job:j1','job_id':'j1','section':'products','kind':'offer.refresh',
            'target_kind':'offer','target_ref':'ofr_x','reason':'effect_unknown','blocker_code':None,
            'priority':1,'created_at':NOW.isoformat(),'age_seconds':30}]},
        'pauses':[
            {'scope':'automation','active':False,'revision':1,'reason':None,'changed_at':None},
            {'scope':'new_orders','active':True,'revision':2,'reason':'qa','changed_at':NOW.isoformat()},
        ],
    }


PRODUCTS={'products':[
    {'id':'prd_'+'a'*22,'slug':'hsk-1-book','title_tj':'Китоби HSK 1','title_ru':'Книга HSK 1',
     'scope':'educational','status':'PUBLISHED','categories':[],'revision':1,'updated_at':NOW.isoformat(),
     'sku_count':1,'offer_count':2,'published_offer_count':1,'stale_offer_count':1,'pending_evidence_count':0},
    {'id':'prd_'+'b'*22,'slug':'hsk-2-cards','title_tj':'','title_ru':'Карточки HSK 2',
     'scope':'educational','status':'DRAFT','categories':[],'revision':1,'updated_at':NOW.isoformat(),
     'sku_count':0,'offer_count':0,'published_offer_count':0,'stale_offer_count':0,'pending_evidence_count':0},
]}
BATCHES={'items':[{'id':'cb_'+'c'*22,'code':'B-0001','carrier_name':'QA Cargo','mode':'land',
                   'state':'dispatched','locality_tj':'Душанбе','locality_ru':'Душанбе'}],'next_offset':None}


async def check(output):
    fixture=Fixture()
    fixture.engine=create_async_engine('sqlite+aiosqlite:///:memory:',poolclass=StaticPool)
    async with fixture.engine.begin() as conn: await conn.run_sync(Base.metadata.create_all)
    fixture.sessions=async_sessionmaker(fixture.engine,expire_on_commit=False)
    await fixture.seed_payment()
    raw=Ed25519PrivateKey.generate().private_bytes(Encoding.Raw,PrivateFormat.Raw,NoEncryption())
    fixture.settings.ADMIN_PWA_SHOP_BRIDGE_ENABLED=True
    fixture.settings.ADMIN_PWA_SHOP_API_ORIGIN=SHOP
    fixture.settings.ADMIN_PWA_SHOP_BRIDGE_PRIVATE_KEY=base64.urlsafe_b64encode(raw).rstrip(b'=').decode()
    app=FastAPI()
    for factory in (create_admin_pwa_bootstrap_router,create_admin_pwa_read_router,
                    create_admin_pwa_passkey_login_router,create_admin_pwa_step_up_router):
        app.include_router(factory(settings_obj=fixture.settings,session_factory=fixture.sessions))
    app.include_router(create_admin_pwa_shop_bridge_router(settings_obj=fixture.settings,session_factory=fixture.sessions))
    shop_calls=[];failures=[];broken={'batches':False}
    cors={'Access-Control-Allow-Origin':ORIGIN,'Access-Control-Allow-Headers':'Authorization, Content-Type',
          'Access-Control-Allow-Methods':'GET, POST','Cache-Control':'private, no-store','Vary':'Origin'}

    async def shop(route):
        request=route.request;path=request.url.removeprefix(SHOP)
        if request.method=='OPTIONS':
            await route.fulfill(status=204,headers=cors);return
        shop_calls.append(path)
        if path=='/api/v1/owner-bridge':
            body=json.loads(request.post_data or '{}')
            assert request.headers.get('origin')==ORIGIN and list(body)==['assertion'], (request.headers,body)
            assert body['assertion'].count('.')==2
            payload={'token':'shop-owner-token','expires_at':(NOW+timedelta(minutes=15)).isoformat()}
        else:
            assert request.headers.get('authorization')=='Bearer shop-owner-token', request.headers
            if path=='/api/v1/owner/me':payload={'display_name':'QA Оператор','session_expires_at':(NOW+timedelta(minutes=15)).isoformat()}
            elif path=='/api/v1/owner/overview':payload=shop_overview()
            elif path=='/api/v1/owner/products':payload=PRODUCTS
            elif path=='/api/v1/owner/logistics/batches':
                if broken['batches']:
                    await route.fulfill(status=503,headers={**cors,'Content-Type':'application/json'},body='{"error":"unavailable"}');return
                payload=BATCHES
            else:raise AssertionError(path)
        await route.fulfill(status=200,headers={**cors,'Content-Type':'application/json'},body=json.dumps(payload))

    async def serve(route):
        request=route.request
        if request.url.startswith(SHOP+'/'):await shop(route);return
        assert request.url.startswith(ORIGIN+'/'), request.url
        path=request.url.removeprefix(ORIGIN)
        if path=='/admin/sw.js': await route.abort();return
        async with AsyncClient(transport=ASGITransport(app=app),base_url=ORIGIN) as client:
            response=await client.request(request.method,path,headers=await request.all_headers(),content=request.post_data_buffer)
        if response.status_code>=400: failures.append((path,response.status_code))
        headers=dict(response.headers);headers.pop('content-length',None)
        cookies=response.headers.get_list('set-cookie')
        if cookies: headers['set-cookie']='\n'.join(cookies)
        await route.fulfill(status=response.status_code,headers=headers,body=response.content)

    copy=lambda page,key:page.evaluate('(key)=>HSKAI_ADMIN_I18N.uz[key]',key)
    try:
        async with async_playwright() as pw:
            browser=await pw.chromium.launch()
            context=await browser.new_context(viewport={'width':1280,'height':900},service_workers='block')
            await context.route('**/*',serve)
            page=await context.new_page();errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.on('console',lambda message:errors.append(message.text) if message.type=='error' else None)
            await setup_fresh_login(context,page,fixture)
            await page.goto(ORIGIN+'/admin/');await authenticate_fresh_launch(page)
            errors.clear();failures.clear()
            switch=page.locator('.sidebar .context-switch')
            await expect(switch.locator('[role=radio]')).to_have_count(2)
            await expect(switch.locator('[data-workspace-context=hsk]')).to_have_attribute('aria-checked','true')
            await expect(page.locator('.sidebar .nav button')).to_have_count(7)
            assert not shop_calls, shop_calls

            # Desktop: four Shop sections only, real counts, unknown never zero.
            await switch.locator('[data-workspace-context=shop]').click()
            await expect(page.locator('.sidebar .nav button')).to_have_count(4)
            routes=await page.locator('.sidebar .nav button').evaluate_all('(b)=>b.map(x=>x.dataset.route)')
            assert routes==['shopProducts','shopBatches','shopFinance','shopDemand'], routes
            await expect(page.locator('.sidebar .brand-title')).to_have_text(await copy(page,'contextShop'))
            await expect(page.locator('.topbar .page-title')).to_have_text(await copy(page,'shopProducts'))
            await expect(page.locator('.shop-metrics .metric')).to_have_count(6)
            await expect(page.locator('.shop-metrics .metric-value')).to_have_text(['1','2','0','3','1','0'])
            await expect(page.locator('.shop-product-row')).to_have_count(2)
            await expect(page.locator('.shop-product-row').nth(1)).to_contain_text('Карточки HSK 2')
            await expect(page.locator('.shop-queue-row')).to_have_count(1)
            await expect(page.locator('.shop-queue-row .pill')).to_have_text(await copy(page,'shopReason_effect_unknown'))
            await expect(page.locator('.shop-pauses .pill.red')).to_contain_text(await copy(page,'shopPause_new_orders'))
            assert shop_calls.count('/api/v1/owner-bridge')==1, shop_calls
            assert await page.evaluate("!document.body.innerText.includes('unreviewed_new_key')")
            await page.screenshot(path=str(output/'shop-products-1280.png'),full_page=True)

            await page.locator('.sidebar .nav [data-route=shopBatches]').click()
            await expect(page.locator('.shop-batch-row')).to_have_count(1)
            await expect(page.locator('.shop-batch-row .pill')).to_have_text(await copy(page,'shopBatch_dispatched'))
            unknown=await copy(page,'shopUnknown')
            await expect(page.locator('.shop-metrics .metric-value')).to_have_text([unknown]*3)
            await expect(page.locator('.shop-page')).to_contain_text(await copy(page,'shopSectionPending'))
            await expect(page.locator('.shop-page')).to_contain_text(await copy(page,'shopQueueEmpty'))

            # A failed section list keeps counts, queue and pauses visible.
            broken['batches']=True
            await page.locator('[data-action=shopRefresh]').click()
            await expect(page.locator('.shop-page .alert')).to_have_text(await copy(page,'shopSectionError'))
            await expect(page.locator('.shop-metrics .metric')).to_have_count(3)
            await expect(page.locator('.shop-pauses .pill')).to_have_count(2)
            broken['batches']=False
            failures.clear();errors.clear()

            await page.locator('.sidebar .nav [data-route=shopFinance]').click()
            await expect(page.locator('.topbar .page-title')).to_have_text(await copy(page,'shopFinance'))
            await expect(page.locator('.shop-product-row,.shop-batch-row')).to_have_count(0)

            # Section search stays inside the active context.
            await page.keyboard.press('Control+k')
            await expect(page.locator('#sectionSearchResults [data-route]')).to_have_count(4)
            await page.keyboard.press('Escape')
            await expect(page.locator('#overlay')).to_have_count(0)

            # Each context remembers its own section; Shop data is read again.
            before=shop_calls.count('/api/v1/owner/overview')
            await switch.locator('[data-workspace-context=hsk]').click()
            await expect(page.locator('.sidebar .nav button')).to_have_count(7)
            await expect(page.locator('.sidebar .nav [data-route=home]')).to_have_class('active')
            await expect(page.locator('.shop-page')).to_have_count(0)
            await page.locator('.sidebar .context-switch [data-workspace-context=shop]').click()
            await expect(page.locator('.topbar .page-title')).to_have_text(await copy(page,'shopFinance'))
            await wait_js(page,'() => document.querySelector(".shop-page") !== null')
            assert shop_calls.count('/api/v1/owner/overview')==before+1, shop_calls

            # Mobile: four Shop tabs plus More, which carries the same switch.
            await page.set_viewport_size({'width':390,'height':844})
            tabs=await page.locator('.mobile-tabs button').evaluate_all('(b)=>b.map(x=>x.dataset.route||x.dataset.action)')
            assert tabs==['shopProducts','shopBatches','shopFinance','shopDemand','more'], tabs
            await page.locator('.mobile-tabs [data-route=shopProducts]').click()
            await expect(page.locator('.shop-product-row')).to_have_count(2)
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            await page.screenshot(path=str(output/'shop-products-390.png'),full_page=True)
            await page.locator('.mobile-tabs [data-action=more]').click()
            sheet=page.locator('#drawerContent .context-switch')
            await expect(sheet.locator('[role=radio]')).to_have_count(2)
            await expect(page.locator('#drawerContent .more-sheet-list')).to_have_count(0)
            await page.screenshot(path=str(output/'shop-more-390.png'))
            await sheet.locator('[data-workspace-context=hsk]').click()
            await expect(page.locator('#overlay')).to_have_count(0)
            tabs=await page.locator('.mobile-tabs button').evaluate_all('(b)=>b.map(x=>x.dataset.route||x.dataset.action)')
            assert tabs==['home','stats','users','payments','more'], tabs
            assert not errors, (errors,failures)
            assert not failures, failures
            # Assertions are complete; a section read still in flight after the
            # last switch must not turn teardown into a failure (seen on Linux CI).
            await context.unroute_all(behavior='ignoreErrors')
            await browser.close()
        print('Shop context: owner bridge exchange, four sections, unknown counts, isolated section failure, '
              'context memory with fresh reads, scoped search and mobile More switch at 1280/390 passed')
    finally: await fixture.engine.dispose()


async def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    output=Path(parser.parse_args().output);output.mkdir(parents=True,exist_ok=True)
    await check(output)


if __name__=='__main__': asyncio.run(main())
