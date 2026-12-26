/* Lenta: a serial cartoon with its text, for the Telegram Mini App and the learner PWA.
 *
 * course-v3.html loads it only on the first visit of the tab, and only when the
 * course map says there is a series. The server decides what comes next, what is
 * open today and whether an answer is right; this file plays one part, explains
 * its words from data that came with it, and sends the end of the part once.
 * The look is the approved mock in docs/learning-retention/story-series/prototype.
 */
(function (root) {
  "use strict";
  if (!root || root.HskStories) return;
  var doc = root.document, KEEP = "hsk_v3_lenta";
  /* A part is counted by the day's limit only after this many seconds: passing by costs nothing. */
  var COUNTED_AFTER = 5, ASK_EVERY_MS = 1500, ASK_TRIES = 60;
  /* The video: without a byte for so long, it has failed; standing for so long, or twice, its light copy goes on. The next part
     is loaded when this many seconds are ready ahead; at this many bytes a millisecond the full copies come back. */
  var NO_DATA_MS = 10000, STANDS_MS = 2500, ENOUGH_AHEAD = 12, FAST = 150;
  var ICON = {
    back: '<path d="M15 5l-7 7 7 7" stroke-width="2.6"/>',
    dots: '<g fill="currentColor" stroke="none"><circle cx="12" cy="5" r="2.2"/><circle cx="12" cy="12" r="2.2"/><circle cx="12" cy="19" r="2.2"/></g>',
    play: '<path d="M6 4v16l13-8z" fill="currentColor"/>',
    stop: '<path d="M7 5v14M17 5v14" stroke-width="5"/>',
    spark: '<path d="M11 4c.6 5 2 6.4 7 7c-5 .6-6.4 2-7 7c-.6-5-2-6.4-7-7c5-.6 6.4-2 7-7zM19 3v4M17 5h4"/>',
    sound: '<path d="M15 8a5 5 0 0 1 0 8M17.7 5a9 9 0 0 1 0 14M6 15H4a1 1 0 0 1-1-1v-4a1 1 0 0 1 1-1h2l3.5-4.5A.8.8 0 0 1 11 5v14a.8.8 0 0 1-1.5.5z"/>',
    x: '<path d="M18 6L6 18M6 6l12 12"/>',
    send: '<path d="M12 19V5M5 12l7-7 7 7"/>',
    star: '<path d="M12 17.8l-6.2 3.2 1.2-6.9-5-4.9 6.9-1L12 2l3.1 6.2 6.9 1-5 4.9 1.2 6.9z"/>'
  };
  var HILLS = '<svg class="le-hills" viewBox="0 0 390 340" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><circle cx="286" cy="150" r="42" fill="#d8593f"/><path d="M0 220Q40 120 78 190Q112 96 150 200Q190 150 226 214Q270 128 312 206Q350 150 390 210V340H0Z" fill="#3a2a3c"/><path d="M0 262Q70 196 140 250Q220 206 290 256Q340 226 390 250V340H0Z" fill="#241a28"/><g fill="#1a121c"><path d="M300 262h44v78h-44zM290 262l32-22 32 22zM296 236l26-18 26 18zM304 236h36v10h-36zM302 212l20-15 20 15zM308 212h28v8h-28zM320 186h4v14h-4z"/><path d="M0 300Q90 262 190 292T390 286V340H0Z"/></g><g fill="#ffb45e"><circle cx="312" cy="280" r="2.6"/><circle cx="332" cy="280" r="2.6"/><circle cx="322" cy="252" r="2.2"/></g></svg>';

  var el = null;              // the elements of the screen, once it is drawn
  var drawnFor = "";          // the account and the language it is drawn for
  var cards = {}, order = []; // the series, in the order of the first feed
  var layers = {}, marks = {}, saved = {};
  var left = null;            // new parts left today; null: without a limit
  var cur = null;             // the part on the screen
  var chosen = "";            // its series, also while the part is still on its way
  var turn = 0;               // grows with every change of the part; an older answer is dropped
  var places = {};            // where a part was left
  var sheet = "", resume = false, returnTo = null, word = "", talk = 0;
  var frame = 0, overTimer = 0, slowTimer = 0, lightTimer = 0, waitTimer = 0, touchedAt = 0, here = false;
  var spare = null, held = ""; // the next part, whole on the device; the address of the one that plays from there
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
  function post(command, body) {
    var controller = typeof AbortController === "function" ? new AbortController() : null;
    var request = root._apiPost("/api/v3/stories/" + command, Object.assign({ language: root.LANG }, body),
      Object.assign({ headers: root.placeHeaders() }, controller ? { signal: controller.signal } : {}))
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
  function build(box) {
    box.innerHTML = '<div class="le" lang="' + (root.LANG === "tj" ? "tg" : root.LANG) + '"><h1 class="le-name">' + esc(say("nav.stories")) + '</h1><div class="le-main">'
      + '<div class="le-pic"><video playsinline webkit-playsinline preload="auto" tabindex="-1"></video><img class="le-next" alt="" hidden><i class="le-spin" aria-hidden="true"></i>'
      + '<div class="le-over">' + button("le-back", "back", common("action.back")) + button("le-dots", "dots", say("voicePage.settings"))
      + '<button type="button" class="le-pp" aria-label="' + esc(say("stories.play")) + '"><span class="le-a">' + svg("play") + '</span><span class="le-b">' + svg("stop") + "</span></button></div>"
      + '<div class="le-bar" aria-hidden="true"><i></i></div></div>'
      + '<div class="le-low">' + HILLS + '<div class="le-text"></div><div class="le-end" role="group" tabindex="-1" hidden></div></div>'
      + '<div class="le-ask"><button type="button"><i class="le-orb" aria-hidden="true"></i><span>' + esc(say("stories.ask")) + "</span>" + svg("spark") + "</button></div></div>"
      + '<div class="le-dim"></div>'
      + '<section class="le-sheet le-word" role="dialog" aria-modal="true" aria-labelledby="le-zh" tabindex="-1"><div class="le-h"><b class="le-zh" id="le-zh" lang="zh"></b><span class="le-g"><b class="le-py"></b><span class="le-st"></span></span>'
      + button("le-ib le-keep", "star", say("stories.save"), ' aria-pressed="false"') + '</div><div class="le-m"><p></p>' + button("le-ib le-say", "sound", say("listen")) + "</div>" + ask(say("stories.ask")) + "</section>"
      + '<section class="le-sheet le-ai" role="dialog" aria-modal="true" aria-labelledby="le-line" tabindex="-1"><div class="le-h"><i class="le-orb" aria-hidden="true"></i><span class="le-g"><b id="le-line" lang="zh"></b><small></small></span>'
      + button("le-ib le-x", "x", common("action.close")) + "</div>" + ask(say("stories.ask")) + "</section>"
      + '<section class="le-sheet le-set" role="dialog" aria-modal="true" aria-labelledby="le-title" tabindex="-1"><div class="le-h"><h2 id="le-title"></h2>' + button("le-ib le-x", "x", common("action.close")) + "</div>"
      + toggle("pinyin", say("stories.pinyin")) + toggle("gloss", say("stories.gloss")) + toggle("tr", say("stories.translation"))
      + '<div class="le-sw"><span id="le-speed">' + esc(say("stories.speed")) + '</span><span class="le-pick" role="group" aria-labelledby="le-speed"><button type="button" data-slow="1">0.75×</button><button type="button" data-slow="">1×</button></span></div>'
      + '<div class="le-sw"><span id="le-parts">' + esc(say("stories.part")) + '</span><span class="le-pick le-parts" role="group" aria-labelledby="le-parts"></span></div>'
      + '<button type="button" class="le-other">' + esc(say("stories.other")) + '</button><p class="le-credit"></p></section></div>';
    var q = function (selector) { return box.querySelector(selector); };
    el = { le: q(".le"), main: q(".le-main"), pic: q(".le-pic"), video: q("video"), next: q(".le-next"), over: q(".le-over"), bar: q(".le-bar i"),
      text: q(".le-text"), end: q(".le-end"), dim: q(".le-dim"), word: q(".le-word"), ai: q(".le-ai"), set: q(".le-set") };
    wire(q);
    show_look();
  }
  function show_look() {
    el.le.classList.toggle("le-nopin", !look.pinyin);
    el.le.classList.toggle("le-nogloss", !look.gloss);
    el.le.classList.toggle("le-notr", !look.tr);
    el.set.querySelectorAll("[data-look]").forEach(function (one) { one.setAttribute("aria-checked", String(!!look[one.dataset.look])); });
    el.set.querySelectorAll("[data-slow]").forEach(function (one) { one.setAttribute("aria-pressed", String(!!one.dataset.slow === !!look.slow)); });
    el.video.defaultPlaybackRate = el.video.playbackRate = look.slow ? 0.75 : 1;
  }

  /* ---------- the feed ---------- */
  function key(series, part) { return series + ":" + part; }
  function learn(answer) {
    answer.series.forEach(function (card) {
      if (!cards[card.series]) order.push(card.series);
      cards[card.series] = Object.assign(cards[card.series] || {}, card); // the part on the screen holds the same card
    });
    answer.parts.forEach(function (layer) { layers[key(layer.series, layer.part)] = layer; });
    answer.saved.forEach(function (one) { saved[one] = true; });
    answer.new.forEach(function (one) { marks[one] = "new"; });
    answer.due.forEach(function (one) { marks[one] = "due"; });
    left = answer.limit.remaining;
    var host = answer.series.length ? new URL(answer.series[0].poster, root.location.href).origin : look.host;
    if (host !== look.host) { look.host = host; keep(); }
  }
  /* The way to the media host is made while the feed is asked for: on a slow line that is a second. */
  function meet() {
    if (!look.host) return;
    var link = doc.createElement("link");
    link.rel = "preconnect"; link.href = look.host;
    doc.head.appendChild(link);
  }
  /* Opens a part: at once when it is already here, otherwise behind its picture and an empty text. */
  function open(series, part, playing) {
    var card = cards[series], number = part || card && (card.next || card.parts[0]), ready = card && layers[key(series, number)];
    chosen = series || chosen;
    if (ready) { put(ready); if (playing) play(); return; }
    var mine = clear(card);
    post("feed", series ? Object.assign({ series: series }, part ? { part: part } : {}) : {}).then(function (answer) {
      if (mine !== turn) return;
      learn(answer);
      if (!answer.parts.length) { empty(); return; }
      put(answer.parts[0]);
      if (playing) play();
    }).catch(function (error) {
      if (mine !== turn) return;
      if (error.code === "stories_closed") { root.MAP.training = null; root.renderAll(); return; }
      report("load_failed", error);
      trouble(say("stories.failed"), function () { open(series, part, true); });
    });
  }
  function clear(card) {
    leavePlace();
    cur = null;
    turn += 1;
    quiet();
    close(true);
    panel("");
    film(null);
    el.video.poster = card ? card.poster : "";
    el.bar.style.width = "0";
    shape(card);
    el.le.classList.add("le-loading");
    el.text.setAttribute("aria-busy", "true");
    el.text.innerHTML = '<span class="le-wait" role="status">' + esc(common("state.loading")) + "</span>" + '<i class="le-bone"></i><i class="le-bone"></i><i class="le-bone"></i>';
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
    el.le.classList.remove("le-loading");
    var card = cards[layer.series], place = places[key(layer.series, layer.part)] || 0;
    chosen = layer.series;
    cur = { layer: layer, card: card, line: -1, lookups: {}, begun: null, check: null, ahead: false, at: place, until: 0, light: thin(), stood: 0 };
    el.le.classList.toggle("le-shut", !layer.video);
    shape(layer);
    el.video.setAttribute("aria-label", card.title + " · " + layer.part);
    el.video.poster = layer.poster;
    film(layer);
    el.video.defaultPlaybackRate = el.video.playbackRate = look.slow ? 0.75 : 1;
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
  /* Gives the player its video: the whole one that waits on the device, otherwise the copy that fits the connection.
     Either starts with what has arrived and loads on while it plays. */
  function film(layer) {
    var old = held, whole = layer && spare && spare.key === key(layer.series, layer.part) ? spare.url : "";
    held = whole;
    if (whole) spare = null; else if (layer) drop();
    if (layer && layer.video) el.video.src = whole || (cur.light ? layer.light : layer.video);
    else el.video.removeAttribute("src");
    el.video.load();
    if (old) root.URL.revokeObjectURL(old);
    loaded();
  }
  function drop() {
    if (!spare) return;
    if (spare.url) root.URL.revokeObjectURL(spare.url); else if (spare.stop) spare.stop.abort();
    spare = null;
  }
  /* What is still on its way ahead gives the line back, and is asked for again later. */
  function yield_line() { if (spare && !spare.url) { drop(); if (cur) cur.ahead = false; } }
  /* The video stands still: its light copy goes on from the same second, and the next parts start with it. */
  function lighter() {
    if (!cur || held || cur.light || !cur.layer.light || !here || sheet) return;
    cur.light = true;
    look.light = 1; keep();
    cur.at = el.video.currentTime || cur.at;
    film(cur.layer);
    play();
  }
  /* The second up to which the video is here without a gap. */
  function ready_to() {
    var parts = el.video.buffered, at = el.video.currentTime, to = 0;
    for (var i = 0; i < parts.length; i++) if (parts.start(i) <= at + 0.3) to = Math.max(to, parts.end(i));
    return to;
  }
  function loaded() {
    var seconds = cur ? cur.layer.seconds : 0, to = seconds ? held ? seconds : ready_to() : 0;
    el.bar.parentNode.style.setProperty("--here", Math.min(100, to / (seconds || 1) * 100) + "%");
    return to >= seconds - 0.5 || to - el.video.currentTime > ENOUGH_AHEAD;
  }
  /* The picture is as high as its clip needs, so the text gets the rest of the screen. */
  function shape(one) { if (one) el.le.style.setProperty("--r", one.ratio); }
  function leavePlace() {
    if (!cur || !el) return;
    var at = el.video.ended ? 0 : el.video.currentTime || cur.at;
    places[key(cur.layer.series, cur.layer.part)] = at;
  }
  function play() {
    if (!cur || !here || sheet || !cur.layer.video || !el.video.paused) return;
    panel("");
    if (el.video.ended) el.video.currentTime = 0;
    var mine = turn, going = el.video.play();
    wait_for_picture();
    if (going) going.catch(function (error) {
      // The phone wants a tap first: the play sign stays on the picture.
      if (mine === turn && error && error.name === "NotAllowedError") { quiet(); over(true); }
    });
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
      if ((cur.stood += 1) > 1) lighter(); // the second wait of this part is enough
    }, 500);
    lightTimer = setTimeout(lighter, STANDS_MS);
    waitTimer = setTimeout(broken, NO_DATA_MS);
  }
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
    over(false);
    root.cancelAnimationFrame(frame);
    loop();
  }
  function loop() {
    if (!cur || el.video.paused) return;
    tick();
    frame = root.requestAnimationFrame(loop);
  }
  function tick() {
    var at = el.video.currentTime;
    follow(at);
    if (!cur.tried && at >= COUNTED_AFTER) { cur.tried = true; begin().catch(function () {}); }
    if (!cur.ahead && at >= COUNTED_AFTER && loaded()) ahead();
  }
  function broken() {
    if (!cur || !here || !cur.layer.video) return;
    cur.at = el.video.currentTime || cur.at;
    if (held) { film(cur.layer); play(); return; } // the copy on the device is gone: from the host
    report("load_failed", "failed", "stories_media");
    trouble(say("stories.videoFailed"), function () { film(cur.layer); play(); });
  }
  /* This part is here, so the line is free: the text, the picture and the whole video of the next one, and the
     picture a swipe brings. With data saver only the text and the pictures. */
  function ahead() {
    var card = cur.card, mine = turn, next = card.parts[card.parts.indexOf(cur.layer.part) + 1];
    cur.ahead = true;
    if (order.length > 1) new root.Image().src = beside(1).poster;
    if (!next) return;
    var known = layers[key(card.series, next)];
    (known && known.video ? Promise.resolve() : post("feed", { series: card.series, part: cur.layer.part }).then(learn)).then(function () {
      var layer = layers[key(card.series, next)];
      if (mine !== turn || !layer || !layer.video) return;
      new root.Image().src = layer.poster;
      if (!saving()) bring(layer);
    }).catch(function () {}); // the next part is asked for again when it is opened
  }
  function bring(layer) {
    drop();
    var began = Date.now(), box = spare = { key: key(layer.series, layer.part), url: "", stop: typeof AbortController === "function" ? new AbortController() : null };
    root.fetch(thin() ? layer.light : layer.video, Object.assign({ credentials: "omit" }, box.stop ? { signal: box.stop.signal } : {}))
      .then(function (answer) { if (!answer.ok) throw answer; return answer.blob(); })
      .then(function (blob) {
        if (look.light && blob.size / (Date.now() - began) >= FAST) { look.light = 0; keep(); }
        if (spare === box) box.url = root.URL.createObjectURL(blob);
      })
      .catch(function () { if (spare === box) spare = null; }); // it plays from the host then
  }
  /* Tells the server that the part has started, once. Its answer brings the question of the end. */
  function begin() {
    var part = cur;
    if (!part.begun) {
      part.begun = post("start", { series: part.layer.series, part: part.layer.part }).then(function (answer) {
        part.check = answer.check;
        if (!part.layer.video) { part.layer.video = answer.video; part.layer.light = answer.light; }
        if (answer.remaining !== null) left = answer.remaining;
        return part;
      });
      part.begun.catch(function (error) {
        if (part !== cur) return;
        part.begun = null; // no network: asked again at the end of the part; the limit: on the next visit
        if (refused(error)) { limit(error.answer); return; }
        if (error.code === "story_part_order") { layers = {}; open(part.layer.series, 0, true); }
      });
    }
    return part.begun;
  }
  /* Today's new parts are watched. The server says so itself, with what it offers. */
  function spent() {
    panel('<i class="le-spin" aria-hidden="true"></i>');
    begin().then(function (part) { if (part === cur) { put(part.layer); play(); } }).catch(function (error) {
      if (cur && !refused(error)) trouble(say("stories.failed"), spent);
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
  function seek(n) {
    cur.at = cur.layer.lines[n].at + 0.02;
    touchedAt = 0;
    if (el.video.readyState) el.video.currentTime = cur.at;
    follow(cur.at);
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
  function another() { return order.length > 1 ? act("le-alt le-to-other", say("stories.other")) : ""; }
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
    over(true);
    panel('<i class="le-spin" aria-hidden="true"></i>');
    begin().then(function () { if (part === cur) quiz(); }).catch(function (error) {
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
      box.classList.add("busy");
      chosen.classList.add("chosen");
      post("finish", { series: part.layer.series, part: part.layer.part, answer: Number(chosen.dataset.n), lookups: part.lookups }).then(function (answer) {
        part.card.next = answer.next;
        if (part.card.done.indexOf(part.layer.part) < 0) part.card.done.push(part.layer.part);
        if (part !== cur) return;
        chosen.classList.add(answer.correct ? "ok" : "no");
        box.children[answer.right].classList.add("ok");
        root.haptic(answer.correct ? "ok" : "no");
        if (answer.correct) root.momentCue("set");
        // The right answer stays long enough to be read after a mistake.
        setTimeout(function () { if (part === cur && el) more(answer.next); }, answer.correct ? 800 : 2000);
      }).catch(function (error) {
        if (part !== cur) return;
        box.classList.remove("busy");
        chosen.classList.remove("chosen");
        report("save_unconfirmed", error);
        root.toast(say("stories.answerFailed"), 2400);
      });
    };
  }
  function more(next) {
    var part = cur;
    panel("<h2>" + esc(next ? part.layer.end : part.card.parts.length > 1 ? say("stories.finished") : part.card.title) + "</h2>"
      + (next ? act("le-go", say("stories.next")) : "") + (another() || (next ? "" : act("le-to-hub", say("nav.training"))))
      + (left > 0 && (next || order.length > 1) ? "<p>" + esc(say("stories.left", { n: left })) + "</p>" : ""));
    on(".le-go", function () { open(part.layer.series, next, true); });
    on(".le-to-other", function () { other(1); });
    on(".le-to-hub", function () { root.App.show("voice"); });
    focus_end();
  }
  function limit(answer) {
    close(true);
    quiet();
    var part = cur, seen = watched();
    part.until = Date.parse(answer.reset_at) || 0;
    panel("<h2>" + esc(say("stories.limit")) + "</h2>" + (answer.reset_at ? "<p>" + esc(say("stories.tomorrow")) + "</p>" : "")
      + (answer.paywall && answer.paywall.checkout_allowed === false ? "" : act("le-pro", say("stories.pro")))
      + (seen ? act("le-alt le-again", say("stories.again")) : ""));
    on(".le-pro", function () {
      root.storyLimitPro(answer, function () { layers = {}; if (part === cur) open(part.layer.series, part.layer.part, true); });
    });
    on(".le-again", function () { delete places[key(seen[0], seen[1])]; open(seen[0], seen[1], true); });
    focus_end();
  }
  /* The last watched part, of this series first. */
  function watched() {
    return [cur.card.series].concat(order).map(function (one) {
      var done = cards[one].done;
      return done.length ? [one, done[done.length - 1]] : null;
    }).filter(Boolean)[0] || null;
  }
  function beside(step) { return cards[order[(order.indexOf(chosen) + step + order.length) % order.length]]; }
  function other(step) {
    if (order.length < 2) return;
    var card = beside(step);
    if (!calm()) {
      el.next.src = card.poster;
      el.next.hidden = false;
      el.next.className = "le-next";
      void el.next.offsetWidth;
      el.next.className = "le-next " + (step > 0 ? "up" : "down");
    }
    open(card.series, 0, true);
  }

  /* ---------- the buttons over the picture ---------- */
  function over(shown) {
    clearTimeout(overTimer);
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
  function settings() {
    var card = cards[chosen];
    if (!card) return;
    el.set.querySelector("h2").textContent = card.title;
    el.set.querySelector(".le-other").hidden = order.length < 2;
    el.set.querySelector(".le-credit").textContent = card.credit ? say("stories.source", { name: card.credit }) : "";
    el.set.querySelector(".le-parts").innerHTML = card.parts.map(function (n) {
      var may = card.done.indexOf(n) >= 0 || n === card.next || cur && cur.layer.part === n;
      return '<button type="button" data-part="' + n + '" aria-pressed="' + !!(cur && cur.layer.part === n) + '"' + (may ? "" : " disabled") + ">" + n + "</button>";
    }).join("");
    lay("set");
  }

  /* ---------- one place for every touch ---------- */
  function wire(q) {
    var video = el.video, press = null, dragged = false, mouse = false, wheeled = 0;
    video.addEventListener("playing", rolling);
    video.addEventListener("loadedmetadata", function () { if (cur && cur.at && cur.at < cur.layer.seconds - 0.5) video.currentTime = cur.at; });
    video.addEventListener("progress", function () {
      if (!cur) return;
      loaded();
      if (waitTimer) { clearTimeout(waitTimer); waitTimer = setTimeout(broken, NO_DATA_MS); } // slowly, but it comes
    });
    video.addEventListener("waiting", function () { if (cur && !video.paused && !video.ended) wait_for_picture(); });
    // The event comes late: by then the part may be going again.
    video.addEventListener("pause", function () { if (cur && video.paused && !video.ended) quiet(); });
    video.addEventListener("ended", function () { if (cur) over_end(); });
    video.addEventListener("error", function () { if (cur && video.getAttribute("src")) broken(); });
    q(".le-pp").onclick = function () { if (video.paused) play(); else { quiet(); over(true); } };
    q(".le-back").onclick = function () { root.NavBack.goBack(); };
    q(".le-dots").onclick = settings;
    q(".le-ask button").onclick = function () { if (cur) ask_line(); };
    el.dim.onclick = function () { close(); };
    [el.ai, el.set].forEach(function (one) { one.querySelector(".le-x").onclick = function () { close(); }; });
    el.next.addEventListener("animationend", function () { el.next.hidden = true; });

    /* One finger: sideways goes back (NavBack), up and down on the picture changes the series. */
    el.pic.addEventListener("pointerdown", function (event) { press = { x: event.clientX, y: event.clientY }; dragged = false; mouse = event.pointerType === "mouse"; });
    el.pic.addEventListener("pointermove", function (event) {
      if (press && Math.hypot(event.clientX - press.x, event.clientY - press.y) > 10) dragged = true;
      if (event.pointerType === "mouse" && !press) over(true);
    });
    el.pic.addEventListener("pointerup", function (event) {
      if (!press) return;
      var x = event.clientX - press.x, y = event.clientY - press.y;
      press = null;
      if (Math.abs(y) > 45 && Math.abs(y) > Math.abs(x)) other(y < 0 ? 1 : -1);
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
      el[name].querySelector("input").onfocus = function () { lift(name); };
    });
    ["word", "ai", "set"].forEach(handle);

    el.set.addEventListener("click", function (event) {
      var one = event.target.closest("button");
      if (!one) return;
      if (one.dataset.look) { look[one.dataset.look] = look[one.dataset.look] ? 0 : 1; keep(); show_look(); }
      else if ("slow" in one.dataset) { look.slow = one.dataset.slow ? 1 : 0; keep(); show_look(); }
      else if (one.dataset.part) { close(true); delete places[key(chosen, one.dataset.part)]; open(chosen, Number(one.dataset.part), true); }
      else if (one.classList.contains("le-other")) { close(true); other(1); }
    });
  }
  doc.addEventListener("visibilitychange", function () { if (here && el && doc.hidden) { resume = false; quiet(); over(true); } });
  doc.addEventListener("keydown", function (event) {
    if (!here || !el || root.NavBack.blocked()) return;
    var top = root.NavBack.top(), free = !top && !event.target.closest("button,input,.le-text");
    if (event.key === "Escape" && (!top || top.id === "stories-sheet")) root.NavBack.goBack();
    else if (free && event.key === " " && cur && cur.layer.video) el.over.querySelector(".le-pp").click();
    else if (free && (event.key === "ArrowDown" || event.key === "ArrowUp")) other(event.key === "ArrowDown" ? 1 : -1);
    else return;
    event.preventDefault();
  });
  root.addEventListener("online", function () { var again = here && el && el.end.querySelector(".le-retry"); if (again) again.click(); });
  /* The phone's keyboard covers the bottom of a fixed screen on iPhone. */
  if (root.visualViewport) ["resize", "scroll"].forEach(function (name) {
    root.visualViewport.addEventListener(name, function () {
      if (!here || !el) return;
      var view = root.visualViewport;
      el.le.style.setProperty("--kb", Math.max(0, Math.round(root.innerHeight - view.height - view.offsetTop)) + "px");
    });
  });

  /* ---------- in and out of the tab ---------- */
  function around(on) {
    here = on;
    doc.documentElement.classList.toggle("le-open", on);
    doc.getElementById("nav").inert = on; // under this screen
    root.courseStrip();
  }
  function enter() {
    var box = doc.getElementById("s-stories"), who = root.localUserScope() + ":" + root.LANG, same = el && drawnFor === who && box.contains(el.le);
    if (here && same) return;
    box.classList.add("le-on");
    around(true);
    if (!root.NavBack.LAYERS.some(function (layer) { return layer.id === "stories-sheet"; }))
      root.NavBack.LAYERS.push({ id: "stories-sheet", target: function () { return here && sheet ? el[sheet] : null; }, close: function () { close(); } });
    if (!same) {
      if (el) quiet();
      drawnFor = who;
      cards = {}; order = []; layers = {}; marks = {}; saved = {}; places = {}; cur = null; chosen = sheet = ""; left = null;
      drop();
      meet();
      build(box);
      open("", 0, true);
    } else if (cur && !cur.layer.video && (el.end.hidden || root.serverNow() > cur.until)) spent();
    else if (cur && el.end.hidden) play();
    root.NavBack.sync();
  }
  function leave() {
    if (!here) return;
    around(false);
    if (!el) return;
    close(true);
    quiet();
    yield_line();
    over(true);
  }

  root.HskStories = { enter: enter, leave: leave, top: function () { return here ? "#101a24" : ""; } };
})(typeof window === "undefined" ? null : window);
