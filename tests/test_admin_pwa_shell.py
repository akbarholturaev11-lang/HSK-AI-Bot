"""Public-only shell contract. No provider/device/live account claims."""
import json
import unittest
from types import SimpleNamespace
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from app.admin_api.pwa_bootstrap import create_admin_pwa_bootstrap_router
from scripts.i18n_build_all_catalogs import output_files


class AdminPwaShellTests(unittest.IsolatedAsyncioTestCase):
    async def get(self, path, enabled=True, base='https://hskai.app'):
        app=FastAPI()
        app.include_router(create_admin_pwa_bootstrap_router(settings_obj=SimpleNamespace(
            ADMIN_PWA_ENABLED=enabled, ADMIN_PWA_PUBLIC_ORIGIN='https://hskai.app')))
        async with AsyncClient(transport=ASGITransport(app=app),base_url=base) as client:
            return await client.get(path)

    async def test_all_entries_fail_closed_and_legacy_route_is_absent(self):
        for path in ('/admin','/admin/','/admin/manifest.webmanifest','/admin/sw.js',
                     '/admin/assets/app.js','/admin/assets/catalog.js','/admin/assets/icon-large.png'):
            self.assertEqual((await self.get(path,False)).status_code,404,path)
            self.assertEqual((await self.get(path,base='http://hskai.app')).status_code,403,path)
        self.assertEqual((await self.get('/admin.html')).status_code,404)
        self.assertEqual((await self.get('/admin/assets/unknown.js')).status_code,404)

    async def test_public_shell_strict_csp_and_fixed_redirect(self):
        redirect=await self.get('/admin')
        self.assertEqual((redirect.status_code,redirect.headers['location']),(303,'/admin/'))
        shell=await self.get('/admin/')
        self.assertEqual(shell.status_code,200)
        self.assertEqual(shell.headers['cache-control'],'no-store')
        self.assertNotIn('unsafe-inline',shell.headers['content-security-policy'])
        self.assertNotIn('set-cookie',shell.headers)
        self.assertIn('src="/admin/assets/app.js"',shell.text)
        self.assertIn('<meta name="theme-color" content="#070E1B">',shell.text)
        self.assertNotIn('v6Demo',shell.text)
        self.assertNotIn('user_id',shell.text)


    async def test_admin_search_and_unsent_draft_labels_stay_in_the_uzbek_admin_catalog(self):
        result=await self.get('/admin/assets/catalog.js')
        self.assertEqual(result.status_code,200)
        expected=output_files()
        admin_path="app/static/admin-pwa/catalog.js"
        self.assertEqual(result.content,expected[admin_path])
        copy=json.loads(result.content.split(b"window.HSKAI_ADMIN_I18N=",1)[1].rstrip().removesuffix(b";"))
        self.assertEqual(set(copy),{"uz"})
        for key,label in (("sectionSearch","Бўлим қидириш"),("sectionSearchNoMatch","Бўлим топилмади."),
                          ("configDraftKept","Амал юборилмади. Ўзгаришлар шу ойнада қолди.")):
            with self.subTest(key=key):
                self.assertEqual(copy["uz"][key],label)
                for path,body in expected.items():
                    if path!=admin_path:
                        self.assertNotIn(json.dumps(key).encode(),body,path)
                        self.assertNotIn(json.dumps("ui.admin_pwa."+key).encode(),body,path)

    async def test_message_prepare_body_transport_recovery_does_not_reopen_signed_save(self):
        script=(await self.get('/admin/assets/app.js')).text
        api=script.split('async function api(',1)[1].split('let noticeTimer=',1)[0]
        body_read=api.split('try{data=await response.json();}',1)[1].split('if (epoch!==current)',1)[0]
        self.assertIn("if(response.ok){",body_read)
        self.assertIn("path==='messages/prepare'&&error instanceof TypeError",body_read)
        self.assertNotIn("error instanceof SyntaxError",body_read)
        self.assertIn("if (epoch!==current) throw new ApiError('stale',0);",api)

        submit=script.split('async function executeManagement(){',1)[1].split('async function ',1)[0]
        self.assertLess(submit.index('submitted=true;'),submit.index("managementEndpoint(review.type,'save')"))
        self.assertIn('!submitted&&keepManagementDraftOnTransportFailure(error)',submit)
        self.assertIn("submitted&&!rejected?'configUncertain'",submit)
        # §8.2: course access, HSK 3.0 and Lava keep the editor on a transport
        # failure before submit; after submit an unknown result stays «uncertain».
        for name in ('executeCoursePolicy','executeHsk30Settings','executeLavaCommand'):
            body=script.split(f'async function {name}(',1)[1].split('\nasync function ',1)[0]
            self.assertIn('if(!submitted&&keepEditorOnTransportFailure(error))return;',body)
            self.assertLess(body.index('submitted=true;'),body.index('step_up_id:options.step_up_id}'))
        for name in ('prepareCoursePolicyCommand','prepareHsk30SettingsCommand','prepareLavaSettingsCommand'):
            body=script.split(f'async function {name}(',1)[1].split('\nasync function ',1)[0]
            self.assertIn('if(keepEditorOnTransportFailure(error))return;',body)
            self.assertIn("$('managementDraftStatus')?.remove();",body)

    async def test_help_contact_conflict_uses_authorized_reread_and_memory_only(self):
        script=(await self.get('/admin/assets/app.js')).text
        editor=script.split('async function editSetting(',1)[1].split('function showHelpContactConflict(',1)[0]
        capture=script.split('function keepHelpContactConflict(',1)[1].split('function keepManagementDraftOnTransportFailure(',1)[0]
        self.assertIn("kind==='help_contact'&&managementDraft?.type==='help_contact_conflict'",editor)
        self.assertLess(editor.index("await api('me',null,{method:'GET'})"),
                        editor.index("await api('settings/read',{})"))
        self.assertIn("actor.user_id!==conflict.userId||actor.auth_method!=='webauthn'",editor)
        self.assertIn("['currentValue',value||t('notSet')]",editor)
        self.assertIn("conflict?'proposedValue'",editor)
        self.assertIn("managementDraft={type:'help_contact_conflict',kind:'help_contact',value,userId:state.actor.user_id}",capture)
        for not_retained in ('localStorage','sessionStorage','indexedDB','step_up_id','executePayload','mediaFile'):
            with self.subTest(not_retained=not_retained):
                self.assertNotIn(not_retained,capture)

    async def test_terminal_message_unknown_count_is_local_to_read_only_detail(self):
        script=(await self.get('/admin/assets/app.js')).text
        detail=script.split('async function messageJob(id){',1)[1].split('async function runMessage(',1)[0]
        self.assertIn("await api('messages/read',{job_id:id})",detail)
        self.assertEqual(detail.count("await api("),1)
        self.assertIn("job.status==='complete'||job.status==='closed'",detail)
        # Penpot "Хабар натижаси": the same local settling now also feeds the
        # per-destination cards; exact counts stay under "Батафсил".
        self.assertIn("settle=counts=>terminal&&counts?.attempting>0?{...counts,attempting:0,uncertain:(counts.uncertain||0)+counts.attempting}:(counts||{})",detail)
        self.assertIn("const detail={...job,counts:settle(job.counts)};",detail)
        self.assertIn("messageResultView(id,job,detail,settle)",detail)
        self.assertIn('const pending=job.counts.pending>0;',detail)
        view=script.split('function messageResultView(id,job,detail,settle){',1)[1].split('async function messageJob(id){',1)[0]
        self.assertIn("managementFields(detail,'message')",view)
        self.assertIn('const stop=job.can_stop?',view)
        self.assertEqual(script.count("managementFields(detail,'message')"),1)

    async def test_every_monitored_feature_has_a_name_in_the_admin_inbox(self):
        # app.js shows `diagFeature_<code>`; a missing label would show the raw key.
        from app.services.monitoring.catalog import FEATURES
        result=await self.get('/admin/assets/catalog.js')
        copy=json.loads(result.content.split(b"window.HSKAI_ADMIN_I18N=",1)[1].rstrip().removesuffix(b";"))["uz"]
        self.assertEqual([f for f in sorted(FEATURES) if not copy.get("diagFeature_"+f,"").strip()],[])
        self.assertEqual((copy["diagFeature_friends"],copy["diagFeature_story_series"]),("Дўстлар","Лента"))

    async def test_ad_placements_use_admin_settings_and_title_context_without_extra_preview(self):
        script=(await self.get('/admin/assets/app.js')).text
        catalog=(await self.get('/admin/assets/catalog.js')).text
        editor=script.split('async function editAdPlacement(placement){',1)[1].split('async function editSetting',1)[0]
        self.assertIn("api('settings/read',{kind:'ad_placements'})", editor)
        self.assertIn('data-ad-placement-client=', editor)
        self.assertIn('disabled aria-describedby="adPlacementDesktopHint"', editor)
        self.assertIn("btn('saveChanges','managementPrepare','primary')", editor)
        self.assertIn("adPlacementViews(data.stats)", editor)
        self.assertIn("||!!signing||placementInvalid",script)
        self.assertNotIn("/api/admin-miniapp/ad-placements",script)
        self.assertIn('"adPlacements":"Реклама жойлари"',catalog)

    async def test_finance_v10_tabs_use_authoritative_payment_flows_without_duplicates(self):
        script=(await self.get('/admin/assets/app.js')).text
        styles=(await self.get('/admin/assets/styles.css')).text
        finance=script.split('function financeView(){',1)[1].split('function managementView(){',1)[0]
        system=script.split('function managementView(){',1)[1].split('function content()',1)[0]
        self.assertIn("financeTab:'payments'",script)
        self.assertIn("state.route==='payments'&&state.financeTab!=='payments'",script)
        self.assertIn("state.route==='payments')state.financeTab='payments'",script)
        for tab in ('payments','prices','methods','portfolio'):
            self.assertIn("['"+tab+"'",finance)
        self.assertIn("btn('newLedgerEntry','portfolioEditor','primary')",finance)
        for selector in ('data-price-target=',
                         'data-action="deliveryList"', 'data-setting-kind="payment_details"',
                         'data-payment-qr-target=', 'data-qr-tariff=', 'data-qr-scope='):
            self.assertIn(selector,finance)
        # Selected tabs must show records/actions without title-only proxy tiles.
        for selector in ('data-action="priceSettings"', 'data-action="portfolioHistory"'):
            self.assertNotIn(selector,finance)
        self.assertIn('financePortfolio?.items',finance)
        self.assertIn("api('portfolio/read'",finance)
        self.assertIn("['alipay','wechat'].flatMap(method=>['10_days','1_month','3_months'].map(plan=>",finance)
        self.assertIn("scopeRow('subscription','credit'",finance)
        self.assertIn("scopeRow('subscription_20','gift'",finance)
        self.assertNotIn('<h3>',finance)
        for selector in ('data-action="priceSettings"', 'data-action="portfolioHistory"',
                         'data-action="deliveryList"', 'data-setting-kind="payment_details"'):
            self.assertNotIn(selector,system)
        self.assertIn('role="tablist"',finance)
        self.assertIn('role="tabpanel"',finance)
        self.assertIn('paymentsView()',finance)
        self.assertIn("api('subscription-prices/read'",script)
        self.assertIn("api('portfolio/read'",script)
        self.assertIn("api('payment-qr/read'",script)
        self.assertNotIn('fakePayments',finance)
        self.assertNotIn('demoBalance',finance)
        self.assertIn('.finance-card-grid{display:grid;',styles)
        self.assertIn('.finance-qr-actions{display:grid;',styles)
        self.assertIn('.finance-qr-action+.finance-qr-action',styles)
        self.assertIn('.finance-portfolio-inline{display:grid;',styles)
        self.assertIn("if(match)await priceSettings(match[1],match[2]);",script)
        self.assertNotIn("if(kind==='payment_details')body+=",script)

    async def test_confirmed_limits_save_reconciles_visible_draft_before_refresh(self):
        script = (await self.get('/admin/assets/app.js')).text
        self.assertIn("const committed=await api('limits/save'", script)
        self.assertIn("courseData.limits=committed.limits;", script)
        self.assertIn('if(!courseLimitTouched[courseLimitPlan])return false;',script)
        self.assertIn('courseLimitTouched={FREE:false,TRIAL_ACTIVE:false}',script)
        self.assertIn("courseLimitDraft={FREE:structuredClone(committed.limits.plans.FREE)", script)
        self.assertIn("courseTrialDraft={enabled:committed.limits.trial.enabled", script)
        self.assertIn("confirmation=null;showSavedAndDismiss('changesSaved');void loadCourseData();", script)

    async def test_user_directory_seven_column_visual_contract(self):
        script = (await self.get('/admin/assets/app.js')).text
        stylesheet = (await self.get('/admin/assets/styles.css')).text
        catalog = (await self.get('/admin/assets/catalog.js')).text
        self.assertIn("['directoryUserTariff','directoryAge','language','level','directoryPlanMethod','lastActive','status']", script)
        self.assertIn('function accountAge(value,clock=Date.now())', script)
        self.assertIn('userPaymentMethod(userDirectoryMethod(row))', script)
        self.assertIn('userSelectedDuration(userDirectoryPlan(row))', script)
        self.assertIn("row.access_state==='PRO_ACTIVE'?row.last_approved_plan_type:null",script)
        self.assertIn("row.access_state==='PRO_ACTIVE'?row.last_approved_payment_method:null",script)
        self.assertIn('userPlanMethod(row)', script)
        self.assertIn("if(row.access_state==='TRIAL_ACTIVE')return t('userFilterTrial');", script)
        self.assertIn("return t('FREE');", script)
        self.assertIn("type==='PRO_ACTIVE'||type==='TEMP_ACCESS'?'blue':'gray'", script)
        self.assertIn("esc(row.name||'—')", script)
        self.assertIn('.user-status-pill{', stylesheet)
        self.assertIn('.pill.user-status-pill.blue:not(.green):not(.red):not(.amber):not(.gray){', stylesheet)
        self.assertIn('.user-table{min-width:1020px;table-layout:fixed}', stylesheet)
        self.assertIn('"directoryUserTariff":"Фойдаланувчи / тариф"', catalog)
        self.assertIn('"directoryPlan1Month":"1 ой"', catalog)

    async def test_profile_shows_authoritative_course_once_and_separates_client_surfaces(self):
        script = (await self.get('/admin/assets/app.js')).text
        profile = script.split('async function userProfile(userId) {', 1)[1].split('async function moreUserPayments(', 1)[0]
        self.assertIn('const courseRows=c.tracks.map(row=>{', profile)
        self.assertIn("if(row.is_active&&c.progress)fields.push(['lastLesson'", profile)
        self.assertIn("section('course',courseRows", profile)
        self.assertNotIn("section('miniappOpens'", profile)
        self.assertIn("Telegram Mini App · ", profile)
        self.assertIn("row.before_registration", profile)
        self.assertIn("section('devices',nativeRows+miniappRows", profile)

    async def test_apple_push_subscription_keeps_user_activation_on_direct_tap(self):
        # The public script can offer push settings only after the server
        # advertises the private feature. No permission prompt at boot/login.
        script=(await self.get('/admin/assets/app.js')).text
        self.assertIn("state.actor?.push_available",script)
        self.assertIn("pushReady={registration,key:decode(data.vapid_public_key)",script)
        opt_in=script.split("async function enablePush(){",1)[1].split("async function revokePush",1)[0]
        self.assertIn("pushManager.subscribe({",opt_in)
        self.assertNotIn("Notification.requestPermission()",opt_in)
        # On iPhone an async fetch/getSubscription before subscribe would lose
        # the direct user gesture and can silently prevent enrollment.
        self.assertLess(opt_in.index("pushManager.subscribe({"),
                        opt_in.index("await subscriptionPromise"))
        self.assertNotIn("await api('push/list'",opt_in)
        self.assertIn("Notification.permission==='denied'",opt_in)
        self.assertIn("if(!prepared.previous)await subscription.unsubscribe()",opt_in)
        self.assertIn("pushChanging=true",opt_in)

    async def test_apple_push_settings_respect_sender_readiness(self):
        # Enrollment readiness does not mean delivery. The server controls
        # sender readiness, so the old 'not sending' warning applies only
        # when the API says the opt-in dispatcher is not configured.
        script=(await self.get('/admin/assets/app.js')).text
        settings_ui=script.split('async function pushSettings(){',1)[1].split('async function enablePush(){',1)[0]
        self.assertIn("data.sending_enabled===true?'':", settings_ui)
        self.assertIn("t('pushNotSending')", settings_ui)
        self.assertIn('${deliveryNote}${devices}', settings_ui)
        self.assertNotIn("</p><p class=\"source-note\">${esc(t('pushNotSending'))}</p>${devices}", settings_ui)
        # The actual Web Push provider and physical Apple delivery are not
        # exercised by this public-shell regression.

    async def test_minimal_inbox_and_seamless_passkey_launch_contract(self):
        script=(await self.get('/admin/assets/app.js')).text
        list_section=script.split('async function inbox(',1)[1].split('// Apple-first Web Push',1)[0]
        self.assertNotIn('inboxSearchForm',list_section)
        self.assertNotIn('filterSelect',list_section)
        self.assertNotIn('inboxHistoryNote',list_section)
        # V10 originally rebuilt the entire list and rendered a manual Next.
        # The newer inbox appends each server-owned cursor page on scroll.
        self.assertIn('renderInboxList(inboxListScrollTop,origin);',list_section)
        self.assertIn('currentInboxRows.map(inboxEntry)',script)
        self.assertIn("scroller.addEventListener('scroll',maybeLoadInbox",script)
        self.assertIn("async function loadMoreInbox()",script)
        self.assertNotIn('data-feedback-next',script)
        self.assertIn('adminLaunchScreen()',script)
        self.assertIn("operation:'mark_read'",script)
        self.assertIn('data-inbox-open',script)
        self.assertIn("if(source==='payment'){",script)
        self.assertIn("await review(id,()=>inbox(origin.before,origin.userId,origin.source,origin));",script)
        self.assertIn("if(state.phase==='signin')await tryAutomaticPasskeyLogin();",script)
        self.assertIn("await api('me',null,{method:'GET',publicAuth:true})",script)
        self.assertIn("lockAndRequirePasskey();",script)
        self.assertIn("await api('auth/logout',{}, {publicAuth:true})",script)
        self.assertIn("resumeAuthenticationRequired=true",script)
        visibility=script.split("document.addEventListener('visibilitychange',",1)[1].split("window.addEventListener('focus',",1)[0]
        self.assertIn("if(nativePasskeyPending()){maskNativePasskeyView(true);return;}",visibility)
        self.assertIn("requireForegroundAuthentication();",visibility)
        self.assertNotIn("signing",visibility)
        self.assertEqual(script.count("navigator.credentials.get("),1)
        self.assertIn("try{return await navigator.credentials.get(",script)
        self.assertIn("await api('auth/passkey/login/verify'",script)

    async def test_iphone_full_width_swipe_is_single_step_and_input_safe(self):
        script=(await self.get('/admin/assets/app.js')).text
        stylesheet=(await self.get('/admin/assets/styles.css')).text
        start=script.index('function canSwipeBack(target) {')
        end=script.index("document.addEventListener('click',event=>{",start)
        self.assertGreaterEqual(start,0)
        gesture=script[start:end]
        for kind in ('touchstart','touchend','touchcancel','touchmove'):
            self.assertIn(f"document.addEventListener('{kind}'",gesture)
        # Direction lock: vertical (or leftward) intent stays the page's own scroll;
        # only a locked horizontal drag cancels the browser's default.
        self.assertIn("if(dx<=0||dy>Math.abs(dx)*0.8){start.mode='vertical';return;}",gesture)
        self.assertIn("},{passive:false});",gesture)
        self.assertIn("event.preventDefault();",gesture)
        # The current screen follows the finger over the previous screen's inert copy.
        self.assertIn("gesture.element.style.transform=`translate3d(${x}px,0,0)`",gesture)
        self.assertIn("copy.setAttribute('inert','');copy.setAttribute('aria-hidden','true');",gesture)
        self.assertIn("copy.querySelectorAll('[id]').forEach(node=>node.removeAttribute('id'))",gesture)
        # A copy is made in a document without a browsing context and loses every
        # media address, so it never fetches a private receipt or attachment again.
        self.assertIn("const swipeCopyDocument=document.implementation.createHTMLDocument('');",script)
        self.assertIn("const copy=swipeCopyDocument.importNode(element,true);",script)
        self.assertIn("for(const name of ['src','srcset','poster','data'])node.removeAttribute(name);",script)
        # Release: a third of the width or a quick flick completes, otherwise it springs back.
        self.assertIn("dx>=start.width*0.35||(start.velocity>0.45&&dx>=40)",gesture)
        self.assertIn("finishSwipe(start,complete)",gesture)
        self.assertIn("if(!complete||!gesture.element.isConnected){clearSwipe(gesture);return;}",gesture)
        # Exactly one step back, restoring the previous tab, filters and scroll.
        self.assertIn("const previous=sectionBackStack.pop();",gesture)
        self.assertIn("if(previous)await restoreSectionEntry(previous);",gesture)
        self.assertIn("window.scrollTo(0,entry.scrollY)",gesture)
        self.assertIn("const previous=drawerBack",gesture)
        self.assertIn("if(reviewId!==null){await closePaymentReview();return;}",gesture)
        # Protected inputs, horizontal lists, busy proofs and Safari's own edge.
        self.assertIn("event.touches.length!==1",gesture)
        self.assertIn("item.identifier===start.id",gesture)
        self.assertIn("getComputedStyle(node).overflowX",gesture)
        self.assertIn("input,textarea,select,[contenteditable]",gesture)
        self.assertIn("signing||inboxUpdating",gesture)
        self.assertIn("if(!standalone&&touch.clientX<24)return;",gesture)
        self.assertIn("event.stopImmediatePropagation()",script)
        self.assertIn("if(source==='payment'){",script)
        self.assertIn("await review(id,()=>inbox(origin.before,origin.userId,origin.source,origin));",script)
        # Private copies never outlive a lock or sign-out.
        self.assertIn("closeDrawer();drawerOutgoing=null;drawerScreens=[];sectionBackStack.length=0;",script)
        self.assertIn(".swipe-underlay{",stylesheet)
        self.assertIn("@media(prefers-reduced-motion:reduce)",stylesheet)
        # Payment decisions stay in their original editor and keep the Inbox
        # return target; there is no extra confirmation layer to navigate back.
        self.assertNotIn("drawer('confirmPayment'",script)
        # The gesture must not turn into browser history navigation.
        self.assertNotIn("history.back()",gesture)
        self.assertNotIn("location.assign(",gesture)


    async def test_all_editors_have_single_dirty_save_and_short_success_feedback(self):
        script=(await self.get('/admin/assets/app.js')).text
        stylesheet=(await self.get('/admin/assets/styles.css')).text
        # The top-right X is the cancel action, even on iPhone.
        self.assertNotIn("btn('cancel','close')",script)
        self.assertNotIn("btn('cancel','priceSettings')",script)
        self.assertIn("editorBaseline={panel,value:editorValue()}",script)
        self.assertIn("function updateEditorSaveEnabled(){",script)
        self.assertIn("||mediaPending||priceQrPending||managementDraft?.priceQrBusy||managementPreparing||!!signing",script)
        self.assertIn("function priceQrIsReady(){",script)
        self.assertIn("api('payment-qr/read',{method,plan,scope:'subscription',amount})",script)
        self.assertIn("api('payment-qr/read',{method,plan,scope:'subscription_20',amount})",script)
        self.assertIn("async function uploadPriceQrInline(scope){",script)
        self.assertIn("await api('payment-qr/media/save'",script)
        self.assertNotIn('id="priceDiscountAction"',script)
        self.assertNotIn('id="priceQrAction"',script)
        self.assertIn("function showSavedAndDismiss(key='changesSaved',dismiss=closeDrawer){",script)
        self.assertIn("role=\"status\"",script)
        self.assertIn("if(panel===$('overlay'))void dismiss();},2500)",script)
        self.assertIn(".saved-tick{",stylesheet)
        self.assertIn(".swipe-settling{",stylesheet)
        # Transaction-bound WebAuthn still gates all confirmed writes.
        self.assertIn("await api('auth/step-up/verify'",script)
        self.assertIn("await api(managementEndpoint(review.type,'save'),command)",script)

    async def test_course_ab_sales_inline_metrics_replace_navigation_card(self):
        script=(await self.get('/admin/assets/app.js')).text
        css=(await self.get('/admin/assets/styles.css')).text
        self.assertIn("courseCard(courseSalesCopy.title,courseSalesStats())",script)
        self.assertIn("api('analytics',{section:'experiments',period:'monthly',platform:'overall'})",script)
        self.assertIn("sales.arms?.control||!sales.arms?.treatment",script)
        self.assertIn("arm.matured>0?percent(arm.approval_rate):'—'",script)
        self.assertIn("sales.status==='winner'&&sales.decision_ready",script)
        self.assertIn('status:data.metrics.sales_status',script)
        self.assertIn("courseSalesToken++;courseSalesLoading=false;courseSalesError=false;courseSalesMetrics=null;",script)
        self.assertIn("if(state.courseTab==='experiment')void loadCourseSalesStats();",script)
        self.assertNotIn("data-course-stats",script)
        self.assertNotIn("courseStatsHint",script)
        self.assertIn(".course-sales-comparison{display:grid;",css)
        self.assertIn("@media(max-width:760px)",css)

    async def test_worker_scope_version_and_public_cache_allowlist(self):
        manifest=(await self.get('/admin/manifest.webmanifest')).json()
        self.assertEqual(manifest['name'],'HSK AI · Бошқарув')
        self.assertEqual(manifest['background_color'],'#0B1424')
        self.assertEqual(manifest['theme_color'],'#070E1B')
        self.assertEqual(manifest['lang'],'uz-Cyrl')
        self.assertEqual(manifest['scope'],'/admin/')
        self.assertEqual(manifest['start_url'],'/admin/')
        worker=await self.get('/admin/sw.js')
        self.assertEqual(worker.headers['service-worker-allowed'],'/admin/')
        self.assertNotIn('__SHELL_VERSION__',worker.text)
        self.assertIn('!PUBLIC.includes(url.pathname)',worker.text)
        self.assertIn('url.search',worker.text)
        self.assertNotIn("'/api/",worker.text)
        # Apple Web Push must always show a visible category-specific notice,
        # whitelist the source only, never access private API/cache or display
        # untrusted report content, and open a fixed first-party inbox URL.
        self.assertIn("self.addEventListener('push'", worker.text)
        self.assertIn("self.registration.showNotification", worker.text)
        self.assertIn("self.addEventListener('notificationclick'", worker.text)
        self.assertIn("'/admin/?inbox=1'", worker.text)
        self.assertIn("current.pathname === '/admin/'", worker.text)
        push_handler = worker.text.split("self.addEventListener(\'push\'", 1)[1].split("self.addEventListener(\'notificationclick\'", 1)[0]
        self.assertIn("event.data.json()", push_handler)
        self.assertIn("payload.kind === 'important'", push_handler)
        self.assertIn("Object.prototype.hasOwnProperty.call(labels, payload.source)", push_handler)
        self.assertIn("payment: {title:", push_handler)
        self.assertIn("android: {title:", push_handler)
        self.assertIn("technical: {title:", push_handler)
        self.assertIn("diagnostic: {title:", push_handler)
        self.assertIn("payload.kind === 'reopened' && payload.source === 'diagnostic'", push_handler)
        self.assertIn("'/admin/?inbox=diagnostic'", worker.text)
        self.assertNotIn("tag: 'hsk-admin-important'", push_handler)
        self.assertNotIn("payload.title", push_handler)
        self.assertNotIn("payload.body", push_handler)
        self.assertNotIn("pushSubscription", worker.text)
        for filename in ('app.js','styles.css','catalog.js','icon.png','icon-large.png'):
            response=await self.get('/admin/assets/'+filename)
            self.assertEqual(response.status_code,200,filename)
            self.assertNotIn('set-cookie',response.headers)
