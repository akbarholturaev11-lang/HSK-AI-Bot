/* Cards in which the learner draws, types or assembles characters inside a
 * lesson (owner-approved mock-up A, sheet 2, 2026-12-22;
 * openspec/changes/course-lesson-formats).
 *
 * `trace` leads the finger along every stroke of a new character; `recall`
 * opens with a part of a known character and the learner adds the rest. `type`
 * asks for a word on the phone's own pinyin keyboard. In these three, three
 * wrong tries are enough: the card shows the answer and goes on, nothing is
 * lost and nothing is graded. `blocks` is a listening card answered with
 * syllables, and the page grades it like any other listening card. The server
 * sends everything with the lesson plan, so nothing is fetched here.
 *
 * The page owns the lesson: this file draws one card and says how it ended.
 * The stroke check is the one the Android app has (core/hanzi/StrokeMatcher.kt),
 * a port of hanzi-writer's (MIT, desktop/licenses/LICENSE-HANZI-WRITER-MIT.txt).
 */
(function (global) {
"use strict";
var doc = global.document;
var TRIES = 3, REVEAL_MS = 620, SETTLE_MS = 260, FADE_MS = 420;
/* The Android app holds the same lines (writing_card.xml); tests compare them. */
var COPY = {
  uz: { trace: "«{word}» belgisini chizing", traceShort: "Belgini chizing", recall: "Qolgan chiziqlarni chizing", backwards: "Chiziqni boshqa uchidan boshlang",
    type: "Shu so'zni yozing", field: "Pinyin bilan yozing", noKeyboard: "Pinyin klaviaturam yo'q", latin: "Klaviaturani xitoychaga o'tkazing",
    blocks: "Nimani eshitdingiz?", slow: "Sekin" },
  ru: { trace: "Нарисуйте иероглиф: «{word}»", traceShort: "Нарисуйте иероглиф", recall: "Дорисуйте иероглиф", backwards: "Начните черту с другого конца",
    type: "Напишите это слово", field: "Пишите через пиньинь", noKeyboard: "Нет клавиатуры пиньинь", latin: "Переключите клавиатуру на китайскую",
    blocks: "Что вы услышали?", slow: "Медленно" },
  tj: { trace: "Иероглифи «{word}»-ро кашед", traceShort: "Иероглифро кашед", recall: "Хатҳои боқимондаро кашед", backwards: "Хатро аз нӯги дигар оғоз кунед",
    type: "Ин калимаро нависед", field: "Бо пинйин нависед", noKeyboard: "Клавиатураи пинйин надорам", latin: "Клавиатураро ба чинӣ гузаронед",
    blocks: "Чӣ шунидед?", slow: "Оҳиста" }
};
/* The marks a typed answer may leave out (services/pinyin_syllables.py). */
var MARKS = /[\s，。！？、；：,.?!;:“”"‘’'（）()《》…—·-]/g;
var HANZI = /[\u4e00-\u9fff]/, ONLY_HANZI = /^[\u4e00-\u9fff]+$/;
/* A longer meaning does not fit in one line above the card. */
var WORD_MAX = 18;

/* ---- is this the stroke that comes next? ---- */
var AVERAGE = 350, ENDS = 250, FRECHET = .4, SHORTEST = .35, OUTLINE = 30;
var TURNS = [Math.PI / 16, Math.PI / 32, 0, -Math.PI / 32, -Math.PI / 16];
function sub(a, b) { return [a[0] - b[0], a[1] - b[1]]; }
function size(v) { return Math.sqrt(v[0] * v[0] + v[1] * v[1]); }
function gap(a, b) { return size(sub(a, b)); }
function distinct(points) { return points.filter(function (p, i) { return !i || p[0] !== points[i - 1][0] || p[1] !== points[i - 1][1]; }); }
function edges(points) { return points.slice(1).map(function (p, i) { return sub(p, points[i]); }); }
function length(points) { return edges(points).reduce(function (sum, v) { return sum + size(v); }, 0); }
function mean(list) { return list.reduce(function (a, b) { return a + b; }, 0) / list.length; }
function cosine(a, b) { var m = size(a) * size(b); return m ? (a[0] * b[0] + a[1] * b[1]) / m : 0; }
function beyond(from, to, by) { var v = sub(to, from), n = by / size(v); return [to[0] + n * v[0], to[1] + n * v[1]]; }
function evenly(curve) {
  var step = length(curve) / (OUTLINE - 1), out = [curve[0]], at = 1;
  for (var n = 0; n < OUTLINE - 2; n++) {
    var last = out[out.length - 1], left = step;
    while (at < curve.length) {
      var d = gap(curve[at], last);
      if (d < left) { left -= d; last = curve[at++]; } else { out.push(beyond(last, curve[at], left - d)); break; }
    }
  }
  out.push(curve[curve.length - 1]);
  return out;
}
function dense(curve) {
  var out = [curve[0]];
  curve.slice(1).forEach(function (point) {
    var from = out[out.length - 1], d = gap(point, from);
    if (d <= .05) { out.push(point); return; }
    var pieces = Math.ceil(d / .05);
    for (var i = 1; i <= pieces; i++) out.push(beyond(point, from, -d / pieces * i));
  });
  return out;
}
function normal(curve) {
  if (length(curve) <= 0) return null;
  var line = evenly(curve), c = [mean(line.map(function (p) { return p[0]; })), mean(line.map(function (p) { return p[1]; }))];
  line = line.map(function (p) { return sub(p, c); });
  var a = line[0], b = line[line.length - 1], s = Math.sqrt((a[0] * a[0] + a[1] * a[1] + b[0] * b[0] + b[1] * b[1]) / 2);
  return s ? dense(line.map(function (p) { return [p[0] / s, p[1] / s]; })) : null;
}
function frechet(a, b) {
  var long = a.length >= b.length ? a : b, short = a.length >= b.length ? b : a, before = [];
  long.forEach(function (p, i) {
    var row = [];
    short.forEach(function (q, j) {
      var d = gap(p, q);
      row.push(!i && !j ? d : !j ? Math.max(before[0], d) : !i ? Math.max(row[j - 1], d) : Math.max(Math.min(before[j], before[j - 1], row[j - 1]), d));
    });
    before = row;
  });
  return before[before.length - 1];
}
function shape(points, stroke, leniency) {
  var drawn = normal(points), wanted = normal(stroke);
  if (!drawn || !wanted) return false;
  return Math.min.apply(null, TURNS.map(function (t) {
    var c = Math.cos(t), s = Math.sin(t);
    return frechet(drawn, wanted.map(function (p) { return [c * p[0] - s * p[1], s * p[0] + c * p[1]]; }));
  })) <= FRECHET * leniency;
}
function compare(points, stroke, leniency, both) {
  var average = mean(points.map(function (p) { return Math.min.apply(null, stroke.map(function (q) { return gap(p, q); })); }));
  // The character is always in sight here, so half of the free-hand distance.
  if (average > AVERAGE * .5 * leniency) return { ok: false, average: average, backwards: false };
  var lines = edges(stroke).filter(function (v) { return size(v) > 0; });
  var ok = gap(stroke[0], points[0]) <= ENDS * leniency && gap(stroke[stroke.length - 1], points[points.length - 1]) <= ENDS * leniency &&
    lines.length > 0 && mean(edges(points).map(function (v) { return Math.max.apply(null, lines.map(function (w) { return cosine(w, v); })); })) > 0 &&
    shape(points, stroke, leniency) && leniency * (length(points) + 25) / (length(stroke) + 25) >= SHORTEST;
  return { ok: ok, average: average, backwards: !ok && both && compare(points.slice().reverse(), stroke, leniency, false).ok };
}
function match(drawn, medians, index) {
  var points = distinct(drawn), target = medians[index];
  if (points.length < 2 || !target || target.length < 2) return { ok: false, backwards: false };
  var first = compare(points, target, 1, true);
  if (!first.ok) return { ok: false, backwards: first.backwards };
  var closest = first.average;
  medians.slice(index + 1).forEach(function (other) {
    var later = compare(points, other, 1, false);
    if (later.ok) closest = Math.min(closest, later.average);
  });
  if (closest >= first.average) return { ok: true, backwards: false };
  // A later stroke fits better: the learner has probably jumped ahead.
  var strict = compare(points, target, .6 * (closest + first.average) / (2 * first.average), true);
  return { ok: strict.ok, backwards: strict.backwards };
}

/* ---- the card ---- */
function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
function chars(text) { return String(text == null ? "" : text).normalize("NFC").replace(MARKS, ""); }
function valid(card) {
  if (!card || typeof card.zh !== "string") return false;
  if (card.mode === "type") return ONLY_HANZI.test(card.zh);
  if (card.mode === "blocks") {
    var bank = Array.isArray(card.blocks) ? card.blocks.map(function (b) { return b && b.zh; }) : [], left = bank.slice();
    return Array.isArray(card.answer) && card.answer.length > 1 && card.answer.join("") === chars(card.zh) && bank.length > card.answer.length &&
      bank.every(function (zh) { return typeof zh === "string" && zh.length === 1 && HANZI.test(zh); }) &&
      card.answer.every(function (zh) { var at = left.indexOf(zh); if (at >= 0) left.splice(at, 1); return at >= 0; });
  }
  var n = Array.isArray(card.strokes) ? card.strokes.length : 0;
  return !!n && (card.mode === "trace" || card.mode === "recall") && typeof card.char === "string" && card.zh.indexOf(card.char) >= 0 &&
    Array.isArray(card.medians) && card.medians.length === n && Number(card.given) >= 0 && Number(card.given) < n &&
    card.strokes.every(function (d) { return typeof d === "string" && /^[MLQCZ\d\s.,-]+$/i.test(d); }) &&
    card.medians.every(function (m) { return Array.isArray(m) && m.length > 1 && m.every(function (p) { return Array.isArray(p) && isFinite(p[0]) && isFinite(p[1]); }); });
}
function heading(card, lang, meaning) {
  var c = COPY[lang] || COPY.uz;
  if (card.mode !== "trace") return c[card.mode];
  // The first sense is enough to know which word it is.
  var word = String(meaning || "").split(/[;,(]/)[0].trim();
  return word && word.length <= WORD_MAX ? c.trace.replace("{word}", word) : c.traceShort;
}
function line(points) { return "M" + points.map(function (p) { return p.join(" "); }).join("L"); }
/* The way the stroke starts, measured far enough along to ignore its first bend. */
function start(median) {
  var from = median[0], to = median[1];
  for (var i = 1; i < median.length; i++) { to = median[i]; if (gap(from, to) >= 70) break; }
  return { at: from, turn: Math.atan2(to[1] - from[1], to[0] - from[0]) * 180 / Math.PI };
}
function lead(median, arrow) {
  var s = start(median);
  return '<path class="hw-dots" d="' + line(median) + '"/>' + (!arrow ? "" :
    '<circle class="hw-start" cx="' + s.at[0] + '" cy="' + s.at[1] + '" r="46"/><path class="hw-arrow" transform="translate(' + s.at.join(" ") + ") rotate(" + s.turn + ')" d="M-22 0H22M4 -18L22 0L4 18"/>');
}
var current = null;
function speaker(card, ctx) { return '<button type="button" class="sh-au" data-say="' + esc(card.zh) + '" aria-label="' + esc(ctx.listen) + '"><i class="ti ti-volume"></i></button>'; }
/* ctx: {body, stage, lang, meaning, listen, skip, still, cue(name), done(result), skipped(),
 *       check(ready, run), wrong, slow(zh), answer(tokens)} — the last four for `type` and `blocks`. */
function show(card, ctx) {
  stop();
  ctx.stage.innerHTML = '<h2 class="sh-ttl">' + esc(heading(card, ctx.lang, ctx.meaning)) + "</h2>";
  (card.mode === "type" ? typed : card.mode === "blocks" ? blocks : drawn)(card, ctx, COPY[ctx.lang] || COPY.uz);
}
function drawn(card, ctx, copy) {
  var trace = card.mode === "trace", total = card.strokes.length;
  var s = current = { index: Number(card.given) || 0, misses: 0, shown: 0, missed: 0, busy: false, over: false, finger: null, points: [], timer: 0 };
  var name = '<span class="hw-zh han" lang="zh">' + String(card.zh).split("").map(function (ch) { return ch === card.char ? '<i class="' + (trace ? "" : "hw-blank") + '">' + esc(ch) + "</i>" : esc(ch); }).join("") + "</span>";
  ctx.body.innerHTML = '<div class="hw" data-mode="' + card.mode + '"><div class="hw-word">' + speaker(card, ctx) + '<span class="sh-ph">' + (card.pinyin ? '<small class="sh-py">' + esc(card.pinyin) + "</small>" : "") + name + "</span></div>" +
    '<div class="hw-box" role="img" aria-label="' + esc(card.char) + '"><svg viewBox="-60 -60 1144 1144" aria-hidden="true"><path class="hw-grid" d="M512 0V1024M0 512H1024"/><g transform="translate(0 900) scale(1 -1)">' +
    card.strokes.map(function (d, i) { return '<path class="hw-s" data-i="' + i + '" d="' + esc(d) + '"/>'; }).join("") + '<g class="hw-lead"></g><path class="hw-pen"/></g></svg></div>' +
    '<div class="hw-hint" role="status"></div><button type="button" class="hw-skip">' + esc(ctx.skip) + "</button></div>";
  var box = ctx.body.querySelector(".hw-box"), art = box.querySelector("svg"), pen = box.querySelector(".hw-pen"), guide = box.querySelector(".hw-lead"), hint = ctx.body.querySelector(".hw-hint");
  var strokes = Array.prototype.slice.call(box.querySelectorAll(".hw-s"));
  function later(fn, ms) { s.timer = global.setTimeout(function () { if (current === s) fn(); }, ms); }
  function paint() {
    strokes.forEach(function (node, i) {
      node.classList.toggle("on", i < s.index);
      node.classList.toggle("now", i === s.index && trace && !s.over);
      node.classList.remove("told");
    });
    guide.innerHTML = trace && s.index < total ? lead(card.medians[s.index], true) : "";
    box.setAttribute("data-left", total - s.index);
  }
  function forward() {
    s.index++; s.misses = 0; s.busy = false; hint.textContent = "";
    paint();
    if (s.index < total) return;
    s.over = true;
    ctx.body.querySelector(".hw").classList.add("hw-done");
    var blank = ctx.body.querySelector(".hw-blank");
    if (blank) blank.className = "";
    ctx.body.querySelector(".hw-skip").disabled = true;
    later(function () { ctx.done({ shown: s.shown, missed: s.missed, drawn: total - (Number(card.given) || 0) - s.shown }); }, ctx.still ? 0 : SETTLE_MS);
  }
  /* Three tries are enough: the card writes this stroke and the lesson goes on. */
  function tell() {
    s.busy = true; s.shown++;
    guide.innerHTML = lead(card.medians[s.index], false);
    strokes[s.index].classList.add("told");
    later(forward, REVEAL_MS);
  }
  function judge(points) {
    var result = match(points, card.medians, s.index);
    if (result.ok) { pen.setAttribute("d", ""); ctx.cue("tile"); forward(); return; }
    s.misses++; s.missed++;
    pen.classList.add("off");
    hint.textContent = result.backwards ? copy.backwards : "";
    if (s.misses >= TRIES) { hint.textContent = ""; tell(); }
  }
  function spot(event) {
    var r = art.getBoundingClientRect(), k = 1144 / (r.width || 1);
    return [(event.clientX - r.left) * k - 60, 900 - ((event.clientY - r.top) * k - 60)];
  }
  box.addEventListener("pointerdown", function (event) {
    if (s.busy || s.over || s.finger !== null || event.button > 0) return;
    event.preventDefault();
    s.finger = event.pointerId; s.points = [spot(event)];
    try { box.setPointerCapture(event.pointerId); } catch (e) {}
    pen.classList.remove("off"); pen.setAttribute("d", "");
  });
  box.addEventListener("pointermove", function (event) {
    if (event.pointerId !== s.finger) return;
    s.points.push(spot(event));
    pen.setAttribute("d", line(s.points));
  });
  function lift(event, keep) {
    if (event.pointerId !== s.finger) return;
    s.finger = null;
    var points = s.points; s.points = [];
    // A touch without a line is not a try.
    if (!keep || length(points) < 30) { pen.setAttribute("d", ""); return; }
    judge(points);
  }
  box.addEventListener("pointerup", function (event) { lift(event, true); });
  box.addEventListener("pointercancel", function (event) { lift(event, false); });
  // The page scrolls, pulls to refresh and goes back on a swipe; not from here.
  ["touchstart", "touchmove"].forEach(function (type) {
    box.addEventListener(type, function (event) { event.stopPropagation(); if (event.cancelable) event.preventDefault(); }, { passive: false });
  });
  ctx.body.querySelector(".hw-skip").onclick = function () { if (s.over || current !== s) return; stop(); ctx.skipped(); };
  paint();
}
/* ---- a word on the pinyin keyboard ---- */
function typed(card, ctx, copy) {
  var s = current = { misses: 0, over: false, timer: 0, quit: null };
  ctx.body.innerHTML = '<div class="hw" data-mode="type"><div class="ht-word">' + speaker(card, ctx) + '<span class="sh-ph"><small class="sh-py" hidden>' + esc(card.pinyin) + '</small><b class="han" lang="zh">' + esc(card.zh) + "</b></span></div>" +
    '<input class="ht-in han" type="text" lang="zh-Hans" inputmode="text" enterkeyhint="done" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" maxlength="24" aria-label="' + esc(copy.type) + '" placeholder="' + esc(copy.field) + '">' +
    '<div class="hw-hint" role="status"></div><button type="button" class="hw-skip">' + esc(copy.noKeyboard) + "</button></div>";
  var input = ctx.body.querySelector(".ht-in"), hint = ctx.body.querySelector(".hw-hint"), pinyin = ctx.body.querySelector(".sh-py"), skip = ctx.body.querySelector(".hw-skip");
  var wanted = chars(card.zh);
  function ready() { if (current === s && !s.over) ctx.check(!!chars(input.value), check); }
  function end(shown) {
    s.over = true;
    input.readOnly = true; input.blur(); skip.disabled = true;
    pinyin.hidden = !card.pinyin;
    input.classList.remove("no"); input.classList.toggle("ok", !shown);
    if (shown) input.value = card.zh;
    s.quit();
    ctx.done({ shown: shown ? 1 : 0, missed: s.misses, drawn: shown ? 0 : 1 });
  }
  function check() {
    if (current !== s || s.over) return;
    var got = chars(input.value);
    if (got === wanted) { ctx.cue("tile"); end(false); return; }
    // Latin letters are a keyboard that is not switched yet, not a wrong word.
    if (!HANZI.test(got)) { hint.textContent = copy.latin; input.focus(); ready(); return; }
    s.misses++;
    if (s.misses >= TRIES) { hint.textContent = ""; end(true); return; }
    hint.textContent = ctx.wrong;
    pinyin.hidden = !card.pinyin;
    input.classList.remove("no"); void input.offsetWidth; input.classList.add("no");
    input.focus(); ready();
  }
  input.addEventListener("input", function () { hint.textContent = ""; input.classList.remove("no"); ready(); });
  input.addEventListener("keydown", function (event) {
    // Enter also picks a word in the keyboard's own list.
    if (event.key === "Enter" && !event.isComposing && event.keyCode !== 229 && chars(input.value)) { event.preventDefault(); check(); }
  });
  skip.onclick = function () { if (s.over || current !== s) return; stop(); ctx.skipped(); };
  s.quit = aboveKeyboard(input);
  ready();
}
/* A phone's keyboard covers the page's bottom without telling the layout: the
   lesson shrinks to what is really in sight, so the button stays above it. */
function aboveKeyboard(input) {
  var view = global.visualViewport, flow = input.closest(".flow");
  if (!view || !flow) return function () {};
  function fit() {
    var hidden = global.innerHeight - view.height;
    // A tap on the button takes the focus first: nothing moves under the finger
    // until the keyboard itself is gone.
    var open = hidden > 80 && (doc.activeElement === input || flow.classList.contains("ht-keys"));
    flow.classList.toggle("ht-keys", open);
    flow.style.top = open ? view.offsetTop + "px" : "";
    flow.style.bottom = open ? Math.max(0, hidden - view.offsetTop) + "px" : "";
  }
  var on = ["resize", "scroll"];
  on.forEach(function (name) { view.addEventListener(name, fit); });
  input.addEventListener("focus", fit);
  return function () {
    on.forEach(function (name) { view.removeEventListener(name, fit); });
    flow.classList.remove("ht-keys"); flow.style.top = flow.style.bottom = "";
  };
}

/* ---- what was heard, block by block ---- */
function blocks(card, ctx, copy) {
  var s = current = { over: false, timer: 0, quit: null }, bank = card.blocks, line = [];
  ctx.body.innerHTML = '<div class="hw" data-mode="blocks"><div class="hb-say">' + speaker(card, ctx) + '<button type="button" class="hb-slow">' + esc(copy.slow) + '</button></div>' +
    '<div class="hb-line" role="group" aria-label="' + esc(copy.blocks) + '"></div><div class="hb-bank"></div></div>';
  var answer = ctx.body.querySelector(".hb-line"), rest = ctx.body.querySelector(".hb-bank");
  function tile(index, at) {
    var block = bank[index], gone = at === undefined && line.indexOf(index) >= 0;
    return '<button type="button" class="tok hb' + (gone ? " ghost" : "") + '" data-b="' + index + '"' + (gone ? ' aria-hidden="true" tabindex="-1"' : "") + '><small class="sh-py">' + esc(block.pinyin) + '</small><b class="han" lang="zh">' + esc(block.zh) + "</b></button>";
  }
  function paint() {
    answer.innerHTML = line.map(tile).join("");
    rest.innerHTML = bank.map(function (_, index) { return tile(index); }).join("");
    rest.classList.toggle("sh-full", line.length === card.answer.length);
    ctx.check(line.length === card.answer.length, check);
  }
  function check() {
    if (current !== s || s.over) return;
    s.over = true;
    ctx.body.querySelector(".hw").classList.add("hb-over");
    ctx.answer(line.map(function (index) { return bank[index].zh; }));
  }
  ctx.body.querySelector(".hw").addEventListener("click", function (event) {
    var node = event.target.closest(".hb");
    if (event.target.closest(".hb-slow")) { ctx.slow(card.zh); return; }
    if (!node || s.over || current !== s || node.classList.contains("ghost")) return;
    var index = Number(node.getAttribute("data-b")), at = line.indexOf(index);
    if (at >= 0) line.splice(at, 1);
    else if (line.length < card.answer.length) line.push(index);
    else return;
    ctx.cue("tile");
    paint();
  });
  paint();
}
function stop() {
  if (current) { global.clearTimeout(current.timer); if (current.quit) current.quit(); }
  current = null;
}

global.HSKWriting = { show: show, stop: stop, match: match, valid: valid, chars: chars, heading: heading, locales: COPY, tries: TRIES, wordMax: WORD_MAX };
})(window);
