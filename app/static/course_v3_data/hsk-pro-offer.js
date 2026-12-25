/* The Pro offer at a limit: one module for the Telegram Mini App and the learner PWA.
 *
 * course-v3.html loads it only when a refusal carries the server's `offer`
 * (app/services/pro_offer.py). The server decides what is offered and to whom;
 * this module only shows it, starts the free Pro and returns the learner to the
 * lesson. Nothing here waits for a request before it opens or closes.
 */
(function (root) {
  "use strict";
  if (!root || root.HskProOffer) return;
  var doc = root.document, SOURCES = { lesson_limit: "v3_locked_lesson", lesson_icon: "v3_lesson_icon" };
  var sheet = null, view = null, returnFocus = null;

  function msg(key, values) {
    var text = root.courseMessage("proOffer." + key, "");
    Object.keys(values || {}).forEach(function (name) { text = text.split("{" + name + "}").join(values[name]); });
    return root.esc(text);
  }
  function current(icon) {
    var limit = root.MAP && root.MAP.lesson_limit, offer = limit && limit.offer;
    var css = doc.querySelector('link[href*="/hsk-pro-offer.css"]');
    if (!css || !css.sheet) return null; // never a sheet without its look
    if (!offer || !SOURCES[offer.door] || offer.door === "lesson_icon" && !icon || offer.offer !== "trial" && offer.offer !== "price") return null;
    if (offer.left > 0) return offer; // the learner tapped the crown while lessons are left
    return Date.parse(offer.opens_at) > root.serverNow() ? offer : null; // already open again: the map is old
  }
  function lesson(idx) { return typeof idx === "number" ? root.allLessons()[idx] : null; }

  /* ---------- drawings ---------- */
  var TICK = '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l5 5L19.5 7"/></svg>';
  var CROWN = '<svg viewBox="0 0 64 52"><defs><linearGradient id="po-crown" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#F6C945"/><stop offset=".55" stop-color="#E9A916"/><stop offset="1" stop-color="#E04A40"/></linearGradient></defs><path d="M6 12l13 11L32 4l13 19 13-11-5 30H11z" fill="url(#po-crown)" stroke="#B9820A" stroke-width="2" stroke-linejoin="round"/><rect x="11" y="44" width="42" height="7" rx="3.5" fill="#E04A40"/></svg>';
  var CARDS = '<svg viewBox="0 0 60 48"><rect x="6" y="9" width="34" height="34" rx="7" fill="#BFE5CF" transform="rotate(-9 23 26)"/><rect x="20" y="6" width="34" height="36" rx="7" fill="#2FA06A"/><text x="37" y="32" font-size="22" font-weight="800" text-anchor="middle" fill="#fff">字</text></svg>';
  var CLOCK = '<svg viewBox="0 0 48 48"><circle cx="24" cy="24" r="20" fill="#D9E7F1" stroke="#2F6F9E" stroke-width="4"/><path d="M24 13v11l8 5" fill="none" stroke="#2F6F9E" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></svg>';

  /* ---------- when the lessons open: the learner's own day, by the server's clock ---------- */
  function local(at) {
    var date = new Date(at);
    try {
      var there = new Date(date.toLocaleString("en-US", { timeZone: root.deviceZone(), hourCycle: "h23" }));
      return isNaN(there) ? date : there;
    } catch (error) { return date; }
  }
  function opens(at) {
    var date = local(at), next = local(root.serverNow());
    next.setDate(next.getDate() + 1);
    if (date.toDateString() === next.toDateString()) return { tomorrow: true, text: msg("tomorrow") };
    return { tomorrow: false, text: ("0" + date.getHours()).slice(-2) + ":" + ("0" + date.getMinutes()).slice(-2) };
  }

  /* ---------- the sheet ---------- */
  function card(tag, cls, art, name, value) {
    return "<" + tag + ' class="po-card ' + cls + '"><i aria-hidden="true">' + art + "</i><b>" + name + "</b><span>" + value + "</span></" + (tag.split(" ")[0]) + ">";
  }
  function draw(error) {
    var trial = view.offer.offer === "trial", left = view.offer.left > 0 ? view.offer.left : 0;
    var when = left ? { text: String(left) } : opens(view.offer.opens_at);
    sheet.innerHTML = '<div class="po-dim"></div><div class="po-sheet" role="dialog" aria-modal="true" aria-labelledby="po-title" tabindex="-1">'
      + '<h2 id="po-title">' + msg(left ? "left" : "title", { count: left }) + '</h2><div class="po-cards' + (view.offer.practice ? "" : " po-two") + '">'
      + card("div", "po-pro", CROWN, msg("lesson"), msg(trial ? "free" : "get")).replace("<i", '<em class="po-tick" aria-hidden="true">' + TICK + "</em><i")
      + (view.offer.practice ? card('button type="button"', "po-practice", CARDS, msg("practice"), msg("free")) : "")
      + card("div", "po-wait", CLOCK, msg("lessons"), when.text) + "</div>"
      + (error ? '<p class="po-fine po-err" role="alert">' + root.esc(root.courseMessage("trialFail", "")) + "</p>"
        : trial ? '<p class="po-fine">' + msg("fine") + "</p>" : "")
      + '<button type="button" class="po-go">' + msg(trial ? "start" : "buy") + "</button>"
      + '<button type="button" class="po-later">' + msg(when.tomorrow ? "laterTomorrow" : "later") + "</button></div>";
    sheet.querySelector(".po-go").onclick = trial ? start : buy;
    sheet.querySelector(".po-later").onclick = sheet.querySelector(".po-dim").onclick = later;
    if (view.offer.practice) sheet.querySelector(".po-practice").onclick = function () { hide(); root.App.show("mashq"); };
  }
  function open(ctx) {
    var offer = current(ctx && ctx.icon);
    if (!offer || sheet) return !!sheet;
    if (doc.querySelector("#sheet.on")) root.App.closeSheet();
    returnFocus = doc.activeElement;
    view = { offer: offer, idx: ctx && ctx.lessonIdx, busy: false };
    sheet = doc.createElement("section");
    sheet.id = "hsk-pro-offer";
    sheet.dataset.offer = offer.offer;
    draw();
    doc.body.appendChild(sheet);
    doc.documentElement.classList.add("po-open");
    if (!root.NavBack.LAYERS.some(function (layer) { return layer.id === "hsk-pro-offer"; }))
      root.NavBack.LAYERS.unshift({ id: "hsk-pro-offer", target: function () { return sheet; }, close: later });
    root.NavBack.sync();
    sheet.querySelector(".po-sheet").focus({ preventScroll: true });
    report("shown");
    // The plans one tap further are ready before the tap, in the background.
    if (offer.offer === "price") root.CHECKOUT_LAYER_HOST.sheet().then(function (pro) { pro.prefetch({ source: SOURCES[offer.door], maxAge: 600000 }); }).catch(function () {});
    return true;
  }
  function hide() {
    if (!sheet) return;
    sheet.remove(); sheet = null;
    doc.documentElement.classList.remove("po-open");
    if (returnFocus && returnFocus.isConnected) returnFocus.focus({ preventScroll: true });
    root.NavBack.sync();
  }
  function report(action) {
    root._apiPost("/api/v3/preferences", { pro_offer: { door: view.offer.door, offer: view.offer.offer, action: action } }, { keepalive: true }).catch(function () {});
  }

  /* ---------- the three ways on ---------- */
  function later() {
    if (!sheet || view.busy) return;
    // The 20% offer belongs to a limit only.
    var price = view.offer.offer === "price" && view.offer.door === "lesson_limit", source = SOURCES[view.offer.door];
    report("later");
    hide();
    // The discount belongs to leaving a limit. It comes only if the learner is still on the course.
    if (price) root.CHECKOUT_LAYER_HOST.sheet().then(function (pro) {
      return pro.discount({ source: source, lang: root.LANG, onClose: paidOrStay(view.idx), still: function () {
        return root.SCREEN === "course" && !root.NavBack.top() && !root.NavBack.blocked();
      } });
    }).catch(function () {});
  }
  function buy() {
    if (!sheet) return;
    var idx = view.idx, source = SOURCES[view.offer.door];
    report("accept");
    hide();
    root.openLimitPro(source, null, function () { back(idx); });
  }
  function paidOrStay(idx) { return function (result) { if (result && result.paid) back(idx); }; }
  function start() {
    if (view.busy) return;
    var idx = view.idx, map = root.MAP, door = view.offer.door, go = sheet.querySelector(".po-go");
    view.busy = true;
    go.setAttribute("aria-busy", "true");
    report("accept");
    root._apiPost("/api/v3/trial/start", {}, { headers: { "X-HSK-Offer-Door": door } }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (response.ok && data.ok === true) return data;
        throw Object.assign(new Error("trial_start"), { refused: response.status === 409 });
      });
    }).then(function (data) {
      root.TRIAL_STATE = null; root.TRIAL_LOADED = false;
      root.trackCourseEvent("trial_started", { source: door });
      hide();
      if (root.MAP !== map) return;
      if (map.user) Object.assign(map.user, { state: "TRIAL_ACTIVE", plan: "trial", access_ends_at: data.ends_at });
      opened(data.ends_at);
      back(idx);
    }).catch(function (error) {
      if (!sheet) return;
      view.busy = false;
      if (error.refused) view.offer = Object.assign({}, view.offer, { offer: "price" }); // the server said no Trial here
      draw(true);
    });
  }
  /* The lesson the learner stopped at; the crown has none and stays on the course. /lesson/start still decides on the server. */
  function back(idx) {
    var stopped = lesson(idx), limit = root.MAP && root.MAP.lesson_limit;
    if (limit) { limit.allowed = true; delete limit.offer; }
    if (!stopped) { root.refreshPwaCheckoutMap().catch(function () {}); return; }
    stopped.locked_premium = false;
    stopped.completion_allowed = true;
    root.startLesson(idx);
  }
  function opened(endsAt) {
    var date = local(endsAt), box = doc.createElement("div");
    box.id = "hsk-pro-opened";
    box.setAttribute("role", "status");
    box.innerHTML = '<em class="po-tick" aria-hidden="true">' + TICK + "</em><div><b>" + msg("opened") + "</b><p>"
      + msg("until", { day: date.getDate(), month: msg("months").split("|")[date.getMonth()] }) + "</p></div>";
    doc.body.appendChild(box);
    setTimeout(function () { box.remove(); }, 3600);
  }
  doc.addEventListener("keydown", function (event) {
    if (sheet && event.key === "Escape") { event.stopImmediatePropagation(); event.preventDefault(); later(); }
  }, true);

  root.HskProOffer = { open: open, backTarget: function () { return sheet; } };
})(typeof window === "undefined" ? null : window);
