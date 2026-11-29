/* Standalone iPhone PWA practice boot overlay; completely inert in Telegram. */
(function () {
  "use strict";
  if (!/^\/iphone-pwa\/practice\/(?:recognition|pronunciation|memorize|test|mistakes)$/.test(location.pathname)) return;
  document.documentElement.classList.add("hsk-pwa-practice");
  var params = new URLSearchParams(location.search);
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
  var practiceKind = location.pathname.split("/").pop();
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
  function swipeBack() {
    if (ready && practiceKind === "test") {
      // An exam or review in progress asks first (task 2.6); the open question closes it.
      if (document.querySelector("#exam-exit:not([hidden])")) { window.keepExam(); return; }
      if (document.querySelector("#exam.on")) { (window.requestExitExam || window.exitExam)(); return; }
      if (document.querySelector("#placement.on, #empty.on")) { window.showHub(); return; }
    }
    if (ready && practiceKind === "mistakes") {
      if (document.querySelector("#limit:not([hidden])")) { window.closeLimit(); return; }
      if (document.querySelector("#review-exit:not([hidden])")) { window.keepReview(); return; }
      if (document.querySelector("#review:not([hidden])")) { (window.requestCloseReview || window.closeReview)(); return; }
    }
    back();
  }
  var swipe = null;
  document.addEventListener("touchstart", function (event) {
    swipe = null;
    if (event.touches.length !== 1 || event.target.closest("input, textarea, select, [contenteditable]")) return;
    var touch = event.touches[0];
    swipe = {x:touch.clientX, y:touch.clientY, dx:0, active:false};
  }, {passive:true});
  document.addEventListener("touchmove", function (event) {
    if (!swipe) return;
    if (event.touches.length !== 1) { swipe = null; return; }
    var touch = event.touches[0], dx = touch.clientX - swipe.x, dy = Math.abs(touch.clientY - swipe.y);
    if (!swipe.active) {
      if (dy > 8 && dy >= Math.abs(dx) * 1.15) { swipe = null; return; }
      if (dx < 12 || dx < dy * 1.25) return;
      swipe.active = true;
    }
    swipe.dx = dx;
    if (event.cancelable) event.preventDefault();
  }, {passive:false});
  document.addEventListener("touchend", function () {
    var complete = swipe && swipe.active && swipe.dx >= Math.min(56, Math.max(32, innerWidth - swipe.x - 8));
    swipe = null;
    if (complete) swipeBack();
  }, {passive:true});
  document.addEventListener("touchcancel", function () { swipe = null; }, {passive:true});
  window.HskPwaPracticeBoot = {
    hide:hide, show:show, back:back, swipeBack:swipeBack, goCourse:goCourse,
    checkout:checkout, signIn:signIn, acceptActor:acceptActor, beforeClose:beforeClose,
    isClosing:function () { return leaving; }
  };
}());
