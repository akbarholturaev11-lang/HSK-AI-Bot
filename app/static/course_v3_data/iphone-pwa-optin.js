/* Reminder asks of the installed iPhone app (openspec/changes/course-reminder-optin).
 *
 * course-v3.html loads it when the verified map has an `optin` block, and for
 * settingsGuide() when the Push switch of Settings meets a refused phone;
 * Telegram has no system permission of ours and never gets one. The server
 * says what may be shown now (app/services/course_optin.py) and counts it.
 * This module adds what only the phone knows: whether notifications are
 * allowed here. The system window opens from a tap on our button, never by
 * itself. Allowed but switched off is the learner's own OFF: nothing is asked.
 */
(function (root) {
  "use strict";
  if (!root || root.HskPwaOptin) return;
  var doc = root.document;
  var SEEN = "hsk_pwa_optin_state:", WAIT = "hsk_pwa_optin_wait", ONBOARDING = "hsk_pwa_optin_onboarding", SETTINGS = "settings";
  var BLUE = "#2F6F9E";
  var EVERY = 1500, TRIES = 40;
  var atLessonEnd = null, layer = null, lastFocus = null, theme = null;
  var told = {}, telling = false, sent = 0, reading = null, timer = 0, tries = 0, touchY = 0;

  function msg(key, group) { return root.courseMessage((group || "optin") + "." + key, ""); }
  function esc(value) { return root.esc(value == null ? "" : value); }
  function inbox() { return root.HskPwaInbox; }
  function push() { return inbox() ? inbox().pushInfo() : { supported: false }; }
  function due() { return root.MAP && root.MAP.optin || {}; }
  function stored(key, value) {
    try {
      if (value === undefined) return root.localStorage.getItem(key);
      if (value === null) root.localStorage.removeItem(key);
      else root.localStorage.setItem(key, value);
    } catch (_) { /* Private mode: the server's count still holds. */ }
    return null;
  }
  /* What this phone says now; "" where it cannot be asked at all. */
  function permission() {
    if (!push().supported) return "";
    var now = root.Notification.permission;
    return now === "granted" ? "granted" : now === "denied" ? "blocked" : "askable";
  }
  function asking() { return push().enabled && (permission() === "askable" || permission() === "blocked"); }
  function report(key, action, state) {
    var body = { key: key, action: action }, turn = ++sent;
    if (state) body.permission = state;
    return root.savePreferences({ optin: body }).then(function (reply) {
      // Only the newest answer says what is due now: a late one would bring back a banner just put away.
      if (turn === sent && reply && reply.ok && reply.optin && root.MAP) { root.MAP.optin = reply.optin; paint(); }
      return !!(reply && reply.ok);
    });
  }
  function shown(key) {
    if (told[key]) return;
    told[key] = true;
    report(key, "shown");
  }
  /* The push settings are read before anything is drawn, so the tap itself can open the system window. */
  function read() {
    if (!inbox() || !push().supported) return Promise.resolve(false);
    if (!reading) {
      reading = inbox().refreshPushStatus().then(function () { tellState(); return true; }, function () {
        reading = null;
        return false;
      });
    }
    return reading;
  }
  /* A permission changed in iOS settings is one event, told once from this phone. */
  function tellState() {
    var now = permission(), key = SEEN + root.PWA_COURSE_USER_ID, last = stored(key);
    if (!root.MAP || !root.MAP.optin || !now || last === now) return;
    // iOS says "default" at every start of an app it has refused: that is no news.
    if (now === "askable" && last === "blocked") return;
    report("state", "changed", now).then(function (saved) { if (saved) stored(key, now); });
  }

  /* ---------- the answer ---------- */
  function accept(key, after) {
    if (permission() === "askable") {
      // First of all, inside the tap: iOS opens the window only from a gesture.
      var answered = inbox().togglePush();
      report(key, "accept");
      Promise.resolve(answered).then(function () {
        report(key, "result", permission());
        tellState();
        paint();
        // The phone refused by itself, with no window: a tap never ends in nothing.
        if (push().refusedUnseen) guide(key, after); else after();
      });
      return;
    }
    // Refused before: only iOS settings can allow it, so the way there is shown.
    report(key, "accept");
    guide(key, after);
  }
  function guide(key, after) {
    stored(WAIT, key);
    steps(after);
  }
  /* Allowed already, so no window opens. A refused attempt is made again at the learner's next tap. */
  function subscribe(done) {
    function attempt(again) {
      if (push().subscribed) return done();
      if (!push().enabled) return;
      Promise.resolve(inbox().togglePush()).then(function () {
        if (push().subscribed) return done();
        if (again && permission() === "granted") doc.addEventListener("click", function () { attempt(false); }, { once: true, capture: true });
      });
    }
    attempt(true);
  }
  /* E1 was shown before there was an account (li-onboarding-runtime.js): it is
     told now, and a permission given there becomes a subscription. */
  function fromOnboarding() {
    var kept = null, left;
    try { kept = JSON.parse(stored(ONBOARDING) || "null"); } catch (_) { /* unreadable: nothing to tell */ }
    if (!Array.isArray(kept) || telling) return;
    telling = true;
    left = kept.slice(0, 3);
    (function next() {
      var item = left[0];
      if (!item) {
        if (permission() === "granted") return subscribe(function () { stored(ONBOARDING, null); tellState(); paint(); });
        return stored(ONBOARDING, null);
      }
      report(String(item.key), String(item.action), item.permission).then(function (saved) {
        if (!saved) { telling = false; return; } // the next opening tells it again
        left.shift();
        stored(ONBOARDING, JSON.stringify(left));
        next();
      });
    })();
  }
  /* Back from iOS settings with the permission: subscribe without any window. */
  function resume() {
    var key = stored(WAIT);
    if (!key || permission() !== "granted") return;
    read().then(function (ready) {
      if (!ready || !stored(WAIT)) return;
      stored(WAIT, null);
      if (layer && layer.getAttribute("data-optin") === "steps") layer.querySelector("[data-optin-main]").click();
      if (!push().subscribed) inbox().togglePush();
      if (key !== SETTINGS) report(key, "result", "granted");
      tellState();
      paint();
    });
  }

  /* ---------- drawings ---------- */
  function panda(pose) { return root.HSKCharacters ? root.HSKCharacters.pandaWardrobe("guide", pose, false) : ""; }
  var BELL = '<svg viewBox="0 0 24 24"><path d="M12 2a1.6 1.6 0 0 0-1.6 1.6v.5A6 6 0 0 0 6 10v4.2L4.4 17a.8.8 0 0 0 .7 1.2h13.8a.8.8 0 0 0 .7-1.2L18 14.2V10a6 6 0 0 0-4.4-5.9v-.5A1.6 1.6 0 0 0 12 2Zm-2.2 17.6a2.3 2.3 0 0 0 4.4 0Z" fill="currentColor"/></svg>';
  function button(name, label, cls) {
    return '<button type="button" class="' + cls + '" data-optin-' + name + ">" + esc(label) + "</button>";
  }
  function open(kind, html, handlers) {
    close();
    lastFocus = doc.activeElement;
    layer = doc.createElement("div");
    layer.id = "hsk-optin";
    layer.className = kind === "page" ? "oi-page" : "oi-low";
    layer.setAttribute("data-optin", kind);
    layer.innerHTML = '<div class="oi-scrim"></div><section class="oi-card" role="dialog" aria-modal="true" aria-labelledby="hsk-optin-title" tabindex="-1">'
      + html + "</section>";
    layer.addEventListener("click", function (event) {
      if (event.target.closest("[data-optin-main]")) handlers.main();
      else if (event.target.closest("[data-optin-no]")) handlers.no();
      else if (event.target.classList.contains("oi-scrim") && handlers.outside) handlers.outside();
    });
    layer.addEventListener("keydown", function (event) {
      var list = layer.querySelectorAll("button"), last = list[list.length - 1];
      if (event.key === "Escape" && handlers.outside) { event.preventDefault(); handlers.outside(); }
      if (event.key !== "Tab" || !list.length) return;
      if (event.shiftKey && (doc.activeElement === list[0] || doc.activeElement === layer.lastChild)) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && doc.activeElement === last) { event.preventDefault(); list[0].focus(); }
    });
    layer._outside = handlers.outside || null;
    doc.body.appendChild(layer);
    var page = doc.querySelector(".wrap");
    if (page) page.inert = true;
    layer.querySelector(".oi-card").focus({ preventScroll: true });
    if (root.NavBack) root.NavBack.sync();
  }
  function close() {
    if (!layer) return;
    layer.remove();
    layer = null;
    var page = doc.querySelector(".wrap");
    if (page && !doc.getElementById("pwa-checkout-layer")) page.inert = false;
    if (lastFocus && lastFocus.isConnected) lastFocus.focus({ preventScroll: true });
    if (root.NavBack) root.NavBack.sync();
  }

  /* E8-E10: one reason at a lesson's end, with the notification it would send. */
  function reason(ask, done) {
    var name = ask.reason, tiles = new Array(13).join("<u></u>");
    function leave() { close(); done(); }
    open("page", '<h2 id="hsk-optin-title">' + esc(msg(name + ".title")) + "</h2>"
      + '<div class="oi-phone" aria-hidden="true"><div class="oi-frame"><div class="oi-note"><img src="/assets/hsk-ai-logo-256.png" alt=""><div>'
      + "<p><span>HSK AI</span><span>" + esc(ask.time || msg("now")) + "</span></p><b>" + esc(msg(name + ".head")) + "</b><em>" + esc(msg(name + ".text"))
      + '</em></div></div><div class="oi-tiles">' + tiles + "</div></div></div>"
      + '<div class="oi-foot">' + button("main", msg("enable"), "oi-cta") + button("no", msg("notNow"), "oi-text") + "</div>", {
      main: function () { accept(ask.key, leave); },
      no: function () { report(ask.key, "later"); leave(); }
    });
    // The hand feels the notification land on the drawn phone (oiDrop); no sound asks for permission.
    var note = layer.querySelector(".oi-note");
    root.loadCues();
    root.setTimeout(function () { if (note.isConnected && !root.fxOff()) root.momentCue("nudge"); }, 600);
    shown(ask.key);
  }
  /* E12. Outside or back is only "later"; the words are for good. */
  function sheet(key) {
    open("sheet", '<i class="oi-grip"></i><div class="oi-panda" aria-hidden="true">' + panda("wave") + "</div>"
      + '<h2 id="hsk-optin-title">' + esc(msg("sheet.title")) + "</h2><p>" + esc(msg("sheet.text")) + "</p>"
      + button("main", msg("enable"), "oi-cta") + button("no", msg("sheet.never"), "oi-text"), {
      main: function () { accept(key, close); },
      no: function () { report(key, "never"); close(); },
      outside: function () { report(key, "close"); close(); }
    });
    shown(key);
  }
  /* A refused permission lives in iOS settings, which a web app cannot open. */
  function steps(after) {
    function strong(text) { return "<b>" + esc(text) + "</b>"; }
    function line(key, parts) {
      return Object.keys(parts).reduce(function (text, name) { return text.split("{" + name + "}").join(strong(parts[name])); },
        esc(msg(key, "optinIphone")));
    }
    function leave() { close(); after(); }
    open("steps", '<i class="oi-grip"></i><div class="oi-panda" aria-hidden="true">' + panda("point") + "</div>"
      + '<h2 id="hsk-optin-title">' + esc(msg("title", "optinIphone")) + "</h2><ol>"
      + "<li><span>" + line("step1", { section: msg("section", "optinIphone"), app: "HSK AI" }) + "</span></li>"
      + "<li><span>" + line("step2", { allow: msg("allow", "optinIphone") }) + "</span></li></ol>"
      + button("main", msg("ok", "optinIphone"), "oi-cta"), { main: leave, outside: leave });
  }

  /* ---------- E7: the banner on the course home ---------- */
  function tint(on) {
    var meta = doc.querySelector('meta[name="theme-color"]');
    if (!meta || on === (theme !== null)) return;
    if (on) { theme = meta.getAttribute("content"); meta.setAttribute("content", BLUE); }
    else { if (meta.getAttribute("content") === BLUE) meta.setAttribute("content", theme); theme = null; }
  }
  function onCourse() { return root.SCREEN === "course" && !(root.NavBack && (root.NavBack.blocked() || root.NavBack.top())); }
  function retint() {
    var low = layer && layer.className === "oi-low";
    tint(!!doc.getElementById("hsk-optin-bar") && root.SCREEN === "course" && (low || onCourse()));
  }
  function room(on) {
    var home = doc.getElementById("s-course");
    if (home) home.classList.toggle("oi-has-bar", on);
  }
  function dropBanner() {
    var bar = doc.getElementById("hsk-optin-bar");
    if (bar) bar.remove();
    room(false);
    tint(false);
  }
  function closeBanner(key) {
    if (root.MAP && root.MAP.optin) root.MAP.optin.banner = null;
    dropBanner();
    report(key, "close");
  }
  function banner(key) {
    var home = doc.getElementById("s-course"), bar = doc.getElementById("hsk-optin-bar");
    if (!home || bar && bar.parentNode === home && bar.getAttribute("data-key") === key) return;
    if (bar) bar.remove();
    bar = doc.createElement("div");
    bar.id = "hsk-optin-bar";
    bar.setAttribute("role", "region");
    bar.setAttribute("aria-label", msg("banner"));
    bar.setAttribute("data-key", key);
    if (told[key]) bar.className = "still";
    bar.innerHTML = '<span class="oi-bar-panda" aria-hidden="true">' + panda("wave") + "<i>" + BELL + "</i></span><p>" + esc(msg("banner")) + "</p>"
      + button("on", msg("on"), "oi-bar-on");
    bar.querySelector("[data-optin-on]").addEventListener("click", function () {
      accept(key, function () { if (asking()) closeBanner(key); });
    });
    // A swipe up puts it away for an hour.
    bar.addEventListener("touchstart", function (event) { touchY = event.touches[0].clientY; }, { passive: true });
    bar.addEventListener("touchend", function (event) {
      if (touchY - event.changedTouches[0].clientY > 28) closeBanner(key);
    }, { passive: true });
    home.insertBefore(bar, home.firstChild);
    room(true);
  }

  function idle() {
    var splash = doc.getElementById("hsk-launch-splash");
    return onCourse() && !layer && doc.visibilityState === "visible" && (!splash || splash.classList.contains("is-done"));
  }
  /* A screen counts once the learner can see it: not behind the splash, a lesson or another sheet. */
  function look() {
    timer = 0;
    var bar = due().banner, low = due().sheet, waiting = false;
    retint();
    if (!asking() || tries++ > TRIES) return;
    if (idle()) {
      if (bar && doc.getElementById("hsk-optin-bar")) shown(bar.key);
      if (low && !told[low.key]) return sheet(low.key);
    }
    waiting = bar && !told[bar.key] || low && !told[low.key];
    if (waiting) timer = root.setTimeout(look, EVERY);
  }
  function paint() {
    var bar = due().banner;
    if (!bar || !asking()) dropBanner(); else { banner(bar.key); retint(); }
    if (!timer) timer = root.setTimeout(look, EVERY);
  }

  root.HskPwaOptin = {
    /* After every drawing of the course home. */
    home: function () {
      tries = 0;
      if (!doc.querySelector("#levelup.on,#flow.on")) atLessonEnd = null; // that lesson's end has passed
      read().then(function (ready) { if (ready) { fromOnboarding(); resume(); paint(); } else dropBanner(); });
    },
    /* A finished lesson's answer; the ask waits for the end of its celebrations. */
    lesson: function (reply) {
      atLessonEnd = reply && reply.optin && reply.optin.ask || null;
      if (atLessonEnd) read();
    },
    /* The last screen of a lesson's end; false when there is nothing to ask. */
    lessonEnd: function (done) {
      var ask = atLessonEnd;
      atLessonEnd = null;
      if (!ask || !asking() || !msg(ask.reason + ".title")) return false;
      reason(ask, done);
      return true;
    },
    /* The Push switch of Settings on a phone that refuses: for every learner, with or without the asks. */
    settingsGuide: function () { guide(SETTINGS, function () {}); }, retint: retint, // for a layer that colours the status bar itself
    backTarget: function () { return layer && layer._outside ? layer.querySelector(".oi-card") : null; },
    back: function () { if (layer && layer._outside) layer._outside(); }
  };
  if (root.NavBack) root.NavBack.LAYERS.unshift({
    id: "pwa-optin", target: root.HskPwaOptin.backTarget, close: root.HskPwaOptin.back
  });
  // The status bar keeps the band's colour only while the course itself is on top.
  var cover = new root.MutationObserver(retint);
  ["s-course", "flow", "levelup", "sheet", "secov", "resourceov"].forEach(function (id) {
    var node = doc.getElementById(id);
    if (node) cover.observe(node, { attributes: true, attributeFilter: ["class"] });
  });
  doc.addEventListener("visibilitychange", function () {
    if (doc.visibilityState !== "visible") return;
    tellState();
    resume();
    paint();
  });
})(window);
