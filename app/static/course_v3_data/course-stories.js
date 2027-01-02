/* Lenta: serial cartoons with their text, for the Telegram Mini App and the learner PWA.
 *
 * course-v3.html loads it on the first visit of the tab, when the course map has a
 * series. The server decides what is open and what an answer changes; this file plays
 * a part, explains its words from data that came with it and says at once what is right.
 * The approved mock: docs/learning-retention/story-series/prototype.
 */
(function (root) {
  "use strict";
  if (!root || root.HskStories) return;
  var doc = root.document, KEEP = "hsk_v3_lenta";
  /* A part is counted by the day's limit only after this many seconds: passing by costs nothing. */
  var COUNTED_AFTER = 5, ASK_EVERY_MS = 1500, ASK_TRIES = 60;
  /* The video: without a byte for so long, it has failed; standing for so long, or twice, its light copy goes on. What can come
     next is loaded when this many seconds are ready ahead; at this many bytes a millisecond the full copies come back. */
  var NO_DATA_MS = 10000, STANDS_MS = 2500, ENOUGH_AHEAD = 12, FAST = 150;
  /* A video in small pieces (`flow`) plays from the first of them. When NEAR seconds of the part on the screen are ready ahead,
     the first seven seconds of what can come next are loaded; then it goes on until FAR_AHEAD. Seconds and bytes; MOST is the
     most a second takes. A phone that takes no pieces gets files. */
  var Source = root.ManagedMediaSource || root.MediaSource, KIND = 'video/mp4; codecs="avc1.4D401F,mp4a.40.2"';
  var BEGINNING = 480000, LIGHT_BEGINNING = 170000, STEP = 500000, NEAR = 6, FAR_AHEAD = 40, MOST = 95000, KEPT = 4, FRESH_MS = 300000;
  /* An answer that did not arrive is sent again after this time. A page turns after this share of the screen, or when it is
     thrown; slower when it turns by itself. */
  var RESEND_MS = 8000, TURNS_AT = 0.16, TURN_MS = 240, ITSELF_MS = 420;
  /* With this share of its seconds played a video is watched. What became of the others is told together, after this time. */
  var WATCHED = 0.9, TELL_MS = 1500;
  var ICON = {
    back: '<path d="M15 5l-7 7 7 7" stroke-width="2.6"/>',
    play: '<path d="M6 4v16l13-8z" fill="currentColor"/>',
    stop: '<path d="M7 5v14M17 5v14" stroke-width="5"/>',
    replay: '<path d="M5 13a7 7 0 1 0 7-7H7M10.5 2.5L7 6l3.5 3.5" stroke-width="2.4"/>',
    spark: '<path d="M11 4c.6 5 2 6.4 7 7c-5 .6-6.4 2-7 7c-.6-5-2-6.4-7-7c5-.6 6.4-2 7-7zM19 3v4M17 5h4"/>',
    sound: '<path d="M15 8a5 5 0 0 1 0 8M17.7 5a9 9 0 0 1 0 14M6 15H4a1 1 0 0 1-1-1v-4a1 1 0 0 1 1-1h2l3.5-4.5A.8.8 0 0 1 11 5v14a.8.8 0 0 1-1.5.5z"/>',
    x: '<path d="M18 6L6 18M6 6l12 12"/>',
    send: '<path d="M3 20.5V14.2L14 12 3 9.8V3.5L22.5 12z" fill="currentColor" stroke="none"/>',
    star: '<path d="M12 17.8l-6.2 3.2 1.2-6.9-5-4.9 6.9-1L12 2l3.1 6.2 6.9 1-5 4.9 1.2 6.9z"/>'
  };
  var HILLS = '<svg class="le-hills" viewBox="0 0 390 340" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><circle cx="286" cy="150" r="42" fill="#d8593f"/><path d="M0 220Q40 120 78 190Q112 96 150 200Q190 150 226 214Q270 128 312 206Q350 150 390 210V340H0Z" fill="#3a2a3c"/><path d="M0 262Q70 196 140 250Q220 206 290 256Q340 226 390 250V340H0Z" fill="#241a28"/><g fill="#1a121c"><path d="M300 262h44v78h-44zM290 262l32-22 32 22zM296 236l26-18 26 18zM304 236h36v10h-36zM302 212l20-15 20 15zM308 212h28v8h-28zM320 186h4v14h-4z"/><path d="M0 300Q90 262 190 292T390 286V340H0Z"/></g><g fill="#ffb45e"><circle cx="312" cy="280" r="2.6"/><circle cx="332" cy="280" r="2.6"/><circle cx="322" cy="252" r="2.2"/></g></svg>';
  /* The text before it comes: lines of the same shape. */
  var BONES = [[52, 30, 34, 60], [34, 62, 38], [60, 34, 52]].map(function (line) {
    return '<div class="le-bone">' + line.map(function (wide) { return '<i style="--wide:' + wide + '"></i>'; }).join("") + "<b></b></div>";
  }).join("");

  var el = null;              // the elements of the screen, once it is drawn
  var drawnFor = "";          // the account and the language it is drawn for
  var cards = {}, order = []; // the series, in the order of the first feed
  var layers = {}, marks = {}, saved = {};
  var left = null;            // new parts left today; null: without a limit
  var gate = null;            // the server's refusal of the next new part, which came with the last free one
  var cur = null;             // the part on the screen
  var chosen = "";            // its series, also while the part is still on its way
  var turn = 0;               // grows with every change of the part; an older answer is dropped
  var places = {};            // where a part was left
  var ended = {};             // what was watched to its end here, also before the server has heard of it
  var gone = {};              // what was started here and swiped away before its end: it does not come by itself any more
  var seen = {}, round = "";  // what this round has shown; «rest»: also what was swiped away, «again»: the watched parts
  var trail = [], spot = -1;  // the parts in the order they were shown, and the one on the screen
  var sheet = "", resume = false, returnTo = null, word = "", talk = 0;
  var frame = 0, overTimer = 0, slowTimer = 0, lightTimer = 0, waitTimer = 0, touchedAt = 0, here = false;
  var unsent = [], sending = null, resend = 0; // answers on their way to the server
  var news = {}, telling = 0;                  // what became of the videos that are not over, on its way too
  var pull = null, turning = false;            // the finger that turns the page
  var boxes = {}, line = null; // the videos on this device, whole or their beginnings, and the one that is loading now
  var held = "", early = null, fled = false; // the address of the file that plays from the device; the feed asked for before the tab
  var look = read();

  /* ---------- small helpers ---------- */
  function say(key, values) {
    var text = root.courseMessage(key, "");
    Object.keys(values || {}).forEach(function (name) { text = text.split("{" + name + "}").join(values[name]); });
    return text;
  }
  function esc(value) { return root.esc(value == null ? "" : value); }
  function svg(name) { return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICON[name] + "</svg>"; }
  function common(key) { return root.commonMessage(key, ""); }
  function calm() { try { return root.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { return false; } }
  function online() { return root.navigator.onLine !== false; }
  function saving() { var link = root.navigator.connection; return !!(link && link.saveData); }
  /* The phone says so, or the last part stood still here. An iPhone never says. */
  function thin() { var link = root.navigator.connection; return !!look.light || saving() || !!link && /2g|3g/.test(link.effectiveType || ""); }
  function read() {
    var plain = { pinyin: 1, gloss: 1, tr: 1, slow: 0, light: 0, host: "" };
    try { return Object.assign(plain, JSON.parse(root.localStorage.getItem(KEEP) || "{}")); } catch (e) { return plain; }
  }
  function speed() { return [1, 0.75, 0.5][look.slow] || 1; }
  function keep() { try { root.localStorage.setItem(KEEP, JSON.stringify(look)); } catch (e) {} }
  function id() {
    if (root.crypto && root.crypto.randomUUID) return root.crypto.randomUUID();
    return "10000000-1000-4000-8000-100000000000".replace(/[018]/g, function (c) {
      return (c ^ Math.random() * 16 >> c / 4).toString(16);
    });
  }
  function report(failure, error, site) {
    if (root.HskDiag) root.HskDiag.report("story_series", failure, site || "stories", error && error.status >= 400 ? error.status : error);
  }
  function post(command, body, leaving) {
    var controller = typeof AbortController === "function" ? new AbortController() : null;
    var request = root._apiPost("/api/v3/stories/" + command, Object.assign({ language: root.LANG }, body),
      Object.assign({ headers: root.placeHeaders(), keepalive: !!leaving }, controller ? { signal: controller.signal } : {}))
      .then(function (response) {
        return response.json().then(function (answer) {
          if (response.ok && answer && answer.ok) return answer;
          var error = new Error("stories");
          error.status = response.status;
          error.answer = answer || {};
          error.code = String(error.answer.error || "");
          throw error;
        }, function (error) { error.status = response.status; throw error; });
      });
    return root.boundedSectionRequest(request, controller);
  }
  function refused(error) { return error.status === 403 && error.answer && "limit" in error.answer; }

  /* ---------- the screen ---------- */
  function button(cls, name, label, extra) {
    return '<button type="button" class="' + cls + '" aria-label="' + esc(label) + '"' + (extra || "") + ">" + svg(name) + "</button>";
  }
  function ask(label) {
    return '<div class="le-log" role="log" aria-live="polite"></div><div class="le-chips"></div><form><input type="text" maxlength="500" autocomplete="off" enterkeyhint="send" placeholder="'
      + esc(say("stories.ask")) + '" aria-label="' + esc(label) + '"><button aria-label="' + esc(say("pwaShake.send")) + '">' + svg("send") + "</button></form>";
  }
  function toggle(key, label) {
    return '<button type="button" class="le-sw" role="switch" data-look="' + key + '" aria-checked="' + !!look[key] + '">' + esc(label) + "<i></i></button>";
  }
  function ask_bar() {
    return '<div class="le-ask"><button type="button"><i class="le-orb" aria-hidden="true"></i><span>' + esc(say("stories.ask")) + "</span>" + svg("spark") + "</button></div>";
  }
  function build(box) {
    box.innerHTML = '<div class="le" lang="' + (root.LANG === "tj" ? "tg" : root.LANG) + '"><h1 class="le-name">' + esc(say("nav.stories")) + '</h1><div class="le-main">'
      + '<div class="le-pic"><video playsinline webkit-playsinline preload="auto" tabindex="-1"></video><i class="le-spin" aria-hidden="true"></i>'
      + '<div class="le-over">' + button("le-back", "back", common("action.back")) + '<button type="button" class="le-gear" aria-label="' + esc(say("voicePage.settings")) + '"><i class="ti ti-settings" aria-hidden="true"></i></button>'
      + button("le-skip", "replay", say("stories.rewind"))
      + '<button type="button" class="le-pp" aria-label="' + esc(say("stories.play")) + '"><span class="le-a">' + svg("play") + '</span><span class="le-b">' + svg("stop") + '</span><span class="le-c">' + svg("replay") + "</span></button>"
      + button("le-skip le-fwd", "replay", say("stories.forward")) + "</div>"
      + '<div class="le-bar" aria-hidden="true"><i></i></div><div class="le-last"></div></div>'
      + '<div class="le-low">' + HILLS + '<div class="le-text"></div><div class="le-end" role="group" tabindex="-1" hidden></div></div>'
      + ask_bar() + '</div><div class="le-come" aria-hidden="true" inert hidden></div>'
      + '<div class="le-dim"></div>'
      + '<section class="le-sheet le-word" role="dialog" aria-modal="true" aria-labelledby="le-zh" tabindex="-1"><div class="le-h"><b class="le-zh" id="le-zh" lang="zh"></b><span class="le-g"><b class="le-py"></b><span class="le-st"></span></span>'
      + button("le-ib le-keep", "star", say("stories.save"), ' aria-pressed="false"') + '</div><div class="le-m"><p></p>' + button("le-ib le-say", "sound", say("listen")) + "</div>" + ask(say("stories.ask")) + "</section>"
      + '<section class="le-sheet le-ai" role="dialog" aria-modal="true" aria-labelledby="le-line" tabindex="-1"><div class="le-h"><i class="le-orb" aria-hidden="true"></i><span class="le-g"><b id="le-line" lang="zh"></b><small></small></span>'
      + button("le-ib le-x", "x", common("action.close")) + "</div>" + ask(say("stories.ask")) + "</section>"
      + '<section class="le-sheet le-set" role="dialog" aria-modal="true" aria-labelledby="le-title" tabindex="-1"><div class="le-h"><h2 id="le-title"></h2>' + button("le-ib le-x", "x", common("action.close")) + "</div>"
      + toggle("pinyin", say("stories.pinyin")) + toggle("gloss", say("stories.gloss")) + toggle("tr", say("stories.translation"))
      + '<div class="le-sw"><span id="le-speed">' + esc(say("stories.speed")) + '</span><span class="le-pick" role="group" aria-labelledby="le-speed"><button type="button" data-slow="2">0.5×</button><button type="button" data-slow="1">0.75×</button><button type="button" data-slow="0">1×</button></span></div>'
      + '<div class="le-sw"><span id="le-parts">' + esc(say("stories.part")) + '</span><span class="le-pick"><button type="button" class="le-all" aria-pressed="true"></button>'
      + '<button type="button" class="le-all le-more" aria-expanded="false" aria-label="' + esc(say("stories.part")) + '">…</button></span></div>'
      + '<div class="le-pick le-parts" role="group" aria-labelledby="le-parts" hidden></div><p class="le-credit"></p></section></div>';
    var q = function (selector) { return box.querySelector(selector); };
    el = { le: q(".le"), main: q(".le-main"), pic: q(".le-pic"), video: q("video"), come: q(".le-come"), over: q(".le-over"), bar: q(".le-bar i"), last: q(".le-last"),
      text: q(".le-text"), end: q(".le-end"), dim: q(".le-dim"), word: q(".le-word"), ai: q(".le-ai"), set: q(".le-set") };
    wire(q);
    show_look();
    // In the next frame: what it changes may change this size once more.
    if (typeof ResizeObserver === "function") new ResizeObserver(function () { root.requestAnimationFrame(keyboard); }).observe(el.le);
  }
  function show_look() {
    el.le.classList.toggle("le-nopin", !look.pinyin);
    el.le.classList.toggle("le-nogloss", !look.gloss);
    el.le.classList.toggle("le-notr", !look.tr);
    el.set.querySelectorAll("[data-look]").forEach(function (one) { one.setAttribute("aria-checked", String(!!look[one.dataset.look])); });
    el.set.querySelectorAll("[data-slow]").forEach(function (one) { one.setAttribute("aria-pressed", String(+one.dataset.slow === look.slow)); });
    el.video.defaultPlaybackRate = el.video.playbackRate = speed();
  }

  /* ---------- the feed ---------- */
  function key(series, part) { return series + ":" + part; }
  /* What is asked for ahead crosses the count of the part on the screen, so it does not say how many are left. */
  function learn(answer, ahead) {
    answer.series.forEach(function (card) {
      if (order.indexOf(card.series) < 0) order.push(card.series);
      cards[card.series] = Object.assign(cards[card.series] || {}, card); // the part on the screen holds the same card
      reckon(cards[card.series]);
    });
    answer.parts.forEach(function (layer) { layers[key(layer.series, layer.part)] = layer; });
    answer.saved.forEach(function (one) { saved[one] = true; });
    answer.new.forEach(function (one) { marks[one] = "new"; });
    answer.due.forEach(function (one) { marks[one] = "due"; });
    if (!ahead) { left = answer.limit.remaining; shut(answer.limit.allowed === false && answer.limit); }
    var host = answer.series.length ? new URL(answer.series[0].poster, root.location.href).origin : look.host;
    if (host !== look.host) { look.host = host; keep(); }
  }
  /* No new part is left today: the refusal waits here, and its window is made ready while the video still plays (`supply`). */
  function shut(limit) { gate = limit ? { limit: limit, at: Date.now(), access: access(), ready: false } : null; }
  function shut_now() {
    return gate && gate.access === access() && Date.now() - gate.at < FRESH_MS && root.serverNow() < Date.parse(gate.limit.reset_at) ? gate.limit : null;
  }
  /* Pro or a trial can also begin in another place of the app. */
  function access() { var user = root.MAP && root.MAP.user; return user ? user.state + ":" + user.plan : ""; }
  function ready_window() {
    if (!gate || gate.ready) return;
    gate.ready = true;
    root.storyLimitReady(gate.limit);
  }
  /* What is watched, which part comes next and whether it was left, with what the server has not heard yet. */
  function reckon(card) {
    var before = card.next;
    card.done = card.parts.filter(function (n) { return card.done.indexOf(n) >= 0 || ended[key(card.series, n)]; });
    card.next = card.parts.filter(function (n) { return card.done.indexOf(n) < 0; })[0] || null;
    card.left = !!card.next && (!!card.left && card.next === before || !!gone[key(card.series, card.next)]);
  }
  /* The way to the media host is made while the feed is asked for: on a slow line that is a second. */
  function meet() {
    if (!look.host) return;
    var link = doc.createElement("link");
    link.rel = "preconnect"; link.href = look.host;
    doc.head.appendChild(link);
  }
  /* Before the tab is opened, for a learner who knows Lenta or is asked to try it: the feed and the beginning of its first video. */
  function warm() {
    if (el || early || !online()) return;
    meet();
    var mine = early = { who: whose(), at: Date.now(), answer: post("feed", {}) };
    mine.answer.then(function (answer) {
      var layer = answer.parts[0];
      if (answer.limit.allowed === false) root.storyLimitReady(answer.limit);
      if (!layer || !layer.video || answer.series[0].left || saving()) return;
      new root.Image().src = layer.poster;
      if (flows(layer)) carry(box_of(layer, thin()), beginning());
    }).catch(function () { if (early === mine) early = null; });
  }
  function whose() { return root.localUserScope() + ":" + root.LANG; }
  function first_feed() {
    var one = early;
    early = null;
    if (!one || one.who !== whose() || Date.now() - one.at > FRESH_MS) return post("feed", {});
    return one.answer.catch(function () { return post("feed", {}); });
  }
  /* Opens a part: at once when it is already here, otherwise behind its picture and an empty text. */
  function open(series, part, playing) {
    var card = cards[series], number = part || card && (card.next || card.parts[0]), ready = card && layers[key(series, number)];
    chosen = series || chosen;
    if (ready) { put(ready); if (playing) play(); return; }
    var mine = clear(card);
    (series ? post("feed", Object.assign({ series: series }, part ? { part: part } : {})) : first_feed()).then(function (answer) {
      if (mine !== turn) return;
      if (!series) { order = []; seen = {}; round = ""; }
      learn(answer);
      if (!answer.parts.length) { empty(); return; }
      var first = answer.parts[0], to = series ? { card: cards[first.series], part: first.part } : pick(-1);
      if (!to) { chosen = first.series; none(); return; }
      if (to.card.series !== first.series || to.part !== first.part) { open(to.card.series, to.part, playing); return; }
      put(first);
      if (playing) play();
    }).catch(function (error) {
      if (mine !== turn) return;
      if (error.code === "stories_closed") { root.MAP.training = null; root.renderAll(); return; }
      report("load_failed", error);
      trouble(say("stories.failed"), function () { open(series, part, true); });
    });
  }
  /* The screen waits for a part, or has none left. */
  function state(name) {
    ["le-loading", "le-none"].forEach(function (one) { el.le.classList.toggle(one, one === name); });
    el.last.innerHTML = name === "le-none" ? nothing() : "";
  }
  function clear(card) {
    leavePlace();
    cur = null;
    turn += 1;
    quiet();
    close(true);
    panel("");
    film(null);
    still_picture(card ? card.poster : "");
    el.bar.style.width = "0";
    shape(card);
    state("le-loading");
    el.text.setAttribute("aria-busy", "true");
    el.text.innerHTML = '<span class="le-wait" role="status">' + esc(common("state.loading")) + "</span>" + BONES;
    return turn;
  }
  function empty() {
    cur = el = null;
    around(false);
    doc.getElementById("s-stories").classList.remove("le-on");
    root.HskTraining.screen("stories");
    root.NavBack.sync();
  }

  /* ---------- one part ---------- */
  function put(layer) {
    leavePlace();
    turn += 1;
    quiet();
    close(true);
    panel("");
    state("");
    shown(layer);
    // Here it stood when it was left, or on an earlier visit.
    var card = cards[layer.series], name = key(layer.series, layer.part), place = (name in places ? places[name] : layer.place) || 0;
    chosen = layer.series;
    cur = { layer: layer, card: card, line: -1, lookups: {}, begun: null, check: null, ahead: false, asks: 0, same: null, swiped: null, box: null, at: place, until: 0, light: thin(), stood: 0,
      played: {}, seconds: 0, known: card.done.indexOf(layer.part) >= 0 };
    el.le.classList.toggle("le-shut", !layer.video);
    shape(layer);
    el.video.setAttribute("aria-label", card.title + " · " + layer.part);
    still_picture(layer.poster);
    film(layer);
    el.video.defaultPlaybackRate = el.video.playbackRate = speed();
    el.text.removeAttribute("aria-busy");
    el.text.innerHTML = layer.lines.map(function (line, n) {
      return '<div class="le-ln" data-line="' + n + '"><div class="le-w" lang="zh">' + line.words.map(function (one) {
        var row = layer.words[one];
        return row ? '<button type="button" data-word="' + esc(one) + '"' + (marks[one] ? ' class="le-' + marks[one] + '"' : "") + "><small>" + esc(row.p) + "</small><b>" + esc(one) + "</b><em>" + esc(row.g) + "</em></button>"
          : "<span>" + esc(one) + "</span>";
      }).join("") + '</div><button type="button" class="le-t">' + esc(line.tr) + "</button></div>";
    }).join("");
    el.text.scrollTop = 0;
    follow(place);
    over(true);
    if (!layer.video && here) spent();
  }
  /* Gives the player its video: in pieces, as they come; the whole file that waits on the device; otherwise (`plain`) the copy
     on the host that fits the connection, which starts with what has arrived and loads on while it plays. */
  function film(layer, plain) {
    var old = held, box = null;
    held = "";
    replay(false);
    if (cur) cur.box = null;
    if (layer && layer.video) {
      box = boxes[key(layer.series, layer.part)];
      if (!plain && flows(layer)) box = box || box_of(layer, cur.light);
      if (plain || box && !(box.all || box.flow && cur.at * MOST <= box.got)) box = null;
      if (line && line.box !== box) cut();
    }
    if (box && box.flow) stream(box);
    else {
      if (box) held = root.URL.createObjectURL(box.pieces[0]);
      if (layer && layer.video) el.video.src = held || (cur.light ? layer.light : layer.video);
      else el.video.removeAttribute("src");
      el.video.load();
    }
    if (old) root.URL.revokeObjectURL(old);
    loaded();
    supply();
  }
  /* Gives the player the pieces of a box one after another. It waits for more until the box has them all. */
  function stream(box) {
    var mine = cur, source = new Source(), url = root.URL.createObjectURL(source), buffer = null;
    function on() { return cur === mine && mine.box === box; }
    function give() {
      if (!on() || !buffer || buffer.updating || source.readyState !== "open") return;
      try {
        if (box.given < box.pieces.length) buffer.appendBuffer(box.pieces[box.given++]); // counted here: it says «taken» later
        else if (box.all) source.endOfStream();
        else supply();
      } catch (error) { flee(); }
    }
    mine.box = box;
    box.given = box.taken = 0;
    box.give = give;
    source.addEventListener("sourceopen", function () {
      root.URL.revokeObjectURL(url);
      if (!on() || buffer) return;
      try { buffer = source.addSourceBuffer(KIND); } catch (error) { flee(); return; }
      buffer.addEventListener("updateend", function () {
        if (!on()) return;
        box.taken = box.given;
        if (source.readyState === "open" && !buffer.updating && !isFinite(source.duration)) source.duration = mine.layer.seconds;
        loaded();
        give();
      });
      buffer.addEventListener("error", function () { if (on()) flee(); });
      give();
    });
    el.video.disableRemotePlayback = true; // an iPhone takes pieces only so
    el.video.src = url;
  }
  /* The phone does not play the pieces after all: files until the next launch, and for good after the third time. */
  function flee() {
    if (!cur || !cur.box) return;
    fled = true;
    look.plain = (look.plain || 0) + 1; keep();
    report("load_failed", "recovered", "stories_media");
    as_file();
  }
  /* The part on the screen goes on from the same second out of its file on the host. */
  function as_file() {
    var going = !el.le.classList.contains("le-paused") || !!waitTimer;
    if (fled) boxes = {};
    cur.at = el.video.currentTime || cur.at;
    film(cur.layer, true);
    if (going) play();
  }
  /* Enough is here and nothing moves. */
  function stuck() {
    return !!cur.box && (ready_to() - el.video.currentTime > 2 || !el.video.readyState && cur.box.got > LIGHT_BEGINNING);
  }
  /* Goes to a second. The pieces come in order, so one far ahead is reached through the file; what a phone has thrown away
     after it was watched is given to it again. */
  function jump(second) {
    var box = cur.box, to = ready_to(second);
    cur.at = second;
    if (box && to <= second && (box.all || second > ready_to() + 2)) film(cur.layer, !box.all);
    else if (el.video.readyState) el.video.currentTime = second;
  }
  function flows(layer) { return !!(layer.flow && !fled && !(look.plain > 2) && Source && Source.isTypeSupported(KIND)); }
  function beginning() { return thin() ? LIGHT_BEGINNING : BEGINNING; }
  function box_of(layer, light) {
    var name = key(layer.series, layer.part), flow = flows(layer);
    var box = boxes[name] || { url: flow ? light ? layer.flow_light : layer.flow : light ? layer.light : layer.video,
      flow: flow, pieces: [], got: 0, all: false, give: null, given: 0, taken: 0, fails: 0, rest: 0 };
    delete boxes[name];
    boxes[name] = box; // the last ones asked for stay
    Object.keys(boxes).slice(0, -KEPT).forEach(function (one) { if (!cur || boxes[one] !== cur.box) delete boxes[one]; });
    return box;
  }
  /* Loads the next bytes of a box, or the whole file. What has arrived stays, also when the line is taken away. */
  function carry(box, bytes) {
    if (line || box.all || Date.now() < box.rest) return;
    var stop = typeof AbortController === "function" ? new AbortController() : null, mine = line = { box: box, stop: stop };
    var from = box.got, began = Date.now();
    root.fetch(box.url, Object.assign({ credentials: "omit" }, box.flow ? { headers: { Range: "bytes=" + from + "-" + (from + bytes - 1) } } : {},
      stop ? { signal: stop.signal } : {})).then(function (answer) {
      if (box.flow && answer.status === 416) { box.all = true; return; } // it ended with the bytes before
      if (!answer.ok || box.flow && answer.status !== 206) throw answer;
      if (!box.flow) return answer.blob().then(function (blob) { box.pieces = [blob]; box.got = blob.size; box.all = true; });
      var reader = answer.body.getReader();
      return (function next() {
        return reader.read().then(function (one) {
          if (one.done || line !== mine) { if (one.done && box.got - from < bytes) box.all = true; return; }
          box.pieces.push(one.value);
          box.got += one.value.length;
          came(box);
          return next();
        });
      })();
    }).then(function () {
      var got = box.got - from;
      box.fails = 0;
      if (look.light && (!box.flow || got > 100000) && got / (Date.now() - began) >= FAST) { look.light = 0; keep(); }
    }, function () {
      if (line !== mine) return;
      line = null;
      if (cur && cur.box === box && !box.got) { fled = true; as_file(); return; } // not even the first piece: the file, as before
      box.fails += 1; // no network: once more, each time later
      box.rest = Date.now() + 1000 * box.fails;
      setTimeout(supply, 1000 * box.fails + 50);
    }).then(function () {
      if (line === mine) line = null;
      came(box);
      supply();
    });
  }
  function came(box) {
    if (!cur || cur.box !== box) return;
    still_comes();
    box.give();
  }
  function cut() {
    var one = line;
    line = null;
    if (one && one.stop) one.stop.abort();
  }
  /* What is still on its way ahead gives the line back; the part on the screen keeps it. */
  function yield_line() { if (line && !(cur && line.box === cur.box)) cut(); }
  /* One video at a time: the part on the screen, then the beginnings of the two that can come next (a swipe, «go on watching»),
     then the rest of this one, and at last the rest of the next part of the series. */
  function supply() {
    if (!cur || !here) return;
    var box = cur.box, ahead = ready_to() - el.video.currentTime, near = box && !box.all && ahead < NEAR;
    if (near) {
      yield_line();
      if (box.taken === box.pieces.length) carry(box, STEP); // otherwise the player is still taking what is here
      return;
    }
    if (!box && !(loaded() && el.video.currentTime >= COUNTED_AFTER)) return;
    ready_window();
    if (!cur.ahead) next_ones();
    if (line || cur.asks || saving()) return;
    var same = cur.same && box_of(cur.same, thin()), swiped = cur.swiped && flows(cur.swiped) && box_of(cur.swiped, thin());
    var short = [swiped, same].filter(function (one) { return one && one.flow && !one.all && one.got < beginning(); })[0];
    if (short) carry(short, beginning() - short.got);
    else if (box && !box.all) { if (ahead < FAR_AHEAD) carry(box, STEP); }
    else if (same) carry(same, STEP);
  }
  /* The video stands still: its light copy goes on from the same second, and the next parts start with it. */
  function lighter() {
    if (!cur || held || !here || sheet) return;
    if (stuck()) { flee(); return; }
    if (cur.light || !cur.layer.light) return;
    cur.light = true;
    look.light = 1; keep();
    as_file();
  }
  /* The second up to which the video is here without a gap, from the one that plays or another. */
  function ready_to(second) {
    var parts = el.video.buffered, at = second === undefined ? el.video.currentTime : second, to = 0;
    for (var i = 0; i < parts.length; i++) if (parts.start(i) <= at + 0.3) to = Math.max(to, parts.end(i));
    return to;
  }
  function loaded() {
    var seconds = cur ? cur.layer.seconds : 0, to = seconds ? held ? seconds : ready_to() : 0;
    el.bar.parentNode.style.setProperty("--here", Math.min(100, to / (seconds || 1) * 100) + "%");
    return to >= seconds - 0.5 || to - el.video.currentTime > ENOUGH_AHEAD;
  }
  /* An iPhone shows the poster of a video only when it has a video, so a closed or a coming part has its picture behind. */
  function still_picture(url) {
    el.video.poster = url;
    el.pic.style.backgroundImage = url ? 'url("' + encodeURI(url) + '")' : "";
  }
  /* The picture is as high as its clip needs, so the text gets the rest of the screen. */
  function shape(one) { if (one) el.le.style.setProperty("--r", one.ratio); }
  function leavePlace() {
    if (!cur || !el) return;
    settle();
    tell();
    places[key(cur.layer.series, cur.layer.part)] = stands();
  }
  function stands() { return el.video.ended ? 0 : el.video.currentTime || cur.at; }
  function over_with() { return cur.card.done.indexOf(cur.layer.part) >= 0; }
  /* Tells the server of a video that is not over: how many of its seconds were played, and where it stands. Swiped away
     (`cur.turned`), or opened once more and closed at once, it has no place to go on from. Nobody waits for this. */
  function tell() {
    if (!cur || cur.seconds < 2 || over_with()) return;
    var name = key(cur.layer.series, cur.layer.part), left = cur.turned || cur.layer.place && cur.seconds < COUNTED_AFTER;
    news[name] = Object.assign({ series: cur.layer.series, part: cur.layer.part, seconds: cur.seconds }, left ? {} : { place: Math.floor(stands()) });
    if (left && cur.check) { gone[name] = true; reckon(cur.card); }
    clearTimeout(telling);
    if (cur.turned) telling = setTimeout(pass_on, TELL_MS); else pass_on();
  }
  function pass_on() {
    var mine = news, names = Object.keys(mine).slice(-20);
    clearTimeout(telling);
    if (!names.length) return;
    news = {};
    post("seen", { parts: names.map(function (name) { return mine[name]; }) }, doc.hidden).catch(function (error) {
      if (!(error.status >= 400 && error.status < 500)) news = Object.assign(mine, news); // it goes with the next one
    });
  }
  function play() {
    if (!cur || !here || doc.hidden || sheet || !cur.layer.video || !el.video.paused) return;
    panel("");
    if (el.video.ended) jump(0);
    replay(false);
    var mine = turn, going = el.video.play();
    wait_for_picture();
    supply();
    if (going) going.catch(function (error) {
      // The phone wants a tap first: the play sign stays on the picture.
      if (mine === turn && error && error.name === "NotAllowedError") { quiet(); over(true); }
    });
  }
  /* At the end of a part the sign says «once more». */
  function replay(on) {
    el.le.classList.toggle("le-done", on);
    el.over.querySelector(".le-pp").setAttribute("aria-label", on ? root.courseMessage("repeat", "") : say("stories.play"));
  }
  /* Everything stops, with the buttons over the picture. */
  function quiet() {
    if (!el) return;
    patient();
    root.cancelAnimationFrame(frame);
    el.le.classList.add("le-paused");
    if (!el.video.paused) el.video.pause();
  }
  function wait_for_picture() {
    patient();
    slowTimer = setTimeout(function () {
      if (!el || !cur) return;
      el.le.classList.add("le-slow");
      yield_line();
      if ((cur.stood += 1) > 1 && !stuck()) lighter(); // the second wait of this part is enough
    }, 500);
    lightTimer = setTimeout(lighter, STANDS_MS);
    waitTimer = setTimeout(broken, NO_DATA_MS);
  }
  function still_comes() { if (waitTimer) { clearTimeout(waitTimer); waitTimer = setTimeout(broken, NO_DATA_MS); } } // slowly
  function patient() {
    clearTimeout(slowTimer); clearTimeout(lightTimer); clearTimeout(waitTimer);
    slowTimer = lightTimer = waitTimer = 0;
    el.le.classList.remove("le-slow");
  }
  function rolling() {
    if (!here || sheet || !cur) { quiet(); return; }
    if (el.video.paused) return; // told after the stop
    patient();
    el.le.classList.remove("le-paused");
    if (!overTimer) over(false);
    root.cancelAnimationFrame(frame);
    loop();
  }
  function loop() {
    if (!cur || el.video.paused) return;
    tick();
    frame = root.requestAnimationFrame(loop);
  }
  function tick() {
    var at = el.video.currentTime, second = Math.floor(at);
    follow(at);
    if (!cur.played[second]) { cur.played[second] = true; cur.seconds += 1; } // one that is repeated counts once
    if (!cur.tried && at >= COUNTED_AFTER) { cur.tried = true; begin().catch(function () {}); }
  }
  function broken() {
    if (!cur || !here || !cur.layer.video) return;
    cur.at = el.video.currentTime || cur.at;
    if (cur.box) { flee(); return; }
    if (held) { film(cur.layer, true); play(); return; } // the copy on the device is gone: from the host
    report("load_failed", "failed", "stories_media");
    trouble(say("stories.videoFailed"), function () { film(cur.layer); play(); });
  }
  /* The line is free, so what can come next is prepared: the texts and pictures of the next part of the series and of the part
     that a swipe brings. `supply` loads their videos; with data saver there are none. */
  function next_ones() {
    var card = cur.card, mine = cur, same = following(), to = beside(1);
    mine.ahead = true;
    if (to) new root.Image().src = poster(to);
    function text(series, part, body, name) {
      if (!part) return;
      var known = layers[key(series, part)];
      mine.asks += 1;
      (known && known.video ? Promise.resolve() : post("feed", body).then(function (answer) { learn(answer, true); })).then(function () {
        var layer = layers[key(series, part)];
        if (cur !== mine || !layer || !layer.video) return;
        new root.Image().src = layer.poster;
        mine[name] = layer;
      }).catch(function () {}).then(function () { // without an answer it is asked for again when it is opened
        mine.asks -= 1;
        if (cur === mine) supply();
      });
    }
    if (to && to.card !== card) text(to.card.series, to.part, { series: to.card.series, part: to.part }, "swiped");
    // Asked for with the part on the screen, the server counts that one first.
    text(card.series, same, { series: card.series, part: same === card.parts[card.parts.indexOf(mine.layer.part) + 1] ? mine.layer.part : same }, "same");
  }
  /* Sends the answers, one after another. Without a connection they wait here and are sent again. */
  function deliver() {
    var one = unsent[0];
    if (!one || sending) return sending || Promise.resolve();
    clearTimeout(resend);
    sending = post("finish", one.body).catch(function (error) {
      if (!one.told) report("save_unconfirmed", error);
      one.told = true;
      if (!(error.status >= 400 && error.status < 500 && error.status !== 429)) throw error; // otherwise it was refused for good
    }).then(function () {
      sending = null;
      if (unsent[0] === one) unsent.shift();
      return deliver();
    }, function (error) {
      sending = null;
      if (unsent[0] === one) resend = setTimeout(send_again, RESEND_MS);
      throw error;
    });
    return sending;
  }
  function send_again() { deliver().catch(function () {}); }
  /* The part is behind: known here before the server has heard of it. */
  function behind() {
    ended[key(cur.layer.series, cur.layer.part)] = true;
    reckon(cur.card);
  }
  /* The part after this one: the next that is not watched, or simply the next when this one is watched again. */
  function following() {
    return cur.card.parts.slice(cur.card.parts.indexOf(cur.layer.part) + 1).filter(function (n) {
      return cur.known || cur.card.done.indexOf(n) < 0;
    })[0] || null;
  }
  /* A part watched to its end is watched, also when its question is left without an answer or its last seconds are missing. */
  function settle() {
    if (!cur) return;
    if (cur.check && !over_with() && cur.seconds >= cur.layer.seconds * WATCHED) { behind(); cur.owed = true; }
    if (!cur.owed) return;
    cur.owed = false;
    unsent.push({ body: { series: cur.layer.series, part: cur.layer.part, lookups: cur.lookups } });
    send_again();
  }
  /* Tells the server that the part has started, once. Its answer brings the question of the end. */
  function begin() {
    var part = cur;
    if (!part.begun) {
      // The end of the part before comes first.
      part.begun = deliver().then(function () { return post("start", { series: part.layer.series, part: part.layer.part }); }).then(function (answer) {
        part.check = answer.check;
        if (!part.layer.video) ["video", "light", "flow", "flow_light"].forEach(function (one) { part.layer[one] = answer[one]; });
        if (answer.remaining !== null) left = answer.remaining;
        if (answer.limit) { shut(answer.limit); supply(); }
        return part;
      });
      part.begun.catch(function (error) {
        if (part !== cur) return;
        part.begun = null; // no network: asked again at the end of the part; the limit: on the next visit
        if (refused(error)) { limit(error.answer); return; }
        if (error.code === "story_part_order") { layers = {}; ended = {}; open(part.layer.series, 0, true); }
      });
    }
    return part.begun;
  }
  /* Today's new parts are watched. The server has said so with the last of them, so the window opens at once; it is asked
     all the same, because Pro may have come on another device. */
  function spent() {
    var known = shut_now();
    if (known) limit(known); else panel('<i class="le-spin" aria-hidden="true"></i>');
    begin().then(function (part) {
      if (part !== cur) return;
      put(part.layer);
      if (!root.NavBack.top()) play(); // under an open window it waits for a tap
    }).catch(function (error) {
      if (cur && !known && !refused(error)) trouble(say("stories.failed"), spent);
    });
  }

  /* ---------- the text ---------- */
  function follow(at) {
    var lines = cur.layer.lines, n = 0;
    el.bar.style.width = Math.min(100, at / cur.layer.seconds * 100) + "%";
    lines.forEach(function (line, i) { if (at >= line.at - 0.1) n = i; });
    if (n !== cur.line) {
      cur.line = n;
      el.text.querySelectorAll(".le-ln").forEach(function (one, i) {
        one.classList.toggle("on", i === n);
        if (i === n) one.setAttribute("aria-current", "true"); else one.removeAttribute("aria-current");
      });
      // The learner's own scrolling is left alone for a moment.
      if (Date.now() - touchedAt > 3500) scroll_to(n);
    }
    var line = lines[n], words = el.text.children[n].querySelectorAll("[data-word]"), passed = 0;
    var whole = [].reduce.call(words, function (sum, one) { return sum + one.dataset.word.length; }, 0), part = (at - line.at) / (line.to - line.at);
    words.forEach(function (one) {
      var from = passed / whole;
      passed += one.dataset.word.length;
      one.classList.toggle("now", part >= from && part < passed / whole);
    });
  }
  function scroll_to(n) {
    el.text.scrollTo({ top: Math.max(0, el.text.children[n].offsetTop - 10), behavior: calm() || el.video.paused ? "auto" : "smooth" });
  }
  function seek(n) { jump_to(cur.layer.lines[n].at + 0.02); }
  function jump_to(second) {
    touchedAt = 0;
    jump(second);
    follow(cur.at);
  }
  function skip(by) { // what plays goes on, what stands stays
    var going = !el.video.paused;
    jump_to(Math.max(0, Math.min((el.video.currentTime || cur.at) + by, cur.layer.seconds - 0.6)));
    if (going) play();
    over(true);
  }

  /* ---------- the end of a part, the limit and trouble: over the text ---------- */
  function panel(html) {
    if (!html && el.end.contains(doc.activeElement)) el.over.querySelector(".le-back").focus({ preventScroll: true });
    el.end.hidden = !html;
    el.end.innerHTML = html;
    el.le.classList.toggle("le-ended", !!html);
  }
  function act(cls, text) { return '<button type="button" class="le-act' + (cls ? " " + cls : "") + '">' + esc(text) + "</button>"; }
  function on(selector, handler) { var one = el.end.querySelector(selector); if (one) one.onclick = handler; }
  function another() {
    var to = pick(order.indexOf(chosen));
    return to && to.card.series !== chosen ? act("le-alt le-to-other", say("stories.other")) : "";
  }
  function focus_end() {
    var head = el.end.querySelector("h2,.le-big");
    el.end.setAttribute("aria-label", head ? head.textContent : "");
    if (here) el.end.focus({ preventScroll: true });
  }
  function trouble(title, retry) {
    quiet();
    over(true); // the way back stays in sight
    el.le.classList.remove("le-loading");
    var line = online() ? "" : "<p>" + esc(say("voiceV8.statusOffline")) + "</p>";
    panel("<h2>" + esc(title) + "</h2>" + line + act("le-retry", say("courseLoadError.btn")) + (cur ? another() : ""));
    on(".le-retry", function () { panel(""); retry(); });
    on(".le-to-other", function () { other(1); });
    focus_end();
  }
  function over_end() {
    var part = cur;
    quiet();
    replay(true);
    over(true);
    panel('<i class="le-spin" aria-hidden="true"></i>');
    begin().then(function () {
      if (part !== cur) return;
      part.owed = part.owed || !over_with();
      behind();
      quiz();
    }).catch(function (error) {
      if (part === cur && !refused(error)) trouble(say("subscriptionPage.networkError"), over_end);
    });
  }
  function quiz() {
    var part = cur, check = part.check;
    panel('<b class="le-big" lang="zh" id="le-asked">' + esc(check.word) + '</b><p id="le-which">' + esc(say("stories.which")) + '</p><div class="le-opts" role="group" aria-labelledby="le-asked le-which">'
      + check.options.map(function (one, n) { return '<button type="button" data-n="' + n + '">' + esc(one) + "</button>"; }).join("") + "</div>");
    focus_end();
    var box = el.end.querySelector(".le-opts");
    box.onclick = function (event) {
      var chosen = event.target.closest("[data-n]");
      if (!chosen || box.classList.contains("busy")) return;
      var right = Number(chosen.dataset.n) === check.right, body = { series: part.layer.series, part: part.layer.part, answer: Number(chosen.dataset.n), lookups: part.lookups };
      box.classList.add("busy");
      chosen.classList.add(right ? "ok" : "no");
      box.children[check.right].classList.add("ok");
      root.haptic(right ? "ok" : "no");
      if (right) root.momentCue("set");
      part.owed = false;
      unsent.push({ body: body });
      send_again();
      // The right answer stays long enough to be read after a mistake.
      setTimeout(function () {
        if (part !== cur || !el) return;
        if (!following() && moves()) other(1, true); else more();
      }, right ? 800 : 2000);
    };
  }
  /* A film that is over goes on by itself with the next one (the owner, 2027-01-02): only under the eyes of the learner, and
     never into the limit, whose window is for those who ask for one more. What was there after this part already can be
     watched or left by now: it is passed over. */
  function moves() {
    var was = spot, one = trail[spot + 1];
    while (one && round !== "again" && (cards[one[0]].next !== one[1] || cards[one[0]].left && !round)) { spot += 1; one = trail[spot + 1]; }
    var to = beside(1), layer = to && layers[key(to.card.series, to.part)], yes = here && !doc.hidden && !sheet && !pull && !turning
      && !root.NavBack.top() && (!to || left !== 0 || round === "again" || !!(layer && layer.place));
    if (!yes) spot = was;
    return yes;
  }
  function more() {
    var part = cur, next = following(), others = another();
    if (!next && !others) { none(); return; }
    panel("<h2>" + esc(next ? part.layer.end : part.card.parts.length > 1 ? say("stories.finished") : part.card.title) + "</h2>"
      + (next ? act("le-go", say("stories.next")) : "") + others
      + (left > 0 ? "<p>" + esc(say("stories.left", { n: left })) + "</p>" : ""));
    on(".le-go", function () { open(part.layer.series, next, true); });
    on(".le-to-other", function () { other(1); });
    focus_end();
  }
  /* The limit window of the app, the same as in the lessons. Under it stays the picture of the part that waits, with the way
     to the watched ones. It opens once for every part that is asked for. */
  function limit(answer) {
    var part = cur, seen = watched();
    shut(answer);
    part.until = Date.parse(answer.reset_at) || 0;
    if (part.told) return;
    part.told = true;
    close(true);
    quiet();
    panel("<h2>" + esc(say("stories.limit")) + "</h2>" + (answer.reset_at ? "<p>" + esc(say("stories.tomorrow")) + "</p>" : "")
      + (seen ? act("le-alt le-again", say("stories.again")) : ""));
    on(".le-again", function () { places[key(seen[0], seen[1])] = 0; open(seen[0], seen[1], true); });
    focus_end();
    gate.ready = true;
    root.storyLimitPro(answer, function () { gate = null; layers = {}; if (part === cur) open(part.layer.series, part.layer.part, true); });
  }
  /* The last watched part, of this series first. */
  function watched() {
    return [cur.card.series].concat(order).map(function (one) {
      var done = cards[one].done;
      return done.length ? [one, done[done.length - 1]] : null;
    }).filter(Boolean)[0] || null;
  }

  /* ---------- up and down turn the page to another series, under the finger, as in a feed of short films ---------- */
  /* What comes after a series in the order of the feed: another one at its own next part, so parts come in their
     order and what was watched or swiped away does not come back; in the round of the watched ones, each from its first. */
  function pick(at) {
    for (var i = 1; i <= order.length; i++) {
      var card = cards[order[(at + i) % order.length]], part = round === "again" ? card.done[0] : card.left && !round ? null : card.next;
      if (part && !seen[key(card.series, part)]) return { card: card, part: part };
    }
    return null;
  }
  /* Up: what was there after this part already, or a new one. Down: the part before this one. */
  function beside(step) {
    var one = trail[spot + step];
    return one ? { card: cards[one[0]], part: one[1] } : step > 0 ? pick(order.indexOf(chosen)) : null;
  }
  function may(step) { return step > 0 ? !el.le.classList.contains("le-none") : !!trail[spot - 1]; }
  function shown(layer) {
    var one = trail[spot];
    seen[key(layer.series, layer.part)] = true;
    if (one && one[0] === layer.series && one[1] === layer.part) return;
    trail = trail.slice(0, spot + 1);
    spot = trail.push([layer.series, layer.part]) - 1;
  }
  function poster(to) { return (layers[key(to.card.series, to.part)] || to.card).poster; }
  /* Nothing new is left: the place of the video says so, with the way to what is there (the owner, 2026-12-27). */
  function nothing() {
    var on = order.some(function (one) { return cards[one].next; }), back = order.some(function (one) { return cards[one].done.length; });
    return '<div class="le-no" tabindex="-1"><h2>' + esc(say("stories.nomore")) + "</h2>" + (on ? act("le-go", say("stories.next")) : "")
      + (back ? act((on ? "le-alt " : "") + "le-again", say("stories.again")) : "") + "</div>";
  }
  function none() {
    leavePlace();
    cur = null;
    turn += 1;
    quiet();
    close(true);
    panel("");
    film(null);
    spot = trail.length;
    still_picture("");
    el.bar.style.width = "0";
    el.le.style.removeProperty("--r");
    state("le-none");
    el.text.removeAttribute("aria-busy");
    el.text.innerHTML = "";
    [[".le-go", "rest"], [".le-again", "again"]].forEach(function (one) {
      var button = el.last.querySelector(one[0]);
      if (button) button.onclick = function () {
        seen = {}; round = one[1];
        // The watched ones begin with the next series, so the film seen last is not the first again.
        var to = pick(order.indexOf(chosen) - (round === "again" ? 0 : 1));
        open(to.card.series, to.part, true);
      };
    });
    if (here) el.last.firstChild.focus({ preventScroll: true });
  }
  function shift(by, ms) {
    el.main.style.transition = el.come.style.transition = ms ? "transform " + ms + "ms ease-out" : "none";
    el.main.style.transform = "translateY(" + by + "px)";
    el.come.style.transform = "translateY(calc(" + el.side * 100 + "% + " + by + "px))";
  }
  /* The page that comes: its picture and an empty text. */
  function coming(step) {
    if (!el.come.hidden && el.side === step) return;
    var to = beside(step);
    el.side = step;
    if (to) el.come.style.setProperty("--r", to.card.ratio); else el.come.style.removeProperty("--r");
    el.come.innerHTML = '<div class="le-pic">' + (to ? '<img alt="" src="' + esc(poster(to)) + '">' : nothing()) + '</div><div class="le-low">' + HILLS
      + (to ? '<div class="le-text">' + BONES + "</div></div>" + ask_bar() : "</div>");
    el.come.hidden = false;
  }
  function still() {
    turning = false;
    el.come.hidden = true;
    el.come.innerHTML = "";
    el.main.style.transition = el.main.style.transform = "";
  }
  function other(step, itself) {
    if (!order.length || turning || !may(step)) return;
    var mine = el, ms = itself ? ITSELF_MS : TURN_MS;
    function go() {
      var to = beside(step);
      if (cur && step > 0) cur.turned = true;
      if (trail[spot + step]) spot += step;
      if (to) open(to.card.series, to.part, true); else none();
    }
    if (calm()) { go(); return; }
    turning = true;
    if (el.come.hidden || el.side !== step) { coming(step); shift(0); void el.main.offsetWidth; }
    shift(-step * el.le.offsetHeight, ms);
    setTimeout(function () {
      if (el !== mine) return;
      if (here) go(); else if (itself) more(); // the tab was left meanwhile: the way on waits here
      el.main.style.transition = "none";
      el.main.style.transform = "";
      setTimeout(function () { if (el === mine) still(); }, 80); // the page under it is drawn by then
    }, ms);
  }
  function grab(event) {
    var one = event.touches[0], in_end = !el.end.hidden && el.end.contains(event.target);
    pull = event.touches.length === 1 && !turning && !sheet && order.length
      ? { x: one.clientX, y: one.clientY, by: 0, speed: 0, at: Date.now(), box: in_end ? el.end : el.text.contains(event.target) ? el.text : null } : null;
  }
  function drag(event) {
    if (!pull) return;
    if (event.touches.length > 1) { let_go(); return; }
    var one = event.touches[0], x = one.clientX - pull.x, y = one.clientY - pull.y, box = pull.box, now = Date.now();
    if (!pull.live) {
      if (Math.abs(x) < 8 && Math.abs(y) < 8) return;
      // Sideways goes back (NavBack). A text that can still move this way moves itself.
      if (Math.abs(y) <= Math.abs(x) || box && (y < 0 ? box.scrollHeight - box.clientHeight - box.scrollTop > 1 : box.scrollTop > 0)) { pull = null; return; }
      pull.live = true;
      pull.y = one.clientY;
      y = 0;
    }
    if (event.cancelable) event.preventDefault();
    if (y && !may(y < 0 ? 1 : -1)) y = 0;
    pull.speed = (y - pull.by) / Math.max(1, now - pull.at);
    pull.by = y; pull.at = now;
    if (calm()) return;
    if (!y) { if (!el.come.hidden) shift(0); return; }
    coming(y < 0 ? 1 : -1);
    shift(y);
  }
  function let_go() {
    var one = pull, far = one ? Math.abs(one.by) : 0;
    pull = null;
    if (!one || !one.live) return;
    var thrown = far > 24 && Date.now() - one.at < 100 && one.speed * one.by > 0 && Math.abs(one.speed) > 0.5;
    if (thrown || far > el.le.offsetHeight * TURNS_AT) { other(one.by < 0 ? 1 : -1); return; }
    if (el.come.hidden) return;
    turning = true;
    shift(0, TURN_MS);
    var mine = el;
    setTimeout(function () { if (el === mine) still(); }, TURN_MS);
  }

  /* ---------- the buttons over the picture ---------- */
  function over(shown) {
    clearTimeout(overTimer);
    overTimer = 0;
    el.over.classList.toggle("on", shown);
    if (shown && !el.video.paused) overTimer = setTimeout(function () { over(false); }, 2400);
  }

  /* ---------- sheets ---------- */
  function lay(name) {
    resume = resume || !el.video.paused;
    returnTo = returnTo || doc.activeElement;
    quiet();
    over(false);
    ["word", "ai", "set"].forEach(function (one) {
      el[one].classList.toggle("on", one === name);
      el[one].classList.remove("tall");
      el[one].style.height = "";
    });
    sheet = name;
    talk += 1;
    el.dim.classList.add("on");
    el.main.inert = true;
    el[name].focus({ preventScroll: true });
    root.NavBack.sync();
  }
  function close(silent) {
    if (!sheet) return;
    el[sheet].classList.remove("on");
    el.dim.classList.remove("on");
    el.main.inert = false;
    sheet = "";
    talk += 1;
    root.stopSpeak();
    if (returnTo && returnTo.isConnected) returnTo.focus({ preventScroll: true });
    returnTo = null;
    var going = resume;
    resume = false;
    root.NavBack.sync();
    if (silent) return;
    if (going) play(); else over(true);
  }
  /* A talk lifts the sheet. The strip left on top still closes it. */
  function lift(name) {
    var one = el[name];
    if (one.classList.contains("tall")) return;
    one.style.height = one.offsetHeight + "px";
    one.classList.add("tall");
    void one.offsetHeight;
    one.style.height = "";
  }
  function handle(name) {
    var one = el[name], head = one.querySelector(".le-h"), from = null;
    head.addEventListener("pointerdown", function (event) {
      if (event.target.closest("button")) return;
      from = event.clientY;
      head.setPointerCapture(event.pointerId);
    });
    head.addEventListener("pointermove", function (event) {
      if (from === null) return;
      one.style.transition = "none";
      one.style.transform = "translateY(" + Math.max(0, event.clientY - from) + "px)";
    });
    function end(event) {
      if (from === null) return;
      var moved = event.clientY - from;
      from = null;
      one.style.transition = one.style.transform = "";
      if (moved > 80 && event.type === "pointerup") close();
    }
    head.addEventListener("pointerup", end);
    head.addEventListener("pointercancel", end);
  }

  /* ---------- questions: the ready ones are data, a typed one goes to the AI ---------- */
  function bubble(name, cls, html) {
    lift(name);
    var one = doc.createElement("div"), log = el[name].querySelector(".le-log");
    one.className = cls;
    one.innerHTML = html;
    log.appendChild(one);
    log.scrollTop = Math.max(0, one.offsetTop - log.offsetTop - 8);
    return one;
  }
  function plain(text) { return esc(text).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>"); }
  function typed(name, event) {
    event.preventDefault();
    var input = el[name].querySelector("input"), text = input.value.trim(), form = event.target;
    if (!text || form.classList.contains("busy")) return;
    var part = cur, mine = talk, tries = 0;
    var question = { series: part.layer.series, part: part.layer.part, line: part.line, id: id(), text: text };
    if (name === "word") question.word = word;
    input.value = "";
    form.classList.add("busy");
    bubble(name, "me", esc(text));
    var wait = bubble(name, "it", '<span class="le-dots3" role="status" aria-label="' + esc(common("state.loading")) + '"><i></i><i></i><i></i></span>');
    function done(html) {
      form.classList.remove("busy");
      if (mine !== talk) return;
      wait.innerHTML = html;
    }
    function failed(error) {
      if (error && error.status === 403 && error.code !== "access_blocked") {
        done(esc(say("stories.aiLimit")) + act("", say("proOffer.buy")));
        var pro = wait.querySelector("button");
        if (pro) pro.onclick = function () { root.openLimitPro("v3_qa_limit"); };
        return;
      }
      if (error) report("load_failed", error);
      done(esc(say("stories.aiFailed")));
      if (mine === talk && !input.value) input.value = text;
    }
    function send() {
      if (mine !== talk) { form.classList.remove("busy"); return; }
      post("ask", question).then(function (answer) {
        if (answer.status === "processing" && (tries += 1) < ASK_TRIES) setTimeout(send, ASK_EVERY_MS);
        else if (answer.text) done(plain(answer.text));
        else failed();
      }).catch(function (error) {
        // The question before this one is still being answered.
        if (error.code === "assistant_busy" && (tries += 1) < ASK_TRIES) setTimeout(send, ASK_EVERY_MS);
        else failed(error);
      });
    }
    // A part is started before a question about it. Refused, the limit has already said so.
    begin().then(send, function () { failed(); });
  }
  function chips(name, items) {
    var box = el[name].querySelector(".le-chips");
    el[name].querySelector(".le-log").innerHTML = "";
    el[name].querySelector("form").classList.remove("busy");
    el[name].querySelector("input").value = "";
    box.innerHTML = items.map(function (item, n) { return '<button type="button" data-n="' + n + '">' + esc(item[0]) + "</button>"; }).join("");
    box.onclick = function (event) {
      var one = event.target.closest("[data-n]");
      if (!one) return;
      var item = items[Number(one.dataset.n)];
      one.remove();
      bubble(name, "me", esc(item[0]));
      item[1]();
    };
  }
  /* the line that is playing */
  function ask_line() {
    var line = cur.layer.lines[Math.max(cur.line, 0)];
    el.ai.querySelector("#le-line").textContent = line.zh;
    el.ai.querySelector("small").textContent = line.tr;
    chips("ai", line.ask.map(function (one) { return [one[0], function () { bubble("ai", "it", esc(one[1])); }]; }));
    lay("ai");
  }
  /* a word */
  function open_word(one, n) {
    var row = cur.layer.words[one], playing = !el.video.paused;
    if (n !== cur.line) { quiet(); seek(n); resume = playing; }
    word = one;
    cur.lookups[one] = Math.min(99, (cur.lookups[one] || 0) + 1);
    var state = marks[one] || "known";
    el.word.querySelector(".le-zh").textContent = one;
    el.word.querySelector(".le-py").textContent = row.p;
    el.word.querySelector(".le-st").innerHTML = '<i class="le-' + state + '"></i>' + esc(say("stories." + state));
    el.word.querySelector(".le-m p").textContent = row.m;
    star();
    var items = [], notes = [].filter.call(one, function (char) { return cur.layer.chars[char]; });
    if (notes.length || row.ex) items.push([say("stories.remember"), remember]);
    if (notes.length) items.push([say("stories.explain"), explain]);
    chips("word", items);
    lay("word");
    speak();
  }
  /* A word without a recording of its own is said by its dictionary words, one after another. */
  function speak() {
    var rest = (cur.layer.words[word].say || [word]).slice(), sound;
    root.speak(rest.shift());
    sound = root._ttsAudio;
    // The same player goes on: an iPhone lets only the one that a tap has started.
    if (sound && rest.length) sound.onended = function () {
      if (sound !== root._ttsAudio || !rest.length) return;
      sound.src = root.ttsUrl(rest.shift());
      sound.play().catch(function () {});
    };
  }
  function star() {
    var one = el.word.querySelector(".le-keep");
    one.setAttribute("aria-pressed", String(!!saved[word]));
  }
  function keep_word() {
    var one = word, wanted = !saved[one];
    saved[one] = wanted;
    star();
    root.savedWords(one, wanted).catch(function () {
      saved[one] = !wanted;
      if (sheet === "word") star();
    });
  }
  /* Both answers are put together from the dictionary: the parts of the characters, their story, an example, one try. */
  function explain() {
    var row = cur.layer.words[word];
    bubble("word", "it full", [].map.call(word, function (char) {
      var note = cur.layer.chars[char];
      if (!note) return "";
      return '<div class="le-ch"><b lang="zh">' + esc(char) + "</b>" + (note.parts.length ? note.parts.map(function (part) {
        return '<span><b lang="zh">' + esc(part[0]) + "</b>" + esc(part[2]) + "</span>";
      }).join("+") : "<p>" + esc(note.hint) + "</p>") + "</div>";
    }).join("") + (word.length > 1 ? '<p><b lang="zh">' + esc(word) + "</b> · " + esc(row.m) + "</p>" : ""));
  }
  function remember() {
    var layer = cur.layer, row = layer.words[word], mine = word;
    var notes = [].map.call(word, function (char) { return layer.chars[char]; }).filter(Boolean);
    var note = notes.filter(function (one) { return one.parts.length; })[0] || notes[0];
    var others = Object.keys(layer.words).filter(function (one) { return layer.words[one].g !== row.g; });
    var pair = [row.g, layer.words[others[word.charCodeAt(0) % others.length]].g];
    if (word.charCodeAt(0) % 2) pair.reverse();
    var box = bubble("word", "it full", (note ? "<p>" + esc(note.hint) + "</p>" : "")
      + (row.ex ? '<div class="le-ex"><b lang="zh">' + esc(row.ex[0]) + "</b>" + esc(row.ex[2]) + "</div>" : "")
      + "<div><p>" + esc(say("stories.yourself")).replace("{word}", '<b lang="zh">' + esc(mine) + "</b>") + '</p><div class="le-opts">'
      + pair.map(function (one) { return '<button type="button">' + esc(one) + "</button>"; }).join("") + "</div></div>");
    // This small try stays on the device: only the check at the end of a part counts.
    box.querySelector(".le-opts").onclick = function (event) {
      var one = event.target.closest("button");
      if (one) one.className = one.textContent === row.g ? "ok" : "no";
    };
  }

  /* ---------- settings ---------- */
  /* A long series would fill the sheet: its parts wait behind the dots. */
  function all_parts(open) {
    var rest = el.set.querySelector(".le-parts"), dots = el.set.querySelector(".le-more");
    rest.hidden = !open;
    dots.setAttribute("aria-expanded", String(open));
    dots.previousSibling.hidden = open;
    dots.parentNode.parentNode.classList.toggle("open", open);
  }
  function settings() {
    var card = cards[chosen];
    if (!card) return;
    var now = cur ? cur.layer.part : card.next || card.parts[0];
    el.set.querySelector("h2").textContent = card.title;
    el.set.querySelector(".le-all").textContent = now;
    el.set.querySelector(".le-more").hidden = card.parts.length < 2;
    el.set.querySelector(".le-credit").textContent = card.credit ? say("stories.source", { name: card.credit }) : "";
    el.set.querySelector(".le-parts").innerHTML = card.parts.map(function (n) {
      var may = card.done.indexOf(n) >= 0 || n === card.next || n === now;
      return '<button type="button" data-part="' + n + '" aria-pressed="' + (n === now) + '"' + (may ? "" : " disabled") + ">" + n + "</button>";
    }).join("");
    all_parts(false);
    lay("set");
  }

  /* ---------- one place for every touch ---------- */
  function wire(q) {
    var video = el.video, press = null, dragged = false, mouse = false, wheeled = 0, stood = 0;
    video.addEventListener("playing", rolling);
    video.addEventListener("loadedmetadata", function () { if (cur && cur.at && cur.at < cur.layer.seconds - 0.5) video.currentTime = cur.at; });
    video.addEventListener("progress", function () {
      if (!cur) return;
      loaded();
      still_comes();
    });
    video.addEventListener("timeupdate", supply);
    video.addEventListener("waiting", function () { if (cur && !video.paused && !video.ended) wait_for_picture(); });
    // The event comes late: by then the part may be going again.
    video.addEventListener("pause", function () { if (cur && video.paused && !video.ended) quiet(); });
    video.addEventListener("ended", function () { if (cur) over_end(); });
    video.addEventListener("error", function () { if (cur && video.getAttribute("src")) broken(); });
    q(".le-pp").onclick = function () { if (video.paused) play(); else { quiet(); over(true); } };
    q(".le-skip").onclick = function () { skip(-10); };
    q(".le-fwd").onclick = function () { skip(10); };
    q(".le-back").onclick = function () { root.NavBack.goBack(); };
    q(".le-gear").onclick = settings;
    q(".le-ask button").onclick = function () { if (cur) ask_line(); };
    el.dim.onclick = function () { close(); };
    [el.ai, el.set].forEach(function (one) { one.querySelector(".le-x").onclick = function () { close(); }; });

    el.main.addEventListener("touchstart", grab, { passive: true });
    el.main.addEventListener("touchmove", drag, { passive: false });
    el.main.addEventListener("touchend", let_go);
    el.main.addEventListener("touchcancel", let_go);
    /* A mouse pulls the picture. */
    el.pic.addEventListener("pointerdown", function (event) { press = { x: event.clientX, y: event.clientY }; dragged = false; mouse = event.pointerType === "mouse"; });
    el.pic.addEventListener("pointermove", function (event) {
      if (press && Math.hypot(event.clientX - press.x, event.clientY - press.y) > 10) dragged = true;
      if (event.pointerType === "mouse" && !press) over(true);
    });
    el.pic.addEventListener("pointerup", function (event) {
      if (!press) return;
      var x = event.clientX - press.x, y = event.clientY - press.y;
      press = null;
      if (mouse && Math.abs(y) > 45 && Math.abs(y) > Math.abs(x)) other(y < 0 ? 1 : -1);
    });
    el.pic.addEventListener("pointercancel", function () { press = null; });
    el.pic.addEventListener("click", function (event) {
      if (dragged) { event.stopPropagation(); event.preventDefault(); dragged = false; return; }
      if (event.target.closest("button")) return;
      if (mouse && cur && cur.layer.video) q(".le-pp").click(); else over(!el.over.classList.contains("on"));
    }, true);
    el.pic.addEventListener("wheel", function (event) {
      if (Math.abs(event.deltaY) < 30 || Date.now() - wheeled < 700) return;
      wheeled = Date.now();
      other(event.deltaY > 0 ? 1 : -1);
    }, { passive: true });

    function touched() { touchedAt = Date.now(); }
    el.text.addEventListener("touchstart", touched, { passive: true });
    el.text.addEventListener("wheel", touched, { passive: true });
    el.text.onclick = function (event) {
      var line = event.target.closest(".le-ln"), one = event.target.closest("[data-word]");
      if (!cur || !line) return;
      if (one) open_word(one.dataset.word, Number(line.dataset.line));
      else { seek(Number(line.dataset.line)); play(); }
    };

    q(".le-say").onclick = speak;
    q(".le-keep").onclick = keep_word;
    ["word", "ai"].forEach(function (name) {
      el[name].querySelector("form").onsubmit = function (event) { typed(name, event); };
      el[name].querySelector("input").onfocus = function () { stood = root.scrollY; lift(name); [60, 300, 700].forEach(function (ms) { setTimeout(keyboard, ms); }); };
      el[name].querySelector("input").onblur = function () { root.scrollTo(0, stood); setTimeout(keyboard, 60); setTimeout(keyboard, 400); };
    });
    ["word", "ai", "set"].forEach(handle);

    el.set.addEventListener("click", function (event) {
      var one = event.target.closest("button");
      if (!one) return;
      if (one.dataset.look) { look[one.dataset.look] = look[one.dataset.look] ? 0 : 1; keep(); show_look(); }
      else if ("slow" in one.dataset) { look.slow = +one.dataset.slow; keep(); show_look(); }
      else if (one.dataset.part) { close(true); places[key(chosen, one.dataset.part)] = 0; open(chosen, Number(one.dataset.part), true); }
      else if (one.classList.contains("le-all") && !el.set.querySelector(".le-more").hidden) all_parts(el.set.querySelector(".le-parts").hidden);
    });
  }
  doc.addEventListener("visibilitychange", function () { if (here && el && doc.hidden) { settle(); tell(); resume = false; quiet(); over(true); } });
  doc.addEventListener("keydown", function (event) {
    if (!here || !el || root.NavBack.blocked()) return;
    var top = root.NavBack.top(), free = !top && !event.target.closest("button,input,.le-text");
    if (event.key === "Escape" && (!top || top.id === "stories-sheet")) root.NavBack.goBack();
    else if (free && event.key === " " && cur && cur.layer.video) el.over.querySelector(".le-pp").click();
    else if (free && (event.key === "ArrowDown" || event.key === "ArrowUp")) other(event.key === "ArrowDown" ? 1 : -1);
    else return;
    event.preventDefault();
  });
  root.addEventListener("online", function () { send_again(); pass_on(); var again = here && el && el.end.querySelector(".le-retry"); if (again) again.click(); });
  /* The phone's keyboard. An iPhone moves the page up behind it; Telegram makes the page lower, and innerHeight hears of
     that later than the page. So only two things are measured: where this screen stands and which part of it is seen. */
  var tallest = 0, widest = 0;
  function keyboard() {
    var view = root.visualViewport;
    if (!here || !el || !view) return;
    var box = el.le.getBoundingClientRect(), up = Math.max(0, Math.round(view.offsetTop - box.top)), low = Math.max(0, Math.round(box.bottom - view.offsetTop - view.height));
    if (box.width !== widest) { widest = box.width; tallest = 0; }
    tallest = Math.max(tallest, box.height);
    el.le.style.setProperty("--up", up + "px");
    el.le.style.setProperty("--kb", low + "px");
    doc.documentElement.classList.toggle("le-kb", up + low + tallest - box.height > 120);
  }
  if (root.visualViewport) ["resize", "scroll"].forEach(function (name) { root.visualViewport.addEventListener(name, keyboard); });

  /* ---------- in and out of the tab ---------- */
  function around(on) {
    here = on;
    doc.documentElement.classList.toggle("le-open", on);
    if (!on) doc.documentElement.classList.remove("le-kb");
    doc.getElementById("nav").inert = on; // under this screen
    root.courseStrip();
  }
  function enter() {
    var box = doc.getElementById("s-stories"), who = whose(), same = el && drawnFor === who && box.contains(el.le);
    if (here && same) return;
    box.classList.add("le-on");
    around(true);
    if (!root.NavBack.LAYERS.some(function (layer) { return layer.id === "stories-sheet"; }))
      root.NavBack.LAYERS.push({ id: "stories-sheet", target: function () { return here && sheet ? el[sheet] : null; }, close: function () { close(); } });
    if (!same) {
      if (el) { quiet(); cut(); }
      drawnFor = who;
      clearTimeout(resend);
      unsent = []; pull = null; turning = false;
      cards = {}; order = []; layers = {}; marks = {}; saved = {}; places = {}; ended = {}; gone = {}; news = {}; seen = {}; trail = []; spot = -1; cur = null; chosen = sheet = ""; left = gate = null;
      meet();
      build(box);
      open("", 0, true);
    } else if (el.le.classList.contains("le-none")) open("", 0, true); // perhaps there is something new by now
    else if (cur && !cur.layer.video && (el.end.hidden || root.serverNow() > cur.until || gate && gate.access !== access())) spent();
    else if (cur && el.end.hidden) play();
    root.NavBack.sync();
  }
  function leave() {
    if (!here) return;
    around(false);
    if (!el) return;
    settle();
    tell();
    close(true);
    quiet();
    cut();
    over(true);
  }

  root.HskStories = { enter: enter, leave: leave, warm: warm, top: function () { return here ? "#101a24" : ""; } };
})(typeof window === "undefined" ? null : window);
