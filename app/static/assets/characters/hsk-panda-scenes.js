/* Panda scenes: the canonical Panda (hsk-character-pack.js) with moving joints.
 *
 * One model, one look. The body, face, colours and sizes are the pack's own
 * numbers (tests/test_course_character_assets.py compares them); a scene only
 * moves joints and adds a prop. A scene is a pure function of time, so the web
 * SVG and the Android Canvas can share the same numbers.
 *
 * Presentation only: a scene never grades, rewards, plays sound or holds up a
 * button. `play` keeps the drawing alive for a few seconds and then lets it
 * rest, and draws one still pose under reduced motion.
 */
(function (global) {
"use strict";
var INK = "#29241F", FUR = "#FFFDF7", DEPTH = "#D9BE94", CREAM = "#FFF2D9", MOUTH = "#9A4036", BLUSH = "#F2B4BC";
var RED = "#E04A40", RED2 = "#B23530", GOLD = "#E9A916";

function wave(t, hz, amp, phase) { return Math.sin((t * hz + (phase || 0)) * Math.PI * 2) * amp; }
function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
function n(v) { return Math.round(v * 100) / 100; }
function blink(t, at) {
  var b = 0;
  at.forEach(function (a) { b = Math.max(b, 1 - Math.abs(t - a) / .075); });
  return clamp(b, 0, 1);
}

/* An arm from the shoulder to the paw: h = [x, y, bend]. */
function limb(x0, y0, h) {
  var x1 = h[0], y1 = h[1], b = h[2] || 0, dx = x1 - x0, dy = y1 - y0, l = Math.sqrt(dx * dx + dy * dy) || 1;
  return '<path d="M' + x0 + " " + y0 + "Q" + n((x0 + x1) / 2 - dy / l * b) + " " + n((y0 + y1) / 2 + dx / l * b) + " " + n(x1) + " " + n(y1)
    + '" fill="none" stroke="' + INK + '" stroke-width="11" stroke-linecap="round"/><circle cx="' + n(x1) + '" cy="' + n(y1) + '" r="7.6" fill="' + INK + '"/>';
}
function eyes(p) {
  return [38, 62].map(function (x, i) {
    if (p.eyes === "smile") return '<path d="M' + (x - 5) + ' 39q5-6 10 0" fill="none" stroke="#fff" stroke-width="2.7" stroke-linecap="round"/>';
    if (p.eyes === "calm") return '<path d="M' + (x - 5) + ' 38q5 4.6 10 0" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>';
    var brow = p.brow || 0, y = 30 - (p.lift || 0) - (i ? -brow : brow) * -.5;
    return '<path d="M' + (x - 4) + " " + n(y) + 'q4-2 8 0" fill="none" stroke="' + FUR + '" stroke-width="1.7" stroke-linecap="round" transform="rotate(' + n((i ? 1 : -1) * brow * 4) + " " + x + ' 30)"/>'
      + '<g transform="translate(' + x + ' 39) scale(1 ' + n(1 - (p.blink || 0) * .92) + ')"><ellipse rx="5.2" ry="6" fill="#fff"/>'
      + '<g transform="translate(' + n(p.px || 0) + " " + n(p.py || 0) + ')"><ellipse rx="3.3" ry="4.25" fill="' + INK + '"/><circle cx="-1" cy="-1.4" r="1.15" fill="#fff"/></g></g>';
  }).join("");
}
function mouth(p) {
  if (p.mouth === "open") return '<g transform="translate(50 55) scale(1 ' + n(p.jaw || 1) + ') translate(-50 -55)"><path d="M42 55Q50 57 58 55Q57 64 50 64Q43 64 42 55" fill="' + MOUTH + '"/><path d="M45.5 62Q50 57.5 54.5 62Q50 65 45.5 62" fill="#F99A8D"/></g>';
  if (p.mouth === "small") return '<path d="M46 57.5q4 3 8 0" fill="none" stroke="' + INK + '" stroke-width="2.2" stroke-linecap="round"/>';
  return '<path d="M44 57q6 5 12 0" fill="none" stroke="' + INK + '" stroke-width="2.3" stroke-linecap="round"/>';
}
function draw(p) {
  var h = p.head || {}, left = limb(35, 68, p.L || [17, 86, -3]), right = limb(65, 68, p.R || [83, 86, 3]);
  return '<ellipse cx="50" cy="104" rx="27" ry="5" fill="#211D17" opacity=".18"/><g transform="rotate(' + n(p.rot || 0) + ' 50 100)">'
    + (p.Lf ? "" : left) + (p.Rf ? "" : right)
    + '<ellipse cx="38" cy="98" rx="9" ry="6" fill="' + INK + '"/><ellipse cx="62" cy="98" rx="9" ry="6" fill="' + INK + '"/>'
    + '<path d="M31 96q-6-28 9-39h22q16 10 9 39-20 9-40 0z" fill="' + DEPTH + '" opacity=".26"/>'
    + '<path d="M28 94q-4-26 9-35h26q13 9 9 35-22 8-44 0z" fill="' + FUR + '" stroke="' + INK + '" stroke-width="3"/>'
    + '<ellipse cx="50" cy="80" rx="14" ry="10" fill="' + CREAM + '"/><ellipse cx="43" cy="71" rx="9" ry="4" fill="#fff" opacity=".72"/>' + (p.mid || "")
    + '<g transform="translate(' + n(h.x || 0) + " " + n(h.y || 0) + ") rotate(" + n(h.r || 0) + ' 50 62)"><g transform="translate(0 ' + n(p.ear || 0) + ')"><circle cx="28" cy="18" r="12" fill="' + INK + '"/><circle cx="72" cy="18" r="12" fill="' + INK + '"/></g>'
    + '<circle cx="50" cy="40" r="29" fill="' + FUR + '" stroke="' + INK + '" stroke-width="3"/><path d="M62 14q17 13 16 28-2 18-19 25 12-18 3-53z" fill="' + DEPTH + '" opacity=".26"/>'
    + '<ellipse cx="38" cy="38" rx="9" ry="12" fill="' + INK + '" transform="rotate(-12 38 38)"/><ellipse cx="62" cy="38" rx="9" ry="12" fill="' + INK + '" transform="rotate(12 62 38)"/>' + eyes(p)
    + '<ellipse cx="50" cy="53" rx="11" ry="8" fill="' + CREAM + '"/><path d="M46 49q4-3 8 0-2 4-4 4-2 0-4-4z" fill="' + INK + '"/>' + mouth(p)
    + '<ellipse cx="30" cy="50" rx="4.5" ry="3" fill="' + BLUSH + '"/><ellipse cx="70" cy="50" rx="4.5" ry="3" fill="' + BLUSH + '"/>' + (p.hat || "") + "</g>"
    + (p.front || "") + (p.Lf ? left : "") + (p.Rf ? right : "") + "</g>";
}
var HEADPHONES = '<path d="M19 37Q20 6 50 6T81 37" fill="none" stroke="#3A332C" stroke-width="5"/><path d="M23 30Q27 10 50 9.5" fill="none" stroke="#8D8172" stroke-width="1.6" stroke-linecap="round"/>'
  + '<rect x="13" y="31" width="11" height="19" rx="5.5" fill="' + RED + '" stroke="' + RED2 + '" stroke-width="1.5"/><rect x="76" y="31" width="11" height="19" rx="5.5" fill="' + RED + '" stroke="' + RED2 + '" stroke-width="1.5"/>';
function scarf(t) {
  return '<path d="M35 65q15 5 30 0l-2 7q-13 4-26 0Z" fill="' + RED + '"/><path d="M39 69q-8.4 ' + n(7.65 + wave(t, 3, 2)) + " -10.1 " + n(15.1 + wave(t, 3, 3, .2)) + 'l6.1 2.15q4.4-6.85 11.7-11.55Z" fill="' + RED2 + '"/>';
}

/* Calm poses beside a question, one per kind of card. */
var SCENES = {
  ask: function (t) {
    return draw({ rot: wave(t, .4, 1), head: { r: 7 + wave(t, .4, 2) }, px: 1.2, py: -1.6, brow: -.8, lift: 1, blink: blink(t, [1.4, 3, 5.2]), mouth: "small",
      R: [60, 63 + wave(t, .8, 1), -12], Rf: 1 });
  },
  listen: function (t) {
    var b = Math.abs(wave(t, .9, 1));
    return draw({ head: { r: wave(t, .45, 5), y: b * 1.4 }, eyes: "calm", L: [24, 46 + b * 2, 9], R: [76, 46 + b * 2, -9], Lf: 1, Rf: 1, hat: HEADPHONES });
  },
  teach: function (t) {
    var r = wave(t, .5, 3);
    return draw({ head: { r: -4 + wave(t, .5, 2) }, px: 1.4, py: -.8, blink: blink(t, [1.2, 2.8, 5]), mouth: "open", jaw: .8 + Math.abs(wave(t, 1.3, .25)), mid: scarf(t),
      R: [88, 56 + r, -6], Rf: 1, front: '<path d="M88 ' + n(56 + r) + "L108 " + n(14 + r) + '" stroke="#D9A25C" stroke-width="3.6" stroke-linecap="round"/><circle cx="108" cy="' + n(14 + r) + '" r="3.6" fill="' + RED + '"/>' });
  },
  say: function (t) {
    return draw({ head: { r: wave(t, .6, 3) }, ear: wave(t, 1.2, .5), blink: blink(t, [1.1, 2.6, 4.7]), mouth: "open", jaw: .55 + Math.abs(wave(t, 1.7, .6)),
      L: [30, 72 + wave(t, .9, 2), -10], R: [86, 58 + wave(t, .9, 3, .3), -5], Lf: 1, Rf: 1 });
  },
  write: function (t) {
    var k = wave(t, 2.2, 2);
    return draw({ head: { r: 5, y: 2 }, px: .4, py: 2, blink: blink(t, [1.6, 4]), mouth: "small", L: [33, 86, -10], R: [63 + k, 80, 10], Lf: 1, Rf: 1,
      front: '<g transform="rotate(-5 50 90)"><rect x="24" y="78" width="46" height="26" rx="3" fill="#FFF8E8" stroke="#A8782B" stroke-width="1.8"/><path d="M30 86h22M30 92h28M30 98h16" stroke="#D9C7A4" stroke-width="2" stroke-linecap="round"/></g><path d="M' + n(61 + k) + " 90L" + n(72 + k) + ' 66" stroke="' + GOLD + '" stroke-width="4.6" stroke-linecap="round"/>' });
  },
  cheer: function (t) {
    return draw({ head: { r: -6 }, eyes: "smile", R: [92, 44 + wave(t, 1.2, 2), -4] });
  }
};

function reduced() {
  try { return !!(global.matchMedia && global.matchMedia("(prefers-reduced-motion: reduce)").matches); } catch (e) { return false; }
}
function wrap(name, inner, box) {
  return '<svg class="hsk-panda-scene" data-scene="' + name + '" viewBox="' + (box || "0 0 100 110") + '" width="100%" height="100%" aria-hidden="true" focusable="false">' + inner + "</svg>";
}
function svg(name, t, box) { return SCENES[name] ? wrap(name, SCENES[name](t || 0), box) : ""; }

/* Frames differ in numbers only. Split the markup at its quotes: the even parts
   are structure, the odd parts attribute values. While the structure is the
   same, only the attributes that changed are written, nothing is parsed. */
function Player(host, name, box) {
  this.host = host; this.name = name; this.box = box; this.parts = null; this.refs = null;
}
Player.prototype.paint = function (t) {
  var next = SCENES[this.name](t).split('"'), old = this.parts, i, same = !!old && old.length === next.length;
  for (i = 0; same && i < next.length; i += 2) same = old[i] === next[i];
  if (!same) {
    this.host.innerHTML = wrap(this.name, next.join('"'), this.box);
    this.refs = [];
    var refs = this.refs;
    Array.prototype.forEach.call(this.host.firstChild.querySelectorAll("*"), function (node) {
      Array.prototype.forEach.call(node.attributes, function (attr) { refs.push(attr); });
    });
    if (refs.length !== (next.length - 1) / 2) this.refs = null; // unexpected parser: repaint whole frames
  } else {
    for (i = 1; i < next.length; i += 2) if (old[i] !== next[i]) this.refs[(i - 1) / 2].value = next[i];
  }
  this.parts = this.refs ? next : null;
};

/* Draws `name` in `host`. opts.seconds — how long it moves (default 7);
   opts.smooth — every frame; opts.still — one pose, taken at opts.rest. A host plays one scene at a time. */
var playing = typeof WeakMap === "function" ? new WeakMap() : null;
function stop(host) {
  var job = playing && playing.get(host);
  if (job) { job.dead = true; if (job.frame) global.cancelAnimationFrame(job.frame); playing.delete(host); }
}
function play(host, name, opts) {
  opts = opts || {};
  if (!host || !SCENES[name]) return false;
  stop(host);
  var player = new Player(host, name, opts.box), job = { dead: false, frame: 0 }, begun = 0, last = 0, limit = opts.seconds || 7, gap = opts.smooth ? 12 : 30;
  var calm = opts.still || reduced() || !playing || !global.requestAnimationFrame;
  player.paint(calm ? opts.rest || 0 : 0);
  if (calm) return true;
  playing.set(host, job);
  function tick(now) {
    if (job.dead) return;
    if (!host.isConnected || !host.firstChild || host.firstChild.getAttribute("data-scene") !== name) { stop(host); return; }
    if (!begun) begun = last = now;
    // 30 frames a second is enough for a calm pose and halves the work; a jump asks for more.
    if (now - last >= gap) { last = now; player.paint((now - begun) / 1000); }
    if (now - begun < limit * 1000) job.frame = global.requestAnimationFrame(tick);
    else stop(host);
  }
  job.frame = global.requestAnimationFrame(tick);
  return true;
}

/* Another file's scenes (hsk-panda-results.js), drawn by the same player. */
function add(more) { Object.keys(more).forEach(function (name) { if (!SCENES[name]) SCENES[name] = more[name]; }); }

global.HSKPandaScenes = { names: Object.keys(SCENES), svg: svg, play: play, stop: stop, add: add };
})(window);
