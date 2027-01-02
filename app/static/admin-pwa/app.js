/* Admin PWA: public shell, in-memory private data, server-owned decisions. */
(() => {
'use strict';
const icons={
home:'<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z"/><path d="M9 21v-8h6v8"/>',
chart:'<rect x="3" y="11" width="4" height="10" rx="1"/><rect x="10" y="6" width="4" height="15" rx="1"/><rect x="17" y="3" width="4" height="18" rx="1"/>',
users:'<circle cx="9" cy="8" r="3"/><path d="M3 21v-3a6 6 0 0 1 12 0v3M17 5a3 3 0 0 1 0 6m4 10v-3a6 6 0 0 0-4-5.65"/>',
wallet:'<rect x="3" y="6" width="18" height="15" rx="2"/><path d="M3 10h18M7 3h12"/><circle cx="17" cy="15" r="1"/>',
book:'<path d="M4 4h7a3 3 0 0 1 3 3v14a3 3 0 0 0-3-3H4zM20 4h-3a3 3 0 0 0-3 3v14a3 3 0 0 1 3-3h3z"/>',
mega:'<path d="M3 10v4h4l11 5V5L7 10zM7 14l2 6M21 9v6"/>',
settings:'<circle cx="12" cy="12" r="3"/><path d="M9 3h6l.6 2.3 2 .9 2.1-1.2 3 5.2-1.7 1.7v2.2l1.7 1.7-3 5.2-2.1-1.2-2 .9L15 23H9l-.6-2.3-2-.9-2.1 1.2-3-5.2L3 14.1v-2.2l-1.7-1.7 3-5.2 2.1 1.2 2-.9z"/>',
bag:'<path d="M6 8h12l-1 12H7L6 8z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
box:'<path d="M3 7l9-4 9 4v10l-9 4-9-4z"/><path d="M3 7l9 4 9-4M12 11v10"/>',
search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
bell:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 8-3 9h18c0-1-3-2-3-9M10 21h4"/>',
check:'<path d="m5 12 5 5L20 7"/>',
clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
filter:'<path d="M3 5h18M6 12h12M9 19h6"/>',
plus:'<path d="M12 4v16M4 12h16"/>',
send:'<path d="M22 2 11 13M22 2l-7 20-4-9-9-4z"/>',
spark:'<path d="m3 16 5-5 4 4 9-10M15 5h6v6"/>',
target:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
folder:'<path d="M3 5h6l2 3h10v12H3z"/>',
credit:'<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M2 10h20"/>',
shield:'<path d="M12 2 3 6v6c0 6 4 9 9 10 5-1 9-4 9-10V6z"/><path d="m8 12 3 3 5-6"/>',
globe:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 0 0 0 18M12 3a15 15 0 0 1 0 18"/>',
menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',
more:'<path d="M12 5h.01M12 12h.01M12 19h.01"/>',
dots:'<g fill="currentColor" stroke="none"><circle cx="5" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="19" cy="12" r="1.7"/></g>',
back:'<path d="m15 5-7 7 7 7"/>',
close:'<path d="m6 6 12 12M18 6 6 18"/>',
logout:'<path d="M9 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4M15 8l4 4-4 4M19 12H9"/>',
devices:'<path d="M4 16V6a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v2M2 19h11"/><rect x="15" y="10" width="6" height="10" rx="1.5"/>',
download:'<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
chevron:'<path d="m9 5 7 7-7 7"/>',
  down:'<path d="m6 9 6 6 6-6"/>',
gift:'<rect x="3" y="9" width="18" height="12" rx="2"/><path d="M12 9v12M3 13h18M12 9c-10 0-8-8-4-6 2 1 4 6 4 6Zm0 0c10 0 8-8 4-6-2 1-4 6-4 6Z"/>',
delete:'<path d="M3 6h18M8 6V4h8v2M6 6l1 15h10l1-15M10 10v7M14 10v7"/>',
device:'<rect x="6" y="2" width="12" height="20" rx="2"/><path d="M11 18h2"/>',
sliders:'<path d="M4 5h16M4 12h16M4 19h16"/><circle cx="9" cy="5" r="2" fill="var(--surface)"/><circle cx="16" cy="12" r="2" fill="var(--surface)"/><circle cx="11" cy="19" r="2" fill="var(--surface)"/>',
link:'<path d="M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2"/>'
};
const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const telegramPreview = value => esc(value).replace(/&lt;(\/?)b&gt;/g, '<$1b>');
const icon = name => `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${icons[name] || icons.folder}</svg>`;
const adminUiLanguage = 'uz-Cyrl';
const defaultContentLanguage = 'uz';
const adminCopy = window.HSKAI_ADMIN_I18N?.uz ?? {};
const t = key => adminCopy[key] ?? '—';
const btn = (label, action, variant='', disabled=false) => `<button class="btn ${variant}" data-action="${action}" ${disabled?'disabled':''}>${esc(t(label))}</button>`;
const state = {actor:null, phase:'loading', route:'home', statsTab:'overview', courseTab:'tracks', financeTab:'payments', marketingTab:'campaigns', period:'weekly', platform:'overall', rows:[], stats:null,
  query:'', segment:'all', platforms:[], platformCriterion:'presence', status:'pending', cursor:null, previous:[], next:null, error:null, approval:null, recoveryIssue:null, telegramRecoveryUnavailable:false, enrollment:false, enrollmentOptions:null};
let epoch=0, view=0, drawerId=0, confirmation=null, paymentPreview=null, reviewChoice=null, receiptLoaded=false, reviewId=null, signing=null, busy=false;
let publicRegistration=null, installPrompt=null, returnFocus=null, revokeTarget=null, revoking=false, feedbackUserId=null, inboxNextCursor=null, inboxUpdating=false, inboxUnread=null, pushChanging=false, pushReady=null;
let inboxAttachment=null;
let inboxLoadingMore=false,inboxListScrollTop=0,inboxRequestNonce=0,inboxBulkReading=false;
let inboxSource='all',inboxWindowBefore=null;
let inboxRefreshTimer=null,inboxRefreshControl=null;
let drawerBack=null, backSwipeInProgress=false, backSwipeStart=null, blockSwipeClickUntil=0, drawerScreens=[], drawerOutgoing=null, drawerGoingBack=false;
const sectionBackStack=[];
let automaticLoginAttempted=false, automaticLoginInProgress=false;
let editorBaseline=null, savedCloseTimer=null;
let freshLoginInProgress=false, resumeAuthenticationRequired=false, nativePasskey=null, loginAbort=null;
let approvalWatchTimer=null, approvalChecking=false;
let statisticsDownload=null;
let userFilterOpen=false;
// §7.1 Penpot "Танланган платформалар" / "Платформалар": a chip under the
// search opens one sheet; OR inside, AND with the segment and search.
const USER_PLATFORM_LEAVES=[['pwa','userPlatformPwa'],['unknown','userPlatformUnknown'],['android','userPlatformAndroid'],
  ['telegram_bot','userPlatformTelegramBot'],['telegram_miniapp','userPlatformMiniApp']];
const USER_PLATFORM_CRITERIA=[['presence','userCriterionPresence','userCriterionPresenceNote'],['reachable','userCriterionReachable','userCriterionReachableNote']];
function userPlatformSummary(list){
  if(!list.length)return t('userPlatformsAll');
  const names={pwa:'PWA',android:'Android',telegram_miniapp:'Mini App',telegram_bot:t('destTelegram'),unknown:t('userPlatformUnknown')};
  return list.map(item=>names[item]||item).join(' + ');
}
function userPlatformRow(){
  const criterion=USER_PLATFORM_CRITERIA.find(([key])=>key===state.platformCriterion)||USER_PLATFORM_CRITERIA[0];
  return `<div class="user-platform-row"><button type="button" class="platform-chip ${state.platforms.length?'is-active':''}" data-action="userPlatforms">${esc(state.platforms.length?userPlatformSummary(state.platforms):t('allPlatforms'))}${icon('down')}</button><span class="source-note">${state.platforms.length?`<b class="platform-scope">${esc(userPlatformSummary(state.platforms))} · </b>`:''}${esc(t('userCriterionPrefix'))}: ${esc(t(criterion[1]).toLocaleLowerCase(adminUiLanguage))}</span>${userActiveFilterChips()}</div>`;
}
// §7.3 (Penpot «Рўйхат · 2 платформа ва Pro», «Мос аккаунт йўқ»): the optional
// status filter is a removable chip; the platform scope is required context
// and is never cleared by «clear optional filters».
function userSegmentLabel(){return t((USER_SEGMENTS.find(([key])=>key===state.segment)||[])[1]||'userFilterAll');}
function userActiveFilterChips(){
  if(state.segment==='all')return '';
  const label=userSegmentLabel();
  return `<div class="active-filter-row"><button type="button" class="filter-chip" data-user-segment-remove aria-label="${esc(t('removeFilter'))}: ${esc(label)}">${esc(label)}<span aria-hidden="true">×</span></button></div>`;
}
function usersEmptyPanel(){
  if(!state.query&&state.segment==='all'&&!state.platforms.length)return statePanel('empty');
  const query=state.query?`<p>${esc(t('usersNoMatchQuery').replace('{query}',state.query))}</p>`:'';
  const widen=state.platforms.length?`<button type="button" class="btn" data-action="userSearchAllPlatforms">${esc(t('usersOtherPlatforms'))}</button>`:'';
  return `<section class="state-panel users-no-match"><h2>${esc(t('usersNoMatch'))}</h2>${query}<p class="source-note">${esc(t('usersFiltersKept'))}</p>${widen}</section>`;
}
function userPlatformSheet(){
  const chosen=new Set(state.platforms),reachable=state.platformCriterion==='reachable';
  const box=(value,label,extra='')=>`<label class="sheet-check"><input type="checkbox" data-sheet-platform="${value}" ${chosen.has(value)?'checked':''} ${extra}><span>${esc(t(label))}</span></label>`;
  const body=`<div class="form-field"><label for="userPlatformCriterion">${esc(t('userCriterionTitle'))}</label><select class="input" id="userPlatformCriterion">${USER_PLATFORM_CRITERIA.map(([key,label])=>`<option value="${key}" ${key===state.platformCriterion?'selected':''}>${esc(t(label))}</option>`).join('')}</select><p class="form-hint" id="userCriterionNote">${esc(t((USER_PLATFORM_CRITERIA.find(([key])=>key===state.platformCriterion)||USER_PLATFORM_CRITERIA[0])[2]))}</p></div>`
    +`<label class="sheet-check sheet-all"><input type="checkbox" id="userPlatformAll" ${chosen.size?'':'checked'}><span>${esc(t('userPlatformsAll'))}</span></label>`
    +`<div class="sheet-grid">${box('pwa','userPlatformPwa')}${box('unknown','userPlatformUnknown',reachable?'disabled':'')}</div>`
    +`<div class="sheet-grid"><div><p class="sheet-group">Android</p>${box('android','userPlatformAndroid')}</div><div><p class="sheet-group">Telegram</p>${box('telegram_bot','userPlatformTelegramBot')}${box('telegram_miniapp','userPlatformMiniApp')}</div></div>`
    +`<p class="form-hint">${esc(t('userPlatformsHint'))}</p><p class="platform-chip platform-summary" id="userPlatformSummary">${esc(userPlatformSummary(state.platforms))}</p>`;
  drawer('userPlatformsTitle',body,`<button class="btn primary" data-action="applyUserPlatforms">${esc(t('userPlatformsApply'))}</button>`,'user-platform-sheet');
}
function sheetPlatforms(){
  return USER_PLATFORM_LEAVES.map(([key])=>key).filter(key=>document.querySelector(`[data-sheet-platform="${key}"]`)?.checked&&!document.querySelector(`[data-sheet-platform="${key}"]`)?.disabled);
}
function syncUserPlatformSheet(changed){
  const all=$('userPlatformAll');if(!all)return;
  const reachable=$('userPlatformCriterion')?.value==='reachable';
  const unknown=document.querySelector('[data-sheet-platform="unknown"]');
  if(unknown){unknown.disabled=reachable;if(reachable)unknown.checked=false;}
  if(changed===all&&all.checked)document.querySelectorAll('[data-sheet-platform]').forEach(input=>input.checked=false);
  const list=sheetPlatforms();
  all.checked=!list.length;
  if($('userPlatformSummary'))$('userPlatformSummary').textContent=userPlatformSummary(list);
  const note=USER_PLATFORM_CRITERIA.find(([key])=>key===$('userPlatformCriterion')?.value);
  if(note&&$('userCriterionNote'))$('userCriterionNote').textContent=t(note[2]);
}
const USER_SEGMENTS=[['all','userFilterAll'],['active_today','userFilterActiveToday'],['paid','userFilterPaid'],['pending','userFilterPending'],['wants_pay','userFilterWantsPay'],['trial','userFilterTrial'],['free','userFilterFree'],['expired','userFilterExpired'],['blocked','userFilterBlocked'],['bot_blocked','userFilterBotBlocked'],['expiring_pro','analyticsExpiringPro']];
let managementDraft=null,managementReview=null,managementPreparing=false,preparingEditor=null;
let coursePolicyRevision=null,hsk30Baseline=null,lavaBaseline=null;
let courseData=null,courseLimitDraft=null,courseTrialDraft=null,courseLimitPlan='FREE';
let courseLimitTouched={FREE:false,TRIAL_ACTIVE:false};
let courseAnalytics=null,courseAnalyticsDays=30,courseAnalyticsLoading=false,courseAnalyticsToken=0;
let courseSalesMetrics=null,courseSalesLoading=false,courseSalesError=false,courseSalesToken=0;
let trialRiskRows=[],trialRiskPhase='idle',trialRiskRequest=null;
let managementMediaPreviewUrl=null, campaignMediaUpload=null;
let financePortfolio=null,financePortfolioLoading=false,financePortfolioRequest=0,financeEconomics=null,financeEconomicsRequest=0,shopEconomics=null,shopEconomicsRequest=0;
let feedbackLoadId=0;
const feedbackStats={source:'all',period:'weekly',data:null,loading:false,error:false};
class ApiError extends Error { constructor(code,status) { super(code);this.status=status; } }
function clearPrivate(phase) {
  stopApprovalWatch();stopInboxRefresh();
  cancelAdvancedAnalytics();cancelStatisticsDownload();feedbackLoadId++;
  feedbackStats.data=null;feedbackStats.loading=false;feedbackStats.error=false;
  epoch++;view++;sectionCache.clear();financePortfolioRequest++;financePortfolio=null;financePortfolioLoading=false;financeEconomicsRequest++;financeEconomics=null;shopEconomicsRequest++;shopEconomics=null;closeDrawer();drawerOutgoing=null;drawerScreens=[];sectionBackStack.length=0;inboxUnread=null;currentInboxRows=[];activeInboxDetail=null;inboxSource='all';inboxWindowBefore=null;pushReady=null;shopBridgeState={token:null,expiresAt:0,origin:null,overview:null,pauses:null,error:false};shopAlerts=null;shopPauseChange=null;resetShopSections();shopUi?.reset();state.actor=null;state.rows=[];state.stats=null;state.approval=null;state.recoveryIssue=null;state.telegramRecoveryUnavailable=false;state.enrollment=false;state.enrollmentOptions=null;
  resetTrialRisk();courseData=null;courseLimitDraft=null;courseTrialDraft=null;courseLimitTouched={FREE:false,TRIAL_ACTIVE:false};courseAnalytics=null;courseAnalyticsToken++;courseAnalyticsLoading=false;courseSalesMetrics=null;courseSalesLoading=false;courseSalesError=false;courseSalesToken++;state.phase=phase;state.error=null;render();maskNativePasskeyView(false);
}
function releaseManagementMediaPreview(){if(managementMediaPreviewUrl){URL.revokeObjectURL(managementMediaPreviewUrl);managementMediaPreviewUrl=null;}}
// Last verified answers of this signed-in page: a section opened again shows
// them at once and reads again behind them. Memory only: nothing is written to
// disk or to the service worker, and clearPrivate() drops it with the rest.
const SECTION_CACHE_MS=5*60*1000,sectionCache=new Map();
const cachedSection=key=>{const hit=sectionCache.get(key);return hit&&Date.now()-hit.at<SECTION_CACHE_MS?hit.data:null;};
function rememberSection(key,data){
  sectionCache.delete(key);sectionCache.set(key,{at:Date.now(),data});
  while(sectionCache.size>24)sectionCache.delete(sectionCache.keys().next().value);
}
const sameAnswer=(a,b,ignored=[])=>{const plain=value=>JSON.stringify(value,(key,item)=>ignored.includes(key)?undefined:item);return plain(a)===plain(b);};
// Anything not known to be a read may have changed the data, so it empties the
// cache. A new endpoint is therefore safe until it is listed here.
const readOnlyPath=/^(?:me|analytics|users\/(?:search|detail|payments)|payments\/(?:list|inspect-review)|inbox\/(?:list|unread-count|feedback-detail)|feedback\/categories|lava\/catalog|messages\/preview|push\/list|auth\/passkeys\/list|mcp\/authorizations|shop\/bridge\/assertion|hsk30\/analytics|[a-z0-9-]+\/read)$/;
const apiTransportErrors=new WeakSet();
async function api(path, body, {publicAuth=false, method='POST',rawBody=null,extraHeaders={},timeoutMs=15000,requestSignal=null}={}) {
  const current=epoch, control=new AbortController(), timer=setTimeout(()=>control.abort(),timeoutMs);
  const abortExternal=()=>control.abort();
  if(requestSignal?.aborted)control.abort();else requestSignal?.addEventListener('abort',abortExternal,{once:true});
  const changes=!readOnlyPath.test(path);if(changes)sectionCache.clear();
  try {
    const headers=method==='POST'?{'Content-Type':rawBody?rawBody.type:'application/json',...extraHeaders}:extraHeaders;
    const request={method,credentials:'same-origin',cache:'no-store',redirect:'error',
      headers,body:method==='POST'?(rawBody||JSON.stringify(body)):undefined,signal:control.signal};
    let response,data;
    try{response=await fetch('/api/admin/v1/'+path,request);}
    catch(error){if(error&&typeof error==='object')apiTransportErrors.add(error);throw error;}
    try{data=await response.json();}
    catch(error){
      if(response.ok){
        // A fresh prepare response can fail in the body stream after its
        // headers arrive. Invalid JSON (SyntaxError) is not a network retry.
        if((path==='messages/prepare'&&error instanceof TypeError)||
           (control.signal.aborted&&error.name==='AbortError'))apiTransportErrors.add(error);
        throw error;
      }
      // A server response keeps its HTTP status even when the body is empty
      // or not JSON. It is not the same as a rejected network request.
      data={};
    }
    if (epoch!==current) throw new ApiError('stale',0);
    if(!data||typeof data!=='object'||Array.isArray(data))data={};
    if (!response.ok || data.ok!==true) {
      if(response.status===401 && !publicAuth) { clearPrivate('signin');state.error='authExpired';render(); }
      const failure=new ApiError(typeof data.error==='string'&&data.error?data.error:'error',response.status);
      if(path==='me'&&response.status===401){
        failure.approvalHandoff=data.approval_handoff_present===true;
        failure.registrationHandoff=data.registration_handoff_present===true;
        failure.telegramRecoveryUnavailable=data.telegram_recovery_link_configured===false;
      }
      throw failure;
    }
    const {ok,...result}=data;return result;
  } catch(error) {
    if (epoch!==current) throw new ApiError('stale',0);
    throw error;
  } finally {if(changes)sectionCache.clear(); clearTimeout(timer);requestSignal?.removeEventListener('abort',abortExternal); }
}
let noticeTimer=null;
function clearNotice(){clearTimeout(noticeTimer);noticeTimer=null;$('notice')?.classList.remove('show');}
function showNotice(key) { showNoticeText(t(key)); }
function showNoticeText(text) { clearNotice();$('notice').textContent=text;$('notice').classList.add('show');noticeTimer=setTimeout(clearNotice,6000); }
function errorKey(error) {
  if(error?.name==='NotAllowedError'||error?.name==='AbortError') return 'passkeyCancelled';
  if(error?.message==='payment_qr_required')return 'paymentQrMissing';
  return error?.status===409?'changed':'error';
}
function telegramApprovalUrl(approval) {
  const raw=approval?.telegram_url, requestId=approval?.request_id;
  if(typeof raw!=='string'||typeof requestId!=='string'||!/^[0-9a-f-]{36}$/.test(requestId))return null;
  try {
    const url=new URL(raw);
    if(url.protocol!=='https:'||url.hostname!=='t.me'||url.port||url.username||url.password||
       url.hash||Array.from(url.searchParams).length!==1||url.searchParams.get('start')!=='admin_pwa_'+requestId||
       !/^\/[A-Za-z][A-Za-z0-9_]{4,31}$/.test(url.pathname))return null;
    return url.href;
  }catch(_){return null;}
}
function stopApprovalWatch() {
  if(approvalWatchTimer!==null)clearTimeout(approvalWatchTimer);
  approvalWatchTimer=null;
}
function watchApproval() {
  stopApprovalWatch();
  if(state.phase!=='approval'||document.hidden||!navigator.onLine)return;
  // Only one outstanding read; never poll while Telegram is in the foreground.
  approvalWatchTimer=setTimeout(()=>{approvalWatchTimer=null;checkApproval().catch(()=>{});},10000);
}
function adminLaunchScreen(){
  // Same seal shapes and timing as the Course Mini App splash. No wait timer:
  // authentication and API results replace this view immediately when ready.
  return '<main class="admin-launch-screen" role="status" aria-label="'+esc(t('loading'))+'">'+
    '<div class="admin-launch-stage"><div class="admin-launch-halo" aria-hidden="true"></div>'+
    '<div class="admin-launch-seal" aria-hidden="true"><div class="admin-launch-knot"><div class="admin-launch-spin">'+
    '<svg class="admin-launch-logo" viewBox="0 0 108 108" aria-hidden="true">'+
    '<defs><linearGradient id="admin-launch-casing" x1="0" y1="0" x2="108" y2="108" gradientUnits="userSpaceOnUse"><stop stop-color="var(--seal-red-light)"/><stop offset="1" stop-color="var(--seal-red-dark)"/></linearGradient>'+
    '<linearGradient id="admin-launch-gold" x1="0" y1="28" x2="0" y2="80" gradientUnits="userSpaceOnUse"><stop stop-color="var(--seal-gold-light)"/><stop offset="1" stop-color="var(--seal-gold-dark)"/></linearGradient></defs>'+
    '<g class="admin-launch-piece admin-launch-flat">'+
    '<path d="M39.5 35h29a4.5 4.5 0 0 1 4.5 4.5v29a4.5 4.5 0 0 1-4.5 4.5h-29a4.5 4.5 0 0 1-4.5-4.5v-29a4.5 4.5 0 0 1 4.5-4.5Z" fill="none" stroke="url(#admin-launch-casing)" stroke-width="9.5" stroke-linejoin="round"/>'+
    '<path d="M39.5 35h29a4.5 4.5 0 0 1 4.5 4.5v29a4.5 4.5 0 0 1-4.5 4.5h-29a4.5 4.5 0 0 1-4.5-4.5v-29a4.5 4.5 0 0 1 4.5-4.5Z" fill="none" stroke="url(#admin-launch-gold)" stroke-width="6" stroke-linejoin="round"/></g>'+
    '<g class="admin-launch-piece admin-launch-diagonal">'+
    '<path d="m57.18 30.31 20.51 20.51a4.5 4.5 0 0 1 0 6.36L57.18 77.69a4.5 4.5 0 0 1-6.36 0L30.31 57.18a4.5 4.5 0 0 1 0-6.36l20.51-20.51a4.5 4.5 0 0 1 6.36 0Z" fill="none" stroke="url(#admin-launch-casing)" stroke-width="9.5" stroke-linejoin="round"/>'+
    '<path d="m57.18 30.31 20.51 20.51a4.5 4.5 0 0 1 0 6.36L57.18 77.69a4.5 4.5 0 0 1-6.36 0L30.31 57.18a4.5 4.5 0 0 1 0-6.36l20.51-20.51a4.5 4.5 0 0 1 6.36 0Z" fill="none" stroke="url(#admin-launch-gold)" stroke-width="6" stroke-linejoin="round"/></g>'+
    '<g class="admin-launch-piece admin-launch-crossings">'+
    '<path d="M39.5 35h13.4M73 39.5v13.4M68.5 73H55.1M35 68.5V55.1" fill="none" stroke="url(#admin-launch-casing)" stroke-width="9.5"/>'+
    '<path d="M39.5 35h13.4M73 39.5v13.4M68.5 73H55.1M35 68.5V55.1" fill="none" stroke="url(#admin-launch-gold)" stroke-width="6"/></g></svg>'+
    '</div></div></div><div class="admin-launch-brandline"><p class="admin-launch-title">HSK AI</p>'+
    '<svg class="admin-launch-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+
    '<path d="M12 7v14"/><path d="M3 18V5a2 2 0 0 1 2-2h3a4 4 0 0 1 4 4 4 4 0 0 1 4-4h3a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2h-3a4 4 0 0 0-4 2 4 4 0 0 0-4-2H5a2 2 0 0 1-2-2Z"/></svg>'+
    '</div></div></main>';
}
function auth() {
  let content='';
  if(state.phase==='loading') return adminLaunchScreen();
  else if(state.phase==='offline') content=`<h1>${esc(t('offline'))}</h1><p>${esc(t('offlineHint'))}</p>${btn('retry','boot','primary')}`;
  else if(state.phase==='error') content=`<h1>${esc(t('error'))}</h1>${btn('retry','boot','primary')}`;
  else if(state.phase==='approval') {
    const telegramUrl=telegramApprovalUrl(state.approval);
    const link=telegramUrl?`<a class="btn primary" href="${esc(telegramUrl)}" target="_blank" rel="noopener noreferrer">${icon('send')}${esc(t('openTelegram'))}</a>`:`<p role="status">${esc(t('telegramUnavailable'))}</p>`;
    content=`<h1>${esc(t('approval'))}</h1><p>${esc(t('approvalHint'))}</p><p class="pairing-code">${esc(state.approval?.pairing_code)}</p><div class="approval-actions">${link}${btn('checkApproval','approval','',busy)}</div>`;
  }
  else if(state.phase==='enroll') {
    content='<h1>'+esc(t('enroll'))+'</h1><p>'+esc(t(state.enrollment?'ownerResumeEnrollmentHint':'enrollHint'))+
      '</p>'+btn('enroll','enroll','primary',busy);
  }
  else if(state.phase==='enrollmentUnconfirmed') {
    const restart=state.telegramRecoveryUnavailable?'':btn('ownerRestartRecovery','google','',busy);
    content='<h1>'+esc(t('ownerRecoverTitle'))+'</h1><p role="status">'+esc(t(state.recoveryIssue))+
      '</p>'+btn('signIn','signin','primary',busy)+restart;
  }
  else if(state.phase==='recoveryIssue') {
    const recover=state.recoveryIssue==='error'?btn('retry','approval','primary',busy):
      state.telegramRecoveryUnavailable
        ?'<p class="source-note" role="status">'+esc(t('telegramUnavailable'))+'</p>'
        :btn('ownerRestartRecovery','google','primary',busy);
    content='<h1>'+esc(t('ownerRecoverTitle'))+'</h1><p role="status">'+esc(t(state.recoveryIssue))+
      '</p>'+recover+btn('ownerReturnSignIn','ownerReturnSignIn','',busy);
  }
  else {
    const recovery=state.telegramRecoveryUnavailable
      ?`<div class="auth-telegram-status" role="status"><strong>${esc(t('telegramDown'))}</strong><span>${esc(t('telegramDownHint'))}</span></div>`
      :`<details><summary>${esc(t('google'))}</summary><p>${esc(t('googleHint'))}</p>${btn('googleStart','google','',busy)}</details>`;
    content=`<h1>${esc(t('signInTitle'))}</h1><p>${esc(t('passkeyHint'))}</p>${btn('signIn','signin','primary',busy)}${recovery}`;
  }
  return `<main class="auth-wrap"><section class="auth-panel"><div class="brand-logo"><img src="/admin/assets/icon.png" alt=""></div><p class="auth-brand">HSK AI</p>${state.error?`<p class="alert" role="alert">${esc(t(state.error))}</p>`:''}${content}</section></main>`;
}
let shopBridgeState={token:null,expiresAt:0,origin:null,overview:null,pauses:null,error:false};
// S41/D27: two business contexts in one panel. HSK AI keeps its seven routes;
// HSK AI SHOP shows exactly its four sections. Each context remembers its own
// last section; switching never carries a drawer, back step or Shop read over.
let shopSections={products:null,orders:null,demand:null},shopSectionToken=0;
function resetShopSections(){shopSections={products:null,orders:null,demand:null};shopSectionToken++;}
// The chosen business is a place, not private data: a lock, an update or a lost
// connection must not move the owner. The device keeps only this one word.
const BUSINESS_KEY='hskai.admin.business';
function lastBusiness(){try{return localStorage.getItem(BUSINESS_KEY)==='shop'?'shop':'hsk';}catch(_){return 'hsk';}}
function rememberBusiness(){try{localStorage.setItem(BUSINESS_KEY,workspaceContext);}catch(_){/* storage is off: the choice lasts until the app closes */}}
let workspaceContext=lastBusiness(),contextRoutes={hsk:'home',shop:'shopHome'};
const routes=[['home','home'],['stats','chart'],['users','users'],['payments','wallet'],['course','book'],['marketing','mega'],['system','settings']];
const shopRoutes=[['shopHome','home'],['shopProducts','bag'],['shopBatches','box'],['shopFinance','wallet'],['shopDemand','chart'],['shopSettings','settings']];
const shopRouteSection={shopHome:null,shopProducts:'products',shopBatches:'orders',shopFinance:'finance',shopDemand:'demand',shopSettings:null};
// Only Agent OAuth connections stay in the Shop's own settings; every other
// operational Shop section opens natively inside the Admin PWA (owner, 2026-12-30).
const shopAdminSections=[['shopOther',['settings']]];
const shopAllNativeSections=[
  ['shopBatches',[['carriers','carriers','box'],['batches','shipments','box'],['bundles','bundles','bag']]],
  ['shopFinance',[['finance-summary','financeSummary','chart'],['marketplace','laklakSales','chart'],['rewards','rewards','shield']]],
  ['shopOther',[['marketing','marketing','mega'],['recommendation-rules','recommendations','sliders'],['feedback','feedback','mega'],['ops-reports','opsReports','bell']]],
];
// Finished here, inside a section: search still finds them by name.
const shopInner=[['support','letters','mega'],['returns','returns','shield'],['intake','intake','link'],['catalog-jobs','tasks','clock'],['marketplace','laklakSales','chart'],
  ['carriers','carriers','box'],['batches','shipments','box'],['bundles','bundles','bag'],['finance-summary','financeSummary','chart'],['rewards','rewards','shield'],
  ['marketing','marketing','mega'],['recommendation-rules','recommendations','sliders'],['feedback','feedback','mega'],['ops-reports','opsReports','bell'],
  ['payments','payments','wallet'],['refunds','moneyBack','wallet'],['receiving','accounts','shield'],['finance-settings','limits','sliders'],['finance','ledger','chart']];
const shopAdminName=id=>t('shopAdmin_'+id.replaceAll('-','_'));
const shopAdminLink=id=>`<a class="management-row" data-shop-admin="${id}" href="${esc(state.actor.shop_origin)}/admin/${id}" target="_blank" rel="noopener noreferrer"><span class="management-row-icon">${icon('link')}</span><strong>${esc(shopAdminName(id))}</strong>${icon('chevron')}</a>`;
function shopBridgeAvailable(){return !!(state.actor?.shop_available&&typeof state.actor.shop_origin==='string'&&state.actor.shop_origin.startsWith('https://'));}
// After every sign-in: without a bridge the Shop cannot open, so HSK AI does.
function settleBusiness(){
  workspaceContext=lastBusiness()==='shop'&&shopBridgeAvailable()?'shop':'hsk';
  if(!visibleRoutes().some(([key])=>key===state.route))state.route=workspaceContext==='shop'?contextRoutes.shop:'home';
}
function inShopContext(){return workspaceContext==='shop'&&shopBridgeAvailable();}
function isShopRoute(route){return Object.prototype.hasOwnProperty.call(shopRouteSection,route);}
function visibleRoutes(){return inShopContext()?shopRoutes:routes;}
function defaultRoute(){return inShopContext()?'shopHome':'home';}
// Tapping the business name opens the HSK AI / HSK AI SHOP choice. A Shop
// that is not connected stays visible as «not connected» and cannot be chosen.
function brandSwitch(place){
  const current=inShopContext()?'shop':'hsk',menuId='contextMenu-'+place;
  const option=(id,label)=>{
    const connected=id==='hsk'||shopBridgeAvailable();
    return `<button type="button" role="menuitemradio" tabindex="-1" aria-checked="${current===id}" data-workspace-context="${id}" ${connected?'':'disabled aria-disabled="true"'}><span>${esc(t(label))}</span>${connected?(current===id?icon('check'):''):`<small class="context-status">${esc(t('contextNotConnected'))}</small>`}</button>`;
  };
  return `<div class="header-dropdown context-dropdown"><button type="button" class="brand-switch" data-menu-toggle="${menuId}" aria-controls="${menuId}" aria-haspopup="menu" aria-expanded="false" aria-label="${esc(t('workspaceContext'))}: ${esc(t(current==='shop'?'contextShop':'contextHsk'))}" ${busy?'disabled':''}><span class="brand-title">${esc(t(current==='shop'?'contextShop':'contextHsk'))}</span><span class="brand-chevron">${icon('down')}</span></button><div class="action-menu context-menu" id="${menuId}" role="menu" aria-label="${esc(t('workspaceContext'))}" hidden>${option('hsk','contextHsk')}${option('shop','contextShop')}</div></div>`;
}
async function switchContext(next){
  if(!state.actor||!['hsk','shop'].includes(next)||next===workspaceContext)return;
  if(next==='shop'&&!shopBridgeAvailable())return;
  contextRoutes[workspaceContext]=state.route;
  cancelStatisticsDownload();feedbackLoadId++;feedbackStats.data=null;feedbackStats.loading=false;
  closeDrawer();sectionBackStack.length=0;
  // No Shop data survives a context change: the next visit reads it again.
  shopBridgeState.overview=null;shopBridgeState.pauses=null;shopBridgeState.error=false;resetShopSections();shopUi?.reset();
  workspaceContext=next;rememberBusiness();
  const remembered=contextRoutes[next];
  state.route=visibleRoutes().some(([key])=>key===remembered)?remembered:defaultRoute();
  state.cursor=null;state.previous=[];state.query='';state.segment='all';state.platforms=[];state.platformCriterion='presence';userFilterOpen=false;
  await load();
}
function filterSectionSearch(){
  const input=$('sectionSearchInput'),results=$('sectionSearchResults'),empty=$('sectionSearchEmpty');
  if(!state.actor||!input||!results||!empty)return;
  const query=input.value.trim().toLocaleLowerCase(adminUiLanguage);
  const matches=visibleRoutes().filter(([route])=>t(route).toLocaleLowerCase(adminUiLanguage).includes(query)||route.includes(query));
  const elsewhere=inShopContext()&&query?shopAdminSections.flatMap(([,ids])=>ids).filter(id=>shopAdminName(id).toLocaleLowerCase(adminUiLanguage).includes(query)):[];
  const inner=inShopContext()&&query?shopInner.filter(([id])=>shopAdminName(id).toLocaleLowerCase(adminUiLanguage).includes(query)):[];
  results.innerHTML=matches.map(([route,glyph])=>managementRow(t(route),`data-route="${route}"`,glyph)).join('')+inner.map(([id,verb,glyph])=>managementRow(shopAdminName(id),`data-shop="${verb}"`,glyph)).join('')+elsewhere.map(shopAdminLink).join('');
  const found=matches.length+inner.length+elsewhere.length;
  results.hidden=!found;
  empty.textContent=found?(elsewhere.length?t('shopAdminNote'):''):t('sectionSearchNoMatch');
}
function openSectionSearch(){
  if(!state.actor)return;
  if(inShopContext())void loadShopUi().catch(()=>{});
  if($('overlay')){$('sectionSearchInput')?.focus();return;}
  drawer('sectionSearch',`<div class="form-field"><label for="sectionSearchInput">${esc(t('find'))}</label><input class="input" id="sectionSearchInput" type="search" maxlength="64" autocomplete="off" aria-controls="sectionSearchResults"></div><div id="sectionSearchResults" class="management-list"></div><p id="sectionSearchEmpty" class="source-note" role="status"></p>`);
  $('drawerFoot').hidden=true;
  filterSectionSearch();
  $('sectionSearchInput').focus();
}
async function navigateSection(route){
  if(!state.actor||!visibleRoutes().some(([key])=>key===route))return;
  const fromSearch=!!$('sectionSearchInput');
  if(fromSearch&&state.route===route){closeDrawer();return;}
  if(state.route!==route)pushSectionBack();
  cancelStatisticsDownload();feedbackLoadId++;feedbackStats.data=null;feedbackStats.loading=false;
  closeDrawer();state.route=route;state.marketingTab='campaigns';if(state.route==='payments')state.financeTab='payments';state.cursor=null;state.previous=[];state.query='';state.segment='all';state.platforms=[];state.platformCriterion='presence';userFilterOpen=false;
  await load();
  if(fromSearch&&state.actor&&state.route===route&&!$('overlay')){
    const title=document.querySelector('.topbar .page-title');
    if(title){title.tabIndex=-1;title.focus({preventScroll:true});}
  }
}
// The bell counts what its own list holds: HSK AI messages, or the Shop's.
function bellBadge(){
  const count=inShopContext()?shopInboxCount():inboxUnread?.capped?'99+':inboxUnread?.unread_count;
  return count?`<span class="top-icon-badge" aria-hidden="true">${esc(count)}</span>`:'';
}
function pushQuickButton(){
  if(!state.actor?.push_available||!pushReady||pushReady.epoch!==epoch||Notification.permission==='denied')return '';
  return `<button type="button" class="btn push-quick-enable" data-action="pushEnable" aria-label="${esc(t('pushEnable'))}" title="${esc(t('pushEnable'))}">${icon('bell')}<span>${esc(t('pushEnable'))}</span></button>`;
}
function updatePushQuickButton(){
  const tools=document.querySelector('.header-tools');
  if(!tools)return;
  tools.querySelector('.push-quick-enable')?.remove();
  const bell=tools.querySelector('button[data-action="feedback"]');
  if(bell)bell.insertAdjacentHTML('beforebegin',pushQuickButton());
}
function render() {
  document.documentElement.lang=adminUiLanguage;document.title=t('appTitle');
  if(!state.actor) { $('root').innerHTML=auth();return; }
  const currentRoutes=visibleRoutes();
  const navButton=([route,glyph])=>`<button data-route="${route}" class="${state.route===route?'active':''}" ${state.route===route?'aria-current="page"':''}>${icon(glyph)}${esc(t(route))}</button>`;
  const navigation=currentRoutes.map(navButton).join('');
  // Penpot shell: every bottom tab carries its short name; the filters of Home
  // and Statistics are a second header row on phones and inline on desktop.
  const tabLabel=route=>t({home:'navHome',stats:'navStats',users:'navUsers',shopHome:'navHome',shopProducts:'navShopProducts',shopBatches:'navShopOrders',shopDemand:'navShopDemand'}[route]||route);
  const mobileNav=currentRoutes.slice(0,4).map(([route,glyph])=>`<button type="button" data-route="${route}" aria-label="${esc(t(route))}" title="${esc(t(route))}" class="${state.route===route?'active':''}" ${state.route===route?'aria-current="page"':''}>${icon(glyph)}<span>${esc(tabLabel(route))}</span></button>`).join('')
    +`<button type="button" data-action="more" aria-label="${esc(t('more'))}" title="${esc(t('more'))}" class="${['course','marketing','system','shopDemand','shopSettings'].includes(state.route)?'active':''}" ${busy?'disabled':''}>${icon('dots')}<span>${esc(t('more'))}</span></button>`;
  const sideLink=(label,action,glyph)=>`<button type="button" class="side-link" data-action="${action}">${icon(glyph)}<span>${esc(t(label))}</span></button>`;
  const filtered=['home','stats'].includes(state.route);
  const inner=state.route==='marketing'&&state.marketingTab==='placements';
  const platformTool=state.route==='users'?`<button type="button" class="top-icon-btn header-platform-btn ${state.platforms.length?'is-active':''}" data-action="userPlatforms" aria-label="${esc(t('userPlatformsTitle'))}: ${esc(userPlatformSummary(state.platforms))}">${icon('devices')}${state.platforms.length?`<b>${state.platforms.length}</b>`:icon('down')}</button>`:'';
  $('root').innerHTML=`<div class="app"><aside class="sidebar"><div class="brand"><div class="brand-logo"><img src="/admin/assets/icon.png" alt=""></div><div class="brand-text">${brandSwitch('side')}<div class="brand-sub">Бошқарув</div></div></div><p class="nav-cap">${esc(t('sections'))}</p><nav class="nav">${navigation}</nav><div class="side-foot"><p>${esc(t('directoryAccount'))} · ${state.actor.user_id}</p>${state.actor.mcp_available?sideLink('mcpConnections','mcpConnections','link'):''}${state.actor.push_available?sideLink('pushTitle','pushSettings','bell'):''}${sideLink('logout','logout','logout')}</div></aside><div class="workspace"><header class="topbar ${filtered?'has-filters':''}"><div class="topbar-context">${inner?`<button type="button" class="top-icon-btn page-back" data-action="sectionBack" aria-label="${esc(t('back'))}">${icon('back')}</button>`:''}<h1 class="page-title">${esc(t(state.route==='home'?'workspace':state.route))}</h1></div>${filtered?`<div class="topbar-filters">${filters()}</div>`:''}<div class="header-tools">${platformTool}${pushQuickButton()}<button type="button" class="top-icon-btn" data-action="sectionSearch" aria-label="${esc(t('sectionSearch'))}" title="${esc(t('sectionSearch'))}" aria-keyshortcuts="Control+K Meta+K">${icon('search')}</button><button class="top-icon-btn" data-action="feedback" aria-label="${esc(t('feedback'))}">${icon('bell')}${bellBadge()}</button><button type="button" class="top-icon-btn" data-action="openSettings" aria-label="${esc(t('system'))}" title="${esc(t('system'))}">${icon('settings')}</button></div></header><main class="main" id="content">${content()}</main></div></div><nav class="mobile-tabs" aria-label="${esc(t('sections'))}">${mobileNav}</nav>`;
  $('root').inert=!!$('overlay');
}
const platformChoices=()=>[['overall',t('allPlatforms')],['android','Android'],['telegram','Telegram Mini App'],['macos','macOS'],['windows','Windows'],['iphone_pwa','iPhone PWA']];
function filters() {
  const platforms=platformChoices(),current=(platforms.find(([id])=>id===state.platform)||platforms[0])[1];
  const item=(attribute,id,label,chosen)=>`<button role="menuitem" tabindex="-1" ${attribute}="${id}" class="${chosen?'chosen':''}"><span>${esc(label)}</span>${chosen?icon('check'):''}</button>`;
  return `<div class="header-dropdown"><button class="header-control period-control" data-action="period" data-menu-toggle="periodMenu" aria-controls="periodMenu" aria-haspopup="menu" aria-expanded="false">${icon('clock')}<strong>${esc(t(state.period))}</strong>${icon('down')}</button><div class="header-menu action-menu" id="periodMenu" role="menu" aria-label="${esc(t('period'))}" hidden>${['weekly','monthly','all_time'].map(id=>item('data-period',id,t(id),state.period===id)).join('')}</div></div><div class="header-dropdown platform-dropdown"><button class="header-control platform-control" data-action="platform" data-menu-toggle="platformMenu" aria-controls="platformMenu" aria-haspopup="menu" aria-expanded="false" aria-label="${esc(t('platform'))}: ${esc(current)}">${icon('filter')}<strong>${esc(current)}</strong>${icon('down')}</button><div class="header-menu action-menu platform-menu" id="platformMenu" role="menu" aria-label="${esc(t('platform'))}" hidden>${platforms.map(([id,name])=>item('data-platform',id,name,state.platform===id)).join('')}</div></div>`;
}
function actionMenu(id,items,label='moreActions',download=false){
  return `<div class="action-disclosure"><button type="button" class="btn action-menu-trigger ${download?'download-trigger':'icon-only'}" data-menu-toggle="${id}" aria-controls="${id}" aria-haspopup="menu" aria-expanded="false" aria-label="${esc(t(label))}" ${download&&statisticsDownload?'disabled aria-busy="true"':''}>${icon(download?'download':'more')}${download?`<span>${esc(t(label))}</span>`:''}</button><div class="action-menu" id="${id}" role="menu" aria-label="${esc(t(label))}" hidden>${items}</div></div>`;
}
// Penpot «Ҳисобот»: the two formats are two plain buttons.
function exportButtons(){
  return `<div class="statistics-export export-pair">${['json','csv'].map(format=>`<button type="button" class="btn soft" data-export-format="${format}" aria-label="${esc(t(format==='json'?'exportJson':'exportCsv'))}" ${statisticsDownload?'disabled aria-busy="true"':''}>${format.toUpperCase()}</button>`).join('')}</div>`;
}
function exportMenu(dataset){
  const attribute=dataset==='economics'?'data-economics-export':dataset==='feedback'?'data-feedback-export':dataset==='learning_loop'?'data-loop-export':'data-export-format';
  const items=['json','csv'].map(format=>`<button type="button" role="menuitem" tabindex="-1" ${attribute}="${format}" ${statisticsDownload?'disabled':''}>${esc(t(format==='json'?'exportJson':'exportCsv'))}</button>`).join('');
  return actionMenu(dataset==='economics'?'economicsExportMenu':dataset==='feedback'?'feedbackExportMenu':dataset==='learning_loop'?'learningLoopExportMenu':'statisticsExportMenu',items,'download',true);
}
function closeActionMenus(restoreFocus=false){
  let trigger;
  document.querySelectorAll('.action-menu:not([hidden])').forEach(menu=>{
    const button=menu.parentElement.querySelector('[data-menu-toggle]');
    menu.hidden=true;button?.setAttribute('aria-expanded','false');trigger=button;
  });
  if(restoreFocus&&trigger?.isConnected)trigger.focus();
  return !!trigger;
}
function toggleActionMenu(button,last=false){
  const menu=$(button.dataset.menuToggle);if(!menu)return;
  const opening=menu.hidden;closeActionMenus();if(!opening)return;
  menu.classList.remove('opens-up');menu.hidden=false;button.setAttribute('aria-expanded','true');
  const bounds=menu.getBoundingClientRect(),anchor=button.getBoundingClientRect();
  const bottom=Math.min(innerHeight,button.closest('.drawer-content')?.getBoundingClientRect().bottom??innerHeight);
  if(bounds.bottom>bottom-8&&anchor.top>bounds.height+8)menu.classList.add('opens-up');
  const items=[...menu.querySelectorAll('button:not(:disabled)')];
  (last?items.at(-1):items[0])?.focus();
}
function filterSelect(id,label,value,options){
  return `<label class="compact-filter" for="${id}"><span>${esc(t(label))}</span><select id="${id}">${options.map(([key,text])=>`<option value="${key}" ${value===key?'selected':''}>${esc(t(text))}</option>`).join('')}</select></label>`;
}
// Placeholders with the geometry of the screen they stand for, so nothing
// jumps when the answer arrives. Screen readers get one status, not shapes.
function skeleton(kind='panel'){
  const bar=size=>`<i class="sk sk-${size}"></i>`,times=(count,html)=>html.repeat(count);
  const figure=`<div class="sk-card">${bar('half')}${bar('figure')}</div>`;
  const row=`<div class="sk-row"><span>${bar('half')}${bar('third')}</span>${bar('pill')}</div>`;
  const card=`<div class="sk-card">${bar('title')}${bar('full')}${bar('half')}</div>`;
  const rows=count=>`<div class="sk-rows">${times(count,row)}</div>`;
  const shapes={
    home:`<div class="grid metrics home-metrics">${times(4,figure)}</div>${rows(1)}`,
    shop:`<div class="grid metrics shop-metrics">${times(4,figure)}</div>${bar('title')}${rows(2)}`,
    cards:times(2,card),list:rows(6),rows:rows(3),
    panel:`${bar('title')}${bar('full')}${bar('half')}${rows(3)}`,
  };
  return `<section class="skeleton" role="status" data-skeleton="${esc(kind)}"><span class="screen-reader">${esc(t('loading'))}</span><div class="sk-shapes" aria-hidden="true">${shapes[kind]||shapes.panel}</div></section>`;
}
// A change being saved is not a page being read: it keeps its words.
const savingPanel=()=>`<section class="state-panel" role="status"><h2>${esc(t('loading'))}</h2></section>`;
function statePanel(key, hint='', retry=false) { if(key==='loading')return skeleton(); return `<section class="state-panel"><h2>${esc(t(key))}</h2>${hint?`<p>${esc(t(hint))}</p>`:''}${retry?btn('retry','reload','primary'):''}</section>`; }
function metric(label,value,glyph='chart',reason=null) { return `<div class="metric"${reason?` data-state="${esc(reason)}"`:''}><div class="metric-top"><span>${esc(t(label))}</span><span class="metric-icon">${icon(glyph)}</span></div>${reason?`<div class="metric-value metric-state">${esc(t(stateLabels[reason]))}</div>`:`<div class="metric-value">${esc(value ?? '—')}</div>`}</div>`; }
// Server metric states: a value outside its verified scope is never a number or zero.
const stateLabels={no_data:'analyticsStateNoData',not_instrumented:'analyticsStateNotInstrumented',attribution_not_audited:'analyticsStateNotAudited',detail_limited:'analyticsStateDetailLimited',not_applicable:'analyticsStateNotApplicable'};
function metricReason(key){const s=key&&state.stats?.metric_states?.[key];return !s||s.state==='available'?null:stateLabels[s.reason]?s.reason:'no_data';}
function stateBlock(key){const reason=metricReason(key)||'no_data';return `<p class="analytics-state" data-state="${esc(reason)}">${esc(t(stateLabels[reason]))}</p>`;}
// Platform views: a metric this platform can never show is listed once under the
// tab, not drawn as a filler card or row. Overall and «no data yet» keep their place.
const scopedOutReasons=['not_instrumented','attribution_not_audited','not_applicable'];
let omittedMetrics=[];
function scopedOut(key,label){
  const reason=metricReason(key);
  if(state.platform==='overall'||!scopedOutReasons.includes(reason))return false;
  if(label&&!omittedMetrics.some(row=>row[1]===label))omittedMetrics.push([reason,label]);
  return true;
}
function omittedDisclosure(){
  const groups=scopedOutReasons.map(reason=>[reason,omittedMetrics.filter(row=>row[0]===reason).map(row=>t(row[1]))]).filter(group=>group[1].length);
  return groups.length?`<details class="stat-details analytics-omitted"><summary>${esc(t('analyticsOmittedForPlatform'))} · ${omittedMetrics.length}</summary><div>${groups.map(([reason,labels])=>`<p data-state="${esc(reason)}"><strong>${esc(t(stateLabels[reason]))}:</strong> ${esc(labels.join(', '))}</p>`).join('')}</div></details>`:'';
}
function sinceLine(m,key,label){const at=m.attributed_since?.[key];return at?`<p class="source-note analytics-since">${label?`${esc(t(label))} · `:''}${esc(t('analyticsAttributedSince'))}: ${esc(date(at))}</p>`:'';}

const feedbackCategoryLabels={
  price:'feedbackCatPrice',limits:'feedbackCatLimits',unclear:'feedbackCatUnclear',
  pace:'feedbackCatPace',other:'feedbackCatOther',unclassified:'feedbackCatUnclassified',
  low_rating:'feedbackCatLow',neutral_rating:'feedbackCatNeutral',
  positive_rating:'feedbackCatPositive',unclassified_rating:'feedbackCatUnclassified',
  reported_issue:'feedbackCatAndroid'
};
function feedbackPanel(){
  if(state.route!=='stats')return '';
  const d=feedbackStats.data;
  let result='<section class="stat-detail feedback-analysis"><h2>'+esc(t('feedbackAnalysis'))+'</h2><div class="feedback-analysis-controls">';
  result+=filterSelect('feedbackPeriod','feedbackPeriod',feedbackStats.period,[['weekly','weekly'],['monthly','monthly']]);
  result+=filterSelect('feedbackSource','source',feedbackStats.source,[['all','all'],['bot','botFeedback'],['release','releaseFeedback'],['android','inboxAndroid']]);
  result+='</div>';
  if(feedbackStats.loading)result+='<p role="status">'+esc(t('loading'))+'</p>';
  else if(feedbackStats.error)result+='<p role="alert">'+esc(t('error'))+'</p><button class="btn" data-feedback-retry="1">'+esc(t('retry'))+'</button>';
  else if(d){
    result+='<div class="feedback-analysis-grid">';
    for(const source of d.sources){
      const label=source.source==='bot'?'botFeedback':source.source==='release'?'releaseFeedback':'inboxAndroid';
      result+='<section class="feedback-analysis-source"><h3>'+esc(t(label))+'</h3><p class="source-note">'+esc(t('feedbackScanned'))+': '+esc(source.records_scanned)+'</p>';
      if(!source.categories.length)result+='<p class="source-note">'+esc(t('empty'))+'</p>';
      else{
        result+='<ul class="feedback-analysis-list">';
        for(const row of source.categories)result+='<li><span>'+esc(t(feedbackCategoryLabels[row.category]||'feedbackCatUnclassified'))+'</span><strong>'+esc(row.count)+'</strong></li>';
        result+='</ul>';
      }
      if(source.truncated)result+='<p class="source-note">'+esc(t('feedbackTruncated'))+'</p>';
      result+='</section>';
    }
    result+='</div><p class="source-note">'+esc(t('feedbackSampled'))+' · '+esc(t('updated'))+': '+esc(date(d.generated_at))+'</p>';
    result+='<div class="feedback-analysis-download">'+exportMenu('feedback')+'</div>';
  }
  return result+'</section>';
}
function refreshFeedbackPanel(){
  // Feedback IO must not replace unrelated controls or close an export menu.
  const panel=document.querySelector('.feedback-analysis');
  if(panel&&state.route==='stats')panel.outerHTML=feedbackPanel();
}
async function loadFeedbackStats(){
  if(!state.actor||state.route!=='stats'||state.statsTab!=='report'||feedbackStats.loading)return;
  const id=++feedbackLoadId,at=epoch,seen=view;
  const source=feedbackStats.source,period=feedbackStats.period;
  feedbackStats.loading=true;feedbackStats.error=false;refreshFeedbackPanel();
  try{
    const d=await api('feedback/categories',{source,period});
    if(id!==feedbackLoadId||at!==epoch||seen!==view||state.route!=='stats'||!state.actor)return;
    if(d.schema!=='hskai_feedback_categories_v1'||!Array.isArray(d.sources))throw Error('invalid_feedback');
    feedbackStats.data=d;
  }catch(error){
    if(id!==feedbackLoadId||at!==epoch||seen!==view||state.route!=='stats'||!state.actor)return;
    feedbackStats.data=null;feedbackStats.error=true;
  }finally{
    if(id===feedbackLoadId&&at===epoch&&seen===view&&state.route==='stats'&&state.actor){
      feedbackStats.loading=false;refreshFeedbackPanel();
    }
  }
}

function statsCategoryNav(){
  const choices=[['overview','statsTabOverview'],['course','statsTabCourse'],['platform','statsTabPlatforms'],['funnel','statsTabConversion'],['money','statsTabFinance'],['sources','statsTabSources'],['report','statsTabReport']];
  return `<div class="stats-tabs-row"><div class="subtabs stats-category-tabs" role="tablist" aria-label="${esc(t('stats'))}">${choices.map(([id,label])=>`<button type="button" role="tab" class="subtab ${state.statsTab===id?'active':''}" data-stats-tab="${id}" aria-selected="${state.statsTab===id}" tabindex="${state.statsTab===id?'0':'-1'}">${esc(t(label))}</button>`).join('')}</div></div>`;
}


function analyticPanel(title,body,note='',hint=''){
  return `<section class="panel analytics-panel"><div class="panel-title"><h2>${esc(t(title))}</h2></div>${hint?`<p class="panel-hint">${esc(t(hint))}</p>`:''}${body}${note?`<p class="source-note">${esc(t(note))}</p>`:''}</section>`;
}
// Penpot keeps two short cards per tab; the remaining verified tables open here.
let statsMoreOpen=false;
function moreStats(body){return body?`<details class="link-details stats-more" data-stats-more ${statsMoreOpen?'open':''}><summary class="link-card"><span><strong>${esc(t('statsMore'))}</strong></span>${icon('chevron')}</summary><div class="link-details-body">${body}</div></details>`:'';}
const number=value=>typeof value==='number'&&Number.isFinite(value)?new Intl.NumberFormat(adminUiLanguage,{maximumFractionDigits:2}).format(value):'—';
const percent=value=>value===null||value===undefined?'—':number(value)+'%';
const usd=(value,precise=false)=>value===null||value===undefined?'—':new Intl.NumberFormat(adminUiLanguage,{minimumFractionDigits:2,maximumFractionDigits:precise?8:2}).format(value)+' USD';
const seconds=value=>{if(value===null||value===undefined)return '—';let remaining=Math.max(0,Math.round(value)),parts=[];for(const [unit,size] of [['analyticsDays',86400],['analyticsHours',3600],['analyticsMinutes',60],['analyticsSeconds',1]]){const amount=Math.floor(remaining/size);remaining%=size;if(amount||(size===1&&!parts.length))parts.push(number(amount)+' '+t(unit));if(parts.length===2)break;}return parts.join(' ');};
function analyticCards(title,fields,note=''){const rows=analyticRows(fields);return rows?analyticPanel(title,rows,note):'';}
function analyticRows(fields){return fields.filter(([label,,key])=>!scopedOut(key,label)).map(([label,value,key])=>{const reason=metricReason(key);return `<div class="stat-info-row"${reason?` data-state="${esc(reason)}"`:''}><span>${esc(t(label))}</span>${reason?`<strong class="state-text">${esc(t(stateLabels[reason]))}</strong>`:`<strong>${esc(value??'—')}</strong>`}</div>`;}).join('');}
function analyticTable(headers,rows){return `<div class="table-wrap analytics-table-wrap"><table class="data-table stat-table"><thead><tr>${headers.map(h=>`<th scope="col">${esc(t(h))}</th>`).join('')}</tr></thead><tbody>${rows.map(cells=>`<tr>${cells.map(c=>`<td>${esc(c??'—')}</td>`).join('')}</tr>`).join('')||`<tr><td colspan="${headers.length}">${esc(t('empty'))}</td></tr>`}</tbody></table></div>`;}
// Penpot chart: labelled scale at the left, one bar per day, today highlighted.
// Percent x and pixel y keep the labels readable at every panel width.
function activityChart(activity){
  const points=activity?.points||[],max=Math.max(1,...points.map(p=>p.accounts));
  const rough=max/3,power=10**Math.floor(Math.log10(rough)),step=Math.max(1,[1,2,2.5,5,10].map(n=>n*power).find(n=>n>=rough&&Number.isInteger(n))||Math.ceil(rough));
  const top=step*3,y=value=>140-132*value/top,ticks=[3,2,1,0].map(n=>n*step),slot=100/Math.max(points.length,1);
  const axis=`<svg class="activity-axis" width="34" height="166" aria-hidden="true">${ticks.map(value=>`<text x="28" y="${y(value)+3.5}" text-anchor="end">${esc(number(value))}</text>`).join('')}</svg>`;
  const bars=points.map((p,i)=>`<g><title>${esc(p.date)} · ${esc(number(p.accounts))}</title><rect class="activity-bar ${i===points.length-1?'last':''}" x="${(i*slot+slot*.22).toFixed(2)}%" y="${y(p.accounts).toFixed(1)}" width="${(slot*.56).toFixed(2)}%" height="${(140-y(p.accounts)).toFixed(1)}" rx="4"/>${points.length<=7||i%5===0||i===points.length-1?`<text x="${(i*slot+slot/2).toFixed(2)}%" y="160" text-anchor="middle">${esc(points.length<=7?String(Number(p.date.slice(8))):p.date.slice(8)+'.'+p.date.slice(5,7))}</text>`:''}</g>`).join('');
  return `<div class="activity-chart">${axis}<svg class="activity-plot" height="166" role="img" aria-label="${esc(t('analyticsLearningActivity'))} · ${esc(t(points.length===7?'weekly':'monthly'))}"><title>${esc(t('analyticsLearningActivity'))}</title>${ticks.map(value=>`<line class="activity-grid" x1="0" x2="100%" y1="${y(value)}" y2="${y(value)}"/>`).join('')}${bars}</svg></div>`;
}
function analyticTrack(label,value,total){const width=typeof value==='number'&&total>0?Math.min(100,100*value/total):0;return `<div class="stat-step"><div class="stat-step-label"><strong>${esc(t(label))}</strong><span>${esc(number(value))}</span></div><svg class="analytics-track" viewBox="0 0 100 2" preserveAspectRatio="none" aria-hidden="true"><rect width="100" height="2" rx="1" class="track-bg"/><rect width="${width}" height="2" rx="1" class="track-fill"/></svg></div>`;}
function analyticsFooter(data){return `<p class="source-note analytics-age">${esc(date(data.generated_at))} ${esc(t('statsAsOf'))} · ${esc(t('analyticsDailyCache'))}</p>`;}
// Penpot «Таҳлиллар · Платформалар»: one row per platform with its active
// accounts for the period actually measured. Rows are not additive (one account
// may use several platforms); unknown stays its own row and is never zero.
function platformActivityRows(m){
  const names={android:'analyticsAndroid',iphone_pwa:'analyticsIphonePwa',macos:'analyticsMac',windows:'analyticsWindows',telegram:'analyticsTelegram'};
  const cards=Object.fromEntries((m.platforms||[]).map(row=>[row.platform,row]));
  const weekly=state.period==='weekly';
  const value=(row,key)=>Number.isInteger(row?.[key])?number(row[key]):null;
  const order=state.platform==='overall'?['android','iphone_pwa','macos','windows','telegram']:[state.platform].filter(key=>names[key]);
  const rows=order.map(key=>{
    const row=cards[key];
    // Telegram has 30-day foreground presence only; other platforms rolling 7/30 days.
    const count=key==='telegram'?(weekly?null:value(row,'foreground_accounts_30d')):value(row,weekly?'active_wau':'active_mau');
    return [t(names[key]),count??'—',count===null?'—':t(weekly?'weekly':'monthly')];
  });
  if(state.platform==='overall')rows.push([t('analyticsUnknown'),'—',t('analyticsStateNoData')]);
  return rows;
}
function platformCards(m){
  const names={telegram:'analyticsTelegram',android:'analyticsAndroid',macos:'analyticsMac',windows:'analyticsWindows',iphone_pwa:'analyticsIphonePwa'};
  const active=row=>[['analyticsDau',number(row.active_dau)],['active7',number(row.active_wau)],['active30',number(row.active_mau)]];
  // The PWA has no device inventory; its card is foreground opens only.
  const cards=(m.platforms||[]).map(row=>analyticPanel(names[row.platform]||'analyticsUnknown',
    analyticRows(row.platform==='iphone_pwa'?active(row):[['installedDevices',number(row.devices)],['installedUsers',number(row.accounts)],
      ...(row.platform==='telegram'?[['analyticsForeground30',number(row.foreground_accounts_30d)]]:
        [...active(row),['analyticsOnline30',number(row.online_devices_30d)]])]))).join('');
  if(metricReason('versions')==='not_applicable')return `<div class="grid analytics-platform-grid">${cards}</div>`;
  return `<div class="grid analytics-platform-grid">${cards}</div>`+analyticPanel('analyticsVersions',analyticTable(['platform','analyticsVersion','installedDevices','installedUsers'],(m.versions||[]).map(row=>[t('analytics'+({android:'Android',macos:'Mac',windows:'Windows'}[row.platform]||'Unknown')),row.version==='unknown'?t('analyticsUnknown'):row.version,number(row.devices),number(row.accounts)])),'analyticsPlatformNote');
}
function platformAnalytics(m){
  // A single selected platform keeps its detailed card (inventory and activity).
  if(state.platform!=='overall')return platformCards(m);
  const rows=platformActivityRows(m),table=analyticTable(['platform','analyticsAccounts','analyticsPeriodShort'],rows)
    .replace('stat-table','stat-table platform-activity').replace(/<tr>(?=<td>[^<]*<\/td><td>[^<]*<\/td><td>[^<]*<\/td><\/tr><\/tbody>)/,'<tr class="is-unknown">');
  const notes=`<p class="source-note">${esc(t('analyticsRowsNotAdditive'))}</p>${state.platform==='overall'?`<p class="source-note">${esc(t('analyticsUnionOnce'))}</p>`:''}`;
  const activity=analyticPanel('analyticsPlatformActivity',table+notes);
  if(metricReason('versions')==='not_applicable')return activity;
  return activity+moreStats(analyticPanel('analyticsVersions',analyticTable(['platform','analyticsVersion','installedDevices','installedUsers'],(m.versions||[]).map(row=>[t('analytics'+({android:'Android',macos:'Mac',windows:'Windows'}[row.platform]||'Unknown')),row.version==='unknown'?t('analyticsUnknown'):row.version,number(row.devices),number(row.accounts)])),'analyticsPlatformNote'));
}
let advancedAnalytics=null,advancedController=null;
function cancelAdvancedAnalytics(){advancedController?.abort();advancedController=null;advancedAnalytics=null;}
function learningLoopEvaluation(outcomes){
  const w=outcomes?.evaluation_window;if(!w)return '';
  const timeline=analyticRows([['status',t('analyticsLoopState'+w.phase)],
    ['analyticsLoopActivated',date(w.activated_at)],['analyticsLoopStops',date(w.stops_at)],
    ['analyticsLoopReportAt',date(w.report_at)],['analyticsLoopDiagnosticsAt',date(w.diagnostics_at)]]);
  const a=outcomes.analysis,rows=[];
  const add=(label,value)=>{
    for(const cohort of ['all','new','existing']){
      const row=cohort==='all'?value?.overall:value?.cohorts?.[cohort];
      const incomplete=cohort==='all'&&['new','existing'].some(c=>value?.cohort_weights?.[c]&&!value?.cohorts?.[c]);
      const members=incomplete?[]:cohort==='all'?Object.values(value?.cohorts||{}).filter(Boolean):row?[row]:[];
      const count=key=>members.length?number(members.reduce((n,r)=>n+r[key],0)):'—';
      rows.push([label+' · '+t(cohort==='all'?'all':'analyticsLoopCohort'+cohort),
        count('control_accounts'),count('treatment_accounts'),
        members.length?number(members.reduce((n,r)=>n+r.control_unknown+r.treatment_unknown,0)):'—',
        row?.effect!==null&&row?.effect!==undefined?number(row.effect):'—',row?[row.lower,row.upper].map(number).join(' … '):'—']);
    }
  };
  if(a){
    add(t('analyticsLoopQualifiedDifference'),a.primary);
    add(t('analyticsLoopProgressed'),a.original_progression);
    add(t('analyticsLoopFirstPaid'),a.purchase);
    for(const phase of ['immediate','next_day','next_week'])for(const mode of ['recognition_choice','listening_choice','tiles'])
      add(t('analyticsLoopPhase'+phase)+' · '+t('analyticsLoopMode'+mode),a.probes?.[phase]?.[mode]);
  }
  const body=a?analyticTable(['analyticsLoopMeasure','analyticsArmcontrol','analyticsArmtreatment',
    'analyticsLoopUnknownOutcomes','analyticsLoopDifference','analyticsLoopInterval'],rows):
    `<p class="source-note">${esc(t(w.reason?'analyticsLoopReason'+w.reason:'analyticsLoopAwaitReport'))}</p>`;
  return analyticPanel('analyticsLoopEvaluation',timeline+body,'analyticsLoopEvaluationNote');
}
function advancedAnalyticsView(){
  if(advancedAnalytics?.error)return statePanel('unavailable');
  if(!advancedAnalytics?.data)return statePanel('loading');
  const m=advancedAnalytics.data.metrics,s=m.sales,r=m.recovery,n=m.notification,l=m.learning_loop?.outcomes;
  const arms=(data,sales=false)=>data?analyticTable(['analyticsArm','analyticsAssigned','analyticsMatured',sales?'analyticsPaidOutcome':'analyticsCompletedOutcome'],['control','treatment'].map(key=>{const a=data.arms[key];return [t('analyticsArm'+key),number(a.assigned),number(a.matured),number(sales?a.approved_users:a.lesson_completed_48h)];})):statePanel('unavailable');
  const loop=l&&!l.invalid_assignments?analyticTable(['analyticsArm','analyticsMatured','analyticsLoopDays'],['control','treatment'].flatMap(arm=>['new','existing'].map(cohort=>{
    const g=l.groups[arm][cohort],p=g.primary;
    return [t('analyticsArm'+arm)+' · '+t('analyticsLoopCohort'+cohort),number(p.accounts),p.accounts?number(p.days/p.accounts):'—'];
  }))):statePanel('unavailable');
  const probeRows=[];
  if(l&&!l.invalid_assignments)for(const arm of ['control','treatment'])for(const cohort of ['new','existing'])for(const [phase,modes] of Object.entries(l.groups[arm][cohort].probes||{}))for(const [mode,p] of Object.entries(modes)){
    if(!p.eligible)continue;
    const bounds=p.missing_bounds;
    probeRows.push([t('analyticsArm'+arm)+' · '+t('analyticsLoopCohort'+cohort)+' · '+t('analyticsLoopPhase'+phase)+' · '+t('analyticsLoopMode'+mode),
      number(p.eligible),number(p.shown),number(p.responded),number(p.correct),bounds?.worst!==null&&bounds?.worst!==undefined?percent(bounds.worst*100)+' … '+percent(bounds.best*100):'—']);
  }
  const probes=probeRows.length?analyticTable(['analyticsArm','analyticsLoopEligible','analyticsLoopShown','analyticsLoopResponded','analyticsLoopCorrect','analyticsLoopBounds'],probeRows):statePanel('unavailable');
  const gaps=l&&(l.invalid_assignments||l.unknown_probe_facts)?analyticRows([['analyticsLoopUnknownFacts',number((l.invalid_assignments||0)+(l.unknown_probe_facts||0))]]):'';
  const businessRows=[],balanceRows=[];
  if(l&&!l.invalid_assignments)for(const arm of ['control','treatment'])for(const cohort of ['new','existing']){
    const b=l.groups[arm][cohort].business;if(!b)continue;
    const label=t('analyticsArm'+arm)+' · '+t('analyticsLoopCohort'+cohort),p=b.purchase;
    businessRows.push([label,number(p.eligible_assigned),number(p.matured),number(p.verified_first_paid),
      number(b.eligibility.unknown),number(p.unknown_outcome),p.conversion_rate!==null?percent(p.conversion_rate*100):'—',
      p.missing_bounds.worst!==null?[p.missing_bounds.worst,p.missing_bounds.best].map(v=>percent(v*100)).join(' … '):'—',
      number(p.refunded),[p.chargeback_open,p.chargeback_won,p.chargeback_lost].map(number).join(' / ')]);
    balanceRows.push([label,...['used','unused','unknown'].map(key=>number(b.trial_balance[key])),
      ...['control','treatment','unassigned','non_ab','unknown'].map(key=>number(b.sales_balance[key]))]);
  }
  const business=businessRows.length?analyticTable(['analyticsArm','analyticsLoopPurchaseEligible','analyticsMatured',
    'analyticsLoopFirstPaid','analyticsLoopUnknownEligibility','analyticsLoopUnknownOutcome','analyticsLoopConversion','analyticsLoopPurchaseBounds',
    'analyticsLoopRefunds','analyticsLoopChargebacks'],businessRows):statePanel('unavailable');
  const balance=balanceRows.length?analyticTable(['analyticsArm','analyticsLoopTrialUsed','analyticsLoopTrialUnused',
    'analyticsLoopTrialUnknown',...['control','treatment','unassigned','non_ab','unknown'].map(key=>'analyticsLoopSales'+key)],balanceRows):statePanel('unavailable');
  const safetyRows=[];
  if(l&&!l.invalid_assignments)for(const arm of ['control','treatment'])for(const cohort of ['new','existing']){
    const s=l.groups[arm][cohort].safety;if(!s)continue;
    safetyRows.push([t('analyticsArm'+arm)+' · '+t('analyticsLoopCohort'+cohort),number(s.matured),
      s.matured?number(s.progressed_accounts):'—',s.matured?number(s.observed_error_facts):'—',
      s.matured?number(Object.values(s.fallback_facts).reduce((a,b)=>a+b,0)+s.unknown_fallback_facts):'—',
      s.matured?number(s.recorded_usage_accounts):'—',s.recorded_usage_estimate_usd!==null?number(s.recorded_usage_estimate_usd):'—',
      s.matured?number(s.unpriced_or_invalid_usage_rows):'—']);
  }
  const safety=safetyRows.length?analyticTable(['analyticsArm','analyticsMatured','analyticsLoopProgressed',
    'analyticsLoopRecordedErrors','analyticsLoopFallbackFacts','analyticsLoopUsageAccounts','analyticsLoopUsageCost','analyticsLoopUnpricedUsage'],safetyRows):statePanel('unavailable');
  const integrity=l?.allocation_integrity;
  const allocation=integrity?analyticTable(['analyticsArm','analyticsArmcontrol','analyticsArmtreatment','analyticsSrm','analyticsLoopIntegrityState'],
    [['all',integrity.overall],...['new','existing'].map(key=>['analyticsLoopCohort'+key,integrity.cohorts[key]])].map(([label,row],index)=>[
      t(label),number(row.control),number(row.treatment),row.checked?(row.mismatch?'< 0.001':new Intl.NumberFormat(adminUiLanguage,{maximumSignificantDigits:3}).format(row.p_value)):'—',
      (integrity.invalid_assignments||row.mismatch||(index===0&&integrity.investigate))?t('analyticsLoopInvestigate'):row.checked?t('analyticsLoopUncalibrated'):'—'
    ])):statePanel('unavailable');
  const ownership=l?.purchase_conversion?.unresolved_owners;
  const ownershipRows=ownership?analyticRows([['analyticsLoopUnownedPayments',number(ownership.payments)],['analyticsLoopUnownedGrants',number(ownership.ledger_grants)]]):'';
  return learningLoopEvaluation(l)+analyticPanel('analyticsLearningLoop',loop,'analyticsLoopNote')+analyticPanel('analyticsLoopProbes',probes+gaps,'analyticsLoopProbeNote')+analyticPanel('analyticsLoopPro',business+ownershipRows,'analyticsLoopProNote')+analyticPanel('analyticsLoopBalance',balance,'analyticsLoopBalanceNote')+analyticPanel('analyticsLoopSafety',safety,'analyticsLoopSafetyNote')+analyticPanel('analyticsLoopAllocation',allocation,'analyticsLoopAllocationNote')+(l?analyticPanel('analyticsLoopExport',`<div class="statistics-export">${exportMenu('learning_loop')}</div>`,'analyticsLoopExportNote'):'')+analyticPanel('analyticsSalesExperiment',arms(s,true)+(s?analyticRows([['analyticsUplift',s.matured?number(s.uplift_pp):'—'],['analyticsCi',s.ci_95_pp?.low_pp!==null&&s.ci_95_pp?.low_pp!==undefined?[s.ci_95_pp.low_pp,s.ci_95_pp.high_pp].map(number).join(' … '):'—'],['analyticsSrm',s.srm?.checked?number(s.srm.p_value):'—']]):''),'analyticsExperimentNote')+analyticPanel('analyticsRecoveryExperiment',arms(r), 'analyticsRecoveryNote')+analyticPanel('analyticsReminder',n?analyticRows([['analyticsMatured',number(n.sent)],['analyticsOpened',number(n.opened_after)],['analyticsPercent',n.sent?percent(n.open_rate):'—']]):statePanel('unavailable'),'analyticsReminderNote')+analyticsFooter(advancedAnalytics.data);
}
function advancedAnalyticsDisclosure(){return `<details class="stat-details" data-advanced-analytics><summary>${esc(t('analyticsAdvanced'))}</summary><div id="advancedAnalyticsBody">${advancedAnalyticsView()}</div></details>`;}
async function loadAdvancedAnalytics(){
  if(advancedController||advancedAnalytics?.data||state.route!=='stats'||!['course','funnel'].includes(state.statsTab)||state.platform!=='overall'||!state.actor)return;
  const controller=new AbortController(),current=view,at=epoch;advancedController=controller;
  try{
    const data=await api('analytics',{section:'experiments',platform:state.platform,period:state.period},{requestSignal:controller.signal});
    if(controller!==advancedController||current!==view||at!==epoch)return;
    advancedAnalytics={data};
  }catch(error){if(controller!==advancedController||current!==view||at!==epoch)return;advancedAnalytics={error:true};}
  finally{if(advancedController===controller){advancedController=null;const body=$('advancedAnalyticsBody');if(body)body.innerHTML=advancedAnalyticsView();}}
}
// Recorded on the tap itself: a render can replace the group before its late
// «toggle» event arrives, and the next tab would then open folded again.
document.addEventListener('click',event=>{const fold=event.target.closest?.('[data-stats-more]>summary');if(fold)statsMoreOpen=!fold.parentElement.open;},true);
document.addEventListener('toggle',event=>{if(event.target.matches('[data-stats-more]'))statsMoreOpen=event.target.open;if(event.target.matches('[data-economics-more]'))economicsOpen=event.target.open;if(event.target.matches('[data-trial-risk-more]'))trialRiskOpen=event.target.open;if(event.target.matches('[data-advanced-analytics]')&&event.target.open)void loadAdvancedAnalytics();},true);
function categorizedStatsView(){
  const data=state.stats,nav=statsCategoryNav();if(!data)return nav+statePanel('loading');
  const footer=analyticsFooter(data);if(!data.available)return nav+(stateLabels[data.reason]?statePanel(stateLabels[data.reason],'analyticsStateSeeOverall'):statePanel('unavailable','statsPlatformChoose'))+footer;
  const m=data.metrics,tab=state.statsTab;let body='';omittedMetrics=[];
  if(data.platform!=='overall'&&['home','overview','platform'].includes(tab))body=platformAnalytics(m);
  else if(tab==='overview'){
    const c=m.course_engagement;
    body=`<div class="columns">${analyticPanel('analyticsLearningActivity',activityChart(m.activity),'','statsDailyLearning')}${analyticPanel('courseEngagement',analyticRows([['engagedAccounts',number(c.engaged_accounts)],['startedAccounts',number(c.started_accounts)],['completedAccounts',number(c.completed_accounts)]]),'courseMetricNote')}</div>`;
    body+=`<button type="button" class="link-card" data-stats-open="platform"><span><strong>${esc(t('statsTabPlatforms'))}</strong><small>${esc(t('statsOverlap'))}</small></span>${icon('chevron')}</button>`;
    body+=moreStats(analyticCards('statsAccounts',[['usersTotal',number(m.users_total)],['newAccounts',number(m.new_accounts)],[state.period==='all_time'?'active30':'activeAccounts',number(m.active_accounts)],['analyticsActivePro',number(m.active_pro)],['analyticsPayers',number(m.paying_accounts)],['homePending',number(m.pending_current)],['approved',number(m.payments_by_status.approved)],['userFilterBotBlocked',number(m.bot_blocked)]])
      +`<div class="double">${analyticPanel('analyticsLevels',analyticTable(['level','analyticsAccounts'],m.levels.map(r=>[(r.key==='beginner'?t('messageBeginner'):r.key==='unknown'?t('analyticsUnknown'):r.key.toUpperCase()),number(r.accounts)])))}${analyticPanel('analyticsLanguages',analyticTable(['language','analyticsAccounts'],m.languages.map(r=>[(r.key==='unknown'?t('analyticsUnknown'):r.key.toUpperCase()),number(r.accounts)])))}</div>`);
  }else if(tab==='course'){
    const d1=m.retention?.d1,d7=m.retention?.d7,r1=m.return_retention?.d1,r7=m.return_retention?.d7,f=m.foundation,a=m.activation,den=m.feature_denominators;
    const lead=`<div class="double">${analyticCards('statsLearning',[['analyticsReturnD1',percent(r1?.percent),'return_retention'],['analyticsReturnD7',percent(r7?.percent),'return_retention'],['analyticsStarter',percent(f?.completion_percent),'foundation'],['analyticsFirstAttempt',percent(f?.first_attempt?.percent),'foundation'],['analyticsActivation',percent(a?.percent),'activation'],['analyticsKnowledgeRetention',percent(m.knowledge_retention?.on_time?.percent),'knowledge_retention']])}${analyticCards('statsActivity',[['analyticsSessionTime',seconds(m.session_seconds),'session_seconds'],['analyticsLessonTime',seconds(m.lesson_seconds),'lesson_seconds'],['analyticsChatAverage',number(m.chat?.average),'chat'],['analyticsVoiceMinutes',number(m.voice_minutes),'voice_minutes'],['analyticsRetentionD1',percent(d1?.percent),'retention'],['analyticsRetentionD7',percent(d7?.percent),'retention']])}</div>`;
    // Cohort rows of an unavailable metric are omitted; its card states why.
    const cohorts=[[t('analyticsReturnD1'),r1?.returned,r1?.eligible,'return_retention'],[t('analyticsReturnD7'),r7?.returned,r7?.eligible,'return_retention'],...[14,30].filter(n=>m.return_retention?.['d'+n]).map(n=>[t('analyticsReturnD'+n),m.return_retention['d'+n].returned,m.return_retention['d'+n].eligible,'return_retention']),[t('analyticsRetentionD1'),d1?.returned,d1?.eligible,'retention'],[t('analyticsRetentionD7'),d7?.returned,d7?.eligible,'retention'],[t('analyticsActivation'),a?.started,a?.eligible,'activation'],[t('analyticsStarter'),f?.completed_users,f?.started_users,'foundation'],[t('analyticsFirstAttempt'),f?.first_attempt?.correct,f?.first_attempt?.objectives,'foundation'],[t('analyticsCheckpoint'),f?.checkpoint?.reached,f?.checkpoint?.eligible,'foundation'],[t('analyticsDirectStart'),m.direct_activation?.started,m.direct_activation?.eligible,'direct_activation'],[t('analyticsHandoffActivation'),m.handoff_activation?.activated,m.handoff_activation?.eligible,'handoff_activation']].filter(row=>!metricReason(row[3])).map(([label,n,d])=>[label,number(n),number(d)]);
    const noStarter=!f&&scopedOut('foundation');
    const parts=f?f.parts.map(p=>analyticTrack('analyticsPart'+p.part,p.completed_users,f.completed_users)).join(''):noStarter?'':stateBlock('foundation');
    body+=`<div class="double">${cohorts.length?analyticPanel('analyticsCohorts',analyticTable(['analyticsMetric','analyticsNumerator','analyticsDenominator'],cohorts)+sinceLine(m,'return_retention','analyticsPlatformReturnNote')+sinceLine(m,'activation','analyticsActivation')+sinceLine(m,'handoff_activation','analyticsHandoffActivation'),'analyticsRetentionNote'):''}${analyticPanel(noStarter?'courseEngagement':'analyticsFoundationParts',parts+analyticRows([['completedAccounts',number(m.course_engagement?.completed_accounts),'course_engagement'],['analyticsCompletedUserLessons',number(m.completed_user_lessons),'completed_user_lessons']])+sinceLine(m,'foundation'))}</div>`;
    // ALR-02: lifecycle now, from verified use of the last 30 days; Overall only.
    const life=m.lifecycle;
    if(!scopedOut('lifecycle','analyticsLifecycle')){
      const states=life?['new','current','reactivated','at_risk','dormant'].map(key=>[t('analyticsLifecycle'+key),number(life.states[key].accounts),percent(life.states[key].percent)]):[];
      if(life)states.splice(2,0,[t('analyticsLifecycleDeclining'),number(life.declining.accounts),percent(life.declining.percent)]);
      body+=analyticPanel('analyticsLifecycle',life?analyticTable(['analyticsLifecycleState','analyticsAccounts','analyticsPercent'],states)+analyticRows([['analyticsDau',number(life.active.dau)],['active7',number(life.active.wau)],['active30',number(life.active.mau)],['analyticsStickiness',percent(life.active.dau_mau_percent)],['analyticsCurrentRetention',percent(life.current_retention.percent)],['analyticsReactivationRate',percent(life.reactivation.percent)]]):stateBlock('lifecycle'),'analyticsLifecycleNote');
    }
    // ALR-01: recall at SRS reviews from the bounded review evidence; Overall only.
    const k=m.knowledge_retention;
    if(!scopedOut('knowledge_retention','analyticsKnowledgeRetention')){
      const recall=(label,r)=>[label,number(r?.reviews),percent(r?.percent)];
      const rows=k?[recall(t('analyticsKnowOnTime'),k.on_time),...k.by_interval.map(r=>recall(t('analyticsKnowAfter').replace('{days}',number(r.days)),r)),recall(t('analyticsKnowLate'),k.late_return),recall(t('analyticsKnowNew'),k.new_words),...k.by_source.map(r=>recall(t('analyticsKnowSource'+r.source)+' · '+t('analyticsKnowGraded'+r.graded_by),r))]:[];
      body+=analyticPanel('analyticsKnowledgeRetention',k?analyticTable(['analyticsMetric','analyticsReviews','analyticsRecall'],rows)+analyticRows([['analyticsKnowLearners',number(k.learners)],['analyticsKnowLearnerMean',percent(k.learner_mean.percent)],['analyticsKnowMeanLearners',number(k.learner_mean.learners)],['analyticsKnowEarly',percent(k.early_share.percent)],['analyticsKnowSince',dateOnly(k.collected_since)]]):stateBlock('knowledge_retention'),'analyticsKnowledgeNote');
    }
    // Course friends: pairs of course_friendships, over every client; Overall only.
    const fr=m.friends;
    if(!scopedOut('friends','analyticsFriends')){
      body+=analyticPanel('analyticsFriends',fr?analyticTable(['analyticsFriendsRequests','analyticsFriendsSent','analyticsFriendsAccepted','analyticsPercent'],fr.requests.by_source.map(r=>[t('analyticsFriendsSource'+r.key),number(r.sent),number(r.accepted),percent(r.percent)]))+analyticRows([['analyticsFriendsPairs',number(fr.friendships)],['analyticsFriendsTogether',number(fr.studied_together)],['analyticsFriendsLearners',number(fr.learners)],['analyticsFriendsActive',percent(fr.active.percent)]]):stateBlock('friends'),'analyticsFriendsNote');
    }
    // Lenta: parts of story_part_progress, on the client each was started on.
    const st=m.stories;
    if(!scopedOut('stories','analyticsStories')){
      const client={android:'analyticsAndroid',telegram:'analyticsTelegram',iphone_pwa:'analyticsIphonePwa'};
      body+=analyticPanel('analyticsStories',st?analyticTable(['platform','analyticsPracticeLearners','analyticsStoriesStarted','analyticsStoriesFinished','analyticsStoriesRight'],st.by_platform.map(r=>[t(client[r.key]),number(r.learners),number(r.started),percent(r.finish_percent),percent(r.right_percent)]))+analyticRows([['analyticsStoriesFirst',percent(st.first_part.percent)],['analyticsStoriesContinued',percent(st.first_part.continue_percent)],['analyticsStoriesNextDay',percent(st.next_day.percent)],['analyticsStoriesWindow',`${number(st.window.seen)} / ${number(st.window.opened)}`],['analyticsStoriesSaid',number(st.feedback.learners)]])+['liked','disliked'].filter(key=>st.feedback[key].length).map(key=>analyticTable(['analyticsStories_'+key,'analyticsPracticeLearners'],st.feedback[key].map(r=>[t('analyticsStories_'+key+'_'+r.code),number(r.learners)]))).join('')+analyticTable(['analyticsStoriesSeries','analyticsPracticeLearners','analyticsStoriesFirst','analyticsStoriesContinued'],st.by_series.map(r=>[r.title,number(r.started),percent(r.finish_percent),percent(r.continue_percent)])):stateBlock('stories'),'analyticsStoriesNote');
    }
    // How much of each series people watch, the order of the feed: all time, every client; Overall only.
    if(m.stories_interest?.length)body+=analyticPanel('analyticsStoriesHeld',analyticTable(['analyticsStoriesSeries','analyticsPracticeLearners','analyticsStoriesWatched','analyticsStoriesState'],m.stories_interest.map(r=>[r.title,number(r.learners),percent(r.watched_percent),t('analyticsStoriesState_'+r.state)])),'analyticsStoriesHeldNote');
    // Lenta and Trenirovka opened for everybody: equal days before and after, over every client; Overall only.
    const look=m.new_look;
    if(!scopedOut('new_look','analyticsNewLook')){
      const change=(a,b)=>typeof a==='number'&&typeof b==='number'&&a>0?(b>=a?'+':'−')+Math.abs(Math.round(100*(b-a)/a))+'%':'—';
      const side=(key,show)=>[t('analyticsNewLook_'+key),show(look.before[key]),show(look.after[key]),change(look.before[key],look.after[key])];
      body+=analyticPanel('analyticsNewLook',look?analyticRows([['analyticsNewLookOpened',dateOnly(look.opened_at)],['analyticsNewLookCompared',number(look.days)]])+(look.after?analyticTable(['analyticsMetric','analyticsNewLookBefore','analyticsNewLookAfter','analyticsNewLookChange'],[side('per_day',number),side('days_each',number),side('lesson_percent',percent),side('lessons_each',number),side('practice_percent',percent),side('call_percent',percent),side('buyer_percent',percent)])+analyticTable(['analyticsPracticeSection','analyticsPracticeLearners','analyticsPercent','analyticsPracticeReturned'],look.sections.map(r=>[t('analyticsNewLook_'+r.key),number(r.learners),percent(r.percent),percent(r.returned_percent)])):''):stateBlock('new_look'),'analyticsNewLookNote');
    }
    const featureRows=(m.features||[]).map(r=>[t('analyticsFeature'+r.key),number(r.paid),number(r.free),...(den?[percent(den.paid?100*r.paid/den.paid:null),percent(den.free?100*r.free/den.free:null)]:[])]);
    body+=analyticPanel('analyticsFeatureUse',(m.features?analyticTable(['analyticsFeature','analyticsPaidNow','analyticsFreeNow',...(den?['analyticsPaidRate','analyticsFreeRate']:[])],featureRows):stateBlock('features'))+sinceLine(m,'features')+sinceLine(m,'features_lessons','analyticsFeaturelessons'),'analyticsFeaturesNote');
    // Quests hub Stage 1: opened Practice sections; sections nobody opened stay listed as 0.
    const practice=m.practice_sections;
    body+=analyticPanel('analyticsPracticeSections',practice?analyticTable(['analyticsPracticeSection','analyticsPracticeLearners','analyticsPracticeOpens','analyticsPracticeReturned','analyticsPracticeHubShare'],practice.sections.map(r=>[t('analyticsPractice'+r.key),number(r.learners),number(r.opens),number(r.returned),percent(r.hub_percent)]))+analyticRows([['analyticsPracticeSince',dateOnly(practice.collected_since)],...(practice.training_since?[['analyticsPracticeTraining',dateOnly(practice.training_since)]]:[])]):stateBlock('practice_sections'),'analyticsPracticeNote');
    body+=`<p class="source-note">${esc(t('analyticsDetailWindow'))}: ${esc(date(m.detail_since))}${m.detail_limited?' · '+esc(t('analyticsDetailLimited')):''}</p>`;
    body=lead+moreStats(body);
  }else if(tab==='platform')body=platformAnalytics(m);
  else if(tab==='funnel'){
    const c=m.registration_conversion,f=m.attempt_funnel,pending=f?statePanel('analyticsCollecting'):stateBlock('attempt_funnel');
    const lead=`<div class="double">${analyticCards('statsConversion',[['registeredCohort',number(c?.registered_accounts),'registration_conversion'],['convertedAccounts',number(c?.converted_accounts),'registration_conversion'],['conversion',percent(c?.percent),'registration_conversion']])}${analyticPanel('analyticsPaymentJourney',(f&&!f.collecting?f.steps.map(row=>analyticTrack('analyticsStage'+row.key,row.accounts,f.steps[0]?.accounts)).join(''):pending)+sinceLine(m,'attempt_funnel'),'analyticsAttemptNote')}</div>`;
    body=analyticPanel('analyticsLosses',f&&!f.collecting?analyticTable(['analyticsStage','analyticsLost','analyticsPercent'],f.drops.map(r=>[t('analyticsStage'+r.from)+' → '+t('analyticsStage'+r.to),number(r.lost),percent(r.percent)])):pending);
    // iPhone PWA Pro attempts: shown under Overall and iPhone PWA only.
    const pro=m.pwa_pro_attempt_funnel;
    if(state.stats?.metric_states?.pwa_pro_attempt_funnel&&metricReason('pwa_pro_attempt_funnel')!=='not_applicable')body+=analyticPanel('analyticsPwaPro',pro?pro.steps.map(row=>analyticTrack('analyticsPwaStage'+row.key,row.attempts,pro.steps[0]?.attempts)).join('')+analyticRows([['analyticsPwaReversed',number(pro.reversed)],['analyticsPwaUnlinked',number(pro.unlinked)]]):stateBlock('pwa_pro_attempt_funnel'),'analyticsPwaProNote');
    const androidPro=m.android_pro_attempt_funnel;
    if(state.stats?.metric_states?.android_pro_attempt_funnel&&metricReason('android_pro_attempt_funnel')!=='not_applicable')body+=analyticPanel('analyticsAndroidPro',androidPro?androidPro.steps.map(row=>analyticTrack('analyticsPwaStage'+row.key,row.attempts,androidPro.steps[0]?.attempts)).join('')+analyticRows([['analyticsPwaReversed',number(androidPro.reversed)],['analyticsPwaUnlinked',number(androidPro.unlinked)]]):stateBlock('android_pro_attempt_funnel'),'analyticsAndroidProNote');
    body=lead+moreStats(body);
  }else if(tab==='money'){
    const pair=(a,b)=>(a??'—')+' / '+(b??'—');
    const lead=`<div class="double">${analyticPanel('statsTabFinance',(m.currencies.length?m.currencies:[{currency:'TJS'},{currency:'USD'}]).map(row=>`<div class="stat-info-row"><span>${esc(t('statsApprovedIncome'))} · ${esc(row.currency)}</span><strong>${esc(row.amount==null?'—':money(row.amount,row.currency))}</strong></div>`).join('')+analyticRows([['statsAiCost',usd(m.ai_usd,true),'ai_usd']]))}${analyticPanel('statsSubscriptions',analyticRows([['statsFirstRepeat',pair(number(m.first_payments),number(m.renewal_payments)),'first_payments'],['statsArpuPair',pair(usd(m.arpu_usd),usd(m.arppu_usd)),'arpu_usd'],['analyticsAverageCheck',usd(m.average_payment_usd),'average_payment_usd']]))}</div><p class="source-note">${esc(t('statsMoneyNote'))}</p>`;
    body=analyticCards('statsTabFinance',[['analyticsRevenue',usd(m.revenue_usd),'revenue_usd'],['analyticsManualProfit',usd(m.manual_profit_usd),'manual_profit_usd'],['analyticsExpense',usd(m.expense_usd),'expense_usd'],['analyticsNet',usd(m.net_usd),'net_usd']]);
    body+=`<div class="double">${analyticPanel('approvedAmounts',analyticTable(['currency','amount','payments'],m.currencies.map(r=>[r.currency,number(r.amount),number(r.payments)])),'analyticsCurrencyBasis')}${analyticPanel('analyticsRenewals',analyticRows([['payments',number(m.payments),'payments'],['analyticsFirstPayments',number(m.first_payments),'first_payments'],['analyticsRepeatPayments',number(m.renewal_payments),'renewal_payments'],['analyticsRenewalShare',percent(m.renewal_percent),'renewal_percent'],['analyticsUnpriced',number(m.unpriced_payments),'unpriced_payments'],['analyticsArpuDenominator',number(m.active_denominator),'active_denominator'],['analyticsFirstPaymentTime',seconds(m.first_payment_seconds),'first_payment_seconds'],['analyticsTaggedCac',usd(m.tagged_cac_usd),'tagged_cac_usd']]),'analyticsRenewalNote')}</div>`;
    if(Array.isArray(m.channels)&&m.lava){
      const lava=m.lava;
      body+=`<div class="double">${analyticPanel('analyticsChannels',analyticTable(['analyticsChannel','payments','analyticsRepeatPayments','analyticsRevenue'],m.channels.map(r=>[t('analyticsChannel'+r.channel),number(r.payments),number(r.renewal_payments),usd(r.usd)])),'analyticsCurrencyBasis')}${analyticPanel('analyticsLava',analyticRows([['analyticsLavaActive',number(lava.active_subscriptions)],['analyticsLavaRenewals',number(lava.renewals)],['analyticsLavaCancelled',number(lava.cancelled)],['analyticsLavaRefunded',number(lava.refunded)],['analyticsLavaChargebacks',number(lava.chargebacks)]]),'analyticsLavaNote')}</div>`;
    }
    if(m.ai_models||!scopedOut('ai_models','aiSpend'))body+=analyticPanel('aiSpend',m.ai_models?analyticTable(['aiModel','analyticsBillingTier','recordedRequests','tokens','estimatedCost'],m.ai_models.map(r=>[r.model==='unknown'?t('analyticsUnknown'):r.model,t('analyticsTier'+r.tier),number(r.requests),number(r.tokens),usd(r.usd,true)])):stateBlock('ai_models'),'aiCostNote');
    body=lead+moreStats(body);
  }else if(tab==='sources'){
    const sourceName=key=>t('analyticsSource'+key)!=='—'?t('analyticsSource'+key):t('analyticsOtherSource');
    // R3: a platform view is null before its first route-set entry.
    const entries=m.entries?analyticTable(['source','analyticsVisits','analyticsHistories'],m.entries.map(r=>[sourceName(r.source),number(r.visits),number(r.histories)])):stateBlock('entries');
    const paid=m.attribution?analyticTable(['source','payments','analyticsRevenue'],m.attribution.map(r=>[sourceName(r.source),number(r.payments),usd(r.usd)])):stateBlock('attribution');
    // Public-site visits are company-wide, so only Overall carries them.
    if(Array.isArray(m.traffic))body=analyticPanel('statsTabSources',m.traffic.map(r=>`<div class="stat-info-row"><span>${esc(r.source==='other'?t('analyticsOtherSource'):r.source)} · ${esc(t('statsVisits'))}</span><strong>${esc(number(r.visits))}</strong></div>`).join('')||`<p class="panel-hint">${esc(t('empty'))}</p>`,'analyticsTrafficNote');
    body+=`<div class="double">${analyticPanel('analyticsSubscriptionEntries',entries+sinceLine(m,'entries'))}${analyticPanel('analyticsPaymentSources',paid+sinceLine(m,'attribution'),data.platform==='overall'?'analyticsAttributionNote':'analyticsPlatformAttributionNote')}</div>`;
  }else{
    body=`<div class="double">${analyticPanel('analyticsDataQuality',analyticTable(['source','analyticsRecords','updated'],m.quality.map(r=>[t('analyticsQuality'+r.source),number(r.records),r.latest_at?date(r.latest_at):'—'])),'analyticsQualityNote')}${analyticPanel('analyticsDefinitions',analyticRows([['analyticsRefresh',t('analyticsDailyCache')],['analyticsFinancialGrain',t('analyticsSeparateCurrencies')],['analyticsAiBasis',t('analyticsStoredEstimate')],['analyticsPlatformTotal',t('analyticsOverlapping')],['analyticsDetailBound',number(m.detail_row_limit)]]))}</div>`;
    // D7: latest record and unowned rows per platform, from verified signals only.
    const platformNames={android:'analyticsAndroid',telegram:'analyticsTelegram',iphone_pwa:'analyticsIphonePwa'};
    if(Array.isArray(m.platform_freshness))body+=analyticPanel('analyticsFreshness',analyticTable(['platform','source','updated','analyticsUnresolvedOwners'],m.platform_freshness.map(r=>[t(platformNames[r.platform]),t('analyticsQuality'+r.source),r.latest_at?date(r.latest_at):'—',number(r.unresolved_owners)])),'analyticsFreshnessNote');
    body=analyticPanel('analyticsBasicExport',exportButtons(),'analyticsExportNote','statsExportHint')+feedbackPanel()+moreStats(body);
  }
  if(data.platform==='overall'&&['course','funnel'].includes(tab))body+=advancedAnalyticsDisclosure();
  return nav+`<div class="stats-category-content">${body}${omittedDisclosure()}</div>`+footer;
}
// Penpot «Бошқарув маркази»: four figures, one decision, and the rest on demand.
let homeActionsOpen=false;
function homeSpark(points){
  if(points.length<2)return '';
  const max=Math.max(...points.map(p=>p.accounts)),min=Math.min(...points.map(p=>p.accounts)),span=Math.max(1,max-min);
  const line=points.map((p,i)=>`${(2+64*i/(points.length-1)).toFixed(1)},${(14-12*(p.accounts-min)/span).toFixed(1)}`).join(' ');
  return `<svg class="home-spark" viewBox="0 0 68 16" aria-hidden="true"><polyline points="${line}"/></svg>`;
}
function homeView(m){
  const card=(value,label,note,tone='',spark='')=>`<div class="metric home-metric ${tone}"><div class="metric-value">${esc(value)}</div><div class="metric-label">${esc(t(label))}</div><div class="metric-note">${spark}<span>${esc(note)}</span></div></div>`;
  const points=m.activity?.points||[],pending=m.pending_current,waiting=typeof pending==='number'&&pending>0;
  const metrics=`<div class="grid metrics home-metrics">${card(number(m.users_total),'usersTotal',t('allPlatforms'))}${card(number(m.active_pro),'analyticsActivePro',t('homeActiveNote'))}${card(number(pending),'homePending',t(waiting?'homePendingNote':'homePendingNone'),waiting?'is-waiting':'')}${card(number(m.active_today),'activeToday',t('homeStudy')+(points.length?' · '+t(points.length===7?'weekly':'monthly'):''),'',homeSpark(points))}</div>`;
  const attention=waiting?`<button type="button" class="home-attention" data-home-cohort="pending"><span><small>${esc(t('analyticsAttention'))}</small><strong>${esc(t('homeReviewPayments').replace('{count}',number(pending)))}</strong></span>${icon('chevron')}</button>`:'';
  const row=(label,count,cohort)=>`<button type="button" class="home-action-row" data-home-cohort="${cohort}"><span>${esc(t(label))}</span><b>${esc(number(count))}</b>${icon('chevron')}</button>`;
  const quick=(label,attributes)=>`<button type="button" class="tile-btn" ${attributes}>${esc(t(label))}</button>`;
  const actions=homeActionsOpen
    ?`<section class="panel home-actions"><div class="home-actions-top"><h2>${esc(t('homeOtherActions'))}</h2><button type="button" class="top-icon-btn" data-action="homeActions" aria-expanded="true" aria-label="${esc(t('close_panel'))}">${icon('close')}</button></div>${row('analyticsExpiringPro',m.expiring_pro,'expiring_pro')}${row('homeBlocked',m.blocked_current,'blocked')}<div class="home-quick">${quick('grantAccess','data-home-cohort="grant"')}${quick('analyticsSendMessage','data-action="messageEditor"')}${quick('limits','data-action="homeLimits"')}${quick('subscriptionPrices','data-action="homePrices"')}</div></section>`
    :`<button type="button" class="home-more" data-action="homeActions" aria-expanded="false"><span>${esc(t('homeOtherActions'))}</span>${icon('chevron')}</button>`;
  return `<div class="home-page">${metrics}${attention}${actions}<p class="source-note home-daily">${esc(t('homeDaily'))}</p></div>`;
}
function statsView(){
  if(state.route==='stats')return categorizedStatsView();
  const data=state.stats;if(!data)return statePanel('loading');
  if(!data.available)return (stateLabels[data.reason]?statePanel(stateLabels[data.reason],'analyticsStateSeeOverall'):statePanel('unavailable'))+analyticsFooter(data);
  const m=data.metrics;if(data.platform!=='overall')return platformAnalytics(m)+analyticsFooter(data);
  return homeView(m);
}
function cancelStatisticsDownload(){
  const download=statisticsDownload;statisticsDownload=null;
  if(!download)return;
  download.control.abort();clearTimeout(download.timer);
  if(download.url)URL.revokeObjectURL(download.url);
  document.querySelectorAll('[data-export-format],[data-feedback-export],[data-loop-export],[data-economics-export],.download-trigger').forEach(button=>{button.disabled=false;button.removeAttribute('aria-busy');});
  if(document.activeElement===document.body&&download.focusTarget?.isConnected)download.focusTarget.focus();
}
async function exportStatistics(format,dataset='statistics'){
  if(!state.actor||state.phase!=='ready'||state.route!==(dataset==='economics'?'payments':'stats')||!['json','csv'].includes(format)||!['statistics','feedback','learning_loop','economics'].includes(dataset)||(dataset==='economics'&&!financeEconomics?.data?.cash_flow)||statisticsDownload||(dataset==='feedback'&&!feedbackStats.data)||(dataset==='learning_loop'&&!advancedAnalytics?.data))return;
  const current=view,at=epoch,control=new AbortController();
  const download={control,url:null,timer:null};statisticsDownload=download;
  const active=()=>statisticsDownload===download&&current===view&&at===epoch&&!!state.actor;
  closeActionMenus(true);
  download.focusTarget=document.activeElement?.matches('.download-trigger')?document.activeElement:null;
  const buttons=[...document.querySelectorAll('[data-export-format],[data-feedback-export],[data-loop-export],[data-economics-export],.download-trigger')];
  buttons.forEach(button=>{button.disabled=true;button.setAttribute('aria-busy','true');});
  const timer=setTimeout(()=>control.abort(),15000),platform=dataset==='learning_loop'?'overall':state.platform;
  const source=feedbackStats.source,period=dataset==='feedback'?feedbackStats.period:state.period,feedbackId=feedbackLoadId;
  try{
    const endpoint=dataset==='economics'?'/api/admin/v1/economics/export':dataset==='feedback'?'/api/admin/v1/feedback/categories/export':dataset==='learning_loop'?'/api/admin/v1/analytics/export':'/api/admin/v1/statistics/export';
    const body=dataset==='economics'?{days:financeEconomics.data.days||30,format}:dataset==='feedback'?{source,period,format}:dataset==='learning_loop'?{section:'experiments',platform,period,format}:{platform,period,format};
    const response=await fetch(endpoint,{method:'POST',credentials:'same-origin',cache:'no-store',redirect:'error',
      headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:control.signal});
    if(!active())return;
    if(response.status===401){clearPrivate('signin');state.error='authExpired';render();return;}
    const mime=format==='json'?'application/json':'text/csv';
    if(!response.ok||response.headers.get('content-type')?.split(';')[0]!==mime||!response.body)throw Error('export_failed');
    const reader=response.body.getReader(),chunks=[];let size=0;
    try{
      while(true){
        const {done,value}=await reader.read();if(done)break;
        size+=value.byteLength;
        if(size>128*1024){await reader.cancel();throw Error('export_too_large');}
        chunks.push(value);
      }
    }finally{reader.releaseLock();}
    if(!active()||(dataset==='feedback'&&feedbackId!==feedbackLoadId))return;
    if(!size)throw Error('empty_export');
    download.url=URL.createObjectURL(new Blob(chunks,{type:mime}));
    const link=document.createElement('a');link.href=download.url;
    link.download=dataset==='economics'?`hskai-economics-${financeEconomics.data.days||30}d.${format}`:dataset==='feedback'?`hskai-feedback-categories-${source}-${period}.${format}`:dataset==='learning_loop'?`hskai-learning-loop-${period}.${format}`:`hskai-statistics-${platform}-${period}.${format}`;
    link.hidden=true;document.body.append(link);link.click();link.remove();
    // Give the browser time to consume the explicit download, then release it.
    download.timer=setTimeout(()=>{if(statisticsDownload===download)cancelStatisticsDownload();},1000);
  }catch(error){if(active())showNotice('error');}
  finally{
    clearTimeout(timer);
    if(statisticsDownload===download&&!download.timer)cancelStatisticsDownload();
  }
}
function date(value) { if(!value) return '—';const d=new Date(value);return Number.isNaN(d.valueOf())?'—':d.toLocaleString(adminUiLanguage,{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}); }
function relativeLastActive(value, clock=Date.now()) {
  if(!value)return '—';
  const time=Date.parse(value);
  if(!Number.isFinite(time))return '—';
  const minutes=Math.max(0,Math.floor((clock-time)/60000));
  if(minutes<1)return t('relativeNow');
  let amount,unit,extra='';
  if(minutes<60){amount=minutes;unit='relativeMinute';}
  else if(minutes<1440){
    amount=Math.floor(minutes/60);unit='relativeHour';
    const remainder=minutes%60;
    if(remainder)extra=' '+remainder+' '+t('relativeMinute');
  }else if(minutes<43200){amount=Math.floor(minutes/1440);unit='relativeDay';}
  else if(minutes<525600){amount=Math.floor(minutes/43200);unit='relativeMonth';}
  else{amount=Math.floor(minutes/525600);unit='relativeYear';}
  return amount+' '+t(unit)+extra+' '+t('relativeAgo');
}
function displayPlan(value){if(!value)return '—';const label=t(value);return label==='—'?String(value):label;}
// Nothing to page through: no idle «previous / next» pair under a short list.
function pager() { if(!state.previous.length&&!state.next)return '';return `<div class="pager">${btn('previous','previous','',state.previous.length===0)}${btn('next','next','',!state.next)}</div>`; }
function dateOnly(value){
  if(!value)return '—';
  const d=new Date(value);
  return Number.isNaN(d.valueOf())?'—':new Intl.DateTimeFormat('ru-RU',{timeZone:'UTC',day:'2-digit',month:'2-digit',year:'numeric'}).format(d);
}
function accountAge(value,clock=Date.now()){
  if(!value)return '—';
  const start=new Date(value),end=new Date(clock);
  if(!Number.isFinite(start.valueOf())||!Number.isFinite(end.valueOf())||start>end)return '—';
  const endDay=Date.UTC(end.getUTCFullYear(),end.getUTCMonth(),end.getUTCDate());
  const anchor=months=>{
    const month=start.getUTCMonth()+months,year=start.getUTCFullYear()+Math.floor(month/12);
    const m=(month%12+12)%12,last=new Date(Date.UTC(year,m+1,0)).getUTCDate();
    return Date.UTC(year,m,Math.min(start.getUTCDate(),last));
  };
  let months=(end.getUTCFullYear()-start.getUTCFullYear())*12+end.getUTCMonth()-start.getUTCMonth();
  while(months>0&&anchor(months)>endDay)months--;
  const days=Math.floor((endDay-anchor(months))/86400000),years=Math.floor(months/12),parts=[];
  if(years)parts.push(years+' '+t('directoryAgeYear'));
  if(months%12)parts.push(months%12+' '+t('directoryAgeMonth'));
  if(days||!parts.length)parts.push(days+' '+t('directoryAgeDay'));
  return parts.join(' ');
}
function userTier(row){
  if(row.access_state==='PRO_ACTIVE')return 'Pro';
  if(row.access_state==='TRIAL_ACTIVE')return t('userFilterTrial');
  if(row.access_state==='TEMP_ACCESS')return t('TEMP_ACCESS');
  if(row.access_state==='BLOCKED')return t('directoryStatusBlocked');
  // Expired paid access no longer counts as an active Pro subscription.
  return t('FREE');
}
function userAccessBadge(row){
  const type=row.access_state;
  const tone=type==='BLOCKED'?'red':type==='TRIAL_ACTIVE'?'amber':
    type==='PRO_ACTIVE'||type==='TEMP_ACCESS'?'green':'gray';
  return '<span class="pill user-status-pill '+tone+'">'+esc(userTier(row))+'</span>';
}
function userLanguage(value){
  const code=String(value||'').trim().toLowerCase();
  const names={uz:'directoryLanguageUz',ru:'directoryLanguageRu',tj:'directoryLanguageTj',tg:'directoryLanguageTj','tg-cyrl':'directoryLanguageTj'};
  return names[code]?t(names[code]):value||'—';
}
function userLevel(value){
  const raw=String(value||'').trim(),match=/^HSK\s*([1-9])$/i.exec(raw);
  return match?'HSK '+match[1]:raw||'—';
}
function userPaymentMethod(value){
  if(!value)return '—';
  const names={alipay:'Alipay',alif:'Alif',wechat:'WeChat',wechat_pay:'WeChat',visa:'Visa',mastercard:'Mastercard',dushanbe_city:'Dushanbe City',dushanbecity:'Dushanbe City'};
  const name=String(value).trim();
  return names[name.toLowerCase()]||name||'—';
}
function userSelectedDuration(value){
  const plan=String(value||'').trim();
  if(!plan)return '—';
  const known={'10_days':'directoryPlan10Days','1_month':'directoryPlan1Month','3_months':'directoryPlan3Months'};
  return known[plan]?t(known[plan]):displayPlan(plan);
}
function userDirectoryPlan(row){
  return row.selected_plan_type||(row.access_state==='PRO_ACTIVE'?row.last_approved_plan_type:null);
}
function userDirectoryMethod(row){
  return row.selected_payment_method||(row.access_state==='PRO_ACTIVE'?row.last_approved_payment_method:null);
}
function userPlanMethodText(row){
  const plan=userSelectedDuration(userDirectoryPlan(row)),method=userPaymentMethod(userDirectoryMethod(row));
  return [plan,method].filter(value=>value!=='—').join(' · ')||'—';
}
const entryPlatformNames={pwa:'PWA',android:'Android',macos:'macOS',windows:'Windows',telegram_miniapp:'Telegram Mini App'};
const userEntryPlatform=row=>entryPlatformNames[row.entry_platform]||t('analyticsUnknown');
function userSummary(row){
  const raw=String(row.username||'').trim(),handle=raw?(raw.startsWith('@')?raw:'@'+raw):'—';
  const pending=row.has_pending_payment?'<span class="directory-pending">'+esc(t('directoryPending'))+'</span>':'';
  const details='<span class="person"><span class="mini-avatar" aria-hidden="true">'+esc((row.name||'H').trim().charAt(0).toUpperCase())+'</span><span class="directory-person"><strong>'+esc(row.name||'—')+'</strong><small>'+esc(handle)+' · #'+esc(row.user_id)+pending+'</small></span></span>';
  const fields=[
    ['directoryAge',accountAge(row.created_at)],
    ['language',userLanguage(row.language)],
    ['level',userLevel(row.level)],
    ['directoryPlanMethod',userPlanMethodText(row)],
    ['lastActive',relativeLastActive(row.last_active_at)],
    ['entryPlatform',userEntryPlatform(row)]
  ];
  const info=fields.map(([key,value])=>'<span class="u-mini-field"><small>'+esc(t(key))+'</small><b>'+esc(value)+'</b></span>').join('');
  return {details,info,access:userAccessBadge(row)};
}
const waitingForSection=()=>state.phase==='loading';
function usersView(){
  const rows=state.rows.map(row=>{
    const {details,access}=userSummary(row);
    return '<tr class="user-row" tabindex="0" role="button" aria-label="'+esc(t('openProfile'))+': '+esc(row.name||'—')+'" data-user-row="'+esc(row.user_id)+'"><td><button type="button" class="directory-row-link" data-user-detail="'+esc(row.user_id)+'">'+details+'</button></td><td class="user-age">'+esc(accountAge(row.created_at))+'</td><td>'+esc(userLanguage(row.language))+'</td><td>'+esc(userLevel(row.level))+'</td><td class="user-plan-method-cell">'+esc(userPlanMethodText(row))+'</td><td>'+esc(relativeLastActive(row.last_active_at))+'</td><td><strong>'+esc(userEntryPlatform(row))+'</strong></td><td>'+access+'</td><td class="row-chevron">'+icon('chevron')+'</td></tr>';
  }).join('');
  const cards=state.rows.map(row=>{
    const {details,info,access}=userSummary(row);
    return `<button type="button" class="user-card directory-user-card" data-user-detail="${row.user_id}"><span class="user-card-top">${details}${access}</span><span class="user-card-details">${info}</span></button>`;
  }).join('');
  const search=`<form id="searchForm" class="data-toolbar user-search-toolbar"><label class="screen-reader" for="userQuery">${esc(t('search'))}</label><div class="user-search-box"><button type="submit" class="user-search-icon" aria-label="${esc(t('find'))}" title="${esc(t('find'))}">${icon('search')}</button><input id="userQuery" class="search-input" type="search" enterkeyhint="search" maxlength="80" value="${esc(state.query)}" placeholder="${esc(t('search'))}" autocomplete="off"></div><div class="user-filter-area"><button type="button" class="btn user-filter-icon ${state.segment!=='all'?'is-active':''}" data-user-filter-toggle aria-controls="userFilterPanel" aria-expanded="${userFilterOpen}" aria-label="${esc(t('filters'))}" title="${esc(t('filters'))}">${icon('filter')}<span>${esc(t('filters'))}</span>${state.segment!=='all'?'<i aria-hidden="true"></i>':''}</button><div id="userFilterPanel" class="user-filter-panel" ${userFilterOpen?'':'hidden'}><div class="user-filter-title"><strong>${esc(t('statusFilterTitle'))}</strong>${state.segment!=='all'?`<button type="button" data-user-segment="all" data-user-filter-reset>${esc(t('clearOptionalFilters'))}</button>`:''}<button type="button" class="top-icon-btn user-filter-close" data-user-filter-close aria-label="${esc(t('close'))}">${icon('close')}</button></div><div class="user-filter-choices">${USER_SEGMENTS.map(([segment,key])=>`<button type="button" class="user-filter-choice ${state.segment===segment?'active':''}" aria-pressed="${state.segment===segment}" data-user-segment="${segment}"><span class="choice-box" aria-hidden="true">${state.segment===segment?icon('check'):''}</span>${esc(t(key))}</button>`).join('')}</div><p class="source-note user-filter-note">${esc(t('userFilterAppliesNow'))}</p></div></div></form>${userPlatformRow()}`;
  const headers=['directoryAccount','directoryPeriod','language','level','directoryPlanShort','directoryActivity','entryPlatform','status'];
  const table='<div class="table-wrap user-table-wrap"><table class="data-table user-table directory-table"><thead><tr>'+headers.map(key=>'<th>'+esc(t(key))+'</th>').join('')+'<th aria-hidden="true"></th></tr></thead><tbody>'+rows+'</tbody></table></div>';
  if(waitingForSection())return search+skeleton('list');
  return search+(state.rows.length?table+`<div class="user-cards">${cards}</div><p class="source-note directory-note">${esc(t('entryPlatformNote'))}</p>`:usersEmptyPanel())+pager();
}

const money=(amount,currency)=>(typeof amount==='number'&&Number.isFinite(amount)?new Intl.NumberFormat(adminUiLanguage,{minimumFractionDigits:2,maximumFractionDigits:2}).format(amount):String(amount??'—'))+' '+String(currency||'').toUpperCase().replace('SOMONI','TJS');
function paymentMethodName(value){
  const names={lava:'Lava.top',dc_city:'DC City',dushanbe_city:'DC City'};
  return names[String(value||'').toLowerCase()]||userPaymentMethod(value);
}
// The stored source is shown as recorded; anything unrecognised stays «Номаълум».
function paymentPlatform(value){
  const source=String(value||'').toLowerCase();
  return source.includes('android')?'Android':source.includes('pwa')?'PWA':source.includes('miniapp')||source.includes('mini_app')?'Mini App':source==='telegram_bot'?'Telegram':/desktop|macos|windows/.test(source)?'Desktop':t('analyticsUnknown');
}
function shortStamp(value){
  const d=new Date(value||NaN);if(Number.isNaN(d.valueOf()))return '—';
  const two=n=>String(n).padStart(2,'0');return `${two(d.getDate())}.${two(d.getMonth()+1)} · ${two(d.getHours())}:${two(d.getMinutes())}`;
}
const paymentTone={pending:'amber',approved:'green',rejected:'red'};
const manualReview=row=>row.status==='pending'&&row.payment_method!=='lava';
function paymentsView(){
  const open=row=>manualReview(row)?`data-review="${row.payment_id}"`:`data-payment-detail="${row.payment_id}"`;
  const field=(label,value)=>`<span class="u-mini-field"><small>${esc(t(label))}</small><b>${esc(value)}</b></span>`;
  const head=state.rows.map(row=>`<tr class="payment-row"><td><button type="button" class="directory-row-link" ${open(row)}><strong>${esc(row.name||'—')}</strong></button></td><td>${esc(userSelectedDuration(row.plan_type))}</td><td><strong>${esc(money(row.amount,row.currency))}</strong></td><td><strong>${esc(paymentMethodName(row.payment_method))}</strong></td><td><span class="pill ${paymentTone[row.status]||'gray'}">${esc(t(row.status))}</span></td><td>${esc(shortStamp(row.submitted_at))}</td><td><strong>${esc(paymentPlatform(row.source))}</strong></td><td class="row-chevron">${icon('chevron')}</td></tr>`).join('');
  const cards=state.rows.map(row=>`<button type="button" class="payment-card" ${open(row)}><span class="payment-card-top"><strong>${esc(row.name||'—')}</strong><b>${esc(money(row.amount,row.currency))}</b>${icon('chevron')}</span><span class="payment-card-fields">${field('paymentTariff',userSelectedDuration(row.plan_type))}${field('source',paymentMethodName(row.payment_method))}${field('paymentSent',shortStamp(row.submitted_at))}${field('platform',paymentPlatform(row.source))}</span></button>`).join('');
  return `<div class="segment-chips payment-status-filters">${['pending','approved','rejected'].map(status=>`<button type="button" class="segment-chip ${state.status===status?'active':''}" aria-pressed="${state.status===status}" data-status="${status}">${esc(t(status))}</button>`).join('')}</div>${waitingForSection()?skeleton('list'):state.rows.length?`<div class="table-wrap payment-table-wrap"><table class="data-table payment-table directory-table"><thead><tr>${['directoryAccount','paymentTariff','amount','source','status','paymentSent','platform'].map(key=>`<th>${esc(t(key))}</th>`).join('')}<th aria-hidden="true"></th></tr></thead><tbody>${head}</tbody></table></div><div class="payment-cards">${cards}</div>`:statePanel('empty')}${waitingForSection()?'':pager()}`;
}
// Penpot «Тўлов тафсилотлари»: a read-only sheet for settled and provider rows.
function openPaymentDetail(id){
  const row=state.rows.find(item=>item.payment_id===id);if(!row)return;
  const field=(label,value)=>`<span class="u-mini-field"><small>${esc(t(label))}</small><b>${esc(value)}</b></span>`;
  drawer('paymentDetailTitle',`<div class="payment-detail"><div class="payment-detail-top"><strong>${esc(row.name||'—')}</strong><b>${esc(money(row.amount,row.currency))}</b></div><span class="pill ${paymentTone[row.status]||'gray'}">${esc(t(row.status))}</span><div class="payment-detail-fields">${field('paymentId','#'+row.payment_id)}${field('account',row.user_id?'#'+row.user_id:'—')}${field('source',paymentMethodName(row.payment_method))}${field('paymentTariff',userSelectedDuration(row.plan_type))}${field('platform',paymentPlatform(row.source))}${field('paymentSent',shortStamp(row.submitted_at))}</div></div>`,'','sheet-drawer');
}
function managementRow(label,attributes,glyph='settings',status=null,note=''){
  return `<button class="management-row" ${attributes}><span class="management-row-icon">${icon(glyph)}</span><strong>${esc(label)}${note?`<small>${esc(note)}</small>`:''}</strong>${status?`<span class="pill">${esc(status)}</span>`:''}${icon('chevron')}</button>`;
}

const courseCopy={tracks:'HSK 2.0 / 3.0',access:'Кириш ва лимитлар',trial:'Pro синови',experiment:'Сотув A/B',trackTitle:'HSK 3.0',unlockShort:'Бир марталик очиш',limitsTitle:'Функция лимитлари',limitName:'Функция',zeroNote:'0 = функция ёпиқ',day:'кун',trialTerm:'Муддат',experimentShort:'Сотув тажрибаси',last30:'Охирги 30 кун',funnelTitle:'Курсни очиш кўрсаткичлари',unlock:'Бир марталик очиш тўлови',active:'Фаол',inactive:'Ўчирилган',yes:'Ёқилган',no:'Ўчирилган',enabled:'Курс ҳолати',levels:'Фаол даражалар',price:'Бир марталик нарх',paid:'Тўлов талаб қилинади',free:'Бепул очилади',edit:'Таҳрирлаш',courseAccess:'Курсга кириш режими',courseAccessMode:'Кириш шарти',subscription:'Pro обуна талаб қилинади',freeUntil:'Маълум муддат бепул',until:'Бепул муддат тугайди',limits:'Бепул ва синов лимитлари',plan:'Режа',freePlan:'Бепул',trialPlan:'Pro синови',limitValue:'Миқдор',limitWindow:'Давр',daily:'Кунлик',lifetime:'Бир умр',save:'Сақлаш',note:'0 = функция ёпиқ. 1–10000 = рухсат этилган миқдор. Фақат кунлик ёки бир умр режими.',trialDays:'Муддат (кун)',trialReason:'Ўчириш сабаби',trialState:'Синов ҳолати',experimentNote:'Сотув тажрибаси ҳозирги хавфсиз бошқарув орқали созланади.',trialNote:'Синовда AI бюджети ва бошқа қоидалар ўзгартирилмайди.',browse:'Кўриш ва бошқариш',count:'Қоида',limitSaving:'Сақланаётган ўзгаришлар',trialSaving:'Синов созламаларини сақлаш',unchanged:'Ўзгариш киритилмаган',saved:'Сақланди'};
const cx=key=>courseCopy[key]||key;
const courseLimitTitles={'lesson.start':'Дарс бошлаш','ai.text':'AI матн','ai.photo':'AI расм','ai.voice':'AI овоз','speaking.session':'Оғзаки машқ','practice.*':'Машқлар','practice.placement':'Даража тести','study.quiz':'Тест','study.audio':'Аудио','study.flashcard_translate':'Карточкалар','story.part':'Лентадаги янги қисм'};
const courseMetric=(label,value,note)=>`<div class="metric"><div class="metric-top">${esc(label)}</div><div class="metric-value">${esc(value)}</div><div class="metric-note">${esc(note||'')}</div></div>`;
function courseFunnelPanel(){
  const names={funnel:'HSK 3.0 очиш воронкаси',active:'HSK 3.0 трекда',selected:'Даража танлаган',approved:'Тўлов тасдиқланган',days7:'7 кун',days30:'30 кун',days90:'90 кун',all:'Бутун давр',stage:'Босқич',users:'Фойдаланувчи',unavailable:'Воронка маълумотлари мавжуд эмас'};
  const a=courseAnalytics;
  const tabs=[7,30,90,0].map((n,i)=>`<button type="button" data-course-days="${n}" class="mini-chip ${courseAnalyticsDays===n?'active':''}" aria-pressed="${courseAnalyticsDays===n}" ${courseAnalyticsLoading?'disabled':''}>${esc(names[['days7','days30','days90','all'][i]])}</button>`).join('');
  const funnel=Array.isArray(a?.course_funnel)?a.course_funnel:[];
  // Penpot «Курсни очиш кўрсаткичлари»: three verified totals; the stages stay below them.
  const totals=[[names.active,a?.track_activated_users],[names.selected,a?.selected_level_users],[names.approved,a?.payments?.approved],...funnel.map(row=>[row.label||row.key,row.users])];
  const empty=!a&&!courseAnalyticsLoading?`<p class="course-label">${esc(t('empty'))}</p>`:courseAnalyticsLoading?`<p class="course-label">${esc(t('loading'))}</p>`:'';
  return `<section class="panel course-card"><div class="course-card-top"><h2>${esc(cx('funnelTitle'))}</h2></div><div class="mini-chips course-funnel-period">${tabs}</div>${empty}${totals.map(([label,value])=>`<div class="stat-info-row"><span>${esc(label)}</span><strong>${esc(value??'—')}</strong></div>`).join('')}${a?.coverage_note?`<p class="source-note">${esc(a.coverage_note)}</p>`:''}</section>`;
}
async function loadCourseAnalytics(){
  const current=epoch,requested=courseAnalyticsDays,token=++courseAnalyticsToken;
  courseAnalyticsLoading=true;
  if(state.route==='course'&&state.courseTab==='tracks'&&state.phase==='ready')render();
  try{
    const result=await api('hsk30/analytics',{days:requested});
    if(current!==epoch||token!==courseAnalyticsToken||state.route!=='course'||!state.actor)return;
    courseAnalytics=result.analytics||null;
  }catch(error){
    if(current!==epoch||token!==courseAnalyticsToken||state.route!=='course'||!state.actor)return;
    courseAnalytics=null;
  }finally{
    if(current===epoch&&token===courseAnalyticsToken){
      courseAnalyticsLoading=false;
      if(state.route==='course'&&state.courseTab==='tracks'&&state.phase==='ready')render();
    }
  }
}
const courseSalesCopy={title:'А/Б сотув натижалари',period:'Охирги 30 кун',control:'А · Одатдаги усул',treatment:'Б · Янги усул',assigned:'Тестга кирганлар',matured:'7 куни тўлганлар',paid:'Тасдиқланган тўлов қилганлар',rate:'Сотув конверсияси',revenue:'Тушум',empty:'Ҳали натижа йўқ',basisShort:'7 куни тўлганлар ва тасдиқланган тўловлар',loading:'Сотув статистикаси юкланмоқда…',error:'Сотув статистикасини юклаб бўлмади.',pending:'Натижа ҳали якуний эмас.',winner:'B вариантининг устунлиги тасдиқланган.',warning:'Тест тақсимоти ёки натижаларни текшириш керак.',basis:'Конверсия фақат 7 кунлик натижа муддати тўлган фойдаланувчилар ва тасдиқланган тўловлар асосида ҳисобланади.'};
function courseSalesStats(){
  const l=courseSalesCopy;
  if(courseSalesLoading)return `<p class="secondary-note" role="status">${esc(l.loading)}</p>`;
  if(courseSalesError)return `<p class="secondary-note" role="status">${esc(l.error)}</p>`;
  const sales=courseSalesMetrics;
  if(!sales)return `<p class="secondary-note" role="status">${esc(l.loading)}</p>`;
  if(!sales.assigned)return `<strong class="course-mode">${esc(l.empty)}</strong><p class="course-label">${esc(l.basisShort)}</p>`;
  if(!sales.arms?.control||!sales.arms?.treatment)return `<p class="secondary-note">${esc(l.error)}</p>`;
  const revenue=arm=>Object.entries(arm.revenue_by_currency||{}).filter(([,amount])=>typeof amount==='number'&&Number.isFinite(amount)).map(([currency,amount])=>`${number(amount)} ${esc(currency)}`).join(' · ')||'—';
  const armCard=(key,label)=>{
    const arm=sales.arms[key];
    const conversion=arm.matured>0?percent(arm.approval_rate):'—';
    return `<div class="course-sales-arm">
      <div class="course-sales-arm-label">${esc(label)}</div>
      <div class="course-sales-rate">${esc(conversion)}</div>
      <div class="course-sales-rate-label">${esc(l.rate)}</div>
      <dl class="course-sales-rows">
        <div><dt>${esc(l.assigned)}</dt><dd>${esc(number(arm.assigned))}</dd></div>
        <div><dt>${esc(l.matured)}</dt><dd>${esc(number(arm.matured))}</dd></div>
        <div><dt>${esc(l.paid)}</dt><dd>${esc(number(arm.approved_users))}</dd></div>
        <div><dt>${esc(l.revenue)}</dt><dd>${revenue(arm)}</dd></div>
      </dl>
    </div>`;
  };
  const conclusion=sales.status==='winner'&&sales.decision_ready?l.winner:
    ['srm_warning','guardrail_failed'].includes(sales.status)?l.warning:l.pending;
  return `<div class="course-sales-comparison">${armCard('control',l.control)}${armCard('treatment',l.treatment)}</div>
    <p class="course-sales-conclusion">${esc(conclusion)}</p>
    <p class="source-note">${esc(l.basis)}</p>`;
}
async function loadCourseSalesStats(){
  if(!state.actor||state.route!=='course'||state.courseTab!=='experiment'||courseSalesLoading)return;
  const at=epoch,request=++courseSalesToken;
  courseSalesMetrics=null;courseSalesLoading=true;courseSalesError=false;
  if(state.phase==='ready')render();
  try{
    const data=await api('analytics',{section:'experiments',period:'monthly',platform:'overall'});
    if(at!==epoch||request!==courseSalesToken||state.route!=='course'||!state.actor)return;
    courseSalesMetrics=data.available===false?null:(data.metrics?.sales?{...data.metrics.sales,status:data.metrics.sales_status}:null);
    courseSalesError=data.available===false||!courseSalesMetrics;
  }catch(error){
    if(at!==epoch||request!==courseSalesToken||state.route!=='course'||!state.actor)return;
    courseSalesError=true;
  }finally{
    if(at===epoch&&request===courseSalesToken){
      courseSalesLoading=false;
      if(state.route==='course'&&state.courseTab==='experiment'&&state.phase==='ready')render();
    }
  }
}
const trialRiskReasons={
  device_reuse:'trialRiskDeviceReuse',ip_24h_10_plus:'trialRiskNetworkDay',ip_24h_5_plus:'trialRiskNetworkDay',
  ip_24h_3_plus:'trialRiskNetworkDay',ip_7d_10_plus:'trialRiskNetworkWeek',
  account_under_1h:'trialRiskYoungHour',account_under_24h:'trialRiskYoungDay'
};
function trialRiskReasonText(row){
  const keys=new Set((Array.isArray(row.reasons)?row.reasons:[]).filter(key=>Object.hasOwn(trialRiskReasons,key)).map(key=>trialRiskReasons[key]));
  if(row.prior_ip_trial_users_24h>0)keys.add('trialRiskNetworkDay');
  else if(row.prior_ip_trial_users_7d>0)keys.add('trialRiskNetworkWeek');
  return [...keys].map(t).join(' · ')||t('trialRiskUnknown');
}
function trialRiskAccountAge(minutes){
  if(!Number.isInteger(minutes)||minutes<0)return t('trialRiskUnknown');
  if(minutes<60)return number(minutes)+' '+t('trialRiskMinute');
  if(minutes<1440)return number(Math.floor(minutes/60))+' '+t('trialRiskHour');
  return number(Math.floor(minutes/1440))+' '+t('directoryAgeDay');
}
function trialRiskDeviceCount(row){
  return row.device_identifier_present===true&&Number.isInteger(row.prior_device_trial_users)
    ?number(row.prior_device_trial_users):t('trialRiskUnknown');
}
function trialRiskUserId(row){
  return Number.isSafeInteger(row?.user_id)&&row.user_id>0&&row.user_id<=2147483647?row.user_id:null;
}
function trialRiskStatus(row){
  return !trialRiskUserId(row)?'trialRiskUnknown':row.trial_active===true?'trialRiskActive':'trialRiskInactive';
}
function trialRiskClient(row){
  const labels={pwa:'PWA',telegram:'Telegram',android:'Android',desktop:'Desktop'};
  return Object.hasOwn(labels,row.client)?labels[row.client]:t('trialRiskUnknown');
}
function trialRiskContent(){
  if(trialRiskPhase==='loading'||trialRiskPhase==='idle')return `<p class="source-note trial-risk-status" role="status">${esc(t('loading'))}</p>`;
  if(trialRiskPhase==='error')return `<p class="source-note trial-risk-status" role="status">${esc(t('trialRiskError'))}</p>${btn('retry','trialRiskRefresh')}`;
  if(!trialRiskRows.length)return `<p class="source-note trial-risk-status" role="status">${esc(t('trialRiskEmpty'))}</p>`;
  return `<div class="management-list trial-risk-list">${trialRiskRows.map((row,index)=>`<button type="button" class="management-row" data-trial-risk-row="${index}">
    <span class="trial-risk-row-main"><strong>${esc(t('account'))} · ${trialRiskUserId(row)===null?esc(t('trialRiskUnknown')):'#'+trialRiskUserId(row)}</strong>
      <small>${esc(trialRiskReasonText(row))}</small><small>${esc(t('trialRiskAgeShort'))}: ${esc(trialRiskAccountAge(row.account_age_minutes))} · ${esc(t('trialRiskDeviceShort'))}: ${esc(trialRiskDeviceCount(row))}</small></span>
      <span class="pill ${trialRiskStatus(row)==='trialRiskActive'?'amber':'gray'}">${esc(t(trialRiskStatus(row)))}</span>${icon('chevron')}</button>`).join('')}</div>`;
}
function resetTrialRisk(){
  trialRiskRequest?.abort();trialRiskRequest=null;trialRiskRows=[];trialRiskPhase='idle';
}
function trialRiskVisible(){
  return !!state.actor&&state.phase==='ready'&&state.route==='course'&&state.courseTab==='trial'&&!!$('courseTrialRisk');
}
async function loadTrialRisk(){
  if(!trialRiskVisible()||trialRiskRequest)return;
  const current=epoch,control=new AbortController(),panel=$('courseTrialRisk');
  trialRiskRequest=control;trialRiskRows=[];trialRiskPhase='loading';panel.innerHTML=trialRiskContent();
  try{
    const data=await api('limits/read',{kind:'trial_risk',days:7,limit:20},{requestSignal:control.signal});
    if(trialRiskRequest!==control||current!==epoch||!trialRiskVisible())return;
    if(!Array.isArray(data.risk?.examples)||data.risk.examples.length>20||data.risk.examples.some(row=>!row||typeof row!=='object'))throw Error('invalid_trial_risk_report');
    trialRiskRows=data.risk.examples;trialRiskPhase='ready';
  }catch(error){
    if(trialRiskRequest===control&&current===epoch&&trialRiskVisible())trialRiskPhase='error';
  }finally{
    if(trialRiskRequest===control){
      trialRiskRequest=null;
      if(current===epoch&&trialRiskVisible())$('courseTrialRisk').innerHTML=trialRiskContent();
    }
  }
}
function trialRiskReasonValue(){
  const reason=$('trialRiskReason')?.value.trim()||'';
  return reason.length<=200&&!/[\u0000-\u001f\u007f]/.test(reason)?reason:'';
}
function openTrialRisk(index){
  if(!trialRiskVisible()||trialRiskPhase!=='ready'||!Number.isSafeInteger(index))return;
  const row=trialRiskRows[index];
  if(!row)return;
  const userId=trialRiskUserId(row),active=!!userId&&row.trial_active===true;
  const fields=profileFields([['account',userId?('#'+userId):t('trialRiskUnknown')],['status',t(trialRiskStatus(row))],
    ['platform',trialRiskClient(row)],['trialRiskAccountAge',trialRiskAccountAge(row.account_age_minutes)],
    ['trialRiskDeviceAccounts',trialRiskDeviceCount(row)],['trialRiskSignals',trialRiskReasonText(row)]]);
  closeDrawer();
  if(!active){drawer('trialRiskDetails',fields,'','trial-risk-drawer');$('drawerFoot').hidden=true;return;}
  managementDraft={type:'trial_revoke',userId};
  drawer('trialRiskDetails',`<form id="managementForm">${fields}<div class="form-field"><label for="trialRiskReason">${esc(t('trialRiskCloseReason'))}</label>
    <input class="input" id="trialRiskReason" required maxlength="200" autocomplete="off"></div></form>`,
    btn('trialRiskClose','managementPrepare','danger'),'trial-risk-drawer');
}
let trialRiskOpen=false;
function renderCourseView(){
  const tabs=[['tracks','tracks'],['access','access'],['trial','trial'],['experiment','experiment']];
  const tabBar=`<div class="subtabs page-tabs course-subtabs" role="tablist" aria-label="${esc(t('course'))}">${tabs.map(([id,key])=>`<button type="button" role="tab" aria-selected="${state.courseTab===id}" class="subtab ${state.courseTab===id?'active':''}" data-course-tab="${id}">${esc(cx(key))}</button>`).join('')}</div>`;
  if(!courseData||waitingForSection())return tabBar+skeleton('cards');
  const h=courseData.hsk30,a=courseData.course_access,limits=courseData.limits;
  let body='';
  const card=(title,badge,inner)=>`<section class="panel course-card"><div class="course-card-top"><h2>${esc(title)}</h2>${badge}</div>${inner}</section>`;
  const levelName=level=>/^nhsk\d$/i.test(level)?'HSK '+level.slice(-1):String(level).toUpperCase();
  if(state.courseTab==='tracks'){
    // Penpot «HSK 2.0 / 3.0»: state, levels and price in one card with one action.
    body=`<div class="course-grid">${card(cx('trackTitle'),`<span class="pill ${h.enabled?'green':'gray'}">${esc(cx(h.enabled?'active':'inactive'))}</span>`,
      `<p class="course-label">${esc(cx('levels'))}</p><div class="course-levels">${(h.available_levels||[]).map(l=>`<span class="v6-check ${h.live_levels.includes(l)?'chosen':''}">${esc(levelName(l))}</span>`).join('')}</div><div class="course-card-foot"><div><p class="course-label">${esc(cx('unlockShort'))}</p><strong class="course-price">${h.unlock_payment_enabled?esc(String(h.unlock_price_tjs))+' TJS':esc(cx('free'))}</strong></div><button type="button" class="btn primary" data-action="hsk30Settings">${esc(cx('edit'))}</button></div>`)}${courseFunnelPanel()}</div>`;
  } else if(state.courseTab==='access'){
    const rules=courseLimitDraft?.[courseLimitPlan]||{};
    const options=Object.entries(rules).filter(([,rule])=>Number.isInteger(rule.limit));
    const plan=(id,key)=>`<button type="button" class="mini-chip ${courseLimitPlan===id?'active':''}" aria-pressed="${courseLimitPlan===id}" data-course-limit-plan="${id}">${esc(cx(key))}</button>`;
    body=`<div class="course-grid course-grid-access">${card(cx('courseAccess'),'',
      `<strong class="course-mode">${esc(cx(a.mode==='free_until'?'freeUntil':'subscription'))}</strong>${a.mode==='free_until'?`<p class="course-label">${esc(cx('until'))}: ${esc(date(a.free_until))}</p>`:''}<button class="btn primary" type="button" data-action="courseSettings">${esc(cx('edit'))}</button>`)}
    ${card(cx('limitsTitle'),'',`<div class="mini-chips">${plan('FREE','freePlan')}${plan('TRIAL_ACTIVE','trialPlan')}</div><div class="course-limits-rows"><div class="v6-limit-row limit-head"><span>${esc(cx('limitName'))}</span><span>${esc(cx('limitValue'))}</span><span>${esc(cx('limitWindow'))}</span></div>${options.map(([key,rule])=>`<div class="v6-limit-row"><strong>${esc(courseLimitTitles[key]||key)}</strong><label><span class="screen-reader">${esc(courseLimitTitles[key]||key)} · ${esc(cx('limitValue'))}</span><input class="input" type="number" inputmode="numeric" min="0" max="10000" step="1" required data-course-limit="${esc(key)}" value="${esc(rule.limit)}"></label><label><span class="screen-reader">${esc(courseLimitTitles[key]||key)} · ${esc(cx('limitWindow'))}</span><select class="input" data-course-window="${esc(key)}"><option value="daily" ${rule.window!=='lifetime'?'selected':''}>${esc(cx('daily'))}</option><option value="lifetime" ${rule.window==='lifetime'?'selected':''}>${esc(cx('lifetime'))}</option></select></label></div>`).join('')}</div><div class="course-card-foot"><p class="course-label">${esc(cx('zeroNote'))}</p><button type="button" id="courseLimitSave" class="btn primary" data-action="limitsPrepare" ${courseLimitDirty()?'':'disabled'}>${esc(cx('save'))}</button></div>`)}</div>`;
  } else if(state.courseTab==='trial'){
    const draft=courseTrialDraft||limits.trial;
    body=`<div class="course-grid">${card(cx('trial'),`<label class="course-switch"><span class="pill ${draft.enabled?'green':'gray'}">${esc(cx(draft.enabled?'yes':'no'))}</span><input id="courseTrialEnabled" type="checkbox" class="switch" aria-label="${esc(cx('trialState'))}" ${draft.enabled?'checked':''}></label>`,
      `<label class="course-label" for="courseTrialDays">${esc(cx('trialTerm'))}</label><div class="course-days"><input id="courseTrialDays" class="input" type="number" inputmode="numeric" min="1" max="90" step="1" required value="${esc(draft.days)}"><span>${esc(cx('day'))}</span></div><div class="course-card-foot"><div class="course-reason"><label class="course-label" for="courseTrialReason">${esc(cx('trialReason'))}</label><input id="courseTrialReason" class="input" maxlength="200" placeholder="—" value="${esc(draft.disabled_reason||'')}"></div><button type="button" id="courseTrialSave" data-action="trialPrepare" class="btn primary" ${courseTrialDirty()?'':'disabled'}>${esc(cx('save'))}</button></div>`)}
    <details class="link-details" data-trial-risk-more ${trialRiskOpen?'open':''}><summary class="link-card"><span><strong id="trialRiskHeading" tabindex="-1">${esc(t('trialRiskTitle'))}</strong><small>${esc(t('trialRiskSubtitle'))}</small></span>${icon('chevron')}</summary><div class="link-details-body"><p class="source-note">${esc(t('trialRiskHint'))}</p><div id="courseTrialRisk">${trialRiskContent()}</div>
      <div class="stat-info-row"><span>AI бюджети</span><strong>${esc(limits.trial.ai_budget_usd)} USD</strong></div><div class="stat-info-row"><span>${esc(t('trialMinAccountAge'))}</span><strong>${esc(limits.trial.min_account_age_hours)} ${esc(t('trialRiskHour'))}</strong></div></div></details></div>`;
  } else {
    body=`<div class="course-grid">${card(cx('experiment'),'',`<p class="course-label">${esc(cx('experimentShort'))}</p><button type="button" class="btn primary" data-marketing-kind="sales_experiment">${esc(cx('edit'))}</button>`)}${card(cx('last30'),'',courseSalesStats())}</div>`;
  }
  return `<div class="course-dashboard">${tabBar}<div class="course-content">${body}</div></div>`;
}
function courseLimitDirty(){
  if(!courseLimitTouched[courseLimitPlan])return false;
  const plan=courseLimitPlan,original=courseData?.limits?.plans?.[plan],draft=courseLimitDraft?.[plan];
  if(!original||!draft)return false;
  return Object.keys(draft).some(key=>draft[key].limit!==original[key]?.limit||(draft[key].window!=='lifetime'?'daily':'lifetime')!==(original[key]?.window==='lifetime'?'lifetime':'daily'));
}
function courseTrialDirty(){
  if(!courseTrialDraft||!courseData?.limits)return false;
  const a=courseData.limits.trial,b=courseTrialDraft;
  return b.enabled!==a.enabled||b.days!==a.days||b.disabled_reason!==a.disabled_reason;
}
function keepCourseEdits(){
  if(state.route!=='course'||!courseData)return;
  if(state.courseTab==='access'){
    for(const input of document.querySelectorAll('[data-course-limit]')){
      const rule=courseLimitDraft?.[courseLimitPlan]?.[input.dataset.courseLimit];
      if(rule)rule.limit=input.value===''?null:Number(input.value);
    }
    for(const input of document.querySelectorAll('[data-course-window]')){
      const rule=courseLimitDraft?.[courseLimitPlan]?.[input.dataset.courseWindow];
      if(rule)rule.window=input.value;
    }
    const b=$('courseLimitSave');if(b)b.disabled=!courseLimitDirty();
  }
  if(state.courseTab==='trial'){
    if(!courseTrialDraft)return;
    if($('courseTrialEnabled'))courseTrialDraft.enabled=$('courseTrialEnabled').checked;
    if($('courseTrialDays'))courseTrialDraft.days=$('courseTrialDays').value===''?null:Number($('courseTrialDays').value);
    if($('courseTrialReason'))courseTrialDraft.disabled_reason=$('courseTrialReason').value;
    const b=$('courseTrialSave');if(b)b.disabled=!courseTrialDirty();
  }
}
async function loadCourseData(){
  const current=++view,at=epoch;
  resetTrialRisk();courseSalesToken++;courseSalesLoading=false;courseSalesError=false;courseSalesMetrics=null;
  state.phase='loading';state.error=null;render();
  try {
    const [hsk,access,limit]=await Promise.all([
      api('hsk30/read',{}),api('course-access/read',{}),api('limits/read',{})
    ]);
    if(current!==view||at!==epoch||state.route!=='course'||!state.actor)return;
    courseData={hsk30:hsk.hsk30,course_access:access.course_access,limits:limit.limits,limitsRevision:limit.revision_hash};
    courseLimitDraft={FREE:structuredClone(limit.limits.plans.FREE),TRIAL_ACTIVE:structuredClone(limit.limits.plans.TRIAL_ACTIVE)};
    courseLimitTouched={FREE:false,TRIAL_ACTIVE:false};
    for(const rules of Object.values(courseLimitDraft))for(const rule of Object.values(rules)){
      if(typeof rule==='object'&&Number.isInteger(rule.limit)&&!['daily','lifetime'].includes(rule.window))rule.window='daily';
    }
    courseTrialDraft={enabled:limit.limits.trial.enabled,days:limit.limits.trial.days,disabled_reason:limit.limits.trial.disabled_reason||''};
    state.phase='ready';render();
    if(state.courseTab==='tracks')void loadCourseAnalytics();
    if(state.courseTab==='experiment')void loadCourseSalesStats();
    if(state.courseTab==='trial')void loadTrialRisk();
  }catch(error){
    if(current!==view||at!==epoch||state.route!=='course'||!state.actor)return;
    state.phase='ready';state.error='error';render();
  }
}
async function prepareCourseLimits(trial=false){
  keepCourseEdits();
  if(!courseData||!state.actor||signing)return;
  if(!(trial?courseTrialDirty():courseLimitDirty()))return;
  const change=trial?{trial:courseTrialDraft}:{plan:courseLimitPlan,rules:courseLimitDraft[courseLimitPlan]};
  if(!trial){
    for(const rule of Object.values(change.rules)){
      if(!Number.isInteger(rule.limit)||rule.limit<0||rule.limit>10000||!['daily','lifetime'].includes(rule.window)){
        document.querySelector('[data-course-limit]:invalid')?.reportValidity();return;
      }
    }
  }else if(!Number.isInteger(change.trial.days)||change.trial.days<1||change.trial.days>90||change.trial.disabled_reason.length>200){
    $('courseTrialDays')?.reportValidity();return;
  }
  if(!supportsPasskey()){showNotice('passkeyUnsupported');return;}
  const current=drawerId,at=epoch;
  drawer(trial?'trialSaving':'limitSaving',savingPanel());
  try{
    const prepared=await api('limits/prepare',change);
    if(current!==drawerId||at!==epoch||!state.actor)return;
    if(prepared.operation?.action!=='limits.update'||prepared.operation?.target!=='global'
       ||prepared.operation.payload.expected_hash!==courseData.limitsRevision)throw new ApiError('confirmation_changed',409);
    confirmation=Object.freeze(structuredClone(prepared.operation));
    await saveCourseLimits();
  }catch(error){
    if(at!==epoch||!state.actor)return;
    confirmation=null;
    drawer(trial?'trialSaving':'limitSaving',statePanel(errorKey(error)),btn('close','close')+btn('reload','reload','primary'));
  }
}
async function saveCourseLimits(){
  if(confirmation?.action!=='limits.update'||!supportsPasskey()||signing)return;
  const operation=structuredClone(confirmation),current=drawerId,at=epoch,control=new AbortController();
  signing=control;let submitted=false;
  try {
    const options=await api('auth/step-up/options',operation);
    if(current!==drawerId||at!==epoch)return;
    const credential=await requestNativePasskey(options.publicKey,control);
    if(current!==drawerId||at!==epoch)return;
    await api('auth/step-up/verify',{step_up_id:options.step_up_id,credential:serialize(credential)});
    if(current!==drawerId||at!==epoch)return;
    submitted=true;
    const committed=await api('limits/save',{...operation.payload,step_up_id:options.step_up_id});
    if(current!==drawerId||at!==epoch)return;
    // A confirmed save is authoritative even if the follow-up refresh races
    // a tab change or a slower read. Clear the dirty draft before dismissal.
    if(courseData&&committed.limits){
      courseData.limits=committed.limits;
      courseLimitDraft={FREE:structuredClone(committed.limits.plans.FREE),
        TRIAL_ACTIVE:structuredClone(committed.limits.plans.TRIAL_ACTIVE)};
      courseLimitTouched={FREE:false,TRIAL_ACTIVE:false};
      courseTrialDraft={enabled:committed.limits.trial.enabled,
        days:committed.limits.trial.days,disabled_reason:committed.limits.trial.disabled_reason||''};
      render();
    }
    confirmation=null;showSavedAndDismiss('changesSaved');void loadCourseData();
  }catch(error){
    if(current!==drawerId||at!==epoch)return;
    confirmation=null;
    if(!submitted&&['NotAllowedError','AbortError'].includes(error.name)){closeDrawer();showNotice('passkeyCancelled');return;}
    const rejected=[400,403,404,409].includes(error.status);
    drawer('limitSaving',statePanel(error.status===409?'changed':submitted&&!rejected?'uncertain':errorKey(error)),btn('close','close')+btn('reload','reload','primary'));
  }finally{if(signing===control)signing=null;}
}

let economicsOpen=false;
function financeView(){
  // V10 finance hierarchy. All records and edits remain first-party API-backed.
  // No demo balances, inferred payment platforms, exchange rates or mock counts.
  const tabs=[['payments','payments'],['prices','subscriptionPrices'],['methods','paymentDetailsTab'],['portfolio','ledgerTab']];
  const selected=tabs.some(([id])=>id===state.financeTab)?state.financeTab:'payments';
  const tabBar='<div class="subtabs page-tabs finance-tabs" role="tablist" aria-label="'+esc(t('payments'))+'">'+tabs.map(([id,label])=>
    '<button type="button" role="tab" id="finance-tab-'+id+'" class="subtab'+(selected===id?' active':'')+'" data-finance-tab="'+id+'" aria-controls="finance-tabpanel" aria-selected="'+(selected===id)+'" tabindex="'+(selected===id?'0':'-1')+'">'+esc(t(label))+'</button>'
  ).join('')+'</div>';
  const linkCard=(title,note,attributes)=>`<button type="button" class="link-card" ${attributes}><span><strong>${esc(title)}</strong><small>${esc(note)}</small></span>${icon('chevron')}</button>`;
  const plans=[['10_days','directoryPlan10Days'],['1_month','directoryPlan1Month'],['3_months','directoryPlan3Months']];
  let body='';
  if(selected==='payments'){
    // Existing server-paginated financial ledger and explicit review steps are unchanged.
    body='<div class="finance-payments-content">'+paymentsView()+'</div><button type="button" class="quiet-link" data-action="deliveryList">'+esc(t('deliveryQueue'))+icon('chevron')+'</button>';
  }else if(selected==='prices'){
    // Penpot «Обуна нархлари»: one card per method, its three terms side by side.
    body=linkCard(t('fxTitle'),t('fxSubtitle'),'data-action="subscriptionFx"')+'<div class="method-grid method-grid-3">'+
      [['visa','Visa'],['alipay','Alipay'],['wechat','WeChat']].map(([method,title])=>`<section class="method-card"><h2>${title}</h2><div class="tile-row">${plans.map(([plan,label])=>`<button type="button" class="tile-btn" data-price-target="${method}-${plan}" aria-label="${title} · ${esc(t(label))}">${esc(t(label))}</button>`).join('')}</div></section>`).join('')+'</div>';
  }else if(selected==='methods'){
    // Penpot «Реквизитлар»: one tariff is one row; both QR scopes sit beside it.
    const bank=(id,title)=>linkCard(title,t('bankProtected'),`data-setting-kind="payment_details" data-bank="${id}"`);
    body=`<section class="finance-group"><h2>${esc(t('bankDetails'))}</h2><div class="bank-grid">${bank('dc_city','DC City')}${bank('alif','Alif')}</div></section><section class="finance-group"><h2>${esc(t('qrByTariff'))}</h2><div class="method-grid method-grid-2">`+
      [['alipay','Alipay'],['wechat','WeChat']].map(([method,title])=>`<section class="method-card"><h2>${title}</h2>${plans.map(([plan,label])=>`<div class="qr-row" data-qr-tariff="${method}-${plan}"><span>${esc(t(label))}</span>${[['subscription','qrSubscription'],['subscription_20','qrDiscount20']].map(([scope,name])=>`<button type="button" class="tile-btn" data-payment-qr-target="${method}-${plan}" data-qr-scope="${scope}" aria-label="${title} · ${esc(t(label))} · ${esc(t(name))}">${esc(t(name))}</button>`).join('')}</div>`).join('')}</section>`).join('')+
      `</div></section>${linkCard(t('lavaTop'),t('lavaSubtitle'),'data-action="lavaMenu"')}`;
  }else{
    // Penpot «Ҳисоб дафтари»: the entries come first; economics opens below.
    const entries=(financePortfolio?.items||[]).map(ledgerRowButton).join('');
    body='<section class="finance-portfolio-inline">'+btn('ledgerAdd','portfolioEditor','primary ledger-new')+
      (financePortfolioLoading?statePanel('loading'):financePortfolio?.error?statePanel('error')+btn('retry','portfolioRefresh'):entries?`<div class="ledger-list">${entries}</div>`:statePanel('empty'))+
      (financePortfolio?.next_before_id?'<button class="btn" data-finance-portfolio-next="'+Number(financePortfolio.next_before_id)+'">'+esc(t('next'))+'</button>':'')+
      '<p class="source-note">'+esc(t('ledgerHistoryKept'))+'</p></section>'+
      `<details class="link-details finance-economics" data-economics-more ${economicsOpen?'open':''}><summary class="link-card"><span><strong>${esc(t('economicsMore'))}</strong><small>${esc(t('economicsMoreHint'))}</small></span>${icon('chevron')}</summary><div class="link-details-body"><div class="economics-tools">${btn('addOwnerTime','ownerTimeEditor')}</div>${economicsSection()}<p class="source-note">${esc(t('ledgerRateHint'))}</p></div></details>`;
  }
  return '<div class="finance-page">'+tabBar+'<div id="finance-tabpanel" class="finance-content" role="tabpanel" aria-labelledby="finance-tab-'+selected+'">'+body+'</div></div>';
}

// §9.4 NXT-020: read-only economics beside the owner ledger. Every figure keeps
// its label (actual / estimate / unknown); currencies are never added together.
async function loadShopEconomics(){
  if(!state.actor||state.route!=='payments'||state.financeTab!=='portfolio'||!shopBridgeAvailable())return;
  const ticket=++shopEconomicsRequest,at=epoch;
  const stale=()=>ticket!==shopEconomicsRequest||at!==epoch||state.route!=='payments'||state.financeTab!=='portfolio';
  shopEconomics={loading:true};render();
  try{
    const data=await shopBridgeApi('/finance/shop-summary?days=30&channel=all&currency=TJS');
    if(stale())return;
    shopEconomics={data};
  }catch(_){
    if(stale())return;
    shopEconomics={error:true};
  }
  render();
}
async function loadFinanceEconomics(){
  if(!state.actor||state.route!=='payments'||state.financeTab!=='portfolio')return;
  const ticket=++financeEconomicsRequest,at=epoch;
  const stale=()=>ticket!==financeEconomicsRequest||at!==epoch||state.route!=='payments'||state.financeTab!=='portfolio';
  financeEconomics={loading:true};
  if(shopBridgeAvailable())void loadShopEconomics();
  else shopEconomics=null;
  render();
  try{const data=await api('economics/read',{days:30});if(stale())return;financeEconomics={data};}
  catch(_){if(stale())return;financeEconomics={error:true};}
  render();
}
const economicsMoney=(byCurrency)=>Object.entries(byCurrency||{}).map(([code,value])=>value===null?'—':`${value} ${code}`).join(' · ')||'—';
const economicsLabel=label=>`<span class="pill ${label==='actual'?'green':label==='estimate'?'amber':'gray'}">${esc(t(label==='actual'?'economicsActual':label==='estimate'?'economicsEstimate':'analyticsUnknown'))}</span>`;
const consolidatedMinor=value=>value===null||value===undefined?null:(Number(value)/100).toFixed(2)+' TJS';
const parseDecimal=value=>{const n=Number(value);return value!==null&&value!==undefined&&value!==''&&Number.isFinite(n)?n:null;};
function consolidatedFinanceSection(d){
  if(!shopBridgeAvailable())return '';
  if(!shopEconomics||shopEconomics.loading)return `<section class="finance-group economics-panel" data-consolidated-finance><h2>${esc(t('consolidatedTitle'))}</h2>${statePanel('loading')}</section>`;
  if(shopEconomics.error){
    return `<section class="finance-group economics-panel" data-consolidated-finance><h2>${esc(t('consolidatedTitle'))}</h2><p class="source-note" role="status">${esc(t('consolidatedShopOffline'))}</p>${btn('retry','shopEconomicsRetry')}</section>`;
  }
  const s=shopEconomics.data||{},rep=s.report||{};
  const flow=d.cash_flow||{},period=d.period||{};
  const hskFlowReady=flow.available!==false;
  const hskRev=hskFlowReady?parseDecimal(flow.receipts?.by_currency?.TJS):null;
  const hskExp=hskFlowReady?parseDecimal(flow.manual_expenses?.by_currency?.TJS):null;
  const hskPayout=hskFlowReady?parseDecimal(flow.partner_payouts?.by_currency?.TJS):null;
  const hskTotalExp=hskFlowReady&&(hskExp!==null||hskPayout!==null)?(hskExp||0)+(hskPayout||0):null;
  const netByCurrency=flow.net_by_currency?.by_currency||{};
  const hskNet=hskFlowReady?parseDecimal(netByCurrency.TJS):null;
  const hskCash=hskFlowReady?(parseDecimal(period.by_currency?.TJS?.cash_profit)??hskNet):null;
  const shopRev=typeof rep.recognizedRevenueMinor==='number'?rep.recognizedRevenueMinor/100:null;
  const shopCost=typeof rep.recognizedCostMinor==='number'?rep.recognizedCostMinor/100:null;
  const shopNet=typeof rep.netProfitMinor==='number'?rep.netProfitMinor/100:null;
  const shopCash=typeof rep.cashBalanceMinor==='number'?rep.cashBalanceMinor/100:null;
  const shopPartial=Boolean(rep.partial||s.unverified_proof_count>0||shopCost===null||shopNet===null);
  const fmtTjs=v=>v===null?t('analyticsStateNoData'):v.toFixed(2)+' TJS';
  const fmtHsk=v=>!hskFlowReady?t('analyticsStateDetailLimited'):fmtTjs(v);
  const sumTjs=(hskVal,shopVal,allowShop)=>!hskFlowReady||!allowShop?null:(hskVal!==null||shopVal!==null)?(hskVal||0)+(shopVal||0):null;
  const combRev=sumTjs(hskRev,shopRev,shopRev!==null);
  const combExp=sumTjs(hskTotalExp,shopCost,!shopPartial&&shopCost!==null);
  const combNet=sumTjs(hskNet,shopNet,!shopPartial&&shopNet!==null);
  const combCash=sumTjs(hskCash,shopCash,shopCash!==null);
  const table=analyticTable(
    ['consolidatedSource','economicsReceipts','economicsExpenses','consolidatedNet','consolidatedCash'],
    [
      [t('consolidatedHskAi'),fmtHsk(hskRev),fmtHsk(hskTotalExp),fmtHsk(hskNet),fmtHsk(hskCash)],
      [t('consolidatedShop'),fmtTjs(shopRev),fmtTjs(shopCost),fmtTjs(shopNet),fmtTjs(shopCash)],
      [t('consolidatedCombinedTjs'),fmtTjs(combRev),fmtTjs(combExp),fmtTjs(combNet),fmtTjs(combCash)],
    ],
  );
  const otherCodes=[...new Set([...Object.keys(flow.receipts?.by_currency||{}),...Object.keys(flow.manual_expenses?.by_currency||{}),...Object.keys(netByCurrency)])].filter(c=>c!=='TJS').sort();
  const otherNet=otherCodes.map(c=>`${netByCurrency[c]??'—'} ${c}`).join(' · ')||'—';
  const hskOwnerTime=(period.owner_time?.hours??'0.00')+' · '+economicsMoney(period.owner_time?.value_by_currency?.by_currency);
  const shopTime=s.owner_work_time;
  const shopOwnerTime=shopTime?`${Number(shopTime.hours||0).toFixed(2)} · ${shopTime.time_cost_tjs_minor===null?t('analyticsUnknown'):consolidatedMinor(shopTime.time_cost_tjs_minor)}`:t('analyticsStateNoData');
  const sharedCost=s.shared_unallocated_cost_minor===null||s.shared_unallocated_cost_minor===undefined?t('analyticsUnknown'):consolidatedMinor(s.shared_unallocated_cost_minor);
  const details=analyticRows([
    ['consolidatedSharedCost',sharedCost],
    ['consolidatedOwnerTimeHsk',hskOwnerTime],
    ['consolidatedOwnerTimeShop',shopOwnerTime],
    ...(otherCodes.length?[['consolidatedOtherCurrencies',otherNet]]:[]),
  ]);
  return `<section class="finance-group economics-panel" data-consolidated-finance><h2>${esc(t('consolidatedTitle'))} · ${esc(t('monthly'))}</h2>${table}${details}`
    +(shopPartial?`<p class="source-note">${economicsLabel('unknown')} ${esc(t('consolidatedPartial'))}</p>`:'')
    +`<p class="source-note">${economicsLabel('actual')} ${esc(t('consolidatedNoDoubleCount'))}</p></section>`;
}
function economicsSection(){
  if(!financeEconomics||financeEconomics.loading)return `<section class="finance-group economics-panel"><h2>${esc(t('economicsCashFlow'))}</h2>${statePanel('loading')}</section>`;
  if(financeEconomics.error)return `<section class="finance-group economics-panel"><h2>${esc(t('economicsCashFlow'))}</h2><p class="alert" role="alert">${esc(t('error'))}</p></section>`;
  const d=financeEconomics.data,flow=d.cash_flow||{},cac=d.partner_cac||{};
  let cash='';
  if(flow.available===false)cash=`<p class="source-note">${esc(t('analyticsStateDetailLimited'))}</p>`;
  else{
    const codes=[...new Set([...Object.keys(flow.receipts?.by_currency||{}),...Object.keys(flow.manual_expenses?.by_currency||{}),...Object.keys(flow.partner_payouts?.by_currency||{})])].sort();
    const cell=(part,code)=>flow[part]?.by_currency?.[code]??'—';
    cash=analyticTable(['economicsCurrency','economicsReceipts','economicsExpenses','economicsPartnerPayouts','economicsNet'],
      codes.map(code=>[code,cell('receipts',code),cell('manual_expenses',code),cell('partner_payouts',code),cell('net_by_currency',code)]))
      +`<p class="source-note">${economicsLabel('actual')} ${esc(t('economicsHint'))}</p>`
      +`<p class="source-note">${economicsLabel('unknown')} ${esc(t('economicsRefundsUnknown'))}: ${esc(economicsMoney(flow.refunds_and_chargebacks?.by_currency))}</p>`
      +`<p class="source-note">${economicsLabel('estimate')} ${esc(t('economicsAiEstimate'))}: ${esc((flow.ai_cost_usd?.value??'—')+' USD')}</p>`
      +`<p class="source-note">${esc(t('economicsNotRecorded'))}</p>`;
  }
  const acquisition=analyticRows([['economicsPartnerSpend',(cac.spend_usd??'—')+' USD'],['economicsFirstPayers',cac.first_paying_customers??'—'],
    ['economicsCostPerCustomer',cac.cac_usd?cac.cac_usd+' USD':t('analyticsStateNoData')]]);
  const cohorts=analyticTable(['economicsCohort','economicsRegistered','economicsPaying','economicsRevenue','economicsPerPaying'],
    (d.cohorts||[]).map(row=>row.available===false?[dateOnly(row.cohort_start).slice(3),'—','—',t('analyticsStateDetailLimited'),'—']:
      [dateOnly(row.cohort_start).slice(3),row.registered_accounts,row.paying_accounts,economicsMoney(row.revenue_by_currency?.by_currency),economicsMoney(row.revenue_per_paying?.by_currency)]));
  // §9.3: ROI, break-even, full customer cost and owner time need categorized expenses.
  const period=d.period||{};let profitability='';
  if(period.available){
    const codes=Object.keys(period.by_currency||{}).sort();
    const pct=value=>value===null||value===undefined?t('analyticsStateNoData'):value+'%';
    const val=(value,code)=>value===null||value===undefined?t('analyticsStateNoData'):value+' '+code;
    profitability=analyticTable(['economicsCurrency','economicsRoi','economicsBreakEven','economicsFullCac','economicsCashProfit','economicsEconomicProfit'],
      codes.map(code=>{const row=period.by_currency[code];return [code,pct(row.roi_percent),row.break_even_paying_accounts??t('analyticsStateNoData'),
        val(row.full_cac,code),row.cash_profit+' '+code,row.economic_profit+' '+code];}))
      +analyticRows([['economicsCategories',Object.entries(period.expenses_by_category||{}).map(([key,values])=>t(key==='uncategorized'?'ledgerCategoryNone':(LEDGER_CATEGORIES.find(([k])=>k===key)||[])[1]||key)+': '+economicsMoney(values)).join(' · ')||'—'],
        ['economicsOwnerHours',(period.owner_time?.hours??'0.00')+' · '+economicsMoney(period.owner_time?.value_by_currency?.by_currency)]])
      +`<p class="source-note">${esc(t('economicsProfitabilityHint'))}</p>`;
  }
  return `<section class="finance-group economics-panel"><h2>${esc(t('economicsCashFlow'))} · ${esc(t('monthly'))}</h2>${cash}</section>`
    +consolidatedFinanceSection(d)
    +(profitability?`<section class="finance-group economics-panel"><h2>${esc(t('economicsProfitability'))}</h2>${profitability}</section>`:'')
    +`<section class="finance-group economics-panel"><h2>${esc(t('economicsPartnerChannel'))}</h2>${acquisition}<p class="source-note">${economicsLabel('actual')} ${esc(t('economicsPartnerNote'))}</p></section>`
    +`<section class="finance-group economics-panel"><h2>${esc(t('economicsCohorts'))}</h2>${cohorts}<p class="source-note">${economicsLabel('unknown')} ${esc(t('economicsContributionUnknown'))}</p></section>`
    +`<div class="statistics-export economics-export">${exportMenu('economics')}</div>`;
}
async function loadFinancePortfolio(before=null){
  if(!state.actor||state.route!=='payments'||state.financeTab!=='portfolio')return;
  if(before===null)void loadFinanceEconomics();
  const ticket=++financePortfolioRequest,at=epoch;
  financePortfolioLoading=true;render();
  try{
    const data=await api('portfolio/read',{include_read_only:true,...(before?{before_id:before}:{})});
    if(ticket!==financePortfolioRequest||at!==epoch||state.route!=='payments'||state.financeTab!=='portfolio')return;
    financePortfolio={items:Array.isArray(data.items)?data.items:[],next_before_id:data.next_before_id||null};
  }catch(error){
    if(ticket!==financePortfolioRequest||at!==epoch||state.route!=='payments'||state.financeTab!=='portfolio')return;
    financePortfolio={error:true,items:[]};
  }finally{
    if(ticket===financePortfolioRequest&&at===epoch&&state.route==='payments'&&state.financeTab==='portfolio'){
      financePortfolioLoading=false;render();
    }
  }
}
// Penpot A1 «Реклама жойлари»: status of both places and their seven-day views.
let adPlacementsData=null,adPlacementsRequest=0;
async function loadAdPlacements(){
  const token=++adPlacementsRequest,at=epoch;
  try{
    const data=await api('settings/read',{kind:'ad_placements'});
    if(token!==adPlacementsRequest||at!==epoch)return;
    if(data.settings?.ad_placements?.version!==2)throw Error('invalid_settings');
    adPlacementsData={rules:data.settings.ad_placements.placements,stats:data.stats};
  }catch(error){if(token!==adPlacementsRequest||at!==epoch)return;adPlacementsData={error:true};}
  if(state.actor&&state.route==='marketing'&&state.marketingTab==='placements'&&state.phase==='ready')render();
}
function adPlacementsPage(){
  const d=adPlacementsData,ids=Object.keys(adPlacementLabels);
  const card=id=>{
    const rule=d?.rules?.[id];
    const note=rule?(rule.daily_cap>0?t('adPlacementDaily').replace('{count}',rule.daily_cap):t('adPlacementNoCap'))+'  ·  '+t('adPlacementPlatforms').replace('{count}',rule.clients.filter(client=>client!=='desktop').length):d?.error?t('error'):t('loading');
    return `<button type="button" class="placement-card" data-ad-placement="${id}"><span class="placement-main"><strong>${esc(t(adPlacementLabels[id]))}</strong><small>${esc(note)}</small></span>${rule?`<span class="pill ${rule.enabled?'green':'gray'}">${esc(t(rule.enabled?'adPlacementActive':'adPlacementOff'))}</span>`:''}${icon('chevron')}</button>`;
  };
  const clients=[['miniapp','adPlacementMiniApp'],['pwa','adPlacementPwa'],['android','analyticsAndroid'],['desktop','adPlacementDesktop'],['unknown','analyticsUnknown']];
  const count=(id,client,kind='views')=>{const value=d?.stats?.placements?.[id]?.[client]?.[kind];return Number.isSafeInteger(value)&&value>=0?value:null;};
  const total=(id,kind='views')=>{const values=clients.map(([client])=>count(id,client,kind));return values.some(value=>value===null)?null:values.reduce((a,b)=>a+b,0);};
  const cell=value=>`<td>${value===null?'—':esc(number(value))}</td>`;
  const views=`<section class="panel placement-views"><div class="placement-views-top"><h2>${esc(t('adPlacementViews'))}</h2><span>${esc(t('adPlacementWeek'))}</span></div><table><thead><tr><th scope="col">${esc(t('platform'))}</th>${ids.map(id=>`<th scope="col">${esc(t(adPlacementLabels[id]))}</th>`).join('')}</tr></thead><tbody>${clients.map(([client,label])=>`<tr class="${client==='unknown'?'is-unknown':''}"><th scope="row">${esc(t(label))}</th>${ids.map(id=>cell(count(id,client))).join('')}</tr>`).join('')}</tbody><tfoot><tr><th scope="row">${esc(t('adPlacementTotal'))}</th>${ids.map(id=>cell(total(id))).join('')}</tr><tr><th scope="row">${esc(t('adPlacementOpened'))}</th>${ids.map(id=>cell(total(id,'opened'))).join('')}</tr></tfoot></table></section>`;
  // A product's own screen is not an ordinary ad: its counts stand apart.
  const told=kind=>{const value=total('shop',kind);return value===null?'—':number(value);};
  const shop=shopBridgeAvailable()?`<button type="button" class="link-card" data-marketing-kind="shop_recommendations"><span><strong>${esc(t('shopScreens'))}</strong><small>${esc(t('weekly'))}: ${esc(t('shopScreensCounts').replace('{views}',told('views')).replace('{opened}',told('opened')))}</small></span>${icon('chevron')}</button>`:'';
  return `<div class="placement-page"><h2 class="placement-title">${esc(t('adPlacements'))}</h2><p class="placement-note">${esc(t('adPlacementsNote'))}</p><div class="placement-grid">${ids.map(card).join('')}</div>${views}<button type="button" class="link-card" data-marketing-kind="limit_restore"><span><strong>${esc(t('limitRestore'))}</strong><small>${esc(t('adPlacementViews'))} · ${esc(t('weekly'))}: ${total('limit_restore')===null?'—':esc(number(total('limit_restore')))}</small></span>${icon('chevron')}</button>${shop}</div>`;
}
function managementView(){
  if(state.route==='course')return renderCourseView();
  const listCard=(title,rows)=>`<section class="panel list-card"><h2>${esc(t(title))}</h2><div class="management-list">${rows}</div></section>`;
  if(state.route==='marketing'){
    if(state.marketingTab==='placements')return adPlacementsPage();
    return `<div class="management-page">${listCard('marketingCampaigns',
      managementRow(t('messages'),'data-action="messageList"','mega')+managementRow(t('adCampaigns'),'data-campaign-list="ad"','mega')
      +managementRow(t('adPlacements'),'data-action="adPlacementsOpen"','sliders')
      +managementRow(t('releaseCampaigns'),'data-campaign-list="release"','mega')+managementRow(t('discountCampaigns'),'data-campaign-list="discount"','mega')
      +managementRow(t('desktopPromo'),'data-marketing-kind="desktop_promo"','mega')+managementRow(t('courseAds'),'data-marketing-kind="course_ad"','mega')
      +(shopBridgeAvailable()?managementRow(t('shopRecommendations'),'data-marketing-kind="shop_recommendations"','bag')+managementRow(t('premiumQrOffer'),'data-marketing-kind="premium_qr_offer"','bag')+managementRow(t('shopMilestones'),'data-marketing-kind="shop_milestones"','bag'):'')
      +managementRow(t('partners'),'data-action="partnerList"','mega')+managementRow(t('partnerPayouts'),'data-action="payoutList"','mega'))}</div>`;
  }
  // Penpot «Созламалар»: one list; security is its own last row.
  const security=state.actor?.passkey_management_available
    ?`<button type="button" class="link-card" data-action="ownerSecurity"><span><strong>${esc(t('ownerSecurity'))}</strong></span>${icon('chevron')}</button>`:'';
  return `<div class="management-page">${listCard('appSettings',
    managementRow(t('aiModel'),'data-setting-kind="ai_model"','sliders')+managementRow(t('helpContact'),'data-setting-kind="help_contact"','sliders')
    +managementRow(t('requiredChannels'),'data-channels-kind="list"','sliders')+managementRow(t('channelMode'),'data-channels-kind="mode"','sliders')
    +managementRow(t('notices'),'data-action="noticeList"','sliders')+managementRow(t('noticeSmartStudy'),'data-notice-key="smart_study"','sliders')
    +managementRow(t('learningLoopTitle'),'data-setting-kind="learning_loop"','sliders')+managementRow(t('androidUpdatePolicy'),'data-setting-kind="android_update"','sliders'))}${security}</div>`;
}
// Concurrent section reads share one assertion/exchange: each assertion id is
// single-use on the Shop side, so parallel exchanges would only waste them.
let shopBearerInFlight=null;
async function ensureShopBearer(force=false){
  if(!shopBridgeAvailable())throw new ApiError('shop_bridge_disabled',404);
  const origin=state.actor.shop_origin;
  if(!force&&shopBridgeState.token&&shopBridgeState.origin===origin&&shopBridgeState.expiresAt>Date.now()+30000){
    return shopBridgeState.token;
  }
  if(shopBearerInFlight&&shopBearerInFlight.epoch===epoch&&(!force||shopBearerInFlight.forced))return shopBearerInFlight.promise;
  const entry={epoch,forced:force,promise:null};
  entry.promise=exchangeShopBearer().finally(()=>{if(shopBearerInFlight===entry)shopBearerInFlight=null;});
  shopBearerInFlight=entry;
  return entry.promise;
}
async function exchangeShopBearer(){
  const currentEpoch=epoch;
  const signed=await api('shop/bridge/assertion',{});
  if(currentEpoch!==epoch||!state.actor)throw new ApiError('stale',0);
  const exchanged=await fetch(signed.shop_origin+'/api/v1/owner-bridge',{
    method:'POST',mode:'cors',credentials:'omit',cache:'no-store',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({assertion:signed.assertion}),
  });
  const data=await exchanged.json().catch(()=>({}));
  if(currentEpoch!==epoch||!state.actor)throw new ApiError('stale',0);
  if(!exchanged.ok||typeof data.token!=='string')throw new ApiError(data.error||'shop_bridge_error',exchanged.status);
  shopBridgeState.token=data.token;
  shopBridgeState.origin=signed.shop_origin;
  shopBridgeState.expiresAt=Date.parse(data.expires_at||'')||(Date.now()+14*60*1000);
  return shopBridgeState.token;
}
async function shopBridgeApi(path,{method='GET',body=null,blob=null,as='json',headers={}}={}){
  const currentEpoch=epoch;
  const run=async force=>{
    const token=await ensureShopBearer(force);
    const origin=shopBridgeState.origin;
    const reqHeaders={Authorization:'Bearer '+token,...headers};
    if(blob)reqHeaders['Content-Type']=blob.type;
    else if(body!==null)reqHeaders['Content-Type']='application/json';
    return fetch(origin+'/api/v1/owner'+path,{
      method,mode:'cors',credentials:'omit',cache:'no-store',
      headers:reqHeaders,body:blob||(body!==null?JSON.stringify(body):undefined),
    });
  };
  let response=await run(false);
  if(response.status===401){shopBridgeState.token=null;response=await run(true);}
  const data=await (response.ok&&as==='file'?response.blob().then(blob=>({blob,disposition:response.headers.get('Content-Disposition')||''})):response.ok&&as==='blob'?response.blob():response.json().catch(()=>({})));
  if(currentEpoch!==epoch||!state.actor)throw new ApiError('stale',0);
  if(!response.ok)throw new ApiError(data.error?.code||data.reason||'shop_bridge_error',response.status);
  return data;
}
// The Shop's own sections live in shop.js. An owner who stays in HSK AI never
// downloads them; it gets the shell's tools here and exposes nothing global.
let shopUi=null,shopUiLoading=null;
function loadShopUi(){
  if(shopUi)return Promise.resolve(shopUi);
  return shopUiLoading??=new Promise((resolve,reject)=>{
    const script=document.createElement('script');script.src='/admin/assets/shop.js';
    script.onload=()=>resolve(shopUi=window.HSKAI_ADMIN_SHOP({
      esc,icon,date,skeleton,segmented:segmentedSelect,drawer,close:closeDrawer,drawerId:()=>drawerId,back:step=>{drawerBack=step;},notice:showNoticeText,
      api:shopBridgeApi,approve:async(action,target,body)=>(await shopBridgeStepUp(action,await shopPayloadHash(action,target,body))).receipt_id,
      origin:()=>state.actor?.shop_origin||'',active:()=>!!state.actor&&inShopContext(),refresh:()=>inShopContext()?loadShopData():null,adminLink:id=>`<div class="management-list">${shopAdminLink(id)}</div>`,
    }));
    script.onerror=()=>{shopUiLoading=null;script.remove();reject(new ApiError('shop_bridge_error',0));};
    document.head.append(script);
  });
}
async function shopBridgeStepUp(action,payloadHash){
  if(!shopBridgeAvailable())throw new ApiError('shop_bridge_disabled',404);
  if(!supportsPasskey())throw new ApiError('passkeyUnsupported',0);
  const currentEpoch=epoch,control=new AbortController();
  const options=await api('auth/step-up/options',{
    action:'shop.bridge_step_up',target:'shop',
    payload:{shop_action:action,payload_hash:payloadHash},
  });
  if(currentEpoch!==epoch||!state.actor)throw new ApiError('stale',0);
  const credential=await requestNativePasskey(options.publicKey,control);
  if(currentEpoch!==epoch||!state.actor)throw new ApiError('stale',0);
  await api('auth/step-up/verify',{step_up_id:options.step_up_id,credential:serialize(credential)});
  const signed=await api('shop/bridge/step-up',{
    step_up_id:options.step_up_id,action,payload_hash:payloadHash,
  });
  return shopBridgeApi('/step-up/bridge',{method:'POST',body:{assertion:signed.assertion}});
}
async function loadShopData(force=false){
  if(!inShopContext()||!isShopRoute(state.route)){state.phase='ready';state.error='error';render();return;}
  // A forced refresh drops the cached bearer and lists before this read takes
  // its own token, so the read that follows is never judged stale by itself.
  if(force){shopBridgeState.token=null;shopBridgeState.overview=null;resetShopSections();}
  const current=++view,authEpoch=epoch,route=state.route,token=++shopSectionToken;
  if(route==='shopHome')void loadShopAlerts();
  const known=shopBridgeState.overview&&Date.now()-shopBridgeState.readAt<SECTION_CACHE_MS?shopBridgeState.overview:null;
  state.phase=known?'ready':'loading';state.error=null;shopBridgeState.error=false;
  const list=route==='shopProducts'?['products','/products']:['shopBatches','shopHome'].includes(route)?['orders','/orders?view=active']:route==='shopDemand'?['demand',shopDemandPath()]:null;
  // The counts and the list read a moment ago stay on screen while both are read
  // again; leaving the Shop still drops them (S41).
  const kept=known&&list?shopSections[list[0]]?.data||null:null;
  if(list)shopSections[list[0]]={loading:!kept,error:false,data:kept};
  render();
  const stale=()=>current!==view||authEpoch!==epoch||!state.actor||token!==shopSectionToken||state.route!==route;
  // The section list loads beside the overview; its failure stays inside its
  // own panel and never hides the counts, queue or pauses that did load.
  const sectionRead=list?Promise.all([shopBridgeApi(list[1]),list[0]==='demand'?null:loadShopUi()]).then(([data])=>{
    if(!stale()){shopSections[list[0]]={loading:false,error:false,data};if(state.phase==='ready'&&!(kept&&sameAnswer(kept,data)))render();}
  },()=>{if(!stale()){shopSections[list[0]]={loading:false,error:true,data:null};if(state.phase==='ready')render();}}):null;
  // Finance and Settings have no list of their own; a row there opens a sheet.
  if(['shopFinance','shopSettings'].includes(route))void loadShopUi().catch(()=>{});
  try{
    const overview=await shopBridgeApi('/overview');
    if(stale())return;
    shopBridgeState.overview=overview&&Array.isArray(overview.sections)?overview:null;
    shopBridgeState.pauses=Array.isArray(overview?.pauses)?overview.pauses:[];shopBridgeState.readAt=Date.now();
    state.phase='ready';if(!known||!sameAnswer(known,overview,['generated_at','as_of','age_seconds']))render();
  }catch(error){
    if(stale())return;
    shopBridgeState.error=true;shopBridgeState.overview=null;state.phase='ready';render();
  }
  if(sectionRead)await sectionRead;
}
const shopValue=value=>Number.isInteger(value)?String(value):t('shopUnknown');
// §11.5: totals only, counted by the Shop from its own orders, prices and money.
// What the Shop does not measure is not listed, so nothing reads as a zero.
const shopDemandDays=30;
const shopFunnelKeys=[['visits','visits'],['productViews','productViews'],['qrScans','qrScans'],['requests','requestsCreated'],['boundOrders','boundOrders'],['quotes','quotesIssued'],['checkouts','checkoutStarted'],
  ['fundsReceipts','fundsReceived'],['sales','verifiedSales'],['fulfilled','fulfilled'],['refundTransfers','refunded']];
function shopDemandPath(){
  // The Shop refuses a moment ahead of its own clock; a phone may run a little fast.
  const end=new Date(Date.now()-120000),start=new Date(end.getTime()-shopDemandDays*86400000);
  return '/analytics/funnel-sources?from='+encodeURIComponent(start.toISOString())+'&until='+encodeURIComponent(end.toISOString());
}
function shopDemandPanel(){
  const entry=shopSections.demand;
  if(!entry||entry.loading)return skeleton('rows');
  if(entry.error)return shopListError();
  const counts=entry.data&&typeof entry.data.counts==='object'&&entry.data.counts?entry.data.counts:{};
  return `<p class="source-note">${esc(t('shopDemandPeriod'))}</p><div class="grid metrics shop-metrics shop-funnel">${shopFunnelKeys.map(([key,label])=>courseMetric(t('shopFunnel_'+label),shopValue(counts[key]),'')).join('')}</div>`;
}
function shopCountRows(section){
  const counts=section&&section.counts&&typeof section.counts==='object'?section.counts:{};
  // A count the panel has no name for is shown neutrally, never dropped or raw.
  return Object.keys(counts).map(key=>courseMetric(adminCopy['shopCount_'+key]||t('shopOtherCount'),shopValue(counts[key]),'')).join('');
}
const shopQueueItems=sectionId=>Array.isArray(shopBridgeState.overview?.queue?.items)?shopBridgeState.overview.queue.items.filter(item=>item.section===sectionId):[];
function shopQueueRows(sectionId){
  const items=shopQueueItems(sectionId);
  if(!items.length)return `<p class="source-note">${esc(t('shopQueueEmpty'))}</p>`;
  return `<div class="management-list">${items.map(item=>{
    const reason=adminCopy['shopReason_'+item.reason]||t('shopUnknown');
    const tone=item.reason==='effect_unknown'?'amber':item.reason==='blocked'?'red':'gray';
    return `<div class="management-row shop-queue-row"><strong>${esc(adminCopy['shopKind_'+item.kind]||t('shopKindJob'))}<small>${item.order_ref?esc(item.order_ref)+' · ':''}${esc(date(item.created_at))}</small></strong><span class="pill ${tone}">${esc(reason)}</span></div>`;
  }).join('')}</div>`;
}
// Only a stopped Shop is news: a running one needs no line in every section.
function shopPauseStrip(){
  const stopped=(Array.isArray(shopBridgeState.pauses)?shopBridgeState.pauses:[]).filter(item=>item.active);
  if(!stopped.length)return '';
  return `<div class="shop-pauses" role="status">${stopped.map(item=>`<span class="pill red">${esc(adminCopy['shopPause_'+item.scope]||t('shopPauses'))}: ${esc(t('shopPaused'))}</span>`).join('')}</div>`;
}
// Every section reads again when it opens, so the button appears only here.
const shopListError=()=>`<p class="alert" role="alert">${esc(t('shopSectionError'))}</p>${btn('shopRefresh','shopRefresh')}`;
function shopListPanel(kind){
  const entry=shopSections[kind];
  if(!entry||entry.loading)return skeleton('rows');
  if(entry.error)return shopListError();
  return kind==='products'?shopUi.productList(entry.data):shopUi.orderList(entry.data);
}
const shopCount=(section,key)=>{const value=(shopBridgeState.overview?.sections||[]).find(item=>item.section===section)?.counts?.[key];return Number.isInteger(value)?value:null;};
// What only the owner can do, most urgent first. Routine work is not listed.
const shopDuties=[['finance','payments_to_confirm','shopFinance','wallet'],['orders','to_purchase','shopBatches','box'],['finance','refunds_due','shopFinance','wallet'],
  ['orders','to_quote','shopBatches','box'],['orders','support_open','','mega']];
function shopHomeView(){
  const asked=(shopBridgeState.overview?.queue?.items||[]).filter(item=>item.section==='products').length;
  const row=(label,count,attributes,glyph)=>managementRow(label,attributes,glyph,String(count));
  // An order that waits for the owner's yes or purchase opens here, without a list between.
  const listed=(shopSections.orders?.data?.items||[]),named={to_quote:listed.filter(item=>item.quote_prepared).length,to_purchase:listed.filter(item=>item.to_purchase).length};
  const prepared=shopUi&&shopSections.orders?.data?shopUi.waitingOrders(shopSections.orders.data):[];
  const duties=prepared.join('')+shopDuties.map(([section,key,route,glyph])=>{const known=shopCount(section,key),count=known&&prepared.length&&named[key]?known-named[key]:known,one=shopOneDebt(key,count);
    return one?shopMoneyRow(one):count>0?row(t('shopCount_'+key),count,route?`data-route="${route}"`:'data-shop="letters"',glyph):'';}).join('')+(asked?row(t('shopProductQuestions'),asked,'data-route="shopProducts"','bag'):'');
  const figures=[['orders','open'],['orders','in_transit'],['products','products_published'],['products','products_draft']].map(([section,key])=>courseMetric(t('shopCount_'+key),shopValue(shopCount(section,key)),'')).join('');
  return `<div class="management-page shop-page">${shopPauseStrip()}<section class="management-section shop-duties"><h2>${esc(t('shopQueue'))}</h2>${duties?`<div class="management-list">${duties}</div>`:`<p class="source-note">${esc(t('shopQueueEmpty'))}</p>`}</section><div class="grid metrics shop-metrics">${figures}</div></div>`;
}
function shopAllSections(){
  void loadShopUi().catch(()=>{});
  drawer('shopAllSections',`<div class="shop-sections"><p class="source-note">${esc(t('shopAllNativeNote'))}</p>${shopAllNativeSections.map(([title,items])=>`<section class="management-section"><h2>${esc(t(title))}</h2><div class="management-list">${items.map(([id,verb,glyph])=>managementRow(shopAdminName(id),`data-shop="${verb}"`,glyph)).join('')}</div></section>`).join('')}${shopAdminSections.map(([title,ids])=>`<section class="management-section"><h2>${esc(t(title))}</h2><div class="management-list">${ids.map(shopAdminLink).join('')}</div></section>`).join('')}</div>`);
  $('drawerFoot').hidden=true;
}
// Shop messages: money that waits, buyers' open questions and alerts the Shop raised.
let shopAlerts=null;
const shopMoneyWaits=['payments_to_confirm','refunds_due'];
const shopInboxCount=()=>shopMoneyWaits.reduce((sum,key)=>sum+(shopCount('finance',key)||0),0)+(shopCount('orders','support_open')||0)+(shopAlerts?.length||0);
async function loadShopAlerts(){
  const at=epoch;
  try{const data=await shopBridgeApi('/reports/alerts?state=OPEN');if(at!==epoch||!inShopContext())return;
    shopAlerts=Array.isArray(data.alerts)?data.alerts:[];
    const bell=document.querySelector('.topbar [data-action=feedback]');if(bell){bell.querySelector('.top-icon-badge')?.remove();bell.insertAdjacentHTML('beforeend',bellBadge());}
  }catch(_){/* the bell keeps its last count; opening it reads again and reports a failure */}
}
async function shopInbox(){
  closeDrawer();const current=drawerId,at=epoch;drawer('shopInboxTitle',statePanel('loading'));
  const open=()=>current===drawerId&&at===epoch&&inShopContext();
  try{
    const [,messages]=await Promise.all([loadShopAlerts(),shopBridgeApi('/support?view=open'),loadShopUi()]);
    if(!open()||!$('drawerContent'))return;
    const alerts=(shopAlerts||[]).map(item=>managementRow(item.title,`data-shop="alert" data-arg="${esc(item.id)}"`,'bell',null,date(item.createdAt))).join('');
    const money=shopMoneyWaits.map(key=>{const count=shopCount('finance',key),one=shopOneDebt(key,count);
      return one?shopMoneyRow(one):count>0?managementRow(t('shopCount_'+key),'data-route="shopFinance"','wallet',String(count)):'';}).join('');
    const cases=(messages.cases||[]).map(item=>managementRow(item.message,`data-shop="letter" data-arg="${esc(item.id)}"`,'mega',null,[item.order_ref,date(item.created_at)].filter(Boolean).join(' · '))).join('');
    const group=(title,rows)=>`<section class="management-section"><h2>${esc(t(title))}</h2>${rows?`<div class="management-list">${rows}</div>`:`<p class="source-note">${esc(t('empty'))}</p>`}</section>`;
    $('drawerContent').innerHTML=`<div class="shop-page">${money?group('shopFinance',money):''}${group('shopAdmin_support',cases)}${group('shopAlertsTitle',alerts)}</div>`;
  }catch(error){if(open()&&$('drawerContent'))$('drawerContent').innerHTML=`<p class="alert" role="alert">${esc(t('shopSectionError'))}</p>`;}
}
// Settings: the two switches that stop the Shop, and where the rest lives.
function shopSettingsView(){
  const pauses=Array.isArray(shopBridgeState.pauses)?shopBridgeState.pauses:[];
  const rows=['new_orders','automation'].map(scope=>{const item=pauses.find(pause=>pause.scope===scope);
    return `<div class="management-row shop-pause-row"><strong>${esc(t('shopPause_'+scope))}<small>${esc(t(!item?'shopUnknown':item.active?'shopPaused':'shopWorking'))}</small></strong>${item
      ?`<button type="button" class="btn ${item.active?'primary':''}" data-shop-pause="${scope}">${esc(t(item.active?'shopResume':'shopStop'))}</button>`:''}</div>`;}).join('');
  return `<div class="management-page shop-page">${shopPauseStrip()}<section class="management-section"><h2>${esc(t('shopPauseTitle'))}</h2><div class="management-list">${rows}</div></section><section class="management-section"><h2>${esc(t('shopOtherSettings'))}</h2><div class="management-list">${managementRow(t('shopTerms'),'data-shop="terms" data-arg="settings"','shield')}${managementRow(shopAdminName('receiving'),'data-shop="accounts"','shield')}${managementRow(shopAdminName('finance-settings'),'data-shop="limits"','sliders')}${managementRow(t('shopAllSections'),'data-action="shopAllSections"','folder')}</div><p class="source-note">${esc(t('shopAdminNote'))}</p><div class="management-list">${shopAdminLink('settings')}</div></section></div>`;
}
let shopPauseChange=null;
function shopPauseEditor(scope){
  const item=(shopBridgeState.pauses||[]).find(pause=>pause.scope===scope);if(!item)return;
  shopPauseChange={scope,active:!item.active,revision:item.revision,key:crypto.randomUUID().replaceAll('-','')};
  drawer('shopPause_'+scope,`<p>${esc(t((item.active?'shopResumeText_':'shopStopText_')+scope))}</p>`,btn(item.active?'shopResume':'shopStop','shopPauseConfirm',item.active?'primary':'danger'),'sheet-drawer');
}
// The Shop checks the same hash of the action, its target and exact content.
async function shopPayloadHash(action,target,body){
  const ordered=value=>Array.isArray(value)?value.map(ordered):value&&typeof value==='object'?Object.fromEntries(Object.keys(value).sort().map(key=>[key,ordered(value[key])])):value;
  const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify([action,target,ordered(body)])));
  return Array.from(new Uint8Array(digest),byte=>byte.toString(16).padStart(2,'0')).join('');
}
async function confirmShopPause(){
  const change=shopPauseChange;if(!change||!inShopContext())return;
  const current=drawerId,at=epoch,body={active:change.active,expected_revision:change.revision},headers={'Idempotency-Key':change.key};
  const open=()=>current===drawerId&&at===epoch;
  let sent=false;
  try{
    // Stopping is immediate. Starting again reopens new commitments: Face ID.
    if(!change.active)headers['X-Step-Up-Receipt']=(await shopBridgeStepUp('shop.set_pause',await shopPayloadHash('shop.set_pause',change.scope,body))).receipt_id;
    if(!open())return;
    sent=true;await shopBridgeApi('/pauses/'+change.scope,{method:'POST',body,headers});
    if(!open())return;
    shopPauseChange=null;shopBridgeState.overview=null;showSavedAndDismiss();await loadShopData();
  }catch(error){
    if(!open()||error.message==='stale')return;
    if(!sent){showNotice(errorKey(error));return;}
    shopPauseChange=null;shopBridgeState.overview=null;
    drawer('shopPause_'+change.scope,statePanel(error.status===409?'changed':error.status>=400?'error':'shopUncertain'));await loadShopData();
  }
}
// Money: what waits for the owner opens at once, the rest is one row each.
const shopMoneyDoors={payment_receipt_review:item=>['payment','queue:'+item.order_ref],refund_review:item=>['returnCase','money:'+item.case_ref],buyer_payback:item=>['payback',item.target_ref]};
const shopMoneyRow=item=>{const [verb,arg]=shopMoneyDoors[item.kind]?.(item)??[],name=adminCopy['shopKind_'+item.kind]||t('shopKindJob');
  return managementRow(name,verb?`data-shop="${verb}" data-arg="${esc(arg)}"`:'data-shop="tasks"',verb==='payment'?'wallet':'shield',null,[item.order_ref,adminCopy['shopReason_'+item.reason],date(item.created_at)].filter(Boolean).join(' · '));};
// One payment or refund that waits opens from the home screen itself.
const shopOneDebt=(key,count)=>count===1&&shopUi?shopQueueItems('finance').find(item=>key==='payments_to_confirm'?item.kind==='payment_receipt_review':key==='refunds_due'&&['refund_review','buyer_payback'].includes(item.kind)):null;
function shopFinanceView(){
  const waits=shopQueueItems('finance').map(shopMoneyRow).join('');
  const row=(label,verb,glyph,count=null)=>managementRow(label,`data-shop="${verb}"`,glyph,count?String(count):null);
  const money=[row(shopAdminName('payments'),'payments','wallet',shopCount('finance','payments_to_confirm')),row(shopAdminName('refunds'),'moneyBack','shield',shopCount('finance','refunds_due')),row(shopAdminName('finance'),'ledger','chart')];
  const rules=[managementRow(t('shopRate'),'data-shop="rate" data-arg="finance"','wallet'),row(shopAdminName('receiving'),'accounts','shield'),row(shopAdminName('finance-settings'),'limits','sliders'),row(t('shopWorkTime'),'workTime','clock')];
  return `<div class="management-page shop-page">${shopPauseStrip()}${waits?`<section class="management-section shop-duties"><h2>${esc(t('shopQueue'))}</h2><div class="management-list">${waits}</div></section>`:''}<section class="management-section"><div class="management-list">${money.join('')}</div></section><section class="management-section"><div class="management-list">${rules.join('')}</div></section></div>`;
}
function shopView(){
  if(!inShopContext())return statePanel('error','',true);
  if(shopBridgeState.error)return `<div class="management-page"><section class="management-section"><p class="alert" role="alert">${esc(t('shopBridgeError'))}</p>${btn('shopRefresh','shopRefresh','primary')}</section></div>`;
  if(state.route==='shopHome')return shopHomeView();
  if(state.route==='shopSettings')return shopSettingsView();
  if(state.route==='shopProducts'||state.route==='shopBatches'){const kind=state.route==='shopProducts'?'products':'orders';
    return `<div class="management-page shop-page">${shopPauseStrip()}${shopQueueItems(kind).length?`<section class="management-section"><h2>${esc(t('shopQueue'))}</h2>${shopQueueRows(kind)}</section>`:''}${shopListPanel(kind)}</div>`;}
  if(state.route==='shopFinance')return shopFinanceView();
  const sectionId=shopRouteSection[state.route];
  const section=(shopBridgeState.overview?.sections||[]).find(item=>item.section===sectionId)||null;
  const counts=section?shopCountRows(section):'';
  const availability=!section?`<p class="source-note">${esc(t('shopUnknown'))}</p>`:section.available?'':`<p class="source-note">${esc(t('shopSectionPending'))}</p>`;
  // S11.05a: Demand & Recommendations links to the parent-owned learner policy.
  const demand=state.route==='shopDemand'?`<section class="management-section"><h2>${esc(t('shopDemandFunnel'))}</h2>${shopDemandPanel()}</section><section class="management-section"><h2>${esc(t('shopRecommendations'))}</h2>${managementRow(t('shopRecommendationPolicy'),'data-action="openShopPolicy"','sliders')}</section>`:'';
  return `<div class="management-page shop-page">${shopPauseStrip()}${availability}${counts?`<div class="grid metrics shop-metrics">${counts}</div>`:''}<section class="management-section"><h2>${esc(t('shopQueue'))}</h2>${shopQueueRows(sectionId)}</section>${demand}</div>`;
}
// The section's own tabs, filters and search stay in place while it is read.
function loadingView(){
  if(state.route==='stats')return statsCategoryNav()+skeleton('cards');
  if(state.route==='users')return usersView();
  if(state.route==='payments')return financeView();
  if(state.route==='course')return managementView();
  return skeleton(state.route==='home'?'home':isShopRoute(state.route)?'shop':'cards');
}
function content() { if(state.error) return statePanel(state.error,'',true);if(state.phase==='loading') return loadingView();if(isShopRoute(state.route))return shopView();return ['course','system','marketing'].includes(state.route)?managementView():['home','stats'].includes(state.route)?statsView():state.route==='users'?usersView():financeView(); }
function sectionRequest(){
  if(['home','stats'].includes(state.route))return ['analytics',{section:state.route==='home'?'home':state.statsTab,period:state.period,platform:state.platform}];
  if(state.route==='users')return ['users/search',{query:state.query,segment:state.segment,...(state.platforms.length?{platforms:state.platforms}:{}),...(state.platforms.length&&state.platformCriterion!=='presence'?{platform_criterion:state.platformCriterion}:{}),before_id:state.cursor,limit:30}];
  return ['payments/list',{status:state.status,before_id:state.cursor,limit:30}];
}
function showSection(data){
  if(['home','stats'].includes(state.route))state.stats=data;else{state.rows=data.items;state.next=data.next_before_id;}
  state.phase='ready';state.error=null;
}
// An answer that arrives behind a visible screen must not close the menu the
// owner has open or drop the text being typed.
const menuOpen=()=>!!document.querySelector('#root .action-menu:not([hidden])');
function renderKeepingInput(){
  const active=document.activeElement,typing=active?.id&&$('root').contains(active)&&active.matches('input')?{id:active.id,value:active.value,at:active.selectionStart}:null;
  render();
  const field=typing&&$(typing.id);
  if(field){field.value=typing.value;field.focus({preventScroll:true});try{field.setSelectionRange(typing.at,typing.at);}catch(_){/* not a text field */}}
}
async function load() {
  cancelAdvancedAnalytics();cancelStatisticsDownload();feedbackLoadId++;feedbackStats.loading=false;feedbackStats.data=null;
  if(!state.actor) return;
  if(isShopRoute(state.route)){await loadShopData();return;}
  if(state.route==='course'){await loadCourseData();return;}
  const current=++view, authEpoch=epoch;state.error=null;
  resetTrialRisk();
  if(state.route==='marketing'&&state.marketingTab==='placements'){adPlacementsData=null;void loadAdPlacements();}
  if(['system','marketing'].includes(state.route)||(state.route==='payments'&&state.financeTab!=='payments')){state.phase='ready';render();return;}
  const [path,body]=sectionRequest(),key=path+JSON.stringify(body),known=cachedSection(key);
  if(known)showSection(known);else state.phase='loading';
  render();
  const stale=()=>current!==view||authEpoch!==epoch||!state.actor;
  try {
    const data=await api(path,body);
    if(stale())return;
    rememberSection(key,data);
    if(!known||!sameAnswer(known,data)){
      while(known&&menuOpen()){await new Promise(resolve=>setTimeout(resolve,200));if(stale())return;}
      showSection(data);renderKeepingInput();
    }
    if(state.route==='stats'&&state.statsTab==='report'&&!feedbackStats.data&&!feedbackStats.loading)loadFeedbackStats();
  } catch(error) {if(stale())return;sectionCache.delete(key);state.phase='ready';state.error='error';render();}
}
async function boot() {
  if(!navigator.onLine){clearPrivate('offline');return;}
  clearPrivate('loading');const current=epoch;
  try {state.actor=await api('me',null,{method:'GET',publicAuth:true});if(current!==epoch)return;state.phase='ready';settleBusiness();
    // Warm dashboard metrics and inbox independently after the biometric gate:
    // a slow unread query must never block the main dashboard from loading.
    // Never block the dashboard or raise a permission prompt during sign-in.
    void restorePushAfterLogin().catch(()=>{});
    await Promise.all([load(),refreshInboxUnread()]);
    if(current===epoch&&state.actor)startInboxRefresh();
    const inboxLink=location.search; // Consume notification links only after a verified session.
    if(current===epoch&&state.actor&&location.pathname==='/admin/'&&['?inbox=1','?inbox=diagnostic'].includes(inboxLink)){
      history.replaceState(null,'','/admin/');
      await inbox(null,null,inboxLink==='?inbox=diagnostic'?'diagnostic':'all');
    }}
  catch(error) {
    if(current!==epoch)return;
    if(error.status!==401){state.phase='error';render();return;}
    state.telegramRecoveryUnavailable=error.telegramRecoveryUnavailable===true;
    // Ordinary sign-in only needs a Passkey. Read private pairing status
    // first only after a browser already holds the two handoff cookies.
    // A recovered grant can outlive the original request cookie. Do not
    // reissue it. The existing registration endpoints still check both
    // cookies, the single-use grant and current authority on every attempt.
    if(error.registrationHandoff){
      state.enrollment=true;state.phase='enroll';render();
    }else if(error.approvalHandoff){
      try {await checkApproval();}
      catch(_) {if(current===epoch)showRecoveryIssue('error');return;}
    }
    if(current!==epoch)return;
    if(state.phase==='loading'){state.phase='signin';render();}
    if(state.phase==='signin')await tryAutomaticPasskeyLogin();
  }
}
async function lockAndRequirePasskey() {
  // Every fresh load and foreground resume must pass a NEW WebAuthn assertion.
  // Revocation happens server-side, including for a still-valid cookie; never
  // rely on a client-only lock in front of a usable admin session.
  if(freshLoginInProgress)return;
  freshLoginInProgress=true;
  resumeAuthenticationRequired=false;
  automaticLoginAttempted=false;
  clearPrivate('loading');
  try {
    if(!navigator.onLine){clearPrivate('offline');return;}
    await api('auth/logout',{}, {publicAuth:true});
    if(!document.hidden)await boot();
  }catch(error){
    if(error.message!=='stale')clearPrivate(navigator.onLine?'error':'offline');
  }finally{
    freshLoginInProgress=false;
    if(resumeAuthenticationRequired&&!document.hidden&&!nativePasskeyPending()){
      lockAndRequirePasskey();
    }
  }
}
async function tryAutomaticPasskeyLogin() {
  // Try the modal ceremony once per foreground visit. Safari/WebKit can reject
  // an invocation without user activation; the existing manual button remains
  // the fallback. Never treat a rejected or cancelled ceremony as a login.
  if(automaticLoginAttempted||automaticLoginInProgress||document.hidden||
     !navigator.onLine||!supportsPasskey())return;
  automaticLoginAttempted=true;
  automaticLoginInProgress=true;
  state.phase='loading';state.error=null;render();
  try {await login();}
  catch(error){
    if(error.message==='stale')return;
    state.phase='signin';state.error=null;render();
  }finally{automaticLoginInProgress=false;}
}
function decode(value) { const normalized=value.replace(/-/g,'+').replace(/_/g,'/');return Uint8Array.from(atob(normalized+'='.repeat((4-normalized.length%4)%4)),ch=>ch.charCodeAt(0)); }
function encode(buffer) { if(buffer==null)return null;let s='';for(const b of new Uint8Array(buffer))s+=String.fromCharCode(b);return btoa(s).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,''); }
function publicKey(options,registration=false) {
  const copy=structuredClone(options);copy.challenge=decode(copy.challenge);
  for(const field of ['allowCredentials','excludeCredentials']) if(copy[field]) copy[field]=copy[field].map(row=>({...row,id:decode(row.id)}));
  if(registration) copy.user.id=decode(copy.user.id);return copy;
}
function serialize(credential) {
  if(!credential) throw new Error('missing_credential');const response={clientDataJSON:encode(credential.response.clientDataJSON)};
  for(const name of ['authenticatorData','signature','userHandle','attestationObject']) if(name in credential.response)response[name]=encode(credential.response[name]);
  if(credential.response.getTransports)response.transports=credential.response.getTransports();
  return {id:credential.id,rawId:encode(credential.rawId),type:credential.type,response,clientExtensionResults:credential.getClientExtensionResults()};
}
function supportsPasskey() { return !!(window.PublicKeyCredential&&navigator.credentials&&window.isSecureContext); }
function nativePasskeyPending() {
  return nativePasskey?.epoch===epoch&&!nativePasskey.control.signal.aborted;
}
function maskNativePasskeyView(hidden) {
  for(const id of ['root','dialogs','notice']) $(id).hidden=hidden;
}
function requireForegroundAuthentication() {
  resumeAuthenticationRequired=true;
  loginAbort?.abort();
  clearPrivate('loading');
}
async function requestNativePasskey(options,control) {
  const key=publicKey(options);
  if(document.hidden){requireForegroundAuthentication();throw new ApiError('stale',0);}
  const prompt={epoch,control};
  nativePasskey=prompt;
  try{return await navigator.credentials.get({publicKey:key,signal:control.signal});}
  finally{
    if(nativePasskey===prompt){
      nativePasskey=null;
      // No server verification or command may begin from a hidden view.
      // On a normal visible return, the same editor handles success/cancel.
      if(document.hidden&&prompt.epoch===epoch)requireForegroundAuthentication();
      else if(!document.hidden)maskNativePasskeyView(false);
    }
  }
}
async function login() {
  if(!supportsPasskey()){state.error='passkeyUnsupported';render();return;}
  const loginEpoch=epoch,control=new AbortController();
  loginAbort=control;
  const transport={publicAuth:true,requestSignal:control.signal};
  try {
    const options=await api('auth/passkey/login/options',{},transport);
    const credential=await requestNativePasskey(options.publicKey,control);
    if(loginEpoch!==epoch)throw new ApiError('stale',0);
    await api('auth/passkey/login/verify',{credential:serialize(credential)},transport);
    await boot();
  }finally{if(loginAbort===control)loginAbort=null;}
}
function knownRecoveryFailure(error){
  return [400,401,404,409].includes(error?.status)&&
    ['admin_pwa_approval_invalid','admin_pwa_enrollment_invalid'].includes(error.message);
}
function showRecoveryIssue(reason){
  stopApprovalWatch();
  state.approval=null;state.enrollment=false;state.enrollmentOptions=null;
  state.error=null;state.recoveryIssue=reason;state.phase='recoveryIssue';render();
}
async function checkApproval() {
  if(approvalChecking)return;
  approvalChecking=true;stopApprovalWatch();
  try {
    const data=await api('auth/telegram/status',null,{method:'GET',publicAuth:true});
    if(data.status==='denied'){showRecoveryIssue('ownerRecoveryDenied');return;}
    if(!['pending','approved'].includes(data.status))throw new ApiError('error',0);
    state.approval=data;state.phase=data.status==='approved'?'enroll':'approval';render();
  } catch(error){
    if(knownRecoveryFailure(error)){showRecoveryIssue('ownerRecoveryInvalid');return;}
    throw error;
  } finally {approvalChecking=false;watchApproval();}
}
async function enroll() {
  if(!supportsPasskey()){state.error='passkeyUnsupported';render();return;}
  let options;
  try {
    if(!state.enrollment){
      await api('auth/telegram/complete',{request_id:state.approval.request_id},{publicAuth:true});
      state.enrollment=true;
    }
    options=state.enrollmentOptions || await api('auth/passkey/register/options',{}, {publicAuth:true});
  }catch(error){
    if(knownRecoveryFailure(error)){showRecoveryIssue('ownerRecoveryInvalid');return;}
    throw error;
  }
  state.enrollmentOptions=options;
  const credential=await navigator.credentials.create({publicKey:publicKey(options.publicKey,true)});
  // Never reuse these options after a registration submission. A failed or
  // lost response does not prove the grant expired or the key was not saved.
  state.enrollmentOptions=null;
  try {
    await api('auth/passkey/register/verify',{credential:serialize(credential)},{publicAuth:true});
  }catch(error){
    if(error.message==='stale')throw error;
    state.approval=null;state.enrollment=false;state.error=null;
    state.recoveryIssue=knownRecoveryFailure(error)?'ownerEnrollmentNotConfirmed':'ownerEnrollmentUnknown';
    state.phase='enrollmentUnconfirmed';render();return;
  }
  state.enrollment=false;state.phase='signin';state.error=null;render();
}
function closeDrawer() {drawerOutgoing=capturePanel();queueMicrotask(()=>{if(!$('overlay')){drawerOutgoing=null;drawerScreens=[];}});inboxRequestNonce++;inboxLoadingMore=false;campaignMediaUpload?.control.abort();campaignMediaUpload=null;clearTimeout(savedCloseTimer);savedCloseTimer=null;editorBaseline=null;clearNotice();managementPreparing=false;preparingEditor=null;drawerBack=null;closeActionMenus();closeInboxAttachment();releaseManagementMediaPreview();managementDraft=null;managementReview=null;feedbackUserId=null;revokeTarget=null;drawerId++;signing?.abort();signing=null;confirmation=null;paymentPreview=null;reviewChoice=null;receiptLoaded=false;reviewId=null;$('dialogs').innerHTML='';$('root').inert=false;if(returnFocus?.isConnected)returnFocus.focus();returnFocus=null;}
function drawer(title,body,foot='',className='') {
  clearTimeout(savedCloseTimer);savedCloseTimer=null;editorBaseline=null;
  if(!$('overlay'))returnFocus=document.activeElement;
  const outgoing=$('overlay')?capturePanel():drawerOutgoing;drawerOutgoing=null;
  $('dialogs').innerHTML=`<div class="canvas-overlay show" id="overlay"><section class="drawer ${className}" role="dialog" aria-modal="true" aria-labelledby="drawerTitle"><div class="drawer-top"><h2 id="drawerTitle">${esc(typeof title==='object'?title.text:t(title))}</h2><button class="drawer-close" data-action="close" aria-label="${esc(t('close'))}">×</button></div><div class="drawer-content" id="drawerContent">${body}</div><div class="drawer-foot" id="drawerFoot">${foot||btn('close','close')}</div></section></div>`;
  trackDrawerLayer(outgoing);
  $('root').inert=true;document.querySelector('.drawer-close')?.focus();
  // Editors have a single top-right dismissal control; a second bottom
  // Close/Cancel button adds no action and crowds the iPhone safe area.
  const footer=$('drawerFoot');
  if(footer.querySelector('button:not([data-action="close"])'))
    footer.querySelectorAll('[data-action="close"]').forEach(button=>button.remove());
  else footer.hidden=true;
  updateManagementAction();
  // Capture hydrated values after editors synchronously populate dependent
  // inputs (price amount, media type, notification language).
  const panel=$('overlay');
  for(const button of panel.querySelectorAll('[data-action="managementPrepare"],[data-action="coursePrepare"],[data-action="hsk30Prepare"],[data-action="lavaPrepare"]'))button.disabled=true;
  queueMicrotask(()=>{
    if(panel!==$('overlay'))return;
    editorBaseline={panel,value:editorValue()};
    updateEditorSaveEnabled();
  });
}
function lockEditor(){
  const panel=document.querySelector('.drawer'),fields=[...document.querySelectorAll('#drawerContent input,#drawerContent select,#drawerContent textarea,#drawerContent button,#drawerFoot button')].map(input=>[input,input.disabled]);
  if(panel)panel.setAttribute('aria-busy','true');
  fields.forEach(([input])=>input.disabled=true);
  return ()=>{fields.forEach(([input,disabled])=>{if(input.isConnected)input.disabled=disabled;});if(panel?.isConnected)panel.removeAttribute('aria-busy');};
}
async function singleEditorAction(task){
  if(managementPreparing||signing||!state.actor)return;
  if(!supportsPasskey()){showNotice('passkeyUnsupported');return;}
  const restore=lockEditor(),token={};preparingEditor=token;managementPreparing=true;
  try{await task();}finally{restore();if(preparingEditor===token){managementPreparing=false;preparingEditor=null;updateCampaignMediaButton();}}
}
function updateManagementAction(){
  const button=document.querySelector('[data-action="managementPrepare"]'),d=managementDraft;
  if(!button||!d)return;
  let label='saveChanges',danger=false;
  if(d.type==='campaign'){label=d.kind==='release_create'?'createAndSend':(['ad_send','discount_send'].includes(d.kind)||d.kind==='discount_state'&&$('discountOperation')?.value==='send')?'sendMessage':d.kind==='discount_create'?'createItem':'saveChanges';}
  else if(d.type==='user'){label=userOperationLabels[d.userOperation];danger=d.userOperation==='delete';}
  else if(d.type==='message')label=!d.userId&&$('messageKind')?.value==='test'?'sendTestMessage':'sendMessage';
  else if(d.type==='message_control')label=d.controlOperation==='resume'?'messageResume':'messageStop';
  else if(d.type==='payout')label=payoutOperationLabels[$('payoutOperation')?.value]||'saveChanges';
  else if(d.type==='partner')label={approve:'acceptPartner',reject:'rejectPartner',block:'partnerBlock',unblock:'partnerUnblock'}[$('partnerOperation')?.value]||'partnerSaveDecision';
  else if(d.type==='delivery')label='recordResult';
  else if(d.type==='portfolio')label='saveChanges';
  else if(d.type==='portfolio_time')label='addOwnerTime';
  else if(d.type==='portfolio_adjustment'&&$('ledgerOperation')?.value==='reverse'){label='ledgerReverse';danger=true;}
  else if(d.type==='trial_revoke'){label='trialRiskClose';danger=true;}
  else if(d.type==='payment_qr')label='replaceMedia';
  else if(d.type==='channel'){label=d.kind==='add'?'addItem':$('channelOperation')?.value==='delete'?'deleteItem':'saveChanges';danger=label==='deleteItem';}
  else if(d.type==='marketing'){label=d.kind==='campaign_draft'?'createDraft':d.kind==='course_ad_create'?'createItem':d.kind==='course_ad'?({delete:'deleteItem',replace_image:'replaceMedia',replace_video:'replaceMedia'}[$('adOperation')?.value]||'saveChanges'):'saveChanges';danger=label==='deleteItem';}
  button.textContent=t(label);button.classList.toggle('danger',danger);button.classList.toggle('primary',!danger);
  updateEditorSaveEnabled();
}
// All editors share one dirty-state rule; selector-only navigation (pricing
// method/plan, notice language) is not a persisted change.
function editorValue(){
  if($('lavaMode'))return JSON.stringify(lavaSettingsRequest());
  const d=managementDraft;
  if(d?.type==='partner_settings')return JSON.stringify(partnerRatesInput());
  if(d?.type==='fx')return JSON.stringify(fxDraft());
  if(d?.type==='portfolio_adjustment')return JSON.stringify(ledgerAdjustment());
  if(d?.type==='campaign'&&d.kind==='discount_state'){
    return JSON.stringify({active:$('campaignActive')?.value===String(d.current?.is_active)?'unchanged':$('campaignActive')?.value});
  }
  if(d?.type==='price'){
    const row=d.prices?.find(r=>r.method===$('priceMethod')?.value&&r.plan===$('pricePlan')?.value);
    return JSON.stringify({amount:row?String(Number($('priceAmount')?.value))===String(Number(row.amount))?'unchanged':$('priceAmount')?.value:'unchanged'});
  }
  if(d?.type==='notice'){
    return JSON.stringify({enabled:$('noticeEnabled')?.value===String(d.template.enabled)?'unchanged':$('noticeEnabled')?.value,
      texts:['uz','ru','tj'].map(lang=>(lang===d.textLanguage?$('noticeText')?.value:d.texts[lang])===(d.template.custom_texts[lang]||'')?'unchanged':(lang===d.textLanguage?$('noticeText')?.value:d.texts[lang]))});
  }
  const ignore=new Set(['messageLanguage']);
  const root=$('drawerContent');
  return JSON.stringify([...root?.querySelectorAll('input,select,textarea')||[]]
    .filter(el=>!el.disabled&&!ignore.has(el.id)&&el.type!=='hidden')
    .map(el=>[el.id||el.name||el.dataset.hsk30Level||el.dataset.courseAdPlacement||el.dataset.messageLanguage||el.type,
      el.type==='checkbox'||el.type==='radio'?el.checked:el.type==='file'?
        [...el.files].map(file=>[file.name,file.size,file.lastModified,file.type]):el.value]));
}
function editorActionOnly(){
  const d=managementDraft;
  // Sending an existing campaign is an explicit signed command, not a
  // draft edit; it must remain clickable even when all fields are read-only.
  return !!d&&(d.type==='message_control'||d.type==='partner'||d.type==='delivery'||
    d.type==='payout'||d.type==='campaign'&&(d.kind==='ad_send'||d.kind==='discount_state'&&$('discountOperation')?.value==='send')||
    d.type==='user'&&d.userOperation!=='delete');
}
function updateEditorSaveEnabled(){
  const b=document.querySelector('#drawerFoot [data-action="managementPrepare"],#drawerFoot [data-action="coursePrepare"],#drawerFoot [data-action="hsk30Prepare"],#drawerFoot [data-action="lavaPrepare"]');
  if(!b||!editorBaseline||editorBaseline.panel!==$('overlay'))return;
  const dirty=editorActionOnly()||editorValue()!==editorBaseline.value;
  const note=$('editorDirtyNote');if(note){note.textContent=t(dirty?'editorDirty':'editorClean');note.classList.toggle('is-dirty',dirty);}
  const requiresProof=managementDraft?.type==='payout'&&$('payoutOperation')?.value==='complete'&&!managementDraft.proofLoaded;
  const mediaPending=['campaign_draft','release_create'].includes(managementDraft?.kind)&&Boolean(managementDraft.assetUploading||managementDraft.campaignMediaFile&&!managementDraft.assetId);
  const priceQrPending=managementDraft?.type==='price'&&['alipay','wechat'].includes($('priceMethod')?.value)&&
    editorValue()!=='{"amount":"unchanged"}'&&!priceQrIsReady();
  const placementInvalid=managementDraft?.kind==='ad_placements'&&!adPlacementRule(managementDraft);
  if($('adPlacementScopeValidation'))$('adPlacementScopeValidation').hidden=!placementInvalid||adPlacementScope().length>0;
  const ratesInvalid=managementDraft?.type==='partner_settings'&&!partnerRatesInput(true);
  const fxInvalid=managementDraft?.type==='fx'&&!fxDraft(true);
  const ledgerInvalid=managementDraft?.type==='portfolio_adjustment'&&!ledgerAdjustment(true);
  b.disabled=!dirty||requiresProof||mediaPending||priceQrPending||managementDraft?.priceQrBusy||managementPreparing||!!signing||placementInvalid||(managementDraft?.type==='trial_revoke'&&!trialRiskReasonValue())||(managementDraft?.type==='partner'&&!$('partnerOperation')?.value)||ratesInvalid||fxInvalid||ledgerInvalid;
}
function showSavedAndDismiss(key='changesSaved',dismiss=closeDrawer){
  const check='<svg viewBox="0 0 100 100" fill="none" aria-hidden="true"><circle class="saved-ring" cx="50" cy="50" r="42"/><path class="saved-tick" d="M29 51 44 66 72 35"/></svg>';
  drawer(key,`<div class="saved-animation" role="status" aria-live="polite">${check}<strong>${esc(t(key))}</strong></div>`,'','save-success-drawer');
  // The placement cards behind the editor show the saved state, not the old one.
  if(state.route==='marketing'&&state.marketingTab==='placements')void loadAdPlacements();
  const panel=$('overlay');
  $('drawerFoot').hidden=true;
  // Cancel if the user opens another screen before the timeout; never dismiss
  // an unrelated overlay on an old async completion.
  savedCloseTimer=setTimeout(()=>{if(panel===$('overlay'))void dismiss();},2500);
}
function managementCurrentUnchanged(d,result,payload){
  if(d.type==='portfolio_adjustment'){
    const operation=result.operation,command=operation?.payload;
    if(result.execute_payload||operation?.target!=='manual-correction-'+d.ledgerId||
        command?.expected_hash!==d.revisionHash||command.kind!==payload.kind||command.transaction_id!==d.ledgerId)return false;
    return payload.replacement===null?command.replacement===null:!!command.replacement&&
      Object.entries(payload.replacement).every(([key,value])=>value===command.replacement[key]);
  }
  if(d.type==='fx'){
    const operation=result.operation,command=operation?.payload,target=payload.kind==='fx_auto'?'fx-auto':'fx-rate-'+payload.code;
    return !result.execute_payload&&operation?.target===target&&command?.expected_hash===d.revisionHash&&
      Object.entries(payload).every(([key,value])=>command[key]===value);
  }
  if(d.type==='partner_settings'){
    const operation=result.operation,command=operation?.payload;
    return !result.execute_payload&&operation?.target==='settings'&&command?.kind==='settings'&&
      command.expected_hash===d.revisionHash&&samePartnerRates(result.current,d.original)&&
      samePartnerRates(command.settings,payload.settings);
  }
  if(d.type==='trial_revoke'){
    const operation=result.operation,command=operation?.payload;
    return !result.execute_payload&&operation?.target==='trial-user-'+d.userId&&
      command?.kind==='trial_revoke'&&command.user_id===d.userId&&command.reason===payload.reason&&
      result.current?.user_id===d.userId&&result.current.trial_active===true;
  }
  if(d.type==='setting'&&d.kind==='help_contact'){
    const op=result.operation,current=result.current,change=op?.payload?.change;
    return !result.execute_payload&&op?.target==='help-contact'&&/^[0-9a-f]{64}$/.test(op.payload?.expected_hash||'')&&
      current?.kind==='help_contact'&&typeof current.value==='string'&&current.value===d.data.settings.help_contact.value&&
      change?.kind==='help_contact'&&change.value===payload.change.value.trim();
  }
  let before=d.current;
  if(['payout','payout_completion'].includes(d.type))return result.operation.payload.expected_hash===d.payoutRevision;
  if(d.type==='price')before=d.prices.find(row=>row.method===payload.method&&row.plan===payload.plan);
  if(d.type==='marketing')before=d.kind==='course_ad'?d.ad:d.data?.[d.kind];
  if(d.type==='notice')before=d.template;
  if(d.type==='channel')before=d.kind==='mode'?{enabled:d.data.enabled}:d.current;
  if(d.type==='setting'){
    const s=d.data.settings;
    before=d.kind==='payment_details'?{kind:d.kind,bank:d.bank,value:s.payment_details[d.bank]}:
      {kind:d.kind,...s[d.kind]};
    if(d.kind==='learning_loop')delete before.effective_mode;
  }
  if(!before)return true;
  if(before.revision_hash)return before.revision_hash===result.operation.payload.expected_hash;
  return Object.entries(before).filter(([key])=>Object.hasOwn(result.current||{},key)).every(([key,value])=>JSON.stringify(value)===JSON.stringify(result.current[key]));
}
function profileFields(fields) {
  return `<dl class="review-summary">${fields.map(([key,value])=>`<dt>${esc(t(key))}</dt><dd>${esc(value??'—')}</dd>`).join('')}</dl>`;
}
function profilePayments(data,userId) {
  return `${data.items.map(row=>`<article class="feedback-item"><strong>#${row.payment_id} · ${esc(row.amount)} ${esc(row.currency)}</strong><p>${esc(displayPlan(row.plan_type))} · ${esc(t(row.status))} · ${esc(row.payment_method||'—')}</p><small>${esc(row.source)} · ${esc(date(row.reviewed_at||row.submitted_at))}</small></article>`).join('')||`<p class="source-note">${esc(t('empty'))}</p>`}${data.next_before_id?`<button class="btn" data-profile-payments="${userId}" data-before="${data.next_before_id}">${esc(t('next'))}</button>`:''}`;
}
const profileLifecycleLabels={
  new:'profileLifecycleNew',current:'profileLifecycleCurrent',reactivated:'profileLifecycleReactivated',
  at_risk:'profileLifecycleAtRisk',dormant:'profileLifecycleDormant',
};
const knownProfilePlatforms={pwa:'PWA',android:'Android',macos:'macOS',windows:'Windows',telegram_miniapp:'Telegram Mini App'};
// Penpot «Аккаунт профили»: who, what they study, where they use it; the long
// record and the account actions open below as two rows.
function profileHeader(u,canOpenMessage,data) {
  const stateKey=u.lifecycle_state;
  const lifecycle=Object.hasOwn(profileLifecycleLabels,stateKey)?profileLifecycleLabels[stateKey]:'analyticsUnknown';
  const known=(u.known_platforms??[]).filter(key=>Object.hasOwn(knownProfilePlatforms,key)).map(key=>knownProfilePlatforms[key]);
  const platforms=known.join(' · ')||t('analyticsUnknown');
  const streak=Number.isInteger(u.course_streak)?number(u.course_streak)+' '+t('relativeDay'):'—';
  const field=(label,value,attribute='')=>`<span class="u-mini-field"><small>${esc(t(label))}</small><b ${attribute}>${esc(value)}</b></span>`;
  const linked=(data?.devices||[]).filter(row=>row.linked>0).map(row=>(knownProfilePlatforms[row.platform]||row.platform)+' · '+number(row.linked)+' '+t('profileCount')).join(', ');
  const plan=[userSelectedDuration(u.selected_plan_type),userPaymentMethod(u.selected_payment_method)].filter(value=>value!=='—').join(' · ')||'—';
  return `<section class="panel profile-card profile-overview"><div class="profile-card-top"><span class="mini-avatar" aria-hidden="true">${esc((u.name||'H').trim().charAt(0).toUpperCase())}</span><div class="profile-overview-identity"><h3>${esc(u.name||'—')}</h3><p>${esc(t('account'))} #${esc(u.user_id)}${u.username?' · @'+esc(String(u.username).replace(/^@/,'')):''}</p></div>${userAccessBadge(u)}</div>
      <p class="profile-platforms"><span data-profile-platforms>${esc(platforms)}</span> · <span data-profile-lifecycle title="${esc(t('analyticsLifecycleState'))}">${esc(t(lifecycle))}</span></p>
      ${canOpenMessage?`<button type="button" class="btn primary profile-message" data-message-user="${esc(u.user_id)}">${icon('send')}${esc(t('profileMessage'))}</button>`:''}</section>
    <section class="panel profile-card"><h3>${esc(t('profileStudy'))}</h3><div class="profile-fields">${field('profileLanguageLevel',userLanguage(u.language)+' · '+userLevel(u.level))}${field('profileStreak',streak,'data-profile-streak')}<hr>${field('profilePlanMethod',plan)}${field('accessUntil',u.access_expires_at?dateOnly(u.access_expires_at):'—')}</div></section>
    <section class="panel profile-card"><h3>${esc(t('profilePlatformFacts'))}</h3><div class="profile-fields is-single">${field('lastActive',relativeLastActive(u.last_active_at))}${field('profileKnownPlatforms',platforms)}${field('profileLinkedDevice',linked||t('profileNotConfirmed'))}</div></section>`;
}
async function userProfile(userId) {
  closeDrawer();const current=drawerId;drawer('userProfile',statePanel('loading'));
  try {
    const data=await api('users/detail',{user_id:userId});
    if(current!==drawerId||!state.actor)return;
    const u=data.user,c=data.course,r=data.referral,blocked=String(data.user.status||'').trim().toLowerCase()==='blocked';
    const section=(key,body)=>`<section class="profile-section"><h3>${esc(t(key))}</h3>${body}</section>`;
    const courseRows=c.tracks.map(row=>{
      const fields=[['level',row.level],['completedLessons',row.completed_lessons]];
      if(row.is_active&&c.progress)fields.push(['lastLesson',date(c.progress.last_completed_at)]);
      if(row.unlocked_at)fields.push(['unlocked',date(row.unlocked_at)]);
      return `<article class="feedback-item"><strong>${esc(row.track==='hsk30'?'HSK 3.0':'HSK 2.0')}${row.is_active?' · '+esc(t('directoryStatusActive')):''}</strong>${profileFields(fields)}</article>`;
    }).join('');
    const nativeRows=data.devices.map(row=>`<article class="feedback-item"><strong>${esc({android:'Android',macos:'macOS',windows:'Windows'}[row.platform]||row.platform)}</strong>${profileFields([['linkedTotal',row.linked+' / '+row.total],['lastContact',date(row.last_contact_at)]])}</article>`).join('');
    const miniappRows=data.miniapp_presence.map(row=>{
      const platform={android:'Android',ios:'iOS',macos:'macOS',windows:'Windows',web:'Web',unknown:'—'}[row.platform]||row.platform;
      const preRegistration=row.before_registration?`<p class="source-note">⚠ ${esc(t('created'))}: ${esc(date(u.created_at))}</p>`:'';
      return `<article class="feedback-item"><strong>Telegram Mini App · ${esc(platform)}</strong>${profileFields([['lastActive',date(row.last_opened_at)]])}${preRegistration}</article>`;
    }).join('');
    const fold=(title,note,attribute,body)=>`<details class="link-details profile-fold" ${attribute}><summary><span><strong>${esc(t(title))}</strong><small>${esc(t(note))}</small></span>${icon('chevron')}</summary><div class="link-details-body">${body}</div></details>`;
    drawer('userProfile',`<div class="profile-page">${profileHeader(u,userId!==state.actor.user_id,data)}<div class="profile-folds">${
      fold('profileDetails','profileDetailsNote','data-profile-details',
        section('course',courseRows||`<p class="source-note">${esc(t('empty'))}</p>`)+
        section('paymentHistory',`<div id="profilePayments">${profilePayments(data.payments,userId)}</div>`)+
        section('referrals',profileFields([['invitedTotal',r.invited_total],['invitedActive',r.invited_active],['discountQualified',r.discount_qualified]]))+
        section('feedback',profileFields([['botFeedback',data.feedback_counts.bot],['releaseFeedback',data.feedback_counts.release]])+`<button class="btn" data-user-feedback="${userId}">${esc(t('openFeedback'))}</button>`)+
        section('devices',nativeRows+miniappRows||`<p class="source-note">${esc(t('empty'))}</p>`)+
        profileFields([['created',dateOnly(u.created_at)]]))}${
      fold('userActions','profileActionsNote','data-profile-actions',`<div class="profile-access-editor">
        <h4>${esc(t('grantAccess'))}</h4>
        <label for="accessDays">${esc(t('durationDays'))}</label>
        <input class="input" id="accessDays" type="number" min="1" max="365" value="30" step="1" required>
        <div class="profile-day-presets">${[10,30,90].map(days=>`<button type="button" class="profile-day-preset ${days===30?'selected':''}" data-user-days="${days}">${days} ${esc(t('relativeDay'))}</button>`).join('')}</div>
        <p class="source-note">${esc(t('manualGrantHint'))}</p>
        <button type="button" class="btn primary profile-main-action" data-prepare-access="${userId}" ${blocked?'disabled':''}>${esc(t('grantAccess'))}</button>
      </div>${userId===state.actor.user_id?'':`<div class="profile-action-rows">
        <button type="button" class="profile-action-row" data-user-discount="${userId}"><span><strong>${esc(t('userDiscount'))}</strong></span>${icon('chevron')}</button>
        <button type="button" class="profile-action-row profile-block-action ${blocked?'':'is-danger'}" data-user-management="${userId}" data-user-operation="${blocked?'unblock':'block'}"><span><strong>${esc(t(blocked?'unblockAccount':'blockAccount'))}</strong><small>${esc(t('profileBlockNote'))}</small></span>${icon('chevron')}</button>
        <button type="button" class="profile-action-row profile-delete-action is-danger" data-user-management="${userId}" data-user-operation="delete"><span><strong>${esc(t('deleteAccount'))}</strong><small>${esc(t('profileDeleteNote'))}</small></span>${icon('chevron')}</button></div>`}`)}</div><p class="source-note">${esc(date(data.generated_at))} ${esc(t('statsAsOf'))}</p></div>`,
      '', 'user-profile-drawer');
  }catch(error){if(current===drawerId&&state.actor)drawer('userProfile',statePanel(error.status===404?'userMissing':'error'),btn('close','close')+`<button class="btn" data-user-detail="${userId}">${esc(t('retry'))}</button>`);}
}
async function moreUserPayments(userId,before,button) {
  const current=drawerId;button.disabled=true;
  try {
    const data=await api('users/payments',{user_id:userId,before_id:before,limit:10});
    if(current===drawerId&&state.actor&&$('profilePayments'))$('profilePayments').innerHTML=profilePayments(data,userId);
  }catch(error){if(current===drawerId&&state.actor)showNotice('error');}
  finally{if(button.isConnected)button.disabled=false;}
}
function accessGrantForm(userId){
  closeDrawer();
  if(!state.actor||!Number.isSafeInteger(userId)||userId<1)return;
  drawer('grantAccess',`<p>${esc(t('account'))}: #${userId}</p><p class="source-note">${esc(t('manualGrantHint'))}</p><div class="form-field"><label for="accessDays">${esc(t('durationDays'))}</label><input class="input" id="accessDays" type="number" min="1" max="365" step="1" value="30" required></div>`,
    `<button class="btn primary" data-prepare-access="${userId}">${esc(t('grantAccess'))}</button>`);
}
async function prepareAccess(userId){
  if(!$('accessDays')?.reportValidity())return;
  await singleEditorAction(()=>prepareAccessCommand(userId));
}
async function prepareAccessCommand(userId){
  const input=$('accessDays');if(!input?.reportValidity())return;
  const days=Number(input.value);if(!Number.isInteger(days)||days<1||days>365)return;
  const current=drawerId,at=epoch;$('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=true);
  try{
    const operation=await api('users/prepare-access',{user_id:userId,duration_days:days});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    confirmation=Object.freeze(structuredClone(operation));
    await executeAccess();
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer('grantAccess',statePanel(error.status===409?'changed':'error'));}
}
async function executeAccess(){
  if(confirmation?.action!=='users.grant_access'||!supportsPasskey()||signing)return;
  const operation=structuredClone(confirmation),current=drawerId,at=epoch,control=new AbortController();signing=control;
  $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=true);let submitted=false;
  try{
    const options=await api('auth/step-up/options',operation);
    if(current!==drawerId||at!==epoch)return;
    const credential=await requestNativePasskey(options.publicKey,control);
    if(current!==drawerId||at!==epoch)return;
    await api('auth/step-up/verify',{step_up_id:options.step_up_id,credential:serialize(credential)});
    if(current!==drawerId||at!==epoch)return;
    submitted=true;
    const result=await api('users/grant-access',{...operation.payload,step_up_id:options.step_up_id});
    if(current!==drawerId||at!==epoch)return;
    confirmation=null;
    showSavedAndDismiss('accessGranted');
    await load();
  }catch(error){
    if(current!==drawerId||at!==epoch)return;
    confirmation=null;
    if(!submitted&&['NotAllowedError','AbortError'].includes(error.name)){showNotice('passkeyCancelled');return;}
    const rejected=[400,403,404,409].includes(error.status);
    drawer('grantAccess',statePanel(error.status===409?'changed':submitted&&!rejected?'uncertain':errorKey(error)),btn('close','close')+`<button class="btn" data-user-detail="${operation.payload.user_id}">${esc(t('openProfile'))}</button>`);
    if(submitted)await load();
  }finally{if(signing===control)signing=null;}
}

const settingLabels={payment_details:'paymentDetails',ai_model:'aiModel',android_update:'androidUpdatePolicy',help_contact:'helpContact',learning_loop:'learningLoopTitle'};
const userOperationLabels={block:'blockAccount',unblock:'unblockAccount',delete:'deleteAccount'};
function userManagementEditor(userId,operation){
  if(!Number.isSafeInteger(userId)||userId<1||!Object.hasOwn(userOperationLabels,operation))return;
  closeDrawer();managementDraft={type:'user',userId,userOperation:operation};
  const confirmation=operation==='delete'?`<p class="alert">${esc(t('deleteAccountHint'))}</p><div class="form-field"><label for="manageConfirm">${esc(t('confirmAccountId'))}</label><input class="input" id="manageConfirm" inputmode="numeric" pattern="${userId}" maxlength="10" required autocomplete="off"></div>`:'';
  drawer(userOperationLabels[operation],`<form id="managementForm">${profileFields([['account',userId],['operation',t(userOperationLabels[operation])]])}${confirmation}</form>`,btn('saveChanges','managementPrepare','primary'));
}
const marketingLabels={sales_experiment:'salesExperiment',desktop_promo:'desktopPromo',course_ad:'courseAds',shop_recommendations:'shopRecommendations',premium_qr_offer:'premiumQrOffer',shop_milestones:'shopMilestones',limit_restore:'limitRestore'};
const limitRestoreSources={shop:'limitRestoreShop',shop_then_ads:'limitRestoreAds'},limitRestoreRegions={TJ:'shopRegionTJ',all:'limitRestoreEverywhere'};
const premiumQrLimits={discount_percent:[1,90],offer_hours:[1,720],max_claims:[1,100000]};
const premiumQrLabels={discount_percent:'premiumQrPercent',offer_hours:'premiumQrHours',max_claims:'premiumQrMaxClaims'};
const premiumQrStates={free_enabled:'premiumQrFree',trial_enabled:'premiumQrTrial',pro_enabled:'premiumQrPro'};
const milestoneStreaks=[3,7,14,30,60,100,180,365],milestoneXp=[500,1000,2500,5000,10000,25000];
const shopPolicyLimits={new_account_hours:[0,720],account_interval_days:[1,30],product_repeat_days:[1,90],snapshot_max_age_hours:[1,168]};
const shopPolicyLabels={new_account_hours:'shopNewAccountHours',account_interval_days:'shopAccountIntervalDays',product_repeat_days:'shopProductRepeatDays',snapshot_max_age_hours:'shopSnapshotMaxAgeHours'};
const courseAdTypeLabels={odiy:'adTypeStandard',hamkorlik:'adTypePartner',bot:'adTypeBot',dars_yakuni:'adTypeLessonEnd'};
const salesModes={off:'salesOff',shadow:'salesShadow',ab:'salesAB',treatment:'salesTreatment'};
const promoLabels={home_prompt:'promoHome',lesson_end_promo:'promoLesson',ad_promo:'promoAd',macos:'macOS',windows:'Windows',android:'Android',ios:'iPhone PWA'};
function managementNamespace(type){return type==='trial_revoke'?'limits':type==='campaign'?'campaigns':['message','message_control'].includes(type)?'messages':type==='delivery'?'payment-deliveries':type==='payout'?'partner-payouts':['partner','partner_settings'].includes(type)?'partners':type==='notice'?'notifications':['portfolio','portfolio_adjustment','portfolio_time'].includes(type)?'portfolio':type==='channel'?'channels':type==='user'?'users':['price','fx'].includes(type)?'subscription-prices':type==='payment_qr'?'payment-qr':type==='marketing'?'marketing':'settings';}
function managementEndpoint(type,phase){if(type==='payout_completion')return 'partner-payouts/'+(phase==='prepare'?'prepare-completion':'complete');return type==='message_control'?'messages/'+(phase==='prepare'?'prepare-control':'control'):type==='user'?'users/'+(phase==='prepare'?'prepare-management':'manage'):managementNamespace(type)+'/'+phase;}
function managementAction(type,operation){return type==='trial_revoke'?'limits.update':type==='campaign'?'marketing.update':type==='message'?'broadcast.send':type==='message_control'?'broadcast.control':type==='delivery'?'payments.delivery_reconcile':['payout','payout_completion'].includes(type)?'partners.payout':['partner','partner_settings'].includes(type)?'partners.update':type==='notice'?'notifications.update':['portfolio','portfolio_adjustment','portfolio_time'].includes(type)?'portfolio.add':type==='channel'?'channels.update':type==='user'?(operation==='delete'?'users.delete':'users.block'):['price','fx'].includes(type)?'subscription.prices':type==='payment_qr'?'subscription.qr_media':type==='marketing'?'marketing.update':'settings.update';}
const messageKindLabels={direct:'directMessage',broadcast:'broadcastMessage',test:'testMessage'};
const messageJobLabels={ready:'messageReady',running:'messageRunning',complete:'messageComplete',closed:'messageClosed'};
const messageCountLabels={pending:'messagePending',attempting:'messageAttempting',attempted:'messageAttempted',uncertain:'messageUncertain',skipped:'messageSkipped',removed:'messageRemoved'};
async function messageList(before=null){
  closeDrawer();const current=drawerId,at=epoch;drawer('messages',statePanel('loading'));
  try{
    const data=await api('messages/read',before?{before_id:before}:{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const rows=data.items.map(row=>managementRow(
      t(messageKindLabels[row.kind]),
      `data-message-job="${esc(row.job_id)}"`,'mega',t(messageJobLabels[row.status]||'unavailable'),t('messageAudience')+': '+row.audience_count)).join('');
    drawer('messages',(rows?`<div class="management-list">${rows}</div>`:statePanel('empty'))+(data.next_before_id?`<button class="btn" data-message-next="${esc(data.next_before_id)}">${esc(t('next'))}</button>`:''),btn('close','close')+btn('newMessage','messageEditor','primary'));
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer('messages',statePanel(errorKey(error)),btn('close','close')+btn('readCurrent','messageList'));}
}
// Penpot "Хабар натижаси": the message, its state, one card per destination,
// a one-line summary and the stop action; exact counts stay under "Батафсил".
const messageDestinationStates=[['pending','messageDestPending'],['attempting','messageDestAttempting'],
  ['attempted','messageDestAttempted'],['uncertain','messageDestUncertain'],['skipped','messageDestSkipped']];
function messageResultView(id,job,detail,settle){
  const texts=job.texts||{},first=(texts[defaultContentLanguage]||texts.uz||texts.ru||texts.tj||'').split('\n')[0].trim();
  const counts=detail.counts||{};
  const tone=job.stale?'amber':['ready','running'].includes(job.status)?'blue':job.status==='closed'?'gray'
    :(counts.uncertain||counts.skipped)?'amber':'green';
  const destinations=Array.isArray(job.destinations)?job.destinations:['telegram'];
  const scoped=Object.keys(job.destination_counts||{}).length>0;
  const single=job.audience_count===1;
  let pending=0;
  const cards=destinations.map(item=>{
    const own=scoped?settle(job.destination_counts[item]):counts;
    pending+=Number(own?.pending||0);
    const states=messageDestinationStates.filter(([key])=>own?.[key]).map(([key,label])=>t(label)+(single?'':' · '+own[key]));
    return `<article class="destination-card" data-destination="${esc(item)}"><strong>${esc(t(messageDestinationLabels[item]))}</strong><span>${esc(states.join(' · ')||t('messageDestPending'))}</span></article>`;
  }).join('');
  const summary=pending?t('messagePendingDeliveries').replace('{n}',String(pending))
    :counts.attempted?t('messageReadNotConfirmed'):'';
  const stop=job.can_stop?`<button type="button" class="btn danger message-stop" data-message-stop="${esc(id)}">${esc(t('messageStopAction'))}</button>`:'';
  return `<div class="message-result">${first?`<h3 class="message-result-title">${esc(first)}</h3>`:''}<p class="message-result-state ${tone}">${esc(t(job.stale?'messageStale':messageJobLabels[job.status]))}</p>${cards}${summary?`<p class="message-result-note">${esc(summary)}</p>`:''}${stop}<details class="select-disclosure message-job-more"><summary>${esc(t('messageMoreDetails'))}</summary><p class="source-note">${esc(t('messageAttemptHint'))}</p>${managementFields(detail,'message')}${job.not_before?profileFields([['campaignSendAt',date(job.not_before)]]):''}</details></div>`;
}
async function messageJob(id){
  closeDrawer();const current=drawerId,at=epoch;drawer('messages',statePanel('loading'));
  try{
    const data=await api('messages/read',{job_id:id});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const job=data.job;
    const refresh=`<button class="btn" data-message-job="${esc(id)}">${esc(t('readCurrent'))}</button>`;
    const pending=job.counts.pending>0;
    const run=pending&&job.status==='ready'&&job.session_current&&job.can_run!==false?`<button class="btn primary" data-message-run="${esc(id)}">${esc(t('messageNextBatch'))}</button>`:pending&&job.can_control&&(!job.session_current||job.stale)?`<button class="btn primary" data-message-control="resume" data-job-id="${esc(id)}">${esc(t('messageResume'))}</button>`:'';
    // A terminal job can strand a claim without a recorded outcome.
    // Present it as unknown in this detail view, not as fresh work or delivery.
    const terminal=job.status==='complete'||job.status==='closed';
    const settle=counts=>terminal&&counts?.attempting>0?{...counts,attempting:0,uncertain:(counts.uncertain||0)+counts.attempting}:(counts||{});
    const detail={...job,counts:settle(job.counts)};
    drawer('messageResultTitle',messageResultView(id,job,detail,settle),refresh+run);
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer('messages',statePanel(errorKey(error)),btn('close','close')+btn('readCurrent','messageList'));}
}
async function runMessage(id){
  const current=drawerId,at=epoch;$('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=true);
  try{await api('messages/run',{job_id:id});}catch(error){if(current===drawerId&&at===epoch&&state.actor)showNotice(errorKey(error));}
  if(current===drawerId&&at===epoch&&state.actor)await messageJob(id);
}
async function confirmMessageStop(id){await stopMessage(id);}
async function stopMessage(id){
  const current=drawerId,at=epoch;$('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=true);
  try{await api('messages/stop',{job_id:id});}catch(error){if(current===drawerId&&at===epoch&&state.actor)showNotice(errorKey(error));}
  if(current===drawerId&&at===epoch&&state.actor)await messageJob(id);
}
function messageControlEditor(id,operation){
  if(!['resume','close'].includes(operation))return;
  closeDrawer();managementDraft={type:'message_control',jobId:id,controlOperation:operation};
  drawer(operation==='resume'?'messageResume':'messageStop',`<form id="managementForm"><p class="source-note">${esc(t('messageControlHint'))}</p></form>`,btn('saveChanges','managementPrepare','primary'));
}
const messageFilterConfig={
  status:['status',[['free','FREE'],['trial','messageTrial'],['active','accountActive'],['expired','messageExpired']]],
  track:['messageTrack',[['hsk20','HSK 2.0'],['hsk30','HSK 3.0']]],
  level:['level',[['beginner','messageBeginner'],...['hsk1','hsk2','hsk3','hsk4','nhsk1','nhsk2','nhsk3'].map(value=>[value,(value.startsWith('nhsk')?'HSK 3.0 · ':'HSK 2.0 · ')+value.at(-1)])]],
  mode:['messageMode',[['qa','questionAnswer'],['course','course']]],
  payment_status:['messagePaymentStatus',[['none','messageNoPayment'],['pending','pending'],['approved','approved'],['rejected','rejected']]],
  payment_method:['method',[['visa','Visa'],['alipay','Alipay'],['wechat','WeChat']]],
  plan:['plan',[['10_days','10_days'],['1_month','1_month'],['3_months','3_months']]],
  discount:['discount',[['eligible','messageDiscountEligible'],['used','messageDiscountUsed'],['none','messageNoDiscount']]],
  course_promo:['messagePromo',[['sent','messagePromoSent'],['not_sent','messagePromoNotSent']]],
  activity:['messageActivity',[['active_7d','messageActive7d'],['inactive_7d','messageInactive7d'],['new_7d','messageNew7d']]]
};
// Penpot "Хабар юбориш · битта ойна": kind in the header, four audience
// chips, more filters behind one disclosure, destination toggles, UZ/RU/TJ
// tabs and a live "Юборишдан олдин" count card. One window, one action.
const messageMoreFilters=['track','level','mode','payment_status','payment_method','plan','discount','course_promo'];
const messageLanguageChoices=[['',''],['uz','UZ'],['ru','RU'],['tj','TJ'],['uz,ru','UZ + RU'],['uz,tj','UZ + TJ'],['ru,tj','RU + TJ']];
const messagePlatformChoices=[['',''],['pwa','PWA'],['android','Android'],['telegram','Telegram']];
let messagePreviewTimer=null,messagePreviewToken=0;
// iOS keeps native selects at 16px (anti-zoom); the chip shows Penpot's 12px
// text and a transparent native select on top still does the choosing.
function messageChip(id,label,options){
  const text=([value,name])=>`${t(label)}: ${value===''?t('messageChipAll'):(adminCopy[name]??name)}`;
  return `<label class="chip-select"><span class="chip-select-text" aria-hidden="true">${esc(text(options[0]))}</span><select class="chip-select-input" id="${id}" aria-label="${esc(t(label))}">${options.map(option=>`<option value="${esc(option[0])}">${esc(text(option))}</option>`).join('')}</select></label>`;
}
function syncChipText(select){
  const label=select?.closest('.chip-select,.header-select')?.querySelector('.chip-select-text');
  if(label)label.textContent=select.options[select.selectedIndex]?.textContent||'';
}
function messageEditor(userId=null){
  closeDrawer();managementDraft={type:'message',userId,textLanguage:defaultContentLanguage,texts:{uz:'',ru:'',tj:''}};
  const select=(id,label,options)=>`<div class="form-field"><label for="${id}">${esc(t(label))}</label><select class="input" id="${id}">${options.map(([value,text])=>`<option value="${value}">${esc(adminCopy[text]??text)}</option>`).join('')}</select></div>`;
  let body=userId?profileFields([['account',userId]]):'';
  if(!userId){
    body+=`<div id="messageAudienceSection"><p class="field-cap">${esc(t('messageAudienceTitle'))}</p><div class="message-chip-grid">${messageChip('messageFilter-platforms','messageChipPlatform',messagePlatformChoices)}${messageChip('messageFilter-languages','messageChipLanguage',messageLanguageChoices)}${messageChip('messageFilter-status','messageChipStatus',[['',''],...messageFilterConfig.status[1]])}${messageChip('messageFilter-activity','messageChipActivity',[['',''],...messageFilterConfig.activity[1]])}</div>`;
    body+=`<details class="select-disclosure" id="messageFilters"><summary>${esc(t('messageMoreFilters'))}</summary>${messageMoreFilters.map(key=>select('messageFilter-'+key,messageFilterConfig[key][0],[['','all'],...messageFilterConfig[key][1]])).join('')}</details></div>`;
  }
  body+=messageDestinationFields();
  if(!userId)body+=`<div class="segment-tabs" role="tablist" aria-label="${esc(t('language'))}">${['uz','ru','tj'].map(lang=>`<button type="button" role="tab" class="segment-tab ${lang===defaultContentLanguage?'active':''}" aria-selected="${lang===defaultContentLanguage}" data-message-tab="${lang}">${lang.toUpperCase()}</button>`).join('')}</div>`;
  body+=`<div class="form-field"><label for="messageText">${esc(t('messageTextLabel'))}</label><textarea class="input setting-value" id="messageText" maxlength="3500" minlength="2" required placeholder="${esc(t('messageTextPlaceholder'))}"></textarea></div>`;
  body+=`<p class="form-hint">${esc(t(userId?'directMessageHint':'messageCheckByDestination'))}</p>`;
  body+=`<section class="preview-card" id="messagePreview" aria-live="polite"><h3>${esc(t('messageBeforeSend'))}</h3><p><span>${esc(t('messagePreviewMatched'))} · <b data-preview="matched">—</b></span><span>${esc(t('messagePreviewDeliverable'))} · <b data-preview="deliverable">—</b></span></p><p><span>${esc(t('messagePreviewExcluded'))} · <b data-preview="excluded">—</b></span><span>${esc(t('messagePreviewDeliveries'))} · <b data-preview="deliveries">—</b></span></p><p class="form-hint">${esc(t('messagePreviewHint'))}</p></section>`;
  body+='<p id="messageValidation" class="alert" role="alert" hidden></p>';
  drawer(userId?'directMessage':'newMessage',`<form id="managementForm">${body}</form>`,btn('saveChanges','managementPrepare','primary'),'message-editor');
  if(!userId){
    $('drawerTitle').insertAdjacentHTML('afterend',`<label class="header-select"><span class="chip-select-text" aria-hidden="true">${esc(t('broadcastMessage'))}</span><select id="messageKind" class="chip-select-input" aria-label="${esc(t('operation'))}"><option value="broadcast">${esc(t('broadcastMessage'))}</option><option value="test">${esc(t('testMessage'))}</option></select></label>`);
  }
  scheduleMessagePreview();
}
// O6–O8: only destinations the server reports as switched on are offered;
// with Telegram alone the editor keeps the original contract. Several
// destinations mean one delivery per account (Penpot rule, O6 "once").
const messageDestinationLabels={telegram:'destTelegram',pwa:'destPwa',android:'destAndroid'};
function messageDestinationOptions(){
  const list=Array.isArray(state.actor?.message_destinations)?state.actor.message_destinations:['telegram'];
  return ['pwa','android','telegram'].filter(item=>list.includes(item));
}
function messageDestinationFields(){
  const options=messageDestinationOptions();
  if(options.length<2)return '';
  return `<fieldset class="message-destinations"><legend class="section-cap">${esc(t('messageDestinations'))}</legend><div class="toggle-chips">${options.map(item=>`<label class="toggle-chip"><input type="checkbox" id="messageDest-${item}" data-message-destination="${item}" ${item==='telegram'?'checked':''}><span>${esc(t(messageDestinationLabels[item]))}</span></label>`).join('')}</div><p class="form-hint">${esc(t('messageMiniAppNotDestination'))}</p><p class="form-hint">${esc(t('messageOncePerAccount'))}</p></fieldset>`;
}
function messageDestinationPayload(){
  if(!document.querySelector('[data-message-destination]'))return {};
  return {destinations:[...document.querySelectorAll('[data-message-destination]:checked')].map(input=>input.dataset.messageDestination),
    delivery:'once'};
}
function messageFiltersPayload(kind){
  const filters={};
  if(kind!=='broadcast')return filters;
  const languages=$('messageFilter-languages')?.value||'';
  if(languages)filters.languages=languages.split(',');
  const platform=$('messageFilter-platforms')?.value||'';
  if(platform)filters.platforms=[platform];
  for(const key of ['status','activity',...messageMoreFilters])if($('messageFilter-'+key)?.value)filters[key]=$('messageFilter-'+key).value;
  return filters;
}
function scheduleMessagePreview(){
  clearTimeout(messagePreviewTimer);
  messagePreviewTimer=setTimeout(refreshMessagePreview,350);
}
async function refreshMessagePreview(){
  const draft=managementDraft;
  if(draft?.type!=='message'||!$('messagePreview'))return;
  const kind=draft.userId?'direct':$('messageKind')?.value||'broadcast';
  const scope=messageDestinationPayload();
  const cells=[...document.querySelectorAll('#messagePreview [data-preview]')];
  if(scope.destinations&&!scope.destinations.length){cells.forEach(cell=>cell.textContent='—');return;}
  const token=++messagePreviewToken,current=drawerId,at=epoch;
  try{
    const data=await api('messages/preview',{kind,user_id:draft.userId||null,filters:messageFiltersPayload(kind),...scope});
    if(token!==messagePreviewToken||current!==drawerId||at!==epoch||!$('messagePreview'))return;
    const view=data.preview,cap=value=>value>view.limit?view.limit+'+':String(value);
    for(const cell of cells){
      const key=cell.dataset.preview;
      cell.textContent=view[key]===null||view[key]===undefined?'—':cap(view[key]);
    }
  }catch(_){
    if(token===messagePreviewToken&&$('messagePreview'))cells.forEach(cell=>cell.textContent='—');
  }
}
function messageDestinationRows(value){
  const destinations=Array.isArray(value.destinations)?value.destinations:['telegram'];
  if(destinations.length===1&&destinations[0]==='telegram'&&!Object.keys(value.destination_counts||{}).some(key=>key!=='telegram'))return [];
  const rows=[['messageDestinations',destinations.map(item=>t(messageDestinationLabels[item])).join(', ')],
    ['messageDelivery',t(value.delivery==='all_selected'?'deliveryAllSelected':'deliveryOnce')]];
  for(const item of destinations){
    const count=value.destination_counts?.[item];
    if(typeof count==='number')rows.push([messageDestinationLabels[item],count]);
    else if(count&&typeof count==='object')rows.push([messageDestinationLabels[item],Object.entries(messageCountLabels)
      .filter(([key])=>count[key]).map(([key,label])=>t(label)+' '+count[key]).join(' · ')||'0']);
  }
  return rows;
}
function updateMessageLanguage(next){
  const draft=managementDraft;
  if(draft?.type!=='message'||!['uz','ru','tj'].includes(next)||next===draft.textLanguage)return;
  draft.texts[draft.textLanguage]=$('messageText').value;draft.textLanguage=next;$('messageText').value=draft.texts[next];
  document.querySelectorAll('[data-message-tab]').forEach(tab=>{const on=tab.dataset.messageTab===next;
    tab.classList.toggle('active',on);tab.setAttribute('aria-selected',String(on));});
}
const deliveryStatusLabels={pending:'messagePending',attempting:'deliveryAttempting',attempted:'deliveryAttempted',uncertain:'deliveryUncertain'};
const deliveryResolutionLabels={observed:'deliveryObserved',no_retry:'deliveryNoRetry'};
async function deliveryEditor(id=null,before=null){
  closeDrawer();const current=drawerId,at=epoch;drawer('deliveryQueue',statePanel('loading'));
  try{
    const data=await api('payment-deliveries/read',id?{review_id:id}:before?{before_id:before}:{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    if(!id){
      const rows=data.items.map(row=>managementRow(`#${row.payment_id} · ${t(deliveryStatusLabels[row.delivery_status])}`,`data-delivery-id="${esc(row.review_id)}"`,'bell')).join('');
      drawer('deliveryQueue',(rows?`<div class="management-list">${rows}</div>`:statePanel('empty'))+(data.next_before_id?`<button class="btn" data-delivery-next="${esc(data.next_before_id)}">${esc(t('next'))}</button>`:''),btn('close','close'));return;
    }
    const row=data.delivery;managementDraft={type:'delivery',deliveryId:id,current:row};
    const form=row.eligible&&!row.resolution?`<div class="form-field"><label for="deliveryResolution">${esc(t('operation'))}</label><select class="input" id="deliveryResolution">${Object.entries(deliveryResolutionLabels).map(([value,label])=>`<option value="${value}">${esc(t(label))}</option>`).join('')}</select></div><div class="form-field"><label for="deliveryReason">${esc(t('deliveryReason'))}</label><textarea class="input setting-value" id="deliveryReason" minlength="5" maxlength="300" required></textarea></div>`:'';
    drawer('deliveryQueue',`<p class="source-note">${esc(t('deliveryReconcileHint'))}</p><form id="managementForm">${managementFields(row,'delivery')}${form}</form>`,btn('close','close')+(form?btn('saveChanges','managementPrepare','primary'):''));
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer('deliveryQueue',statePanel(errorKey(error)),btn('close','close')+btn('readCurrent','deliveryList'));}
}
const payoutStatusLabels={pending:'pending',deadline_set:'payoutDeadlineSet',processing:'payoutReserved',paid:'payoutPaid',rejected:'rejected'};
const payoutOperationLabels={deadline:'payoutDeadline',reject:'reject',claim:'payoutClaim',release:'payoutRelease',complete:'payoutComplete'};
async function payoutEditor(id=null,before=null){
  closeDrawer();const current=drawerId,at=epoch;drawer('partnerPayouts',statePanel('loading'));
  try{
    const data=await api('partner-payouts/read',id?{payout_id:id}:before?{before_id:before}:{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    if(!id){
      const rows=data.items.map(row=>managementRow(money(Number(row.local_amount),row.local_currency),`data-payout-id="${Number(row.id)}"`,'wallet',null,'#'+row.id+' · '+t(payoutStatusLabels[row.status]))).join('');
      drawer('partnerPayouts',(rows?`<div class="management-list">${rows}</div>`:statePanel('empty'))+(data.next_before_id?`<button class="btn" data-payout-next="${data.next_before_id}">${esc(t('next'))}</button>`:''),btn('close','close'));return;
    }
    const row=data.payout,operations=(row.owned_reservation?['complete',...row.operations]:row.operations).filter(op=>Object.hasOwn(payoutOperationLabels,op));
    managementDraft={type:'payout',payoutId:id,payoutRevision:row.revision_hash};
    const selection=operations.length?`<div class="form-field"><label for="payoutOperation">${esc(t('operation'))}</label><select class="input" id="payoutOperation">${operations.map(op=>`<option value="${op}">${esc(t(payoutOperationLabels[op]))}</option>`).join('')}</select></div><div class="form-field" id="payoutDaysField" ${operations[0]==='deadline'?'':'hidden'}><label for="payoutDays">${esc(t('durationDays'))}</label><select class="input" id="payoutDays">${[1,3,7].map(days=>`<option>${days}</option>`).join('')}</select></div>`:'';
    drawer('partnerPayouts',`<form id="managementForm"><p class="source-note">${esc(t('payoutReserveHint'))}</p>${managementFields(row,'payout')}${selection}${row.owned_reservation?`<div class="form-field" id="payoutProofField"><p class="source-note">${esc(t('payoutProofAttach'))}</p>${filePick('payoutProofFile','payoutProofPick',imageTypes,'required')}<section class="panel media-card"><h3>${esc(t('payoutProofCheck'))}</h3><div id="payoutProofPreview" aria-live="polite"><p class="source-note">${esc(t('payoutProofClosed'))}</p></div></section><p class="source-note">${esc(t('payoutProofUploadHint'))}</p></div>`:''}</form>`,btn('close','close')+(operations.length?btn('saveChanges','managementPrepare','primary',row.owned_reservation):''));
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer('partnerPayouts',statePanel(errorKey(error)),btn('close','close')+btn('readCurrent','payoutList'));}
}
async function stagePayoutProof(file){
  const draft=managementDraft,current=drawerId,at=epoch;
  if(draft?.type!=='payout'||!$('payoutProofPreview'))return;
  draft.proofId=null;draft.proofLoaded=false;
  const confirm=document.querySelector('[data-action=managementPrepare]');if(confirm)confirm.disabled=true;
  $('payoutProofPreview').textContent=t('loading');
  draft.uploadVersion=(draft.uploadVersion||0)+1;const version=draft.uploadVersion;
  if(!file||file.size>2*1024*1024||!['image/jpeg','image/png','image/webp'].includes(file.type)){$('payoutProofPreview').textContent=t('payoutProofInvalid');return;}
  try{
    const staged=await api('partner-payouts/'+draft.payoutId+'/proof',null,{rawBody:file});
    if(current!==drawerId||at!==epoch||draft!==managementDraft||version!==draft.uploadVersion)return;
    draft.proofId=staged.proof_id;
    const image=new Image();image.className='inbox-attachment-image';image.alt=t('payoutProofFile');
    image.addEventListener('load',()=>{
      if(current!==drawerId||at!==epoch||draft!==managementDraft||version!==draft.uploadVersion)return;
      draft.proofLoaded=image.naturalWidth>0;
      updateEditorSaveEnabled();
    },{once:true});
    image.addEventListener('error',()=>{if(current===drawerId&&at===epoch&&version===draft.uploadVersion)$('payoutProofPreview').textContent=t('error');},{once:true});
    image.src='/api/admin/v1/payout-proofs/'+encodeURIComponent(staged.proof_id);
    const hint=document.createElement('p');hint.className='source-note';hint.textContent=t('payoutProofReviewHint');
    $('payoutProofPreview').replaceChildren(image,hint);
  }catch(error){if(current===drawerId&&at===epoch&&draft===managementDraft&&version===draft.uploadVersion){$('payoutProofPreview').textContent=t('payoutProofInvalid');$('payoutProofFile').value='';}}
}
const PARTNER_RATE_FIELDS={
  commission_percent:{label:'partnerRatePercent',precision:2,max:100},
  commission_fixed_usd:{label:'partnerRateFixed',precision:2,max:100000},
  signup_bonus_usd:{label:'partnerRateBonus',precision:2,max:100000},
  min_payout_usd:{label:'partnerRateMinimum',precision:2,max:100000,positive:true},
  usd_tjs_rate:{label:'partnerRateTjs',precision:4,max:100000,positive:true},
  usd_cny_rate:{label:'partnerRateCny',precision:4,max:100000,positive:true}
};
const PARTNER_RATE_KEYS=['commission_mode',...Object.keys(PARTNER_RATE_FIELDS)];
function normalizedPartnerRate(raw,rule){
  if(typeof raw!=='string')return null;
  const match=/^([0-9]{1,6})(?:\.([0-9]{1,4}))?$/.exec(raw.trim().replace(',','.'));
  if(!match||(match[2]?.length||0)>rule.precision)return null;
  const whole=Number(match[1]),fraction=(match[2]||'').padEnd(rule.precision,'0');
  const scale=10**rule.precision,units=whole*scale+Number(fraction);
  if(units>rule.max*scale||rule.positive&&units===0)return null;
  return whole+'.'+fraction;
}
function samePartnerRates(a,b){
  return !!a&&!!b&&PARTNER_RATE_KEYS.every(key=>typeof a[key]==='string'&&a[key]===b[key]);
}
function partnerRatesInput(markInvalid=false){
  const mode=$('partnerRate-commission_mode')?.value,values={commission_mode:mode};
  let invalid=!['percent','fixed'].includes(mode),zero=false;
  for(const [key,rule] of Object.entries(PARTNER_RATE_FIELDS)){
    const input=$('partnerRate-'+key),raw=input?.value,normalized=normalizedPartnerRate(raw,rule);
    if(normalized===null){
      invalid=true;
      if(rule.positive&&raw&&/^0+(?:[.,]0+)?$/.test(raw.trim()))zero=true;
    }
    if(markInvalid&&input)input.setAttribute('aria-invalid',String(normalized===null));
    values[key]=normalized;
  }
  const hint=$('partnerRatesValidation');
  if(markInvalid&&hint){hint.hidden=!invalid;if(invalid)hint.textContent=t(zero?'partnerRatesPositive':'partnerRatesInvalid');}
  return invalid?null:values;
}
async function partnerRatesEditor(){
  if(!state.actor)return;
  closeDrawer();
  const current=drawerId,at=epoch;
  drawer('partnerRatesTitle',statePanel('loading'));
  try{
    const data=await api('partners/read',{kind:'settings'});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const settings=data.settings;
    if(!settings||!['percent','fixed'].includes(settings.commission_mode)||!/^[0-9a-f]{64}$/.test(data.revision_hash||'')||
      Object.entries(PARTNER_RATE_FIELDS).some(([key,rule])=>typeof settings[key]!=='string'||normalizedPartnerRate(settings[key],rule)!==settings[key])){
      throw Error('invalid_partner_settings');
    }
    managementDraft={type:'partner_settings',original:structuredClone(settings),revisionHash:data.revision_hash};
    const mode=`<div class="form-field"><label for="partnerRate-commission_mode">${esc(t('partnerRateMode'))}</label>
      <select class="input" id="partnerRate-commission_mode">${['percent','fixed'].map(value=>`<option value="${value}" ${settings.commission_mode===value?'selected':''}>${esc(t(value==='percent'?'partnerRateModePercent':'partnerRateModeFixed'))}</option>`).join('')}</select></div>`;
    const fields=Object.entries(PARTNER_RATE_FIELDS).map(([key,rule])=>`<div class="form-field"><label for="partnerRate-${key}">${esc(t(rule.label))}</label>
      <input class="input" id="partnerRate-${key}" inputmode="decimal" autocomplete="off" maxlength="${7+rule.precision}" required value="${esc(settings[key])}"></div>`).join('');
    drawer('partnerRatesTitle',`<form id="managementForm" class="partner-rates-form">${mode}<div class="partner-rates-grid">${fields}</div>
      <p class="source-note">${esc(t('partnerRatesHint'))}</p><p id="partnerRatesValidation" class="source-note error-text" role="status" hidden></p></form>`,
      btn('saveChanges','managementPrepare','primary'),'partner-rates-drawer');
    drawerBack=()=>partnerEditor();
  }catch(error){
    if(current===drawerId&&at===epoch&&state.actor)drawer('partnerRatesTitle',statePanel(errorKey(error)),
      btn('retry','partnerRates','primary'),'partner-rates-drawer');
  }
}
const partnerStatusLabels={pending:'pending',active:'accountActive',blocked:'BLOCKED',rejected:'rejected'};
const partnerOperationLabels={approve:'approve',reject:'reject',block:'partnerBlock',unblock:'partnerUnblock'};
async function partnerEditor(id=null,before=null){
  closeDrawer();const current=drawerId,at=epoch;drawer('partners',statePanel('loading'));
  try{
    const data=await api('partners/read',id?{partner_id:id}:before?{before_id:before}:{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    if(!id){
      const rows=data.items.map(row=>managementRow(row.contact_username||'#'+row.id,`data-partner-id="${Number(row.id)}"`,'users',null,t('partnerShort')+' #'+row.id+' · '+t(partnerStatusLabels[row.status]))).join('');
      drawer('partners',(rows?`<div class="management-list">${rows}</div>`:statePanel('empty'))+(data.next_before_id?`<button class="btn" data-partner-next="${data.next_before_id}">${esc(t('next'))}</button>`:''),btn('close','close'));
      $('drawerTitle').insertAdjacentHTML('afterend',btn('partnerRates','partnerRates','primary small partner-rates-open'));
      return;
    }
    const row=data.partner,operations={pending:['approve','reject'],active:['block'],blocked:['unblock'],rejected:[]}[row.status]||[];
    managementDraft={type:'partner',partnerId:id,current:row};
    // Penpot «Ҳамкор аризаси»: an application is decided only by an explicit choice.
    const application=row.status==='pending';
    const line=(label,value)=>`<div class="stat-info-row"><span>${esc(t(label))}</span><strong>${esc(value||'—')}</strong></div>`;
    const card=`<section class="panel review-card partner-card"><h3>${esc(row.contact_username||t('partners'))}</h3><p class="source-note">${esc(t('partnerShort'))} #${esc(row.id)} · ${esc(t(partnerStatusLabels[row.status]))}</p>${line('partnerPromotion',row.promotion_channel)}${line('partnerAudience',row.audience_size)}${row.signup_bonus_usd!==undefined?line('partnerBonus',row.signup_bonus_usd+' USD'):''}</section>`;
    const form=`<form id="managementForm">${card}${operations.length?`<div class="form-field"><label for="partnerOperation">${esc(t('partnerDecision'))}</label><select class="input" id="partnerOperation">${application?`<option value="" selected>${esc(t('partnerDecisionChoose'))}</option>`:''}${operations.map(op=>`<option value="${op}">${esc(t(partnerOperationLabels[op]))}</option>`).join('')}</select></div><p class="source-note">${esc(t('partnerNoticeHint'))}</p>`:''}</form>`;
    drawer(application?'partnerApplication':'partners',form,btn('close','close')+(operations.length?btn('saveChanges','managementPrepare','primary'):''));
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer('partners',statePanel(errorKey(error)),btn('close','close')+btn('readCurrent','partnerList'));}
}
const smartSituationLabels={unfinished:'smartSituationUnfinished',daily:'smartSituationDaily',streak:'smartSituationStreak',review:'smartSituationReview',habit:'smartSituationHabit',slipping:'smartSituationSlipping',comeback:'smartSituationComeback',long_break:'smartSituationLongBreak',none:'smartSituationOther'};
/* ALR-12b: which reminder copy is followed by study within 24 hours. */
function smartSituations(items){
  if(!Array.isArray(items)||!items.length)return '';
  const rows=items.filter(item=>Object.hasOwn(smartSituationLabels,item.situation)).map(item=>{
    const sent=Number(item.delivered||0),back=Number(item.contact_study_24h||0);
    return [t(smartSituationLabels[item.situation]),item.delivered??'—',item.contact_study_24h??'—',sent>0?Math.round(back*100/sent)+'%':'—'];
  });
  return `<div class="smart-situations-head"><span>${esc(t('smartSituations'))}</span></div>`+analyticTable(['smartSituation','smartDelivered','smartContactReturns','smartReturnShare'],rows)+`<p class="source-note">${esc(t('smartSituationHint'))}</p>`;
}
const noticeLabels={rating_overtaken:'noticeRating',lesson_unfinished:'noticeLesson',d1_lesson_recovery:'noticeD1',daily_goal:'noticeDaily',streak_risk:'noticeStreak',smart_study:'noticeSmartStudy'};
async function noticeEditor(key=null){
  if(key!==null&&!Object.hasOwn(noticeLabels,key))return;
  closeDrawer();const current=drawerId,at=epoch;drawer('notices',statePanel('loading'));
  try{
    const data=await api('notifications/read',key?{key}:{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    if(!key){
      const rows=data.items.filter(item=>item.key!=='smart_study'&&Object.hasOwn(noticeLabels,item.key)).map(item=>managementRow(t(noticeLabels[item.key]),`data-notice-key="${item.key}"`,'bell',null,t(item.enabled?'hsk30On':'hsk30Off'))).join('');
      drawer('notices',`<div class="management-list">${rows}</div>`,btn('close','close'));return;
    }
    const template=data.template;
    managementDraft={type:'notice',noticeKey:key,template,texts:{...template.custom_texts},textLanguage:defaultContentLanguage};
    const smart=key==='smart_study',overview=smart&&data.smart;
    const onOff=value=>`<span class="pill ${value?'green':'gray'}">${esc(value==null?'—':t(value?'hsk30On':'hsk30Off'))}</span>`;
    let smartStatus='',smartFacts='';
    if(overview){
      const r=overview.rollout||{status:'waiting',stage:0,cohort_count:4};
      const total=Number(r.cohort_count)||4,stage=Number(r.stage)||0;
      const statusKey={waiting:'smartRolloutWaiting',active:'smartRolloutActive',paused:'smartRolloutPaused',complete:'smartRolloutComplete'}[r.status]||'smartRolloutPaused';
      const errorKey={runtime_exception:'smartRolloutErrorRuntime',tick_timeout:'smartRolloutErrorTimeout',provider_unknown:'smartRolloutErrorProviderUnknown',provider_failure:'smartRolloutErrorProviderFailure',native_unknown:'smartRolloutErrorNativeUnknown',monitor_stale:'smartRolloutErrorMonitorStale'}[r.error_code];
      const tone=r.status==='active'||r.status==='complete'?'green':r.status==='paused'?(errorKey?'red':'amber'):'gray';
      const line=r.status==='paused'&&errorKey?`<span class="smart-status-line is-error">${esc(t(errorKey))}</span>`
        :r.status==='active'&&r.next_stage_at?`<span class="smart-status-line">${esc(t('smartRolloutNext'))} · ${esc(date(r.next_stage_at))}</span>`:'';
      const segments=Array.from({length:total},(_,i)=>`<span class="${i<stage?'on':''}"></span>`).join('');
      smartStatus=`<section class="smart-status tone-${tone}"><div class="smart-status-head"><span>${esc(t('smartRolloutStage'))}</span><strong>${stage}/${total}</strong></div><div class="smart-stages" aria-hidden="true">${segments}</div><div class="smart-status-meta"><span class="pill ${tone}">${esc(t(statusKey))}</span>${line}</div><p class="source-note">${esc(t('smartRolloutHint'))}</p></section>`;
      const metric=(label,value)=>`<div class="mini-metric"><div class="label">${esc(t(label))}</div><div class="num">${esc(value??'—')}</div></div>`;
      smartFacts=`<div class="smart-facts"><div class="stat-info-row"><span>${esc(t('smartAndroidService'))}</span>${onOff(overview.android_ready)}</div><div class="stat-info-row"><span>${esc(t('smartTelegramService'))}</span>${onOff(overview.telegram_ready)}</div><div class="stat-info-row"><span>${esc(t('smartReviewedRoutes'))}</span><strong>${esc(overview.current_reviews??'—')}</strong></div></div>`
        +`<div class="smart-results-head"><span>${esc(t('smartResults'))} · ${esc(overview.month)}</span>${overview.observation_enabled?'':`<span class="pill gray">${esc(t('smartObservationOff'))}</span>`}</div>`
        +`<div class="smart-results">${metric('smartStudyDays',overview.counts.study_day_after_attempt)}${metric('smartContactReturns',overview.counts.contact_study_24h)}${metric('smartStudyUnits',overview.counts.study_unit_24h)}</div>`
        +smartSituations(overview.situations);
    }
    const stateField=boolSelect('noticeEnabled',smart?'smartPermission':'noticeState',template.enabled);
    const textField=`<div class="form-field"><label class="screen-reader" for="noticeLanguage">${esc(t('language'))}</label>${segmentedSelect('noticeLanguage',['uz','ru','tj'].map(lang=>[lang,lang.toUpperCase()]),defaultContentLanguage,'is-chips')}</div><div class="form-field"><label for="noticeText">${esc(t('noticeText'))}</label><textarea class="input setting-value" id="noticeText" maxlength="${template.text_max}">${esc(template.custom_texts[defaultContentLanguage])}</textarea></div><p class="source-note">${esc(t('noticePlaceholders'))}: ${template.placeholders.map(esc).join(' ')}</p><p class="source-note">${esc(t(smart?'smartLibraryHint':'noticeDefaultHint'))}</p>`;
    // Penpot «Эслатма шаблони»: text first, the state below it. Smart Reminder
    // keeps its rollout status and permission on top.
    const body=(smart?smartStatus+stateField+`<p class="source-note">${esc(t('smartPermissionHint'))}</p>`+smartFacts+textField:textField+stateField)+`<p id="noticeValidation" class="alert" role="alert" hidden></p>`;
    drawer(noticeLabels[key],`<form id="managementForm">${body}</form>`,btn('saveChanges','managementPrepare','primary'));
    $('noticeText').placeholder=smart?'':template.defaults[defaultContentLanguage];
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer('notices',statePanel(errorKey(error)),btn('close','close')+btn('readCurrent','noticeList'));}
}
function updateNoticeLanguage(){
  const draft=managementDraft,next=$('noticeLanguage')?.value;
  if(draft?.type!=='notice'||!['uz','ru','tj'].includes(next))return;
  draft.texts[draft.textLanguage]=$('noticeText').value;draft.textLanguage=next;
  $('noticeText').value=draft.texts[next];$('noticeText').placeholder=draft.noticeKey==='smart_study'?'':draft.template.defaults[next];updateEditorSaveEnabled();
}

const ledgerTypeLabels={profit:'ledgerProfit',expense:'ledgerExpense'};
function ledgerStatus(row){
  if(row.source==='subscription_profit')return 'ledgerProviderReadOnly';
  if(row.corrected)return 'ledgerOriginalKept';
  if(row.reversal)return 'ledgerReversalEntry';
  return row.can_correct?'':'ledgerReadOnly';
}
function ledgerRowButton(row){
  const status=ledgerStatus(row),tone=row.transaction_type==='expense'?'is-expense':'is-income';
  return `<button type="button" class="link-card ledger-entry" data-ledger-entry="${Number(row.id)}"><span><strong>${esc(t(ledgerTypeLabels[row.transaction_type]))} · <b class="${tone}">${esc(row.amount==null?'—':money(Number(row.amount),row.currency))}</b>${status?` <span class="pill gray">${esc(t(status))}</span>`:''}</strong>
    <small>${esc(dateOnly(row.created_at))} · ${esc(row.note)}${row.note_truncated?'…':''}</small></span>${icon('chevron')}</button>`;
}
function ledgerAmountMinor(raw){
  if(!/^(?:0|[1-9][0-9]{0,6})(?:\.[0-9]{1,2})?$/.test(raw||''))return null;
  const [whole,fraction='']=raw.split('.'),minor=Number(whole)*100+Number(fraction.padEnd(2,'0'));
  return minor>=1&&minor<=100000000?minor:null;
}
// §9.3 (owner 2026-12-21): expense categories and the non-cash owner time entry.
const LEDGER_CATEGORIES=[['fixed','ledgerCategoryFixed'],['variable','ledgerCategoryVariable'],['acquisition','ledgerCategoryAcquisition'],['investment','ledgerCategoryInvestment']];
function recentMondays(count=8){
  const day=new Date();day.setUTCHours(0,0,0,0);day.setUTCDate(day.getUTCDate()-((day.getUTCDay()+6)%7));
  return Array.from({length:count},(_,index)=>new Date(day.getTime()-index*7*86400000).toISOString().slice(0,10));
}
function ownerTimeEditor(){
  closeDrawer();managementDraft={type:'portfolio_time'};
  const weeks=recentMondays().map(day=>`<option value="${day}">${esc(dateOnly(day+'T00:00:00Z'))}</option>`).join('');
  const body=`<p class="source-note">${esc(t('ownerTimeHint'))}</p><div class="form-field"><label for="ownerTimeWeek">${esc(t('ownerTimeWeek'))}</label><select class="input" id="ownerTimeWeek">${weeks}</select></div>
    <div class="form-field"><label for="ownerTimeHours">${esc(t('ownerTimeHours'))}</label><input class="input" id="ownerTimeHours" type="number" min="0.25" max="168" step="0.25" inputmode="decimal" required></div>
    <div class="form-field"><label for="ownerTimeValue">${esc(t('ownerTimeValue'))}</label><input class="input" id="ownerTimeValue" type="number" min="0.01" max="1000000" step="0.01" inputmode="decimal"></div>
    <div class="form-field"><label for="ownerTimeCurrency">${esc(t('ledgerCurrency'))}</label><select class="input" id="ownerTimeCurrency">${['TJS','USD','CNY'].map(code=>`<option>${code}</option>`).join('')}</select></div>`;
  drawer('addOwnerTime',`<form id="managementForm">${body}</form>`,btn('saveChanges','managementPrepare','primary'));
}
function ownerTimeValues(){
  const hours=Math.round(Number($('ownerTimeHours')?.value)*100),week=$('ownerTimeWeek')?.value;
  if(!Number.isInteger(hours)||hours<1||hours>16800||!recentMondays().includes(week))return null;
  const raw=$('ownerTimeValue')?.value.trim();
  if(!raw)return {kind:'owner_time',week_start:week,hours_centi:hours};
  const value=ledgerAmountMinor(raw),currency=$('ownerTimeCurrency')?.value;
  if(value===null||!['USD','TJS','CNY'].includes(currency))return null;
  return {kind:'owner_time',week_start:week,hours_centi:hours,hourly_minor:value,currency};
}
function ledgerEditValues(){
  const amount=ledgerAmountMinor($('portfolioAmount')?.value.trim()),currency=$('portfolioCurrency')?.value,
    type=$('portfolioType')?.value,note=$('portfolioNote')?.value.trim();
  if(amount===null||!['USD','TJS','CNY'].includes(currency)||!Object.hasOwn(ledgerTypeLabels,type)||!note||note.length<2||note.length>300)return null;
  if(type!=='expense')return {transaction_type:type,amount_minor:amount,currency,note};
  const category=$('portfolioCategory')?.value;
  if(!LEDGER_CATEGORIES.some(([key])=>key===category))return null;
  return {transaction_type:type,amount_minor:amount,currency,note,category};
}
function ledgerEditFields(row=null){
  const currencies=['USD','TJS','CNY'],initial=String(row?.currency||'USD').toUpperCase();
  const amount=String(row?.amount??'');
  const canonical=ledgerAmountMinor(amount)!==null?amount:'';
  const note=row?.note_truncated?'':row?.note||'';
  return `<div class="form-field"><label for="portfolioType">${esc(t('ledgerType'))}</label>${segmentedSelect('portfolioType',Object.entries(ledgerTypeLabels).map(([key,label])=>[key,t(label)]),row?.transaction_type||'profit','is-solid')}</div>
    <div class="management-form-pair"><div class="form-field"><label for="portfolioAmount">${esc(t('amount'))}</label><input class="input" id="portfolioAmount" type="number" inputmode="decimal" min="0.01" max="1000000" step="0.01" value="${esc(canonical)}" required></div>
    <div class="form-field"><label for="portfolioCurrency">${esc(t('ledgerCurrency'))}</label><select class="input" id="portfolioCurrency">
      ${!currencies.includes(initial)?'<option value="" selected>—</option>':''}${currencies.map(code=>`<option ${initial===code?'selected':''}>${code}</option>`).join('')}</select></div></div>
    <div class="form-field" id="portfolioCategoryField" ${(row?.transaction_type||'profit')==='expense'?'':'hidden'}><label for="portfolioCategory">${esc(t('ledgerCategory'))}</label><select class="input" id="portfolioCategory" ${(row?.transaction_type||'profit')==='expense'?'required':''}><option value="" ${row?.category?'':'selected'}>${esc(t('ledgerCategoryChoose'))}</option>${LEDGER_CATEGORIES.map(([key,label])=>`<option value="${key}" ${row?.category===key?'selected':''}>${esc(t(label))}</option>`).join('')}</select></div>
    <div class="form-field"><label for="portfolioNote">${esc(t('ledgerNote'))}</label><textarea class="input setting-value" id="portfolioNote" minlength="2" maxlength="300" required>${esc(note)}</textarea></div>`;
}
function ledgerAdjustment(sync=false){
  const d=managementDraft,kind=$('ledgerOperation')?.value;
  if(d?.type!=='portfolio_adjustment'||!['correct','reverse'].includes(kind))return null;
  const reverse=kind==='reverse',fields=$('ledgerReplacement');
  if(sync&&fields){fields.disabled=reverse;fields.hidden=reverse;$('ledgerReverseHint').hidden=!reverse;}
  const replacement=reverse?null:ledgerEditValues();
  if(!reverse&&!replacement)return null;
  return {transaction_id:d.ledgerId,kind,replacement};
}
async function ledgerEntry(id){
  if(!state.actor||!Number.isSafeInteger(id)||id<=0)return;
  closeDrawer();const current=drawerId,at=epoch;
  drawer('ledgerEntryTitle',statePanel('loading'));
  try{
    const data=await api('portfolio/read',{transaction_id:id});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const row=data.transaction;
    if(row?.id!==id||typeof row.can_correct!=='boolean'||!/^[0-9a-f]{64}$/.test(row.revision_hash||''))throw Error('invalid_ledger_detail');
    const provider=row.source==='subscription_profit',usdValue=row.amount_usd==null?'—':money(Number(row.amount_usd),'USD');
    const summary=`<div class="value-block"><small>${esc(t(provider?'ledgerProvider':'ledgerOriginal'))}</small><strong>#${esc(row.id)} · ${esc(row.amount==null?'—':money(Number(row.amount),row.currency))}</strong><small>${esc(t(ledgerTypeLabels[row.transaction_type]))} · ${esc(dateOnly(row.created_at))} · ${esc(usdValue)}</small></div><div class="value-block"><small>${esc(t('ledgerNote'))}</small><strong>${esc((row.note||'—')+(row.note_truncated?'…':''))}</strong></div>`;
    if(!row.can_correct){
      drawer(provider?'ledgerProviderTitle':'ledgerEntryTitle',summary+`<p class="source-note" id="ledgerEntryState">${esc(t(ledgerStatus(row)||'ledgerReadOnly'))}</p>`,'','sheet-drawer');return;
    }
    managementDraft={type:'portfolio_adjustment',ledgerId:id,revisionHash:row.revision_hash,effectiveAt:row.created_at};
    // Penpot «Тузатиш ёзуви»: correction is the sheet itself; «Ёзувни бекор
    // қилиш» is its second button and turns it into the reversal sheet.
    drawer('ledgerCorrectTitle',summary+`<form id="managementForm" class="ledger-edit">
      <select class="screen-reader" id="ledgerOperation" tabindex="-1" aria-label="${esc(t('operation'))}">
        <option value="correct">${esc(t('ledgerCorrect'))}</option><option value="reverse">${esc(t('ledgerReverse'))}</option></select>
      <fieldset id="ledgerReplacement">${ledgerEditFields(row)}<p class="source-note">${esc(t('ledgerKeepDateHint'))}</p></fieldset>
      <p class="source-note" id="ledgerReverseHint" hidden>${esc(t('ledgerReverseHint'))}</p></form>`,`<button type="button" class="btn danger" data-ledger-reverse>${esc(t('ledgerReverseTitle'))}</button>`+btn('saveChanges','managementPrepare','primary'),'sheet-drawer ledger-drawer');
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer('ledgerEntryTitle',statePanel(errorKey(error)),
    `<button class="btn primary" data-ledger-entry="${id}">${esc(t('retry'))}</button>`);}
}

async function portfolioHistory(before=null){
  closeDrawer();const current=drawerId,at=epoch;drawer('ledger',statePanel('loading'));
  try{
    const data=await api('portfolio/read',{include_read_only:true,...(before?{before_id:before}:{})});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const rows=data.items.map(ledgerRowButton).join('');
    drawer('ledger',`<p class="source-note">${esc(t('ledgerRateHint'))}</p>`+(rows||statePanel('empty'))+(data.next_before_id?`<button class="btn" data-portfolio-next="${data.next_before_id}">${esc(t('next'))}</button>`:''),btn('close','close')+btn('newLedgerEntry','portfolioEditor','primary'));
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer('ledger',statePanel(errorKey(error)),btn('close','close')+btn('readCurrent','portfolioHistory'));}
}
function portfolioEditor(){
  closeDrawer();managementDraft={type:'portfolio'};
  const body=`${ledgerEditFields()}<p class="source-note">${esc(t('ledgerHint'))}</p>`;
  drawer('newLedgerEntry',`<form id="managementForm">${body}</form>`,btn('saveChanges','managementPrepare','primary'),'sheet-drawer');
}
async function channelEditor(kind,before=null){
  if(!['mode','list','add'].includes(kind))return;
  closeDrawer();const current=drawerId,at=epoch;
  drawer('requiredChannels',statePanel('loading'));
  try{
    const data=kind==='add'?null:await api('channels/read',before?{before_id:before}:{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    managementDraft={type:'channel',kind,data};
    if(kind==='list'){
      const rows=data.items.map(row=>managementRow(row.title,`data-channel-id="${Number(row.id)}"`,'link',null,row.chat_id)).join('');
      const next=data.next_before_id?`<button class="btn" data-channels-next="${data.next_before_id}">${esc(t('next'))}</button>`:'';
      drawer('requiredChannels',`<div class="stat-info-row channel-check"><span>${esc(t('channelCheck'))}</span><strong>${esc(t(data.enabled?'hsk30On':'hsk30Off'))}</strong></div>`+(rows?`<div class="management-list">${rows}</div>`:`<p class="source-note">${esc(t('channelsEmpty'))}</p>`)+next,btn('close','close')+`<button class="btn primary" data-channels-kind="add">${esc(t('addChannel'))}</button>`);
      return;
    }
    const field=(id,label,max,type='text',required=true)=>`<div class="form-field"><label for="${id}">${esc(t(label))}</label><input class="input" type="${type}" id="${id}" maxlength="${max}" ${required?'required':''}></div>`;
    const body=kind==='mode'?boolSelect('channelEnabled','channelMode',data.enabled):field('channelTitle','channelName',180)+field('channelChat','channelChatId',40)+field('channelInvite','channelInvite',300,'url',false);
    drawer(kind==='mode'?'channelMode':'addChannel',`<form id="managementForm">${body}</form>`,btn('saveChanges','managementPrepare','primary'));
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer('requiredChannels',statePanel(errorKey(error)),btn('close','close')+managementReread({type:'channel',kind}));}
}
function editChannel(id){
  const row=managementDraft?.data?.items?.find(row=>row.id===id);
  if(managementDraft?.type!=='channel'||!row)return;
  managementDraft={...managementDraft,kind:'state',channelId:id,current:row};
  const body=profileFields([['channelChatId',row.chat_id],['name',row.title]])+`<div class="form-field"><label for="channelOperation">${esc(t('operation'))}</label><select class="input" id="channelOperation"><option value="state">${esc(t('changeStatus'))}</option><option value="delete">${esc(t('deleteItem'))}</option></select></div><div id="channelActiveField">${boolSelect('channelActive','status',row.is_active)}</div>`;
  drawer('requiredChannels',`<form id="managementForm">${body}</form>`,btn('saveChanges','managementPrepare','primary'));
}
function marketingFields(value){
  const yes=value=>t(value?'hsk30On':'hsk30Off');
  if(value.kind==='campaign_draft'){
    const fields=[];
    if(value.id)fields.push(['campaignId',value.id]);
    if(value.title)fields.push(['campaignTitle',value.title]);
    fields.push(['status',t(value.status==='paused_draft'?'campaignDraftStatus':'newCampaign')]);
    if(value.languages)fields.push(['targetLanguages',value.languages.map(language=>language.toUpperCase()).join(', ')]);
    if(value.track)fields.push(['campaignTrack',value.track==='hsk20'?'HSK 2.0':'HSK 3.0']);
    if(value.duration_hours)fields.push(['campaignDurationHours',value.duration_hours]);
    if(value.include_active_subscribers!==undefined)fields.push(['includeActiveSubscribers',t(value.include_active_subscribers?'hsk30On':'hsk30Off')]);
    if(value.texts)return profileFields(fields)+['uz','ru','tj'].map(language=>`<details class="profile-section notice-languages" ${language===defaultContentLanguage?'open':''}><summary>${language.toUpperCase()}</summary><p class="notice-preview">${esc(value.texts[language])}</p></details>`).join('');
    return profileFields(fields);
  }
  if(value.kind==='sales_experiment')return profileFields([['salesMode',t(salesModes[value.mode])],['salesPercent',value.treatment_percent+'%']]);
  if(value.kind==='premium_qr_offer')return profileFields([['status',yes(value.enabled)],...Object.entries(premiumQrLabels).map(([key,label])=>[label,value[key]]),
    ['premiumQrStates',Object.entries(premiumQrStates).filter(([key])=>value[key]).map(([,label])=>t(label)).join(', ')||'—']]);
  if(value.kind==='shop_milestones')return profileFields([['status',yes(value.enabled)],['milestoneStreak',(value.streak_days||[]).join(', ')||'—'],
    ['milestoneXp',(value.xp_totals||[]).join(', ')||'—'],['milestoneLevels',yes(value.level_completion)]]);
  if(value.kind==='limit_restore')return profileFields([['status',yes(value.enabled)],['limitRestoreCap',value.daily_cap],['limitRestoreSource',t(limitRestoreSources[value.source])],['limitRestoreRegion',t(limitRestoreRegions[value.region])],['courseAdPlatforms',courseAdTargetsText(value.clients)]]);
  if(value.kind==='shop_recommendations')return profileFields([['status',yes(value.enabled)],['shopRegion',t('shopRegionTJ')],['shopSourceLaklak',yes(value.laklak_enabled)],['shopSourceChina',yes(value.china_preorder_enabled)],
    ...Object.entries(shopPolicyLabels).map(([key,label])=>[label,value[key]])]);
  if(value.kind==='desktop_promo')return profileFields([['status',yes(value.enabled)],['dailyLimit',value.daily_limit],['requireProgress',yes(value.require_learning_progress)],
    ['promoPlacements',Object.entries(value.placements||{}).filter(([,enabled])=>enabled).map(([key])=>t(promoLabels[key])).join(', ')||'—'],
    ['platform',Object.entries(value.platforms||{}).filter(([,enabled])=>enabled).map(([key])=>promoLabels[key]).join(', ')||'—'],
    ['promoPlayUrl',value.android_play_url||t('notSet')],
    ['promoMedia',value.media_sha256?(value.media_name||t('mediaSelected')):t(value.clear_media?'notSet':value.has_media?'mediaAttached':'notSet')]]);
  if(value.deleted_id)return profileFields([['courseAdId',value.deleted_id],['status',t('deleted')]]);
  const fields=[['courseAdId',value.ad_id||value.id]];
  if(value.title)fields.push(['courseAdTitle',value.title]);
  if(value.media_name||value.media_type)fields.push(['courseAdMedia',value.media_name
    ?`${value.media_name} · ${Number(value.media_size||0).toLocaleString()} B`
    :t(value.media_type==='photo'?'courseAdPhoto':'courseAdVideo')]);
  fields.push([value.operation?'operation':'status',value.operation==='delete'?t('deleteItem'):value.operation==='replace_image'?t('courseAdReplaceImage'):value.operation==='replace_video'?t('courseAdReplaceVideo'):yes(value.is_active)]);
  return profileFields(fields);
}
// A two-way choice drawn as in Penpot; the native select stays the one value.
function segmentedSelect(id,options,value,look=''){
  return `<div class="segmented ${look}" data-segmented="${id}"><select id="${id}" class="input" tabindex="-1" aria-hidden="true">${options.map(([key,label])=>`<option value="${key}" ${key===value?'selected':''}>${esc(label)}</option>`).join('')}</select>${options.map(([key,label])=>`<button type="button" class="${key===value?'active':''}" aria-pressed="${key===value}" data-segment-value="${key}">${esc(label)}</button>`).join('')}</div>`;
}
function boolSelect(id,label,value){return `<div class="form-field"><label for="${id}">${esc(t(label))}</label>${segmentedSelect(id,[['true',t('hsk30On')],['false',t('hsk30Off')]],String(!!value),'is-chips')}</div>`;}
function syncSegmented(select){
  select.closest('[data-segmented]')?.querySelectorAll('[data-segment-value]').forEach(button=>{const on=button.dataset.segmentValue===select.value;button.classList.toggle('active',on);button.setAttribute('aria-pressed',String(on));button.disabled=select.disabled;});
}
// Penpot: one text field with UZ / RU / TJ tabs; every language stays in the form.
function langPanels(name,panel,className=''){
  return `<div class="segment-tabs" role="tablist" aria-label="${esc(t('language'))}">${['uz','ru','tj'].map(lang=>`<button type="button" role="tab" class="segment-tab ${lang===defaultContentLanguage?'active':''}" aria-selected="${lang===defaultContentLanguage}" data-lang-tab="${name}:${lang}">${lang.toUpperCase()}</button>`).join('')}</div>`
    +['uz','ru','tj'].map(lang=>`<div class="lang-panel ${className}" role="tabpanel" data-lang-panel="${name}:${lang}" ${lang===defaultContentLanguage?'':'hidden'}>${panel(lang)}</div>`).join('');
}
function showLangPanel(key){
  const name=key.split(':')[0];
  document.querySelectorAll(`[data-lang-tab^="${name}:"]`).forEach(tab=>{const on=tab.dataset.langTab===key;tab.classList.toggle('active',on);tab.setAttribute('aria-selected',String(on));});
  document.querySelectorAll(`[data-lang-panel^="${name}:"]`).forEach(panel=>{panel.hidden=panel.dataset.langPanel!==key;});
}
// The native file input keeps its id, focus and events; only its face is ours.
function filePick(id,label,accept,extra=''){
  return `<div class="file-pick"><input id="${id}" class="file-input" type="file" accept="${accept}" ${extra}><label class="btn soft" for="${id}">${esc(t(label))}</label></div>`;
}
const imageTypes='image/jpeg,image/png,image/webp';
const moreFields=(id,body,label='moreSettings')=>`<details class="select-disclosure" id="${id}"><summary>${esc(t(label))}</summary>${body}</details>`;
function courseAdTargetsText(targets){
  if(targets===null||targets===undefined)return t('courseAdPlatformsInherit');
  if(!Array.isArray(targets)||!targets.length)return t('courseAdPlatformsNone');
  const labels={miniapp:t('adPlacementMiniApp'),pwa:t('adPlacementPwa'),android:'Android'};
  return targets.map(key=>labels[key]||key).join(', ');
}
function courseAdTargetsPicker(modeId,checkAttr,targets){
  const custom=Array.isArray(targets);
  const selected=new Set(custom?targets:[]);
  const boxes=[['miniapp',t('adPlacementMiniApp')],['pwa',t('adPlacementPwa')],['android','Android']]
    .map(([key,label])=>`<label class="management-check"><input type="checkbox" ${checkAttr}="${key}" ${selected.has(key)?'checked':''}>${esc(label)}</label>`).join('');
  return `<div class="form-field"><label for="${modeId}">${esc(t('courseAdPlatforms'))}</label><select id="${modeId}" class="input"><option value="inherit" ${!custom?'selected':''}>${esc(t('courseAdPlatformsInherit'))}</option><option value="custom" ${custom?'selected':''}>${esc(t('courseAdPlatformsCustom'))}</option></select></div><fieldset class="form-field" id="${modeId}Checks" ${custom?'':'hidden'}><legend>${esc(t('platform'))}</legend>${boxes}<p class="form-hint">${esc(t('courseAdPlatformsHint'))}</p></fieldset>`;
}
function readCourseAdTargets(modeId,checkAttr){
  if($(modeId)?.value!=='custom')return null;
  return [...document.querySelectorAll(`[${checkAttr}]:checked`)].map(input=>input.getAttribute(checkAttr));
}
function courseAdCreateEditor(){
  closeDrawer();managementDraft={type:'marketing',kind:'course_ad_create',mediaFile:null};
  const select=(id,label,options)=>`<div class="form-field"><label for="${id}">${esc(t(label))}</label><select id="${id}" class="input">${options.map(([value,label])=>`<option value="${value}">${esc(['UZ','RU','TJ'].includes(label)?label:t(label))}</option>`).join('')}</select></div>`;
  const copies=['uz','ru','tj'].map(lang=>`<fieldset class="ad-copy" id="newAdCopy-${lang}"><legend>${lang.toUpperCase()}</legend><div class="form-field"><label for="newAdTitle-${lang}">${esc(t('courseAdTitle'))}</label><input id="newAdTitle-${lang}" class="input" maxlength="120" required placeholder="${esc(t('courseAdTitleHint'))}"></div><div class="form-field"><label for="newAdButton-${lang}">${esc(t('courseAdButton'))}</label><input id="newAdButton-${lang}" class="input" maxlength="64"></div></fieldset>`).join('');
  const body=`<div class="form-field"><label class="screen-reader" for="newAdLanguage">${esc(t('language'))}</label>${segmentedSelect('newAdLanguage',[['uz','UZ'],['ru','RU'],['tj','TJ'],['all','UZ / RU / TJ']],defaultContentLanguage,'is-chips')}</div>${copies}`
    +`<fieldset class="form-field"><legend>${esc(t('courseAdPlace'))}</legend>${[['screen_center','courseAdScreenCenter'],['lesson_end','courseAdLessonEnd'],['limit_restore','limitRestore']].map(([value,label])=>`<label class="management-check"><input type="checkbox" data-course-ad-placement="${value}" ${value==='screen_center'?'checked':''}>${esc(t(label))}</label>`).join('')}</fieldset>`
    +`<div class="form-field"><label class="screen-reader" for="newAdMediaType">${esc(t('courseAdMedia'))}</label>${segmentedSelect('newAdMediaType',[['photo',t('courseAdPhoto')],['video',t('courseAdVideo')]],'photo','is-chips')}</div>`
    +`<div class="media-field">${filePick('courseAdMediaFile','pickMedia',imageTypes)}<p class="form-hint" id="courseAdMediaHint">${esc(t('courseAdMediaHint'))}</p><div id="courseAdMediaPreview" aria-live="polite"></div><p class="alert" id="courseAdMediaValidation" role="alert" hidden></p></div>`
    +`<div class="form-field"><label for="newAdLink">${esc(t('courseAdLinkShort'))}</label><input id="newAdLink" type="text" class="input" maxlength="512" placeholder="https://…"></div>`
    +`<section class="panel scope-panel"><h3>${esc(t('courseAdScope'))}</h3>${courseAdTargetsPicker('newAdTargetMode','data-course-ad-new-target',null)}<p class="draft-note">${esc(t('courseAdDraft'))}</p></section>`
    +moreFields('newAdMore',select('newAdType','courseAdKind',Object.entries(courseAdTypeLabels))+`<div class="form-field"><label for="newAdDuration">${esc(t('durationSeconds'))}</label><input id="newAdDuration" type="number" class="input" min="5" max="120" step="1" value="7" required></div>`+boolSelect('newAdActive','status',false))
    +`<p class="alert" id="courseAdCreateValidation" role="alert" hidden>${esc(t('courseAdCreateValidation'))}</p>`;
  drawer('newCourseAd',`<form id="managementForm">${body}</form>`,btn('createItem','managementPrepare','primary'));
  updateCourseAdCreateLanguage();
}
function updateCourseAdCreateLanguage(){
  if(managementDraft?.kind!=='course_ad_create')return;
  const selected=$('newAdLanguage').value;
  for(const lang of ['uz','ru','tj']){
    const active=selected==='all'||selected===lang,section=$('newAdCopy-'+lang);
    section.hidden=!active;section.classList.toggle('is-single',selected!=='all');
    for(const input of section.querySelectorAll('input'))input.disabled=!active;
  }
}
function updateCourseAdCreateMedia(){
  if(managementDraft?.kind!=='course_ad_create')return;
  const video=$('newAdMediaType').value==='video',input=$('courseAdMediaFile');
  input.value='';input.accept=video?'video/mp4,video/quicktime,video/webm,video/x-m4v':'image/jpeg,image/png,image/webp';
  $('courseAdMediaHint').textContent=t(video?'courseAdVideoHint':'courseAdMediaHint');
  managementDraft={...managementDraft,mediaFile:null};releaseManagementMediaPreview();
  $('courseAdMediaPreview').innerHTML='';$('courseAdMediaValidation').hidden=true;
}
const campaignButtonLabels={subscription:'campaignButtonSubscription',partner:'partners',course:'course',reminder:'campaignButtonReminder',help:'campaignButtonHelp',contact:'helpContact',profile:'userProfile',url:'campaignButtonUrl'};
function campaignMediaFields(){
  return `<div class="media-field" id="campaignMediaSection">${filePick('campaignMediaFile','addMedia',imageTypes+',video/mp4,video/quicktime,video/webm,video/x-m4v')}<p class="form-hint">${esc(t('campaignMediaHint'))}</p><p class="source-note" id="campaignMediaStatus" role="status"></p><div id="campaignMediaPreview"></div><button type="button" class="btn" data-action="campaignMediaClear" id="campaignMediaClear" hidden>${esc(t('campaignMediaClear'))}</button><p class="alert" id="campaignMediaValidation" role="alert" hidden></p></div>`;
}
function updateCampaignMediaButton(){updateEditorSaveEnabled();}
function clearCampaignMedia(){
  if(!['campaign_draft','release_create'].includes(managementDraft?.kind)||signing||managementPreparing)return;
  campaignMediaUpload?.control.abort();campaignMediaUpload=null;
  Object.assign(managementDraft,{campaignMediaFile:null,assetId:null,assetHash:null,assetUploading:false});
  if($('campaignMediaFile'))$('campaignMediaFile').value='';
  releaseManagementMediaPreview();
  if($('campaignMediaPreview'))$('campaignMediaPreview').innerHTML='';
  if($('campaignMediaStatus'))$('campaignMediaStatus').textContent='';
  if($('campaignMediaClear'))$('campaignMediaClear').hidden=true;
  if($('campaignMediaValidation'))$('campaignMediaValidation').hidden=true;
  for(const lang of ['uz','ru','tj']){const input=$((managementDraft.kind==='release_create'?'releaseText-':'campaignText-')+lang);if(input)input.maxLength=3500;}
  updateCampaignMediaButton();
}
async function stageCampaignMedia(file){
  if(!['campaign_draft','release_create'].includes(managementDraft?.kind)||signing||managementPreparing)return;
  campaignMediaUpload?.control.abort();campaignMediaUpload=null;
  const current=drawerId,at=epoch,draft=managementDraft;
  Object.assign(draft,{campaignMediaFile:file||null,assetId:null,assetHash:null,assetUploading:false});
  releaseManagementMediaPreview();$('campaignMediaPreview').innerHTML='';$('campaignMediaValidation').hidden=true;
  if(!file){clearCampaignMedia();return;}
  $('campaignMediaClear').hidden=false;
  const video=file.type.startsWith('video/'),types=['image/jpeg','image/png','image/webp','video/mp4','video/quicktime','video/webm','video/x-m4v'];
  if(!types.includes(file.type)||file.size<1||file.size>(video?25:2)*1024*1024){$('campaignMediaValidation').textContent=t('campaignMediaInvalid');$('campaignMediaValidation').hidden=false;updateCampaignMediaButton();return;}
  draft.assetUploading=true;updateCampaignMediaButton();
  $('campaignMediaStatus').textContent=t('campaignMediaUploading');
  const upload={control:new AbortController()};campaignMediaUpload=upload;
  try{
    const sourceHash=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
    if(current!==drawerId||at!==epoch||campaignMediaUpload!==upload)return;
    const result=await api('campaign-assets',null,{rawBody:file,timeoutMs:150000,requestSignal:upload.control.signal});
    if(current!==drawerId||at!==epoch||campaignMediaUpload!==upload||!state.actor)return;
    const hash=[...new Uint8Array(sourceHash)].map(byte=>byte.toString(16).padStart(2,'0')).join('');
    if(result.content_hash!==hash||result.byte_count!==file.size||!result.asset_id||!result.asset_hash)throw Error('invalid_asset');
    Object.assign(draft,{assetId:result.asset_id,assetHash:result.asset_hash});
    managementMediaPreviewUrl=URL.createObjectURL(file);
    $('campaignMediaPreview').innerHTML=video?`<figure class="management-media-preview"><video controls playsinline preload="metadata" src="${managementMediaPreviewUrl}"></video></figure>`:`<figure class="management-media-preview"><img src="${managementMediaPreviewUrl}" alt="${esc(t('courseAdMedia'))}"></figure>`;
    $('campaignMediaStatus').textContent=t('campaignMediaReady');
    for(const lang of ['uz','ru','tj'])$((draft.kind==='release_create'?'releaseText-':'campaignText-')+lang).maxLength=1024;
  }catch(error){
    if(current===drawerId&&at===epoch&&campaignMediaUpload===upload&&state.actor){$('campaignMediaStatus').textContent='';$('campaignMediaValidation').textContent=t('campaignMediaInvalid');$('campaignMediaValidation').hidden=false;$('campaignMediaFile').value='';}
  }finally{
    if(current===drawerId&&at===epoch&&campaignMediaUpload===upload){campaignMediaUpload=null;draft.assetUploading=false;updateCampaignMediaButton();}
  }
}
function campaignButtonFields(){
  const select=campaignSelect('campaignButtonAction','campaignButton',[['','campaignButtonNone'],...Object.entries(campaignButtonLabels)]);
  const labels=['uz','ru','tj'].map(lang=>`<div class="form-field"><label for="campaignButtonLabel-${lang}">${lang.toUpperCase()} · ${esc(t('courseAdButton'))}</label><input class="input" id="campaignButtonLabel-${lang}" maxlength="64" disabled></div>`).join('');
  return `<div id="campaignButtonSection">${select}<div id="campaignButtonSettings" hidden><div class="form-field" id="campaignButtonUrlField" hidden><label for="campaignButtonUrl">${esc(t('courseAdLink'))}</label><input class="input" id="campaignButtonUrl" maxlength="512" placeholder="https://…" disabled></div><label class="management-check"><input type="checkbox" id="campaignButtonCustom">${esc(t('campaignButtonCustom'))}</label><div id="campaignButtonLabels" hidden>${labels}</div><p class="source-note">${esc(t('campaignButtonHint'))}</p></div></div>`;
}
function updateCampaignButtonFields(){
  if(managementDraft?.kind!=='campaign_draft'||!$('campaignButtonAction'))return;
  const action=$('campaignButtonAction').value,enabled=Boolean(action),custom=enabled&&$('campaignButtonCustom').checked,url=action==='url';
  $('campaignButtonSettings').hidden=!enabled;$('campaignButtonUrlField').hidden=!url;
  $('campaignButtonUrl').disabled=!url;$('campaignButtonUrl').required=url;
  $('campaignButtonLabels').hidden=!custom;
  for(const lang of ['uz','ru','tj']){const input=$('campaignButtonLabel-'+lang);input.disabled=!custom;input.required=custom;}
}
function campaignButtonChange(){
  const action=$('campaignButtonAction').value;
  return action?{action,url:action==='url'?$('campaignButtonUrl').value:null,labels:$('campaignButtonCustom').checked?Object.fromEntries(['uz','ru','tj'].map(lang=>[lang,$('campaignButtonLabel-'+lang).value])):null}:null;
}
function campaignButtonPreview(row,lang){
  const button=row.buttons?.[lang]?.inline_keyboard?.[0]?.[0];
  if(!button)return '';
  const target=button.url||button.web_app?.url||t(campaignButtonLabels[row.button?.action]);
  return `<div class="notice-preview"><strong>${esc(t('campaignButton'))}: ${esc(button.text)}</strong><p class="source-note">${esc(target)}</p></div>`;
}
const campaignLabels={ad:'adCampaigns',release:'releaseCampaigns',discount:'discountCampaigns'};
const campaignFeatureLabels={general:'all',qa:'questionAnswer',image:'releaseFeatureImage',course:'course',profile:'userProfile',subscription:'subscriptionPrices',android_subscription:'releaseFeatureAndroid'};
function campaignSelect(id,label,options,selected=''){
  return `<div class="form-field"><label for="${id}">${esc(t(label))}</label><select class="input" id="${id}">${options.map(([value,text])=>`<option value="${esc(value)}" ${value===selected?'selected':''}>${esc(t(text))}</option>`).join('')}</select></div>`;
}
function campaignFields(row){
  const fields=[['campaignId',row.id],['campaignTitle',row.title],['status',t(({active:'hsk30On',paused:'campaignDraftStatus',sending:'messageRunning',sent:'messageComplete',stopped:'messageClosed',scheduled:'messageReady'})[row.status]||'unavailable')]];
  if(row.ends_at)fields.push(['campaignExpiry',date(row.ends_at)]);
  if(row.media_type&&row.media_type!=='text')fields.push(['courseAdMedia',t(row.media_type==='photo'?'courseAdPhoto':'courseAdVideo')]);
  if(row.percent)fields.push(['discount',row.percent+'%']);
  if(row.target_user_id)fields.push(['account',row.target_user_id]);
  if(row.quota_total)fields.push(['discountQuota',row.quota_total]);
  if(row.repeat_interval_days)fields.push(['discountRepeatDays',row.repeat_interval_days]);
  if(row.sent_count!==undefined)fields.push(['messageAttempted',row.sent_count],['messageUncertain',row.failed_count]);
  const copies=row.texts?['uz','ru','tj'].map(lang=>`<details class="profile-section notice-languages" ${lang===defaultContentLanguage?'open':''}><summary>${lang.toUpperCase()}</summary><p class="notice-preview">${esc(row.texts[lang])}</p>${campaignButtonPreview(row,lang)}</details>`).join(''):row.copies?['uz','ru','tj'].map(lang=>`<details class="profile-section notice-languages" ${lang===defaultContentLanguage?'open':''}><summary>${lang.toUpperCase()}</summary><strong>${esc(row.copies[lang].title)}</strong><p class="notice-preview">${esc(row.copies[lang].reason)}</p></details>`).join(''):'';
  return profileFields(fields)+copies;
}
async function campaignList(kind,before=null){
  if(!Object.hasOwn(campaignLabels,kind))return;
  closeDrawer();const current=drawerId,at=epoch;drawer(campaignLabels[kind],statePanel('loading'));
  try{
    const data=await api('campaigns/read',{kind,...(before?{before_id:before}:{})});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    if(!Array.isArray(data.items)||data.items.length>30)throw Error('invalid_campaigns');
    const rows=data.items.map(row=>managementRow(row.title,`data-campaign-detail="${Number(row.id)}" data-campaign-kind="${kind}"`,'mega',null,'#'+row.id)).join('');
    const next=data.next_before_id?`<button class="btn" data-campaign-list="${kind}" data-before="${Number(data.next_before_id)}">${esc(t('next'))}</button>`:'';
    const create=kind==='ad'?`<button class="btn primary" data-marketing-kind="campaign_draft">${esc(t('createCampaign'))}</button>`:`<button class="btn primary" data-campaign-create="${kind}">${esc(t(kind==='release'?'newReleaseCampaign':'newDiscountCampaign'))}</button>`;
    drawer(campaignLabels[kind],(rows?`<div class="management-list">${rows}</div>`:statePanel('empty'))+next,btn('close','close')+create);
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer(campaignLabels[kind],statePanel(errorKey(error)),btn('close','close'));}
}
async function campaignDetail(kind,id){
  if(!Object.hasOwn(campaignLabels,kind))return;
  closeDrawer();const current=drawerId,at=epoch;drawer(campaignLabels[kind],statePanel('loading'));
  try{
    const data=await api('campaigns/read',{kind,campaign_id:id});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const row=data.campaign;
    if(row.id!==id||row.kind!==kind)throw Error('invalid_campaign');
    const editable=kind==='ad'&&row.can_send||kind==='discount'&&(row.can_activate||row.is_active);
    managementDraft=editable?{type:'campaign',kind:kind==='ad'?'ad_send':'discount_state',campaignKind:kind,campaignId:id,current:row}:null;
    const selection=kind==='discount'&&editable?(row.can_send?campaignSelect('discountOperation','operation',[['state','changeStatus'],['send','sendMessage']],'send'):'')+`<div id="discountStateFields" ${row.can_send?'hidden':''}>`+campaignSelect('campaignActive','status',row.can_activate||row.is_active?[['false','hsk30Off'],['true','hsk30On']]:[['false','hsk30Off']],String(row.is_active))+'</div>':'';
    const hint=kind==='ad'?`<p class="source-note">${esc(t(row.can_send?'campaignSendHint':'campaignReadOnly'))}</p>`:kind==='discount'?`<p class="source-note">${esc(t(row.can_send?'discountSendHint':'discountNoNotificationHint'))}</p>`:'';
    const qrMethods=kind==='discount'?(row.payment_method==='visa'?[]:row.payment_method?[row.payment_method]:['alipay','wechat']):[];
    const qrPlans=row.plan_type?[row.plan_type]:['10_days','1_month'];
    const campaignQrs=qrMethods.flatMap(method=>qrPlans.map(plan=>
      '<button type="button" class="management-row" data-payment-qr-target="'+method+'-'+plan+'" data-qr-scope="admin_campaign" data-qr-campaign="'+row.id+'"><span class="management-row-icon">'+icon('credit')+'</span><strong>'+esc(method==='alipay'?'Alipay':'WeChat')+' · '+esc(t(plan))+' · '+esc(t('paymentQrTitle'))+'</strong>'+icon('chevron')+'</button>'
    )).join('');
    const qrUpload=campaignQrs?'<div class="management-list">'+campaignQrs+'</div>':'';
    drawer(campaignLabels[kind],`<form id="managementForm">${campaignFields(row)}${hint}${qrUpload}${selection}${kind==='ad'&&editable?campaignScheduleFields():''}<p class="alert" id="campaignCommandValidation" role="alert" hidden></p></form>`,btn('close','close')+(editable?btn('saveChanges','managementPrepare','primary'):''));
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer(campaignLabels[kind],statePanel(errorKey(error)),btn('close','close'));}
}
function campaignScheduleFields(){
  return `<div class="form-field"><label for="campaignSendWhen">${esc(t('campaignSendAt'))}</label><select class="input" id="campaignSendWhen"><option value="now">${esc(t('sendNow'))}</option><option value="later">${esc(t('sendLater'))}</option></select></div><div class="form-field" id="campaignSendAtField" hidden><label for="campaignSendAt">${esc(t('sendLaterTime'))}</label><input class="input" id="campaignSendAt" type="datetime-local" step="60"><p class="form-hint">${esc(t('campaignScheduleHint'))}</p></div>`;
}
function campaignSendTime(){
  const value=$('campaignSendAt')?.value;
  return value?new Date(value).toISOString():null;
}
function campaignCreate(kind,userId=null,options=null){
  if(!['release','discount'].includes(kind))return;
  closeDrawer();managementDraft={type:'campaign',kind:kind+'_create',campaignKind:kind};
  const input=(id,label,max,extra='')=>`<div class="form-field"><label for="${id}">${esc(t(label))}</label><input class="input" id="${id}" maxlength="${max}" ${extra}></div>`;
  let body='';
  if(kind==='release'){
    body=input('releaseTitle','campaignTitle',120,`required placeholder="${esc(t('campaignTitleHint'))}"`);
    body+=langPanels('release',lang=>`<div class="form-field"><label for="releaseText-${lang}">${esc(t('campaignCopy'))}</label><textarea class="input setting-value" id="releaseText-${lang}" maxlength="3500" rows="4" required placeholder="${esc(t('campaignCopyHint'))}"></textarea></div>`);
    body+=campaignMediaFields()+campaignScheduleFields();
    body+=moreFields('releaseMore',campaignSelect('releaseFeature','releaseFeature',Object.entries(campaignFeatureLabels))
      +`<fieldset class="form-field"><legend>${esc(t('targetLanguages'))}</legend><div class="check-row">${['uz','ru','tj'].map(lang=>`<label class="management-check"><input type="checkbox" data-release-language="${lang}" checked>${lang.toUpperCase()}</label>`).join('')}</div></fieldset><div class="management-form-pair">${Object.entries(messageFilterConfig).map(([key,[label,options]])=>campaignSelect('releaseFilter-'+key,label,[['','all'],...options])).join('')}</div>`);
    body+=`<p class="source-note">${esc(t('releaseCampaignHint'))}</p>`;
  }else{
    // Penpot "Чегирма яратиш": Тури, Қиймати, Амал қилиш муддати, UZ/RU/TJ
    // text tabs and the three independent scopes; created paused, the notice
    // is a separate signed action. Other existing conditions stay one tap away.
    body=`<div class="form-field"><label for="discountKind">${esc(t('discountKindLabel'))}</label><select class="input" id="discountKind"><option value="general">${esc(t('discountKindGeneral'))}</option><option value="personal">${esc(t('discountKindPersonal'))}</option></select></div>`;
    body+=`<div id="discountTargetField" hidden>${input('discountTarget','discountTarget',12,'type="number" min="1" step="1"')}</div>`;
    body+=input('discountPercent','discountValueLabel',2,`type="number" min="1" max="90" step="1" required placeholder="${esc(t('discountValuePlaceholder'))}"`);
    body+=campaignSelect('discountHours','discountEndsLabel',[['24','discountEnds24h'],['72','discountEnds3d'],['168','discountEnds7d'],['336','discountEnds14d'],['720','discountEnds30d']],'24');
    body+=`<div class="segment-tabs" role="tablist" aria-label="${esc(t('language'))}">${['uz','ru','tj'].map(lang=>`<button type="button" role="tab" class="segment-tab ${lang===defaultContentLanguage?'active':''}" aria-selected="${lang===defaultContentLanguage}" data-discount-tab="${lang}">${lang.toUpperCase()}</button>`).join('')}</div>`;
    body+=['uz','ru','tj'].map(lang=>`<div class="form-field" data-discount-panel="${lang}" ${lang===defaultContentLanguage?'':'hidden'}><label for="discountText-${lang}">${esc(t('discountTextLabel'))}</label><textarea class="input setting-value" id="discountText-${lang}" maxlength="621" rows="4" required placeholder="${esc(t('discountTextPlaceholder'))}"></textarea></div>`).join('');
    body+=`<p class="form-hint">${esc(t('discountTextHint'))}</p>`;
    body+=discountScopeCard();
    body+=`<details class="select-disclosure" id="discountMore"><summary>${esc(t('discountMoreConditions'))}</summary><div class="management-form-pair" id="discountSegment">${campaignSelect('discountStatus','status',[['','all'],...messageFilterConfig.status[1]])}${campaignSelect('discountLanguage','language',[['','all'],['uz','UZ'],['ru','RU'],['tj','TJ']])}${campaignSelect('discountLevel','level',[['','all'],...messageFilterConfig.level[1]])}</div>`;
    body+=`<div class="management-form-pair">${campaignSelect('discountMethod','method',[['','all'],...messageFilterConfig.payment_method[1]])}${campaignSelect('discountPlan','plan',[['','all'],...messageFilterConfig.plan[1].filter(([plan])=>plan!=='3_months')])}${input('discountQuota','discountQuota',6,'type="number" min="1" max="100000" step="1"')}${input('discountRepeat','discountRepeatDays',3,'type="number" min="1" max="365" step="1"')}</div>`;
    body+=campaignSelect('campaignActive','status',[['false','hsk30Off'],['true','hsk30On']])+`</details>`;
  }
  body+='<p class="alert" id="campaignCommandValidation" role="alert" hidden></p>';
  drawer(kind==='release'?'newReleaseCampaign':'newDiscountCampaign',`<form id="managementForm">${body}</form>`,btn('saveChanges','managementPrepare','primary'));
  if(kind==='discount'&&Number.isSafeInteger(userId)&&userId>0&&$('discountTarget')){
    $('discountKind').value='personal';syncDiscountKind();
    $('discountTarget').value=String(userId);
  }
  // The existing checkout discount policy permits targeted offers for 10/30 days.
  if(kind==='discount'&&options&&['visa','alipay','wechat'].includes(options.method)&&['10_days','1_month'].includes(options.plan)){
    $('discountMethod').value=options.method;
    $('discountPlan').value=options.plan;
  }
}
// Penpot "Уч мустақил доира": each row opens its own toggles in place.
// Nothing selected keeps today's behaviour (NULL on the server).
const discountScopes=[['display','discountScopeDisplay','discountScopeDisplayEmpty'],
  ['notify','discountScopeNotify','discountScopeNotifyEmpty'],['checkout','discountScopeCheckout','discountScopeCheckoutEmpty']];
function discountScopeCard(){
  return `<section class="scope-card" aria-label="${esc(t('discountScopesTitle'))}">${discountScopes.map(([key,label,empty])=>{
    const options=key==='notify'?messageDestinationOptions():['pwa','android','telegram'];
    return `<details class="scope-row" data-scope-row="${key}"><summary><strong>${esc(t(label))}</strong><span class="scope-value${key==='checkout'?' amber':''}" data-scope-value="${key}">${esc(t(empty))}</span></summary><div class="toggle-chips">${options.map(item=>`<label class="toggle-chip"><input type="checkbox" id="discountScope-${key}-${item}" data-discount-scope="${key}" value="${item}"><span>${esc(t(messageDestinationLabels[item]))}</span></label>`).join('')}</div><p class="form-hint">${esc(t(label+'Hint'))}</p></details>`;
  }).join('')}</section>`;
}
function discountScopeValues(key){
  const values=[...document.querySelectorAll(`[data-discount-scope="${key}"]:checked`)].map(input=>input.value);
  return values.length?['telegram','pwa','android'].filter(item=>values.includes(item)):null;
}
function syncDiscountScopes(){
  for(const [key,,empty] of discountScopes){
    const values=discountScopeValues(key),cell=document.querySelector(`[data-scope-value="${key}"]`);
    if(!cell)continue;
    cell.textContent=values?values.map(item=>t(messageDestinationLabels[item])).join(', '):t(empty);
    cell.classList.toggle('amber',key==='checkout'&&!values);
  }
}
function syncDiscountKind(){
  const personal=$('discountKind')?.value==='personal';
  if($('discountTargetField'))$('discountTargetField').hidden=!personal;
  if($('discountTarget')){$('discountTarget').required=personal;if(!personal)$('discountTarget').value='';}
  if($('discountSegment'))$('discountSegment').hidden=personal;
}
function switchDiscountTab(lang){
  if(!['uz','ru','tj'].includes(lang))return;
  document.querySelectorAll('[data-discount-tab]').forEach(tab=>{const on=tab.dataset.discountTab===lang;
    tab.classList.toggle('active',on);tab.setAttribute('aria-selected',String(on));});
  document.querySelectorAll('[data-discount-panel]').forEach(panel=>panel.hidden=panel.dataset.discountPanel!==lang);
}
function discountCopies(){
  const copies={};
  for(const lang of ['uz','ru','tj']){
    const [first,...rest]=($('discountText-'+lang)?.value||'').trim().split('\n');
    const title=(first||'').trim(),reason=rest.join('\n').trim();
    if(!title||title.length>120||reason.length>500)return {invalid:lang};
    copies[lang]={title,reason};
  }
  return copies;
}
function campaignChange(draft){
  if(draft.kind==='ad_send')return {kind:draft.kind,campaign_id:draft.campaignId,send_at:campaignSendTime()};
  if(draft.kind==='discount_state'&&$('discountOperation')?.value==='send')return {kind:'discount_send',campaign_id:draft.campaignId};
  if(draft.kind==='discount_state')return {kind:draft.kind,campaign_id:draft.campaignId,is_active:$('campaignActive').value==='true'};
  if(draft.kind==='release_create'){
    const filters={languages:[...document.querySelectorAll('[data-release-language]:checked')].map(input=>input.dataset.releaseLanguage)};
    for(const key of Object.keys(messageFilterConfig))if($('releaseFilter-'+key).value)filters[key]=$('releaseFilter-'+key).value;
    return {kind:draft.kind,title:$('releaseTitle').value,texts:Object.fromEntries(['uz','ru','tj'].map(lang=>[lang,$('releaseText-'+lang).value])),feature_key:$('releaseFeature').value,filters,send_at:campaignSendTime(),asset_id:draft.assetId||null,asset_hash:draft.assetHash||null};
  }
  const target=$('discountKind')?.value==='personal'?Number($('discountTarget').value)||null:null;
  const copies=discountCopies();
  const scopes={display_clients:discountScopeValues('display'),notify_destinations:discountScopeValues('notify'),
    checkout_clients:discountScopeValues('checkout')};
  const validation=$('campaignCommandValidation');
  if(copies.invalid){switchDiscountTab(copies.invalid);validation.textContent=t('discountTextInvalid');validation.hidden=false;return null;}
  if(scopes.checkout_clients&&[scopes.display_clients,scopes.notify_destinations].some(list=>list&&list.some(item=>!scopes.checkout_clients.includes(item)))){
    validation.textContent=t('discountScopeConflict');validation.hidden=false;return null;
  }
  return {kind:draft.kind,copies,
    percent:Number($('discountPercent').value),duration_hours:Number($('discountHours').value),target_user_id:target,
    audience_status:target?null:$('discountStatus').value||null,audience_language:target?null:$('discountLanguage').value||null,audience_level:target?null:$('discountLevel').value||null,
    payment_method:$('discountMethod').value||null,plan_type:$('discountPlan').value||null,quota_total:Number($('discountQuota').value)||null,repeat_interval_days:Number($('discountRepeat').value)||null,is_active:$('campaignActive').value==='true',
    ...Object.fromEntries(Object.entries(scopes).filter(([,value])=>value))};
}
async function marketingEditor(kind,before=null){
  if(kind==='course_ad_create'){courseAdCreateEditor();return;}
  if(kind==='campaign_draft'){
    closeDrawer();managementDraft={type:'marketing',kind};
    const languages=['uz','ru','tj'].map(language=>`<label class="management-check"><input type="checkbox" data-campaign-language="${language}" checked>${language.toUpperCase()}</label>`).join('');
    const extra=`<fieldset class="form-field"><legend>${esc(t('targetLanguages'))}</legend><div class="check-row">${languages}</div></fieldset><div class="form-field"><label for="campaignDuration">${esc(t('campaignDurationHours'))}</label><input class="input" id="campaignDuration" type="number" min="1" max="720" step="1" value="24" required></div><label class="management-check"><input type="checkbox" id="campaignSubscribers">${esc(t('includeActiveSubscribers'))}</label>${campaignButtonFields()}`;
    const body=`<div class="form-field"><label for="campaignTitle">${esc(t('campaignTitle'))}</label><input class="input" id="campaignTitle" maxlength="120" required placeholder="${esc(t('campaignTitleHint'))}"></div>${langPanels('campaign',language=>`<div class="form-field"><label for="campaignText-${language}">${esc(t('campaignCopy'))}</label><textarea class="input setting-value" id="campaignText-${language}" maxlength="3500" rows="4" required placeholder="${esc(t('campaignCopyHint'))}"></textarea></div>`,'campaign-locale-copy')}${campaignMediaFields()}<div class="form-field"><label for="campaignTrack">${esc(t('campaignTrack'))}</label><select class="input" id="campaignTrack"><option value="">${esc(t('campaignTrackAll'))}</option><option value="hsk20">HSK 2.0</option><option value="hsk30">HSK 3.0</option></select></div>${moreFields('campaignMore',extra)}<p class="source-note campaign-paused-note">${esc(t('campaignPausedHint'))}</p><p class="alert" id="campaignValidation" hidden>${esc(t('campaignValidation'))}</p>`;
    drawer('createCampaign',`<form id="managementForm">${body}</form>`,btn('saveChanges','managementPrepare','primary'));
    updateCampaignButtonFields();
    return;
  }
  if(!Object.hasOwn(marketingLabels,kind))return;
  closeDrawer();const current=drawerId,at=epoch;
  drawer(marketingLabels[kind],statePanel('loading'));
  try{
    const data=await api('marketing/read',before?{before_id:before}:{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    managementDraft={type:'marketing',kind,data,mediaFile:null,clearMedia:false};
    if(kind==='course_ad'){
      const page=data.course_ads;
      if(!Array.isArray(page?.items)||page.items.length>30)throw Error('invalid_ads');
      const rows=page.items.map(ad=>managementRow(ad.title,`data-course-ad="${Number(ad.id)}"`,'mega',null,'#'+ad.id)).join('');
      drawer('courseAds',(rows?`<div class="management-list">${rows}</div>`:statePanel('empty'))+(page.next_before_id?`<button class="btn" data-marketing-next="${page.next_before_id}">${esc(t('next'))}</button>`:''),btn('close','close')+`<button class="btn primary" data-marketing-kind="course_ad_create">${esc(t('newCourseAd'))}</button>`);
      return;
    }
    const value=data[kind];let body;
    if(kind==='premium_qr_offer'){
      const number=key=>`<div class="form-field"><label for="premiumQr-${key}">${esc(t(premiumQrLabels[key]))}</label><input class="input" id="premiumQr-${key}" type="number" inputmode="numeric" min="${premiumQrLimits[key][0]}" max="${premiumQrLimits[key][1]}" step="1" value="${esc(value[key])}" required></div>`;
      body=`<p class="source-note">${esc(t('premiumQrHint'))}</p>${boolSelect('premiumQrEnabled','status',value.enabled)}${number('discount_percent')}${number('offer_hours')}<fieldset class="form-field"><legend>${esc(t('premiumQrStates'))}</legend>${Object.entries(premiumQrStates).map(([key,label])=>`<label class="management-check"><input type="checkbox" id="premiumQr-${key}" ${value[key]?'checked':''}>${esc(t(label))}</label>`).join('')}</fieldset>${number('max_claims')}`;
    }
    else if(kind==='shop_milestones'){
      const checks=(name,values,chosen,suffix)=>values.map(item=>`<label class="management-check"><input type="checkbox" data-milestone-${name}="${item}" ${(chosen||[]).includes(item)?'checked':''}>${esc(item+' '+t(suffix))}</label>`).join('');
      body=`<p class="source-note">${esc(t('milestoneHint'))}</p>${boolSelect('milestoneEnabled','status',value.enabled)}<fieldset class="form-field"><legend>${esc(t('milestoneStreak'))}</legend>${checks('streak',milestoneStreaks,value.streak_days,'milestoneDays')}</fieldset><fieldset class="form-field"><legend>${esc(t('milestoneXp'))}</legend>${checks('xp',milestoneXp,value.xp_totals,'milestoneXpUnit')}</fieldset><label class="management-check"><input type="checkbox" id="milestoneLevels" ${value.level_completion?'checked':''}>${esc(t('milestoneLevels'))}</label>`;
    }
    else if(kind==='limit_restore'){
      const select=(id,label,options,chosen)=>`<div class="form-field"><label for="${id}">${esc(t(label))}</label><select id="${id}" class="input">${Object.entries(options).map(([key,text])=>`<option value="${key}" ${chosen===key?'selected':''}>${esc(t(text))}</option>`).join('')}</select></div>`;
      body=`<p class="source-note">${esc(t('limitRestoreHint'))}</p>${boolSelect('limitRestoreEnabled','status',value.enabled)}<div class="form-field"><label for="limitRestoreCap">${esc(t('limitRestoreCap'))}</label><input class="input" id="limitRestoreCap" type="number" inputmode="numeric" min="1" max="5" step="1" value="${esc(value.daily_cap)}" required></div>${select('limitRestoreSource','limitRestoreSource',limitRestoreSources,value.source)}${select('limitRestoreRegion','limitRestoreRegion',limitRestoreRegions,value.region)}<p class="form-hint">${esc(t('limitRestoreRegionHint'))}</p><fieldset class="form-field"><legend>${esc(t('courseAdPlatforms'))}</legend>${['miniapp','pwa','android'].map(key=>`<label class="management-check"><input type="checkbox" data-restore-client="${key}" ${(value.clients||[]).includes(key)?'checked':''}>${esc(courseAdTargetsText([key]))}</label>`).join('')}</fieldset>`;
    }
    else if(kind==='shop_recommendations'){
      const number=key=>`<div class="form-field"><label for="shopPolicy-${key}">${esc(t(shopPolicyLabels[key]))}</label><input class="input" id="shopPolicy-${key}" type="number" inputmode="numeric" min="${shopPolicyLimits[key][0]}" max="${shopPolicyLimits[key][1]}" step="1" value="${esc(value[key])}" required></div>`;
      body=`<p class="source-note">${esc(t('shopPolicyHint'))}</p>${boolSelect('shopPolicyEnabled','status',value.enabled)}${profileFields([['shopRegion',t('shopRegionTJ')]])}<fieldset class="form-field"><legend>${esc(t('shopSources'))}</legend><label class="management-check"><input type="checkbox" id="shopPolicyLaklak" ${value.laklak_enabled?'checked':''}>${esc(t('shopSourceLaklak'))}</label><label class="management-check"><input type="checkbox" id="shopPolicyChina" ${value.china_preorder_enabled?'checked':''}>${esc(t('shopSourceChina'))}</label></fieldset>${Object.keys(shopPolicyLabels).map(number).join('')}`;
    }
    else if(kind==='sales_experiment')body=`<div class="form-field"><label for="salesMode">${esc(t('salesMode'))}</label><select id="salesMode" class="input">${Object.entries(salesModes).map(([mode,label])=>`<option value="${mode}" ${value.mode===mode?'selected':''}>${esc(t(label))}</option>`).join('')}</select></div><div class="form-field"><label for="salesPercent">${esc(t('salesPercent'))}</label><select id="salesPercent" class="input">${[0,50,90,100].map(percent=>`<option value="${percent}" ${value.treatment_percent===percent?'selected':''}>${percent}%</option>`).join('')}</select></div>`;
    else{
      const check=(key,value,label)=>`<label class="management-check"><input type="checkbox" id="promo-${key}" ${value?'checked':''}>${esc(label)}</label>`;
      const current=value.has_media?t('mediaAttached'):t('promoNoImage');
      body=boolSelect('promoEnabled','promoState',value.enabled)+filePick('promoMediaFile','promoPickImage',imageTypes)
        +`<section class="panel media-card"><h3>${esc(t('promoCurrentImage'))}</h3><div id="promoMediaPreview" aria-live="polite"></div><p class="source-note">${esc(current)}</p><p class="form-hint">${esc(t('promoMediaHint'))}</p>${value.has_media?`<label class="management-check"><input id="promoMediaClear" type="checkbox">${esc(t('promoMediaRemove'))}</label>`:''}<p class="alert" id="promoMediaValidation" hidden>${esc(t('promoMediaValidation'))}</p></section>`
        +moreFields('promoMore',`<div class="form-field"><label for="promoLimit">${esc(t('dailyLimit'))}</label><input class="input" id="promoLimit" type="number" min="1" max="3" step="1" value="${esc(value.daily_limit)}" required></div><label class="management-check"><input id="promoProgress" type="checkbox" ${value.require_learning_progress?'checked':''}>${esc(t('requireProgress'))}</label><fieldset class="form-field"><legend>${esc(t('promoPlacements'))}</legend>${['home_prompt','lesson_end_promo','ad_promo'].map(key=>check(key,value.placements?.[key],t(promoLabels[key]))).join('')}</fieldset><fieldset class="form-field"><legend>${esc(t('platform'))}</legend>${['macos','windows','android','ios'].map(key=>check(key,value.platforms?.[key],promoLabels[key])).join('')}</fieldset><div class="form-field"><label for="promoPlayUrl">${esc(t('promoPlayUrl'))}</label><input class="input" id="promoPlayUrl" type="url" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="512" placeholder="https://play.google.com/store/apps/details?id=com.pomp.hskai" value="${esc(value.android_play_url||'')}"><p class="form-hint">${esc(t('promoPlayUrlHint'))}</p><p class="alert" id="promoPlayUrlValidation" hidden>${esc(t('promoPlayUrlInvalid'))}</p></div>`);
    }
    drawer(kind==='sales_experiment'?'salesSettingsTitle':marketingLabels[kind],`<form id="managementForm">${body}</form>`,btn('saveChanges','managementPrepare','primary'),kind==='sales_experiment'?'sheet-drawer':'');
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer(marketingLabels[kind],statePanel(errorKey(error)),btn('close','close')+managementReread({type:'marketing',kind}));}
}
function editCourseAd(id){
  const ad=managementDraft?.data?.course_ads?.items?.find(row=>row.id===id);
  if(!ad||managementDraft.kind!=='course_ad')return;
  managementDraft={...managementDraft,ad};
  const form=`<form id="managementForm">${profileFields([['courseAdId',ad.id],['courseAdTitle',ad.title],['language',ad.language],['courseAdMedia',t(ad.media_type==='photo'?'courseAdPhoto':'courseAdVideo')],['courseAdPlatforms',courseAdTargetsText(ad.target_clients)]])}<div class="form-field"><label for="adOperation">${esc(t('operation'))}</label><select id="adOperation" class="input"><option value="set_active">${esc(t('changeStatus'))}</option><option value="set_target_clients">${esc(t('courseAdChangePlatforms'))}</option><option value="replace_image">${esc(t('courseAdReplaceImage'))}</option><option value="replace_video">${esc(t('courseAdReplaceVideo'))}</option><option value="delete">${esc(t('deleteItem'))}</option></select></div><div id="adActiveField">${boolSelect('adActive','status',ad.is_active)}</div><div id="adTargetClientsField" hidden>${courseAdTargetsPicker('adTargetMode','data-course-ad-target',ad.target_clients)}</div><div class="form-field" id="adMediaField" hidden><label for="courseAdMediaFile">${esc(t('courseAdMedia'))}</label><input class="input" id="courseAdMediaFile" type="file" accept="image/jpeg,image/png,image/webp" disabled><p class="form-hint" id="courseAdMediaHint">${esc(t('courseAdMediaHint'))}</p><div id="courseAdMediaPreview" aria-live="polite"></div><p class="alert" id="courseAdMediaValidation" role="alert" hidden></p></div><p class="alert" id="adDeleteHint" hidden>${esc(t('deleteAdHint'))}</p></form>`;
  drawer('courseAds',form,btn('saveChanges','managementPrepare','primary'));
}
function managementFields(value,type){
  if(['message','message_control'].includes(type)){
    const fields=[['operation',t(messageKindLabels[value.kind])],['messageAudience',value.audience_count]];
    if(value.user_id)fields.push(['account',value.user_id]);
    if(value.filters){
      if(value.filters.languages?.length)fields.push(['language',value.filters.languages.join(', ').toUpperCase()]);
      for(const [key,[label,options]] of Object.entries(messageFilterConfig))if(value.filters[key])fields.push([label,t(options.find(item=>item[0]===value.filters[key])?.[1]||value.filters[key])]);
    }
    fields.push(...messageDestinationRows(value));
    if(value.status)fields.push(['status',t(value.stale?'messageStale':messageJobLabels[value.status])]);
    if(value.operation)fields.push(['operation',t(value.operation==='resume'?'messageResume':'messageStop')]);
    if(value.expires_at)fields.push(['messageExpiry',date(value.expires_at)]);
    for(const [key,label] of Object.entries(messageCountLabels))if(value.counts)fields.push([label,value.counts[key]||0]);
    return profileFields(fields)+['uz','ru','tj'].map(lang=>`<details class="profile-section notice-languages" ${lang===defaultContentLanguage?'open':''}><summary>${lang.toUpperCase()}</summary><p class="notice-preview">${esc(value.texts[lang])}</p></details>`).join('');
  }
  if(type==='delivery'){
    const fields=[['paymentId',value.payment_id],['reviewDecision',t(value.decision==='approve'?'approved':'rejected')],['deliveryStatus',t(deliveryStatusLabels[value.delivery_status])]];
    if(value.resolution)fields.push(['deliveryResolution',t(deliveryResolutionLabels[value.resolution])]);
    if(value.reason)fields.push(['deliveryReason',value.reason]);
    if(value.attempted_at)fields.push(['deliveryAttemptTime',date(value.attempted_at)]);
    if(value.reconciled_at)fields.push(['deliveryReconciledTime',date(value.reconciled_at)]);
    return profileFields(fields);
  }
  if(['payout','payout_completion'].includes(type)){
    const fields=[['payoutId',value.id],['partnerId',value.partner_id],['status',value.previous_status?t(payoutStatusLabels[value.previous_status])+' → '+t(payoutStatusLabels[value.status]):t(payoutStatusLabels[value.status])],['amount',value.local_amount+' '+value.local_currency],['ledgerUSD',value.amount_usd+' USD']];
    if(value.operation)fields.push(['operation',t(payoutOperationLabels[value.operation])]);
    fields.push(['method',value.bank_name||value.payment_method]);
    if(value.holder_name)fields.push(['payoutHolder',value.holder_name]);
    fields.push(['payoutAccount',value.account_details]);
    if(value.deadline_at)fields.push(['payoutDueAt',date(value.deadline_at)]);
    if(value.note)fields.push(['ledgerNote',value.note]);
    if(value.notice_count!==undefined)fields.push(['messageAudience',value.notice_count]);
    if(value.notice_user_id)fields.push(['account',value.notice_user_id]);
    const proof=value.proof_id?`<p class="source-note">${esc(t('payoutProofReviewHint'))}</p><img class="inbox-attachment-image" src="/api/admin/v1/payout-proofs/${esc(value.proof_id)}" alt="${esc(t('payoutProofFile'))}">`:'';
    const notice=value.notice_texts?['uz','ru','tj'].map(lang=>`<details class="profile-section notice-languages"><summary>${lang.toUpperCase()}</summary><p class="notice-preview">${telegramPreview(value.notice_texts[lang])}</p></details>`).join(''):'';
    return proof+profileFields(fields)+notice;
  }
  if(type==='partner'){
    const fields=[['partnerId',value.id],['status',t(partnerStatusLabels[value.status])]];
    if(value.operation)fields.push(['operation',t(partnerOperationLabels[value.operation])]);
    if(value.contact_username)fields.push(['partnerContact',value.contact_username]);
    if(value.promotion_channel)fields.push(['partnerPromotion',value.promotion_channel]);
    if(value.audience_size)fields.push(['partnerAudience',value.audience_size]);
    if(value.signup_bonus_usd!==undefined)fields.push(['partnerBonus',value.signup_bonus_usd+' USD']);
    if(value.notice_count!==undefined)fields.push(['messageAudience',value.notice_count]);
    const notice=value.notice_texts?`<p class="source-note">${esc(t('messageAttemptHint'))}</p>`+['uz','ru','tj'].map(lang=>`<details class="profile-section notice-languages" ${lang===defaultContentLanguage?'open':''}><summary>${lang.toUpperCase()}</summary><p class="notice-preview">${telegramPreview(value.notice_texts[lang])}</p></details>`).join(''):'';
    return notice+profileFields(fields);
  }
  if(type==='notice')return profileFields([['status',t(value.enabled?'hsk30On':'hsk30Off')]])+['uz','ru','tj'].map(lang=>`<details class="profile-section notice-languages" ${lang===defaultContentLanguage?'open':''}><summary>${lang.toUpperCase()}</summary><p class="notice-preview">${esc(value.library_languages?.includes(lang)?t('smartLibraryPreview'):value.effective_texts[lang])}</p></details>`).join('');
  if(type==='portfolio_time')return profileFields([['ownerTimeWeek',value.week_start],['ownerTimeHours',(value.hours_centi/100).toFixed(2)],
    ['ownerTimeValue',value.hourly_minor?(value.hourly_minor/100).toFixed(2)+' '+value.currency:t('notSet')]]);
  if(type==='portfolio')return profileFields([['ledgerType',t(value.transaction_type==='profit'?'ledgerProfit':'ledgerExpense')],...(value.category?[['ledgerCategory',t((LEDGER_CATEGORIES.find(([key])=>key===value.category)||[])[1]||'notSet')]]:[]),['amount',(value.amount_minor/100).toFixed(2)+' '+value.currency],['ledgerUSD',(value.expected_usd||value.amount_usd)+' USD'],['ledgerNote',value.note]]);
  if(type==='channel'){
    if(Object.hasOwn(value,'enabled'))return profileFields([['channelMode',t(value.enabled?'hsk30On':'hsk30Off')]]);
    const fields=[];const id=value.id||value.channel_id||value.deleted_id;
    if(id)fields.push(['channelId',id]);
    if(value.chat_id)fields.push(['channelChatId',value.chat_id]);
    if(value.title)fields.push(['name',value.title]);
    if(value.invite_link)fields.push(['channelInvite',value.invite_link]);
    fields.push(['status',value.kind==='delete'||value.deleted_id?t('deleteItem'):value.exists===false?t('notSet'):t(value.is_active===false?'hsk30Off':'hsk30On')]);
    return profileFields(fields);
  }
  if(type==='user'){
    const fields=[['account',value.user_id]];
    if(value.name)fields.push(['name',value.name]);
    if(value.operation)fields.push(['operation',t(userOperationLabels[value.operation])]);
    if(value.deleted)fields.push(['status',t('deleted')]);
    else if(value.status)fields.push(['status',t({free:'FREE',active:'accountActive',blocked:'BLOCKED'}[value.status])]);
    return profileFields(fields);
  }
  if(type==='campaign')return campaignFields(value);
  if(type==='marketing')return marketingFields(value);
  if(type==='price')return profileFields([['method',value.method],['plan',t(value.plan)],['amount',value.amount+' '+value.currency]]);
  if(type==='payment_qr')return profileFields([
    ['method',value.method],['plan',t(value.plan)],['amount',value.amount+' '+value.currency],
    ...(value.discount_percent?[['discount',value.discount_percent+'%']]:[]),
    ['paymentQrStatus',t(value.qr_set?'paymentQrSet':'paymentQrMissing')],
    ...(value.media_name?[["paymentQrImage",`${value.media_name} · ${Number(value.media_size||0).toLocaleString()} B`]]:[]),
  ]);
  if(value.kind==='payment_details')return profileFields([['method',value.bank==='dc_city'?'DC City':'Alif'],['paymentDetails',value.value||t('notSet')]]);
  if(value.kind==='ai_model')return profileFields([['aiModel',value.model]]);
  if(value.kind==='learning_loop')return profileFields([['learningLoopMode',t('learningLoopMode'+value.mode)],['learningLoopVeto',t(value.veto?'hsk30On':'hsk30Off')]]);
  if(value.kind==='android_update')return profileFields([['androidUpdatePolicy',t('androidVersion'+value.allowed_versions)]]);
  if(value.kind==='help_contact')return profileFields([['helpContact',value.value||t('notSet')]]);
  throw Error('invalid_settings');
}
function qrRereadButton(method,plan,scope='subscription',campaignId=null,amount=null){
  return `<button type="button" class="btn" data-payment-qr-target="${esc(method+'-'+plan)}" data-qr-scope="${esc(scope)}" ${campaignId?`data-qr-campaign="${Number(campaignId)}"`:''} ${amount?`data-qr-amount="${Number(amount)}"`:''}>${esc(t('readCurrent'))}</button>`;
}
function managementReread(draft){
  if(draft.type==='trial_revoke')return btn('readCurrent','trialRiskRefresh');
  if(draft.type==='message')return btn('readCurrent','messageList');
  if(draft.type==='message_control')return `<button class="btn" data-message-job="${esc(draft.jobId)}">${esc(t('readCurrent'))}</button>`;
  if(draft.type==='delivery')return `<button class="btn" data-delivery-id="${esc(draft.deliveryId)}">${esc(t('readCurrent'))}</button>`;
  if(['payout','payout_completion'].includes(draft.type))return `<button class="btn" data-payout-id="${draft.payoutId}">${esc(t('readCurrent'))}</button>`;
  if(draft.type==='partner_settings')return btn('readCurrent','partnerRates');
  if(draft.type==='fx')return btn('readCurrent','subscriptionFx');
  if(draft.type==='partner')return `<button class="btn" data-partner-id="${draft.partnerId}">${esc(t('readCurrent'))}</button>`;
  if(draft.type==='notice')return `<button class="btn" data-notice-key="${esc(draft.noticeKey)}">${esc(t('readCurrent'))}</button>`;
  if(draft.type==='portfolio')return btn('readCurrent','portfolioHistory');
  if(draft.type==='portfolio_adjustment')return `<button class="btn" data-ledger-entry="${Number(draft.ledgerId)}">${esc(t('readCurrent'))}</button>`;
  if(draft.type==='campaign')return `<button class="btn" data-campaign-list="${esc(draft.campaignKind||({ad_send:'ad',release_create:'release',discount_create:'discount',discount_state:'discount'}[draft.kind]))}">${esc(t('readCurrent'))}</button>`;
  if(draft.type==='channel')return `<button class="btn" data-channels-kind="${draft.kind==='mode'?'mode':'list'}">${esc(t('readCurrent'))}</button>`;
  if(draft.type==='user')return `<button class="btn" data-user-detail="${draft.userId}">${esc(t('readCurrent'))}</button>`;
  if(draft.type==='marketing'&&draft.kind==='campaign_draft')return `<button class="btn" data-campaign-list="ad">${esc(t('readCurrent'))}</button>`;
  if(draft.type==='marketing')return `<button class="btn" data-marketing-kind="${esc(draft.kind==='course_ad_create'?'course_ad':draft.kind)}">${esc(t('readCurrent'))}</button>`;
  if(draft.type==='payment_qr')return qrRereadButton(draft.method,draft.plan,draft.scope,draft.campaignId,draft.targetAmount);
  if(draft.kind==='ad_placements'&&Object.hasOwn(adPlacementLabels,draft.adPlacement))
    return `<button class="btn" data-ad-placement="${draft.adPlacement}">${esc(t('readCurrent'))}</button>`;
  return draft.type==='price'?btn('readCurrent','priceSettings'):`<button class="btn" data-setting-kind="${draft.kind}" ${draft.bank?`data-bank="${draft.bank}"`:''}>${esc(t('readCurrent'))}</button>`;
}

function priceQrKey(){
  const method=$('priceMethod')?.value,plan=$('pricePlan')?.value,amount=Number($('priceAmount')?.value);
  return ['alipay','wechat'].includes(method)&&['10_days','1_month','3_months'].includes(plan)&&
    Number.isSafeInteger(amount)&&amount>=1&&amount<=1000000 ? method+'|'+plan+'|'+amount : null;
}
function priceQrIsReady(){
  const data=managementDraft?.priceQrStatus;
  return !!data&&data.key===priceQrKey()&&data.base===true&&data.discount===true&&!managementDraft.priceQrBusy;
}
function updatePriceQrStatus(){
  if(managementDraft?.type!=='price')return;
  const key=priceQrKey(),status=managementDraft.priceQrStatus,valid=key&&status?.key===key;
  const amount=Number($('priceAmount')?.value);
  const rows=[['priceQrBaseFile','base',amount],['priceQrDiscountFile','discount',Math.round(amount*0.8)]];
  for(const [id,field,needed] of rows){
    const element=$(id+'Status');if(!element)continue;
    const stateText=!key?t('paymentQrValidation'):!valid?t('loading'):status.error?t('error'):t(status[field]?'paymentQrSet':'paymentQrMissing');
    element.textContent=String(needed)+' ¥ · '+stateText;
    const input=$(id);if(input)input.disabled=!key||managementDraft.priceQrBusy||!!signing;
  }
}
async function refreshPriceQrStatus(){
  if(managementDraft?.type!=='price')return;
  const draft=managementDraft,key=priceQrKey();
  const ticket=(draft.priceQrTicket||0)+1;draft.priceQrTicket=ticket;
  if(!key){draft.priceQrStatus=null;updatePriceQrStatus();updateEditorSaveEnabled();return;}
  draft.priceQrStatus={key,base:false,discount:false};
  updatePriceQrStatus();updateEditorSaveEnabled();
  const [method,plan,rawAmount]=key.split('|'),amount=Number(rawAmount);
  try{
    const [base,discount]=await Promise.all([
      api('payment-qr/read',{method,plan,scope:'subscription',amount}),
      api('payment-qr/read',{method,plan,scope:'subscription_20',amount}),
    ]);
    if(draft!==managementDraft||ticket!==draft.priceQrTicket||key!==priceQrKey())return;
    draft.priceQrStatus={key,base:base.qr?.qr_set===true&&base.qr.amount===amount,
      discount:discount.qr?.qr_set===true&&discount.qr.amount===Math.round(amount*.8)};
  }catch(error){
    if(draft!==managementDraft||ticket!==draft.priceQrTicket||key!==priceQrKey())return;
    draft.priceQrStatus={key,base:false,discount:false,error:true};
  }
  updatePriceQrStatus();updateEditorSaveEnabled();
}
function schedulePriceQrRefresh(){
  if(managementDraft?.type!=='price')return;
  const draft=managementDraft;
  clearTimeout(draft.priceQrRefreshTimer);
  draft.priceQrTicket=(draft.priceQrTicket||0)+1;
  draft.priceQrStatus=null;updatePriceQrStatus();updateEditorSaveEnabled();
  if(priceQrKey())draft.priceQrRefreshTimer=setTimeout(()=>{if(draft===managementDraft)void refreshPriceQrStatus();},300);
}
async function uploadPriceQrInline(scope){
  const draft=managementDraft,key=priceQrKey(),fileId=scope==='subscription'?'priceQrBaseFile':'priceQrDiscountFile';
  const file=$(fileId)?.files?.[0],message=$(fileId+'Status');
  if(draft?.type!=='price'||!key||draft.priceQrBusy||signing||!file)return;
  if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size<1||file.size>1024*1024){
    if(message)message.textContent=t(file.size>1024*1024?'paymentQrTooLarge':'paymentQrValidation');
    $(fileId).value='';return;
  }
  if(!supportsPasskey()){showNotice('passkeyUnsupported');$(fileId).value='';return;}
  const current=drawerId,at=epoch,control=new AbortController(),[method,plan,rawAmount]=key.split('|'),amount=Number(rawAmount);
  draft.priceQrBusy=true;signing=control;updatePriceQrStatus();updateEditorSaveEnabled();
  let submitted=false;
  try{
    const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
    const hash=[...new Uint8Array(digest)].map(byte=>byte.toString(16).padStart(2,'0')).join('');
    const prepared=await api('payment-qr/prepare',{method,plan,scope,amount,media_sha256:hash,media_size:file.size});
    if(current!==drawerId||at!==epoch||draft!==managementDraft||key!==priceQrKey())return;
    const operation=prepared.operation;
    if(operation?.action!=='subscription.qr_media'||!operation.payload)throw Error('invalid_operation');
    const options=await api('auth/step-up/options',operation);
    if(current!==drawerId||at!==epoch||draft!==managementDraft||key!==priceQrKey())return;
    const credential=await requestNativePasskey(options.publicKey,control);
    if(current!==drawerId||at!==epoch||draft!==managementDraft||key!==priceQrKey())return;
    await api('auth/step-up/verify',{step_up_id:options.step_up_id,credential:serialize(credential)});
    if(current!==drawerId||at!==epoch||draft!==managementDraft||key!==priceQrKey())return;
    submitted=true;
    await api('payment-qr/media/save',null,{rawBody:file,
      extraHeaders:{'X-Admin-PWA-Command':JSON.stringify({...prepared.execute_payload||operation.payload,step_up_id:options.step_up_id})},
      timeoutMs:30000});
    if(current!==drawerId||at!==epoch||draft!==managementDraft)return;
    // Do not show "installed" until finally clears the upload lock and a
    // fresh server read confirms the exact amount/scope. Otherwise the next
    // file-change event can be dropped while priceQrBusy is still true.
  }catch(error){
    if(current!==drawerId||at!==epoch||draft!==managementDraft)return;
    if(!submitted&&['NotAllowedError','AbortError'].includes(error.name))showNotice('passkeyCancelled');
    else if(message)message.textContent=t(error.message==='payment_qr_required'?'paymentQrMissing':error.status===413?'paymentQrTooLarge':submitted&&![400,403,409,413].includes(error.status)?'configUncertain':errorKey(error));
  }finally{
    if(signing===control)signing=null;
    if(draft===managementDraft){
      draft.priceQrBusy=false;
      if($(fileId))$(fileId).value='';
      if(key===priceQrKey())await refreshPriceQrStatus();
      else{updatePriceQrStatus();updateEditorSaveEnabled();}
    }
  }
}
function updatePriceFields(){
  if(managementDraft?.type!=='price')return;
  const row=managementDraft.prices.find(row=>row.method===$('priceMethod')?.value&&row.plan===$('pricePlan')?.value);
  if(!row)return;
  $('priceAmount').value=row.amount;$('priceCurrency').textContent=row.currency;
  $('priceCurrent').textContent=money(Number(row.amount),row.currency);
  $('drawerTitle').textContent=$('priceMethod').selectedOptions[0].textContent+' · '+$('pricePlan').selectedOptions[0].textContent;
  const qrButton=$('priceQrAction');
  const qrField=$('priceQrField');
  if(qrButton)qrButton.hidden=!['alipay','wechat'].includes(row.method);
  if(qrField)qrField.hidden=!['alipay','wechat'].includes(row.method);
  if(managementDraft.priceQrRefreshTimer)clearTimeout(managementDraft.priceQrRefreshTimer);
  managementDraft.priceQrStatus=null;
  updatePriceQrStatus();
  if(['alipay','wechat'].includes(row.method))void refreshPriceQrStatus();
  updateEditorSaveEnabled();
}

const FX_CODES=['tjs','uzs','rub','cny'];
const fxSourceLabels={manual:'fxManualSource',auto:'fxAutoSource',fallback:'fxFallbackSource',unavailable:'fxUnknownSource'};
function normalizedFxRate(raw){
  if(typeof raw!=='string')return null;
  const text=raw.trim().replace(',','.').replace(/^\./,'0.');
  const match=/^([0-9]{1,10})(?:\.([0-9]{1,4}))?$/.exec(text);
  if(!match)return null;
  const whole=Number(match[1]),fraction=(match[2]||'').padEnd(4,'0'),units=whole*10000+Number(fraction);
  return units>0&&units<=10000000000000?whole+'.'+fraction:null;
}
function fxDraft(sync=false){
  const d=managementDraft,toggle=$('fxAuto'),input=$('fxRate'),selector=$('fxCode');
  if(d?.type!=='fx'||!toggle||!input||!selector||!FX_CODES.includes(selector.value))return null;
  const code=selector.value,rate=normalizedFxRate(input.value);
  const modeChanged=toggle.checked!==d.current.auto_enabled;
  const rateChanged=rate!==d.current.saved_rates[code];
  if(sync){
    const busy=managementPreparing||!!signing;
    input.disabled=modeChanged||busy;selector.disabled=modeChanged||busy;
    toggle.disabled=rateChanged||busy;
    input.setAttribute('aria-invalid',String(!modeChanged&&rate===null));
    $('fxRateValidation').hidden=modeChanged||rate!==null;
    syncSegmented(selector);
    document.querySelectorAll('[data-fx-auto]').forEach(button=>{const on=button.dataset.fxAuto===String(toggle.checked);button.classList.toggle('active',on);button.setAttribute('aria-pressed',String(on));button.disabled=toggle.disabled;});
  }
  if(modeChanged&&!rateChanged)return {kind:'fx_auto',enabled:toggle.checked};
  if(!modeChanged&&rateChanged&&rate)return {kind:'fx_rate',code,rate};
  return null;
}
function updateFxCurrency(){
  const d=managementDraft,code=$('fxCode')?.value;
  if(d?.type!=='fx'||!FX_CODES.includes(code))return;
  const active=d.current.observed[code];
  $('fxRate').value=d.current.saved_rates[code];
  $('fxRateCurrency').textContent=code.toUpperCase();
  $('fxValueNow').textContent=active.rate===null?'—':`1 USD = ${active.rate} ${code.toUpperCase()}`;
  $('fxSourceNow').textContent=t(fxSourceLabels[active.source]);
  updateEditorSaveEnabled();
}
async function subscriptionFxEditor(){
  if(!state.actor)return;
  closeDrawer();const current=drawerId,at=epoch;
  drawer('fxTitle',statePanel('loading'));
  try{
    const data=await api('subscription-prices/read',{kind:'fx',observe:true}),fx=data.fx;
    if(current!==drawerId||at!==epoch||!state.actor)return;
    if(typeof fx?.auto_enabled!=='boolean'||!/^[0-9a-f]{64}$/.test(fx.revision_hash||'')||
      FX_CODES.some(code=>typeof fx.saved_rates?.[code]!=='string'||normalizedFxRate(fx.saved_rates[code])!==fx.saved_rates[code]||
        !Object.hasOwn(fxSourceLabels,fx.observed?.[code]?.source)||
        (fx.observed[code].rate!==null&&normalizedFxRate(fx.observed[code].rate)!==fx.observed[code].rate))){
      throw Error('invalid_fx_result');
    }
    managementDraft={type:'fx',current:fx,revisionHash:fx.revision_hash};
    const codes=FX_CODES.map(code=>`<option value="${code}">${code.toUpperCase()}</option>`).join('');
    drawer('fxTitle',`<form id="managementForm" class="fx-editor">
      <div class="form-field"><label class="screen-reader" for="fxCode">${esc(t('fxCurrency'))}</label>${segmentedSelect('fxCode',FX_CODES.map(code=>[code,code.toUpperCase()]),FX_CODES[0],'is-chips')}</div>
      <div class="value-block fx-observation" aria-live="polite"><small>${esc(t('fxObserved'))}</small><strong id="fxValueNow"></strong></div>
      <div class="value-block"><small>${esc(t('fxSource'))}</small><strong id="fxSourceNow"></strong></div>
      <div class="form-field"><span class="field-label">${esc(t('fxMode'))}</span><div class="two-way" data-fx-mode><input id="fxAuto" type="checkbox" class="screen-reader" tabindex="-1" aria-label="${esc(t('fxAutoMode'))}" ${fx.auto_enabled?'checked':''}><button type="button" data-fx-auto="true">${esc(t('fxModeAuto'))}</button><button type="button" data-fx-auto="false">${esc(t('fxModeManual'))}</button></div></div>
      <div class="form-field"><label for="fxRate">${esc(t('fxManualRate'))}</label><div class="unit-input"><b>1 USD =</b><input class="input" id="fxRate" inputmode="decimal" autocomplete="off" maxlength="15" aria-describedby="fxRateValidation"><span id="fxRateCurrency"></span></div>
      <p id="fxRateValidation" class="source-note error-text" role="status" hidden>${esc(t('fxInvalidRate'))}</p></div>
      <p class="source-note">${esc(t('fxHint'))}</p></form>`,btn('saveChanges','managementPrepare','primary'),'sheet-drawer fx-drawer');
    updateFxCurrency();
  }catch(error){if(current===drawerId&&at===epoch&&state.actor)drawer('fxTitle',statePanel(errorKey(error)),
    btn('retry','subscriptionFx','primary'),'fx-drawer');}
}

async function priceSettings(method='visa',plan='10_days'){
  if(!['visa','alipay','wechat'].includes(method)||!['10_days','1_month','3_months'].includes(plan))return;
  closeDrawer();const current=drawerId,at=epoch;
  drawer('subscriptionPrices',statePanel('loading'));
  try{
    const data=await api('subscription-prices/read',{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    if(!Array.isArray(data.prices)||data.prices.length!==9)throw Error('invalid_prices');
    managementDraft={type:'price',prices:data.prices,priceQrStatus:null,priceQrRefreshTimer:null,priceQrBusy:false};
    const select=(id,label,options)=>`<div class="form-field"><label for="${id}">${esc(t(label))}</label><select id="${id}" class="input" tabindex="-1">${options.map(([key,text])=>`<option value="${key}">${esc(text)}</option>`).join('')}</select></div>`;
    const qrField=(scope,id,label)=>`<div class="media-field">${filePick(id,label,imageTypes)}<p class="form-hint" id="${id}Status" role="status" aria-live="polite"></p></div>`;
    // Penpot «Visa · 1 ой»: the tapped tile already chose the method and the
    // term, so the sheet holds the current and the new price only.
    const body=`<form id="managementForm"><div class="price-target" aria-hidden="true">${select('priceMethod','method',[['visa','Visa'],['alipay','Alipay'],['wechat','WeChat']])}${select('pricePlan','plan',[['10_days',t('directoryPlan10Days')],['1_month',t('directoryPlan1Month')],['3_months',t('directoryPlan3Months')]])}</div><div class="value-block"><small>${esc(t('priceCurrent'))}</small><strong id="priceCurrent"></strong></div><div class="form-field"><label for="priceAmount">${esc(t('priceNew'))}</label><div class="unit-input"><input id="priceAmount" class="input" type="number" inputmode="numeric" min="1" max="1000000" step="1" required><span id="priceCurrency"></span></div></div><p class="source-note">${esc(t('priceHint'))}</p><div id="priceQrField" class="management-qr-inline" hidden><p class="source-note">${esc(t('paymentQrPrivateNote'))}</p>${qrField('subscription','priceQrBaseFile','qrPick')}${qrField('subscription_20','priceQrDiscountFile','qrPick20')}<p class="form-hint">${esc(t('paymentQrMediaHint'))}</p></div></form>`;
    drawer('subscriptionPrices',body,btn('saveChanges','managementPrepare','primary'),'sheet-drawer');
    $('priceMethod').value=method;$('pricePlan').value=plan;
    updatePriceFields();
  }catch(error){
    if(current===drawerId&&at===epoch&&state.actor)drawer('subscriptionPrices',statePanel(errorKey(error)),btn('close','close')+btn('retry','priceSettings','primary'));
  }
}
async function priceQrSettings(method=null,plan=null,options={}){
  method=method||$('priceMethod')?.value;plan=plan||$('pricePlan')?.value;
  if(!['alipay','wechat'].includes(method)||!['10_days','1_month','3_months'].includes(plan))return;
  closeDrawer();const current=drawerId,at=epoch;
  drawer('paymentQrTitle',statePanel('loading'));
  try{
    const readRequest={method,plan,...(options.scope?{scope:options.scope}:{}),...(options.campaign_id?{campaign_id:options.campaign_id}:{}),...(options.amount?{amount:options.amount}:{})};
    const data=await api('payment-qr/read',readRequest);
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const qr=data.qr;
    if(!qr||qr.method!==method||qr.plan!==plan)throw Error('invalid_payment_qr');
    managementDraft={type:'payment_qr',method,plan,scope:qr.scope||'subscription',campaignId:qr.campaign_id||null,targetAmount:options.amount||null,current:qr,mediaFile:null};
    const scopeName=qr.scope==='admin_campaign'?t('discount')+(qr.discount_percent?' '+qr.discount_percent+'%':''):t(qr.scope==='subscription_20'?'qrDiscount20':'qrSubscription');
    const body=`<form id="managementForm"><p class="sheet-subtitle">${esc(paymentMethodName(method)+' · '+userSelectedDuration(plan)+' · '+scopeName)}</p><div class="value-block"><small>${esc(t('qrCurrent'))}</small><strong>${esc(t(qr.qr_set?'qrCurrentSet':'paymentQrMissing'))}</strong><small>${esc(money(Number(qr.amount),qr.currency))}</small></div><div class="qr-drop"><strong id="paymentQrFileName">${esc(t('qrNoFile'))}</strong><small>${esc(t('qrOnlyTariff'))}</small><div id="paymentQrMediaPreview" aria-live="polite"></div></div>${filePick('paymentQrMediaFile','qrPick',imageTypes)}<p class="form-hint">${esc(t('paymentQrMediaHint'))}</p><p class="source-note">${esc(t('qrAfterSave'))}</p><p class="alert" id="paymentQrMediaValidation" role="alert" hidden></p></form>`;
    drawer('qrReplaceTitle',body,btn('saveChanges','managementPrepare','primary'),'sheet-drawer');
  }catch(error){
    if(current===drawerId&&at===epoch&&state.actor)drawer('paymentQrTitle',statePanel(errorKey(error)),btn('close','close')+qrRereadButton(method,plan,options.scope||'subscription',options.campaign_id,options.amount));
  }
}
const adPlacementLabels={lesson_end:'courseAdLessonEnd',screen_center:'courseAdScreenCenter'};
const adPlacementClients={miniapp:'adPlacementMiniApp',pwa:'adPlacementPwa',android:'analyticsAndroid',desktop:'adPlacementDesktop'};
const adPlacementAudiences={free_only:'adPlacementFreeOnly',everyone:'adPlacementEveryone'};

function adPlacementScope(){
  // The editor temporarily disables inputs while preparing; only exclude the
  // Desktop display row, not all disabled inputs.
  return [...document.querySelectorAll('#managementForm [data-ad-placement-client]:checked')]
    .map(el=>el.dataset.adPlacementClient).filter(client=>client!=='desktop');
}
function adPlacementRule(draft){
  const scope=adPlacementScope(),before=draft.data.settings.ad_placements.placements[draft.adPlacement];
  const daily=$('adPlacementDailyCap'),skip=$('adPlacementSkipAfter'),audience=$('adPlacementAudience')?.value;
  if(!daily?.validity.valid||!skip?.validity.valid||!Object.hasOwn(adPlacementAudiences,audience))return null;
  const clients=[...before.clients.filter(client=>client==='desktop'||scope.includes(client)),...scope.filter(client=>!before.clients.includes(client))];
  const rule={enabled:$('adPlacementEnabled').checked,audience,daily_cap:Number(daily.value),skip_after_seconds:Number(skip.value),clients,after_first_limit:$('adPlacementAfterLimit').checked};
  const globalOff=before.enabled&&!rule.enabled&&clients.length===before.clients.length&&
    rule.audience===before.audience&&rule.daily_cap===before.daily_cap&&rule.skip_after_seconds===before.skip_after_seconds&&
    rule.after_first_limit===(before.after_first_limit===true);
  return scope.length||globalOff?rule:null;
}
async function editAdPlacement(placement){
  if(!Object.hasOwn(adPlacementLabels,placement))return;
  closeDrawer();const current=drawerId,at=epoch,label=adPlacementLabels[placement];
  drawer(label,statePanel('loading'));
  try{
    const data=await api('settings/read',{kind:'ad_placements'});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const value=data.settings?.ad_placements;
    if(value?.version!==2||!Object.keys(adPlacementLabels).every(id=>{
      const rule=value.placements?.[id];
      return Array.isArray(rule?.clients)&&rule.clients.length>0&&rule.clients.every(client=>Object.hasOwn(adPlacementClients,client))&&Object.hasOwn(adPlacementAudiences,rule.audience);
    }))throw Error('invalid_settings');
    managementDraft={type:'setting',kind:'ad_placements',adPlacement:placement,data};
    const rule=value.placements[placement];
    const field=(id,key,number,max,hint)=>`<div class="form-field"><label for="${id}">${esc(t(key))}</label><input class="input" id="${id}" type="number" min="0" max="${max}" step="1" value="${esc(number)}" aria-describedby="${id}Hint" required><p id="${id}Hint" class="form-hint">${esc(t(hint))}</p></div>`;
    const clients=Object.entries(adPlacementClients).map(([id,key])=>id==='desktop'
      ?`<div class="switch-row is-fixed"><span>${esc(t(key))}</span><small id="adPlacementDesktopHint">${esc(t('adPlacementReadOnly'))}</small><input type="checkbox" data-ad-placement-client="desktop" ${rule.clients.includes(id)?'checked':''} disabled hidden aria-describedby="adPlacementDesktopHint"></div>`
      :`<label class="switch-row"><span>${esc(t(key))}</span><input class="switch" type="checkbox" data-ad-placement-client="${id}" ${rule.clients.includes(id)?'checked':''}></label>`).join('');
    const fields=`<form id="managementForm">
      <label class="switch-row is-main"><span>${esc(t('adPlacementEnabled'))}</span><input class="switch" id="adPlacementEnabled" type="checkbox" ${rule.enabled?'checked':''}></label>
      <div class="placement-types"><small>${esc(t('adPlacementTypes'))}</small><p>${Object.values(courseAdTypeLabels).map(key=>esc(t(key))).join(', ')}</p></div>
      <fieldset class="placement-clients"><legend>${esc(t('statsTabPlatforms'))}</legend>${clients}<p class="alert" id="adPlacementScopeValidation" role="alert" hidden>${esc(t('adPlacementClientRequired'))}</p></fieldset>
      <div class="form-field"><label for="adPlacementAudience">${esc(t('adPlacementAudience'))}</label>${segmentedSelect('adPlacementAudience',Object.entries(adPlacementAudiences).map(([id,key])=>[id,t(key)]),rule.audience)}</div>
      <label class="switch-row"><span>${esc(t('adPlacementAfterLimit'))}</span><input class="switch" id="adPlacementAfterLimit" type="checkbox" ${rule.after_first_limit===true?'checked':''}></label>
      <div class="management-form-pair">${field('adPlacementDailyCap','dailyLimit',rule.daily_cap,50,'adPlacementUnlimited')}${field('adPlacementSkipAfter','adPlacementSkip',rule.skip_after_seconds,60,'adPlacementImmediate')}</div>
    </form>`;
    drawer(label,fields,btn('saveChanges','managementPrepare','primary'));
  }catch(error){
    if(current===drawerId&&at===epoch&&state.actor)drawer(label,statePanel(errorKey(error)),btn('close','close')+managementReread({type:'setting',kind:'ad_placements',adPlacement:placement}));
  }
}

async function editSetting(kind,bank=null){
  if(!Object.hasOwn(settingLabels,kind)||(kind==='payment_details'&&!['dc_city','alif'].includes(bank)))return;
  const conflict=kind==='help_contact'&&managementDraft?.type==='help_contact_conflict'?managementDraft:null;
  if(!conflict)closeDrawer();
  const current=drawerId,at=epoch,label=settingLabels[kind];
  drawer(label,statePanel('loading'));
  try{
    if(conflict){
      const actor=await api('me',null,{method:'GET'});
      if(current!==drawerId||at!==epoch||!state.actor||managementDraft!==conflict)return;
      if(actor.user_id!==conflict.userId||actor.auth_method!=='webauthn'){clearPrivate('signin');return;}
    }
    const data=await api('settings/read',{});
    if(current!==drawerId||at!==epoch||!state.actor||(conflict&&managementDraft!==conflict))return;
    if(!data.settings||!data.options||(conflict&&typeof data.settings.help_contact?.value!=='string'))throw Error('invalid_settings');
    managementDraft={type:'setting',kind,bank,data};
    const s=data.settings,o=data.options;let body='';
    if(kind==='ai_model')body=`<div class="form-field"><label for="settingModel">${esc(t('modelField'))}</label><select id="settingModel" class="input">${o.ai_models.map(model=>`<option value="${esc(model)}" ${s.ai_model.model===model?'selected':''}>${esc(model)}</option>`).join('')}</select></div><p class="source-note">${esc(t('modelHint'))}</p>`;
    else if(kind==='android_update')body=`<div class="form-field"><label for="androidAllowedVersions">${esc(t('androidAllowedVersions'))}</label><select id="androidAllowedVersions" class="input">${o.android_update_allowed_versions.map(n=>`<option value="${n}" ${s.android_update.allowed_versions===n?'selected':''}>${esc(t('androidVersion'+n))}</option>`).join('')}</select></div>`;
    else if(kind==='learning_loop'){
      const loop=s.learning_loop;
      body=profileFields([['learningLoopEffective',t('learningLoopMode'+loop.effective_mode)]])+`<div class="form-field"><label for="learningLoopMode">${esc(t('learningLoopMode'))}</label><select id="learningLoopMode" class="input">${['off','shadow','ab'].map(mode=>`<option value="${mode}" ${loop.mode===mode?'selected':''}>${esc(t('learningLoopMode'+mode))}</option>`).join('')}</select></div><div class="form-field"><label for="learningLoopVeto">${esc(t('learningLoopVeto'))}</label><select id="learningLoopVeto" class="input">${[false,true].map(value=>`<option value="${value}" ${loop.veto===value?'selected':''}>${esc(t(value?'hsk30On':'hsk30Off'))}</option>`).join('')}</select></div><p class="source-note">${esc(t('learningLoopPolicy'))}</p>`;
    }
    else{
      let value='',maximum=512;
      if(kind==='payment_details'){value=s.payment_details[bank];maximum=1500;}
      if(kind==='help_contact'){
        value=s.help_contact.value;
        if(conflict)body=statePanel('configChanged')+profileFields([['currentValue',value||t('notSet')]]);
      }
      body+=`<div class="form-field"><label for="settingValue">${esc(t(conflict?'proposedValue':kind==='payment_details'?'bankDetail':'helpAddress'))}</label><textarea id="settingValue" class="input setting-value ${kind==='help_contact'?'is-line':''}" rows="${kind==='payment_details'?4:1}" maxlength="${maximum}" ${kind==='payment_details'?'required':''}>${esc(value)}</textarea></div><p class="source-note">${esc(t(kind==='payment_details'?'bankDetailHint':'helpAddressHint'))}</p><p class="dirty-note" id="editorDirtyNote" role="status">${esc(t('editorClean'))}</p>`;
    }
    drawer(bank?{text:bank==='dc_city'?'DC City':'Alif'}:label,`<form id="managementForm">${body}</form>`,btn('saveChanges','managementPrepare','primary'),bank?'sheet-drawer':'');
    if(conflict){
      // drawer records its baseline in the preceding microtask. Compare
      // against the re-read value, not the carried text or an old revision.
      const panel=$('overlay'),fresh=managementDraft;
      queueMicrotask(()=>{
        if(panel!==$('overlay')||fresh!==managementDraft||at!==epoch||!state.actor)return;
        $('settingValue').value=conflict.value;
        updateEditorSaveEnabled();
      });
    }
  }catch(error){
    if(current===drawerId&&at===epoch&&state.actor){
      if(conflict&&managementDraft===conflict)showHelpContactConflict(conflict,errorKey(error));
      else drawer(label,statePanel(errorKey(error)),btn('close','close')+managementReread({type:'setting',kind,bank}));
    }
  }
}
function showHelpContactConflict(conflict,key='configChanged'){
  drawer('operationResult',statePanel(key)+profileFields([['proposedValue',conflict.value||t('notSet')]]),
    managementReread(conflict));
}
function keepHelpContactConflict(error){
  if(!(error instanceof ApiError)||error.status!==409||!['confirmation_changed','error'].includes(error.message)||
      managementDraft?.type!=='setting'||managementDraft.kind!=='help_contact')return false;
  const value=$('settingValue')?.value?.trim();
  // Only public Telegram contact values are eligible for conflict recovery.
  // Never carry arbitrary URL parameters, credentials or other editor state.
  if(value===undefined||value!==''&&!/^(?:@|(?:https:\/\/)?t\.me\/)?[a-z0-9_]{5,32}$/i.test(value))return false;
  if(!Number.isSafeInteger(state.actor?.user_id))return false;
  managementDraft={type:'help_contact_conflict',kind:'help_contact',value,userId:state.actor.user_id};
  showHelpContactConflict(managementDraft);
  return true;
}
// The existing editor is the only draft store. A failed request before
// the business command must not replace it or leave a reusable proof.
function keepManagementDraftOnTransportFailure(error){
  const form=$('managementForm');
  const unavailable=error instanceof ApiError&&error.status>=500&&error.status<=599;
  if(!form||!managementDraft||!state.actor||(!unavailable&&!apiTransportErrors.has(error)))return false;
  let notice=$('managementDraftStatus');
  if(!notice){
    notice=document.createElement('p');notice.id='managementDraftStatus';
    notice.className='alert';notice.setAttribute('role','status');form.append(notice);
  }
  notice.textContent=t('configDraftKept');
  return true;
}
// §8.2: course access, HSK 3.0 and Lava editors keep their open editor and
// unsent values when the network fails before anything was submitted.
function keepEditorOnTransportFailure(error){
  const content=$('drawerContent');
  const unavailable=error instanceof ApiError&&error.status>=500&&error.status<=599;
  if(!content||!state.actor||(!unavailable&&!apiTransportErrors.has(error)))return false;
  let notice=$('managementDraftStatus');
  if(!notice){
    notice=document.createElement('p');notice.id='managementDraftStatus';
    notice.className='alert';notice.setAttribute('role','status');content.append(notice);
  }
  notice.textContent=t('configDraftKept');
  $('drawerFoot')?.querySelectorAll('button').forEach(button=>button.disabled=false);
  updateEditorSaveEnabled();
  return true;
}
async function prepareManagement(){
  if(managementPreparing||!state.actor||signing||!managementDraft||managementDraft.assetUploading)return;
  const form=$('managementForm');
  if(!form)return;
  const invalid=form.querySelector(':invalid');
  if(invalid){for(let parent=invalid.parentElement;parent&&parent!==form;parent=parent.parentElement)if(parent.tagName==='DETAILS')parent.open=true;
    const tab=invalid.closest('[data-discount-panel]');if(tab)switchDiscountTab(tab.dataset.discountPanel);}
  if(!form.reportValidity())return;
  updateEditorSaveEnabled();
  if(document.querySelector('[data-action="managementPrepare"]')?.disabled)return;
  if(!supportsPasskey()){showNotice('passkeyUnsupported');return;}
  $('managementDraftStatus')?.remove();
  const current=drawerId,at=epoch;
  await singleEditorAction(()=>prepareManagementCommand(current,at));
}
async function prepareManagementCommand(current,at){
  const draft={...managementDraft};let payload;
  if(draft.type==='campaign'){payload={change:campaignChange(draft)};if(!payload.change)return;}
  else if(draft.type==='message'){
    const kind=draft.userId?'direct':$('messageKind').value;
    if(draft.userId)draft.texts={uz:$('messageText').value,ru:$('messageText').value,tj:$('messageText').value};
    else draft.texts[draft.textLanguage]=$('messageText').value;
    const filters=messageFiltersPayload(kind);
    const scope=messageDestinationPayload();
    if(scope.destinations&&!scope.destinations.length){$('messageValidation').textContent=t('messageDestinationsRequired');$('messageValidation').hidden=false;return;}
    payload={kind,user_id:draft.userId||null,texts:{...draft.texts},filters,...scope};
  }else if(draft.type==='message_control'){
    payload={job_id:draft.jobId,operation:draft.controlOperation};
  }else if(draft.type==='delivery'){
    payload={review_id:draft.deliveryId,resolution:$('deliveryResolution').value,reason:$('deliveryReason').value};
  }else if(draft.type==='payout'){
    if($('payoutOperation').value==='complete'){draft.type='payout_completion';payload={payout_id:draft.payoutId};}
    else payload={payout_id:draft.payoutId,operation:$('payoutOperation').value,days:$('payoutOperation').value==='deadline'?Number($('payoutDays').value):null};
  }else if(draft.type==='partner'){
    payload={partner_id:draft.partnerId,operation:$('partnerOperation').value};
  }else if(draft.type==='partner_settings'){
    const settings=partnerRatesInput();
    if(!settings||samePartnerRates(settings,draft.original))return;
    payload={kind:'settings',settings};
  }else if(draft.type==='notice'){
    draft.texts[draft.textLanguage]=$('noticeText').value;
    payload={key:draft.noticeKey,enabled:$('noticeEnabled').value==='true',...Object.fromEntries(['uz','ru','tj'].map(lang=>['text_'+lang,draft.texts[lang]]))};
  }else if(draft.type==='portfolio'){
    payload=ledgerEditValues();if(!payload){$('managementForm').reportValidity();return;}
  }else if(draft.type==='portfolio_time'){
    payload=ownerTimeValues();if(!payload){$('managementForm').reportValidity();return;}
  }else if(draft.type==='portfolio_adjustment'){
    payload=ledgerAdjustment();if(!payload)return;
  }else if(draft.type==='channel'){
    let change;
    if(draft.kind==='mode')change={kind:'mode',enabled:$('channelEnabled').value==='true'};
    else if(draft.kind==='add')change={kind:'add',chat_id:$('channelChat').value,title:$('channelTitle').value,invite_link:$('channelInvite').value||null};
    else change=$('channelOperation').value==='delete'?{kind:'delete',channel_id:draft.channelId}:{kind:'state',channel_id:draft.channelId,is_active:$('channelActive').value==='true'};
    payload={change};
  }else if(draft.type==='user'){
    payload={user_id:draft.userId,operation:draft.userOperation,confirm_user_id:draft.userOperation==='delete'?Number($('manageConfirm').value):null};
  }else if(draft.type==='trial_revoke'){
    const reason=trialRiskReasonValue();
    if(!reason)return;
    payload={kind:'trial_revoke',user_id:draft.userId,reason};
  }else if(draft.type==='fx'){
    payload=fxDraft();if(!payload)return;
  }else if(draft.type==='price'){
    const amount=Number($('priceAmount').value);
    if(!Number.isSafeInteger(amount)||amount<1||amount>1000000)return;
    payload={method:$('priceMethod').value,plan:$('pricePlan').value,amount};
  }else if(draft.type==='payment_qr'){
    const file=draft.mediaFile,validation=$('paymentQrMediaValidation');
    if(!file){if(validation){validation.textContent=t('paymentQrRequired');validation.hidden=false;}return;}
    if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size<1||file.size>1024*1024){
      if(validation){validation.textContent=t(file.size>1024*1024?'paymentQrTooLarge':'paymentQrValidation');validation.hidden=false;}return;
    }
    const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
    payload={method:draft.method,plan:draft.plan,...(draft.scope!=='subscription'?{scope:draft.scope}:{}),...(draft.campaignId?{campaign_id:draft.campaignId}:{}),...(draft.targetAmount?{amount:draft.targetAmount}:{}),media_sha256:[...new Uint8Array(digest)].map(byte=>byte.toString(16).padStart(2,'0')).join(''),media_size:file.size};
  }else if(draft.type==='marketing'){
    const change={kind:draft.kind};
    if(draft.kind==='course_ad_create'){
      const language=$('newAdLanguage').value,mediaType=$('newAdMediaType').value,file=draft.mediaFile;
      const placements=[...document.querySelectorAll('[data-course-ad-placement]:checked')].map(input=>input.dataset.courseAdPlacement);
      const restore=placements.includes('limit_restore'),createError=$('courseAdCreateValidation');
      if(!placements.length||restore&&mediaType!=='video'){createError.textContent=t(placements.length?'courseAdRestoreValidation':'courseAdCreateValidation');createError.hidden=false;return;}
      if(!file){$('courseAdMediaValidation').textContent=t('courseAdMediaRequired');$('courseAdMediaValidation').hidden=false;return;}
      const video=mediaType==='video',maxBytes=video?25*1024*1024:1024*1024;
      const allowed=video?['video/mp4','video/quicktime','video/webm','video/x-m4v']:['image/jpeg','image/png','image/webp'];
      if(!allowed.includes(file.type)||file.size<1||file.size>maxBytes){$('courseAdMediaValidation').textContent=t(file.size>maxBytes?(video?'courseAdVideoTooLarge':'courseAdMediaTooLarge'):(video?'courseAdVideoValidation':'courseAdMediaValidation'));$('courseAdMediaValidation').hidden=false;return;}
      const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
      Object.assign(change,{language,copies:Object.fromEntries(['uz','ru','tj'].map(lang=>[lang,language==='all'||language===lang?{title:$('newAdTitle-'+lang).value,button_text:$('newAdButton-'+lang).value}:null])),
        ad_type:$('newAdType').value,placements,target_clients:readCourseAdTargets('newAdTargetMode','data-course-ad-new-target'),duration_seconds:Number($('newAdDuration').value),link_url:$('newAdLink').value||null,is_active:$('newAdActive').value==='true',media_type:mediaType,
        media_sha256:[...new Uint8Array(digest)].map(byte=>byte.toString(16).padStart(2,'0')).join(''),media_size:file.size});
    }
    if(draft.kind==='campaign_draft'){
      if(draft.campaignMediaFile&&!draft.assetId){$('campaignMediaValidation').textContent=t('campaignMediaInvalid');$('campaignMediaValidation').hidden=false;return;}
      const languages=[...document.querySelectorAll('[data-campaign-language]:checked')].map(input=>input.dataset.campaignLanguage);
      if(!languages.length){$('campaignValidation').hidden=false;return;}
      Object.assign(change,{title:$('campaignTitle').value,texts:Object.fromEntries(['uz','ru','tj'].map(language=>[language,$('campaignText-'+language).value])),
        languages,track:$('campaignTrack').value||null,duration_hours:Number($('campaignDuration').value),include_active_subscribers:$('campaignSubscribers').checked,button:campaignButtonChange(),asset_id:draft.assetId||null,asset_hash:draft.assetHash||null});
    }
    if(draft.kind==='sales_experiment')Object.assign(change,{mode:$('salesMode').value,treatment_percent:Number($('salesPercent').value)});
    if(draft.kind==='premium_qr_offer'){
      const numbers=Object.fromEntries(Object.keys(premiumQrLabels).map(key=>[key,Number($('premiumQr-'+key).value)]));
      if(Object.entries(numbers).some(([key,value])=>!Number.isInteger(value)||value<premiumQrLimits[key][0]||value>premiumQrLimits[key][1])){$('managementForm').reportValidity();return;}
      Object.assign(change,{enabled:$('premiumQrEnabled').value==='true',...numbers,...Object.fromEntries(Object.keys(premiumQrStates).map(key=>[key,$('premiumQr-'+key).checked]))});
    }
    if(draft.kind==='shop_milestones'){
      const picked=name=>[...document.querySelectorAll(`[data-milestone-${name}]:checked`)].map(input=>Number(input.dataset['milestone'+name[0].toUpperCase()+name.slice(1)]));
      Object.assign(change,{enabled:$('milestoneEnabled').value==='true',streak_days:picked('streak'),xp_totals:picked('xp'),level_completion:$('milestoneLevels').checked});
    }
    if(draft.kind==='limit_restore'){
      const clients=[...document.querySelectorAll('[data-restore-client]:checked')].map(input=>input.dataset.restoreClient);
      if(!clients.length||!$('managementForm').checkValidity()){$('managementForm').reportValidity();return;}
      Object.assign(change,{enabled:$('limitRestoreEnabled').value==='true',daily_cap:Number($('limitRestoreCap').value),source:$('limitRestoreSource').value,region:$('limitRestoreRegion').value,clients});
    }
    if(draft.kind==='shop_recommendations'){
      const numbers=Object.fromEntries(Object.keys(shopPolicyLabels).map(key=>[key,Number($('shopPolicy-'+key).value)]));
      if(Object.entries(numbers).some(([key,value])=>!Number.isInteger(value)||value<shopPolicyLimits[key][0]||value>shopPolicyLimits[key][1])){$('managementForm').reportValidity();return;}
      Object.assign(change,{enabled:$('shopPolicyEnabled').value==='true',laklak_enabled:$('shopPolicyLaklak').checked,china_preorder_enabled:$('shopPolicyChina').checked,...numbers});
    }
    if(draft.kind==='desktop_promo')Object.assign(change,{enabled:$('promoEnabled').value==='true',daily_limit:Number($('promoLimit').value),require_learning_progress:$('promoProgress').checked,
      placements:Object.fromEntries(['home_prompt','lesson_end_promo','ad_promo'].map(key=>[key,$('promo-'+key).checked])),
      platforms:Object.fromEntries(['macos','windows','android','ios'].map(key=>[key,$('promo-'+key).checked]))});
    if(draft.kind==='desktop_promo'){
      // Only the official listing of our package; the server re-validates and
      // stores the canonical form. Empty clears it (Direct APK route).
      const playUrl=$('promoPlayUrl').value.trim(),playValidation=$('promoPlayUrlValidation');
      let playOk=!playUrl;
      if(playUrl)try{const u=new URL(playUrl);playOk=u.protocol==='https:'&&u.host==='play.google.com'&&u.pathname==='/store/apps/details'&&!u.hash&&!u.username&&!u.password&&u.searchParams.getAll('id').join('|')==='com.pomp.hskai';}catch(_){playOk=false;}
      playValidation.hidden=playOk;
      if(!playOk)return;
      change.android_play_url=playUrl;
      const file=draft.mediaFile,clearMedia=$('promoMediaClear')?.checked===true;
      change.clear_media=clearMedia;
      if(file){
        const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
        change.media_sha256=[...new Uint8Array(digest)].map(byte=>byte.toString(16).padStart(2,'0')).join('');
        change.media_size=file.size;
      }
    }
    if(draft.kind==='course_ad'){
      const operation=$('adOperation').value;
      Object.assign(change,{ad_id:draft.ad.id,operation,is_active:operation==='set_active'?$('adActive').value==='true':null,target_clients:operation==='set_target_clients'?readCourseAdTargets('adTargetMode','data-course-ad-target'):null});
      if(operation==='replace_image'||operation==='replace_video'){
        const file=draft.mediaFile;
        if(!file){const validation=$('courseAdMediaValidation');validation.textContent=t('courseAdMediaRequired');validation.hidden=false;return;}
        const isVideo=operation==='replace_video';
        const allowed=isVideo?['video/mp4','video/quicktime','video/webm','video/x-m4v']:['image/jpeg','image/png','image/webp'];
        const maxBytes=isVideo?25*1024*1024:1024*1024;
        if(!allowed.includes(file.type)||file.size<1||file.size>maxBytes){
          const validation=$('courseAdMediaValidation');validation.textContent=t(file.size>maxBytes?(isVideo?'courseAdVideoTooLarge':'courseAdMediaTooLarge'):(isVideo?'courseAdVideoValidation':'courseAdMediaValidation'));validation.hidden=false;return;
        }
        const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
        change.media_sha256=[...new Uint8Array(digest)].map(byte=>byte.toString(16).padStart(2,'0')).join('');
        change.media_size=file.size;
      }
    }
    payload={change};
  }else{
    const change={kind:draft.kind};
    if(draft.kind==='payment_details')Object.assign(change,{bank:draft.bank,value:$('settingValue').value});
    if(draft.kind==='ai_model')change.model=$('settingModel').value;
    if(draft.kind==='android_update')change.allowed_versions=Number($('androidAllowedVersions').value);
    if(draft.kind==='learning_loop')Object.assign(change,{mode:$('learningLoopMode').value,veto:$('learningLoopVeto').value==='true'});
    if(draft.kind==='ad_placements'){
      const rule=adPlacementRule(draft);
      if(!rule)return;
      Object.assign(change,{version:2,placements:{...draft.data.settings.ad_placements.placements,[draft.adPlacement]:rule}});
    }
    if(draft.kind==='help_contact')change.value=$('settingValue').value;
    payload={change};
  }
  if(current!==drawerId||at!==epoch||!state.actor)return;
  try{
    if(draft.type==='payout_completion'){
      if(!draft.proofId||!draft.proofLoaded)throw new ApiError('admin_pwa_proof_invalid',400);
      payload.proof_id=draft.proofId;
    }
    if(['campaign_draft','release_create'].includes(draft.kind)&&draft.campaignMediaFile&&!draft.assetId){$('campaignMediaValidation').textContent=t('campaignMediaInvalid');$('campaignMediaValidation').hidden=false;return;}
    const result=await api(managementEndpoint(draft.type,'prepare'),payload);
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const operation=structuredClone(result.operation);
    if(operation?.action!==managementAction(draft.type,draft.userOperation)||!operation.target||!operation.payload)throw Error('invalid_operation');
    managementReview=Object.freeze({type:draft.type,kind:draft.kind,bank:draft.bank,adPlacement:draft.adPlacement,method:draft.method,plan:draft.plan,userId:draft.userId,userOperation:draft.userOperation,noticeKey:draft.noticeKey,partnerId:draft.partnerId,payoutId:draft.payoutId,deliveryId:draft.deliveryId,ledgerId:draft.ledgerId,effectiveAt:draft.effectiveAt,jobId:draft.jobId,mediaFile:draft.mediaFile||null,executePayload:structuredClone(result.execute_payload||operation.payload),operation:Object.freeze(operation)});
    if(!managementCurrentUnchanged(draft,result,payload))throw new ApiError('confirmation_changed',409);
    await executeManagement();
  }catch(error){
    managementReview=null;
    if(current===drawerId&&at===epoch&&state.actor){
      if(keepHelpContactConflict(error)||keepManagementDraftOnTransportFailure(error))return;
      if(error.status===409&&['message','campaign'].includes(draft.type)&&['confirmation_changed','error'].includes(error.message)){
        managementDraft=null;releaseManagementMediaPreview();
        drawer('operationResult',statePanel('configChanged'),btn('close','close')+managementReread(draft));return;
      }
      if(['campaign_draft','release_create'].includes(draft.kind)&&error.message.startsWith('admin_pwa_campaign_asset')&&$('campaignMediaValidation')){
        draft.assetId=null;draft.assetHash=null;$('campaignMediaFile').value='';$('campaignMediaStatus').textContent='';$('campaignMediaValidation').textContent=t('campaignMediaInvalid');$('campaignMediaValidation').hidden=false;
      }else if(draft.type==='campaign'&&[400,409].includes(error.status)&&$('campaignCommandValidation')){
        $('campaignCommandValidation').textContent=t(error.message==='payment_qr_required'?'paymentQrMissing':error.message==='admin_pwa_message_too_many_targets'?'messageTooMany':error.message==='admin_pwa_message_no_targets'?'messageNoTargets':error.message==='admin_pwa_campaign_schedule_invalid'?'campaignScheduleHint':'campaignValidation');$('campaignCommandValidation').hidden=false;
      }else if(draft.type==='message'&&[400,409].includes(error.status)&&$('messageValidation')){
        const key=error.message==='admin_pwa_message_no_targets'?'messageNoTargets':error.message==='admin_pwa_message_too_many_targets'?'messageTooMany':error.message==='admin_pwa_message_destination_unavailable'?'messageDestinationUnavailable':'messageInvalid';
        $('messageValidation').textContent=t(key);$('messageValidation').hidden=false;
        $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=false);
      }else if(draft.type==='notice'&&error.status===400&&$('noticeValidation')){
        $('noticeValidation').textContent=t(error.message==='admin_pwa_notice_too_long'?'noticeTooLong':'noticeInvalid');$('noticeValidation').hidden=false;
        $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=false);
      }else if(draft.type==='marketing'&&draft.kind==='campaign_draft'&&error.message.startsWith('admin_pwa_campaign_asset')&&$('campaignMediaValidation')){
        if(managementDraft){managementDraft.assetId=null;managementDraft.assetHash=null;}
        $('campaignMediaFile').value='';$('campaignMediaStatus').textContent='';$('campaignMediaValidation').textContent=t('campaignMediaInvalid');$('campaignMediaValidation').hidden=false;
      }else if(draft.type==='marketing'&&draft.kind==='campaign_draft'&&error.status===400&&$('campaignValidation')){
        $('campaignValidation').textContent=t('campaignValidation');$('campaignValidation').hidden=false;
        $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=false);
      }else if(draft.type==='marketing'&&draft.kind==='course_ad_create'&&error.status===400&&$('courseAdCreateValidation')){
        $('courseAdCreateValidation').hidden=false;
        $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=false);
      }else if(draft.type==='marketing'&&draft.kind==='desktop_promo'&&error.status===400&&$('promoMediaValidation')){
        $('promoMediaValidation').textContent=t(error.message==='admin_pwa_media_too_large'?'promoMediaTooLarge':'promoMediaValidation');$('promoMediaValidation').hidden=false;
        $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=false);
      }else if(draft.type==='marketing'&&draft.kind==='course_ad'&&error.status===400&&$('courseAdMediaValidation')){
        $('courseAdMediaValidation').textContent=t('courseAdMediaValidation');$('courseAdMediaValidation').hidden=false;
        $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=false);
      }else if(draft.type==='payment_qr'&&[400,413].includes(error.status)&&$('paymentQrMediaValidation')){
        $('paymentQrMediaValidation').textContent=t(error.status===413||error.message==='admin_pwa_media_too_large'?'paymentQrTooLarge':'paymentQrValidation');$('paymentQrMediaValidation').hidden=false;
        $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=false);
      }else{
        managementDraft=null;releaseManagementMediaPreview();
        drawer('operationResult',statePanel(error.message==='payment_qr_required'?'paymentQrMissing':error.message==='no_active_trial'?'trialRiskInactive':error.status===409?'configChanged':error.status===403?'rejected':errorKey(error)),btn('close','close')+managementReread(draft));
      }
    }
  }
}
async function executeManagement(){
  if(!managementReview||signing||!state.actor)return;
  if(!supportsPasskey()){showNotice('passkeyUnsupported');return;}
  const review=managementReview,operation=structuredClone(review.operation),current=drawerId,at=epoch,control=new AbortController();
  if(operation.action!==managementAction(review.type,review.userOperation))return;
  signing=control;let submitted=false,awaitingNativePasskey=false;
  $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=true);
  try{
    const options=await api('auth/step-up/options',operation);
    if(current!==drawerId||at!==epoch||!state.actor)return;
    awaitingNativePasskey=true;
    const credential=await requestNativePasskey(options.publicKey,control);
    awaitingNativePasskey=false;
    if(current!==drawerId||at!==epoch||!state.actor)return;
    await api('auth/step-up/verify',{step_up_id:options.step_up_id,credential:serialize(credential)});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    submitted=true;
    const command={...review.executePayload,step_up_id:options.step_up_id};
    const result=review.type==='payment_qr'&&review.mediaFile
      ?await api('payment-qr/media/save',null,{rawBody:review.mediaFile,extraHeaders:{'X-Admin-PWA-Command':JSON.stringify(command)}})
      :review.type==='marketing'&&['desktop_promo','course_ad','course_ad_create'].includes(review.kind)&&review.mediaFile
      ?await api('marketing/media/save',null,{rawBody:review.mediaFile,extraHeaders:{'X-Admin-PWA-Command':encode(new TextEncoder().encode(JSON.stringify(command))),'X-Admin-PWA-Command-Encoding':'base64url'},timeoutMs:review.executePayload?.change?.operation==='replace_video'||review.executePayload?.change?.media_type==='video'?150000:15000})
      :await api(managementEndpoint(review.type,'save'),command);
    if(current!==drawerId||at!==epoch||!state.actor)return;
    if(review.type==='portfolio_adjustment'){
      const c=result.correction,command=review.executePayload;
      if(!result.command_id||c?.original_id!==review.ledgerId||c.kind!==command.kind||c.effective_at!==review.effectiveAt||
        !Number.isSafeInteger(c.reversal_id)||(command.kind==='reverse'?c.replacement_id!==null:!Number.isSafeInteger(c.replacement_id)))throw Error('invalid_ledger_correction');
      managementReview=null;managementDraft=null;
      showSavedAndDismiss();void loadFinancePortfolio();return;
    }
    if(review.type==='fx'){
      const command=review.executePayload,fx=result.fx;
      const confirmed=command.kind==='fx_auto'?fx?.auto_enabled===command.enabled:fx?.saved_rates?.[command.code]===command.rate;
      if(!result.command_id||!confirmed||!/^[0-9a-f]{64}$/.test(fx.revision_hash||''))throw Error('invalid_fx_save');
      managementReview=null;managementDraft=null;
      showSavedAndDismiss();return;
    }
    if(review.type==='partner_settings'){
      if(!result.command_id||!/^[0-9a-f]{64}$/.test(result.revision_hash||'')||
        !samePartnerRates(result.settings,review.executePayload.settings))throw Error('invalid_partner_settings_result');
      managementReview=null;managementDraft=null;
      showSavedAndDismiss();return;
    }
    if(review.type==='trial_revoke'){
      if(result.trial?.user_id!==review.userId||result.trial.trial_active!==false||!result.command_id)throw Error('invalid_trial_revoke_result');
      managementReview=null;managementDraft=null;returnFocus=$('trialRiskHeading');
      showSavedAndDismiss('trialRiskRevoked');
      void loadTrialRisk();return;
    }
    managementReview=null;managementDraft=null;
    if(['message','message_control'].includes(review.type)||review.type==='campaign'&&result.job_id){
      showSavedAndDismiss();return;
    }
    const saved=review.type==='campaign'?result.campaign:review.type==='delivery'?result.delivery:['payout','payout_completion'].includes(review.type)?result.payout:review.type==='partner'?result.partner:review.type==='notice'?result.template:review.type==='price'?result.price:review.type==='payment_qr'?result.qr:review.type==='marketing'?{kind:review.kind,...result.result}:review.type==='channel'?result.channel:review.type==='portfolio'?result.transaction:review.type==='user'?result:result.setting;
    if(review.type==='user'&&result.deleted){state.rows=state.rows.filter(row=>row.user_id!==result.user_id);render();}
    if(['portfolio','portfolio_time'].includes(review.type)&&state.route==='payments'&&state.financeTab==='portfolio')void loadFinancePortfolio();
    showSavedAndDismiss();
  }catch(error){
    if(current!==drawerId||at!==epoch||!state.actor)return;
    managementReview=null;
    if(!submitted&&awaitingNativePasskey&&['NotAllowedError','AbortError'].includes(error.name)){
      $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=false);showNotice('passkeyCancelled');return;
    }
    if(keepHelpContactConflict(error)||!submitted&&keepManagementDraftOnTransportFailure(error))return;
    managementDraft=null;
    releaseManagementMediaPreview();
    const rejected=[400,403,404,409,413,422,429].includes(error.status)||['course_ad_video_unavailable','course_ad_video_busy'].includes(error.message);
    const adMediaKind=review.type==='marketing'&&['course_ad','course_ad_create'].includes(review.kind),adVideo=review.executePayload?.change?.operation==='replace_video'||review.executePayload?.change?.media_type==='video';
    const failureKey=error.message==='no_active_trial'?'trialRiskInactive':review.type==='marketing'&&review.kind==='desktop_promo'&&error.status===413
      ?'promoMediaTooLarge':review.type==='marketing'&&review.kind==='desktop_promo'&&error.status===400
        ?'promoMediaValidation':adMediaKind&&error.status===413
          ?(adVideo?'courseAdVideoTooLarge':'courseAdMediaTooLarge'):adMediaKind&&error.status===422
          ?'courseAdVideoInvalid':adMediaKind&&error.message==='course_ad_video_unavailable'
            ?'courseAdVideoUnavailable':adMediaKind&&error.message==='course_ad_video_busy'
              ?'courseAdVideoBusy':adMediaKind&&error.status===400
          ?(adVideo?'courseAdVideoValidation':'courseAdMediaValidation'):review.type==='payment_qr'&&error.status===413
            ?'paymentQrTooLarge':review.type==='payment_qr'&&error.status===400
              ?'paymentQrValidation':review.type==='payment_qr'&&error.status===502
                ?'paymentQrUploadFailed':error.status===409?'configChanged':error.status===403?'rejected':submitted&&!rejected?'configUncertain':errorKey(error);
    drawer('operationResult',statePanel(failureKey),btn('close','close')+managementReread(review));
  }finally{if(signing===control)signing=null;}
}

function localCourseDate(value){
  const d=value?new Date(value):new Date(Date.now()+3*86400000);
  if(!Number.isFinite(d.getTime()))return '';
  return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);
}
async function courseSettings(){
  closeDrawer();const current=drawerId,at=epoch;
  drawer('courseAccess',statePanel('loading'));
  try{
    const data=await api('course-access/read',{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    coursePolicyRevision=data.revision_hash;
    const policy=data.course_access,selected=policy.mode==='free_until'?'free_until':'subscription';
    const body=`<div class="form-field"><label for="courseMode">${esc(t('courseMode'))}</label><select class="input" id="courseMode"><option value="subscription" ${selected==='subscription'?'selected':''}>${esc(t('courseSubscription'))}</option><option value="free_until" ${selected==='free_until'?'selected':''}>${esc(t('courseFreeUntil'))}</option></select></div>
      <div class="form-field" id="courseUntilField" ${selected!=='free_until'?'hidden':''}><label for="courseUntil">${esc(t('courseUntil'))}</label><input class="input" type="datetime-local" id="courseUntil" value="${esc(localCourseDate(policy.free_until))}"></div>
      <p class="source-note">${esc(t('courseHint'))}</p>${policy.saved_at?`<p class="source-note">${esc(t('updated'))}: ${esc(date(policy.saved_at))}</p>`:''}`;
    drawer('courseAccess',body,btn('saveChanges','coursePrepare','primary'),'sheet-drawer');
  }catch(error){
    if(current!==drawerId||at!==epoch||!state.actor)return;
    drawer('courseAccess',statePanel(errorKey(error)),btn('close','close')+btn('retry','courseSettings','primary'));
  }
}
async function prepareCoursePolicy(){await singleEditorAction(prepareCoursePolicyCommand);}
async function prepareCoursePolicyCommand(){
  if(!state.actor||signing)return;
  $('managementDraftStatus')?.remove();
  const mode=$('courseMode')?.value,input=$('courseUntil');
  if(!['subscription','free_until'].includes(mode))return;
  let freeUntil=null;
  if(mode==='free_until'){
    if(!input?.value)return;
    const parsed=new Date(input.value),now=Date.now();
    if(!Number.isFinite(parsed.getTime())||parsed.getTime()<=now||parsed.getTime()>now+365*86400000){showNotice('error');return;}
    freeUntil=parsed.toISOString();
  }
  const current=drawerId,at=epoch;
  $('drawerFoot')?.querySelectorAll('button').forEach(b=>b.disabled=true);
  try{
    const data=await api('course-access/prepare',{mode,free_until:freeUntil});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    confirmation=Object.freeze(structuredClone(data.operation));
    if(confirmation.action!=='course.access_policy'||confirmation.target!=='global')throw Error('invalid_policy');
    if(confirmation.payload.expected_hash!==coursePolicyRevision)throw new ApiError('confirmation_changed',409);
    await executeCoursePolicy();
  }catch(error){
    if(current!==drawerId||at!==epoch||!state.actor)return;
    confirmation=null;
    if(keepEditorOnTransportFailure(error))return;
    drawer('courseAccess',statePanel(error.status===409?'changed':errorKey(error)),
      btn('close','close')+btn('retry','courseSettings','primary'));
  }
}
async function executeCoursePolicy(){
  if(confirmation?.action!=='course.access_policy'||!supportsPasskey()||signing)return;
  const operation=structuredClone(confirmation),current=drawerId,at=epoch,control=new AbortController();
  signing=control;let submitted=false;
  $('drawerFoot')?.querySelectorAll('button').forEach(b=>b.disabled=true);
  try{
    const options=await api('auth/step-up/options',operation);
    if(current!==drawerId||at!==epoch)return;
    const credential=await requestNativePasskey(options.publicKey,control);
    if(current!==drawerId||at!==epoch)return;
    await api('auth/step-up/verify',{step_up_id:options.step_up_id,credential:serialize(credential)});
    if(current!==drawerId||at!==epoch)return;
    submitted=true;
    const result=await api('course-access/save',{...operation.payload,step_up_id:options.step_up_id});
    if(current!==drawerId||at!==epoch)return;
    confirmation=null;
    const policy=result.course_access;
    if(courseData&&state.route==='course')courseData.course_access=structuredClone(policy);
    showSavedAndDismiss('courseSaved');
  }catch(error){
    if(current!==drawerId||at!==epoch)return;
    confirmation=null;
    if(!submitted&&['NotAllowedError','AbortError'].includes(error.name)){showNotice('passkeyCancelled');return;}
    if(!submitted&&keepEditorOnTransportFailure(error))return;
    const rejected=[400,403,404,409].includes(error.status);
    drawer('courseAccess',statePanel(error.status===409?'changed':submitted&&!rejected?'uncertain':errorKey(error)),
      btn('close','close')+btn('courseAccess','courseSettings','primary'));
  }finally{if(signing===control)signing=null;}
}


async function hsk30Settings(){
  closeDrawer();const current=drawerId,at=epoch;
  drawer('hsk30Settings',statePanel('loading'));
  try{
    const data=await api('hsk30/read',{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const policy=data.hsk30;hsk30Baseline=structuredClone(policy);
    if(!Array.isArray(policy.available_levels)||!Array.isArray(policy.live_levels))throw Error('invalid_hsk30');
    const levels=policy.available_levels.map(level=>`<label class="level-chip"><input type="checkbox" data-hsk30-level="${esc(level)}" ${policy.live_levels.includes(level)?'checked':''}><span>${esc(/^nhsk\d$/i.test(level)?'HSK '+level.slice(-1):level.toUpperCase())}</span></label>`).join('');
    const body=boolSelect('hsk30Enabled','hsk30Enabled',policy.enabled)+boolSelect('hsk30Pay','hsk30PaymentEnabled',policy.unlock_payment_enabled)
      +`<div class="form-field"><label for="hsk30Price">${esc(t('hsk30Price'))}</label><div class="unit-input"><input class="input" id="hsk30Price" type="number" inputmode="numeric" min="1" max="10000" step="1" value="${esc(policy.unlock_price_tjs)}" required><span>TJS</span></div></div>
      <fieldset class="form-field"><legend>${esc(t('hsk30Levels'))}</legend><div class="level-chips">${levels}</div></fieldset><p class="source-note">${esc(t('hsk30Note'))}</p>`;
    drawer('hsk30Settings',body,btn('saveChanges','hsk30Prepare','primary'),'sheet-drawer');
  }catch(error){
    if(current!==drawerId||at!==epoch||!state.actor)return;
    drawer('hsk30Settings',statePanel(errorKey(error)),btn('close','close')+btn('retry','hsk30Settings','primary'));
  }
}
async function prepareHsk30Settings(){
  if(!$('hsk30Price')?.reportValidity())return;
  await singleEditorAction(prepareHsk30SettingsCommand);
}
async function prepareHsk30SettingsCommand(){
  if(!state.actor||signing)return;
  $('managementDraftStatus')?.remove();
  const priceInput=$('hsk30Price');
  if(!priceInput?.reportValidity())return;
  const price=Number(priceInput.value);
  if(!Number.isInteger(price)||price<1||price>10000)return;
  const levels=[...document.querySelectorAll('[data-hsk30-level]')].filter(x=>x.checked).map(x=>x.dataset.hsk30Level);
  const policy={enabled:$('hsk30Enabled')?.value==='true',
    unlock_payment_enabled:$('hsk30Pay')?.value==='true',
    unlock_price_tjs:price,live_levels:levels};
  const current=drawerId,at=epoch;
  $('drawerFoot')?.querySelectorAll('button').forEach(b=>b.disabled=true);
  try{
    const response=await api('hsk30/prepare',policy);
    if(current!==drawerId||at!==epoch||!state.actor)return;
    confirmation=Object.freeze(structuredClone(response.operation));
    if(confirmation.action!=='hsk30.settings'||confirmation.target!=='global')throw Error('invalid_hsk30');
    if(JSON.stringify(response.current)!==JSON.stringify(hsk30Baseline))throw new ApiError('confirmation_changed',409);
    await executeHsk30Settings();
  }catch(error){
    if(current!==drawerId||at!==epoch||!state.actor)return;
    confirmation=null;
    if(keepEditorOnTransportFailure(error))return;
    drawer('hsk30Settings',statePanel(error.status===409?'changed':errorKey(error)),
      btn('close','close')+btn('retry','hsk30Settings','primary'));
  }
}
async function executeHsk30Settings(){
  if(confirmation?.action!=='hsk30.settings'||!supportsPasskey()||signing)return;
  const operation=structuredClone(confirmation),current=drawerId,at=epoch,control=new AbortController();
  signing=control;let submitted=false;
  $('drawerFoot')?.querySelectorAll('button').forEach(b=>b.disabled=true);
  try{
    const options=await api('auth/step-up/options',operation);
    if(current!==drawerId||at!==epoch)return;
    const credential=await requestNativePasskey(options.publicKey,control);
    if(current!==drawerId||at!==epoch)return;
    await api('auth/step-up/verify',{step_up_id:options.step_up_id,credential:serialize(credential)});
    if(current!==drawerId||at!==epoch)return;
    submitted=true;
    const result=await api('hsk30/save',{...operation.payload,step_up_id:options.step_up_id});
    if(current!==drawerId||at!==epoch)return;
    confirmation=null;
    const p=result.hsk30;
    if(courseData&&state.route==='course')courseData.hsk30=structuredClone(p);
    showSavedAndDismiss('hsk30Saved');
  }catch(error){
    if(current!==drawerId||at!==epoch)return;
    confirmation=null;
    if(!submitted&&['NotAllowedError','AbortError'].includes(error.name)){showNotice('passkeyCancelled');return;}
    if(!submitted&&keepEditorOnTransportFailure(error))return;
    const rejected=[400,403,404,409].includes(error.status);
    drawer('hsk30Settings',statePanel(error.status===409?'changed':submitted&&!rejected?'uncertain':errorKey(error)),
      btn('close','close')+btn('hsk30Settings','hsk30Settings','primary'));
  }finally{if(signing===control)signing=null;}
}

const LAVA_ADMIN_PROMO_SLOTS=3;
const LAVA_TERMS=[['1_month','lavaTerm1','MONTHLY'],['3_months','lavaTerm3','PERIOD_90_DAYS'],['6_months','lavaTerm6','PERIOD_180_DAYS'],['12_months','lavaTerm12','PERIOD_YEAR']];
function lavaAdminPromoEntries(config){
  return Object.entries(config?.promo_codes||{}).filter(([key])=>key.startsWith('admin_campaign:'));
}
function lavaErrorKey(error){
  const key='lavaErr_'+(error?.message||'');
  return adminCopy[key]?key:errorKey(error);
}
function lavaCheckLabel(code){
  if(String(code).startsWith('offer_')){const term=LAVA_TERMS.find(([plan])=>'offer_'+plan===code);return t('lavaCheck_offer')+(term?' · '+t(term[1]):'');}
  const key='lavaCheck_'+code;return adminCopy[key]?t(key):code;
}
function lavaStatusLabel(status){const key='lavaStatus_'+status;return adminCopy[key]?t(key):status;}
function lavaWebhookWarning(status){
  const failed=Date.parse(status?.last_auth_failure_at||''),accepted=Date.parse(status?.last_webhook_at||'');
  if(!Number.isFinite(failed)||(Number.isFinite(accepted)&&accepted>=failed))return '';
  const reason=['missing_key','key_mismatch','ip_not_allowed'].includes(status?.last_auth_failure_reason)
    ?status.last_auth_failure_reason:'unknown';
  return '<section class="lava-auth-warning" role="alert"><strong>'+esc(t('lavaWebhookAuthProblem'))+'</strong>'
    +'<span>'+esc(t('lavaWebhookAuth_'+reason))+'</span>'
    +'<small>'+esc(date(status.last_auth_failure_at))+'</small></section>';
}
function lavaOfferOptions(catalog,plan,periodicity,currency,selected){
  const rows=(catalog?.offers||[]).map(offer=>{
    const prices=[currency,...["USD","RUB"].filter(code=>code!==currency)].map(code=>
      (offer.prices||[]).find(p=>p.currency===code&&p.periodicity===periodicity&&p.amount!=null)).filter(Boolean);
    const label=(offer.offer_name||offer.offer_id.slice(0,8))+' · '+(offer.product_title||'')+(prices.length?' — '+prices.map(price=>price.amount+' '+price.currency).join(' / '):'');
    return '<option value="'+esc(offer.offer_id)+'" '+(offer.offer_id===selected?'selected':'')+'>'+esc(label)+'</option>';
  });
  if(selected&&!(catalog?.offers||[]).some(offer=>offer.offer_id===selected))
    rows.unshift('<option value="'+esc(selected)+'" selected>'+esc(selected)+'</option>');
  return '<option value="" '+(selected?'':'selected')+'>'+esc(t('lavaOfferNone'))+'</option>'+rows.join('');
}
function lavaCurrencySelection(config){
  const enabled=config.enabled_currencies||['USD','RUB'];
  return enabled.length===2?'both':enabled[0];
}
function lavaCurrencyPolicy(selection,legacyDefault){
  const enabled_currencies=selection==='both'?['USD','RUB']:[selection];
  const currency=selection==='both'?(['USD','RUB'].includes(legacyDefault)?legacyDefault:'USD'):selection;
  return {currency,enabled_currencies};
}
function lavaRegionalCatalog(config,preflight){
  const available=(preflight?.checks||[]).some(check=>check.code==='api_access'&&check.ok===true);
  const enabled=config.enabled_currencies||['USD','RUB'];
  const rows=LAVA_TERMS.map(([plan,label,periodicity])=>{
    const term=config.plans?.[plan];
    const offer=available&&(preflight.offers||[]).find(row=>row.offer_id===term?.offer_id&&row.product_type==='SUBSCRIPTION');
    const priceFor=currency=>{
      if(!term?.enabled||!enabled.includes(currency))return t('lavaDisabled');
      if(!available)return '—';
      const price=(offer?.prices||[]).find(row=>row.currency===currency&&row.periodicity===periodicity&&row.amount!=null);
      if(!price)return t('lavaCatalogPriceMissing');
      return Number(price.amount)>0?price.amount:price.amount+' · '+t('lavaNotSellable');
    };
    return '<tr data-lava-catalog-plan="'+plan+'"><th scope="row">'+esc(t(label))+'</th>'+
      ['USD','RUB'].map(code=>'<td>'+esc(priceFor(code))+'</td>').join('')+'</tr>';
  });
  return '<section class="lava-list" aria-labelledby="lavaRegionalCatalog"><h3 id="lavaRegionalCatalog">'+esc(t('lavaRegionalCatalog'))+'</h3>'+
    (available?'':'<p>'+esc(t('unavailable'))+'</p>')+
    '<div class="table-wrap"><table class="data-table lava-compact-table"><thead><tr><th scope="col">'+esc(t('lavaTerms'))+'</th>'+
    '<th scope="col">USD</th><th scope="col">RUB</th></tr></thead><tbody>'+rows.join('')+'</tbody></table></div></section>';
}
async function lavaSettings(){
  closeDrawer();const current=drawerId,at=epoch;
  drawer('lavaSettings',statePanel('loading'));
  try{
    const [data,catalog]=await Promise.all([api('lava/read',{}),api('lava/catalog',{},{timeoutMs:25000}).catch(()=>null)]);
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const lava=data.lava,config=lava.config,preflight=catalog?.preflight||null;
    lavaBaseline=structuredClone(config);
    const checks=(preflight?.checks||[]).map(check=>'<li class="'+(check.ok?'ok':'bad')+'">'+(check.ok?'✓ ':'✕ ')+esc(lavaCheckLabel(check.code))+'</li>').join('');
    const status='<section class="lava-status"><h3>'+esc(t('lavaConnection'))+'</h3><ul class="lava-checks">'+(checks||'<li class="bad">✕ '+esc(t('lavaErr_lava_provider_unavailable'))+'</li>')+'</ul>'
      +'<p class="source-note">'+esc(t('lavaLastWebhook'))+': '+esc(lava.status.last_webhook_at?date(lava.status.last_webhook_at):t('lavaNever'))+'</p></section>'
      +lavaWebhookWarning(lava.status);
    const option=(value,label,selected)=>'<option value="'+value+'" '+(selected?'selected':'')+'>'+esc(t(label))+'</option>';
    const mode='<div class="form-field"><label for="lavaMode">'+esc(t('lavaMode'))+'</label><select id="lavaMode" class="input">'
      +option('manual_only','lavaModeManual',config.checkout_mode==='manual_only')+option('both','lavaModeBoth',config.checkout_mode==='both')
      +option('lava_only','lavaModeLava',config.checkout_mode==='lava_only')+'</select></div>';
    const currency='<div class="form-field"><label for="lavaCurrency">'+esc(t('lavaCurrency'))+'</label><select id="lavaCurrency" class="input">'
      +[['USD','USD'],['RUB','RUB'],['both','USD + RUB']].map(([code,label])=>'<option value="'+code+'" '+(lavaCurrencySelection(config)===code?'selected':'')+'>'+label+'</option>').join('')+'</select></div>';
    const terms=LAVA_TERMS.map(([plan,label,periodicity])=>{
      const term=config.plans?.[plan]||{enabled:false,offer_id:''};
      const offer=preflight
        ?'<select class="input" id="lavaOffer_'+plan+'" aria-label="'+esc(t('lavaOffer'))+'">'+lavaOfferOptions(preflight,plan,periodicity,config.currency,term.offer_id||'')+'</select>'
        :'<input class="input" id="lavaOffer_'+plan+'" maxlength="36" autocomplete="off" spellcheck="false" aria-label="'+esc(t('lavaOffer'))+'" value="'+esc(term.offer_id||'')+'">';
      return '<div class="lava-term"><label class="lava-term-toggle"><input type="checkbox" id="lavaOn_'+plan+'" '+(term.enabled?'checked':'')+'> '+esc(t(label))+'</label>'+offer+'</div>';
    }).join('');
    const promos=config.promo_codes||{};
    const promoInput=(id,value)=>'<input class="input" id="'+id+'" maxlength="36" autocomplete="off" spellcheck="false" autocapitalize="characters" placeholder="'+esc(t('lavaPromoCode'))+'" value="'+esc(value||'')+'">';
    const adminPromos=lavaAdminPromoEntries(config);
    const adminRows=Array.from({length:LAVA_ADMIN_PROMO_SLOTS},(_,index)=>{
      const [key,code]=adminPromos[index]||['',''];
      return '<div class="lava-term"><input class="input" id="lavaPromoPct_'+index+'" type="number" min="1" max="90" step="1" inputmode="numeric" placeholder="'+esc(t('lavaPromoPercent'))+'" value="'+esc(key?key.split(':')[1]:'')+'">'+promoInput('lavaPromoAdmin_'+index,code)+'</div>';
    }).join('');
    const promo='<fieldset class="form-field"><legend>'+esc(t('lavaPromo'))+'</legend><p class="source-note">'+esc(t('lavaPromoHint'))+'</p>'
      +'<div class="lava-term"><span class="lava-term-toggle">'+esc(t('lavaPromoReferral'))+'</span>'+promoInput('lavaPromoReferral',promos['referral:20'])+'</div>'
      +'<div class="lava-term"><span class="lava-term-toggle">'+esc(t('lavaPromoFeedback'))+'</span>'+promoInput('lavaPromoFeedback',promos['feedback_price_offer:20'])+'</div>'
      +'<div class="lava-term"><span class="lava-term-toggle">PWA Exit Offer · 20%</span>'+promoInput('lavaPromoExit',promos['exit_offer:20'])+'</div>'
      +'<p class="source-note">'+esc(t('lavaPromoAdmin'))+'</p>'+adminRows+'</fieldset>';
    const body=status+mode+currency+'<fieldset class="form-field"><legend>'+esc(t('lavaTerms'))+'</legend>'+terms+'</fieldset>'+
      lavaRegionalCatalog(config,preflight)+promo;
    drawer('lavaSettings',body,btn('saveChanges','lavaPrepare','primary'));
  }catch(error){
    if(current!==drawerId||at!==epoch||!state.actor)return;
    drawer('lavaSettings',statePanel(lavaErrorKey(error)),btn('close','close')+btn('retry','lavaSettings','primary'));
  }
}
function lavaSettingsRequest(){
  const plans={};
  for(const [plan] of LAVA_TERMS)plans[plan]={enabled:$('lavaOn_'+plan)?.checked===true,offer_id:String($('lavaOffer_'+plan)?.value||'').trim().toLowerCase()};
  const promo_codes={...lavaBaseline?.promo_codes};
  // Edit the visible slots without replacing codes configured outside them.
  for(const [key] of lavaAdminPromoEntries(lavaBaseline).slice(0,LAVA_ADMIN_PROMO_SLOTS))delete promo_codes[key];
  const code=id=>String($(id)?.value||'').trim();
  for(const [key,id] of [
    ['referral:20','lavaPromoReferral'],
    ['feedback_price_offer:20','lavaPromoFeedback'],
    ['exit_offer:20','lavaPromoExit'],
  ]){
    const value=code(id);
    if(value)promo_codes[key]=value;
    else delete promo_codes[key];
  }
  for(let index=0;index<LAVA_ADMIN_PROMO_SLOTS;index++){
    const pct=Number($('lavaPromoPct_'+index)?.value),value=code('lavaPromoAdmin_'+index);
    if(value&&Number.isInteger(pct)&&pct>=1&&pct<=90)promo_codes['admin_campaign:'+pct]=value;
  }
  return {checkout_mode:$('lavaMode')?.value,...lavaCurrencyPolicy($('lavaCurrency')?.value,lavaBaseline?.currency),plans,
    promo_codes:Object.fromEntries(Object.entries(promo_codes).sort(([a],[b])=>a.localeCompare(b)))};
}
async function prepareLavaSettingsCommand(){
  if(!state.actor||signing)return;
  $('managementDraftStatus')?.remove();
  const request=lavaSettingsRequest();
  const current=drawerId,at=epoch;
  try{
    const response=await api('lava/prepare',request,{timeoutMs:25000});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    confirmation=Object.freeze(structuredClone(response.operation));
    if(confirmation.action!=='lava.settings'||confirmation.target!=='global')throw Error('invalid_lava');
    if(JSON.stringify(response.current)!==JSON.stringify(lavaBaseline))throw new ApiError('confirmation_changed',409);
    await executeLavaCommand('lava/save','lavaSettings',()=>showSavedAndDismiss('lavaSaved'));
  }catch(error){
    if(current!==drawerId||at!==epoch||!state.actor)return;
    confirmation=null;
    if(keepEditorOnTransportFailure(error))return;
    drawer('lavaSettings',statePanel(lavaErrorKey(error)),btn('close','close')+btn('retry','lavaSettings','primary'));
  }
}
async function executeLavaCommand(endpoint,retryAction,onDone){
  if(!String(confirmation?.action||'').startsWith('lava.')||!supportsPasskey()||signing)return;
  const operation=structuredClone(confirmation),current=drawerId,at=epoch,control=new AbortController();
  signing=control;let submitted=false;
  $('drawerFoot')?.querySelectorAll('button').forEach(b=>b.disabled=true);
  try{
    const options=await api('auth/step-up/options',operation);
    if(current!==drawerId||at!==epoch)return;
    const credential=await requestNativePasskey(options.publicKey,control);
    if(current!==drawerId||at!==epoch)return;
    await api('auth/step-up/verify',{step_up_id:options.step_up_id,credential:serialize(credential)});
    if(current!==drawerId||at!==epoch)return;
    submitted=true;
    const result=await api(endpoint,{...operation.payload,step_up_id:options.step_up_id},{timeoutMs:30000});
    if(current!==drawerId||at!==epoch)return;
    confirmation=null;
    await onDone(result);
  }catch(error){
    if(current!==drawerId||at!==epoch)return;
    confirmation=null;
    if(!submitted&&['NotAllowedError','AbortError'].includes(error.name)){showNotice('passkeyCancelled');return;}
    if(!submitted&&keepEditorOnTransportFailure(error))return;
    const rejected=[400,403,404,409].includes(error.status);
    drawer(retryAction,statePanel(submitted&&!rejected?'uncertain':lavaErrorKey(error)),
      btn('close','close')+btn('retry',retryAction,'primary'));
  }finally{if(signing===control)signing=null;}
}
function lavaInvoiceRow(row,actions){
  const who=row.user_id?'#'+row.user_id:(row.email||'—');
  const money=row.amount!=null?row.amount+' '+row.currency:'—';
  const amountKeys={paid:'lavaPaidAmount',expected:'lavaExpectedAmount'};
  const renewalKeys={active:'lavaEnabled',cancelled:'lavaDisabled',failed:'lavaStatus_failed'};
  const amountLabel=Object.hasOwn(amountKeys,row.amount_basis)?amountKeys[row.amount_basis]:'amount';
  const renewalKey=Object.hasOwn(renewalKeys,row.subscription_status)?renewalKeys[row.subscription_status]:null;
  const renewal=row.kind!=='renewal'&&(renewalKey||row.status==='paid')
    ?'<small>'+esc(t('lavaRenewalStatus'))+': '+esc(renewalKey?t(renewalKey):'—')+'</small>':'';
  const plan=LAVA_TERMS.find(([plan])=>plan===row.plan_type);
  const reasonKey='lavaReviewReason_'+row.review_reason;
  const reason=row.review_reason?(adminCopy[reasonKey]?t(reasonKey):t('lavaTechnicalReview')):'';
  return '<article class="lava-row" data-lava-invoice-state="'+esc(row.status)+'"><div><strong>'+esc(lavaStatusLabel(row.status))+'</strong>'
    +'<small>'+esc(t(amountLabel))+': '+esc(money)+'</small>'
    +'<small>'+esc(who)+(plan?' · '+esc(t(plan[1])):'')+' · '+esc(date(row.paid_at||row.created_at))+'</small>'
    +renewal+(reason?'<small>'+esc(reason)+'</small>':'')+'</div>'
    +(actions?'<div class="lava-row-actions">'+actions+'</div>':'')+'</article>';
}
function lavaRowButton(label,kind,row,extra=''){
  return '<button type="button" class="btn" data-lava-act="'+kind+'" data-lava-invoice="'+row.id+'" '+(row.user_id?'data-lava-user="'+row.user_id+'"':'')+' '+extra+'>'+esc(t(label))+'</button>';
}
async function lavaPayments(){
  closeDrawer();const current=drawerId,at=epoch;
  drawer('lavaPayments',statePanel('loading'));
  try{
    const data=await api('lava/read',{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const lava=data.lava,c=lava.counts||{};
    const metric=(label,value)=>'<div class="lava-metric"><span>'+esc(t(label))+'</span><strong>'+esc(String(value??'—'))+'</strong></div>';
    const metrics='<div class="lava-metrics">'+metric('lavaActiveSubs',c.active_subscriptions)+metric('lavaPaid30',c.paid_30d)+metric('lavaAwaitingCount',c.awaiting_payment)+metric('lavaUnsuccessfulCount',c.unsuccessful_payments)+metric('lavaQueued',c.queued_events)+metric('lavaReviewEvents',c.review_events)+'</div>';
    const attention=(lava.attention||[]).map(row=>{
      let actions='';
      if(row.status==='unmatched')actions=lavaRowButton('lavaLink','link',row);
      else if(row.status==='chargeback_open')actions=lavaRowButton('lavaChargebackWon','chargeback',row,'data-lava-outcome="won"')+lavaRowButton('lavaChargebackLost','chargeback',row,'data-lava-outcome="lost"');
      else actions=lavaRowButton('lavaRecheck','recheck',row);
      return lavaInvoiceRow(row,actions);
    }).join('');
    const recent=(lava.recent||[]).map(row=>lavaInvoiceRow(row,
      row.status==='paid'&&row.kind!=='renewal'&&row.user_id&&(!row.subscription_status||row.subscription_status==='active')
        ?lavaRowButton('lavaCancelRenewal','cancel',row):'')).join('');
    const awaiting=(lava.awaiting||[]).map(row=>lavaInvoiceRow(row,'')).join('');
    const unsuccessful=(lava.unsuccessful||[]).map(row=>lavaInvoiceRow(row,'')).join('');
    const group=(heading,hint,rows)=>rows?'<section class="lava-list"><h3>'+esc(t(heading))+'</h3>'
      +'<p class="source-note">'+esc(t(hint))+'</p>'+rows+'</section>':'';
    const body=metrics+lavaWebhookWarning(lava.status)
      +(attention?'<section class="lava-list"><h3>'+esc(t('lavaAttention'))+'</h3>'+attention+'</section>':'')
      +group('lavaAwaiting','lavaAwaitingHint',awaiting)
      +group('lavaUnsuccessful','lavaUnsuccessfulHint',unsuccessful)
      +'<section class="lava-list"><h3>'+esc(t('lavaRecent'))+'</h3>'+(recent||statePanel('empty'))+'</section>';
    drawer('lavaPayments',body,btn('close','close'));
  }catch(error){
    if(current!==drawerId||at!==epoch||!state.actor)return;
    drawer('lavaPayments',statePanel(lavaErrorKey(error)),btn('close','close')+btn('retry','lavaPayments','primary'));
  }
}
let lavaLinkInvoice=null;
async function lavaRowAction(kind,invoiceId,userId,outcome){
  if(!['recheck','link','cancel','chargeback'].includes(kind))return;
  if(kind==='link'){
    closeDrawer();lavaLinkInvoice=invoiceId;
    const plans=LAVA_TERMS.map(([plan,label])=>'<option value="'+plan+'">'+esc(t(label))+'</option>').join('');
    drawer('lavaLink','<div class="form-field"><label for="lavaLinkUser">'+esc(t('lavaUserId'))+'</label><input class="input" id="lavaLinkUser" type="number" min="1" step="1" inputmode="numeric" required></div>'
      +'<div class="form-field"><label for="lavaLinkPlan">'+esc(t('lavaTerms'))+'</label><select class="input" id="lavaLinkPlan">'+plans+'</select></div>',
      btn('lavaLink','lavaLinkPrepare','primary'));
    return;
  }
  const payload={kind};
  if(kind==='cancel')payload.user_id=userId;else payload.invoice_id=invoiceId;
  if(kind==='chargeback')payload.outcome=outcome;
  await singleEditorAction(()=>runLavaAction(payload));
}
async function prepareLavaLink(){
  const user=Number($('lavaLinkUser')?.value);
  if(!$('lavaLinkUser')?.reportValidity()||!Number.isInteger(user)||user<1||!lavaLinkInvoice)return;
  await runLavaAction({kind:'link',invoice_id:lavaLinkInvoice,user_id:user,plan_type:$('lavaLinkPlan')?.value});
}
async function runLavaAction(payload){
  if(!state.actor||signing)return;
  const current=drawerId,at=epoch;
  try{
    const prepared=await api('lava/prepare-action',payload);
    if(current!==drawerId||at!==epoch||!state.actor)return;
    confirmation=Object.freeze(structuredClone(prepared.operation));
    if(confirmation.action!=='lava.'+payload.kind)throw Error('invalid_lava');
    await executeLavaCommand('lava/action','lavaPayments',async result=>{
      const uncertain=['retry','failed','cancel_uncertain','needs_review'].includes(result.outcome);
      await lavaPayments();
      showNotice(uncertain?'lavaUncertain':'lavaDone');
    });
  }catch(error){
    if(current!==drawerId||at!==epoch||!state.actor)return;
    confirmation=null;
    drawer('lavaPayments',statePanel(lavaErrorKey(error)),btn('close','close')+btn('retry','lavaPayments','primary'));
  }
}

function summary(operation) {
  const p=operation.payload,s=p.expected;
  const fields=[['payment','#'+p.payment_id],['account',s.user_id],['plan',t(s.plan_type)],['amount',s.amount+' '+s.currency],['method',s.payment_method],['source',s.source],['submitted',date(s.submitted_at)]];
  if(s.local_amount)fields.push(['localAmount',s.local_amount+' '+(s.local_currency||'')]);
  if(s.discount_percent)fields.push(['discount',s.discount_percent+'% · '+s.discount_source]);
  if(p.reason)fields.push(['reason',p.reason]);
  return `<dl class="review-summary">${fields.map(([key,value])=>`<dt>${esc(t(key))}</dt><dd ${key==='amount'?'class="amount-value"':''}>${esc(value??'—')}</dd>`).join('')}</dl>`;
}
async function closePaymentReview(){
  const previous=drawerBack;
  drawerBack=null;
  if(previous){await previous();return;}
  closeDrawer();
}
function paymentReviewError(error){
  if(error.message==='payment_receipt_required')return 'receiptMissing';
  if(error.message==='payment_provider_managed')return 'lavaPayments';
  return errorKey(error);
}
async function review(paymentId,previous=null) {
  closeDrawer();const current=drawerId;reviewId=paymentId;drawerBack=previous;drawer('review',statePanel('loading'));
  try {
    const preview=await api('payments/inspect-review',{payment_id:paymentId});
    if(current!==drawerId||!state.actor)return;
    paymentPreview=Object.freeze(structuredClone(preview));confirmation=null;reviewChoice=null;receiptLoaded=false;
    const fingerprint=preview.expected.receipt_sha256;
    const reject=`<button type="button" class="btn danger" data-action="reject" disabled aria-describedby="paymentRejectField">${esc(t('rejectPayment'))}</button>`;
    const e=preview.expected,known=state.rows.find(item=>item.payment_id===paymentId);
    const field=(label,value)=>`<span class="u-mini-field"><small>${esc(t(label))}</small><b>${esc(value)}</b></span>`;
    const extra=(e.local_amount?field('localAmount',e.local_amount+' '+(e.local_currency||'')):'')+(e.discount_percent?field('discount',e.discount_percent+'% · '+e.discount_source):'');
    drawer('paymentDetailTitle',`<section class="panel payment-detail review-card"><div class="payment-detail-top"><strong>${esc(known?.name||(e.user_id?'#'+e.user_id:'—'))}</strong><b class="amount-value">${esc(money(e.amount,e.currency))}</b></div><span class="pill amber">${esc(t('pending'))}</span><div class="payment-detail-fields">${field('paymentId','#'+paymentId)}${field('account',e.user_id?'#'+e.user_id:'—')}${field('source',paymentMethodName(e.payment_method))}${field('paymentTariff',userSelectedDuration(e.plan_type))}${field('platform',paymentPlatform(e.source))}${field('paymentSent',date(e.submitted_at))}${extra}</div></section>
      <section class="panel review-receipt"><h3>${icon('shield')}${esc(t('protectedReceipt'))}</h3><p class="alert" id="receiptStatus" role="status">${esc(t(fingerprint?'loading':'receiptMissing'))}</p>${fingerprint?`<img class="receipt-image" id="receiptImage" alt="${esc(t('receipt'))}" hidden>`:''}</section>
      <div class="form-field" id="paymentRejectField"><label for="rejectReason">${esc(t('rejectReasonLabel'))}</label><textarea id="rejectReason" class="input textarea" rows="1" maxlength="300"></textarea></div>`,reject+btn('acceptPayment','approve','primary',true),'sheet-drawer review-drawer');
    if(fingerprint) {
      const image=$('receiptImage'),status=$('receiptStatus');
      const settleReceipt=loaded=>{
        if(current!==drawerId||!state.actor)return;
        receiptLoaded=loaded;
        image.hidden=!loaded;
        status.hidden=loaded;
        if(!loaded)status.textContent=t('receiptPreviewUnavailable');
        $('drawerFoot').querySelectorAll('[data-action="approve"],[data-action="reject"]').forEach(button=>button.disabled=!loaded);
      };
      image.onload=()=>settleReceipt(image.naturalWidth>0);
      image.onerror=()=>settleReceipt(false);
      image.src=`/api/admin/v1/payments/${paymentId}/receipt?receipt_sha256=${encodeURIComponent(fingerprint)}`;
    }
  } catch(error){if(current===drawerId&&state.actor)drawer('review',statePanel(paymentReviewError(error)));}
}
async function prepareDecision(decision){
  if(!receiptLoaded||!paymentPreview||!state.actor||managementPreparing||signing)return;
  const reason=$('rejectReason');
  if(decision==='reject'&&!reason.value.trim()){reason.setAttribute('aria-invalid','true');reason.focus();return;}
  reason.removeAttribute('aria-invalid');
  await singleEditorAction(()=>prepareDecisionCommand(decision));
}
async function prepareDecisionCommand(decision) {
  if(!receiptLoaded||!paymentPreview)return;
  const previous=paymentPreview, paymentId=reviewId, current=drawerId;
  const reason=decision==='reject'?$('rejectReason').value.trim():null;
  if(decision==='reject'&&!reason){$('rejectReason').focus();return;}
  let actual;
  try {actual=await api('payments/prepare-review',{payment_id:paymentId,decision,reason});}
  catch(error){
    if(current===drawerId&&state.actor){
      if(error.status===409)drawer('review',statePanel(paymentReviewError(error)));
      else showNotice(paymentReviewError(error));
    }
    return;
  }
  if(current!==drawerId||!state.actor)return;
  if(actual.action!=='payments.review'||actual.target!==String(paymentId)||actual.payload?.decision!==decision||
     actual.payload.payment_id!==paymentId||actual.payload.reason!==reason){drawer('review',statePanel('error'));return;}
  if(JSON.stringify(actual.payload.expected)!==JSON.stringify(previous.expected)){
    await review(paymentId,drawerBack);if(state.actor)showNotice('changed');return;
  }
  confirmation=Object.freeze(structuredClone(actual));reviewChoice=decision;
  await execute();
}
async function execute() {
  if(!confirmation||!receiptLoaded||!supportsPasskey()||
     !['approve','reject'].includes(reviewChoice)||
     confirmation.payload?.decision!==reviewChoice||
     confirmation.payload?.payment_id!==reviewId)return;
  const operation=structuredClone(confirmation), current=drawerId, authEpoch=epoch;
  $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=true);const control=new AbortController();signing=control;
  let submitted=false;
  try {
    const options=await api('auth/step-up/options',operation);
    if(current!==drawerId||authEpoch!==epoch)return;
    const credential=await requestNativePasskey(options.publicKey,control);
    if(current!==drawerId||authEpoch!==epoch)return;
    await api('auth/step-up/verify',{step_up_id:options.step_up_id,credential:serialize(credential)});
    if(current!==drawerId||authEpoch!==epoch)return;
    submitted=true;
    const result=await api('payments/review',{...operation.payload,step_up_id:options.step_up_id});
    if(current!==drawerId||authEpoch!==epoch)return;
    const intendedStatus=operation.payload.decision==='reject'?'rejected':'approved';
    if(result.status!==intendedStatus){
      confirmation=null;paymentPreview=null;reviewChoice=null;receiptLoaded=false;
      drawer('review',statePanel('uncertain'));await load();return;
    }
    confirmation=null;paymentPreview=null;reviewChoice=null;receiptLoaded=false;
    if(result.delivery_status==='attempted')showSavedAndDismiss('decisionSaved',closePaymentReview);
    else{
      const delivery=Object.hasOwn(deliveryStatusLabels,result.delivery_status)?deliveryStatusLabels[result.delivery_status]:'deliveryUncertain';
      drawer('decisionSaved',`<div class="state-panel"><h2>${esc(t(result.status))}</h2><p>#${esc(operation.payload.payment_id)}</p><p>${esc(t('deliveryStatus'))}: ${esc(t(delivery))}</p></div>`);
    }
    await load();
    void refreshInboxUnread();
  } catch(error) {
    if(current!==drawerId||authEpoch!==epoch)return;
    confirmation=null;
    if(!submitted){showNotice(paymentReviewError(error));return;}
    receiptLoaded=false;
    const denied=[400,403,404,409].includes(error.status);
    drawer('review',statePanel(denied?paymentReviewError(error):'uncertain'));
    await load();
    void refreshInboxUnread();
  } finally {if(signing===control)signing=null;}
}

function closeInboxAttachment(){
  const preview=inboxAttachment;inboxAttachment=null;
  if(!preview)return;
  preview.control.abort();
  if(preview.url)URL.revokeObjectURL(preview.url);
  preview.host.replaceChildren();preview.host.hidden=true;preview.host.removeAttribute('aria-busy');
  preview.button.setAttribute('aria-expanded','false');preview.button.textContent=t('viewAttachment');
}
async function viewInboxAttachment(button){
  if(inboxAttachment?.button===button){closeInboxAttachment();return;}
  closeInboxAttachment();
  const source=button.dataset.attachmentSource,id=Number(button.dataset.inboxAttachment);
  if(!['android','bot','release'].includes(source))return;
  const host=$(`inboxAttachment-${source}-${id}`);
  if(!state.actor||!Number.isSafeInteger(id)||id<1||id>2147483647||!host)return;
  const mediaTypes=source==='android'?['image/jpeg']:['image/jpeg','image/png','image/webp'];
  const maxBytes=source==='android'?550*1024:8*1024*1024;
  const current=drawerId,at=epoch,control=new AbortController();
  const preview={button,host,control,url:null};inboxAttachment=preview;
  const active=()=>inboxAttachment===preview&&current===drawerId&&at===epoch&&!!state.actor;
  host.hidden=false;host.setAttribute('aria-busy','true');host.innerHTML=`<p role="status">${esc(t('loading'))}</p>`;
  button.setAttribute('aria-expanded','true');button.textContent=t('hideAttachment');
  const timer=setTimeout(()=>control.abort(),15000);
  try{
    // Allowlisted first-party source only; never an attachment URL from a record.
    const response=await fetch(`/api/admin/v1/inbox/${source}/${id}/attachment`,{
      credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:mediaTypes.join(',')},signal:control.signal});
    if(!active())return;
    if(response.status===401){clearPrivate('signin');state.error='authExpired';render();return;}
    if(!response.ok||!mediaTypes.includes(response.headers.get('content-type')))throw new Error('unavailable');
    const blob=await response.blob();
    if(!active())return;
    if(!blob.size||blob.size>maxBytes)throw new Error('unavailable');
    const image=new Image();image.className='inbox-attachment-image';image.alt=t('inboxAttachment');
    image.onload=()=>{if(active()){host.setAttribute('aria-busy','false');image.scrollIntoView({block:'nearest'});}};
    image.onerror=()=>{
      if(!active())return;
      URL.revokeObjectURL(preview.url);preview.url=null;
      host.setAttribute('aria-busy','false');host.innerHTML=`<p role="status">${esc(t('unavailable'))}</p>`;
    };
    preview.url=URL.createObjectURL(blob);image.src=preview.url;host.replaceChildren(image);
  }catch(error){
    if(active()){host.setAttribute('aria-busy','false');host.innerHTML=`<p role="status">${esc(t('unavailable'))}</p>`;}
  }finally{clearTimeout(timer);}
}
const autoImportantSources=new Set(['payment','android','technical']);
// The backend only returns allowlisted classification codes; raw diagnostic
// payloads, stack traces and URLs must never be rendered in Admin PWA.
const technicalDescriptions=Object.freeze({
  onboarding_recovered_placement:'inboxTechOnboardingRecoveredPlacement',
  onboarding_recovered_timeout:'inboxTechOnboardingRecoveredTimeout',
  onboarding_recovered:'inboxTechOnboardingRecovered',
  onboarding_placement_required:'inboxTechOnboardingPlacement',
  onboarding_timeout:'inboxTechOnboardingTimeout',
  onboarding_unconfirmed:'inboxTechOnboardingUnconfirmed'
});
function inboxTechnicalSummary(row){
  const key=Object.prototype.hasOwnProperty.call(technicalDescriptions,row.technical_code)
    ?technicalDescriptions[row.technical_code]:'inboxTechUnknown';
  return t(key);
}
const diagnosticPlatforms={android:'analyticsAndroid',telegram:'analyticsTelegram',iphone_pwa:'analyticsIphonePwa',server:'diagBackend'};
function diagnosticTitle(row){
  const key=String(row.explanation_key||'');
  return t(/^diagFailure[A-Za-z0-9]+$/.test(key)?key:'diagFailureUnknown');
}
function diagnosticFeature(row){return t('diagFeature_'+row.feature_code);}
// NXT-011: which exception a learner-web JS incident groups. A page-level
// incident collects failures reported without an exception identity.
function diagnosticIdentity(row){
  if(row.grouping==='page')return t('diagUnknown');
  if(row.grouping!=='exception')return '';
  const sample=row.sample&&typeof row.sample==='object'?row.sample:null;
  const name=sample&&typeof sample.error_name==='string'&&/^[A-Za-z]{1,32}$/.test(sample.error_name)?sample.error_name:'';
  const first=sample&&Array.isArray(sample.locations)?sample.locations[0]:null;
  const file=first&&typeof first.path==='string'&&/^app\/static\/[A-Za-z0-9_.\/-]+\.js$/.test(first.path)?first.path.split('/').pop():'';
  return [name,file].filter(Boolean).join(' · ');
}
function diagnosticReopened(row){
  return row.reopened_at&&row.triage_status!=='resolved'
    ?[t('diagReopened'),date(row.reopened_at),row.reopened_version].filter(Boolean).join(' · '):'';
}
function inboxKind(row){
  if(row.source==='bot'&&row.feedback_parts?.topic==='stories')return t('inboxStoriesFeedbackTitle');
  if(row.source==='diagnostic')return diagnosticTitle(row);
  if(row.source==='technical'&&Object.prototype.hasOwnProperty.call(technicalDescriptions,row.technical_code))
    return t('inboxTechOnboardingTitle');
  if(row.source==='android'&&row.platform==='iphone_pwa')return t('inboxPwaReport');
  if(row.source==='bot'){
    if(row.platform==='android')return t('androidFeedback');
    if(row.platform==='iphone_pwa')return t('pwaFeedback');
  }
  const label=row.source==='payment'?'inboxPaymentReceipt':row.source==='android'?'inboxAndroid':row.source==='technical'?'inboxTechnical':row.source==='release'?'releaseFeedback':'botFeedback';
  return t(label);
}
function inboxPlatform(row){
  // Never attribute an unmarked payment to Android, Telegram or Desktop.
  if(row.source==='android')return row.platform==='iphone_pwa'?t('analyticsIphonePwa'):'Android';
  if(row.source==='technical')return 'Telegram Mini App';
  if(row.source==='diagnostic')return t(diagnosticPlatforms[row.platform]);
  if(row.source==='bot'||row.source==='release'){
    if(row.platform==='android')return 'Android';
    if(row.platform==='iphone_pwa')return t('analyticsIphonePwa');
    return 'Telegram бот';
  }
  return null;
}
function inboxTitle(row){return inboxKind(row)+(row.user_id?' · '+t('account')+' '+row.user_id:'');}
function inboxPreview(row){
  if(row.source==='technical')return inboxTechnicalSummary(row);
  const parts=row.feedback_parts||{};
  const paid=parts.paid===true;
  const phrases=[parts.liked?(paid?'💎 ':'👍 ')+parts.liked:null,parts.disliked?(paid?'🔎 ':'👎 ')+parts.disliked:null].filter(Boolean);
  return phrases.join(' · ')||row.message||
    (row.rating?row.rating+'/5':row.has_attachment?t('viewAttachment'):row.source==='payment'?t('inboxPaymentReceipt'):t('empty'));
}
function inboxEntry(row){
  const diagnostic=row.source==='diagnostic';
  const unread=row.triage_status==='new',important=diagnostic?row.triage_priority==='important':autoImportantSources.has(row.source);
  if(!['bot','release','android','payment','technical','diagnostic'].includes(row.source)||
     !Number.isSafeInteger(row.source_id)||row.source_id<1)return '';
  const platform=inboxPlatform(row);
  const kindIcon=icon(row.source==='android'?'device':row.source==='payment'?'credit':diagnostic||row.source==='technical'?'settings':'send');
  const reopened=diagnostic?diagnosticReopened(row):'';
  const summary=diagnostic?'<span class="inbox-row-meta"><span>'+esc(platform)+'</span><span>'+esc(diagnosticFeature(row))+
    '</span>'+(diagnosticIdentity(row)?'<span>'+esc(diagnosticIdentity(row))+'</span>':'')+
    '<span>×'+esc(number(row.occurrences))+'</span></span>'+
    (reopened?'<span class="inbox-row-preview">'+esc(reopened)+'</span>':''):
    '<span class="inbox-row-preview">'+esc(inboxPreview(row))+'</span>'+
    '<span class="inbox-row-meta"><span>'+esc(platform||t('unavailable'))+'</span>'+
    '<span>#'+esc(row.source_id)+'</span>'+(row.user_id?'<span>'+esc(t('account'))+' '+esc(row.user_id)+'</span>':'')+'</span>';
  return '<button type="button" class="inbox-minimal-row '+(unread?'is-unread':'is-read')+' '+(important?'is-important':'')+'"'+
    ' data-inbox-open="'+row.source+':'+row.source_id+'" aria-label="'+esc(inboxTitle(row))+'">'+
    '<span class="inbox-platform-icon" aria-hidden="true">'+kindIcon+'</span>'+
    '<span class="inbox-row-main"><span class="inbox-row-heading"><strong class="inbox-row-title">'+esc(inboxKind(row))+'</strong>'+
    '<time class="inbox-row-date">'+esc(date(row.created_at))+'</time></span>'+
    summary+'</span><span class="inbox-row-dot" aria-hidden="true"></span></button>';
}
// The last reported sample: allowlisted codes and first-party source
// coordinates of one receipt. A link is rendered only for the exact GitHub
// blob URL the server builds after verifying the asset against a commit.
const diagnosticSourceLink=/^https:\/\/github\.com\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+\/blob\/[0-9a-f]{40}\/app\/static\/[A-Za-z0-9_.\/-]+\.js#L[1-9][0-9]{0,6}$/;
function diagnosticPlace(place){
  if(!place||typeof place.path!=='string'||!/^app\/static\/[A-Za-z0-9_.\/-]+\.js$/.test(place.path)||
     !Number.isSafeInteger(place.line)||place.line<1)return '';
  const text=esc(place.path+':'+place.line+(Number.isSafeInteger(place.column)&&place.column>0?':'+place.column:''));
  return typeof place.source_url==='string'&&diagnosticSourceLink.test(place.source_url)
    ?'<a href="'+esc(place.source_url)+'" target="_blank" rel="noopener noreferrer">'+text+'</a>':text;
}
function diagnosticSample(row){
  const sample=row.sample&&typeof row.sample==='object'?row.sample:null;
  const script=['js_uncaught','js_rejection'].includes(row.failure_code);
  const code=(prefix,value)=>{
    const text=typeof value==='string'&&/^[a-z_]{1,32}$/.test(value)?t(prefix+value):'';
    return text==='—'?'':text;
  };
  const category=code('diagCategory_',sample&&sample.category)||t('diagUnknown');
  const places=(sample&&Array.isArray(sample.locations)?sample.locations:[]).slice(0,6).map(diagnosticPlace).filter(Boolean);
  const name=sample&&typeof sample.error_name==='string'&&/^[A-Za-z]{1,32}$/.test(sample.error_name)?sample.error_name:'';
  if(!script&&!name&&!places.length)return '<dl class="review-summary"><dt>'+esc(t('diagCategory'))+'</dt><dd>'+esc(category)+'</dd></dl>';
  const missing=esc(t('diagNotCaptured'));
  const rows=[
    ['diagErrorName',name?esc(name):missing],['diagCategory',esc(category)],
    ['diagReason',esc(code('diagReason_',sample&&sample.reason_code))||missing],
    ['diagLocation',places[0]||missing]
  ];
  if(places.length>1)rows.push(['diagFrames',places.slice(1).join('<br>')]);
  const heading=[t('diagSample'),sample?date(sample.received_at):'',sample&&sample.app_version].filter(Boolean).join(' · ');
  return '<p class="inbox-details-text">'+esc(heading)+'</p><dl class="review-summary">'+
    rows.map(([label,value])=>'<dt>'+esc(t(label))+'</dt><dd>'+value+'</dd>').join('')+'</dl>';
}
function diagnosticDetails(row){
  const channels=(row.channels||[]).map(channel=>channel==='play'?'Google Play':channel==='direct'?'Direct':'').filter(Boolean);
  const count=number(row.affected_accounts);
  const affected=row.affected_state==='unknown'?t('diagUnknown'):
    row.affected_state==='partial'?t('diagAtLeast').replace('{count}',count):count;
  const status=row.triage_status==='resolved'?fixText('fixed'):t(row.triage_status==='new'?'inboxStatusNew':'diagInvestigating');
  const facts=[
    ['platform',[inboxPlatform(row),...channels].join(' · ')],['diagFeature',diagnosticFeature(row)],
    ['diagVersions',[row.first_version,row.last_version].filter((v,i,a)=>v&&a.indexOf(v)===i).join(' → ')||'—'],
    ['diagFirstSeen',date(row.first_seen_at)],['diagLastSeen',date(row.last_seen_at)],
    ['diagOccurrences',number(row.occurrences)],['diagAffected',affected],
    ['diagPriority',t(row.triage_priority==='important'?'inboxImportant':'diagNormal')],['status',status]
  ];
  const reopened=diagnosticReopened(row);
  return '<div class="inbox-details"><div class="inbox-detail-heading"><span class="inbox-platform-icon">'+icon('settings')+
    '</span><div><h2>'+esc(diagnosticTitle(row))+'</h2></div></div>'+
    (reopened?'<p class="inbox-details-text">'+esc(reopened)+'</p>':'')+
    '<dl class="review-summary">'+facts.map(([label,value])=>'<dt>'+esc(t(label))+'</dt><dd>'+esc(value)+'</dd>').join('')+'</dl>'+
    diagnosticSample(row)+
    (row.triage_status==='resolved'?'':'<div class="inbox-detail-toolbar inbox-fix-toolbar">'+
      '<button type="button" class="btn primary" data-inbox-fixed="server" data-fix-source="diagnostic" data-fix-id="'+row.source_id+'">'+
      icon('check')+esc(fixText('fixed'))+'</button></div>')+'</div>';
}
function inboxDetails(row) {
  if(row.source==='diagnostic')return diagnosticDetails(row);
  const source=row.source,id=row.source_id,platform=inboxPlatform(row);
  const canView=(source==='android'?row.has_attachment:['bot','release'].includes(source)&&row.image_preview_available===true)
    &&Number.isSafeInteger(id)&&id>0&&id<=2147483647;
  const attachmentId='inboxAttachment-'+source+'-'+id;
  const parts=row.feedback_parts||{};
  const paid=source==='bot'&&parts.paid===true;
  const kindIcon=icon(source==='android'?'device':source==='payment'?'credit':source==='technical'?'settings':'send');
  const botTitleKey=paid?'inboxPaidFeedbackTitle':parts.topic==='stories'?'inboxStoriesFeedbackTitle':row.platform==='android'?'inboxAndroidFeedbackTitle':row.platform==='iphone_pwa'?'inboxPwaFeedbackTitle':'inboxBotFeedbackTitle';
  const title=source==='bot'?t(botTitleKey):inboxKind(row);
  const userId=Number.isSafeInteger(row.user_id)&&row.user_id>0?row.user_id:null;
  const info=source==='bot'||source==='release';
  const mode=row.mode==='qa'?t('questionAnswer'):row.mode==='course'?t('course'):row.mode;
  const ageLabelKey=row.platform==='android'||row.platform==='iphone_pwa'?'inboxPlatformAge':'inboxFeedbackAge';
  const fields=info?[
    ['👤',t('inboxFeedbackUser'),row.name],
    ['🆔',t('inboxFeedbackTelegramId'),row.telegram_id],
    ['🌐',t('language'),row.language],
    ['📚',t('level'),row.level?.toLowerCase()==='beginner'?t('messageBeginner'):row.level?.toUpperCase()],
    ['🎛',t('messageMode'),mode],
    ['⏱',t(ageLabelKey),Number.isSafeInteger(row.bot_days)?row.bot_days+' '+t('relativeDay'):null]
  ].filter(field=>field[2]!==null&&field[2]!==undefined&&field[2]!==''):[];
  const userInfo=fields.length?'<div class="inbox-feedback-person">'+fields.map(([emoji,label,value])=>
    '<div class="inbox-feedback-person-row"><span aria-hidden="true">'+emoji+'</span><span><strong>'+
    esc(label)+':</strong> '+esc(value)+'</span></div>').join('')+'</div>':'';
  const segment=(label,value,emoji)=>'<section class="inbox-feedback-answer"><h3><span aria-hidden="true">'+emoji+
    '</span> '+esc(label)+':</h3><p>'+esc(value||'—')+'</p></section>';
  const answers=source==='bot'?'<div class="inbox-feedback-answers">'+
    segment(t(paid?'inboxFeedbackWorth':'inboxFeedbackLiked'),parts.liked,paid?'💳':'👍')+
    segment(t(paid?'inboxFeedbackReason':'inboxFeedbackDisliked'),parts.disliked,paid?'🔍':'👎')+
    (!paid&&row.reward_granted!==null&&row.reward_granted!==undefined?
      '<p class="inbox-feedback-reward">🎁 '+esc(t('inboxFeedbackBonus'))+': <strong>'+
      esc(t(row.reward_granted?'inboxFeedbackGranted':'inboxFeedbackNotGranted'))+'</strong></p>':'')+
    '</div>':'<p class="inbox-details-text">'+esc(source==='technical'?inboxTechnicalSummary(row):row.message||(source==='payment'?t('inboxPaymentReceipt'):t('empty')))+'</p>';
  const androidFix=source==='android'&&userId&&row.triage_status!=='resolved'?
    '<div class="inbox-detail-toolbar inbox-fix-toolbar">'+
    '<button type="button" class="btn primary" data-inbox-fixed="server" data-fix-source="android" data-fix-id="'+id+'">'+
    icon('check')+esc(fixText('fixed'))+'</button>'+
    '<button type="button" class="btn" data-inbox-fixed="app_update" data-fix-source="android" data-fix-id="'+id+'">'+
    icon('device')+esc(fixText('apk'))+'</button></div>':'';
  const fixedStatus=source==='android'&&row.triage_status==='resolved'?
    '<p class="inbox-feedback-reward">'+esc(fixText('fixed'))+'</p>':'';
  const actions=info&&userId?'<div class="inbox-detail-toolbar">'+
    '<button type="button" class="btn primary" data-message-user="'+userId+'">'+icon('send')+esc(t('inboxFeedbackReply'))+'</button>'+
    '<button type="button" class="btn" data-user-detail="'+userId+'">'+icon('user')+esc(t('openProfile'))+'</button>'+
    '</div>':'';
  return '<div class="inbox-details">'+
    '<div class="inbox-detail-heading"><span class="inbox-platform-icon" aria-hidden="true">'+kindIcon+'</span>'+
    '<div><h2>'+(source==='bot'?'📝 ':'')+esc(title)+'</h2><time>'+esc(date(row.created_at))+'</time></div></div>'+
    '<div class="inbox-detail-meta"><span>'+esc(t('platform'))+': <strong>'+esc(platform||t('unavailable'))+'</strong></span>'+
    '<span>#'+esc(id)+'</span>'+(userId?'<span>'+esc(t('account'))+' '+esc(userId)+'</span>':'')+'</div>'+
    '<div class="inbox-detail-body">'+userInfo+answers+
    (row.rating?'<p class="inbox-rating">★ '+esc(row.rating)+'/5</p>':'')+
    (row.app_version?'<p class="inbox-extra">'+esc(row.app_version)+'</p>':'')+
    (row.screen?'<p class="inbox-extra">'+esc(row.screen)+'</p>':'')+'</div>'+
    (canView?'<button type="button" class="btn" data-inbox-attachment="'+id+'" data-attachment-source="'+source+
      '" aria-controls="'+attachmentId+'" aria-expanded="false">'+esc(t('viewAttachment'))+'</button>'+
      '<div class="inbox-attachment" id="'+attachmentId+'" aria-live="polite" hidden></div>':'')+
    fixedStatus+androidFix+actions+'</div>';
}
let currentInboxRows=[];
let activeInboxDetail=null,inboxFixing=false;
const fixLabels={fixed:'Тузатилди ✅',apk:'Янги версияда тузатилди 📲',confirm:'Муаммо ҳақиқатан ҳал қилинганини тасдиқлайсизми? Фойдаланувчига хабар юборилади.',queued:'Хатолик тузатилди. Фойдаланувчига хабар навбатга қўйилди ✅'};
const fixText=key=>fixLabels[key];
// Penpot «Хабар фильтрлари»: status, period, source and search of one bounded read.
const inboxFilterDefaults={status:'all',period:'all_time',source:'all',search:''};
let inboxFilter={...inboxFilterDefaults};
const inboxFilterSources=[['all','inboxSourceAll'],['payment','inboxSourcePayment'],['android','inboxSourceAndroid'],['bot','inboxSourceBot'],['release','inboxSourceRelease'],['technical','inboxSourceTechnical']];
function inboxFilterBar(){
  if(feedbackUserId||inboxSource!=='all')return '';
  const select=(id,label,options,value,visible)=>`<label class="inbox-select ${value!==options[0][0]?'is-active':''}"><span class="${visible?'':'screen-reader'}">${esc(t(label))}</span><select id="${id}" data-inbox-filter="${id.slice(5).toLowerCase()}">${options.map(([key,text])=>`<option value="${key}" ${key===value?'selected':''}>${esc(t(text))}</option>`).join('')}</select></label>`;
  const extra=inboxFilter.source!=='all'||inboxFilter.period!=='all_time';
  return `<div class="inbox-filters">${select('inboxStatus','status',[['all','inboxStatusAll'],['new','inboxStatusNew'],['resolved','inboxStatusResolved']],inboxFilter.status)}<button type="button" class="btn soft ${extra?'is-active':''}" data-inbox-filters aria-expanded="${extra}" aria-controls="inboxFilterPanel">${esc(t('filters'))}</button></div><div id="inboxFilterPanel" class="inbox-filter-fields" ${extra?'':'hidden'}>${select('inboxPeriod','period',[['all_time','all_time'],['weekly','weekly'],['monthly','monthly']],inboxFilter.period,true)}${select('inboxSource','source',inboxFilterSources,inboxFilter.source,true)}</div><form id="inboxSearchForm" class="inbox-search"><label class="screen-reader" for="inboxSearch">${esc(t('inboxSearch'))}</label><input id="inboxSearch" type="search" enterkeyhint="search" minlength="3" maxlength="80" value="${esc(inboxFilter.search)}" placeholder="${esc(t('inboxSearch'))}" autocomplete="off"></form>`;
}
async function applyInboxFilter(change){
  inboxFilter={...inboxFilter,...change};await inbox(null,null,'all',null,true);
}
function inboxRequest(before=null,userId=feedbackUserId,requestSignal=null) {
  const own=!userId&&inboxSource==='all',search=own&&inboxFilter.search.length>=3?inboxFilter.search:null;
  return api('inbox/list',{source:own?inboxFilter.source:inboxSource,priority:'all',status:own?inboxFilter.status:'all',period:own?inboxFilter.period:'all_time',
    search,user_id:userId,before,limit:30},{requestSignal});
}
function stopInboxRefresh(){
  clearTimeout(inboxRefreshTimer);inboxRefreshTimer=null;
  inboxRefreshControl?.abort();inboxRefreshControl=null;
}
function startInboxRefresh(){
  stopInboxRefresh();
  const at=epoch;
  const schedule=()=>{
    if(at===epoch&&state.actor&&navigator.onLine)
      inboxRefreshTimer=setTimeout(refresh,15000);
  };
  const refresh=async()=>{
    inboxRefreshTimer=null;
    if(at!==epoch||!state.actor||!navigator.onLine)return;
    // WebKit can obscure the PWA during a native signing sheet while the
    // existing visibility handler deliberately preserves that active session.
    if(document.hidden){schedule();return;}
    const control=new AbortController();inboxRefreshControl=control;
    try{
      if(busy||signing||inboxUpdating||inboxBulkReading)return;
      await refreshInboxUnread(control.signal);
      const scroller=$('drawerContent'),list=scroller?.querySelector('.inbox-minimal-list');
      // Never replace an open detail/receipt/editor, a focused row or older
      // pages while the admin is reading them. The bell still stays current.
      if(at!==epoch||!state.actor||!list||inboxWindowBefore||scroller.scrollTop>=40||inboxLoadingMore||
         inboxUpdating||inboxBulkReading||busy||signing||list.contains(document.activeElement))return;
      const nonce=inboxRequestNonce,userId=feedbackUserId;
      const data=await inboxRequest(null,userId,control.signal);
      if(at!==epoch||!state.actor||nonce!==inboxRequestNonce||!list.isConnected||
         inboxWindowBefore||scroller.scrollTop>=40||inboxLoadingMore||inboxUpdating||inboxBulkReading||busy||signing||
         list.contains(document.activeElement))return;
      const rows=Array.isArray(data.items)?data.items:[];
      if(JSON.stringify(currentInboxRows.slice(0,rows.length))===JSON.stringify(rows)&&
         (data.next_before||currentInboxRows.length===rows.length))return;
      currentInboxRows=rows;inboxNextCursor=data.next_before;
      renderInboxList(scroller.scrollTop);
    }catch(_){/* Keep the last verified list and badge when a read fails. */}
    finally{
      if(inboxRefreshControl===control)inboxRefreshControl=null;
      schedule();
    }
  };
  schedule();
}
function maybeLoadInbox(){
  const scroller=$('drawerContent');
  if(!scroller||!scroller.querySelector('.inbox-minimal-list')||inboxLoadingMore||!inboxNextCursor)return;
  if(scroller.scrollHeight-scroller.scrollTop-scroller.clientHeight<280)void loadMoreInbox();
}
const inboxRowKey=row=>row.source+':'+row.source_id;
const inboxRowCursor=row=>({created_at:row.created_at,source:row.source,source_id:row.source_id,
  unread:row.triage_status==='new',important:row.triage_priority==='important'});
function paymentInboxOrigin(row){
  const scroller=$('drawerContent');
  const index=currentInboxRows.indexOf(row),left=currentInboxRows[index-13];
  // Take a fresh window around the previous viewport anchor, not the
  // entire list from the newest page. Keep only cursor/position metadata.
  const before=left?inboxRowCursor(left):inboxWindowBefore;
  // Opening marks an unread receipt read. Its new sort position may be
  // many pages below the old one. An inclusive read-group boundary finds
  // that exact pending row without scanning all of the remaining unread.
  const readBefore=row.triage_status==='new'?{...inboxRowCursor(row),unread:false,
    ...(row.source_id<2147483647?{source_id:row.source_id+1}
      :{created_at:new Date(Date.parse(row.created_at)+1).toISOString()})}:null;
  const anchors=[inboxRowKey(row)];
  for(let i=1;i<=12;i++){
    if(currentInboxRows[index+i])anchors.push(inboxRowKey(currentInboxRows[index+i]));
    if(currentInboxRows[index-i])anchors.push(inboxRowKey(currentInboxRows[index-i]));
  }
  const button=[...scroller.querySelectorAll('[data-inbox-open]')].find(item=>item.dataset.inboxOpen===anchors[0]);
  return {epoch,userId:feedbackUserId,source:inboxSource,before,readBefore,anchors,
    offset:button?button.getBoundingClientRect().top-scroller.getBoundingClientRect().top:0,
    scrollTop:scroller.scrollTop};
}
function renderInboxList(scrollTop=0,origin=null){
  const body='<div class="inbox-shell inbox-minimal">'+
    (feedbackUserId?'<p class="inbox-account">'+esc(t('account'))+' #'+esc(feedbackUserId)+'</p>':'')+inboxFilterBar()+
    (!feedbackUserId&&inboxUnread?.unread_count?
      '<div class="inbox-bulk-tools"><button type="button" class="inbox-bulk-read" data-inbox-mark-all '+(inboxBulkReading?'disabled aria-busy="true"':'')+'>'+
      icon('check')+esc(t('inboxMarkAllRead'))+'</button></div>':'')+
    '<div class="inbox-minimal-list">'+(currentInboxRows.map(inboxEntry).join('')||statePanel('empty'))+'</div>'+
    '<p class="inbox-scroll-status" aria-live="polite" role="status"></p></div>';
  drawer(inboxSource==='diagnostic'?'inboxDiagnostic':'feedback',body,null,'inbox-drawer');
  const scroller=$('drawerContent');
  scroller.scrollTop=scrollTop;
  drawerBack=null;
  if(origin){
    const buttons=[...scroller.querySelectorAll('[data-inbox-open]')];
    const byKey=new Map(buttons.map(button=>[button.dataset.inboxOpen,button]));
    const anchor=origin.anchors.map(key=>byKey.get(key)).find(Boolean)||buttons[0];
    if(anchor){
      scroller.scrollTop+=anchor.getBoundingClientRect().top-scroller.getBoundingClientRect().top-origin.offset;
      anchor.focus({preventScroll:true});
    }
    // Programmatic restoration must not crawl all remaining cursor pages.
    // Continue with the normal near-bottom rule only on an actual scroll.
    const restoredScroll=scroller.scrollTop;
    scroller.addEventListener('scroll',()=>{if(scroller.scrollTop!==restoredScroll)maybeLoadInbox();},{passive:true});
  }else{
    scroller.addEventListener('scroll',maybeLoadInbox,{passive:true});
    requestAnimationFrame(()=>{if(scroller.isConnected)maybeLoadInbox();});
  }
}
async function loadMoreInbox(){
  if(inboxLoadingMore||!inboxNextCursor||!state.actor)return;
  const scroller=$('drawerContent'),list=scroller?.querySelector('.inbox-minimal-list');
  if(!list)return;
  const at=epoch,nonce=inboxRequestNonce,before=inboxNextCursor,status=scroller.querySelector('.inbox-scroll-status');
  inboxLoadingMore=true;
  if(status)status.textContent=t('loading');
  let success=false;
  try{
    const data=await inboxRequest(before);
    if(at!==epoch||nonce!==inboxRequestNonce||!list.isConnected||!state.actor)return;
    const seen=new Set(currentInboxRows.map(row=>row.source+':'+row.source_id));
    const added=(Array.isArray(data.items)?data.items:[]).filter(row=>!seen.has(row.source+':'+row.source_id));
    currentInboxRows.push(...added);
    list.insertAdjacentHTML('beforeend',added.map(inboxEntry).join(''));
    inboxNextCursor=added.length&&JSON.stringify(data.next_before)!==JSON.stringify(before)?data.next_before:null;
    if(status)status.textContent='';
    success=true;
  }catch(_){
    if(at===epoch&&nonce===inboxRequestNonce&&status?.isConnected)status.textContent=t('error');
  }finally{
    if(at===epoch&&nonce===inboxRequestNonce){
      inboxLoadingMore=false;
      if(success)requestAnimationFrame(()=>{if(list.isConnected)maybeLoadInbox();});
    }
  }
}
async function markAllInboxRead(){
  if(inboxBulkReading||!state.actor||feedbackUserId!==null)return;
  inboxBulkReading=true;
  const at=epoch,nonce=inboxRequestNonce,button=document.querySelector('[data-inbox-mark-all]');
  if(button){button.disabled=true;button.setAttribute('aria-busy','true');}
  let cutoff=null,done=false,problem=false;
  try{
    // Each response updates at most 200 rows; the initial server cutoff
    // ensures messages arriving during the reset remain unread.
    for(let i=0;i<250;i++){
      const data=await api('inbox/mark-all-read',{cutoff});
      if(at!==epoch||nonce!==inboxRequestNonce||!state.actor)return;
      if(typeof data.cutoff!=='string'||typeof data.has_more!=='boolean'||
         !Number.isSafeInteger(data.updated)||data.updated<0)throw new Error('invalid_bulk_read');
      cutoff=data.cutoff;
      if(!data.has_more){done=true;break;}
      if(data.updated===0)throw new Error('stalled_bulk_read');
    }
    if(at!==epoch||nonce!==inboxRequestNonce||!state.actor)return;
    if(!done)problem=true;
  }catch(error){problem=true;}
  finally{
    inboxBulkReading=false;
    if(at===epoch&&nonce===inboxRequestNonce&&state.actor){
      await refreshInboxUnread();
      if(document.querySelector('.inbox-minimal-list'))await inbox(null,feedbackUserId,inboxSource);
      showNotice(problem?'inboxActionError':'inboxSaved');
    }
  }
}
async function resolveInboxFix(source,id,mode){
  const diagnostic=source==='diagnostic';
  if(inboxFixing||!state.actor||!['android','diagnostic'].includes(source)||
     !(diagnostic?mode==='server':['server','app_update'].includes(mode)))return;
  const row=currentInboxRows.find(item=>item.source===source&&item.source_id===id);
  if(!row||row.triage_status==='resolved'||(!diagnostic&&(!Number.isSafeInteger(row.user_id)||row.user_id<1)))return;
  if(!diagnostic&&!window.confirm(fixText('confirm')))return;
  const buttons=[...document.querySelectorAll('[data-inbox-fixed]')];
  inboxFixing=true;
  for(const button of buttons){button.disabled=true;button.setAttribute('aria-busy','true');}
  const at=epoch,current=drawerId;
  try{
    const operation=diagnostic?{operation:'resolve'}:{operation:'resolve_fixed',fix_kind:mode};
    const result=await api('inbox/triage',{source,source_id:id,...operation,expected_revision:row.triage_revision});
    if(at!==epoch||current!==drawerId||!state.actor)return;
    if(result.status!=='resolved'||result.notice_queued===diagnostic||typeof result.notice_queued!=='boolean')throw new Error('invalid_fix_receipt');
    Object.assign(row,{triage_status:result.status,triage_revision:result.revision,
      triage_resolved_at:result.resolved_at});
    if(diagnostic){
      showSavedAndDismiss('inboxSaved');
      void refreshInboxUnread();
      return;
    }
    if(activeInboxDetail?.source===source&&activeInboxDetail?.source_id===id){
      activeInboxDetail={...activeInboxDetail,...row};
      const panel=document.querySelector('.inbox-details');
      if(panel)panel.outerHTML=inboxDetails(activeInboxDetail);
    }
    await refreshInboxUnread();
    clearNotice();
    const notice=$('notice');
    if(notice){notice.textContent=fixText('queued');notice.classList.add('show');}
  }catch(error){
    if(at===epoch&&current===drawerId){
      showNotice(error.status===409?'inboxChanged':'inboxActionError');
    }
  }finally{
    inboxFixing=false;
    for(const button of buttons){if(button.isConnected){button.disabled=false;button.removeAttribute('aria-busy');}}
  }
}
async function openInbox(source,id) {
  if(inboxUpdating||!state.actor)return;
  const row=currentInboxRows.find(item=>item.source===source&&item.source_id===id);
  if(!row)return;
  inboxListScrollTop=$('drawerContent')?.scrollTop||0;
  const origin=source==='payment'?paymentInboxOrigin(row):null;
  inboxRequestNonce++;inboxLoadingMore=false;
  const current=drawerId,at=epoch;
  inboxUpdating=true;
  try {
    if(row.triage_status==='new'){
      // Persist read before presenting details; a payment receipt is not approved.
      await api('inbox/triage',{source,source_id:id,operation:'mark_read',expected_revision:row.triage_revision});
      if(current!==drawerId||at!==epoch||!state.actor)return;
      row.triage_status='read';row.triage_revision++;
      await refreshInboxUnread();
    }
    if(current!==drawerId||at!==epoch||!state.actor)return;
    if(source==='payment'){
      await review(id,()=>inbox(origin.before,origin.userId,origin.source,origin));
      return;
    }
    let opened=row;
    if(source==='bot'||source==='release'){
      const detail=await api('inbox/feedback-detail',{source,source_id:id});
      if(current!==drawerId||at!==epoch||!state.actor)return;
      if(detail.source!==source||detail.source_id!==id)throw Error('invalid_feedback_detail');
      opened={...row,...detail};
    }
    activeInboxDetail=opened;
    drawer(['bot','release'].includes(opened.source)?'inboxFeedbackDetail':'inboxMessageDetail',inboxDetails(opened),null,'inbox-drawer inbox-detail-drawer');
    drawerBack=()=>renderInboxList(inboxListScrollTop);
  }catch(error){
    if(current!==drawerId||at!==epoch||!state.actor)return;
    showNotice(error.status===409?'inboxChanged':'inboxActionError');
    await inbox(null,feedbackUserId,inboxSource);
  }finally{inboxUpdating=false;}
}
async function refreshInboxUnread(requestSignal=null) {
  if(!state.actor)return;
  const id=state.actor.user_id,current=epoch;
  try{
    const data=await api('inbox/unread-count',{},{requestSignal});
    if(current!==epoch||state.actor?.user_id!==id)return;
    if(!Number.isSafeInteger(data.unread_count)||data.unread_count<0||typeof data.capped!=='boolean')return;
    inboxUnread={unread_count:data.unread_count,capped:data.capped};
    // Apple Home Screen/Dock badge: only after the user explicitly opted in.
    // Never clear or replace the badge when the authoritative read failed.
    if(state.actor.push_available&&'Notification' in window&&Notification.permission==='granted'){
      if(data.unread_count&&typeof navigator.setAppBadge==='function'){
        navigator.setAppBadge(data.unread_count).catch(()=>{});
      }else if(!data.unread_count&&typeof navigator.clearAppBadge==='function'){
        navigator.clearAppBadge().catch(()=>{});
      }
    }
    const bell=document.querySelector('button[data-action="feedback"]');
    if(!bell)return;
    bell.querySelector('.top-icon-badge')?.remove();
    if(data.unread_count){
      const badge=document.createElement('span');badge.className='top-icon-badge';badge.setAttribute('aria-hidden','true');
      badge.textContent=data.capped?'99+':String(data.unread_count);bell.append(badge);
    }
    bell.setAttribute('aria-label',t('feedback')+' · '+t('inboxUnread')+': '+(data.capped?'99+':data.unread_count));
  }catch(_){/* Never invent a zero badge on an unavailable private read. */}
}
async function inbox(before=null,userId=null,source='all',origin=null,keepFilter=false) {
  if(origin&&(origin.epoch!==epoch||!state.actor))return;
  if(!origin&&!keepFilter)inboxFilter={...inboxFilterDefaults};
  closeDrawer();feedbackUserId=userId;inboxSource=source;inboxWindowBefore=before;
  inboxNextCursor=null;currentInboxRows=[];inboxListScrollTop=origin?.scrollTop||0;
  const current=drawerId,at=epoch;
  const stillOpen=()=>current===drawerId&&at===epoch&&!!state.actor;
  drawer('feedback',statePanel('loading'),null,'inbox-drawer');
  try {
    let data=await inboxRequest(before,userId);
    if(!stillOpen())return;
    if(origin?.readBefore&&!data.items.some(row=>inboxRowKey(row)===origin.anchors[0])){
      let moved=null;
      try{moved=await inboxRequest(origin.readBefore,userId);}
      catch(error){if([401,403,404].includes(error.status))throw error;}
      if(!stillOpen())return;
      if(moved?.items.some(row=>inboxRowKey(row)===origin.anchors[0])||(!data.items.length&&moved?.items.length)){
        data=moved;inboxWindowBefore=origin.readBefore;
      }
    }
    inboxNextCursor=data.next_before;currentInboxRows=data.items;
    renderInboxList(inboxListScrollTop,origin);
  }catch(error){
    if(current===drawerId&&at===epoch&&state.actor)drawer('feedback',statePanel('error'),null,'inbox-drawer');
  }
}
// Apple-first Web Push opt-in; actual sending requires an independent server kill switch.
function applePushPlatform() {
  const ua=navigator.userAgent||'';
  if(/iPhone/i.test(ua))return 'iphone';
  if(/Macintosh|Mac OS X/i.test(ua))return 'mac';
  return null;
}
function pushInstallReady(platform) {
  if(platform!=='iphone')return true;
  return navigator.standalone===true||window.matchMedia?.('(display-mode: standalone)').matches===true;
}
async function registerPushSubscription(subscription,platform){
  const payload=subscription.toJSON(),keys=payload.keys||{};
  if(!payload.endpoint||!keys.p256dh||!keys.auth)throw Error('invalid_push_subscription');
  return api('push/subscribe',{platform,endpoint:payload.endpoint,
    keys:{p256dh:keys.p256dh,auth:keys.auth}});
}
async function restorePushAfterLogin(){
  const platform=applePushPlatform(),at=epoch;
  if(!state.actor?.push_available||!platform||!pushInstallReady(platform)||document.hidden||
     !('Notification' in window)||Notification.permission==='denied'||
     !('serviceWorker' in navigator)||!('PushManager' in window))return;
  try{
    const registration=await navigator.serviceWorker.ready;
    const data=await api('push/list',{});
    if(at!==epoch||!state.actor)return;
    const existing=await registration.pushManager.getSubscription();
    if(at!==epoch||!state.actor)return;
    const prepared={registration,key:decode(data.vapid_public_key),previous:!!existing,epoch:at};
    if(Notification.permission==='granted'){
      try{
        // Permission was already granted: repair/register silently on each
        // authenticated app launch. Never show another OS permission prompt.
        const subscription=existing||await registration.pushManager.subscribe({
          userVisibleOnly:true,applicationServerKey:prepared.key
        });
        if(at!==epoch||!state.actor)return;
        await registerPushSubscription(subscription,platform);
        return;
      }catch(_){ /* Some WebKit versions still require a fresh tap. */ }
    }
    if(at!==epoch||!state.actor)return;
    pushReady=prepared;updatePushQuickButton();
  }catch(_){ /* Fail closed; settings still shows the server error. */ }
}
async function pushSettings(){
  if(!state.actor?.push_available)return;
  closeDrawer();pushReady=null;updatePushQuickButton();const current=drawerId,at=epoch;
  drawer('pushTitle',statePanel('loading'));
  try{
    const data=await api('push/list',{});
    if(current!==drawerId||at!==epoch||!state.actor)return;
    const platform=applePushPlatform();
    const eligible=platform&&pushInstallReady(platform)&&'Notification' in window&&
                   'serviceWorker' in navigator&&'PushManager' in window&&
                   Notification.permission!=='denied';
    if(eligible){
      // No permission prompt here. Prepare public VAPID and active worker
      // before the opt-in click so subscribe() can begin with user activation.
      const registration=await navigator.serviceWorker.ready;
      const previous=await registration.pushManager.getSubscription();
      if(current!==drawerId||at!==epoch||!state.actor)return;
      pushReady={registration,key:decode(data.vapid_public_key),previous:!!previous,epoch:at};
      updatePushQuickButton();
    }
    const rows=data.subscriptions||[];
    const devices=rows.map(row=>`<article class="feedback-item settings-device-row"><div><strong>${esc(row.platform==='iphone'?'iPhone':'Mac')}</strong><small>${esc(date(row.created_at))}</small></div><button class="btn quiet-action danger" data-push-revoke="${esc(row.id)}">${esc(t('pushRevoke'))}</button></article>`).join('')||statePanel('empty');
    const note=!platform?t('pushAppleOnly'):!pushInstallReady(platform)?t('pushInstallFirst'):t('pushConsentHint');
    const deliveryNote=data.sending_enabled===true?'':`<p class="source-note">${esc(t('pushNotSending'))}</p>`;
    drawer('pushTitle',`<div class="push-settings"><p class="source-note">${esc(note)}</p>${deliveryNote}${devices}</div>`,
      pushReady?btn('pushEnable','pushEnable','primary')+btn('close','close'):btn('close','close'));
  }catch(error){
    if(current!==drawerId||at!==epoch||!state.actor)return;
    pushReady=null;
    drawer('pushTitle',statePanel(error.status===404?'notReady':'error'),btn('close','close')+btn('retry','pushSettings'));
  }
}
async function enablePush(){
  if(pushChanging||!state.actor?.push_available||!pushReady||pushReady.epoch!==epoch||
     !['iphone','mac'].includes(applePushPlatform())||!pushInstallReady(applePushPlatform()))return;
  if(Notification.permission==='denied'){showNotice('pushPermissionDenied');return;}
  pushChanging=true;
  const prepared=pushReady;
  // Apple Web Push: call subscribe() in this direct tap callback, BEFORE
  // any await/fetch. A deferred request loses iPhone's user activation.
  let subscriptionPromise;
  try{
    subscriptionPromise=prepared.registration.pushManager.subscribe({
      userVisibleOnly:true,applicationServerKey:prepared.key
    });
  }catch(_){pushChanging=false;showNotice('pushSaveError');return;}
  const current=drawerId,at=epoch;
  document.querySelectorAll('#drawerFoot button').forEach(el=>el.disabled=true);
  try{
    const subscription=await subscriptionPromise;
    if(at!==epoch||current!==drawerId||!state.actor)return;
    try{
      await registerPushSubscription(subscription,applePushPlatform());
    }catch(error){
      if(!prepared.previous)await subscription.unsubscribe().catch(()=>{});
      throw error;
    }
    if(at!==epoch||current!==drawerId||!state.actor)return;
    const settingsOpen=!!document.querySelector('.push-settings');
    pushReady=null;updatePushQuickButton();
    if(settingsOpen)showSavedAndDismiss('pushSaved');
    else showNotice('pushSaved');
  }catch(error){
    if(at===epoch&&state.actor)showNotice(Notification.permission==='denied'?'pushPermissionDenied':'pushSaveError');
  }finally{
    pushChanging=false;
    document.querySelectorAll('#drawerFoot button').forEach(el=>el.disabled=false);
  }
}

async function revokePush(id){
  if(pushChanging||!state.actor?.push_available||!/^[0-9a-f-]{36}$/.test(id))return;
  const current=drawerId,at=epoch;
  pushChanging=true;
  document.querySelectorAll('.push-settings button').forEach(el=>el.disabled=true);
  try{
    await api('push/revoke',{subscription_id:id});
    if(at!==epoch||current!==drawerId||!state.actor)return;
    showSavedAndDismiss('pushRevoked');
  }catch(error){
    if(at!==epoch||current!==drawerId||!state.actor)return;
    // A lost response may follow a committed revocation: re-read authoritative list.
    showNotice('pushReviewStatus');await pushSettings();
  }finally{pushChanging=false;}
}

function mcpStateKey(row) {
  if(row.status==='revoked')return 'mcpRevoked';
  if(row.status==='denied')return 'mcpDenied';
  if(row.active_access)return 'mcpActive';
  return row.status==='pending'||row.status==='approved'?'mcpPending':'mcpExpired';
}

const ownerKeyId=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
function ownerKeyType(type){
  return t(type==='single_device'?'ownerKeySingle':type==='multi_device'?'ownerKeySync':'ownerKeyUnknown');
}
async function ownerSecurity(){
  if(!state.actor?.passkey_management_available)return;
  closeDrawer();const current=drawerId;
  drawer('ownerPasskeys',statePanel('loading'));
  try{
    const data=await api('auth/passkeys/list',{});
    if(current!==drawerId||!state.actor)return;
    const list=Array.isArray(data.keys)?data.keys.filter(row=>ownerKeyId.test(row.id)):[];
    const last=list.length===1&&!data.has_more;
    const rows=list.map(row=>{
      const label=ownerKeyType(row.device_type),stamp=dateOnly(row.created_at);
      return '<article class="owner-key-row"><div><strong>'+esc(label)+'</strong><small>'+esc(stamp)+
        '</small></div><button type="button" class="btn" data-owner-key-revoke="'+esc(row.id)+'" '+
        'aria-label="'+esc(t('ownerKeyRevoke')+' · '+label+' · '+stamp)+'" '+(last?'disabled':'')+'>'+
        esc(t('ownerKeyRevokeShort'))+'</button></article>';
    }).join('');
    const note=last?'<p class="source-note">'+esc(t('ownerLastKey'))+'</p>':
      data.has_more?'<p class="source-note">'+esc(t('ownerKeysLimited'))+'</p>':'';
    const backup=data.telegram_pairing_configured
      ?'<details class="owner-key-setup"><summary>'+esc(t('ownerBackupAdd'))+'</summary><p>'+
       esc(t('ownerBackupHint'))+'</p><input id="ownerBackupUrl" type="url" readonly aria-label="'+
       esc(t('ownerBackupCopy'))+'" value="'+esc(location.origin+'/admin/')+'">'+btn('ownerBackupCopy','copyOwnerBackup')+'</details>'
      :'<p class="source-note owner-key-setup">'+esc(t('ownerBackupUnavailable'))+'</p>';
    drawer('ownerPasskeys',(rows?'<div class="owner-key-list">'+rows+'</div>':statePanel('empty'))+note+backup);
  }catch(error){
    if(current!==drawerId||!state.actor)return;
    drawer('ownerPasskeys',statePanel(error.status===403?'authFailed':'error'),btn('retry','ownerSecurity','primary'));
  }
}
async function copyOwnerBackup(){
  const field=$('ownerBackupUrl');
  if(!field||!state.actor?.passkey_management_available)return;
  try{
    await navigator.clipboard.writeText(location.origin+'/admin/');
    showNotice('ownerBackupCopied');
  }catch(_){
    field.focus();field.select();
  }
}
async function confirmOwnerKeyRevocation(keyId){
  if(!ownerKeyId.test(keyId)||!state.actor?.passkey_management_available||signing)return;
  if(!supportsPasskey()){showNotice('passkeyUnsupported');return;}
  const current=drawerId,at=epoch,control=new AbortController();
  const currentDrawer=()=>current===drawerId&&at===epoch&&!!state.actor;
  signing=control;let submitted=false;
  drawer('ownerKeyRevoke','<p class="source-note" aria-live="off">'+esc(t('ownerKeyProofHint'))+
    '</p><p class="source-note" role="status">'+esc(t('ownerKeySessionHint'))+'</p>',btn('close','close'));
  try{
    const key={credential_record_id:keyId};
    const prepared=await api('auth/passkeys/prepare-revoke',key);
    if(!currentDrawer())return;
    const operation=prepared.operation;
    if(operation?.action!=='owner.passkey.revoke'||operation.target!==keyId
       ||operation.payload?.credential_record_id!==keyId||Object.keys(operation.payload).length!==1){
      throw new ApiError('confirmation_changed',409);
    }
    const options=await api('auth/step-up/options',operation);
    if(!currentDrawer())return;
    const credential=await requestNativePasskey(options.publicKey,control);
    if(!currentDrawer())return;
    await api('auth/step-up/verify',{step_up_id:options.step_up_id,credential:serialize(credential)});
    if(!currentDrawer())return;
    submitted=true;
    const committed=await api('auth/passkeys/revoke',{...key,step_up_id:options.step_up_id});
    if(!currentDrawer())return;
    if(committed.status!=='revoked')throw new ApiError('unknown_commit',0);
    showSavedAndDismiss('ownerKeyRevoked');
  }catch(error){
    if(!currentDrawer())return;
    const rejected=[400,403,404,409].includes(error.status);
    const reason=error.message==='admin_pwa_last_passkey'?'ownerLastKey':
      submitted&&!rejected?'uncertain':errorKey(error);
    drawer('ownerPasskeys',statePanel(reason),btn('retry','ownerSecurity','primary'));
    // Cancellation, uncertainty and stale state never try the command again.
  }finally{if(signing===control)signing=null;}
}
async function mcpConnections() {
  closeDrawer();const current=drawerId;
  drawer('mcpConnections',statePanel('loading'));
  try {
    const data=await api('mcp/authorizations',null,{method:'GET'});
    if(current!==drawerId||!state.actor)return;
    const rows=data.authorizations;
    drawer('mcpConnections',`<p class="source-note">${esc(t('mcpLifecycle'))}</p><div class="mcp-history">${rows.map(row=>`<article class="feedback-item"><strong class="mcp-client-name">${esc(row.client_id)}</strong><p>${esc(t('mcpPermission'))}</p><p class="pill">${esc(t(mcpStateKey(row)))}</p><p><small>${esc(date(row.created_at))}${row.access_expires_at?' · '+esc(t('mcpAccessUntil'))+' '+esc(date(row.access_expires_at)):''}</small></p>${['pending','approved','redeemed'].includes(row.status)?`<button class="btn quiet-action danger" data-mcp-revoke="${esc(row.id)}">${esc(t('mcpRevoke'))}</button>`:''}</article>`).join('')||statePanel('empty')}</div>`);
  }catch(error){
    if(current!==drawerId||!state.actor)return;
    drawer('mcpConnections',statePanel(error.status===404?'notReady':error.status===403?'authFailed':navigator.onLine?'error':'offline'),btn('close','close')+btn('retry','mcpConnections','primary'));
  }
}
async function confirmMcpRevoke(id,label){
  if(!/^[0-9a-f-]{36}$/.test(id)||!state.actor?.mcp_available)return;
  revokeTarget=id;await revokeMcp();
}
async function revokeMcp() {
  if(!revokeTarget||revoking)return;
  const id=revokeTarget,current=drawerId;revoking=true;
  $('drawerFoot').querySelectorAll('button').forEach(button=>button.disabled=true);
  try {
    await api('mcp/authorizations/revoke',{authorization_id:id});
    if(current!==drawerId||!state.actor)return;
    showNotice('mcpRevoked');await mcpConnections();
  }catch(error){
    if(current!==drawerId||!state.actor)return;
    // The response may be lost after a committed revocation. Re-read history.
    drawer('mcpConnections',statePanel('uncertain'),btn('close','close')+btn('retry','mcpConnections','primary'));
  }finally{revoking=false;}
}
async function action(name) {
  if(busy&&name!=='close')return;
  if(name==='ownerReturnSignIn'){
    state.phase='signin';state.recoveryIssue=null;state.error=null;render();return;
  }
  if(['signin','google','approval','enroll','logout'].includes(name)){
    busy=true;state.error=null;render();
    try {
      if(name==='signin')await login();
      if(name==='approval')await checkApproval();
      if(name==='enroll')await enroll();
      if(name==='google'){const data=await api('auth/google/start',{}, {publicAuth:true});const url=new URL(data.authorize_url);if(url.protocol!=='https:'||url.hostname!=='accounts.google.com')throw Error('invalid_authorize_url');location.assign(url.href);}
      if(name==='logout'){await api('auth/logout',{});automaticLoginAttempted=true;clearPrivate('signin');}
    }catch(error){
      if(error.message!=='stale'){
        if(name==='approval')showRecoveryIssue('error');
        else{state.error=['signin','enroll'].includes(name)?errorKey(error):'authFailed';render();}
      }
    }
    finally{busy=false;render();}return;
  }
  if(name==='close'){if(reviewId!==null){await closePaymentReview();return;}const riskDrawer=document.querySelector('.trial-risk-drawer');closeDrawer();if(!riskDrawer&&state.route==='course'&&courseData)render();return;}
  if(name==='boot'){await lockAndRequirePasskey();return;}
  if(name==='reload'){await load();return;}
  if(name==='ownerSecurity'){await ownerSecurity();return;}
  if(name==='copyOwnerBackup'){await copyOwnerBackup();return;}
  if(name==='mcpConnections'){await mcpConnections();return;}
  if(name==='pushSettings'){await pushSettings();return;}
  if(name==='homeActions'){homeActionsOpen=!homeActionsOpen;const top=window.scrollY;render();window.scrollTo(0,top);document.querySelector('[data-action="homeActions"]')?.focus({preventScroll:true});return;}
  if(name==='sectionBack'){await stepBack();return;}
  if(name==='adPlacementsOpen'){pushSectionBack();state.marketingTab='placements';await load();window.scrollTo(0,0);return;}
  if(name==='lavaMenu'){drawer('lavaTop',`<div class="management-list">${managementRow(t('lavaSettings'),'data-action="lavaSettings"','sliders')}${managementRow(t('lavaPayments'),'data-action="lavaPayments"','wallet')}</div>`,'','sheet-drawer');return;}
  if(name==='homePrices'){pushSectionBack();state.route='payments';state.financeTab='prices';await load();return;}
  if(name==='homeLimits'){pushSectionBack();state.route='course';state.courseTab='access';await load();return;}
  if(name==='courseSettings'){await courseSettings();return;}
  if(name==='limitsPrepare'){await prepareCourseLimits();return;}
  if(name==='trialPrepare'){await prepareCourseLimits(true);return;}
  if(name==='trialRiskRefresh'){closeDrawer();await loadTrialRisk();return;}
  if(name==='priceSettings'){await priceSettings();return;}
  if(name==='subscriptionFx'){await subscriptionFxEditor();return;}
  if(name==='priceQrSettings'||name==='priceQrDiscountSettings'){
    const method=$('priceMethod')?.value,plan=$('pricePlan')?.value;
    const amount=Number($('priceAmount')?.value);
    if(!Number.isSafeInteger(amount)||amount<1||amount>1000000)return;
    await priceQrSettings(method,plan,{amount,...(name==='priceQrDiscountSettings'?{scope:'subscription_20'}:{})});return;
  }
  if(name==='messageList'){await messageList();return;}
  if(name==='messageEditor'){messageEditor();return;}
  if(name==='deliveryList'){await deliveryEditor();return;}
  if(name==='payoutList'){await payoutEditor();return;}
  if(name==='partnerList'){await partnerEditor();return;}
  if(name==='partnerRates'){await partnerRatesEditor();return;}
  if(name==='noticeList'){await noticeEditor();return;}
  if(name==='portfolioHistory'){await portfolioHistory();return;}
  if(name==='portfolioRefresh'){await loadFinancePortfolio();return;}
  if(name==='shopEconomicsRetry'){await loadShopEconomics();return;}
  if(name==='portfolioEditor'){portfolioEditor();return;}
  if(name==='ownerTimeEditor'){ownerTimeEditor();return;}
  if(name==='campaignMediaClear'){clearCampaignMedia();return;}
  if(name==='managementPrepare'){await prepareManagement();return;}
  if(name==='hsk30Settings'){await hsk30Settings();return;}
  if(name==='lavaSettings'){await lavaSettings();return;}
  if(name==='lavaPrepare'){await singleEditorAction(prepareLavaSettingsCommand);return;}
  if(name==='lavaPayments'){await lavaPayments();return;}
  if(name==='lavaLinkPrepare'){await singleEditorAction(prepareLavaLink);return;}
  if(name==='hsk30Prepare'){await prepareHsk30Settings();return;}
  if(name==='coursePrepare'){await prepareCoursePolicy();return;}
  if(name==='pushEnable'){await enablePush();return;}
  if(name==='mcpRevokeConfirm'){await revokeMcp();return;}
  if(name==='sectionSearch'){openSectionSearch();return;}
  if(name==='feedback'){if(inShopContext())await shopInbox();else await inbox();return;}
  if(name==='shopAllSections'){shopAllSections();return;}
  if(name==='shopPauseConfirm'){await confirmShopPause();return;}
  if(name==='approve'||name==='reject'){await prepareDecision(name);return;}
  if(name==='shopRefresh'){await loadShopData(true);return;}
  // The policy belongs to HSK AI but is read and signed over the open Shop.
  if(name==='openShopPolicy'){await marketingEditor('shop_recommendations');return;}
  if(name==='userPlatforms'){userPlatformSheet();return;}
  if(name==='applyUserPlatforms'){
    if($('userQuery'))state.query=$('userQuery').value;
    state.platformCriterion=$('userPlatformCriterion')?.value==='reachable'?'reachable':'presence';
    state.platforms=sheetPlatforms();closeDrawer();state.cursor=null;state.previous=[];await load();return;
  }
  if(name==='userSearchAllPlatforms'){
    // «Бошқа рухсатли платформалар»: widen only the platform scope; search and status stay.
    if($('userQuery'))state.query=$('userQuery').value;
    state.platforms=[];state.platformCriterion='presence';state.cursor=null;state.previous=[];await load();return;
  }
  if(name==='openSettings'){
    const own=inShopContext()?'shopSettings':'system';
    if(state.route!==own)await navigateSection(own);
    return;
  }
  if(name==='more'){
    const sections=visibleRoutes().slice(4).map(([route,glyph])=>managementRow(t(route),'data-route="'+route+'"',glyph)).join('')
      +(inShopContext()?managementRow(t('shopAllSections'),'data-action="shopAllSections"','link'):'');
    const extras=(state.actor.mcp_available?btn('mcpConnections','mcpConnections'):'')+(state.actor.push_available?btn('pushTitle','pushSettings'):'');
    drawer('more',`<div class="more-sheet-content">${brandSwitch('sheet')}${sections?`<div class="more-sheet-list">${sections}</div>`:''}${extras?'<div class="more-sheet-extras">'+extras+'</div>':''}</div>`,btn('install','install')+btn('logout','logout'),'more-drawer');return;
  }

  if(name==='install'){if(installPrompt){await installPrompt.prompt();installPrompt=null;}else showNotice('installHint');return;}
  if(name==='update'){publicRegistration?.waiting?.postMessage('ACTIVATE_PUBLIC_SHELL');return;}
  if(name==='next'&&state.next){state.previous.push(state.cursor);state.cursor=state.next;await load();}
  if(name==='previous'&&state.previous.length){state.cursor=state.previous.pop();await load();}
  if(name==='period'||name==='platform'){const menu=$(name+'Menu');menu.hidden=!menu.hidden;document.querySelector(`[data-action="${name}"]`).setAttribute('aria-expanded',String(!menu.hidden));}
}
// iPhone PWA: swipe right from anywhere in the current view (middle and right
// included). Protect editable controls, deliberate horizontal scrollers and
// Safari's own edge. The current screen follows the finger while the previous
// one is revealed underneath; a short or slow release springs back.
function canSwipeBack(target) {
  if(!state.actor||state.phase!=='ready'||busy||managementPreparing||signing||inboxUpdating||backSwipeInProgress||
     document.querySelector('.canvas-overlay .confirmation[aria-busy="true"]'))return false;
  if(target.closest('input,textarea,select,[contenteditable],.mobile-tabs,[role="slider"],video,audio,.action-menu:not([hidden])')||
     String(window.getSelection?.()||'').length>0)return false;
  for(let node=target;node&&node!==document.body;node=node.parentElement){
    if(node.scrollWidth>node.clientWidth+8&&
       ['auto','scroll'].includes(getComputedStyle(node).overflowX))return false;
  }
  return Boolean($('overlay')||state.route!==defaultRoute()||sectionBackStack.length);
}
// A read-only, inert copy of a screen for the swipe underlay. It is made in a
// document with no browsing context and loses every media address, so a copy
// never fetches anything again (private receipts and attachments included).
// IDs are removed so no lookup can ever reach the copy instead of the live screen.
const swipeCopyDocument=document.implementation.createHTMLDocument('');
function inertCopy(element){
  const copy=swipeCopyDocument.importNode(element,true);
  copy.removeAttribute('id');copy.querySelectorAll('[id]').forEach(node=>node.removeAttribute('id'));
  copy.querySelectorAll('img,picture source,video,audio,source,iframe,object,embed').forEach(node=>{
    for(const name of ['src','srcset','poster','data'])node.removeAttribute(name);
  });
  copy.setAttribute('inert','');copy.setAttribute('aria-hidden','true');
  return copy;
}
// Drawer layers: each panel remembers the back step that was active while it
// was shown. A panel replaced by a deeper layer (a different back step) is kept
// as that layer's underlay; a same-layer re-render (loading → loaded) is not.
function capturePanel(){
  const panel=document.querySelector('#overlay .drawer');
  return panel?{node:inertCopy(panel),scrollTop:panel.querySelector('.drawer-content')?.scrollTop||0,
    back:panel.swipeBack??null}:null;
}
function trackDrawerLayer(outgoing){
  const panel=document.querySelector('#overlay .drawer');
  queueMicrotask(()=>{
    if(!panel?.isConnected)return;
    panel.swipeBack=drawerBack;
    if(drawerGoingBack)return;
    if(!drawerBack){drawerScreens=[];return;}
    if(outgoing&&outgoing.back!==drawerBack){drawerScreens.push(outgoing);if(drawerScreens.length>4)drawerScreens.shift();}
  });
}
// Each back step keeps its own tab, filters, list position and scroll.
function sectionEntry(){
  const workspace=document.querySelector('#root .workspace');
  return {route:state.route,statsTab:state.statsTab,courseTab:state.courseTab,marketingTab:state.marketingTab,financeTab:state.financeTab,
    status:state.status,query:state.query,segment:state.segment,platforms:[...state.platforms],
    platformCriterion:state.platformCriterion,cursor:state.cursor,previous:[...state.previous],
    scrollY:window.scrollY,screen:workspace?inertCopy(workspace):null};
}
function pushSectionBack(){
  sectionBackStack.push(sectionEntry());
  // Only the nearest screens keep a visual copy; older steps still restore state.
  sectionBackStack.slice(0,-3).forEach(entry=>{entry.screen=null;});
}
async function restoreSectionEntry(entry){
  state.route=entry.route;state.statsTab=entry.statsTab;state.courseTab=entry.courseTab;
  state.financeTab=entry.financeTab;state.marketingTab=entry.marketingTab||'campaigns';state.status=entry.status;state.query=entry.query;state.segment=entry.segment;
  state.platforms=[...entry.platforms];state.platformCriterion=entry.platformCriterion;
  state.cursor=entry.cursor;state.previous=[...entry.previous];userFilterOpen=false;
  await load();
  if(state.actor&&state.route===entry.route)window.scrollTo(0,entry.scrollY);
}
const reducedMotion=()=>window.matchMedia?.('(prefers-reduced-motion: reduce)').matches===true;
function swipeLayer(){
  const overlay=$('overlay');
  if(overlay){
    const panel=overlay.querySelector('.drawer');
    return panel?{kind:'drawer',element:panel,overlay}:null;
  }
  const workspace=document.querySelector('#root .workspace');
  return workspace?{kind:'page',element:workspace}:null;
}
function buildUnderlay(layer){
  if(layer.kind==='drawer'){
    // Without a previous panel the live page is already underneath the sheet.
    const screen=drawerScreens.at(-1);
    if(!drawerBack||!screen)return null;
    const copy=screen.node.cloneNode(true);copy.classList.add('swipe-underlay-panel');
    layer.overlay.insertBefore(copy,layer.element);
    const content=copy.querySelector('.drawer-content');if(content)content.scrollTop=screen.scrollTop;
    return copy;
  }
  const entry=sectionBackStack.at(-1),underlay=document.createElement('div');
  underlay.className='swipe-underlay';underlay.setAttribute('inert','');underlay.setAttribute('aria-hidden','true');
  if(entry?.screen){
    const copy=entry.screen.cloneNode(true);copy.style.transform=`translateY(${-entry.scrollY}px)`;underlay.append(copy);
  }
  document.body.append(underlay);
  return underlay;
}
function paintSwipe(gesture,dx){
  const x=Math.max(0,dx),progress=Math.min(1,x/gesture.width);
  gesture.element.style.transform=`translate3d(${x}px,0,0)`;
  if(gesture.underlay){
    gesture.underlay.style.transform=`translate3d(${-0.3*gesture.width*(1-progress)}px,0,0)`;
    gesture.underlay.style.setProperty('--swipe-dim',String(0.32*(1-progress)));
  }
  if(gesture.kind==='drawer')gesture.overlay.style.setProperty('--swipe-scrim',String(1-progress));
}
function beginSwipe(gesture){
  const layer=swipeLayer();
  if(!layer)return false;
  Object.assign(gesture,layer,{width:Math.max(1,layer.element.getBoundingClientRect().width||window.innerWidth)});
  gesture.underlay=buildUnderlay(layer);
  document.documentElement.classList.add('swipe-back-active');
  if(layer.kind==='drawer')layer.overlay.classList.add('swiping');
  else document.querySelector('#root .app')?.classList.add('swipe-page');
  layer.element.classList.add('swipe-moving');
  return true;
}
function clearSwipe(gesture,{keepUnderlay=false}={}){
  gesture.element.classList.remove('swipe-moving','swipe-settling');
  gesture.element.style.removeProperty('transform');
  gesture.overlay?.classList.remove('swiping');gesture.overlay?.style.removeProperty('--swipe-scrim');
  document.querySelector('#root .app')?.classList.remove('swipe-page');
  document.documentElement.classList.remove('swipe-back-active');
  if(!keepUnderlay)gesture.underlay?.remove();
}
function settleSwipe(gesture,x){
  return new Promise(resolve=>{
    if(reducedMotion()){paintSwipe(gesture,x);resolve();return;}
    gesture.element.classList.add('swipe-settling');gesture.underlay?.classList.add('swipe-settling');
    requestAnimationFrame(()=>{
      paintSwipe(gesture,x);
      const done=()=>{clearTimeout(timer);gesture.element.removeEventListener('transitionend',done);resolve();};
      const timer=setTimeout(done,320);
      gesture.element.addEventListener('transitionend',done);
    });
  });
}
async function finishSwipe(gesture,complete){
  backSwipeInProgress=true;
  try{
    await settleSwipe(gesture,complete?gesture.width:0);
    if(!complete||!gesture.element.isConnected){clearSwipe(gesture);return;}
    blockSwipeClickUntil=Date.now()+440;
    // Keep the revealed copy on top until the real previous screen has rendered,
    // so a reload never flashes a loading state or the page between layers.
    let cover=null;
    if(gesture.underlay){
      gesture.underlay.style.removeProperty('transform');gesture.underlay.style.setProperty('--swipe-dim','0');
      if(gesture.kind==='page'){cover=gesture.underlay;cover.classList.add('swipe-covering');}
      else{
        cover=document.createElement('div');cover.className='swipe-cover';
        cover.setAttribute('inert','');cover.setAttribute('aria-hidden','true');
        cover.append(gesture.underlay);document.body.append(cover);
      }
    }
    clearSwipe(gesture,{keepUnderlay:true});
    if(gesture.kind==='drawer')gesture.element.style.transform='translate3d(100%,0,0)';
    try{await stepBack();}
    finally{cover?.remove();}
  }finally{backSwipeInProgress=false;}
}
async function stepBack() {
  if($('overlay')){
    // The previous panel is rendered again by its own back step; its copy is spent.
    if(drawerBack)drawerScreens.pop();
    drawerGoingBack=true;
    try{
      if(reviewId!==null){await closePaymentReview();return;}
      const previous=drawerBack;
      drawerBack=null;
      if(previous)await previous();
      else closeDrawer();
    }finally{drawerGoingBack=false;}
  }else if(state.actor){
    const previous=sectionBackStack.pop();
    if(previous)await restoreSectionEntry(previous);
    else if(state.route!==defaultRoute()){
      state.route=defaultRoute();state.cursor=null;state.previous=[];state.query='';
      await load();
    }
  }
}
async function oneStepBack() {
  if(backSwipeInProgress)return;
  backSwipeInProgress=true;
  try{await stepBack();}
  finally{backSwipeInProgress=false;}
}
const iosTouchDevice=/iPhone|iPad|iPod/.test(navigator.userAgent||'')||
  (/Macintosh/.test(navigator.userAgent||'')&&navigator.maxTouchPoints>1);
if(iosTouchDevice){
  const abandon=()=>{const gesture=backSwipeStart;backSwipeStart=null;
    if(gesture?.mode==='horizontal')finishSwipe(gesture,false).catch(()=>{});};
  document.addEventListener('touchstart',event=>{
    if(backSwipeStart?.mode==='horizontal')return;
    backSwipeStart=null;
    if(event.touches.length!==1||!canSwipeBack(event.target))return;
    const touch=event.touches[0],standalone=navigator.standalone===true||
      window.matchMedia?.('(display-mode: standalone)').matches===true;
    // Safari itself owns the outermost edge outside standalone display mode.
    if(!standalone&&touch.clientX<24)return;
    backSwipeStart={x:touch.clientX,y:touch.clientY,id:touch.identifier,at:Date.now(),
      lastX:touch.clientX,lastAt:Date.now(),velocity:0,mode:'pending'};
  },{passive:true});
  document.addEventListener('touchmove',event=>{
    const start=backSwipeStart;
    if(!start||start.mode==='vertical')return;
    const touch=[...event.touches].find(item=>item.identifier===start.id);
    if(!touch||event.touches.length!==1){abandon();return;}
    const dx=touch.clientX-start.x,dy=Math.abs(touch.clientY-start.y),now=Date.now();
    if(start.mode==='pending'){
      if(Math.abs(dx)<10&&dy<10)return;
      // Vertical intent (or a leftward move) belongs to the page's own scroll.
      if(dx<=0||dy>Math.abs(dx)*0.8){start.mode='vertical';return;}
      if(!beginSwipe(start)){backSwipeStart=null;return;}
      start.mode='horizontal';
    }
    if(!start.element.isConnected){abandon();return;}
    event.preventDefault();
    const elapsed=Math.max(1,now-start.lastAt);
    start.velocity=0.7*((touch.clientX-start.lastX)/elapsed)+0.3*start.velocity;
    start.lastX=touch.clientX;start.lastAt=now;
    paintSwipe(start,dx);
  },{passive:false});
  document.addEventListener('touchcancel',abandon,{passive:true});
  document.addEventListener('touchend',event=>{
    const start=backSwipeStart;backSwipeStart=null;
    if(!start||start.mode!=='horizontal')return;
    const touch=[...event.changedTouches].find(item=>item.identifier===start.id);
    const dx=Math.max(0,(touch?.clientX??start.lastX)-start.x);
    const complete=!!touch&&(dx>=start.width*0.35||(start.velocity>0.45&&dx>=40));
    finishSwipe(start,complete).catch(()=>showNotice('error'));
  },{passive:true});
  // A completed swipe must never also activate a button beneath the finger.
  document.addEventListener('click',event=>{
    if(Date.now()<blockSwipeClickUntil){event.preventDefault();event.stopImmediatePropagation();}
  },true);
}
document.addEventListener('keydown',event=>{
  const row=event.target.closest('tr[data-user-row]');
  if(row&&event.target===row&&(event.key==='Enter'||event.key===' ')){
    event.preventDefault();userProfile(Number(row.dataset.userRow));
  }
});
document.addEventListener('click',event=>{
  if(!event.target.closest('.action-disclosure,.header-dropdown'))closeActionMenus();
  if(userFilterOpen&&!event.target.closest('.user-filter-area')){
    userFilterOpen=false;const panel=$('userFilterPanel');if(panel)panel.hidden=true;
    document.querySelector('[data-user-filter-toggle]')?.setAttribute('aria-expanded','false');
  }
  const button=event.target.closest('button');
  if(!button){const row=event.target.closest('tr[data-user-row]');if(row){userProfile(Number(row.dataset.userRow));return;}}
  if(!button){const link=event.target.closest('tr.payment-row')?.querySelector('.directory-row-link');if(link){link.click();return;}}
  if(!button||button.disabled)return;
  const run=async()=>{
    if(button.hasAttribute('data-user-filter-close')){
      userFilterOpen=false;const panel=$('userFilterPanel'),toggle=document.querySelector('[data-user-filter-toggle]');
      if(panel)panel.hidden=true;toggle?.setAttribute('aria-expanded','false');toggle?.focus();
    }
    else if(button.hasAttribute('data-user-filter-toggle')){
      userFilterOpen=!userFilterOpen;
      const panel=$('userFilterPanel');
      if(panel)panel.hidden=!userFilterOpen;
      button.setAttribute('aria-expanded',String(userFilterOpen));
    }
    else if(button.hasAttribute('data-user-segment-remove')){
      // Removing the only optional chip keeps the search text and the platform scope.
      if($('userQuery'))state.query=$('userQuery').value;
      userFilterOpen=false;state.segment='all';state.cursor=null;state.previous=[];await load();
    }
    else if(button.dataset.userSegment){
      // Applying a segment must also include unsent text currently in the box.
      // Otherwise the rerender discards the user's query and uses the old one.
      if($('userQuery'))state.query=$('userQuery').value;
      userFilterOpen=false;state.segment=button.dataset.userSegment;state.cursor=null;state.previous=[];await load();
    }
    else if(button.dataset.homeCohort){
      pushSectionBack();const target=button.dataset.homeCohort;
      state.route=target==='pending'?'payments':'users';if(state.route==='payments')state.financeTab='payments';state.status='pending';
      state.segment=['expiring_pro','blocked'].includes(target)?target:'all';state.query='';state.cursor=null;state.previous=[];await load();
    }
    else if(button.dataset.userDays){
      const input=$('accessDays');if(input){input.value=button.dataset.userDays;
        document.querySelectorAll('[data-user-days]').forEach(item=>item.classList.toggle('selected',item===button));}
    }
    else if(button.dataset.userDiscount){campaignCreate('discount',Number(button.dataset.userDiscount));}
    else if(button.dataset.ownerKeyRevoke){await confirmOwnerKeyRevocation(button.dataset.ownerKeyRevoke);}
    else if(button.dataset.financeDiscount){
      const match=/^(visa|alipay|wechat)-(10_days|1_month)$/.exec(button.dataset.financeDiscount);
      if(match)campaignCreate('discount',null,{method:match[1],plan:match[2]});
    }
    else if(button.dataset.menuToggle){toggleActionMenu(button);}
    else if(button.dataset.financeTab){
      if(state.route==='payments'&&['payments','prices','methods','portfolio'].includes(button.dataset.financeTab)){
        const next=button.dataset.financeTab;
        state.financeTab=next;
        financePortfolioRequest++;
        if(next==='payments'){state.cursor=null;state.previous=[];await load();}
        else{state.phase='ready';state.error=null;render();if(next==='portfolio')void loadFinancePortfolio();}
      }
    }
    else if(button.dataset.messageTab){updateMessageLanguage(button.dataset.messageTab);}
    else if(button.dataset.discountTab){switchDiscountTab(button.dataset.discountTab);}
    else if(button.dataset.shopPause){shopPauseEditor(button.dataset.shopPause);}
    else if(button.dataset.workspaceContext){await switchContext(button.dataset.workspaceContext);}
    else if(button.dataset.route){await navigateSection(button.dataset.route);}
    else if(button.dataset.campaignList){await campaignList(button.dataset.campaignList,Number(button.dataset.before)||null);}
    else if(button.dataset.campaignDetail){await campaignDetail(button.dataset.campaignKind,Number(button.dataset.campaignDetail));}
    else if(button.dataset.campaignCreate){campaignCreate(button.dataset.campaignCreate);}
    else if(button.dataset.marketingKind){await marketingEditor(button.dataset.marketingKind);}
    else if(button.dataset.priceTarget){
      const match=/^(visa|alipay|wechat)-(10_days|1_month|3_months)$/.exec(button.dataset.priceTarget);
      if(match)await priceSettings(match[1],match[2]);
    }
    else if(button.dataset.lavaAct){await lavaRowAction(button.dataset.lavaAct,Number(button.dataset.lavaInvoice)||null,Number(button.dataset.lavaUser)||null,button.dataset.lavaOutcome||null);}
    else if(button.dataset.financePortfolioNext){await loadFinancePortfolio(Number(button.dataset.financePortfolioNext));}
    else if(button.dataset.ledgerEntry){await ledgerEntry(Number(button.dataset.ledgerEntry));}
    else if(button.dataset.paymentQrTarget){
      const match=/^(alipay|wechat)-(10_days|1_month|3_months)$/.exec(button.dataset.paymentQrTarget);
      if(match)await priceQrSettings(match[1],match[2],{scope:button.dataset.qrScope||'subscription',campaign_id:Number(button.dataset.qrCampaign)||null,amount:Number(button.dataset.qrAmount)||null});
    }
    else if(button.dataset.marketingNext){await marketingEditor('course_ad',Number(button.dataset.marketingNext));}
    else if(button.dataset.courseAd){editCourseAd(Number(button.dataset.courseAd));}
    else if(button.dataset.userManagement){userManagementEditor(Number(button.dataset.userManagement),button.dataset.userOperation);}
    else if(button.dataset.channelsKind){await channelEditor(button.dataset.channelsKind);}
    else if(button.dataset.channelsNext){await channelEditor('list',Number(button.dataset.channelsNext));}
    else if(button.dataset.channelId){editChannel(Number(button.dataset.channelId));}
    else if(button.dataset.messageUser){messageEditor(Number(button.dataset.messageUser));}
    else if(button.dataset.messageNext){await messageList(button.dataset.messageNext);}
    else if(button.dataset.messageJob){await messageJob(button.dataset.messageJob);}
    else if(button.dataset.messageRun){await runMessage(button.dataset.messageRun);}
    else if(button.dataset.messageStop){await confirmMessageStop(button.dataset.messageStop);}
    else if(button.dataset.messageStopConfirm){await stopMessage(button.dataset.messageStopConfirm);}
    else if(button.dataset.messageControl){messageControlEditor(button.dataset.jobId,button.dataset.messageControl);}
    else if(button.dataset.deliveryId){await deliveryEditor(button.dataset.deliveryId);}
    else if(button.dataset.deliveryNext){await deliveryEditor(null,button.dataset.deliveryNext);}
    else if(button.dataset.payoutId){await payoutEditor(Number(button.dataset.payoutId));}
    else if(button.dataset.payoutNext){await payoutEditor(null,Number(button.dataset.payoutNext));}
    else if(button.dataset.partnerId){await partnerEditor(Number(button.dataset.partnerId));}
    else if(button.dataset.partnerNext){await partnerEditor(null,Number(button.dataset.partnerNext));}
    else if(button.dataset.noticeKey){await noticeEditor(button.dataset.noticeKey);}
    else if(button.dataset.portfolioNext){await portfolioHistory(Number(button.dataset.portfolioNext));}
    else if(button.dataset.courseTab){
      if(state.route!=='course'||state.courseTab===button.dataset.courseTab)return;
      keepCourseEdits();resetTrialRisk();state.courseTab=button.dataset.courseTab;render();
      if(state.courseTab==='tracks'&&!courseAnalytics&&!courseAnalyticsLoading)void loadCourseAnalytics();
      if(state.courseTab==='experiment'&&!courseSalesMetrics&&!courseSalesLoading)void loadCourseSalesStats();
      if(state.courseTab==='trial')void loadTrialRisk();
    }
    else if(button.hasAttribute('data-trial-risk-row')){openTrialRisk(Number(button.dataset.trialRiskRow));}
    else if(button.dataset.courseDays){courseAnalyticsDays=Number(button.dataset.courseDays);void loadCourseAnalytics();}
    else if(button.dataset.statsTab){
      const next=button.dataset.statsTab;
      if(['overview','course','platform','funnel','money','sources','report'].includes(next)&&state.route==='stats'){
        const left=button.closest('.stats-category-tabs')?.scrollLeft||0;
        state.statsTab=next;await load();const tabs=document.querySelector('.stats-category-tabs');if(tabs)tabs.scrollLeft=left;
        if(next==='report'&&!feedbackStats.data&&!feedbackStats.loading)loadFeedbackStats();
      }
    }
    else if(button.dataset.period){state.period=button.dataset.period;await load();}
    else if(button.dataset.platform){state.platform=button.dataset.platform;if(state.route==='stats'&&state.platform!=='overall')state.statsTab='platform';await load();}
    else if(button.dataset.exportFormat){await exportStatistics(button.dataset.exportFormat);}
    else if(button.dataset.feedbackExport){await exportStatistics(button.dataset.feedbackExport,'feedback');}
    else if(button.dataset.loopExport){await exportStatistics(button.dataset.loopExport,'learning_loop');}
    else if(button.dataset.economicsExport){await exportStatistics(button.dataset.economicsExport,'economics');}
    else if(button.dataset.feedbackPeriod||button.dataset.feedbackSource||button.dataset.feedbackRetry){
      cancelStatisticsDownload();feedbackLoadId++;feedbackStats.data=null;feedbackStats.loading=false;
      if(button.dataset.feedbackPeriod)feedbackStats.period=button.dataset.feedbackPeriod;
      if(button.dataset.feedbackSource)feedbackStats.source=button.dataset.feedbackSource;
      await loadFeedbackStats();
    }
    else if(button.dataset.status){state.status=button.dataset.status;state.cursor=null;state.previous=[];await load();}
    else if(button.hasAttribute('data-inbox-filters')){const panel=$('inboxFilterPanel');panel.hidden=!panel.hidden;button.setAttribute('aria-expanded',String(!panel.hidden));}
    else if(button.dataset.statsOpen){document.querySelector(`.stats-category-tabs [data-stats-tab="${button.dataset.statsOpen}"]`)?.click();}
    else if(button.dataset.fxAuto){$('fxAuto').checked=button.dataset.fxAuto==='true';updateEditorSaveEnabled();}
    else if(button.hasAttribute('data-ledger-reverse')){const select=$('ledgerOperation');select.value='reverse';$('drawerTitle').textContent=t('ledgerReverseTitle');button.remove();select.dispatchEvent(new Event('change',{bubbles:true}));}
    else if(button.dataset.langTab){showLangPanel(button.dataset.langTab);}
    else if(button.dataset.segmentValue){const select=button.parentElement.querySelector('select');if(select.disabled)return;select.value=button.dataset.segmentValue;select.dispatchEvent(new Event('change',{bubbles:true}));select.dispatchEvent(new Event('input',{bubbles:true}));}
    else if(button.dataset.courseLimitPlan){keepCourseEdits();courseLimitPlan=button.dataset.courseLimitPlan;render();document.querySelector(`[data-course-limit-plan="${courseLimitPlan}"]`)?.focus({preventScroll:true});}
    else if(button.dataset.paymentDetail){openPaymentDetail(Number(button.dataset.paymentDetail));}
    else if(button.dataset.review){await review(Number(button.dataset.review));}
    else if(button.dataset.userDetail){await userProfile(Number(button.dataset.userDetail));}
    else if(button.dataset.accessUser){accessGrantForm(Number(button.dataset.accessUser));}
    else if(button.dataset.adPlacement){await editAdPlacement(button.dataset.adPlacement);}
    else if(button.dataset.settingKind){await editSetting(button.dataset.settingKind,button.dataset.bank||null);}
    else if(button.dataset.prepareAccess){await prepareAccess(Number(button.dataset.prepareAccess));}
    else if(button.dataset.profilePayments){await moreUserPayments(Number(button.dataset.profilePayments),Number(button.dataset.before),button);}
    else if(button.dataset.userFeedback){await inbox(null,Number(button.dataset.userFeedback));}
    else if(button.dataset.inboxOpen){
      const match=/^(bot|release|android|payment|technical|diagnostic):([1-9][0-9]*)$/.exec(button.dataset.inboxOpen);
      if(match)await openInbox(match[1],Number(match[2]));
    }
    else if(button.dataset.inboxFixed){await resolveInboxFix(button.dataset.fixSource,Number(button.dataset.fixId),button.dataset.inboxFixed);}
    else if(button.hasAttribute('data-inbox-mark-all')){await markAllInboxRead();}
    else if(button.dataset.inboxAttachment){await viewInboxAttachment(button);}
    else if(button.dataset.pushRevoke){await revokePush(button.dataset.pushRevoke);}
    else if(button.dataset.mcpRevoke){await confirmMcpRevoke(button.dataset.mcpRevoke,button.closest('article').querySelector('strong').textContent);}
    else if(button.dataset.action){await action(button.dataset.action);}
    else if(button.dataset.shop&&!shopUi&&inShopContext()){const mod=await loadShopUi();mod?.open?.(button.dataset.shop,button.dataset.arg,button);}
  };run().catch(error=>{if(error.message!=='stale')showNotice(errorKey(error));});
});
document.addEventListener('input',event=>{
  if(event.target.id==='sectionSearchInput'){filterSectionSearch();return;}
  if(event.target.id==='priceAmount')schedulePriceQrRefresh();
  if(event.target.closest?.('#drawerContent'))updateEditorSaveEnabled();
});
document.addEventListener('input',event=>{
  if(event.target.matches('[data-course-limit]'))courseLimitTouched[courseLimitPlan]=true;
  if(event.target.matches('[data-course-limit],#courseTrialDays,#courseTrialReason'))keepCourseEdits();
});
// A required field in another language tab or a folded group is shown before
// the browser points at it.
let revealingInvalid=false;
document.addEventListener('invalid',event=>{
  const panel=event.target.closest?.('[data-lang-panel]'),fold=event.target.closest?.('details:not([open])');
  if(revealingInvalid||(!panel?.hidden&&!fold))return;
  revealingInvalid=true;queueMicrotask(()=>{revealingInvalid=false;});
  if(panel?.hidden)showLangPanel(panel.dataset.langPanel);
  if(fold)fold.open=true;
},true);
document.addEventListener('change',event=>{
  if(event.target.matches('[data-segmented] select'))syncSegmented(event.target);
  if(event.target.id==='campaignSendWhen'){$('campaignSendAtField').hidden=event.target.value!=='later';if(event.target.value!=='later')$('campaignSendAt').value='';updateEditorSaveEnabled();}
  if(event.target.matches('[data-inbox-filter]')){void applyInboxFilter({[event.target.dataset.inboxFilter]:event.target.value});return;}
  if(event.target.id==='portfolioType'){const field=$('portfolioCategoryField'),expense=event.target.value==='expense';if(field){field.hidden=!expense;$('portfolioCategory').required=expense;}}
  if(event.target.id==='fxCode'){updateFxCurrency();return;}
  if(event.target.id==='ledgerOperation'){updateManagementAction();return;}
  if(event.target.id==='discountOperation'){if($('discountStateFields'))$('discountStateFields').hidden=event.target.value==='send';updateManagementAction();return;}
  if(event.target.id==='paymentQrMediaFile')$('paymentQrFileName').textContent=event.target.files?.[0]?.name||t('qrNoFile');
  if(event.target.id==='campaignMediaFile'){void stageCampaignMedia(event.target.files?.[0]);return;}
  if(['campaignButtonAction','campaignButtonCustom'].includes(event.target.id))updateCampaignButtonFields();
  if(event.target.id==='courseTrialEnabled'){const pill=event.target.parentElement.querySelector('.pill');if(pill){pill.textContent=cx(event.target.checked?'yes':'no');pill.className='pill '+(event.target.checked?'green':'gray');}}
  if(event.target.matches('[data-course-window],#courseTrialEnabled')){
    if(event.target.matches('[data-course-window]'))courseLimitTouched[courseLimitPlan]=true;
    keepCourseEdits();return;
  }
  if(event.target.id==='discountTarget'&&$('discountSegment'))$('discountSegment').hidden=Boolean(event.target.value);
  if(event.target.id==='newAdLanguage')updateCourseAdCreateLanguage();
  if(event.target.id==='newAdMediaType'){updateCourseAdCreateMedia();return;}
  if(['messageKind','payoutOperation','partnerOperation','channelOperation','adOperation'].includes(event.target.id))updateManagementAction();
  if(event.target.classList?.contains('chip-select-input'))syncChipText(event.target);
  if(event.target.id==='discountKind')syncDiscountKind();
  if(event.target.id==='userPlatformAll'||event.target.dataset?.sheetPlatform||event.target.id==='userPlatformCriterion')syncUserPlatformSheet(event.target);
  if(event.target.dataset?.discountScope){syncDiscountScopes();if($('campaignCommandValidation'))$('campaignCommandValidation').hidden=true;}
  if(event.target.id==='messageKind'&&$('messageAudienceSection'))$('messageAudienceSection').hidden=event.target.value==='test';
  if(managementDraft?.type==='message'&&(event.target.id==='messageKind'||event.target.id?.startsWith('messageFilter-')||event.target.dataset?.messageDestination)){
    if(event.target.dataset?.messageDestination&&$('messageValidation'))$('messageValidation').hidden=true;
    scheduleMessagePreview();
  }
  if(event.target.id==='payoutProofFile'){void stagePayoutProof(event.target.files[0]);return;}
  if(['promoMediaFile','courseAdMediaFile','paymentQrMediaFile'].includes(event.target.id)){
    const isCourseAd=event.target.id==='courseAdMediaFile',isPaymentQr=event.target.id==='paymentQrMediaFile';
    const isCourseAdVideo=isCourseAd&&($('adOperation')?.value==='replace_video'||managementDraft?.kind==='course_ad_create'&&$('newAdMediaType')?.value==='video');
    const file=event.target.files?.[0]||null,allowed=isCourseAdVideo?['video/mp4','video/quicktime','video/webm','video/x-m4v']:['image/jpeg','image/png','image/webp'];
    const maxBytes=isCourseAdVideo?25*1024*1024:isCourseAd||isPaymentQr?1024*1024:2*1024*1024;
    const previewId=isCourseAd?'courseAdMediaPreview':isPaymentQr?'paymentQrMediaPreview':'promoMediaPreview';
    const validationId=isCourseAd?'courseAdMediaValidation':isPaymentQr?'paymentQrMediaValidation':'promoMediaValidation';
    const invalid=file&&(!allowed.includes(file.type)||file.size<1||file.size>maxBytes);
    const validation=$(validationId);
    if(validation){validation.hidden=!invalid;if(invalid&&(isCourseAd||isPaymentQr))validation.textContent=t(file.size>maxBytes?(isPaymentQr?'paymentQrTooLarge':isCourseAdVideo?'courseAdVideoTooLarge':'courseAdMediaTooLarge'):(isPaymentQr?'paymentQrValidation':isCourseAdVideo?'courseAdVideoValidation':'courseAdMediaValidation'));}
    if(invalid){event.target.value='';if($('promoMediaClear'))$('promoMediaClear').checked=false;
      managementDraft={...managementDraft,mediaFile:null,clearMedia:false};releaseManagementMediaPreview();
      if($(previewId))$(previewId).innerHTML='';return;}
    releaseManagementMediaPreview();
    managementDraft={...managementDraft,mediaFile:file,clearMedia:false};
    if($('promoMediaClear'))$('promoMediaClear').checked=false;
    if(file){managementMediaPreviewUrl=URL.createObjectURL(file);
      if($(previewId))$(previewId).innerHTML=`<figure class="management-media-preview">${isCourseAdVideo?`<video src="${esc(managementMediaPreviewUrl)}" controls playsinline preload="metadata" aria-label="${esc(t('courseAdVideo'))}"></video>`:`<img src="${esc(managementMediaPreviewUrl)}" alt="${esc(t(isPaymentQr?'paymentQrImage':isCourseAd?'courseAdMedia':'promoMedia'))}">`}<figcaption>${esc(String(file.name||'').slice(0,120))} · ${file.size.toLocaleString()} B</figcaption></figure>`;}
    else if($(previewId))$(previewId).innerHTML='';
    return;
  }
  if(event.target.id==='promoMediaClear'){
    if(event.target.checked){const input=$('promoMediaFile');if(input)input.value='';releaseManagementMediaPreview();
      if($('promoMediaPreview'))$('promoMediaPreview').innerHTML='';}
    managementDraft={...managementDraft,mediaFile:null,clearMedia:event.target.checked};return;
  }
  if(event.target.id==='payoutOperation'){
    if($('payoutDaysField'))$('payoutDaysField').hidden=event.target.value!=='deadline';
    if($('payoutProofField')){
      $('payoutProofField').hidden=event.target.value!=='complete';$('payoutProofFile').disabled=event.target.value!=='complete';
      const confirm=document.querySelector('[data-action=managementPrepare]');
      if(confirm)confirm.disabled=event.target.value==='complete'&&!managementDraft?.proofLoaded;
    }
  }
  if(event.target.id==='noticeLanguage')updateNoticeLanguage();
  if(['adTargetMode','newAdTargetMode'].includes(event.target.id)){const checks=$(event.target.id+'Checks');if(checks)checks.hidden=event.target.value!=='custom';}
  if(event.target.id==='channelOperation'&&$('channelActiveField'))$('channelActiveField').hidden=event.target.value==='delete';
  if(event.target.id==='adOperation'){
    const deleting=event.target.value==='delete';
    const replacing=['replace_image','replace_video'].includes(event.target.value);
    const video=event.target.value==='replace_video';
    if($('adActiveField'))$('adActiveField').hidden=!['set_active'].includes(event.target.value);
    if($('adTargetClientsField'))$('adTargetClientsField').hidden=event.target.value!=='set_target_clients';
    if($('adDeleteHint'))$('adDeleteHint').hidden=!deleting;
    const mediaField=$('adMediaField'),mediaInput=$('courseAdMediaFile');
    if(mediaField)mediaField.hidden=!replacing;
    if(mediaInput){mediaInput.disabled=!replacing;mediaInput.required=replacing;mediaInput.accept=video?'video/mp4,video/quicktime,video/webm,video/x-m4v':'image/jpeg,image/png,image/webp';
      if(!replacing){mediaInput.value='';managementDraft={...managementDraft,mediaFile:null};releaseManagementMediaPreview();
        if($('courseAdMediaPreview'))$('courseAdMediaPreview').innerHTML='';}
      if(replacing&&managementDraft?.mediaFile){mediaInput.value='';managementDraft={...managementDraft,mediaFile:null};releaseManagementMediaPreview();if($('courseAdMediaPreview'))$('courseAdMediaPreview').innerHTML='';}}
    if($('courseAdMediaHint'))$('courseAdMediaHint').textContent=t(video?'courseAdVideoHint':'courseAdMediaHint');
    if(!replacing&&$('courseAdMediaValidation'))$('courseAdMediaValidation').hidden=true;
  }
  if(['priceMethod','pricePlan'].includes(event.target.id))updatePriceFields();
  if(event.target.id==='priceQrBaseFile'||event.target.id==='priceQrDiscountFile'){
    void uploadPriceQrInline(event.target.id==='priceQrBaseFile'?'subscription':'subscription_20');return;
  }
  if(['feedbackPeriod','feedbackSource'].includes(event.target.id)){
    const period=event.target.id==='feedbackPeriod',value=event.target.value;
    if(!(period?['weekly','monthly']:['all','bot','release','android']).includes(value))return;
    cancelStatisticsDownload();feedbackLoadId++;feedbackStats.data=null;feedbackStats.loading=false;
    if(period)feedbackStats.period=value;else feedbackStats.source=value;
    loadFeedbackStats().catch(()=>showNotice('error'));
  }
  if(event.target.id==='courseMode'){
    const field=$('courseUntilField');
    if(field)field.hidden=event.target.value!=='free_until';
  }
  if(event.target.closest?.('#drawerContent'))queueMicrotask(updateEditorSaveEnabled);
});
document.addEventListener('submit',event=>{
  if(event.target.id==='inboxSearchForm'){event.preventDefault();const value=$('inboxSearch').value.trim();if(value.length===1||value.length===2){$('inboxSearch').reportValidity();return;}void applyInboxFilter({search:value});return;}
  if(event.target.id==='managementForm'){event.preventDefault();prepareManagement();}
  else if(event.target.id==='searchForm'){event.preventDefault();state.query=$('userQuery').value;state.cursor=null;state.previous=[];load();}

});
document.addEventListener('keydown',event=>{
  if(state.actor&&!event.isComposing&&!event.altKey&&!event.shiftKey&&(event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){
    event.preventDefault();openSectionSearch();return;
  }
  const sectionInput=$('sectionSearchInput');
  if(sectionInput&&!event.isComposing&&!event.ctrlKey&&!event.metaKey&&!event.altKey){
    const rows=[...$('sectionSearchResults').querySelectorAll('button[data-route]')],index=rows.indexOf(event.target);
    if(event.target===sectionInput&&event.key==='ArrowDown'&&rows.length){
      event.preventDefault();rows[0].focus();return;
    }
    if(event.target===sectionInput&&event.key==='Enter'&&sectionInput.value.trim()&&rows.length){
      event.preventDefault();rows[0].click();return;
    }
    if(index>=0&&['ArrowDown','ArrowUp'].includes(event.key)){
      event.preventDefault();
      (event.key==='ArrowDown'?rows[Math.min(index+1,rows.length-1)]:(rows[index-1]||sectionInput)).focus();
      return;
    }
  }
  const statsTab=event.target.closest?.('.stats-category-tabs [data-stats-tab]');
  if(statsTab&&['ArrowLeft','ArrowRight','Home','End'].includes(event.key)){
    const tabs=[...statsTab.closest('.stats-category-tabs').querySelectorAll('[data-stats-tab]')];
    const index=tabs.indexOf(statsTab),n=tabs.length;
    if(index>=0&&n){
      event.preventDefault();
      const target=tabs[event.key==='Home'?0:event.key==='End'?n-1:
        (index+(event.key==='ArrowRight'?1:-1)+n)%n];
      const next=target.dataset.statsTab;
      target.click();
      document.querySelector('[data-stats-tab="'+next+'"]')?.focus();
      return;
    }
  }
  if(event.key==='Escape'){
    if(closeActionMenus(true)){event.preventDefault();return;}
    if(reviewId!==null){event.preventDefault();void closePaymentReview().catch(()=>showNotice('error'));return;}
    closeDrawer();for(const id of ['periodMenu','platformMenu'])if($(id)){$(id).hidden=true;document.querySelector(`[data-action="${id==='periodMenu'?'period':'platform'}"]`)?.setAttribute('aria-expanded','false');}
  }
  const trigger=event.target.closest('[data-menu-toggle]');
  if(trigger&&['ArrowDown','ArrowUp'].includes(event.key)){event.preventDefault();toggleActionMenu(trigger,event.key==='ArrowUp');return;}
  const menu=event.target.closest('.action-menu');
  if(menu&&['ArrowDown','ArrowUp','Home','End'].includes(event.key)){
    event.preventDefault();
    const items=[...menu.querySelectorAll('button:not(:disabled)')],index=items.indexOf(document.activeElement);
    const next=event.key==='Home'?0:event.key==='End'?items.length-1:(index+(event.key==='ArrowDown'?1:-1)+items.length)%items.length;
    items[next]?.focus();return;
  }
  if(event.key==='Tab'&&$('overlay')){
    const controls=[...$('overlay').querySelectorAll('button:not(:disabled),input,select,textarea')].filter(el=>el.getClientRects().length);
    if(!controls.length)return;const first=controls[0],last=controls.at(-1);
    if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus();}
    else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
  }
});
document.addEventListener('focusin',event=>{
  const open=document.querySelector('.action-menu:not([hidden])');
  if(open&&!open.parentElement.contains(event.target))closeActionMenus();
});
window.addEventListener('offline',()=>clearPrivate('offline'));
window.addEventListener('online',()=>{if(!document.hidden)lockAndRequirePasskey();});
window.addEventListener('pagehide',()=>{
  nativePasskey?.control.abort();
  requireForegroundAuthentication();
});
window.addEventListener('pageshow',event=>{
  if(event.persisted){resumeAuthenticationRequired=true;lockAndRequirePasskey();}
});
document.addEventListener('visibilitychange',()=>{
  if(document.hidden){
    stopApprovalWatch();
    // Only the actual native request can briefly obscure the PWA without
    // restarting its ceremony. Keep private views out of the background snapshot.
    if(nativePasskeyPending()){maskNativePasskeyView(true);return;}
    requireForegroundAuthentication();
    return;
  }
  if(nativePasskeyPending())return;
  if(resumeAuthenticationRequired)lockAndRequirePasskey();
  else if(state.phase==='approval')checkApproval().catch(()=>{});
});
window.addEventListener('focus',()=>{if(state.phase==='approval')checkApproval().catch(()=>{});});
window.addEventListener('beforeinstallprompt',event=>{event.preventDefault();installPrompt=event;});
if('serviceWorker' in navigator){
  navigator.serviceWorker.register('/admin/sw.js',{scope:'/admin/',updateViaCache:'none'}).then(registration=>{
    publicRegistration=registration;
    const update=()=>{if(registration.waiting&&navigator.serviceWorker.controller){const button=document.createElement('button');button.className='btn primary shell-update';button.textContent=t('update');button.dataset.action='update';document.body.append(button);}};
    update();registration.addEventListener('updatefound',()=>registration.installing?.addEventListener('statechange',update));
  }).catch(()=>{});
  navigator.serviceWorker.addEventListener('controllerchange',()=>location.reload());
}
// Owner rule: a hint shows one line; longer text folds and opens on tap.
const HINT_SELECTOR='.source-note:not([role=status]):not([aria-live]),.form-hint:not([role=status]):not([aria-live]),.secondary-note:not([role=status]),.section-help,.drawer-note';
let hintFrame=0;
function foldHints(){
  hintFrame=0;
  document.querySelectorAll(HINT_SELECTOR).forEach(node=>{
    if(node.classList.contains('expanded')||!node.offsetParent||node.querySelector('a,button,input,select,textarea'))return;
    node.classList.add('hint-clamp');
    const long=node.scrollHeight>node.clientHeight+1;
    node.classList.toggle('hint-clamp',long);node.classList.toggle('hint-fold',long);
    if(long){node.tabIndex=0;node.setAttribute('role','button');node.setAttribute('aria-expanded','false');}
    else if(node.getAttribute('role')==='button'){node.removeAttribute('tabindex');node.removeAttribute('role');node.removeAttribute('aria-expanded');}
  });
}
function scheduleHints(){if(!hintFrame)hintFrame=requestAnimationFrame(foldHints);}
function toggleHint(node){
  const open=!node.classList.contains('expanded');
  node.classList.toggle('expanded',open);node.classList.toggle('hint-clamp',!open);node.setAttribute('aria-expanded',String(open));
}
document.addEventListener('click',event=>{const hint=event.target.closest('.hint-fold');if(hint)toggleHint(hint);});
document.addEventListener('keydown',event=>{
  const hint=event.target.closest?.('.hint-fold');
  if(hint&&event.target===hint&&(event.key==='Enter'||event.key===' ')){event.preventDefault();toggleHint(hint);}
});
new MutationObserver(scheduleHints).observe(document.body,{childList:true,subtree:true});
addEventListener('resize',scheduleHints);
lockAndRequirePasskey();
})();
