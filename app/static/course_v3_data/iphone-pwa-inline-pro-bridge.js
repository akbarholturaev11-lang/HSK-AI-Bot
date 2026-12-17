/* Runtime PWA-only glue; Telegram checkout keeps its existing behavior. */
(function () {
  "use strict";
  if (!location.pathname.startsWith("/iphone-pwa/")) return;
  var inline = window.HSKPwaInlinePro;
  var path = location.pathname;

  function language() {
    var lang = "ru";
    try { if (typeof LANG === "string" && LANG) lang = LANG; } catch (_) {}
    if (lang === "ru") {
      var q = new URLSearchParams(location.search);
      lang = q.get("lang") || document.documentElement.lang || lang;
    }
    if (lang === "tg") lang = "tj";
    return ["ru", "uz", "tj"].includes(lang) ? lang : "ru";
  }
  function practiceExit(source, paid) {
    if (paid) return; // The inline modal refreshes the server gate on payment.
    if (typeof window.goBack === "function") {
      try {window.goBack();return} catch (_) {}
    }
    location.assign("/iphone-pwa/course?lang="+encodeURIComponent(language()));
  }
  function offer(source, exitToCourse) {
    if (!inline) return false;
    return inline.open({
      source:source,lang:language(),
      onClose:exitToCourse?function(result){practiceExit(source,Boolean(result&&result.paid))}:undefined
    });
  }
  function wrapFunction(name, source) {
    var original = window[name];
    if (typeof original !== "function") return;
    window[name] = function () {
      // On PWA the original showLimitNow mutates the page into a second
      // locked screen. The single fullscreen Pro surface replaces it.
      if (inline) {
        try {window.HskPwaPracticeBoot?.hide?.()}catch(_){}
        try {window.PracticeCoach?.hide?.();window.PracticeCoach?.reset?.()}catch(_){}
        if (offer(source,true)) return;
      }
      return original.apply(this, arguments);
    };
  }

  // Manual checkout inside the PWA Pro surface: fill the screen edge to edge
  // (the parent hides its own Back/X), keep the bottom button on the bottom
  // edge, and preserve its canonical header navigation.
  function embedInProSurface() {
    var doc = document.documentElement, area = {top: 0, bottom: 0};
    try { area = window.parent.HSKPwaInlinePro.safeArea() || area; } catch (_) {}
    doc.classList.add("hsk-inline-embed");
    doc.style.setProperty("--hip-embed-t", Math.max(0, Number(area.top) || 0) + "px");
    doc.style.setProperty("--hip-embed-b", Math.max(0, Number(area.bottom) || 0) + "px");
    var style = document.createElement("style");
    style.textContent =
      "html.hsk-inline-embed .app{padding-top:calc(16px + var(--hip-embed-t));padding-bottom:calc(96px + var(--hip-embed-b))}" +
      "html.hsk-inline-embed .bottom{padding-bottom:calc(11px + var(--hip-embed-b))}" +
      "html.hsk-inline-embed .qr-preview{padding-top:calc(18px + var(--hip-embed-t));padding-bottom:calc(88px + var(--hip-embed-b))}" +
      "html.hsk-inline-embed .qr-preview-bottom{padding-bottom:calc(11px + var(--hip-embed-b))}" +
      "html.hsk-inline-embed .sheet-panel{padding-bottom:calc(17px + var(--hip-embed-b))}" +
      "html.hsk-inline-embed .toast{bottom:calc(88px + var(--hip-embed-b))}";
    document.head.appendChild(style);
    // The canonical PWA checkout owns its one-step Back and first-step X.
    // Do not clone the control or replace every nested step with an exit.

  }

  // NXT-019 (package 3): the course itself owns limits (openLimitPro), the
  // unused-trial offer and the in-page checkout layer on both web hosts.
  if (path === "/iphone-pwa/course") return;

  if (path === "/iphone-pwa/practice/voice") {
    wrapFunction("showPaywall", "v3_voice_limit");
    wrapFunction("goPremium", "v3_voice_limit");
    return;
  }

  var sources = {
    "/iphone-pwa/practice/recognition":"v3_recognition_limit",
    "/iphone-pwa/practice/memorize":"v3_memorize_limit",
    "/iphone-pwa/practice/pronunciation":"v3_pronunciation_limit",
    "/iphone-pwa/practice/test":"v3_test_limit",
    "/iphone-pwa/practice/mistakes":"v3_mistake_review"
  };
  if (sources[path]) {
    wrapFunction("showLimitNow", sources[path]);
    wrapFunction(path.endsWith("/mistakes") ? "goPay" : "goPremium", sources[path]);
    return;
  }

  if (path === "/iphone-pwa/checkout") {
    // Nested manual receipt flow: parent inline sheet owns the return action.
    var originalReturn = window.returnToCourseFromCheckout;
    if (typeof originalReturn === "function") {
      window.returnToCourseFromCheckout = function () {
        try {
          if (window.parent !== window && window.parent.HSKPwaInlinePro &&
              window.parent.HSKPwaInlinePro.closeEmbeddedCheckout(window)) return;
        } catch (_) {}
        return originalReturn.apply(this, arguments);
      };
    }
    if (new URLSearchParams(location.search).get("inline_manual") === "1") {
      // The canonical checkout has a shared first-step Lava card question
      // whenever both methods are configured. The parent Pro sheet ALREADY
      // chose manual, so strip exactly that question on this PWA iframe.
      try { if (typeof state !== "undefined") state.path = "manual"; } catch (_) {}
      var originalFlow=window.flow;
      var selectedManualPlan=new URLSearchParams(location.search).get("plan");
      if(typeof originalFlow==="function"){
        window.flow=function(){
          var steps=originalFlow.apply(this,arguments);
          if (typeof state !== "undefined" && state.path==="manual") {
            // The parent already presented and selected this exact tariff.
            // Skip its duplicate card only after the authenticated overview
            // confirms the same still-sellable ordinary manual plan.
            var selected=["10_days","1_month","3_months"].includes(selectedManualPlan)&&
              state.mode==="subscription"&&state.overview&&state.overview.checkout_allowed!==false&&
              !state.pending&&!state.done&&!state.lavaStatus&&!state.offerExpired&&
              state.plan===selectedManualPlan&&typeof window.hasCurrentPrice==="function"&&window.hasCurrentPrice();
            return steps.filter(function(step){return step!=="card"&&!(selected&&step==="plans")});
          }
          return steps;
        };
      }
      embedInProSurface();
      // The source checkout renders once before this PWA-only bridge is
      // injected. Immediately re-render using the selected manual path
      // so the intermediate Visa question cannot flash during loading.
      try { if (typeof window.render==="function") window.render() } catch (_) {}
    }
    // Shared checkout renders all comparison labels and real discounts itself.
  }
})();
