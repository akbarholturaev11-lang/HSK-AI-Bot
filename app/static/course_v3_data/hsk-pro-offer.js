/* The Pro offer at a limit: one module for the Telegram Mini App and the learner PWA.
 *
 * course-v3.html loads it only when a refusal carries the server's `offer`
 * (app/services/pro_offer.py). The server decides what is offered and to whom;
 * this module only shows it, starts the free Pro or plays the video that gives one
 * lesson back, and returns the learner to the lesson. Nothing here waits for a
 * request before it opens or closes.
 */
(function (root) {
  "use strict";
  if (!root || root.HskProOffer) return;
  var doc = root.document, SOURCES = { lesson_limit: "v3_locked_lesson", lesson_icon: "v3_lesson_icon", story_part: "v3_story_limit" };
  var sheet = null, view = null, returnFocus = null;

  function msg(key, values) {
    var text = root.courseMessage("proOffer." + key, "");
    Object.keys(values || {}).forEach(function (name) { text = text.split("{" + name + "}").join(values[name]); });
    return root.esc(text);
  }
  /* The lessons' limit is in the map; another place hands over the refusal it got (`ctx.limit`). */
  function current(ctx) {
    var limit = ctx.limit || root.MAP && root.MAP.lesson_limit, offer = limit && limit.offer, icon = ctx.icon;
    var css = doc.querySelector('link[href*="/hsk-pro-offer.css"]');
    if (!css || !css.sheet) return null; // never a sheet without its look
    if (!offer || !SOURCES[offer.door] || offer.door === "lesson_icon" && !icon || offer.offer !== "trial" && offer.offer !== "price") return null;
    if (offer.left > 0) return offer; // the learner tapped the crown while lessons are left
    return Date.parse(offer.opens_at) > root.serverNow() ? offer : null; // already open again: the map is old
  }
  function part() { return view.offer.door === "story_part"; } // Lenta: the day's parts instead of the day's lessons
  function lesson(idx) { return typeof idx === "number" ? root.allLessons()[idx] : null; }

  /* ---------- drawings ---------- */
  var TICK = '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l5 5L19.5 7"/></svg>';
  var CROWN = '<svg viewBox="0 0 64 52"><defs><linearGradient id="po-crown" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#F6C945"/><stop offset=".55" stop-color="#E9A916"/><stop offset="1" stop-color="#E04A40"/></linearGradient></defs><path d="M6 12l13 11L32 4l13 19 13-11-5 30H11z" fill="url(#po-crown)" stroke="#B9820A" stroke-width="2" stroke-linejoin="round"/><rect x="11" y="44" width="42" height="7" rx="3.5" fill="#E04A40"/></svg>';
  var CARDS = '<svg viewBox="0 0 60 48"><rect x="6" y="9" width="34" height="34" rx="7" fill="#BFE5CF" transform="rotate(-9 23 26)"/><rect x="20" y="6" width="34" height="36" rx="7" fill="#2FA06A"/><text x="37" y="32" font-size="22" font-weight="800" text-anchor="middle" fill="#fff">字</text></svg>';
  var CLOCK = '<svg viewBox="0 0 48 48"><circle cx="24" cy="24" r="20" fill="#D9E7F1" stroke="#2F6F9E" stroke-width="4"/><path d="M24 13v11l8 5" fill="none" stroke="#2F6F9E" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  var PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.2v13.6L19 12z" fill="currentColor"/></svg>';
  var RING = '<svg viewBox="0 0 44 44" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" aria-hidden="true"><circle cx="22" cy="22" r="17" opacity=".35"/><circle class="po-part" cx="22" cy="22" r="17" pathLength="1"/><path d="M16.5 16.5l11 11M27.5 16.5l-11 11"/></svg>';
  var SOUND = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9.5v5h3.4L12 18.4V5.6L7.4 9.5z" fill="currentColor"/><path class="po-on" d="M15.4 9.2a4 4 0 010 5.6M17.9 6.7a7.5 7.5 0 010 10.6"/><path class="po-off" d="M16 9.6l4.8 4.8M20.8 9.6L16 14.4"/></svg>';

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
    sheet.className = "";
    var trial = view.offer.offer === "trial", left = view.offer.left > 0 ? view.offer.left : 0;
    var when = left ? { text: String(left) } : opens(view.offer.opens_at);
    sheet.innerHTML = '<div class="po-dim"></div><div class="po-sheet" role="dialog" aria-modal="true" aria-labelledby="po-title" tabindex="-1">'
      + '<h2 id="po-title">' + (part() ? root.esc(root.courseMessage("stories.limit", "")) : msg(left ? "left" : "title", { count: left })) + '</h2><div class="po-cards' + (view.offer.practice ? "" : " po-two") + '">'
      + card("div", "po-pro", CROWN, msg(part() ? "story" : "lesson"), msg(trial ? "free" : "get")).replace("<i", '<em class="po-tick" aria-hidden="true">' + TICK + "</em><i")
      + (view.offer.practice ? card('button type="button"', "po-practice", CARDS, msg("practice"), msg("free")) : "")
      + card("div", "po-wait", CLOCK, part() ? root.esc(root.courseMessage("stories.part", "")) : msg("lessons"), when.text) + "</div>"
      + (error ? '<p class="po-fine po-err" role="alert">' + (error === "video" ? msg("watchFail") : root.esc(root.courseMessage(error==="plans"?"courseLoadError.body":"trialFail", ""))) + "</p>"
        : trial ? '<p class="po-fine">' + msg("fine") + "</p>" : "")
      + '<button type="button" class="po-go">' + msg(trial ? "start" : "buy") + "</button>"
      + (view.offer.video ? '<button type="button" class="po-watch">' + PLAY + msg("watch") + "</button>" : "")
      + '<button type="button" class="po-later">' + msg(when.tomorrow ? "laterTomorrow" : "later") + "</button></div>";
    sheet.querySelector(".po-go").onclick = trial ? start : buy;
    sheet.querySelector(".po-later").onclick = sheet.querySelector(".po-dim").onclick = later;
    if (view.offer.video) sheet.querySelector(".po-watch").onclick = watch;
    if (view.offer.practice) sheet.querySelector(".po-practice").onclick = function () { hide(); root.App.show("mashq"); };
  }
  function open(ctx) {
    var offer = current(ctx || {});
    if (!offer || sheet) return !!sheet;
    if (doc.querySelector("#sheet.on")) root.App.closeSheet();
    returnFocus = doc.activeElement;
    view = { offer: offer, idx: ctx && ctx.lessonIdx, done: ctx && ctx.done, busy: false };
    sheet = doc.createElement("section");
    sheet.id = "hsk-pro-offer";
    sheet.dataset.offer = offer.offer;
    draw();
    doc.body.appendChild(sheet);
    doc.documentElement.classList.add("po-open");
    if (!root.NavBack.LAYERS.some(function (layer) { return layer.id === "hsk-pro-offer"; }))
      root.NavBack.LAYERS.unshift({ id: "hsk-pro-offer", target: function () { return sheet; }, close: leave });
    root.NavBack.sync();
    sheet.querySelector(".po-sheet").focus({ preventScroll: true });
    report("shown");
    // The plans one tap further are ready before the tap, in the background.
    if (offer.offer === "price") root.CHECKOUT_LAYER_HOST.sheet().then(function (pro) { pro.prefetch({ source: SOURCES[offer.door], maxAge: 600000 }); }).catch(function () {});
    return true;
  }
  function hide(restoreFocus) {
    if (!sheet) return;
    if(view.cancelBuy)view.cancelBuy();
    stop();
    sheet.remove(); sheet = null;
    doc.documentElement.classList.remove("po-open");
    if (restoreFocus!==false && returnFocus && returnFocus.isConnected) returnFocus.focus({ preventScroll: true });
    root.NavBack.sync();
  }
  function report(action) {
    root._apiPost("/api/v3/preferences", { pro_offer: { door: view.offer.door, offer: view.offer.offer, action: action } }, { keepalive: true }).catch(function () {});
  }

  /* ---------- the three ways on ---------- */
  function later() {
    if (!sheet) return;
    if (view.cancelBuy) { view.cancelBuy(); hide(); return; }
    if (view.busy) return;
    // The 20% offer belongs to a limit only.
    var price = view.offer.offer === "price" && view.offer.door !== "lesson_icon", source = SOURCES[view.offer.door], place = part() ? "stories" : "course";
    report("later");
    hide();
    // The discount belongs to leaving a limit. It comes only if the learner is still there.
    if (price) root.CHECKOUT_LAYER_HOST.sheet().then(function (pro) {
      return pro.discount({ source: source, lang: root.LANG, onClose: paidOrStay(view.idx), still: function () {
        return root.SCREEN === place && !root.NavBack.top() && !root.NavBack.blocked();
      } });
    }).catch(function () {});
  }
  function buy() {
    if (!sheet||view.busy) return;
    var idx = view.idx, source = SOURCES[view.offer.door];
    report("accept");
    // Keep this sheet on screen until the plans module is available; never
    // uncover the course or the fallback subscription page while it loads.
    var currentSheet=sheet, previous=returnFocus, active=true, timeout;
    function show() {
      if(!active||sheet!==currentSheet)return;
      active=false;clearTimeout(timeout);view.busy=false;view.cancelBuy=null;
      if(root.openLimitPro(source,function(){if(previous&&previous.isConnected)previous.focus({preventScroll:true})},
        function(){back(idx)},true))hide(false);
      else draw("plans");
    }
    if(root.HSKPwaInlinePro){show();return;}
    view.busy=true;
    var button=sheet.querySelector(".po-go");
    button.setAttribute("aria-busy","true");
    button.disabled=true;
    button.textContent=root.courseMessage("subscriptionPage.pricesLoading",button.textContent);
    view.cancelBuy=function(){active=false;clearTimeout(timeout);view.cancelBuy=null;view.busy=false;};
    function failed(){
      if(!active||sheet!==currentSheet)return;
      view.cancelBuy();draw("plans");
    }
    timeout=setTimeout(failed,10000);
    root.CHECKOUT_LAYER_HOST.sheet().then(show,failed);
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
  /* ---------- one lesson back for a watched video ---------- */
  function restore(body) {
    return root._apiPost("/api/v3/limits/restore", body, { headers: root.placeHeaders() }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (response.ok && data.ok === true) return data;
        throw Object.assign(new Error("limit_restore"), { code: data.error, status: response.status });
      });
    });
  }
  /* On the picture: a ring that fills with the video and then becomes the cross, the sound, the product. */
  function watch() {
    if (!sheet || view.busy || view.play) return;
    var ad = view.offer.video, play = view.play = { need: ad.duration_seconds, played: 0, last: 0, moved: Date.now() };
    sheet.className = "po-watching";
    sheet.innerHTML = '<div class="po-video" role="dialog" aria-modal="true" aria-label="' + msg("watchAd") + '" tabindex="-1">'
      + '<video playsinline webkit-playsinline preload="auto"></video><button type="button" class="po-play" aria-label="' + msg("watchPlay") + '">' + PLAY + "</button>"
      + '<button type="button" class="po-ring" disabled>' + RING + '</button><button type="button" class="po-sound">' + SOUND + "</button>"
      + (ad.link_url ? '<button type="button" class="po-link">' + (ad.button_text ? root.esc(ad.button_text) : msg("watchLink")) + "</button>" : "") + "</div>";
    var video = play.video = sheet.querySelector("video"), link = sheet.querySelector(".po-link"), sound = sheet.querySelector(".po-sound");
    play.ring = sheet.querySelector(".po-ring");
    play.ring.onclick = leave;
    video.onclick = sheet.querySelector(".po-play").onclick = function () { if (video.paused) roll(); else video.pause(); };
    video.onpause = video.onplaying = function () { if (sheet) sheet.classList.toggle("po-paused", video.paused && !video.ended && !play.done); };
    // Seen to its end once, it is watched: a file shorter than its stated time goes round again, but nothing hangs on that round.
    video.onended = function () { play.whole = true; if (play.need - play.played > 1) roll(); };
    video.onerror = function () { if (view.play === play && !play.done && !play.whole) broken(); };
    sound.onclick = function () { video.muted = !video.muted; hear(); };
    if (link) link.onclick = function () { video.pause(); visit(ad.link_url); };
    function hear() {
      sound.classList.toggle("po-mute", video.muted);
      sound.setAttribute("aria-label", root.courseMessage(video.muted ? "beginnerIntro.voiceOff" : "beginnerIntro.voiceOn", ""));
    }
    function roll() { var going = video.play(); if (going) going.catch(function () { if (sheet && !play.whole) sheet.classList.add("po-paused"); }); }
    video.src = ad.media_url;
    hear();
    roll(); // inside the tap, so the phone lets it play with sound
    play.timer = setInterval(function () { tick(play); }, 200);
    tick(play);
    begin(play, ad.id);
    sheet.querySelector(".po-video").focus({ preventScroll: true });
  }
  function begin(play, id) {
    restore({ video: id }).then(function (data) { play.view = data.view_id; }).catch(function (error) {
      if (view.play !== play) return;
      if (error.code) broken(); // the server refused: another device took today's lesson
      else setTimeout(function () { if (view.play === play) begin(play, id); }, 2500); // no network yet
    });
  }
  /* Only the seconds in which the video really plays on the screen are counted, and after its end the few that are left. */
  function tick(play) {
    var now = Date.now(), video = play.video;
    var runs = play.whole ? !video.paused || video.ended || video.error : !video.paused && video.readyState > 2;
    if (play.played < play.need && play.last && runs && !doc.hidden) {
      play.played += Math.min(500, now - play.last) / 1000;
      play.moved = now;
    }
    play.last = now;
    play.ring.style.setProperty("--po-part", Math.min(1, play.played / play.need));
    // A video that stands still for a while must not hold the learner: the cross comes without the lesson.
    cross(play, now - play.moved > 5000);
    if (play.played >= play.need && play.view && !play.asked) finish(play);
  }
  function cross(play, open) {
    var left = Math.max(0, Math.ceil(play.need - play.played));
    var label = open ? root.courseMessage("proOffer.watchClose", "") : root.courseMessage("proOffer.watchLeft", "").replace("{n}", left);
    if (play.ring.disabled === open) play.ring.disabled = !open;
    if (play.ring.getAttribute("aria-label") !== label) play.ring.setAttribute("aria-label", label);
  }
  function finish(play) {
    play.asked = true;
    restore({ view_id: play.view }).then(function () {
      if (view.play !== play) return;
      play.done = true;
      clearInterval(play.timer);
      cross(play, true);
    }).catch(function (error) {
      if (view.play !== play) return;
      if (error.code && error.code !== "restore_too_early") return broken();
      // Too early by a slow start, or no network: ask again, the lesson is not lost.
      setTimeout(function () { if (view.play === play) finish(play); }, 2500);
    });
  }
  function stop() {
    var play = view && view.play;
    if (!play) return;
    view.play = null;
    clearInterval(play.timer);
    play.video.onerror = play.video.onpause = play.video.onended = null;
    play.video.pause(); play.video.removeAttribute("src"); play.video.load();
  }
  function broken() {
    stop();
    view.offer = Object.assign({}, view.offer);
    delete view.offer.video;
    if (root.MAP && root.MAP.lesson_limit && root.MAP.lesson_limit.offer) delete root.MAP.lesson_limit.offer.video;
    draw("video");
  }
  /* The cross, the phone's Back and Escape: from a watched video to the lesson, from a left one to the offer. */
  function leave() {
    if (!sheet || !view.play) return later();
    if (view.play.done) {
      var idx = view.idx;
      hide();
      said(msg("watchDone"));
      back(idx);
      return;
    }
    stop();
    draw();
    sheet.querySelector(".po-watch").focus({ preventScroll: true });
  }
  function visit(url) {
    var app = root.Telegram && root.Telegram.WebApp;
    if (app && app.initData) {
      if (/^https:\/\/t\.me\//.test(url) && app.openTelegramLink) return app.openTelegramLink(url);
      if (app.openLink) return app.openLink(url);
    }
    root.open(url, "_blank", "noopener");
  }

  /* The lesson the learner stopped at; the crown has none and stays on the course. /lesson/start still decides on the server. */
  function back(idx) {
    var stopped = lesson(idx), limit = root.MAP && root.MAP.lesson_limit;
    if (limit) { limit.allowed = true; delete limit.offer; }
    if (view.done) { root.refreshPwaCheckoutMap().catch(function () {}); view.done(); return; }
    if (!stopped) { root.refreshPwaCheckoutMap().catch(function () {}); return; }
    stopped.locked_premium = false;
    stopped.completion_allowed = true;
    root.startLesson(idx);
  }
  function opened(endsAt) {
    var date = local(endsAt);
    said(msg("opened"), msg("until", { day: date.getDate(), month: msg("months").split("|")[date.getMonth()] }));
  }
  function said(title, line) {
    var box = doc.createElement("div");
    box.id = "hsk-pro-opened";
    box.setAttribute("role", "status");
    box.innerHTML = '<em class="po-tick" aria-hidden="true">' + TICK + "</em><div><b>" + title + "</b>" + (line ? "<p>" + line + "</p>" : "") + "</div>";
    doc.body.appendChild(box);
    setTimeout(function () { box.remove(); }, 3600);
  }
  doc.addEventListener("keydown", function (event) {
    if (sheet && event.key === "Escape") { event.stopImmediatePropagation(); event.preventDefault(); leave(); }
  }, true);

  root.HskProOffer = { open: open, backTarget: function () { return sheet; } };
})(typeof window === "undefined" ? null : window);
