/* Shared inline Pro checkout for the iPhone PWA and (NXT-019) the Telegram
 * Mini App course. Real price / entitlements always come from the server. */
(function () {
  "use strict";
  // Telegram: only the top-level course document, identified by its signed
  // initData (the server verifies it on every request).
  var TG = window.Telegram && Telegram.WebApp;
  var TG_HOST = (location.pathname==="/course-v3.html"||location.pathname==="/course-v3") &&
    window.parent===window && !!(TG && TG.initData);
  if (!TG_HOST && !/^\/iphone-pwa\/(?:course|practice\/(?:voice|recognition|pronunciation|memorize|test|mistakes))$/.test(location.pathname)) return;
  if (window.HSKPwaInlinePro) return;

  var API = TG_HOST ? {
    overview: "/api/subscription-miniapp/overview",
    start: "/api/subscription-miniapp/lava/start",
    status: "/api/subscription-miniapp/lava/status",
    offer: "/api/subscription-miniapp/exit-offer",
    // Telegram keeps its own funnel: only the opening is recorded, as
    // checkout_opened; the PWA attempt funnel never counts Telegram.
    opened: "/api/subscription-miniapp/inline-opened"
  } : {
    overview: "/api/v3/pwa/subscription/overview",
    start: "/api/v3/pwa/subscription/lava/start",
    status: "/api/v3/pwa/subscription/lava/status",
    offer: "/api/v3/pwa/subscription/exit-offer",
    analytics: "/api/v3/pwa/subscription/inline-event"
  };
  function tgOwner() {
    var id=null;
    try { id=TG.initDataUnsafe&&TG.initDataUnsafe.user&&TG.initDataUnsafe.user.id; } catch (_) {}
    return Number.isSafeInteger(Number(id))&&Number(id)>0 ? Number(id) : null;
  }
  // Telegram opens external pages through the client; a link to Telegram
  // itself stays inside Telegram.
  function openExternal(url) {
    if (TG_HOST) {
      try {
        if (/^https:\/\/t\.me\//.test(url)&&typeof TG.openTelegramLink==="function") {TG.openTelegramLink(url);return}
        if (typeof TG.openLink==="function") {TG.openLink(url);return}
      } catch (_) {}
    }
    try { window.open(url,"_blank","noopener,noreferrer"); } catch (_) {}
  }
  // The learner never sees a payment provider name: one card checkout and
  // one "regular" (bank card / Alipay / WeChat receipt) method.
  var WORDS = {
    ru: {title:"Лимит исчерпан",subtitle:"Оформите Pro, чтобы продолжить",benefits:["Уроки без ограничений","Разговорная практика с ИИ","Учёба без рекламы"],one:"1 месяц",
      three:"3 месяца",six:"6 месяцев",year:"1 год",perMonth:"/ мес",pay:"Получить Pro ⭐️",
      manual:"Обычный способ оплаты",manualHint:"Банковская карта, Alipay или WeChat",
      email:"Email для оплаты",continue:"Продолжить оплату",
      close:"Закрыть",back:"Назад",loading:"Загружаем тарифы…",unavailable:"Тарифы временно недоступны",
      retry:"Повторить",pending:"Оплата ожидает подтверждения",paying:"Проверяем оплату…",
      reopen:"Перейти к оплате",opening:"Открываем страницу оплаты…",paid:"Pro активирован",return:"Вернуться к обучению",
      error:"Не удалось загрузить оплату. Попробуйте ещё раз.",exitTitle:"Специальная скидка 20%",
      exitText:"Заберите скидку на первый платёж и продолжайте обучение",
      accept:"Забрать скидку",decline:"Нет, спасибо",
      renewal:"Продление оплачивается по стандартной цене. Автопродление можно отменить.",
      comparison:"Ориентировочная цена для сравнения, не предыдущая цена",
      saving:"Скидка 20% применена",normal:"Стоимость с учётом действующей скидки",
      manualNoExit:"Скидка 20% действует только при онлайн-оплате картой",
      blocked:"Проверьте текущий платёж или действующую подписку",
      missingEmail:"Укажите действительный email",success:"Платёж подтверждён сервером"},
    uz: {title:"Limit tugadi",subtitle:"Davom etish uchun Pro oling",benefits:["Cheksiz darslar","AI bilan ovozli mashqlar","Reklamasiz o‘rganing"],one:"1 oy",
      three:"3 oy",six:"6 oy",year:"1 yil",perMonth:"/ oy",pay:"Pro ⭐️ olish",
      manual:"Oddiy to‘lov usuli",manualHint:"Bank kartasi, Alipay yoki WeChat",
      email:"To‘lov uchun email",continue:"To‘lovni davom ettirish",
      close:"Yopish",back:"Orqaga",loading:"Tariflar yuklanmoqda…",unavailable:"Tariflar hozir mavjud emas",
      retry:"Qayta urinish",pending:"To‘lov tasdiqlanishi kutilmoqda",paying:"To‘lov tekshirilmoqda…",
      reopen:"To‘lovga o‘tish",opening:"To‘lov sahifasi ochilmoqda…",paid:"Pro faollashtirildi",return:"O‘qishga qaytish",
      error:"To‘lov ma’lumotlari yuklanmadi. Qayta urinib ko‘ring.",exitTitle:"Maxsus 20% chegirma",
      exitText:"Birinchi to‘lov uchun 20% chegirma oling",accept:"Chegirmani olish",decline:"Yo‘q, rahmat",
      renewal:"Keyingi to‘lovlar oddiy narxda. Avtoyangilanishni bekor qilish mumkin.",
      comparison:"Taqqoslash uchun taxminiy narx, oldingi narx emas",
      saving:"20% chegirma qo‘llandi",normal:"Amaldagi chegirmali narx",
      manualNoExit:"20% chegirma faqat karta orqali onlayn to‘lovga tegishli",
      blocked:"Joriy to‘lov yoki faol obunani tekshiring",
      missingEmail:"To‘g‘ri email kiriting",success:"To‘lov serverda tasdiqlandi"},
    tj: {title:"Лимит тамом шуд",subtitle:"Барои идома Pro гиред",benefits:["Дарсҳо бе маҳдудият","Машқи овозӣ бо AI","Омӯзиш бе реклама"],one:"1 моҳ",
      three:"3 моҳ",six:"6 моҳ",year:"1 сол",perMonth:"/ моҳ",pay:"Гирифтани Pro ⭐️",
      manual:"Пардохти оддӣ",manualHint:"Корти бонкӣ, Alipay ё WeChat",
      email:"Email барои пардохт",continue:"Идомаи пардохт",
      close:"Пӯшидан",back:"Бозгашт",loading:"Тарифҳо бор шуда истодаанд…",unavailable:"Тарифҳо дастрас нестанд",
      retry:"Аз нав кӯшиш кунед",pending:"Пардохт интизори тасдиқ аст",paying:"Пардохт санҷида мешавад…",
      reopen:"Ба пардохт гузаштан",opening:"Саҳифаи пардохт кушода мешавад…",paid:"Pro фаъол шуд",return:"Бозгашт ба омӯзиш",
      error:"Маълумоти пардохт дастрас нашуд. Аз нав кӯшиш кунед.",exitTitle:"20% тахфифи махсус",
      exitText:"Барои пардохти аввал 20% тахфиф гиред",accept:"Гирифтани тахфиф",decline:"Не, ташаккур",
      renewal:"Пардохти навбатӣ бо нархи муқаррарӣ аст. Тамдиди худкорро бекор кардан мумкин.",
      comparison:"Нархи тахминӣ барои муқоиса, на нархи қаблӣ",
      saving:"20% тахфиф татбиқ шуд",normal:"Нарх бо тахфифи воқеӣ",
      manualNoExit:"Тахфифи 20% танҳо барои пардохти онлайн бо корт аст",
      blocked:"Пардохти ҷорӣ ё обунаи фаъолро санҷед",
      missingEmail:"Email-и дуруст ворид кунед",success:"Пардохт аз тарафи сервер тасдиқ шуд"}
  };
  var NAMES = { "10_days":"ten", "1_month":"one", "3_months":"three", "6_months":"six", "12_months":"year" };
  var order = ["1_month","3_months","6_months","12_months"];
  var inlineWords={};
  Object.keys(WORDS).forEach(function(locale){
    inlineWords[locale]=Object.assign({supportTitle:"",supportText:"",supportButton:""},WORDS[locale]);
  });
  if(window.HSKAILocaleMap)inlineWords=window.HSKAILocaleMap("ui.subscription.inlinePro.copy1",inlineWords);
  var root, sheet, scroll, body, actions, heading, info, panda, back, closeButton, supportButton, lastFocus, state, tick = null, actorPromise = null, run = 0;
  // NXT-001 2.12. The last overview per source for the verified owner: memory
  // only (it holds the email), dropped when the owner changes. Only the plan
  // count is stored, so the skeleton has as many plans as the server last sent.
  var kept = {}, keptOwner = null, prefetching = false, SLOTS_KEY = "hsk_pwa_pro_plan_slots_v1", PREFETCH_FRESH_MS = 600000;
  // An open reuses the course's verified actor; an owner recheck fetches its own.
  var useHost = true;
  function txt(key) {
    if (["exitTitle","exitText","supportTitle","supportText","supportButton"].indexOf(key)!==-1) {
      return (inlineWords[state.lang]||inlineWords.ru)[key];
    }
    if (key==="more") return HSKSubscriptionPresentation.regionalLabel(state.lang,"more");
    if (key==="ten") return window.HSKAI_COURSE_I18N?.[state.lang]?.["subscriptionNested.planLabels.ten"]||"";
    return (WORDS[state.lang]||WORDS.ru)[key];
  }
  function el(tag, cls, value) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (value !== undefined) node.textContent = value;
    return node;
  }
  function btn(label, cls, fn) {
    var node = el("button",cls,label);
    node.type="button";
    node.addEventListener("click",fn);
    return node;
  }
  function icon(path) {
    return "<svg viewBox=\"0 0 24 24\" width=\"22\" height=\"22\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">"+path+"</svg>";
  }
  /* The course mascot (course-v3.html pandaChar: same head, ears, body,
     colors and motion) in a pose that belongs to each Pro moment. Local SVG,
     no network/font dependency, identical on course and practice pages. */
  function pandaSvg(pose) {
    if(window.HSKCharacters&&window.HSKCharacters.pandaWardrobe)return window.HSKCharacters.pandaWardrobe("offer",pose);
    var INK="#2B2620",MOUTH="#8E3A31",TONGUE="#E07B72",BLUSH="#F5B8C0",GOLD="#E9A916",FACE="#FFFDF7",CREAM="#FFF4DE",DEEP="#D4B27C";
    if (["celebrate","gift","read"].indexOf(pose)<0) pose="pro";
    var celebrate=pose==="celebrate", py=pose==="read"?36.2:34.8;
    function arm(d){return "<path d=\""+d+"\" fill=\"none\" stroke=\""+INK+"\" stroke-width=\"10\" stroke-linecap=\"round\"/>"}
    function paw(x,y,r){return "<ellipse cx=\""+x+"\" cy=\""+y+"\" rx=\"7\" ry=\"5.8\" fill=\""+INK+"\" transform=\"rotate("+r+" "+x+" "+y+")\"/>"}
    function star(x,y,s,delay){return "<path class=\"hip-pd-twinkle\" style=\"animation-delay:"+delay+"s\" transform=\"translate("+x+" "+y+") scale("+s+")\" d=\"M0 -5 L1.2 -1.2 L5 0 L1.2 1.2 L0 5 L-1.2 1.2 L-5 0 L-1.2 -1.2 Z\" fill=\""+GOLD+"\"/>"}
    var eyes=celebrate
      ? "<path d=\"M32 35 q6 -7 12 0\" fill=\"none\" stroke=\"#fff\" stroke-width=\"3\" stroke-linecap=\"round\"/><path d=\"M56 35 q6 -7 12 0\" fill=\"none\" stroke=\"#fff\" stroke-width=\"3\" stroke-linecap=\"round\"/>"
      : "<circle cx=\"38\" cy=\"34\" r=\"4.8\" fill=\"#fff\"/><circle cx=\"62\" cy=\"34\" r=\"4.8\" fill=\"#fff\"/>"
        +"<circle cx=\"38.6\" cy=\""+py+"\" r=\"2.7\" fill=\""+INK+"\"/><circle cx=\"61.4\" cy=\""+py+"\" r=\"2.7\" fill=\""+INK+"\"/>"
        +"<circle cx=\"39.8\" cy=\""+(py-1.6)+"\" r=\"1.1\" fill=\"#fff\"/><circle cx=\"62.6\" cy=\""+(py-1.6)+"\" r=\"1.1\" fill=\"#fff\"/>"
        +"<rect class=\"hip-pd-blink\" x=\"32\" y=\"28\" width=\"12\" height=\"12\" rx=\"5\" fill=\""+INK+"\"/><rect class=\"hip-pd-blink\" x=\"56\" y=\"28\" width=\"12\" height=\"12\" rx=\"5\" fill=\""+INK+"\"/>";
    var mouth=(celebrate||pose==="gift")
      ? "<path d=\"M41 52 q9 11 18 0 q-9 5 -18 0 z\" fill=\""+MOUTH+"\"/><path d=\"M45.5 56.5 q4.5 3.5 9 0 q-4.5 3 -9 0 z\" fill=\""+TONGUE+"\"/>"
      : "<path d=\"M43 53 q7 5 14 0\" stroke=\""+INK+"\" stroke-width=\"2.6\" fill=\"none\" stroke-linecap=\"round\"/>";
    var back="",front="";
    if (pose==="celebrate") {
      back="<path d=\"M30 62 q-15 -7 -17 -23 q6 -6 12 -2 q3 11 11 18 z\" fill=\""+INK+"\"/><path d=\"M70 62 q15 -7 17 -23 q-6 -6 -12 -2 q-3 11 -11 18 z\" fill=\""+INK+"\"/>";
      front=star(10,16,1,0)+star(92,12,.8,.3)+star(52,0,.68,.6);
    } else if (pose==="pro"||pose==="gift") {
      // Both paws present a card from its lower corners: a gold Pro card on
      // the limit screen, a red ticket only for the server-verified offer.
      var gift=pose==="gift";
      back=arm("M31 68 Q24 82 34 88")+arm("M69 68 Q76 82 66 88");
      front="<defs><linearGradient id=\"hipCard"+pose+"\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\">"
        +(gift?"<stop offset=\"0\" stop-color=\"#F0675C\"/><stop offset=\"1\" stop-color=\"#C93A31\"/>"
              :"<stop offset=\"0\" stop-color=\"#F8D376\"/><stop offset=\".55\" stop-color=\"#E9A916\"/><stop offset=\"1\" stop-color=\"#D18C0B\"/>")
        +"</linearGradient></defs>"
        +"<g transform=\"rotate(-4 50 79)\"><rect x=\"30\" y=\"66\" width=\"40\" height=\"24\" rx=\"5\" fill=\"url(#hipCard"+pose+")\" stroke=\""+(gift?"#A92E27":"#B9790A")+"\" stroke-width=\"1.2\"/>"
        +"<path d=\"M34 69.6 h32\" stroke=\""+(gift?"#FFC9C2":"#FFF1C4")+"\" stroke-width=\"1.2\" stroke-linecap=\"round\" opacity=\".8\"/>"
        +"<text x=\"50\" y=\"82\" text-anchor=\"middle\" font-size=\""+(gift?"10":"11")+"\" font-weight=\"900\" letter-spacing=\".4\" fill=\""+(gift?"#fff":"#4A3200")+"\" font-family=\"-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif\">"+(gift?"−20%":"PRO")+"</text></g>"
        +paw(34,89,10)+paw(66,88,-10)
        +star(11,22,.7,0)+star(90,18,.56,.45);
    } else if (pose==="read") {
      back=arm("M31 70 Q22 79 31 86")+arm("M69 70 Q78 79 69 86");
      front="<g transform=\"translate(50 82) scale(1.35)\"><path d=\"M-19 -10q10-5 19 1v25q-9-6-19-1Z\" fill=\"#FFF8E8\" stroke=\"#A8782B\" stroke-width=\"1.6\"/>"
        +"<path d=\"M19 -10q-10-5-19 1v25q9-6 19-1Z\" fill=\"#FFF8E8\" stroke=\"#A8782B\" stroke-width=\"1.6\"/><path d=\"M0 -9v25\" stroke=\"#D5A84C\" stroke-width=\"1.2\"/>"
        +"<path d=\"M-15 -4q6-2 11 1M-15 1q6-2 11 1M4 -3q6-3 11-1M4 2q6-3 11-1\" stroke=\"#D9C7A4\" stroke-width=\"1.1\" fill=\"none\" stroke-linecap=\"round\"/></g>"
        +paw(31,86,20)+paw(69,86,-20);
    }
    return "<svg class=\"hip-pd-char\" viewBox=\"-6 -8 112 116\" width=\"100%\" height=\"100%\" aria-hidden=\"true\" focusable=\"false\">"
      +"<ellipse class=\"hip-pd-ground\" cx=\"50\" cy=\"102\" rx=\"30\" ry=\"6\" fill=\"#211D17\" opacity=\".16\"/>"
      +"<g class=\"hip-pd-core "+(celebrate?"hip-pd-bounce":"hip-pd-breathe")+"\">"
      +back
      +"<ellipse cx=\"38\" cy=\"97\" rx=\"9.5\" ry=\"6.5\" fill=\""+INK+"\"/><ellipse cx=\"62\" cy=\"97\" rx=\"9.5\" ry=\"6.5\" fill=\""+INK+"\"/>"
      +"<path d=\"M31 96 q-7 -29 9 -40 h23 q17 10 10 40 q-20 10 -42 0 z\" fill=\""+DEEP+"\" opacity=\".34\"/>"
      +"<path d=\"M28 94 q-5 -28 9 -36 h26 q14 8 9 36 q-22 7 -44 0 z\" fill=\""+FACE+"\" stroke=\""+INK+"\" stroke-width=\"3\"/>"
      +"<path d=\"M61 61 q13 10 9 31 q-8 4 -18 5 q10 -13 9 -36 z\" fill=\"#B98442\" opacity=\".34\"/>"
      +"<ellipse cx=\"50\" cy=\"80\" rx=\"14\" ry=\"10.5\" fill=\""+CREAM+"\"/>"
      +"<circle cx=\"27\" cy=\"15\" r=\"12\" fill=\""+INK+"\"/><circle cx=\"73\" cy=\"15\" r=\"12\" fill=\""+INK+"\"/>"
      +"<circle cx=\"27\" cy=\"15\" r=\"5\" fill=\"#4A443C\"/><circle cx=\"73\" cy=\"15\" r=\"5\" fill=\"#4A443C\"/>"
      +"<circle cx=\"50\" cy=\"38\" r=\"30\" fill=\""+FACE+"\" stroke=\""+INK+"\" stroke-width=\"3\"/>"
      +"<path d=\"M61 12 q18 12 17 28 q-1 19 -20 27 q13 -17 3 -55 z\" fill=\""+DEEP+"\" opacity=\".34\"/>"
      +"<ellipse cx=\"40\" cy=\"24\" rx=\"13\" ry=\"8\" fill=\"#fff\" opacity=\".72\"/>"
      +"<ellipse cx=\"38\" cy=\"35\" rx=\"9\" ry=\"12\" fill=\""+INK+"\" transform=\"rotate(-12 38 35)\"/>"
      +"<ellipse cx=\"62\" cy=\"35\" rx=\"9\" ry=\"12\" fill=\""+INK+"\" transform=\"rotate(12 62 35)\"/>"
      +eyes
      +"<ellipse cx=\"50\" cy=\"51\" rx=\"11\" ry=\"8\" fill=\""+CREAM+"\" opacity=\".94\"/>"
      +"<path d=\"M46 46.5 q4 -3 8 0 q-2 4 -4 4 q-2 0 -4 -4 z\" fill=\""+INK+"\"/>"
      +"<path d=\"M50 50 v2.6\" stroke=\""+INK+"\" stroke-width=\"2\" stroke-linecap=\"round\"/>"
      +mouth
      +"<ellipse cx=\"29\" cy=\"46\" rx=\"4.8\" ry=\"3.2\" fill=\""+BLUSH+"\" opacity=\".85\"/><ellipse cx=\"71\" cy=\"46\" rx=\"4.8\" ry=\"3.2\" fill=\""+BLUSH+"\" opacity=\".85\"/>"
      +front
      +"</g></svg>";
  }
  function setPanda(pose) {
    panda.hidden=!pose;
    if (!pose || panda.dataset.pose===pose) return;
    panda.dataset.pose=pose;
    if(window.HSKProPanda&&pose!=="gift"){
      window.HSKProPanda.mount(panda,{pose:pose,burst:pose==="celebrate"});
    }else{
      // Keep the existing art usable if the optional asset has not loaded.
      panda.innerHTML=pandaSvg(pose);
    }
  }
  // The course page's verified actor (this window, or the course around a
  // practice frame). Its owner check stays: an owner change leaves the course.
  function courseHost() {
    if (TG_HOST) return window;
    var hosts=[window];
    try { if (window.parent!==window&&window.parent.location.origin===location.origin) hosts.push(window.parent); } catch (_) {}
    for (var i=0;i<hosts.length;i++) {
      try { if (hosts[i].PWA_COURSE_HOST===true&&typeof hosts[i].pwaCourseActor==="function") return hosts[i]; } catch (_) {}
    }
    return null;
  }
  function verifiedOwner() {
    if (TG_HOST) return tgOwner();
    var host=courseHost(), id=null;
    try { id=host&&host.PWA_COURSE_USER_ID; } catch (_) {}
    return Number.isSafeInteger(Number(id))&&Number(id)>0 ? Number(id) : null;
  }
  function noteOwner(id) {
    id=Number(id);
    if (keptOwner!==null&&keptOwner!==id) kept={};
    keptOwner=id;
  }
  function session() {
    if (TG_HOST) {
      var owner=tgOwner();
      return owner ? Promise.resolve({ok:true,user_id:owner,csrf:""}) : Promise.reject(Error("session_invalid"));
    }
    var host=useHost?courseHost():null;
    // One request instead of two: reuse the course's actor when it has one.
    if (host) return host.pwaCourseActor().then(function(data) {
      if (!data || !data.csrf || !Number.isSafeInteger(Number(data.user_id)) || Number(data.user_id)<=0) throw Error("session_invalid");
      return data;
    });
    if (!actorPromise) actorPromise = fetch("/api/v3/pwa-auth/session",{
      credentials:"same-origin",cache:"no-store",redirect:"error"
    }).then(function(r) {
      if (r.status===401) { location.assign("/iphone-pwa"); throw Error("login_required"); }
      if (!r.ok) throw Error("session_unavailable");
      return r.json();
    }).then(function(data) {
      if (!data || data.ok !== true || !data.csrf || (!Number.isSafeInteger(Number(data.user_id)) || Number(data.user_id)<=0))
        throw Error("session_invalid");
      return data;
    }).catch(function(e) { actorPromise=null; throw e; });
    return actorPromise;
  }
  function sessionFor(checkout) {
    return session().then(function(actor) {
      if (!checkout||checkout!==state) throw Error("checkout_closed");
      var owner=Number(actor.user_id);
      if (checkout.ownerId&&checkout.ownerId!==owner) {
        forgetCheckout();
        close();
        throw Error("checkout_owner_changed");
      }
      checkout.ownerId=owner;
      return actor;
    });
  }
  function send(a,path,payload) {
    noteOwner(a.user_id);
    var headers=TG_HOST ? {"Content-Type":"application/json","X-Telegram-Init-Data":TG.initData}
      : {"Content-Type":"application/json","X-HSK-PWA-CSRF":a.csrf};
    return fetch(path,{method:"POST",credentials:"same-origin",cache:"no-store",redirect:"error",
      headers:headers,body:JSON.stringify(payload||{})});
  }
  function request(path,payload) {
    var checkout=state;
    return sessionFor(checkout).then(function(a) {
      return send(a,path,payload);
    }).then(function(r) {
      return r.json().catch(function(){return {}}).then(function(data) {
        if (!r.ok || !data || data.ok===false) {
          if (checkout===state&&(r.status===401||data.error==="pwa_csrf_invalid")) recheckOwner();
          var error = Error(data.error||data.code||"request_failed"); error.code=data.error||data.code;
          throw error;
        }
        return data;
      });
    });
  }
  // Fire-and-forget analytics: real payment state never depends on telemetry.
  function emit(event,plan,method) {
    if (!state) return;
    if (TG_HOST) {
      if (event==="pwa_pro_opened") request(API.opened,{source:state.source,attempt_id:state.attempt}).catch(function(){});
      return;
    }
    var payload = {
      event:event,source:state.source,attempt_id:state.attempt,
      event_id:state.attempt+":"+(++state.eventSeq),
      plan_type:(order.includes(plan||state.plan)||(plan||state.plan)==="10_days")?(plan||state.plan):null,method:method||null
    };
    request(API.analytics,payload).catch(function(){});
  }
  function relativePrice(value) { return HSKSubscriptionPresentation.relativePrice(value); }
  function money(value,currency) {
    var n=Number(value);
    if (!Number.isFinite(n)||n<0) return "";
    return n.toFixed(2)+" "+(currency||"");
  }
  function errorText(code) {
    if (code==="invalid_email") return txt("missingEmail");
    if (code==="subscription_active"||code==="payment_pending"||code==="chargeback_open") return txt("blocked");
    if (code==="plan_unavailable"||code==="lava_unavailable") return txt("unavailable");
    return txt("error");
  }
  function ensure() {
    if (root) return;
    root=el("section");root.id="hsk-inline-pro";root.hidden=true;
    root.setAttribute("role","dialog");root.setAttribute("aria-modal","true");
    sheet=el("div","hip-sheet");
    // The dialog itself takes focus on open, so no button shows a focus ring
    // to touch users; keyboard users tab to Back/Close as usual.
    sheet.tabIndex=-1;
    var header=el("div","hip-header");
    panda=el("div","hip-panda");panda.setAttribute("aria-hidden","true");
    heading=el("h2","hip-title");heading.id="hsk-inline-pro-title";
    info=el("p","hip-summary");
    header.append(panda,heading,info);
    body=el("div","hip-body");
    back=btn("","hip-back",goBack);back.innerHTML=icon("<path d=\"M15 5l-7 7 7 7\"/>");
    closeButton=btn("","hip-close",requestDismiss);closeButton.innerHTML=icon("<path d=\"M6 6l12 12M18 6L6 18\"/>");
    // Content scrolls; the actions stay at the bottom in the thumb zone.
    scroll=el("div","hip-scroll");scroll.append(header,body);
    actions=el("div","hip-actions");
    var toolbar=el("div","hip-toolbar");
    var brand=el("div","hip-brand","HSK AI PRO");
    supportButton=btn("","hip-support",function(){
      if(!state||state.paying||state.screen==="support")return;
      if(document.activeElement&&typeof document.activeElement.blur==="function")document.activeElement.blur();
      state.supportFrom=state.screen;state.screen="support";render();
    });
    supportButton.innerHTML=icon('<path d="M3 14v-3a9 9 0 0 1 18 0v3"/><path d="M3 14v4a2 2 0 0 0 2 2h2v-8H5a2 2 0 0 0-2 2Zm18 0v4a2 2 0 0 1-2 2h-2v-8h2a2 2 0 0 1 2 2Z"/><path d="M17 20c0 2-2 3-5 3h-2"/>');
    toolbar.append(back,closeButton,brand,supportButton);
    sheet.append(toolbar,scroll,actions);
    root.appendChild(sheet);
    root.setAttribute("aria-labelledby",heading.id);
    document.body.appendChild(root);
  }
  function lavaBlock() { return state.data && state.data.lava || null; }
  function manualAllowed() { var lava=lavaBlock(); return !lava || lava.mode!=="lava_only"; }
  var regionOrder=["tj","uz","ru","cn","other"], regionFlags=["🇹🇯","🇺🇿","🇷🇺","🇨🇳","🌐"];
  function regionKey() {
    return Number.isSafeInteger(state.ownerId)&&state.ownerId>0?"hsk_sub_region_v1:pwa:"+state.ownerId:"";
  }
  function manualPlans(region) {
    return manualAllowed()?HSKSubscriptionPresentation.manualRegionalPlans(state.data,region):[];
  }
  function providerPlans() {
    var lava=lavaBlock();
    if (!lava||lava.mode==="manual_only")return [];
    var rows=state.mode!=="exit_discount"&&state.lavaCurrency?HSKSubscriptionPresentation.regionalProviderPlans(
      lava.currency?lava:Object.assign({},lava,{currency:lava.plans?.[0]?.currency}),state.lavaCurrency):lava.plans;
    return (Array.isArray(rows)?rows:[]).filter(function(p){
      return p&&order.includes(p.plan_type)&&p.amount!=null&&Number(p.amount)>0;
    }).sort(function(a,b){return order.indexOf(a.plan_type)-order.indexOf(b.plan_type)});
  }
  function configureRegion(region) {
    var lava=lavaBlock(), api=HSKSubscriptionPresentation;
    var mode=lava?.mode==="both"||lava?.mode==="lava_only"?lava.mode:"manual_only";
    var normalized=lava?.currency?lava:Object.assign({},lava,{currency:lava?.plans?.[0]?.currency});
    var currencies=["USD","RUB"].filter(code=>api.regionalProviderPlans(normalized,code).length);
    if(mode==="manual_only"&&!manualPlans(region).length){
      region=regionOrder.find(code=>manualPlans(code).length)||region;
    }
    var route=api.regionalRoute(region,mode,manualPlans(region).length>0,currencies,normalized.currency);
    state.region=region;state.path=route.path;state.lavaCurrency=route.currency;
    if(!state.lavaCurrency&&currencies.length)state.lavaCurrency=currencies[0];
  }
  function displayPath() {
    if(state.mode==="exit_discount")return "lava";
    return state.path||"lava";
  }
  function available() {
    return displayPath()==="manual"?manualPlans(state.region):providerPlans();
  }
  function regionSelector() {
    var select=el("select","hip-region");
    select.setAttribute("aria-label",HSKSubscriptionPresentation.regionalLabel(state.lang,"country"));
    var choices=providerPlans().length?regionOrder:regionOrder.filter(code=>manualPlans(code).length);
    if(!choices.length){select.hidden=true;return select;}
    choices.forEach(function(code){
      var i=regionOrder.indexOf(code), option=el("option",null,regionFlags[i]+" "+HSKSubscriptionPresentation.regionalLabel(state.lang,code));
      option.value=code;select.appendChild(option);
    });
    select.value=state.region;
    select.addEventListener("change",function(){
      if(!choices.includes(select.value)||state.paying||state.checkoutId)return;
      configureRegion(select.value);
      try { if(regionKey())localStorage.setItem(regionKey(),state.region); }catch(_){}
      state.screen="main";state.error="";render();
    });
    return select;
  }
  function selectedPlan() {
    return available().find(function(p){return p.plan_type===state.plan}) || null;
  }
  function statusKind() {
    var d=state.data;
    if (!d) return "";
    if (d.access && d.access.is_paid) return "paid";
    if (d.pending_payment) return "pending";
    if (d.lava && d.lava.blocked_reason) return "blocked";
    return "";
  }
  function learningBenefit(plans) {
    var data=state.data;
    if (!data || data.learning_pro_eligible!==true || state.error ||
        (!plans.length && !(manualAllowed() && data.payment_details_configured===true))) return "";
    var key=state.source==="v3_locked_lesson" ? "learningPro.lesson" :
      state.source==="v3_mistake_review" ? "learningPro.mistakes" : "";
    return window.HSKAI_COURSE_I18N?.[state.lang]?.[key] || "";
  }
  function elementPlans(all) {
    var rows=available(), path=displayPath();
    var plans=all?rows:(path==="manual"?rows.slice(0,2):rows.filter(function(p){return p.plan_type==="1_month"||p.plan_type==="12_months"}));
    if(!plans.length)plans=rows.slice(0,2);
    var grid=el("div","hip-plans");
    grid.dataset.planCount=String(plans.length);
    plans.forEach(function(plan) {
      var card=btn("","hip-plan",function(){
        if (state.plan===plan.plan_type) return;
        state.plan=plan.plan_type;emit("pwa_pro_plan_selected",plan.plan_type,path);render();
      });
      card.setAttribute("aria-pressed",String(state.plan===plan.plan_type));
      card.dataset.plan=plan.plan_type;
      var discounted=Number(plan.discount_percent)>0 && plan.base_amount!=null;
      var term=el("span","term",txt(NAMES[plan.plan_type]));
      if (discounted) term.appendChild(el("span","badge","−"+Number(plan.discount_percent)+"%"));
      card.appendChild(term);
      var priceLine=el("span","hip-price-line");
      priceLine.appendChild(el("span","price",money(plan.amount,plan.currency)));
      if (discounted) {
        priceLine.appendChild(el("span","comparison",Number(plan.base_amount).toFixed(2)));
      } else {
        var reference=relativePrice(plan.amount);
        if (reference) {
          var strike=el("span","comparison",reference);
          strike.title=txt("comparison");
          strike.setAttribute("aria-label",txt("comparison")+": "+money(reference,plan.currency));
          priceLine.appendChild(strike);
        }
      }
      card.appendChild(priceLine);
      grid.appendChild(card);
    });
    return grid;
  }
  function openManual(selected) {
    if (TG_HOST) {
      // Telegram's manual receipt checkout is its own page; it is not framed.
      var source=state.source, manual=state.onManual;
      emit("pwa_pro_method_selected",selected||null,"manual");close();
      if (typeof manual==="function") manual(source,selected||"");
      return;
    }
    state.manualFrom=state.screen;state.manualPlan=selected||"";
    emit("pwa_pro_method_selected",selected||null,"manual");state.screen="manual";state.error="";render();
  }
  function payButton() {
    var pay=btn(txt("pay"),"hip-primary",function() {
      if (!selectedPlan()||state.fresh!==true) return;
      if(displayPath()==="manual"){openManual(state.plan);return;}
      if (!state.email) {state.emailFrom=state.screen;state.screen="email";state.error="";render();return}
      startPayment();
    });
    pay.disabled=state.fresh!==true;
    return pay;
  }
  function planSlots() {
    var n=2;
    try { var v=localStorage.getItem(SLOTS_KEY); if (v!==null&&/^[0-2]$/.test(v)) n=Number(v); } catch (_) {}
    return n;
  }
  // A skeleton plan holds a real card's lines, hidden, so it has the card's
  // height at every width: term, then reference and price.
  function skeletonPlan(index) {
    var card=el("div","hip-plan hip-skeleton"), line=el("span","hip-price-line");
    card.setAttribute("aria-hidden","true");
    card.appendChild(el("span","term",txt(NAMES[index===1?"12_months":"1_month"])));
    line.append(el("span","comparison","00.00"),el("span","price","00.00 USD"));
    card.appendChild(line);
    return card;
  }
  function rememberSlots(n) { try { localStorage.setItem(SLOTS_KEY,String(n)); } catch (_) {} }
  function header(pose,title,summary) {
    setPanda(pose);
    heading.textContent=title||"";
    info.textContent=summary||"";
    info.hidden=!summary;
  }
  function render() {
    if (!root||!state||root.hidden) return;
    var s=state.screen, plans=available();
    var status=(s==="main"||s==="more"||s==="email")?statusKind():"";
    var view=status?"status":s;
    root.dataset.screen=view;
    closeButton.setAttribute("aria-label",txt("close"));
    back.setAttribute("aria-label",txt("back"));
    var first=(view==="main"||view==="loading")&&state.mode==="subscription"&&!state.paying&&!state.checkoutId;
    closeButton.hidden=!first;back.hidden=first;
    supportButton.setAttribute("aria-label",txt("supportTitle")||"");
    supportButton.disabled=state.paying||view==="loading";
    body.replaceChildren();actions.replaceChildren();
    if (state.error && view!=="exit") body.appendChild(el("p","hip-error",state.error));
    if (view==="main"||view==="loading") {
      header("pro",txt("title"),txt("subtitle"));
      var benefits=el("ul","hip-benefits");
      var learning=view==="main" ? learningBenefit(plans) : "";
      (txt("benefits")||[]).forEach(function(value,index){
        benefits.appendChild(el("li","hip-benefit",index===0 && learning ? learning : value));
      });
      body.appendChild(benefits);
    }
    if (view==="loading") {
      var loadingPlans=el("div","hip-plans");
      loadingPlans.setAttribute("aria-hidden","true");
      for(var n=0,slots=planSlots();n<slots;n++) loadingPlans.appendChild(skeletonPlan(n));
      if (loadingPlans.childNodes.length) body.appendChild(loadingPlans);
      if (state.mode==="subscription") {
        // The country selector's row, kept empty, so nothing moves when it
        // arrives. A select, because each engine draws its own select height.
        var regionSlot=el("select","hip-region");
        regionSlot.disabled=true;regionSlot.tabIndex=-1;
        regionSlot.setAttribute("aria-hidden","true");regionSlot.style.visibility="hidden";
        body.appendChild(regionSlot);
      }
      var loadingCta=btn(txt("pay"),"hip-primary",function(){});
      loadingCta.disabled=true;
      actions.appendChild(loadingCta);
      var placeholder=btn(txt("more"),"hip-secondary",function(){});
      // Reserve the secondary row so the primary button does not jump when
      // the real plans arrive.
      placeholder.disabled=true;placeholder.style.visibility="hidden";placeholder.setAttribute("aria-hidden","true");
      actions.appendChild(placeholder);
      // No visible loading text (decision 5); screen readers keep it.
      var status=el("div","hip-sr",txt("loading"));status.setAttribute("role","status");
      body.appendChild(status);
      return;
    }
    if (view==="support") {
      header("",txt("supportTitle"),txt("supportText"));
      var supportUrl=state.data&&state.data.support_url||"";
      try {var parsed=new URL(supportUrl);if(parsed.protocol!=="https:"&&parsed.protocol!=="tg:")supportUrl=""}catch(_){supportUrl=""}
      if(supportUrl)actions.appendChild(btn(txt("supportButton"),"hip-primary",function(){openExternal(supportUrl)}));
      return;
    }
    if (view==="exit") {
      header("gift",txt("exitTitle"),txt("exitText"));
      actions.appendChild(btn(txt("accept"),"hip-primary",claimExit));
      actions.appendChild(btn(txt("decline"),"hip-secondary",function(){emit("pwa_pro_exit_declined");close()}));
      return;
    }
    if (view==="success") {
      header("celebrate",txt("paid"),txt("success"));
      actions.appendChild(btn(txt("return"),"hip-primary",close));
      return;
    }
    if (view==="waiting") {
      // Keep the installed PWA available while the external checkout is open.
      // The server, not browser navigation, decides whether payment succeeded.
      var waitPlan=state.invoicePlan||null;
      header("read",txt("paying"),
        waitPlan?txt(NAMES[waitPlan.plan_type])+" · "+money(waitPlan.amount,waitPlan.currency):"");
      var checking=el("p","hip-checking");
      checking.setAttribute("aria-hidden","true");
      body.appendChild(checking);
      if (state.paymentUrl) {
        // Real user-gesture fallback if WebKit blocks the async popup.
        // Reopen the already-created invoice; never call the start API again.
        var link=el("a","hip-primary",txt("reopen"));
        link.href=state.paymentUrl;link.target="_blank";link.rel="noopener noreferrer";
        link.addEventListener("click",function(ev){
          rememberCheckout();
          if (TG_HOST) {ev.preventDefault();openExternal(state.paymentUrl);}
        });
        actions.appendChild(link);
      }
      actions.appendChild(btn(txt("return"),"hip-secondary",close));
      return;
    }
    if (view==="status") {
      header(status==="paid"?"celebrate":"read",txt(status),"");
      actions.appendChild(btn(txt("return"),"hip-primary",close));
      if (status==="pending") {
        actions.appendChild(btn(txt("manual"),"hip-secondary",function(){openManual("")}));
      }
      return;
    }
    if (view==="manual") {
      header("","","");
      var iframe=el("iframe","hip-checkout");
      iframe.title=txt("manual");
      iframe.setAttribute("loading","eager");
      var q=new URLSearchParams({embedded:"1",source:state.source,lang:state.lang,mode:"subscription",return_to:"course",inline_manual:"1"});
      if(regionOrder.includes(state.region))q.set("country",state.region);
      if(state.manualPlan)q.set("plan",state.manualPlan);
      iframe.src="/iphone-pwa/checkout?"+q.toString();
      body.appendChild(iframe);
      return;
    }
    if (view==="email") {
      var p=selectedPlan();
      if (!p) {state.screen="main";return render()}
      header("",txt("email"),txt(NAMES[p.plan_type])+" · "+money(p.amount,p.currency));
      var input=el("input","hip-input");
      input.type="email";input.autocomplete="email";input.inputMode="email";
      input.placeholder="name@example.com";input.setAttribute("aria-label",txt("email"));
      input.value=state.email||"";
      input.addEventListener("input",function(){state.email=input.value});
      input.addEventListener("keydown",function(ev){if(ev.key==="Enter"){ev.preventDefault();startPayment()}});
      body.appendChild(input);
      body.appendChild(btn(txt("continue"),"hip-primary",startPayment));
      return;
    }
    if (view==="more") {
      header("",txt("more"),"");
      if (plans.length) {
        if (!selectedPlan()) state.plan=plans[0].plan_type;
        body.appendChild(elementPlans(true));
        if(state.mode==="subscription")body.appendChild(regionSelector());
        if(state.mode==="exit_discount")body.appendChild(el("p","hip-small hip-center",txt("saving")));
        actions.appendChild(payButton());
      } else body.appendChild(el("p","hip-small hip-center",txt("unavailable")));
      return;
    }
    // main (limit offer only; the subscription checkout has no More button)
    if (!plans.length) {
      if (state.error || !manualAllowed()) {
        if (!state.error) body.appendChild(el("p","hip-small hip-center",txt("unavailable")));
        actions.appendChild(btn(txt("retry"),"hip-primary",load));
        if (manualAllowed()) actions.appendChild(btn(txt("manual"),"hip-secondary",function(){openManual("")}));
        return;
      }
      // Card checkout is switched off: the regular method is the only path.
      if (state.fresh===true&&state.mode==="subscription") rememberSlots(0);
      if(state.mode==="subscription")body.appendChild(regionSelector());
      actions.appendChild(btn(txt("pay"),"hip-primary",function(){openManual("")}));
      return;
    }
    var primary=displayPath()==="manual"?plans.slice(0,2):plans.filter(p=>p.plan_type==="1_month"||p.plan_type==="12_months");
    if(!primary.length)primary=plans.slice(0,2);
    if(!primary.some(p=>p.plan_type===state.plan))state.plan=primary[0].plan_type;
    var shown=elementPlans(false);
    if (state.fresh===true&&state.mode==="subscription") rememberSlots(shown.childNodes.length);
    body.appendChild(shown);
    if(state.mode==="subscription")body.appendChild(regionSelector());
    if (state.mode==="exit_discount") body.appendChild(el("p","hip-small hip-center",txt("saving")));
    actions.appendChild(payButton());
    actions.appendChild(btn(txt("more"),"hip-secondary",function(){emit("pwa_pro_more_opened");state.screen="more";state.error="";render()}));
  }
  // The overview on screen, with the learner's country route for a subscription.
  function adopt(data) {
    state.data=data;
    if(state.mode==="subscription"){
      var saved="";try{saved=regionKey()?localStorage.getItem(regionKey()):"";}catch(_){}
      configureRegion(regionOrder.includes(state.region)?state.region:regionOrder.includes(saved)?saved:HSKSubscriptionPresentation.localPaymentRegion(state.lang));
    }
  }
  // quiet=true refreshes prices behind the current screen (checkout resume).
  // quiet="revalidate" refreshes a remembered overview in place (2.12).
  function load(quiet) {
    if (!state) return;
    var revalidate=quiet==="revalidate", current=quiet===true?run:++run;
    if (quiet!==true&&!revalidate) {state.screen="loading";state.error="";render();}
    var source=state.source, mode=state.mode;
    request(API.overview,{source:source,mode:mode,plan:state.plan,
      supports_lava:true,inline_preview:true,attempt_id:state.attempt}).then(function(data) {
      if (!state||current!==run) return;
      adopt(data);state.fresh=true;
      state.email=(data.lava&&data.lava.email)||state.email||"";
      if (mode==="subscription") keep(source,data,false);
      if (quiet!==true&&!revalidate) {
        state.screen="main";
        if (state.pendingError) {state.error=state.pendingError;state.pendingError="";}
      }
      render();
    }).catch(function() {
      if (!state||current!==run||quiet===true) return;
      // A remembered overview is never paid from: a failed refresh is a failed load.
      state.data={};state.screen="main";state.error=txt("error");render();
    });
  }
  function keep(source,data,prefetched) {
    if (keptOwner===null||!data||data.ok===false) return;
    kept[source]={data:data,at:Date.now(),prefetched:prefetched};
  }
  // The overview kept for this owner and source, if it can show at once.
  function keptFor(source) {
    var owner=verifiedOwner(), row=kept[source];
    if (!row||owner===null||owner!==keptOwner) return null;
    var d=row.data;
    // Only plans: never a paid, pending or blocked state from memory.
    if (!d.lava||!Array.isArray(d.lava.plans)||d.access&&d.access.is_paid||d.pending_payment||d.lava.blocked_reason) return null;
    return row;
  }
  // A preview lesson opens the sheet at its half: fetch its overview at the
  // lesson start, quietly. inline_preview records no analytics entry.
  // Profile does the same for its checkout (owner, 2026-11-30); maxAge skips
  // a fetch while this source's last overview is younger than that.
  function prefetch(opts) {
    opts=opts||{};
    var source=String(opts.source||"").slice(0,80);
    if (!source||prefetching||(root&&!root.hidden)||!courseHost()||verifiedOwner()===null) return false;
    if (opts.maxAge>0&&kept[source]&&keptOwner===verifiedOwner()&&Date.now()-kept[source].at<opts.maxAge) return false;
    prefetching=true;
    session().then(function(a) {
      // Only the course's verified owner; never a checkout of another account.
      if (Number(a.user_id)!==verifiedOwner()) throw Error("owner_changed");
      return send(a,API.overview,{source:source,mode:"subscription",plan:"1_month",supports_lava:true,inline_preview:true,
        attempt_id:"inline-"+Date.now()+"-"+Math.floor(Math.random()*1000000)});
    }).then(function(r) {
      return r.ok ? r.json() : null;
    }).then(function(data) {
      if (data&&data.ok!==false&&(!root||root.hidden)) keep(source,data,true);
    }).catch(function(){}).then(function(){prefetching=false});
    return true;
  }
  // The embedded checkout shows this at once (plans only, this owner, at most
  // 10 minutes old) and keeps its pay button off until its own fresh answer.
  // A copy, so the checkout never changes what is kept here.
  function prefetched(source) {
    var row=keptFor(String(source||"").slice(0,80));
    if (!row||Date.now()-row.at>=PREFETCH_FRESH_MS) return null;
    try { return {owner:keptOwner,data:JSON.parse(JSON.stringify(row.data))}; } catch (_) { return null; }
  }
  var RESUME_KEY="hsk_pwa_pro_checkout_v1";
  function rememberCheckout() {
    if (!state||!state.checkoutId||!state.ownerId) return;
    try {
      sessionStorage.setItem(RESUME_KEY,JSON.stringify({id:String(state.checkoutId),
        ownerId:state.ownerId,source:state.source,plan:state.plan,at:Date.now()}));
    } catch (_) {}
  }
  function recalledCheckout(id) {
    try {
      var r=JSON.parse(sessionStorage.getItem(RESUME_KEY)||"null");
      if (r&&Number.isSafeInteger(r.ownerId)&&r.ownerId>0&&String(r.id)===String(id)&&Date.now()-Number(r.at)<2*3600*1000) return r;
    } catch (_) {}
    return null;
  }
  function forgetCheckout() { try { sessionStorage.removeItem(RESUME_KEY); } catch (_) {} }
  // Measured in the app window: a same-origin iframe sees 0 for env().
  function safeArea() {
    var probe=el("div");
    probe.style.cssText="position:fixed;left:0;top:0;visibility:hidden;pointer-events:none;"
      +"padding:env(safe-area-inset-top,0px) 0 env(safe-area-inset-bottom,0px)";
    document.body.appendChild(probe);
    var cs=getComputedStyle(probe);
    var result={top:parseFloat(cs.paddingTop)||0,bottom:parseFloat(cs.paddingBottom)||0};
    probe.remove();
    return result;
  }
  function close() {
    if (!root||root.hidden) return;
    clearInterval(tick);tick=null;run++;root.hidden=true;
    body.replaceChildren();actions.replaceChildren();
    panda.dataset.pose="";panda.replaceChildren();
    document.documentElement.style.overflow=state&&state.previousOverflow||"";
    if (lastFocus&&lastFocus.isConnected) lastFocus.focus({preventScroll:true});
    var wasPaid=Boolean(state&&state.paid);
    if (wasPaid) kept={};
    if (state&&typeof state.onClose==="function") state.onClose({paid:wasPaid});
    state=null;
    if(window.NavBack)window.NavBack.sync();
    if(wasPaid){
      if(location.pathname==="/iphone-pwa/course"||TG_HOST){
        try {
          if(typeof window.refreshPwaCheckoutMap==="function") {
            window.refreshPwaCheckoutMap().catch(function(){});
          }
        }catch(e){}
      } else {
        // Standalone PWA practice re-runs its server-side gate as Pro.
        location.reload();
      }
    }
  }
  function requestDismiss() {
    if (!state) return;
    // An invoice may be in flight or already open: never interrupt it with
    // a discount offer that would start a second checkout.
    if (state.mode==="exit_discount"||state.paying||state.checkoutId||
        state.screen==="success"||state.screen==="waiting"||state.screen==="manual") {emit("pwa_pro_dismissed");close();return}
    if (state.screen==="exit") {emit("pwa_pro_exit_declined");close();return}
    if(state.exitAsked){emit("pwa_pro_dismissed");close();return}
    state.exitAsked=true;
    var current=++run;
    state.screen="loading";render();
    request(API.offer,{action:"view",source:state.source}).then(function(data) {
      if (!state||current!==run) return;
      if (!data.available) {emit("pwa_pro_dismissed");close();return}
      emit("pwa_pro_exit_offered");state.screen="exit";render();
    }).catch(function(){if(state&&current===run){emit("pwa_pro_dismissed");close()}});
  }
  function claimExit() {
    if (!state) return;
    var current=++run;
    state.screen="loading";render();
    request(API.offer,{action:"claim",source:state.source}).then(function(data) {
      if (!state||current!==run) return;
      if (!data.available) {close();return}
      emit("pwa_pro_exit_claimed");state.mode="exit_discount";
      load();
    }).catch(function(){if(state&&current===run){state.error=txt("error");state.screen="main";render()}});
  }
  function goBack() {
    if (!state) return;
    if (state.screen==="support")state.screen=state.supportFrom||"main";
    else if (state.screen==="exit"){emit("pwa_pro_exit_declined");state.screen="main"}
    else if (state.screen==="manual")state.screen=state.manualFrom||"main";
    else if (state.screen==="email")state.screen=state.emailFrom==="more"?"more":"main";
    else if (state.screen==="more")state.screen="main";
    else {requestDismiss();return}
    state.error="";render();
  }
  function backTarget(){return root&&!root.hidden?root:null}
  function navigateBack(){
    if(state&&state.screen==="manual"){
      var frame=body.querySelector("iframe");
      try{if(frame&&typeof frame.contentWindow.hskPwaCheckoutBack==="function"){
        frame.contentWindow.hskPwaCheckoutBack();return;
      }}catch(_){}
    }
    goBack();
  }
  function startPayment() {
    var plan=selectedPlan();
    if (!plan||!state||state.paying||state.checkoutId||displayPath()!=="lava") return;
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test((state.email||"").trim())) {
      if (state.screen!=="email") state.emailFrom=state.screen;
      state.screen="email";state.error=txt("missingEmail");render();return;
    }
    // Do not pre-open about:blank: iOS standalone PWAs can strand the
    // blank window even after a valid payment URL is returned.
    var current=++run, from=state.screen==="email"?(state.emailFrom||"main"):state.screen;
    state.invoicePlan=plan;state.paying=true;state.screen="loading";state.error="";render();
    request(API.start,{plan_type:plan.plan_type,email:state.email.trim(),language:state.lang,
      mode:state.mode,attempt_id:state.attempt,ui_source:state.source,...(state.mode==="subscription"&&state.lavaCurrency?{currency:plan.currency}:{})}).then(function(data){
      if (!state||current!==run) return;
      state.paying=false;
      var url=new URL(data.payment_url);
      if (url.protocol!=="https:" || !(url.hostname==="lava.top"||url.hostname.endsWith(".lava.top")))
        throw Error("invalid_payment_url");
      state.checkoutId=data.checkout_id;state.paymentUrl=url.href;
      // Match the Profile PWA checkout: open the verified URL externally.
      // Never pre-open about:blank or replace the app document. If iOS blocks
      // the async open, the visible link above provides a fresh user gesture.
      state.screen="waiting";render();
      rememberCheckout();
      if (TG_HOST) openExternal(state.paymentUrl);
      else try { window.open(state.paymentUrl,"_blank","noopener"); } catch (_) {}
      beginPolling();
    }).catch(function(err){
      if(!state||current!==run)return;
      state.paying=false;
      emit("pwa_pro_checkout_failed",plan.plan_type,"lava");
      state.error=errorText(err&&err.code);
      if (err&&err.code==="invalid_email") {state.emailFrom=from;state.screen="email";}
      else state.screen=from==="more"?"more":"main";
      render();
    });
  }
  function beginPolling() {
    clearInterval(tick);
    var started=Date.now();
    tick=setInterval(function(){
      if (!state||!state.checkoutId||Date.now()-started>15*60*1000) {clearInterval(tick);tick=null;return}
      if (document.visibilityState==="visible")checkStatus();
    },5000);
    checkStatus();
  }
  function checkStatus() {
    if (!state||!state.checkoutId||state.polling)return;
    var current=run, id=state.checkoutId;
    state.polling=true;
    request(API.status,{checkout_id:id}).then(function(result) {
      if (!state||current!==run)return;
      if (result.status==="paid") {
        clearInterval(tick);tick=null;forgetCheckout();
        state.paid=true;state.screen="success";state.checkoutId=null;render();
      } else if (result.status==="failed") {
        clearInterval(tick);tick=null;forgetCheckout();state.checkoutId=null;state.paymentUrl=null;
        // load() advances run, so the old request's finally cannot reset this flag.
        state.polling=false;
        emit("pwa_pro_checkout_failed");state.pendingError=txt("error");load();
      }
    }).catch(function(){}).finally(function(){if(state&&current===run)state.polling=false});
  }
  function open(opts) {
    var wasClosed=!root||root.hidden, shown=openSheet(opts);
    // NXT-001: focus after the first render. Focusing first made the browser
    // lay the sheet out twice before its first frame.
    if (wasClosed&&state&&!root.hidden) {
      sheet.focus({preventScroll:true});
      if(window.HSKProPanda) window.HSKProPanda.glint(heading);
    }
    return shown;
  }
  function openSheet(opts) {
    opts=opts||{};
    ensure();
    if (!root.hidden)return true;
    lastFocus=document.activeElement;
    var lang=String(opts.lang||document.documentElement.lang||"ru").toLowerCase();
    if(lang==="tg")lang="tj";
    if(!WORDS[lang])lang="ru";
    actorPromise=null;useHost=true;
    state={lang:lang,source:String(opts.source||"v3_paywall").slice(0,80),
      mode:"subscription",screen:"loading",plan:"1_month",email:"",region:"",path:"",lavaCurrency:"",ownerId:opts.resume?.ownerId||0,attempt:"inline-"+Date.now()+"-"+Math.floor(Math.random()*1000000),eventSeq:0,
      data:null,fresh:false,error:"",pendingError:"",polling:false,paying:false,emailFrom:"main",exitAsked:false,onClose:opts.onClose,onManual:opts.onManual,
      previousOverflow:document.documentElement.style.overflow};
    root.hidden=false;
    if(window.NavBack){
      if(!NavBack.LAYERS.some(function(layer){return layer.id==="hsk-inline-pro"}))
        NavBack.LAYERS.unshift({id:"hsk-inline-pro",target:backTarget,close:navigateBack});
      NavBack.sync();
    }
    document.documentElement.style.overflow="hidden";
    root.setAttribute("aria-label","HSK AI Pro");
    var resume=opts.resume;
    if (resume) {
      // Back from the payment page: the server, not the redirect, decides.
      if (resume.plan&&order.indexOf(resume.plan)!==-1) state.plan=resume.plan;
      if (resume.outcome==="success") {
        state.checkoutId=resume.checkoutId;state.screen="waiting";render();
        beginPolling();load(true);
      } else {
        forgetCheckout();
        if (resume.outcome==="fail") state.pendingError=txt("error");
        load();
      }
      return true;
    }
    emit("pwa_pro_opened");
    // Repeat open: the remembered overview at once; pay waits for the fresh one.
    // A prefetched one from this lesson is the fresh answer, used once.
    var row=keptFor(state.source);
    if (row) {
      state.ownerId=keptOwner;adopt(row.data);state.screen="main";
      if (row.prefetched&&Date.now()-row.at<PREFETCH_FRESH_MS) {
        row.prefetched=false;state.fresh=true;
        state.email=(row.data.lava&&row.data.lava.email)||"";
        render();return true;
      }
      render();load("revalidate");return true;
    }
    load();
    return true;
  }
  function closeEmbeddedCheckout(child) {
    if (!state||state.screen!=="manual"||!body)return false;
    var iframe=body.querySelector("iframe");
    if (!iframe||iframe.contentWindow!==child)return false;
    state.screen=state.manualFrom||"main";render();return true;
  }
  document.addEventListener("keydown",function(ev) {
    if (!root||root.hidden)return;
    if (ev.key==="Escape"){ev.stopImmediatePropagation();ev.preventDefault();navigateBack()}
  });
  function recheckOwner(checkInvoice) {
    actorPromise=null;
    // An open sheet asks the server itself; a closed one keeps the course's actor.
    if (!state) return;
    useHost=false;
    sessionFor(state).then(function(){if(checkInvoice)checkStatus();}).catch(function(){});
  }
  document.addEventListener("visibilitychange",function(){
    if(document.visibilityState==="visible")recheckOwner(true);
  });
  window.addEventListener("pageshow",function(e){if(e.persisted)recheckOwner(true);});
  window.HSKPwaInlinePro={open:open,close:close,prefetch:prefetch,prefetched:prefetched,closeEmbeddedCheckout:closeEmbeddedCheckout,safeArea:safeArea,trialPandaSvg:function(){return pandaSvg('pro')}};
  // The provider returns to /iphone-pwa/course?pro_checkout=<id>&pro_return=…
  (function resumeFromProvider() {
    if (location.pathname!=="/iphone-pwa/course") return;
    var q=new URLSearchParams(location.search), raw=q.get("pro_checkout"), outcome=q.get("pro_return");
    if (raw===null) return;
    q.delete("pro_checkout");q.delete("pro_return");
    try { history.replaceState(history.state,"",location.pathname+(q.toString()?"?"+q.toString():"")+location.hash); } catch (_) {}
    if (!/^[1-9][0-9]{0,11}$/.test(raw)) return;
    var record=recalledCheckout(raw)||{};
    open({source:record.source||"v3_locked_lesson",lang:q.get("lang")||undefined,
      resume:{checkoutId:Number(raw),plan:record.plan,ownerId:record.ownerId,
        outcome:outcome==="success"?"success":outcome==="fail"?"fail":"cancel"}});
  })();
})();
