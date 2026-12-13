"use strict";
// NXT-022: shared web microinteractions in the course page (PWA and Telegram Mini App).
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const html = fs.readFileSync(path.join(__dirname, "..", "app", "static", "course-v3.html"), "utf8");

// Press and tab colour: transform/colour only, inside the no-preference query.
const block = html.split("/* NXT-022 (both course hosts): one short press response")[1].split("}\n}")[0];
assert.ok(block.includes("@media (prefers-reduced-motion: no-preference)"), "press feedback is off under reduced motion");
assert.ok(!/animation|opacity|box-shadow/.test(block.split("*/")[1]), "press feedback only moves and recolours");
assert.ok(block.includes(".fbtn:not(:disabled):active") && block.includes("button.cta:not(:disabled):active"), "disabled actions do not react");

// Verified counter.
const src = html.split("var CHIP_SHOWN={}")[1].split("function renderCourse(){")[0];
assert.ok(/countVerifiedChips\(\);\n}/.test(html), "renderCourse ends by checking the chips");

function harness(opts) {
  const frames = [];
  const timers = [];
  let now = 1000;
  const text = { xp: { nodeType: 3, nodeValue: " 0", isConnected: true }, streak: { nodeType: 3, nodeValue: " 0", isConnected: true } };
  const ctx = {
    MAP: { progress: { xp: 100, streak: 3 } },
    SCREEN: opts.screen || "course",
    Date: { now: () => now },
    setTimeout: (fn) => { timers.push(fn); return timers.length; },
    clearTimeout: () => {},
    requestAnimationFrame: (fn) => { frames.push(fn); return frames.length; },
    matchMedia: () => ({ matches: !!opts.reduce }),
    document: {
      hidden: false,
      querySelector(sel) {
        if (sel.startsWith("#flow.on")) return ctx.__blocked ? {} : null;
        const kind = /data-progress="(\w+)"/.exec(sel)[1];
        return { querySelector: () => ({ nextSibling: text[kind] }) };
      },
    },
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext("var CHIP_SHOWN={}" + src, ctx);
  return {
    ctx, text, frames, timers,
    render(xp, streak) { ctx.MAP = { progress: { xp, streak } }; text.xp.nodeValue = " " + xp.toLocaleString("ru"); text.streak.nodeValue = " " + streak; ctx.countVerifiedChips(); },
    flush(ms) { while (frames.length) { now += ms; frames.shift()(now); } },
  };
}

{ // First paint and a drop show the value at once.
  const h = harness({});
  h.render(100, 3);
  assert.equal(h.frames.length, 0);
  h.render(90, 2);
  assert.equal(h.frames.length, 0);
  assert.equal(h.text.xp.nodeValue, " 90");
}
{ // A rise counts up from the last shown value and ends on the server value.
  const h = harness({});
  h.render(100, 3);
  h.render(130, 4);
  assert.equal(h.text.xp.nodeValue, " 100", "the count starts from the previous value");
  h.flush(50);
  assert.equal(h.text.xp.nodeValue, " 130");
  assert.equal(h.text.streak.nodeValue, " 4");
}
{ // Reduced motion: no count, real value stays.
  const h = harness({ reduce: true });
  h.render(100, 3);
  h.render(130, 4);
  assert.equal(h.frames.length, 0);
  assert.equal(h.text.xp.nodeValue, " 130");
}
{ // A covered course waits, then plays once it is in view.
  const h = harness({});
  h.render(100, 3);
  h.ctx.__blocked = true;
  h.render(130, 3);
  assert.equal(h.frames.length, 0);
  assert.equal(h.text.xp.nodeValue, " 130", "the real value stays while waiting");
  h.ctx.__blocked = false;
  h.timers.shift()();
  assert.equal(h.text.xp.nodeValue, " 100");
  h.flush(50);
  assert.equal(h.text.xp.nodeValue, " 130");
}
{ // A newer render cancels a running count.
  const h = harness({});
  h.render(100, 3);
  h.render(130, 3);
  h.render(130, 3);
  h.flush(50);
  assert.equal(h.text.xp.nodeValue, " 130");
}
console.log("web microinteractions: ok");
