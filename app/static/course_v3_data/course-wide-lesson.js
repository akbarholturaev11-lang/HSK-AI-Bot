/* A lesson on a wide screen: short answers in one row, and the keyboard.
 * One module for both learner web hosts, loaded from 900px on. It reads the card
 * the page has drawn and presses the page's own buttons: 1-9 an answer, Space
 * the sound, Enter the next step, Escape the way out. */
(function (root) {
  "use strict";
  var doc = root.document, flow, body, wide = root.matchMedia("(min-width:1000px),(min-width:900px) and (min-height:480px)");

  function seen(el) { return !!el && !el.disabled && el.getClientRects().length > 0 && root.getComputedStyle(el).visibility !== "hidden"; }
  function text(el) {
    return Array.prototype.map.call(el.childNodes, function (n) { return n.nodeType === 1 && n.classList.contains("k") ? "" : n.textContent; }).join("").trim();
  }
  function mark() {
    var options = Array.prototype.filter.call(body.children, function (el) { return el.classList.contains("opt"); });
    var texts = options.map(text), han = /^[\u3400-\u9fff\s，。？！]+$/;
    var zh = texts.length > 0 && texts.every(function (t) { return han.test(t) && t.length <= 4; });
    /* Four single words or three short lines fill one row; anything longer stands in two columns. */
    var row = zh || (texts.length === 4 ? texts.every(function (t) { return t && t.length <= 12 && !/\s/.test(t); })
      : texts.length === 3 && texts.every(function (t) { return t && t.length <= 32; }));
    if (row && (texts.length === 3 || texts.length === 4)) { body.dataset.row = zh ? "zh" : "text"; body.style.setProperty("--answers", texts.length); }
    else delete body.dataset.row;
    /* The card asks in full ("lǜshī qaysi ieroglif?"): the panda's line would say it twice. */
    var ask = body.querySelector(":scope>.qcard .qask");
    if (ask && /[A-Za-z\u0400-\u04ff].*[?:？：]\s*$/.test(ask.textContent)) body.dataset.asks = "1"; else delete body.dataset.asks;
    var word = body.querySelector(".nw-card .big");
    if (word) word.parentNode.style.setProperty("--n", Math.max(1, Array.from(word.textContent.trim()).length));
  }
  function button() {
    var bar = doc.getElementById("f-barbtn");
    if (seen(bar)) return bar;
    var next = body.querySelector(".gnext,.guided-card button"), cta = doc.getElementById("f-cta");
    return seen(next) ? next : seen(cta) && !cta.classList.contains("sh-off") ? cta : null;
  }
  function busy() {
    /* Any open window above the lesson keeps its own keys; closed ones wait in the page unseen. */
    return !wide.matches || !flow.classList.contains("on") || !!doc.querySelector("#sheet.on,.writeov.on,.levelup.on,.upov.on,.tour.on")
      || Array.prototype.some.call(doc.querySelectorAll("[role=dialog][aria-modal=true]"), seen);
  }
  function key(event) {
    if (event.defaultPrevented || event.repeat || event.ctrlKey || event.metaKey || event.altKey || busy()) return;
    var target = event.target, tag = target && target.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target && target.isContentEditable) return;
    var onButton = tag === "BUTTON" || tag === "A", press = null;
    if (/^[1-9]$/.test(event.key)) press = body.querySelectorAll(":scope>.opt")[Number(event.key) - 1];
    else if (event.key === " " && !onButton) press = body.querySelector(".audio,.wl-au,.au,.sh-au") || flow.querySelector("#f-coach-slot .au,#f-coach-slot .sh-au,#f-coach-slot button");
    else if (event.key === "Enter" && !onButton) press = button();
    else if (event.key === "Escape") press = flow.querySelector(".fgear");
    if (!seen(press) || press.style.pointerEvents === "none") return;
    event.preventDefault();
    press.click();
  }
  function start() {
    flow = doc.getElementById("flow");
    body = doc.getElementById("f-body");
    if (!flow || !body || root.HskWideLesson) return;
    doc.addEventListener("keydown", key);
    if (root.MutationObserver) new root.MutationObserver(mark).observe(body, { childList: true, subtree: true });
    mark();
    root.HskWideLesson = { mark: mark };
  }
  /* The page's head asks for this file: on a slow line it runs before the lesson's own markup has come. */
  if (doc.getElementById("f-body")) start(); else doc.addEventListener("DOMContentLoaded", start);
})(window);
