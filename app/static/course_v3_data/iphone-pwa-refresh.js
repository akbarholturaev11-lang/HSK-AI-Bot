/* Pull-to-refresh for the Course, Rating and Profile tabs on both web hosts
   (iPhone PWA and, under the swipe guard below, the Telegram Mini App).
   A standalone Home Screen app has no browser reload control. Pulling the
   page down from its top edge refreshes the tab in place (task 2.10, design
   decision 14): one exact distance arms it, an arc around the icon fills
   with the pull and takes the accent colour when armed, and the released
   ring spins until the page's regions have settled. The page reloads only
   when the server copy of its HTML is newer. Inert outside the PWA course
   route and whenever any layer, lesson or sheet is open. */
(function (root) {
  "use strict";
  if (!root.location) return;
  var isPwa = root.location.pathname === "/iphone-pwa/course";
  if (!isPwa && root.location.pathname !== "/course-v3.html") return;
  // THRESHOLD is finger travel. The ring follows the finger at FOLLOW, at
  // most MAX px, and moves half of that (as before).
  var TABS = {course: 1, rating: 1, profile: 1}, THRESHOLD = 140, FOLLOW = 0.6, MAX = 120;
  var MIN_SPIN = 600, TURN = 800, ARC = 2 * Math.PI * 14, ACCENT = "var(--cin,#c8423a)";
  var start = null, travel = 0, node = null, svg = null, arc = null, icon = null, busy = false, run = 0;
  function activeTab() {
    var on = document.querySelector(".scr.on");
    var id = on && on.id ? on.id.replace(/^s-/, "") : "";
    return TABS[id] ? id : "";
  }
  function blocked() {
    return !!document.querySelector(
      "#flow.on,#sheet.on,#paywall.on,#secov.on,#resourceov.on,#tour.on,#upov.on,#writeov.on," +
      "#levelup.on,#pwa-checkout-layer,#pwa-practice-layer:not([hidden])," +
      "#hsk-pwa-notice-root:not([hidden]),#hsk-pwa-feedback-root:not([hidden]),#hsk-launch-splash:not(.is-done)," +
      "#hsk-inline-pro:not([hidden]),#hsk-pwa-shake-root:not([hidden]),html.qs-open");
  }
  function reduced() {
    try { return !!root.matchMedia && root.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (_) { return false; }
  }
  function indicator() {
    if (node) return node;
    node = document.createElement("div");
    node.id = "hsk-pwa-refresh-ring";
    node.setAttribute("aria-hidden", "true");
    node.setAttribute("data-state", "idle");
    node.style.cssText = "position:fixed;left:50%;top:calc(env(safe-area-inset-top,0px) + 6px);z-index:9000;" +
      "width:34px;height:34px;margin-left:-17px;border-radius:50%;display:grid;place-items:center;" +
      "background:var(--card,#fff);color:var(--ink2,#6b6258);box-shadow:0 2px 10px rgba(0,0,0,.12);" +
      "font-size:18px;opacity:0;pointer-events:none";
    node.innerHTML = '<svg width="34" height="34" viewBox="0 0 34 34" style="position:absolute;left:0;top:0">' +
      '<circle cx="17" cy="17" r="14" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"' +
      ' transform="rotate(-90 17 17)"/></svg><i class="ti ti-refresh"></i>';
    svg = node.firstChild; arc = svg.firstChild; icon = node.lastChild;
    document.body.appendChild(node);
    return node;
  }
  function draw(distance) {
    var n = indicator(), armed = distance >= THRESHOLD, part = Math.min(1, distance / THRESHOLD);
    var ring = Math.min(MAX, distance * FOLLOW);
    n.style.transition = "";
    n.style.opacity = String(part);
    n.style.transform = "translateY(" + Math.round(ring / 2) + "px)";
    n.style.color = armed ? ACCENT : "";
    arc.style.strokeDasharray = (armed ? ARC : ARC * part) + " " + ARC;
    icon.style.transform = "rotate(" + Math.round(ring * 3) + "deg)";
    n.setAttribute("data-state", armed ? "armed" : "pull");
  }
  function hide(animate) {
    start = null; travel = 0;
    if (!node) return;
    node.style.transition = animate ? "transform .2s ease-out,opacity .15s" : "";
    node.style.opacity = "0"; node.style.transform = "translateY(0)";
    node.setAttribute("data-state", "idle");
  }
  function reloadUrl(tab) {
    var url = new URL(root.location.href);
    url.searchParams.set("tab", tab);
    return url.pathname + url.search;
  }
  function reload(url) {
    try { root.location.replace(url + root.location.hash); } catch (_) { root.location.reload(); }
  }
  // The address this page was loaded from: the page rewrites its own query
  // afterwards, and only the loaded address is in the browser's cache.
  function loadedUrl() {
    try {
      var nav = root.performance.getEntriesByType("navigation")[0], url = new URL(nav.name);
      if (url.origin === root.location.origin && url.pathname === root.location.pathname) return url.pathname + url.search;
    } catch (_) {}
    return root.location.pathname + root.location.search;
  }
  // One conditional request for the page's own cached HTML, normally a 304.
  // Only a newer server copy reloads; an equal date, no date or a failure does not.
  function newer() {
    var url = loadedUrl(), page = Date.parse(document.lastModified);
    if (!root.fetch || !isFinite(page)) return Promise.resolve(false);
    var control = root.AbortController ? new root.AbortController() : null;
    var timer = setTimeout(function () { if (control) control.abort(); }, 10000);
    return root.fetch(url, {cache: "no-cache", credentials: "same-origin", signal: control ? control.signal : undefined})
      .then(function (res) {
        var server = Date.parse(res.headers.get("Last-Modified") || "");
        var yes = res.ok && !res.redirected && isFinite(server) && server > page;
        // An unchanged page's body is never needed.
        if (!yes && res.body && res.body.cancel) res.body.cancel().catch(function () {});
        return yes;
      }, function () { return false; })
      .then(function (yes) { clearTimeout(timer); return yes; });
  }
  function refresh(tab) {
    var n = indicator(), url = reloadUrl(tab), id = ++run, spin = null, regions = null;
    busy = true;
    n.style.transition = "transform .2s ease-out,opacity .15s";
    n.style.opacity = "1"; n.style.color = ACCENT; icon.style.transform = "";
    n.style.transform = "translateY(" + Math.round(THRESHOLD * FOLLOW / 2) + "px)";
    n.setAttribute("data-state", "spin");
    if (reduced()) arc.style.strokeDasharray = ARC + " " + ARC;
    else {
      arc.style.strokeDasharray = ARC * 0.75 + " " + ARC;
      try { spin = svg.animate([{transform: "rotate(0deg)"}, {transform: "rotate(360deg)"}], {duration: TURN, iterations: Infinity}); } catch (_) {}
    }
    try { regions = typeof root.pwaPullRefresh === "function" ? root.pwaPullRefresh(tab) : null; } catch (_) { regions = null; }
    // A page that cannot refresh in place (its course failed to load) keeps
    // the previous full reload.
    if (!regions || typeof regions.then !== "function") {
      if (isPwa) reload(url); else { if (spin) spin.cancel(); busy = false; hide(true); }
      return;
    }
    (function watch() {
      if (id !== run || !busy) return;
      n.style.opacity = activeTab() === tab ? "1" : "0";
      root.requestAnimationFrame(watch);
    }());
    var version = isPwa ? newer().then(function (yes) { if (yes) reload(url); return yes; }) : Promise.resolve(false);
    Promise.all([regions.then(null, function () { return false; }), version,
                 new Promise(function (done) { setTimeout(done, MIN_SPIN); })]).then(function (result) {
      if (result[1]) return; // the page is leaving; the ring spins until it does
      if (spin) spin.cancel();
      busy = false;
      n.style.transition = "opacity .15s";
      n.style.opacity = "0";
      n.setAttribute("data-state", "idle");
    });
  }
  var telegram = null;
  if (!isPwa && root.INIT_DATA && root.Telegram && root.Telegram.WebApp) {
    telegram = root.Telegram.WebApp;
    var owned = false;
    // NXT-019: the native swipe is off on every refreshable tab (as in the PWA)
    // and back on everywhere else, so other screens still swipe to minimize.
    // On Lenta a vertical swipe is the next series, so it is off there too.
    function syncNativeSwipe() {
      var desired = !!activeTab() || !!document.querySelector("#s-stories.on");
      try {
        if (desired && !owned && typeof telegram.disableVerticalSwipes === "function" && telegram.isVerticalSwipesEnabled !== false) {
          telegram.disableVerticalSwipes(); owned = true;
        } else if (!desired && owned && typeof telegram.enableVerticalSwipes === "function") {
          telegram.enableVerticalSwipes(); owned = false;
        }
      } catch (_) {}
    }
    if (root.MutationObserver) Object.keys(TABS).concat("stories").forEach(function (tab) {
      var screen = document.getElementById("s-" + tab);
      if (screen) new MutationObserver(syncNativeSwipe).observe(screen, {attributes:true,attributeFilter:["class"]});
    });
    root.addEventListener("pageshow", syncNativeSwipe);
    root.addEventListener("pagehide", function () {
      if (owned && typeof telegram.enableVerticalSwipes === "function") { try { telegram.enableVerticalSwipes(); } catch (_) {} owned = false; }
    });
    syncNativeSwipe();
  }
  document.addEventListener("touchstart", function (ev) {
    if (busy || ev.touches.length !== 1) return;
    var tab = activeTab();
    if (!tab || blocked()) return;
    // Telegram: refresh only while its own swipe to minimize is really off
    // (Bot API 7.7+). On an older client the SDK cannot turn it off, and the
    // same pull would also minimize the Mini App, so the gesture stays Telegram's.
    if (!isPwa && !(telegram && telegram.isVerticalSwipesEnabled === false)) return;
    var el = ev.target && ev.target.nodeType === 1 ? ev.target : null;
    var screen = document.getElementById("s-" + tab);
    // The sticky plan is still at the top of the viewport lower on the path.
    var plan = tab === "course" && el && !!el.closest("#s-course .tplan-c");
    if (!plan && (root.scrollY || 0) > 0) return;
    for (; el && el !== document.body; el = el.parentElement) {
      if (el.hasAttribute("data-nb-ignore") || (!plan && el.scrollTop > 0)) return;
      var oy = getComputedStyle(el).overflowY;
      if (el !== screen && (oy === "auto" || oy === "scroll") && el.scrollHeight > el.clientHeight + 4) return;
    }
    start = {x: ev.touches[0].clientX, y: ev.touches[0].clientY, plan:plan, tab:tab};
  }, {passive: true});
  document.addEventListener("touchmove", function (ev) {
    if (!start || ev.touches.length !== 1) return;
    var dy = ev.touches[0].clientY - start.y, dx = ev.touches[0].clientX - start.x;
    if (activeTab() !== start.tab || dy <= 0 || Math.abs(dx) > dy || (!start.plan && (root.scrollY || 0) > 0)) { hide(false); return; }
    // Only reserve a clearly downward gesture from the plan; upward and
    // horizontal gestures keep their normal native handling.
    if (start.plan && dy >= 8 && ev.cancelable) ev.preventDefault();
    travel = dy;
    draw(dy);
  }, {passive: false});
  document.addEventListener("touchend", function () {
    var tab = activeTab(), armed = !!start && start.tab === tab && travel >= THRESHOLD;
    if (!armed || busy || blocked() || !tab) { if (start) hide(true); return; }
    start = null; travel = 0;
    refresh(tab);
  }, {passive: true});
  document.addEventListener("touchcancel", function () { if (!busy) hide(false); }, {passive: true});
}(window));
