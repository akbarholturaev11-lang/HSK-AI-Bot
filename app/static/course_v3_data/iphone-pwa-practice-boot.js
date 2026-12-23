/* Practice boot overlay for the iPhone PWA pages and (NXT-019 package 4) the
   same pages inside the Telegram course's practice layer. A Telegram page
   opened on its own (not framed by the course) stays as it was. */
(function () {
  "use strict";
  var params = new URLSearchParams(location.search);
  var pwaPage = /^\/iphone-pwa\/practice\/(recognition|pronunciation|memorize|test|mistakes)$/.exec(location.pathname);
  var telegramPage = /^\/course_v3_(recognition|pronunciation|memorize|test|mistakes)\.html$/.exec(location.pathname);
  var telegramCourse = null;
  if (!pwaPage && telegramPage && params.get("embedded") === "1" && parent !== window) {
    try {
      if (parent.location.origin === location.origin && /^\/course-v3(?:\.html)?$/.test(parent.location.pathname) &&
          parent.RESOURCE && parent.RESOURCE.isPracticeFrame(window)) telegramCourse = parent;
    } catch (_) {}
  }
  if (!pwaPage && !telegramCourse) return;
  document.documentElement.classList.add("hsk-pwa-practice");
  // The shared card shell: the course that opened this page has it on (server
  // `card_shell`), so its own already cached assets are used here too.
  try {
    var course = params.get("embedded") === "1" && parent !== window ? parent : null;
    if (course && course.location.origin === location.origin && course.shellOn && course.shellOn()) {
      Promise.all(course.CARD_SHELL_ASSETS.slice(0, 2).map(function (src) {
        return new Promise(function (done, fail) {
          var css = /\.css\?/.test(src), el = document.createElement(css ? "link" : "script");
          if (css) { el.rel = "stylesheet"; el.href = src; } else { el.async = false; el.src = src; }
          el.onload = done; el.onerror = fail;
          document.head.appendChild(el);
        });
      })).then(function () {
        document.documentElement.classList.add("hsk-shell");
        // The ending (hsk-result.js) comes after the look and holds nothing up.
        (course.CARD_RESULT_ASSETS || []).forEach(function (src) {
          var el = document.createElement("script"); el.async = false; el.src = src; document.head.appendChild(el);
        });
      }, function () {});
    }
  } catch (_) {}
  // Telegram: the course's BackButton is the only Back (owner, 2026-12-20).
  // While the course hides its own duplicate arrows, this page hides its
  // arrow (.hsk-native-back-duplicate) too; Telegram's Back still reaches
  // swipeBack() below through the course's practice layer.
  if (telegramCourse) {
    var syncNativeBack = function () {
      try {
        document.documentElement.classList.toggle("hsk-telegram-back-active",
          telegramCourse.document.documentElement.classList.contains("hsk-telegram-back-active"));
      } catch (_) {}
    };
    syncNativeBack();
    try {
      new MutationObserver(syncNativeBack).observe(telegramCourse.document.documentElement,
        {attributes: true, attributeFilter: ["class"]});
    } catch (_) {}
  }
  var lang = params.get("lang") || "ru";
  if (["uz", "ru", "tj"].indexOf(lang) === -1) lang = "ru";
  var leaving = false;
  function host() {
    if (params.get("embedded") !== "1" || parent === window) return null;
    try {
      var resource = parent.RESOURCE;
      return resource && resource.isPracticeFrame(window) ? resource : null;
    } catch (_) { return null; }
  }
  function back() {
    if (leaving) return;
    var resource = host();
    if (resource) { resource.closePracticeFrame(window); return; }
    beforeClose();
    var url = new URL("/iphone-pwa/course", location.origin);
    url.searchParams.set("tab", "mashq");
    url.searchParams.set("lang", lang);
    var level = params.get("level") || "";
    if (/^(?:hsk[1-4]|nhsk[1-3])$/.test(level)) url.searchParams.set("level", level);
    location.replace(url);
  }
  window.addEventListener("pageshow", function () { leaving = false; });
  function goCourse() {
    var resource = host();
    return !!(resource && resource.closePracticeFrame(window, "course"));
  }
  function checkout(source) {
    var resource = host();
    return !!(resource && resource.openPracticeCheckout(window, source));
  }
  function signIn() {
    var resource = host();
    if (resource) resource.signInFromPractice(window);
    else location.replace("/iphone-pwa");
  }
  function acceptActor(id) {
    var resource = host();
    return !resource || resource.acceptPracticeActor(window, id);
  }
  function beforeClose() {
    if (leaving) return;
    leaving = true;
    ["stopSpeak", "cancelPracticeRecording", "reportResults", "reportWrong"].forEach(function (name) {
      try { if (typeof window[name] === "function") window[name](); } catch (_) {}
    });
  }
  var overlay = document.createElement("div");
  overlay.id = "hsk-pwa-practice-loader";
  overlay.setAttribute("role", "status");
  overlay.setAttribute("aria-live", "polite");
  overlay.innerHTML =
    '<div class="hsk-pwa-practice-loading-content">' +
      '<div class="hsk-pwa-practice-placeholder" aria-hidden="true">🐼</div>' +
    '</div>';
  document.body.appendChild(overlay);
  var ready = false, waitingForInteraction = false, warningTimer = null;
  var practiceKind = (pwaPage || telegramPage)[1];
  var hub = practiceKind === "test" || practiceKind === "mistakes";
  // A session start inside a page the learner already sees: nothing new for
  // the first 300 ms (a start that is ready by then shows no panda); once
  // shown, the panda stays at least 300 ms. Behind the hidden frame (the first
  // load) the parent's entry is what the learner sees, so it owns the timing.
  var PANDA_AFTER_MS = 300, PANDA_MIN_MS = 300;
  var pandaTimer = null, hideTimer = null, pandaShownAt = 0, seen = false;
  function onScreen() {
    try { var frame = window.frameElement; if (frame) return !frame.hidden; } catch (_) {}
    return seen;
  }
  function revealFrame() {
    var resource = host();
    if (resource) resource.revealPracticeFrame(window);
  }
  function update() {
    if (ready) return;
    var component = window.HSKStudyPreparing;
    if (component && typeof component.render === "function") {
      overlay.firstElementChild.innerHTML = component.render(lang);
    }
  }
  function clearPanda() {
    clearTimeout(pandaTimer); clearTimeout(hideTimer);
    pandaTimer = hideTimer = null; pandaShownAt = 0;
  }
  function finishHide() {
    clearPanda();
    ready = true; seen = true;
    if (warningTimer) clearTimeout(warningTimer);
    warningTimer = null;
    overlay.hidden = true;
    overlay.classList.remove("is-waiting");
    document.documentElement.classList.remove("hsk-pwa-practice-loading");
    revealFrame();
  }
  function hide() {
    if (ready || hideTimer) return;
    var left = pandaShownAt ? PANDA_MIN_MS - (Date.now() - pandaShownAt) : 0;
    if (left > 0) { hideTimer = setTimeout(function () { hideTimer = null; hide(); }, left); return; }
    finishHide();
  }
  function retry() { location.reload(); }
  function show() {
    clearPanda();
    ready = false;
    overlay.hidden = false;
    document.documentElement.classList.add("hsk-pwa-practice-loading");
    update();
    if (onScreen()) {
      overlay.classList.add("is-waiting");
      pandaTimer = setTimeout(function () {
        pandaTimer = null;
        if (ready) return;
        overlay.classList.remove("is-waiting");
        pandaShownAt = Date.now();
        // The 300 ms count from the panda's first frame, so a slow phone still shows it 300 ms.
        if (window.requestAnimationFrame) window.requestAnimationFrame(function () {
          if (pandaShownAt && !ready) pandaShownAt = Date.now();
        });
      }, PANDA_AFTER_MS);
    } else overlay.classList.remove("is-waiting");
    if (warningTimer) clearTimeout(warningTimer);
    warningTimer = setTimeout(function () {
      if (ready) return;
      clearPanda();
      overlay.classList.remove("is-waiting");
      var catalog = window.HSKAI_COURSE_I18N && window.HSKAI_COURSE_I18N[lang] || {};
      var p = document.createElement("p");
      p.textContent = catalog["practiceGateError.body"] || "Connection problem";
      var retryButton = document.createElement("button");
      retryButton.type = "button";
      retryButton.className = "hsk-pwa-practice-retry";
      retryButton.textContent = catalog["practiceGateError.retry"] || "Retry";
      retryButton.addEventListener("click", retry);
      var backButton = document.createElement("button");
      backButton.type = "button";
      backButton.className = "hsk-pwa-practice-back";
      backButton.textContent = catalog["practiceGate.back"] || "Back";
      backButton.addEventListener("click", back);
      overlay.firstElementChild.replaceChildren(p, retryButton, backButton);
      revealFrame();
    }, 20000);
  }
  // The Test and Mistakes hubs show no panda: their first paint (the hub, or
  // the Mistakes row placeholders) is the loader. The frame is revealed as
  // soon as that is in the page, so its first paint is on screen; until then
  // the parent's entry covers it. (A hidden frame gets no animation frames,
  // so this cannot wait for one.)
  var hubShown = false;
  function hubDrawn() {
    if (practiceKind === "test")
      return !!document.querySelector("#ex-list .ex, #exam.on, #empty.on, #placement.on");
    return !!document.querySelector("#content > *, #review:not([hidden]), #limit:not([hidden])");
  }
  function revealHub() {
    if (hubShown || !hubDrawn()) return;
    hubShown = true;
    hide();
  }
  if (hub) overlay.hidden = true;
  else show();
  if (document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", update, {once:true});
  else update();
  // Exam/review pages are not gated like the three word exercises. Watch
  // the actual rendered content rather than assuming a network timeout means ready.
  function routeReady() {
    if (!hubShown) { revealHub(); return; }
    if (ready) return;
    if (practiceKind === "test") {
      var exams = document.querySelector("#exam.on, #empty.on, #placement.on");
      var hubPanel = document.getElementById("hub");
      if (exams || (!waitingForInteraction && hubPanel &&
          hubPanel.style.display !== "none" &&
          document.querySelector("#ex-list .ex"))) hide();
    }
    if (practiceKind === "mistakes") {
      if (document.querySelector('#review:not([hidden]), #limit:not([hidden])')) hide();
      if (!waitingForInteraction && document.querySelector(
          "#content .cta, #content .empty, #content .state .ti-wifi-off")) hide();
    }
  }
  if (hub) {
    var observer = new MutationObserver(routeReady);
    observer.observe(document.body, {subtree:true, childList:true,
      attributes:true, attributeFilter:["style","class","hidden"]});
    document.addEventListener("click", function(event) {
      var target = event.target;
      if (practiceKind === "test" && target.closest('[onclick^="openExam("]')) {
        waitingForInteraction = true; show();
      }
      if (practiceKind === "mistakes" && target.closest('[onclick^="startReview("]')) {
        waitingForInteraction = true; show();
      }
    }, true);
    document.addEventListener("DOMContentLoaded", routeReady, {once:true});
  }
  // Recognition and Pronunciation (owner, 2026-11-30): while questions are on
  // screen, every Back (the swipe, the arrow, browser back) asks first, as in
  // the lesson, the exam and the Mistakes review (task 2.6).
  function sessionRunning() {
    if (practiceKind === "recognition") return !!document.querySelector("#body .grid");
    if (practiceKind === "pronunciation") {
      var ctrl = document.getElementById("ctrl"), done = document.getElementById("done");
      return !!(ctrl && ctrl.style.display === "flex" && !(done && done.classList.contains("on")));
    }
    return false;
  }
  var exitSheet = null;
  function exitCopy() {
    try {
      var c = window.HSKAILocaleMap("ui.course_v3_practice.exitConfirm",
        {uz:{title:"", body:"", keep:"", exit:""}, ru:{title:"", body:"", keep:"", exit:""}, tj:{title:"", body:"", keep:"", exit:""}})[lang];
      return c && c.title && c.body && c.keep && c.exit ? c : null;
    } catch (_) { return null; }
  }
  function keepSession() { if (exitSheet) exitSheet.hidden = true; }
  function askExit() {
    var c = exitCopy();
    if (!c) { back(); return; } // No catalog: today's immediate exit.
    if (!exitSheet) {
      exitSheet = document.createElement("div");
      exitSheet.className = "hsk-pwa-exit";
      exitSheet.setAttribute("role", "dialog");
      exitSheet.setAttribute("aria-modal", "true");
      exitSheet.setAttribute("aria-labelledby", "hsk-pwa-exit-title");
      exitSheet.innerHTML = '<div class="hsk-pwa-exit-bd"></div><div class="hsk-pwa-exit-sh">' +
        '<div class="hsk-pwa-exit-panda" aria-hidden="true"></div><h2 id="hsk-pwa-exit-title" tabindex="-1"></h2><p></p>' +
        '<button type="button" class="hsk-pwa-exit-keep"></button>' +
        '<button type="button" class="hsk-pwa-exit-leave"></button></div>';
      exitSheet.querySelector(".hsk-pwa-exit-bd").addEventListener("click", keepSession);
      exitSheet.querySelector(".hsk-pwa-exit-keep").addEventListener("click", keepSession);
      exitSheet.querySelector(".hsk-pwa-exit-leave").addEventListener("click", function () { keepSession(); back(); });
      document.body.appendChild(exitSheet);
    }
    var panda = exitSheet.querySelector(".hsk-pwa-exit-panda");
    try { panda.innerHTML = window.HSKCharacters.render("panda", "wrong"); } catch (_) { panda.innerHTML = ""; }
    exitSheet.querySelector("h2").textContent = c.title;
    exitSheet.querySelector("p").textContent = c.body;
    exitSheet.querySelector(".hsk-pwa-exit-keep").textContent = c.keep;
    exitSheet.querySelector(".hsk-pwa-exit-leave").textContent = c.exit;
    exitSheet.hidden = false;
    exitSheet.querySelector("h2").focus({preventScroll:true}); // the title, as course-v3 sheets do (focusSheetStart)
  }
  // What Back does now: one step inside the page, or null when it leaves.
  function innerBack() {
    if (exitSheet && !exitSheet.hidden) return keepSession;
    if (ready && practiceKind === "test") {
      // An exam or review in progress asks first (task 2.6); the open question closes it.
      if (document.querySelector("#exam-exit:not([hidden])")) return function () { window.keepExam(); };
      if (document.querySelector("#exam.on")) return function () { (window.requestExitExam || window.exitExam)(); };
      if (document.querySelector("#placement.on, #empty.on")) return function () { window.showHub(); };
    }
    if (ready && practiceKind === "mistakes") {
      if (document.querySelector("#limit:not([hidden])")) return function () { window.closeLimit(); };
      if (document.querySelector("#review-exit:not([hidden])")) return function () { window.keepReview(); };
      if (document.querySelector("#review:not([hidden])")) return function () { (window.requestCloseReview || window.closeReview)(); };
    }
    if (ready && sessionRunning()) return askExit;
    return null;
  }
  function swipeBack() {
    var step = innerBack();
    if (step) step(); else back();
  }
  // The course drags this page with the finger only when Back leaves it.
  function backCloses() { return !leaving && !innerBack(); }
  // In the course the edge swipe is the course's own animated NavBack, as
  // in Dictionary and checkout; screen coordinates stay put while the
  // frame follows the finger. A standalone page keeps its own detection.
  function courseNav() {
    if (!host()) return null;
    try {
      var nav = parent.NavBack, top = nav && nav.top();
      return top && top.id === "pwa-practice-layer" ? nav : null;
    } catch (_) { return null; }
  }
  function screenPoint(touch) {
    return {x:Number.isFinite(touch.screenX) ? touch.screenX : touch.clientX,
            y:Number.isFinite(touch.screenY) ? touch.screenY : touch.clientY};
  }
  var swipe = null;
  document.addEventListener("touchstart", function (event) {
    swipe = null;
    if (event.touches.length !== 1 || event.target.closest("input, textarea, select, [contenteditable]")) return;
    var touch = event.touches[0];
    swipe = {x:touch.clientX, y:touch.clientY, dx:0, active:false};
    var nav = courseNav();
    if (!nav) return;
    nav.start({touches:[{clientX:touch.clientX, clientY:touch.clientY}], target:event.target, edgeTarget:event.target,
      cancelable:event.cancelable, preventDefault:function () { event.preventDefault(); }});
    if (!nav._s) { swipe = null; return; }
    swipe.nav = nav; swipe.screen = screenPoint(touch);
  }, {passive:false});
  document.addEventListener("touchmove", function (event) {
    if (!swipe) return;
    if (event.touches.length !== 1) { if (swipe.nav) swipe.nav.cancel(); swipe = null; return; }
    var touch = event.touches[0];
    if (swipe.nav) {
      var point = screenPoint(touch);
      swipe.nav.move({touches:[{clientX:swipe.x + point.x - swipe.screen.x, clientY:swipe.y + point.y - swipe.screen.y}],
        cancelable:event.cancelable, preventDefault:function () { if (event.cancelable) event.preventDefault(); }});
      return;
    }
    var dx = touch.clientX - swipe.x, dy = Math.abs(touch.clientY - swipe.y);
    if (!swipe.active) {
      if (dy > 8 && dy >= Math.abs(dx) * 1.15) { swipe = null; return; }
      if (dx < 12 || dx < dy * 1.25) return;
      swipe.active = true;
    }
    swipe.dx = dx;
    if (event.cancelable) event.preventDefault();
  }, {passive:false});
  document.addEventListener("touchend", function () {
    var current = swipe;
    swipe = null;
    if (current && current.nav) { current.nav.end(); return; }
    if (current && current.active && current.dx >= Math.min(56, Math.max(32, innerWidth - current.x - 8))) swipeBack();
  }, {passive:true});
  document.addEventListener("touchcancel", function () {
    if (swipe && swipe.nav) swipe.nav.cancel();
    swipe = null;
  }, {passive:true});
  // Telegram frame: the course's Telegram WebApp carries the signed initData,
  // haptics and links; the course owns BackButton and the header colours.
  var telegram = telegramCourse && telegramCourse.Telegram && telegramCourse.Telegram.WebApp || null;
  // A server-confirmed limit in a Telegram frame opens the course's Pro sheet
  // at once, as the PWA page opens its own. False: the page keeps its screen.
  function limit(source) {
    if (!telegramCourse) return false;
    var resource = host();
    if (!resource || !resource.openPracticeLimit) return false;
    // As the PWA page does before its own sheet: no loader or coach stays behind.
    hide();
    try { if (window.PracticeCoach) { window.PracticeCoach.hide(); window.PracticeCoach.reset(); } } catch (_) {}
    try { return !!resource.openPracticeLimit(window, source); } catch (_) { return false; }
  }
  window.HskPwaPracticeBoot = {
    hide:hide, show:show, back:back, swipeBack:swipeBack, backCloses:backCloses, goCourse:goCourse,
    checkout:checkout, signIn:signIn, acceptActor:acceptActor, beforeClose:beforeClose,
    telegram:telegram, limit:limit,
    isClosing:function () { return leaving; }
  };
}());
