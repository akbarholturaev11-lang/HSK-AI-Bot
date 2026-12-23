/* The rhythm of a lesson in the shared card shell (owner-approved mock-up A,
 * 2026-12-22): a short line for every fifth correct answer in a row, a progress
 * bar that warms with the run, one quiet line when a long run breaks, one calm
 * line on a new learner's first mistake, one Panda card in the middle, and the
 * real minutes left when the learner is about to leave.
 *
 * It only counts and shows. Grading, XP, hearts and progress stay with the page,
 * and nothing here delays or locks a button. The run and the best run belong to
 * the server; it checks what a finished lesson reports.
 */
(function (global) {
"use strict";
var doc = global.document;
var BEAT_EVERY = 5, WARM = 3, HOT = 5, BURNING = 10, LONG_RUN = 5, RECORD_FROM = 10, BEAT_MS = 1200;
var CARD_SECONDS = 20, MIN_CARDS = 8;
/* The Android app holds the same lines (strings_rhythm.xml); tests compare them. */
var COPY = {
  uz: {
    beat: "{n} ketma-ket!", record: "Yangi rekord", lost: "{n} ta ketma-ket edi. Yana boshlaymiz.", calm: "Xato qilish ham o'rganish.",
    half: "Yarmi tugadi, zo'r!", left: "Yana {n} daqiqa qoldi!", stay: "Davom etish", leave: "Chiqish",
    mute: "Hozir eshita olmayman", setting: "Dars yarmida Panda"
  },
  ru: {
    beat: "{n} подряд!", record: "Новый рекорд", lost: "Было {n} подряд. Начнём снова.", calm: "Ошибаться — тоже учиться.",
    half: "Половина позади, отлично!", left: "Осталось всего {n} мин!", stay: "Продолжить", leave: "Выйти",
    mute: "Сейчас не могу слушать", setting: "Панда в середине урока"
  },
  tj: {
    beat: "{n} пайдарпай!", record: "Рекорди нав", lost: "{n} пайдарпай буд. Аз нав сар мекунем.", calm: "Хато кардан ҳам омӯзиш аст.",
    half: "Нисфаш тамом, олӣ!", left: "Ҳамагӣ {n} дақиқа монд!", stay: "Идома додан", leave: "Баромадан",
    mute: "Ҳоло гӯш карда наметавонам", setting: "Панда дар миёнаи дарс"
  }
};
/* The correct tone climbs one step with each answer of the run, five steps. */
var STEPS = 5;

function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
function count(v) { v = Math.floor(Number(v)); return v > 0 ? v : 0; }
function copy(lang) { return COPY[lang] || COPY.uz; }
function line(lang, key, n) { return copy(lang)[key].replace("{n}", n); }

/* o: {run, best, calm, half} — `half` is the number of cards, 0 for no card. */
function start(o) {
  o = o || {};
  var cards = count(o.half);
  return { run: count(o.run), best: count(o.best), longest: 0, beaten: false, calm: !!o.calm, half: cards >= MIN_CARDS ? Math.ceil(cards / 2) : 0, mute: false, times: [], card: -1, at: 0 };
}
/* One graded answer. Returns what to show: at most one beat or one extra line. */
function answer(s, ok) {
  var had = s.run, out = { run: 0, beat: 0, record: false, lost: 0, calm: false };
  if (ok) {
    s.run = out.run = had + 1;
    s.longest = Math.max(s.longest, s.run);
    out.record = !s.beaten && s.best >= RECORD_FROM && s.run > s.best;
    if (out.record) s.beaten = true;
    if (out.record || s.run % BEAT_EVERY === 0) out.beat = s.run;
    return out;
  }
  s.run = 0;
  out.calm = s.calm;
  s.calm = false;
  if (!out.calm && had >= LONG_RUN) out.lost = had;
  return out;
}
function level(run) { return run >= BURNING ? 3 : run >= HOT ? 2 : run >= WARM ? 1 : 0; }
/* The sound (hsk-cues.js) of the answer that is about to be counted. */
function sound(s, ok) {
  var run = s.run + 1;
  if (!ok) return "no";
  if (!s.beaten && s.best >= RECORD_FROM && run > s.best) return "record";
  return run % (2 * BEAT_EVERY) === 0 ? "run10" : run % BEAT_EVERY === 0 ? "run5" : "right" + Math.min(run, STEPS);
}
/* The middle card, once, when the next card is the first of the second half. */
function halfDue(s, next, total) {
  if (!s.half || next < s.half || next >= total) return false;
  s.half = 0;
  return true;
}
/* How long the learner's own cards take. A phone left on the table does not count. */
function tick(s, index, now) {
  if (index === s.card) return;
  if (s.at) s.times.push(Math.min(120, Math.max(1, (now - s.at) / 1000)));
  s.card = index; s.at = now;
}
function minutes(s, left) {
  var t = s.times.slice().sort(function (a, b) { return a - b; }), m = t.length >> 1;
  var each = !t.length ? CARD_SECONDS : t.length % 2 ? t[m] : (t[m - 1] + t[m]) / 2;
  return Math.max(1, Math.ceil(count(left) * each / 60));
}
function report(s, graded) { return { graded: count(graded), max: Math.max(s.longest, s.run), end: s.run }; }

/* ---- the screen ---- */
function heat(run) {
  var bar = doc.querySelector("#flow .fpbar"), n = level(count(run));
  if (!bar) return;
  if (n) bar.setAttribute("data-heat", n); else bar.removeAttribute("data-heat");
}
var beatTimer = 0;
function drop(selector) { var old = doc.querySelector("#f-bar " + selector); if (old) old.parentNode.removeChild(old); }
/* The bar is shared with the personal review and the scenes: nothing of ours stays in it. */
function clear() { global.clearTimeout(beatTimer); drop(".rh-beat"); drop(".rh-calm"); }
/* Draws one answer: the bar's heat, the beat above the feedback, the extra line in it. */
function show(out, lang) {
  clear();
  heat(out.run);
  var bar = doc.getElementById("f-bar"), msg = doc.getElementById("f-msg");
  if (!bar || !msg) return;
  if (out.beat) {
    var beat = doc.createElement("div");
    beat.className = "rh-beat"; beat.setAttribute("role", "status");
    beat.innerHTML = (out.record ? "<small>" + esc(copy(lang).record) + "</small>" : "") + "<b>" + esc(line(lang, "beat", out.beat)) + "</b>";
    bar.appendChild(beat);
    beatTimer = global.setTimeout(function () { drop(".rh-beat"); }, BEAT_MS);
  }
  if (out.calm) {
    var calm = doc.createElement("div");
    calm.className = "rh-calm"; calm.setAttribute("role", "status");
    calm.innerHTML = '<i class="rh-pd" aria-hidden="true"></i><span>' + esc(copy(lang).calm) + "</span>";
    bar.insertBefore(calm, msg);
    scene(calm.firstChild, "encourage", "0 0 100 110");
  }
  if (out.lost && msg.lastElementChild) {
    var note = doc.createElement("small");
    note.className = "rh-lost"; note.textContent = line(lang, "lost", out.lost);
    msg.lastElementChild.appendChild(note);
  }
}
/* A Panda scene; false while the scenes are still loading, so the caller keeps its own. */
function scene(host, name, box) {
  var R = global.HSKPandaResults, P = global.HSKPandaScenes;
  if (!host || !R || !P) return false;
  return P.play(host, name, { box: box || R.box, seconds: R.seconds, smooth: true, rest: R.rest(name) });
}
function halfHtml(lang, fallback) { return '<div class="cheer rh-half"><div class="cbub">' + esc(copy(lang).half) + '</div><div class="cpd">' + (fallback || "") + "</div></div>"; }
function quitHtml(lang, n, fallback) {
  var c = copy(lang);
  return '<div class="lex rh-quit"><div class="lex-panda" aria-hidden="true">' + (fallback || "") + "</div><h2>" + esc(line(lang, "left", n)) + '</h2><button type="button" class="scta" onclick="App.closeSheet()">' + esc(c.stay) + '</button><button type="button" class="lex-leave" onclick="App.confirmExitFlow()">' + esc(c.leave) + "</button></div>";
}

global.HSKLessonRhythm = {
  start: start, answer: answer, level: level, sound: sound, halfDue: halfDue, tick: tick, minutes: minutes, report: report,
  heat: heat, show: show, clear: clear, scene: scene, halfHtml: halfHtml, quitHtml: quitHtml, copy: copy, locales: COPY
};
})(window);
