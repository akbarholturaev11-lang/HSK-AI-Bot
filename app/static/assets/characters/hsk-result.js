/* The end of a lesson, a drill, a test or a mistakes review in the shared card
 * shell (owner-approved mock-up A, 2026-12-22): a Panda scene that fits the
 * outcome, one short headline, the session's own numbers, one main button.
 *
 * It shows what it is given. XP is the server's figure or it is not shown; a
 * record is shown only when the server names one; nothing here grades, saves,
 * unlocks or delays a button. Loaded only while the shell is on; without it the
 * previous endings are drawn.
 */
(function (global) {
"use strict";
var GROUPS = {
  record: ["record"], perfect: ["trophy", "kick"], hard: ["weights", "tea"], fast: ["flight", "skate"],
  good: ["dance", "drum", "bamboo"], calm: ["encourage"]
};
/* top, middle, pedestal edge, pedestal, headline */
var PAL = {
  gold: ["#E9A916", "#F7E2A4", "#B98207", "#F2C03F", "#725000"], indigo: ["#4357C8", "#CBD2F4", "#2E3D99", "#6676D6", "#2E3D99"],
  jade: ["#2FA06A", "#BFE6CF", "#1F7A4E", "#4DB883", "#175B3A"], blue: ["#2E86C1", "#BCDCF1", "#1F6596", "#4E9FD4", "#1D5F8C"],
  flame: ["#FF9600", "#FFD6A0", "#C96F00", "#FFAB33", "#873800"], ice: ["#3FA9E0", "#CBE9F8", "#2380B3", "#6CC2EC", "#1D5F8C"],
  violet: ["#7C5CD6", "#DAD0F6", "#5A3FB0", "#9479E2", "#4A3295"]
};
var LOOK = { trophy: "gold", kick: "indigo", dance: "jade", drum: "jade", bamboo: "jade", flight: "blue", skate: "blue", weights: "flame", tea: "ice", record: "violet", encourage: "ice" };
/* The Android app holds the same lines (strings_result.xml); tests compare them. */
var COPY = {
  uz: {
    trophy: "Xatosiz dars!", kick: "Bitta ham xato yo'q!", dance: "Zo'r ketyapsiz!", drum: "Dars tugadi!", bamboo: "Mazali dars bo'ldi!",
    flight: "Raketadek tez!", skate: "Juda epchil!", weights: "Og'ir edi, uddaladingiz!", tea: "Sabr bilan yetdingiz!", record: "{n} ketma-ket, rekord!",
    drillTrophy: "Xatosiz!", drillDrum: "Mashq tugadi!", drillBamboo: "Mazali mashq bo'ldi!", fixed: "Xatolar tuzatildi!",
    acc: ["Mukammal", "Ajoyib", "Zo'r", "Yaxshi"], time: ["Chaqqon", "Tez", "Yaxshi", "Sabrli"],
    score: "To'g'ri", claim: "XP olish", done: "Tayyor"
  },
  ru: {
    trophy: "Урок без ошибок!", kick: "Ни одной ошибки!", dance: "Отлично идёте!", drum: "Урок завершён!", bamboo: "Вкусный получился урок!",
    flight: "Быстро, как ракета!", skate: "Какая ловкость!", weights: "Было трудно, вы справились!", tea: "Терпение помогло!", record: "{n} подряд, рекорд!",
    drillTrophy: "Без ошибок!", drillDrum: "Тренировка завершена!", drillBamboo: "Вкусная тренировка!", fixed: "Ошибки исправлены!",
    acc: ["Идеально", "Отлично", "Здорово", "Хорошо"], time: ["Молния", "Быстро", "Хорошо", "Терпеливо"],
    score: "Верно", claim: "Забрать XP", done: "Готово"
  },
  tj: {
    trophy: "Дарси бехато!", kick: "Ягон хато нест!", dance: "Аъло пеш меравед!", drum: "Дарс анҷом ёфт!", bamboo: "Дарси бомазза шуд!",
    flight: "Мисли ракета тез!", skate: "Хеле чаққон!", weights: "Душвор буд, тавонистед!", tea: "Бо сабр расидед!", record: "{n} пайдарпай, рекорд!",
    drillTrophy: "Бехато!", drillDrum: "Машқ анҷом ёфт!", drillBamboo: "Машқи бомазза шуд!", fixed: "Хатоҳо ислоҳ шуданд!",
    acc: ["Бенуқсон", "Аъло", "Олӣ", "Хуб"], time: ["Чаққон", "Тез", "Хуб", "Босабр"],
    score: "Дуруст", claim: "Гирифтани XP", done: "Тайёр"
  }
};
var ICONS = {
  bolt: '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M13.5 2L5 13.5h5.6L9.5 22 19 10h-6z"/></svg>',
  aim: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.4"/><circle cx="12" cy="12" r="1" fill="currentColor"/></svg>',
  clock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="13" r="8.4"/><path d="M12 8.6V13l3 2M9.5 2h5"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4.5 12.8l4.8 4.7L19.5 7"/></svg>'
};
var STORE = "hsk_result_scenes:v1";

function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
function count(v) { v = Math.floor(Number(v)); return v > 0 ? v : 0; }
function copy(lang) { return COPY[lang] || COPY.uz; }
function percent(correct, graded) { return graded > 0 ? Math.round(Math.min(correct, graded) / graded * 100) : -1; }
function band(value, edges) { for (var i = 0; i < edges.length; i++) if (value >= edges[i]) return i; return edges.length; }
function accuracyBand(value) { return band(value, [100, 90, 70]); }
function timeBand(seconds) { return seconds <= 180 ? 0 : seconds <= 360 ? 1 : seconds <= 600 ? 2 : 3; }
function clock(seconds) { var s = count(seconds); return Math.floor(s / 60) + ":" + (s % 60 < 10 ? "0" : "") + s % 60; }

/* The first matching row wins. `seconds` is given for a lesson only. */
function group(o) {
  var graded = count(o.graded), acc = percent(count(o.correct), graded);
  if (count(o.record) > 0) return "record";
  if (graded >= 5 && acc === 100) return "perfect";
  if (graded > 0 && acc < 70) return "hard";
  if (o.seconds > 0 && timeBand(o.seconds) === 0) return "fast";
  return "good";
}
/* Within a group: one never shown on this device, else the one shown longest ago. */
function pick(name) {
  var scenes = GROUPS[name] || GROUPS.good, shown = [], fresh, scene;
  try { shown = JSON.parse(global.localStorage.getItem(STORE) || "[]"); } catch (e) {}
  if (!Array.isArray(shown)) shown = [];
  fresh = scenes.filter(function (s) { return shown.indexOf(s) < 0; });
  scene = fresh.length ? fresh[Math.floor(Math.random() * fresh.length)]
    : shown.filter(function (s) { return scenes.indexOf(s) >= 0; })[0];
  shown = shown.filter(function (s) { return s !== scene && LOOK[s]; }).concat(scene);
  try { global.localStorage.setItem(STORE, JSON.stringify(shown)); } catch (e) {}
  return scene;
}
function calm() {
  try { if (typeof global.fxOff === "function" && global.fxOff()) return true; } catch (e) {}
  try { return !!(global.matchMedia && global.matchMedia("(prefers-reduced-motion: reduce)").matches); } catch (e) { return false; }
}
function hero(scene) {
  var p = PAL[LOOK[scene]] || PAL.jade;
  return {
    vars: "--rs-a:" + p[0] + ";--rs-m:" + p[1] + ";--rs-d:" + p[2] + ";--rs-p:" + p[3] + ";--rs-k:" + p[4], calm: calm(),
    html: '<div class="rs-top" data-scene="' + scene + '" aria-hidden="true">' + (scene === "encourage" ? "" : '<div class="rs-rays"></div>') + '<div class="rs-glow"></div>'
      + (scene === "flight" ? "" : '<div class="rs-ped"></div>') + '<div class="rs-sn"></div></div>'
  };
}
/* One card: the figure, its icon and a one-word verdict. `name` says what the
   figure is to a screen reader, because the verdict alone would not. */
function card(tone, icon, value, label, name) {
  return '<div class="lu-rw rs-c rs-' + tone + '" role="img" aria-label="' + esc((name ? name + ": " : "") + value + (name && label !== name ? ", " + label : "")) + '"><small>' + esc(label) + "</small><b>" + (ICONS[icon] || "") + "<span>" + esc(value) + "</span></b></div>";
}
function cards(list) { list = list.filter(Boolean); return list.length ? '<div class="lu-rewards rs-cards">' + list.join("") + "</div>" : ""; }
function accuracyCard(c, acc, name, label) { return acc < 0 ? "" : card(acc < 70 ? "o" : "j", "aim", acc + "%", label || c.acc[accuracyBand(acc)], name); }

/* {title, done, from, total}: the parts of the HSK lesson, a line that goes on from where it was. */
function way(w) {
  var total = count(w && w.total), done = Math.min(total, count(w && w.done)), from = Math.min(done, count(w && w.from));
  if (total < 2) return "";
  return '<div class="rs-way" role="img" aria-label="' + esc((w.title ? w.title + ", " : "") + done + " / " + total) + '" data-to="' + 100 * done / total + '">'
    + "<div><span>" + esc(w.title) + "</span><b>" + done + " / " + total + '</b></div><i><u style="width:' + 100 * (calm() ? done : from) / total + '%"></u></i></div>';
}

/* o: {lang, correct, graded, seconds, xp, xpLabel, record, names:{xp,acc,time}, tile:[value,label], way} */
function lesson(o) {
  var c = copy(o.lang), scene = pick(group(o)), out = hero(scene), names = o.names || {}, acc = percent(count(o.correct), count(o.graded));
  out.scene = scene;
  out.title = c[scene].replace("{n}", count(o.record));
  out.claim = count(o.xp) > 0 ? c.claim : "";
  out.cards = cards([
    count(o.xp) > 0 ? card("g", "bolt", count(o.xp), o.xpLabel || "XP", names.xp) : "", accuracyCard(c, acc, names.acc),
    o.tile ? card("b", "", o.tile[0], o.tile[1]) : o.seconds > 0 ? card("b", "clock", clock(o.seconds), c.time[timeBand(o.seconds)], names.time) : ""
  ]);
  out.way = way(o.way);
  return out;
}

/* The line moves once the figures have landed, with the sound of a bar that fills. */
function go(root) {
  var line = root && root.querySelector(".rs-way"), fill = line && line.querySelector("u");
  if (!fill || calm() || fill.style.width === line.dataset.to + "%") return;
  global.setTimeout(function () {
    if (!fill.isConnected) return;
    fill.style.width = line.dataset.to + "%";
    if (global.momentCue) global.momentCue(line.dataset.to === "100" ? "full" : "fill");
  }, 1950);
}

/* Starts the scene inside `root`; under reduced motion it draws one still pose. */
function start(root, scene) {
  go(root);
  var host = root && root.querySelector(".rs-sn"), R = global.HSKPandaResults, P = global.HSKPandaScenes;
  if (!host || !R || !P) return false;
  return P.play(host, scene, { box: R.box, seconds: R.seconds, smooth: true, still: calm(), rest: R.rest(scene) });
}

/* .rs-top is painted from p[0] through p[1] at 66% to white: its colour `part` of the way down. */
function shade(p, part) {
  var low = part > .66, from = low ? p[1] : p[0], to = low ? "#FFFFFF" : p[1], share = low ? Math.min(1, (part - .66) / .34) : Math.max(0, part) / .66;
  return "#" + [1, 3, 5].map(function (i) {
    var a = parseInt(from.slice(i, i + 2), 16), b = parseInt(to.slice(i, i + 2), 16);
    return ("0" + Math.round(a + (b - a) * share).toString(16)).slice(-2);
  }).join("").toUpperCase();
}
/* The strip with the clock (installed iPhone app) and Telegram's header are outside this page: they go on
   with the colour at its top. The course that holds the page paints them; a page of its own does it here. */
function strip(colour) {
  try { if (global.parent !== global && global.parent.RESOURCE) { global.parent.RESOURCE.tellPracticeTop(global, colour); return; } } catch (e) {}
  try {
    var meta = global.document.querySelector('meta[name="theme-color"]'), app = global.Telegram && global.Telegram.WebApp;
    if (meta) meta.setAttribute("content", colour || "#FDF9F0");
    if (app && app.initData) app.setHeaderColor(colour || "#FDF9F0");
  } catch (e) {}
}
/* A whole ending for a practice page. o: {lang, kind: "drill"|"mistakes"|"exam"|
   "placement", correct, graded, xp, passed, title, text, percent, extra,
   buttons: [[label, run], …]} — the first button is the main one. */
function page(host, o) {
  if (!host || !global.HSKPandaResults || !global.HSKPandaScenes) return false;
  var c = copy(o.lang), exam = o.kind === "exam", failed = exam && !o.passed;
  var name = failed ? "calm" : o.kind === "placement" ? "good" : exam ? (o.percent >= 100 ? "perfect" : "good") : group({ correct: o.correct, graded: o.graded });
  var scene = pick(name), h = hero(scene), acc = exam ? count(o.percent) : percent(count(o.correct), count(o.graded));
  var title = o.title || c["drill" + scene.charAt(0).toUpperCase() + scene.slice(1)] || c[scene];
  var node = global.document.createElement("section"), old = host.querySelector(".rs-page");
  if (old) old.parentNode.removeChild(old);
  node.className = "rs rs-page" + (h.calm ? " calm" : "") + (o.extra ? " rs-long" : "");
  node.setAttribute("style", h.vars);
  node.setAttribute("role", "dialog"); node.setAttribute("aria-modal", "true"); node.setAttribute("aria-label", title);
  node.innerHTML = '<div class="rs-scroll">' + h.html + '<h2 class="rs-h" tabindex="-1">' + esc(title) + "</h2>" + (o.text ? '<p class="rs-p">' + esc(o.text) + "</p>" : "")
    + cards([
      count(o.xp) > 0 ? card("g", "bolt", "+" + count(o.xp), "XP") : "",
      count(o.graded) > 0 ? card("b", "check", count(o.correct) + "/" + count(o.graded), c.score) : "",
      o.kind === "placement" ? "" : accuracyCard(c, acc, "", failed ? c.score : "") /* no praise beside a failed test */
    ]) + (o.extra ? '<div class="rs-extra">' + o.extra + "</div>" : "") + '</div><div class="rs-foot"></div>';
  var foot = node.querySelector(".rs-foot");
  (o.buttons || []).forEach(function (b, i) {
    var button = global.document.createElement("button");
    button.type = "button"; button.className = i ? "rs-ghost" : "rs-main"; button.textContent = b[0];
    button.onclick = function () { if (node.parentNode) node.parentNode.removeChild(node); strip(""); b[1](); };
    foot.appendChild(button);
  });
  host.appendChild(node);
  start(node, scene);
  function tell() { if (node.parentNode) strip(shade(PAL[LOOK[scene]] || PAL.jade, box.scrollTop && box.scrollTop / box.firstChild.offsetHeight)); }
  var box = node.querySelector(".rs-scroll");
  box.addEventListener("scroll", tell, { passive: true });
  global.addEventListener("pagehide", function () { strip(""); });
  tell();
  try { node.querySelector(".rs-h").focus({ preventScroll: true }); } catch (e) {}
  return true;
}

global.HSKResult = { copy: copy, group: group, pick: pick, lesson: lesson, start: start, page: page, clock: clock, accuracyBand: accuracyBand, timeBand: timeBand, groups: GROUPS, looks: LOOK, palettes: PAL, locales: COPY };
})(window);
