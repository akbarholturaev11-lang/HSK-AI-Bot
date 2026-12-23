/* One shell for every lesson card (owner, 2026-12-22).
 *
 * The card renderers in course-v3.html stay as they are: they own content,
 * grading, audio and progress. After a card is drawn this file only moves what
 * is already on the screen into one layout: an instruction on top, the Panda
 * with the question in a speech bubble, the answers, one main button.
 *
 * It is loaded and switched on only when the server sends `card_shell`; without
 * it the page is exactly the previous one.
 */
(function (global) {
"use strict";
var doc = global.document;
var HANZI = /[\u3400-\u9fff]/;
var ZH_RUN = /^[“"«]?([\u3400-\u9fff（）()…·，。！？、；：“”]+)/;
var QUOTED = /^['‘’«“"]([\s\S]+)['’‘»”"]/;

function $(id) { return doc.getElementById(id); }
function on() { return doc.documentElement.classList.contains("hsk-shell"); }
function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
function clean(zh) { return String(zh || "").replace(/[\s，。？！、,.?!]/g, ""); }

/* ---- pinyin the lesson itself gives (never guessed) ---- */
function pinyinMap(cards) {
  var map = {};
  (function walk(o, depth) {
    if (!o || depth > 7) return;
    if (Array.isArray(o)) { o.forEach(function (x) { walk(x, depth + 1); }); return; }
    if (typeof o !== "object") return;
    var zh = typeof o.zh === "string" ? o.zh : typeof o.phrase === "string" ? o.phrase : "";
    // "nǐ hǎo → ní hǎo" explains a tone change; it is not a caption.
    if (zh && typeof o.pinyin === "string" && o.pinyin && o.pinyin.indexOf("→") < 0) { var k = clean(zh); if (!map[k]) map[k] = o.pinyin; }
    Object.keys(o).forEach(function (key) { if (o[key] && typeof o[key] === "object") walk(o[key], depth + 1); });
  })(cards, 0);
  return map;
}

/* ---- what the bubble says ---- */
function textOf(value, tr) { return typeof value === "string" ? value : (value ? tr(value) || "" : ""); }
function uzOf(value) { return value && typeof value === "object" ? String(value.uz || "") : String(value || ""); }
/* The instruction is the title, so the bubble holds only what is asked about.
   Anything that does not match the known question form is shown whole. */
function focus(card, tr, map) {
  var full = textOf(card.prompt, tr), uz = uzOf(card.prompt), m;
  switch (card.type) {
    case "meaning_guess": case "pinyin_choice":
      m = ZH_RUN.exec(uz);
      if (!m) break;
      return { zh: m[1], pinyin: card.type === "meaning_guess" ? map[clean(m[1])] || "" : "", audio: card.type === "meaning_guess" };
    case "translation_choice": case "quick_quiz":
      m = QUOTED.exec(full);
      if (m) return { text: m[1] };
      break;
    case "hanzi_choice":
      m = /^(.+?) qaysi ieroglif\?$/.exec(uz);
      if (m && !HANZI.test(m[1])) return { text: m[1], pinyinOnly: true };
  }
  return { text: full };
}
function speaker(zh) { return '<button type="button" class="sh-au" data-say="' + esc(zh) + '" aria-label="' + esc(api.listenLabel) + '"><i class="ti ti-volume"></i></button>'; }
function phrase(zh, pinyin) { return '<span class="sh-ph">' + (pinyin ? '<small class="sh-py">' + esc(pinyin) + "</small>" : "") + '<b class="han" lang="zh">' + esc(zh) + "</b></span>"; }
function sizeOf(text) { var n = 0; Array.prototype.forEach.call(String(text || ""), function (c) { n += HANZI.test(c) ? 2 : 1; }); return n > 96 ? "xl" : n > 40 ? "lg" : n > 22 ? "md" : ""; }

/* ---- layout helpers ---- */
function title(text) {
  var stage = $("f-stage");
  if (!stage) return;
  var value = String(text || "").trim().replace(/\s*[:：]$/, "");
  stage.innerHTML = value ? '<h2 class="sh-ttl">' + esc(value) + "</h2>" : "";
}
function takeTitle(body, selector) {
  var node = body.querySelector(selector), text = node ? String(node.textContent || "").trim() : "";
  if (node) node.hidden = true;
  return text;
}
function panda(host, name, opts) {
  if (!host) return;
  var motion = global.HSKCharacterMotion;
  if (motion && motion.pandaStop) motion.pandaStop(host);
  host.setAttribute("data-character", "panda");
  if (!global.HSKPandaScenes || !HSKPandaScenes.play(host, name, opts))
    if (global.HSKCharacters) host.innerHTML = HSKCharacters.render("panda", "idle");
}
function dock(show, pose, html, size) {
  var d = $("f-coach-dock"), host = $("f-coach"), slot = $("f-coach-slot"), bubble = $("f-coach-bubble");
  if (!d) return;
  d.classList.remove("beside", "question");
  d.classList.add("mute");
  if (bubble) bubble.textContent = "";
  d.classList.toggle("on", !!show);
  if (!show) { if (global.HSKPandaScenes) HSKPandaScenes.stop(host); if (host) host.innerHTML = ""; if (slot) slot.innerHTML = ""; return; }
  panda(host, pose);
  if (slot) slot.innerHTML = html ? '<div class="sh-bub ' + (size || "") + '">' + html + "</div>" : "";
}
/* Pinyin above every answer, or above none: a mixed row reads as a hint. */
function pinyinOver(nodes, texts, map) {
  if (!texts.length || !texts.every(function (t) { return HANZI.test(t) && map[clean(t)]; })) return;
  Array.prototype.forEach.call(nodes, function (node, i) {
    var small = doc.createElement("small");
    small.className = "sh-py";
    small.textContent = map[clean(texts[i])];
    node.insertBefore(small, node.firstChild);
  });
}
function answers(body) {
  Array.prototype.forEach.call(body.querySelectorAll(".opt"), function (node) {
    var letter = node.querySelector(".k"), text = String(node.textContent || "").slice(letter ? letter.textContent.length : 0).trim();
    node.classList.toggle("zh", HANZI.test(text));
    var size = sizeOf(text);
    if (size) node.classList.add("t-" + size);
  });
}
function lines(body, map) {
  var all = Array.prototype.slice.call(body.querySelectorAll(".dia .line"));
  var said = all.map(function (line) { return line.querySelector(".cloze-gap") ? "" : String((line.querySelector(".z3") || {}).textContent || ""); });
  var known = map && !body.querySelector(".dia .p3") && said.every(function (zh) { return !zh || map[clean(zh)]; });
  all.forEach(function (line, i) {
    var ava = line.querySelector(".ava"), bub = line.querySelector(".bub");
    if (!ava || !bub) return;
    var who = String(ava.textContent || "").trim(), letter = /^[A-Z]$/.test(who), blank = !!line.querySelector(".cloze-gap");
    line.classList.toggle("sh-me", i % 2 === 1);
    ava.innerHTML = '<span class="sh-face">' + (global.HSKPandaScenes ? HSKPandaScenes.svg(blank ? "ask" : i % 2 ? "cheer" : "say", .4, "14 -2 72 78") : "") + "</span>" + (letter ? '<span class="sh-abc">' + esc(who) + "</span>" : "");
    ava.setAttribute("aria-label", who);
    if (known && said[i]) { var py = doc.createElement("div"); py.className = "p3 sh-py"; py.textContent = map[clean(said[i])]; bub.insertBefore(py, bub.firstChild); }
    if (!letter && who) { var name = doc.createElement("div"); name.className = "sh-who"; name.textContent = who; bub.insertBefore(name, bub.firstChild); }
  });
}

/* ---- one card ---- */
function arrange(card, ctx) {
  var body = $("f-body"), flow = $("flow");
  if (!body || !flow || !card) return;
  var tr = ctx.tr, map = ctx.pinyin || {}, t = card.type;
  api.listenLabel = ctx.listenLabel || "";
  body.className = body.className.replace(/\bsh-[a-z]+\b/g, "").trim();
  flow.classList.toggle("sh-mic", body.classList.contains("has-lesson-pron"));
  var chip = body.querySelector(".mix-badge");
  var qq = takeTitle(body, ".qq");
  if (card._repairSpacer || card._guided) {
    title(takeTitle(body, ".foundation-step"));
    dock(false);
    answers(body);
  } else if (t === "active_word" || t === "_word_flash") {
    title(takeTitle(body, ".nw-label"));
    dock(false);
    word(body);
  } else if (t === "_grammar" || t === "_basics") {
    title(grammarTitle(card.g || card, tr, takeTitle(body, ".gtitle")));
    dock(false);
    var teacher = body.querySelector(".teach-pd");
    if (teacher) panda(teacher, "teach");
  } else if (t === "pronunciation" || t === "speak") {
    title(qq); dock(false);
    var voice = body.querySelector(".lesson-pron-character");
    if (voice) panda(voice, "say");
  } else if (t === "_picture_review") {
    title(qq); dock(false);
  } else if (t === "_dialogue") {
    title(takeTitle(body, ".scene")); dock(false); lines(body, map);
  } else if (t === "dialog_context" || t === "dialog_cloze") {
    title(qq); dock(false); lines(body, map); answers(body);
    pinyinOver(body.querySelectorAll(".opt"), optionTexts(card, tr), map);
  } else if (t === "sentence_builder" || t === "builder") {
    title(ctx.buildTitle || qq);
    dock(true, "write", "<span>" + esc(qq) + "</span>", sizeOf(qq));
  } else if (t === "reverse_builder") {
    title(qq);
    var said = body.querySelector(".teach");
    if (said) said.hidden = true;
    dock(true, "say", speaker(card.zh) + phrase(card.zh, card.pinyin), sizeOf(card.zh));
  } else if (t === "match_pairs") {
    title(qq); dock(false);
    pairs(body, card, map);
  } else if (t === "_cheer") {
    title(""); dock(false);
    panda(body.querySelector(".cheer .cpd"), "cheer");
  } else if (t === "_adaptive" || t === "_probe") {
    asked(body, card, qq);
  } else if (body.querySelector(".opt")) {
    choice(body, card, ctx, qq, map);
  } else {
    title(qq || takeTitle(body, ".foundation-hero h2") || ctx.stageLabel);
    dock(false);
  }
  // «Tekshirish» belongs to the sentence cards; every other card continues.
  var cta = $("f-cta");
  if (cta && ctx.contLabel && !cta.hasAttribute("data-sh-check")) cta.innerHTML = esc(ctx.contLabel);
  if (chip) { chip.classList.add("sh-chip"); $("f-stage").insertBefore(chip, $("f-stage").firstChild); }
  body.scrollTop = 0;
}
/* `title_zh` often repeats the title in Uzbek ("吗 — so'roq gapi"). Keep its
   hanzi, and only when the learner's own title does not carry them already. */
function grammarTitle(g, tr, both) {
  var own = textOf(g.title, tr), zh = ZH_RUN.exec(String(g.title_zh || ""));
  if (!own || !zh) return own || both;
  return clean(own).indexOf(clean(zh[1])) >= 0 ? own : zh[1] + " " + own;
}
function optionTexts(card, tr) { return (card.options || []).map(function (o) { return textOf(o, tr); }); }
function choice(body, card, ctx, qq, map) {
  var q = body.querySelector(".qcard"), t = card.type, html = "", size = "", pose = "ask", heading = qq;
  answers(body);
  if (t === "listening_choice" || t === "listen_choice" || t === "_word_listen") {
    pose = "listen";
    var gap = q && q.querySelector(".gap"), zh = card.audio_text || (card.word && card.word.zh) || "";
    html = speaker(zh) + (gap ? '<span class="sh-gap han">' + gap.innerHTML + "</span>" : "");
  } else if (t === "gap_fill") {
    heading = qq || textOf(card.prompt, ctx.tr);
    var line = q && q.querySelector(".gap");
    if (line) { html = '<span class="sh-gap han">' + line.innerHTML + "</span>"; size = sizeOf(line.textContent); }
    pinyinOver(body.querySelectorAll(".opt"), optionTexts(card, ctx.tr), map);
  } else if (card.review_mix && card.review_word) {
    var rw = card.review_word, meaning = t === "translation_choice" ? ctx.tr(rw.meaning) : "";
    html = meaning ? "<span>" + esc(meaning) + "</span>" : rw.zh ? speaker(rw.zh) + phrase(rw.zh, rw.pinyin) : "";
    size = sizeOf(meaning || rw.zh);
  } else if (t === "_word_pick_meaning" || t === "_word_pick_hanzi") {
    var w = card.word || {};
    html = t === "_word_pick_meaning" ? speaker(w.zh) + phrase(w.zh, w.pinyin) : "<span>" + esc(ctx.tr(w.meaning)) + "</span>";
  } else if (t === "choice" && card.example) {
    html = speaker(card.example.zh) + phrase(card.example.zh, card.example.pinyin);
    size = sizeOf(card.example.zh);
  } else {
    var f = focus(card, ctx.tr, map);
    html = f.zh ? (f.audio ? speaker(f.zh) : "") + phrase(f.zh, f.pinyin) : f.text ? "<span" + (HANZI.test(f.text) ? ' class="han"' : "") + ">" + esc(f.text) + "</span>" : "";
    size = sizeOf(f.zh || f.text);
    if (card.sentence) { html += '<span class="sh-gap han">' + (q && q.querySelector(".gap") ? q.querySelector(".gap").innerHTML : "") + "</span>"; size = sizeOf((f.zh || f.text || "") + card.sentence); }
    // A tone question is answered by the tone mark itself.
    if (t === "quick_quiz" && !/\d-ton/.test(uzOf(card.prompt))) pinyinOver(body.querySelectorAll(".opt"), optionTexts(card, ctx.tr), map);
  }
  title(heading || ctx.stageLabel);
  if (q) q.hidden = !!html;
  dock(true, pose, html, size);
}
/* A server question with its own fields: personal review and the word probe. */
function asked(body, card, qq) {
  var q = body.querySelector(".qcard"), zh = card.sentence || "", html = "", gap = zh.indexOf("____") >= 0;
  answers(body);
  if (card.audio_text) html += speaker(card.audio_text);
  if (zh) html += gap ? '<span class="sh-gap han">' + esc(zh).replace("____", "<u>?</u>") + "</span>" : phrase(zh, card.pinyin);
  else if (card.pinyin) html += "<span>" + esc(card.pinyin) + "</span>";
  title(qq);
  if (card.note) { var note = doc.createElement("div"); note.className = "mix-badge sh-chip"; note.innerHTML = '<i class="ti ti-history"></i>' + esc(card.note); $("f-stage").insertBefore(note, $("f-stage").firstChild); }
  if (q) q.hidden = !!html;
  dock(!!html || !!body.querySelector(".opt,.tokens"), body.querySelector(".tokens") ? "write" : card.audio_text ? "listen" : "ask", html, sizeOf(zh));
}
function pairs(body, card, map) {
  var left = (card.pairs || []).map(function (p) { return p[0]; });
  pinyinOver(body.querySelectorAll("#mL .pcell"), left, map);
  Array.prototype.forEach.call(body.querySelectorAll(".pcell"), function (node) {
    var size = sizeOf(node.textContent);
    if (size) node.classList.add("t-" + size);
  });
}
/* The new word: pinyin, hanzi and meaning in one card, the Panda below it. */
function word(body) {
  var info = body.querySelector(".nw-info"), nw = body.querySelector(".nw"), big = body.querySelector(".nw-card");
  if (!info || !nw || !big) return;
  body.classList.add("sh-word");
  var length = String((big.querySelector(".big") || big).textContent || "").trim().length;
  if (length > 2) big.classList.add(length > 7 ? "w-xl" : length > 4 ? "w-lg" : "w-md");
  var row = info.querySelector(".pyrow");
  if (row) info.insertBefore(row, info.firstChild);
  info.insertBefore(big, row ? row.nextSibling : info.firstChild);
  nw.hidden = true;
  var peek = doc.createElement("div");
  peek.className = "sh-peek hsk-character-stage";
  peek.setAttribute("aria-hidden", "true");
  body.appendChild(peek);
  panda(peek, "teach", { box: "-6 -4 124 112" });
}

/* The main button never leaves its place. A card that hides it until an answer
   gets a quiet, disabled one instead. */
var watching = null;
function button() {
  var cta = $("f-cta");
  if (!cta || watching || !global.MutationObserver) return;
  var sync = function () {
    if (!on()) return;
    var off = cta.style.display === "none";
    if (cta.classList.contains("sh-off") !== off) cta.classList.toggle("sh-off", off);
    if (off && !cta.disabled) { cta.disabled = true; cta.setAttribute("data-sh-off", ""); }
    if (!off && cta.hasAttribute("data-sh-off")) { cta.disabled = false; cta.removeAttribute("data-sh-off"); }
  };
  watching = new MutationObserver(sync);
  watching.observe(cta, { attributes: true, attributeFilter: ["style"] });
  sync();
  // The answer panel covers the button's place; the answers stay scrollable.
  var bar = $("f-bar"), flow = $("flow");
  if (bar && flow) new MutationObserver(function () { flow.classList.toggle("sh-bar", on() && bar.classList.contains("show")); }).observe(bar, { attributes: true, attributeFilter: ["class"] });
}
/* Sentence cards are graded by the main button, not by the last tile. The
   learner fills every place first, so the graded answer keeps its shape. */
function checkable(ready, label, check) {
  var cta = $("f-cta");
  if (!cta) return;
  if (!cta.hasAttribute("data-sh-check")) { cta.setAttribute("data-sh-check", ""); cta.innerHTML = esc(label); }
  cta.style.display = ready ? "flex" : "none";
  var bank = $("bld-bank") || $("foundation-bank");
  if (bank) bank.classList.toggle("sh-full", !!ready);
  if (ready) cta.onclick = function () { release(); check(); };
}
var restore = null;
function release() {
  var cta = $("f-cta");
  if (cta && cta.hasAttribute("data-sh-check")) { cta.removeAttribute("data-sh-check"); cta.onclick = restore; cta.style.display = "none"; }
}
function before(next) {
  restore = next;
  var cta = $("f-cta"), flow = $("flow");
  if (flow) flow.classList.remove("sh-mic");
  if (cta && cta.hasAttribute("data-sh-check")) { cta.removeAttribute("data-sh-check"); cta.onclick = next; }
  button();
}
function react(ok) {
  var host = $("f-coach"), d = $("f-coach-dock"), motion = global.HSKCharacterMotion;
  if (!host || !d || !d.classList.contains("on")) return false;
  if (global.HSKPandaScenes) HSKPandaScenes.stop(host);
  return !!(motion && motion.pandaScene && motion.pandaScene(host, { kind: ok ? "correct" : "wrong", reset: true }));
}
function set(value) {
  doc.documentElement.classList.toggle("hsk-shell", !!value);
  if (value) button();
}
doc.addEventListener("click", function (event) {
  var node = event.target && event.target.closest ? event.target.closest(".sh-au[data-say]") : null;
  if (node && typeof global.speak === "function") global.speak(node.getAttribute("data-say"));
});

var api = {
  version: 2, listenLabel: "", on: on, set: set, arrange: arrange, before: before, checkable: checkable, react: react,
  pinyinMap: pinyinMap, focus: focus, dock: dock, title: title, panda: panda, answers: answers, sizeOf: sizeOf
};
global.HSKLessonShell = api;
})(window);
