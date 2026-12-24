/* The sounds of the small moments: one score for the Telegram Mini App, the
 * iPhone PWA and Android (core/design/components/HskCues.kt holds the same rows;
 * tests/test_hsk_cues_contract.py compares them).
 *
 * Every sound is made here from these rows, there is no recording. The rhythm
 * (what comes when, and what the hand feels with it) follows the owner's
 * reference; the notes are ours, the five tones of the Chinese scale.
 *
 * A row is [at ms, voice, from Hz, to Hz, loudness, length ms]. The voices:
 * pluck, a struck wooden bar; thud, a falling low tone; swell, a rising one;
 * noise, a short breath around a pitch. `buzz` is [at ms, length ms, strength
 * 1-255], the vibration of the same moment.
 */
(function (root) {
  "use strict";
  if (!root || root.HSKCues) return;
  var RATE = 24000, FLOOR = 0.0001, TAIL = 60;
  var SCORE = {
    /* A finger on a choice, one step of a wheel. */
    tick: { notes: [[0, "thud", 900, 700, 0.07, 26], [0, "noise", 3000, 3000, 0.05, 14]], buzz: [[0, 10, 70]] },
    /* A time is set: the clock ticks twice and rings. */
    set: { notes: [[0, "thud", 900, 700, 0.07, 26], [120, "thud", 900, 700, 0.07, 26], [240, "pluck", 784, 784, 0.14, 240], [330, "pluck", 1047, 1047, 0.14, 420]], buzz: [[0, 15, 90], [120, 15, 90], [240, 40, 200]] },
    /* The streak flame catches while the finger lets go, then it burns: the count rolls under it at 450 ms. */
    kindle: { notes: [[0, "swell", 150, 330, 0.11, 360], [0, "noise", 700, 700, 0.04, 300]], buzz: [[0, 180, 40], [180, 170, 90]] },
    blaze: { notes: [[0, "thud", 180, 58, 0.34, 900], [0, "noise", 600, 600, 0.2, 1000], [0, "noise", 1800, 1800, 0.06, 500], [0, "pluck", 392, 392, 0.09, 700], [90, "pluck", 523, 523, 0.09, 700], [180, "pluck", 659, 659, 0.09, 700], [270, "pluck", 784, 784, 0.1, 900], [460, "thud", 900, 700, 0.05, 30], [520, "thud", 900, 700, 0.05, 30], [590, "thud", 900, 700, 0.05, 30], [670, "thud", 900, 700, 0.07, 40]], buzz: [[0, 150, 230], [150, 250, 130], [460, 12, 80], [520, 12, 80], [590, 12, 80], [670, 16, 120]] },
    /* Today joins the week. */
    today: { notes: [[0, "pluck", 784, 784, 0.12, 300], [70, "pluck", 1047, 1047, 0.13, 560]], buzz: [[0, 20, 120], [70, 25, 150]] },
    /* A right answer, one step higher with each one in a row, five steps. */
    right1: { notes: [[0, "pluck", 659, 659, 0.13, 240], [0, "noise", 3000, 3000, 0.03, 16], [58, "pluck", 880, 880, 0.14, 460]], buzz: [[0, 20, 110], [58, 25, 140]] },
    right2: { notes: [[0, "pluck", 784, 784, 0.13, 240], [0, "noise", 3000, 3000, 0.03, 16], [58, "pluck", 1047, 1047, 0.14, 470]], buzz: [[0, 20, 110], [58, 25, 140]] },
    right3: { notes: [[0, "pluck", 880, 880, 0.13, 240], [0, "noise", 3000, 3000, 0.03, 16], [58, "pluck", 1175, 1175, 0.14, 480]], buzz: [[0, 20, 125], [58, 25, 160]] },
    right4: { notes: [[0, "pluck", 1047, 1047, 0.12, 240], [0, "noise", 3000, 3000, 0.03, 16], [58, "pluck", 1319, 1319, 0.13, 490]], buzz: [[0, 20, 125], [58, 25, 160]] },
    right5: { notes: [[0, "pluck", 1175, 1175, 0.12, 240], [0, "noise", 3000, 3000, 0.03, 16], [58, "pluck", 1568, 1568, 0.13, 500]], buzz: [[0, 25, 140], [58, 30, 180]] },
    /* Every fifth in a row sparks, every tenth goes on longer, and the longest run ever rings like a gong. */
    run5: { notes: [[0, "noise", 5200, 5200, 0.05, 120], [0, "pluck", 1175, 1175, 0.12, 300], [80, "pluck", 1568, 1568, 0.12, 360], [165, "pluck", 1760, 1760, 0.12, 620]], buzz: [[0, 25, 160], [80, 25, 180], [165, 40, 220]] },
    run10: { notes: [[0, "noise", 5200, 5200, 0.06, 160], [0, "thud", 160, 80, 0.16, 420], [0, "pluck", 1175, 1175, 0.12, 300], [80, "pluck", 1568, 1568, 0.12, 330], [140, "pluck", 1760, 1760, 0.12, 330], [200, "pluck", 2093, 2093, 0.11, 360], [290, "pluck", 784, 784, 0.09, 330], [370, "pluck", 1568, 1568, 0.1, 400], [465, "pluck", 2349, 2349, 0.1, 640]], buzz: [[0, 40, 220], [80, 25, 180], [140, 25, 180], [200, 40, 220], [370, 25, 150], [465, 60, 200]] },
    record: { notes: [[0, "thud", 131, 124, 0.22, 900], [0, "noise", 900, 900, 0.06, 300], [90, "pluck", 523, 523, 0.11, 360], [165, "pluck", 659, 659, 0.11, 360], [240, "pluck", 784, 784, 0.11, 360], [315, "pluck", 1047, 1047, 0.12, 400], [400, "pluck", 1319, 1319, 0.12, 700], [400, "pluck", 1568, 1568, 0.08, 700]], buzz: [[0, 60, 230], [90, 20, 130], [165, 20, 140], [240, 20, 150], [315, 20, 160], [400, 120, 230]] },
    /* The lesson is over: the Panda is on its stage; then every figure lands with its own knock. */
    finish: { notes: [[0, "swell", 262, 523, 0.07, 260], [230, "thud", 196, 70, 0.26, 520], [230, "noise", 900, 900, 0.07, 260], [250, "pluck", 523, 523, 0.11, 520], [340, "pluck", 659, 659, 0.11, 520], [430, "pluck", 784, 784, 0.11, 520], [540, "pluck", 1047, 1047, 0.12, 920], [540, "pluck", 1319, 1319, 0.07, 920]], buzz: [[0, 200, 40], [230, 60, 220], [340, 20, 130], [430, 20, 140], [540, 60, 200]] },
    tile: { notes: [[0, "thud", 260, 130, 0.18, 150], [0, "pluck", 784, 784, 0.07, 260]], buzz: [[0, 25, 160]] },
    /* No: a code that belongs to nobody, an answer that is not right. */
    no: { notes: [[0, "pluck", 233, 233, 0.16, 170], [90, "pluck", 185, 185, 0.16, 220]], buzz: [[0, 30, 160], [80, 30, 160]] },
    /* The closed chest knocks while it is being opened; 200 ms that repeat. */
    rattle: { notes: [[0, "thud", 180, 120, 0.13, 80], [0, "noise", 1400, 1400, 0.07, 30], [100, "thud", 165, 110, 0.1, 80], [100, "noise", 1100, 1100, 0.05, 30]], buzz: [[0, 60, 40], [100, 60, 40]] },
    /* The lid flies up. */
    open: { notes: [[0, "thud", 205, 62, 0.34, 820], [0, "noise", 520, 520, 0.16, 270], [20, "noise", 2600, 2600, 0.05, 130]], buzz: [[0, 130, 230], [130, 170, 120], [300, 220, 60]] },
    /* Coins one after another, each a step higher: five for a small prize, nine for a big one. */
    pour: { notes: [[0, "pluck", 659, 659, 0.13, 370], [70, "pluck", 784, 784, 0.13, 370], [140, "pluck", 880, 880, 0.13, 370], [210, "pluck", 1047, 1047, 0.13, 410], [280, "pluck", 1319, 1319, 0.14, 780]], buzz: [[0, 30, 128], [70, 30, 102], [140, 30, 128], [210, 30, 102], [280, 40, 160]] },
    treasure: { notes: [[0, "pluck", 523, 523, 0.12, 340], [70, "pluck", 587, 587, 0.12, 340], [140, "pluck", 659, 659, 0.12, 340], [210, "pluck", 784, 784, 0.12, 340], [280, "pluck", 880, 880, 0.12, 340], [350, "pluck", 1047, 1047, 0.12, 340], [420, "pluck", 1175, 1175, 0.12, 370], [490, "pluck", 1319, 1319, 0.12, 410], [560, "pluck", 1568, 1568, 0.13, 880]], buzz: [[0, 30, 128], [70, 30, 102], [140, 30, 128], [210, 30, 102], [280, 30, 128], [350, 30, 102], [420, 30, 128], [490, 30, 102], [560, 50, 170]] },
    /* A new Panda for the widget is thrown up from its place in the row and lands on the stage at 1100 ms. */
    unlock: { notes: [[0, "swell", 262, 523, 0.06, 420], [0, "pluck", 523, 523, 0.12, 420], [68, "pluck", 659, 659, 0.12, 460], [130, "pluck", 880, 880, 0.13, 640], [1100, "thud", 160, 62, 0.3, 520], [1100, "noise", 620, 620, 0.1, 220], [1170, "pluck", 1047, 1047, 0.12, 620], [1170, "pluck", 1319, 1319, 0.08, 680], [1240, "pluck", 1568, 1568, 0.07, 640]], buzz: [[0, 40, 110], [68, 30, 130], [130, 40, 160], [1100, 90, 235], [1210, 60, 120]] },
    /* A notification knocks on the drawn phone. Only the hand feels it, as in the reference: no sound asks for permission. */
    nudge: { notes: [], buzz: [[0, 75, 230], [175, 250, 130]] },
    /* A streak freeze: thin ice. */
    ice: { notes: [[0, "noise", 5200, 5200, 0.05, 140], [0, "pluck", 1568, 1568, 0.09, 510], [90, "pluck", 2093, 2093, 0.08, 540], [180, "pluck", 1760, 1760, 0.08, 580], [280, "pluck", 2349, 2349, 0.07, 1050], [280, "noise", 6500, 6500, 0.03, 290]], buzz: [[0, 20, 90], [90, 20, 110], [180, 20, 130], [280, 60, 180]] },
    /* The month's badge: a small gong, then up the scale. */
    badge: { notes: [[0, "thud", 131, 124, 0.24, 2000], [0, "pluck", 194, 194, 0.09, 2000], [0, "pluck", 274, 274, 0.06, 1700], [0, "noise", 900, 900, 0.06, 400], [160, "pluck", 523, 523, 0.11, 410], [240, "pluck", 659, 659, 0.11, 410], [320, "pluck", 784, 784, 0.11, 440], [400, "pluck", 1047, 1047, 0.13, 1190]], buzz: [[0, 160, 230], [160, 160, 90], [400, 60, 200]] },
    /* A bar fills and stops; `full` is the same bar when it reaches its end. */
    fill: { notes: [[0, "swell", 190, 285, 0.12, 430], [445, "pluck", 523, 523, 0.1, 410]], buzz: [[0, 215, 30], [215, 215, 60], [445, 30, 153], [505, 120, 50]] },
    full: { notes: [[0, "swell", 190, 285, 0.12, 430], [445, "pluck", 784, 784, 0.14, 410], [520, "pluck", 1047, 1047, 0.14, 820]], buzz: [[0, 215, 40], [215, 215, 80], [445, 30, 255], [505, 200, 120]] },
    /* One more chest for the month. */
    gain: { notes: [[0, "pluck", 1568, 1568, 0.12, 370]], buzz: [[0, 30, 190]] },
    /* The finger throws the flame up: it gathers height for 880 ms. */
    soar: { notes: [[0, "swell", 131, 523, 0.13, 880], [0, "noise", 620, 620, 0.05, 860], [290, "swell", 196, 784, 0.05, 590]], buzz: [[0, 290, 50], [290, 430, 170]] },
    /* It lands in its new colour; the sparks around it go out one after another. */
    evolve: { notes: [[0, "thud", 196, 52, 0.35, 1150], [0, "noise", 620, 620, 0.2, 900], [0, "noise", 2400, 2400, 0.06, 520], [0, "pluck", 392, 392, 0.09, 700], [90, "pluck", 523, 523, 0.1, 700], [163, "pluck", 659, 659, 0.1, 700], [235, "pluck", 784, 784, 0.1, 760], [325, "pluck", 1047, 1047, 0.12, 1100], [325, "pluck", 1319, 1319, 0.07, 1100], [840, "pluck", 1568, 1568, 0.05, 420], [1232, "pluck", 2093, 2093, 0.04, 420], [1566, "pluck", 1760, 1760, 0.03, 390]], buzz: [[0, 110, 255], [110, 420, 140], [840, 30, 120], [1232, 30, 90], [1566, 30, 60]] },
    /* A lesson lights one of the three flames that win the streak back. */
    stoke: { notes: [[0, "thud", 220, 110, 0.2, 170], [0, "noise", 900, 900, 0.05, 120], [0, "pluck", 587, 587, 0.1, 280], [133, "pluck", 880, 880, 0.12, 505]], buzz: [[0, 50, 180], [133, 30, 150]] },
    /* The lost streak is back: the flame gathers, catches at 420 ms, and the missed days are ticked from 780 ms. */
    regain: { notes: [[0, "swell", 165, 392, 0.1, 410], [0, "noise", 700, 700, 0.04, 390], [420, "thud", 180, 60, 0.33, 900], [420, "noise", 620, 620, 0.18, 800], [420, "pluck", 523, 523, 0.1, 560], [500, "pluck", 659, 659, 0.1, 560], [580, "pluck", 784, 784, 0.1, 600], [670, "pluck", 1047, 1047, 0.12, 1010], [780, "thud", 900, 700, 0.05, 30], [942, "thud", 900, 700, 0.05, 30], [1034, "thud", 900, 700, 0.05, 30]], buzz: [[0, 410, 60], [420, 150, 240], [570, 200, 130], [780, 16, 100], [942, 16, 100], [1034, 16, 120]] },
    /* Welcome back: a breath, then the badge of the double XP lands at 780 ms. */
    twice: { notes: [[0, "noise", 1500, 1500, 0.05, 310], [0, "pluck", 523, 523, 0.09, 320], [90, "pluck", 659, 659, 0.09, 360], [780, "thud", 205, 82, 0.22, 380], [780, "pluck", 1047, 1047, 0.12, 420], [860, "pluck", 1568, 1568, 0.12, 630]], buzz: [[0, 20, 90], [90, 20, 100], [780, 60, 220], [860, 30, 140]] },
    /* A request flies away and lands. */
    ask: { notes: [[0, "pluck", 523, 523, 0.12, 270], [30, "noise", 1500, 1500, 0.05, 290], [230, "pluck", 784, 784, 0.13, 540]], buzz: [[0, 33, 140], [230, 33, 140]] },
    /* Two become friends: two steps towards each other and a spark. */
    friends: { notes: [[0, "pluck", 392, 392, 0.13, 260], [110, "pluck", 523, 523, 0.13, 260], [230, "thud", 160, 80, 0.16, 380], [230, "pluck", 659, 659, 0.13, 410], [300, "pluck", 784, 784, 0.13, 440], [370, "pluck", 1047, 1047, 0.14, 950]], buzz: [[0, 33, 138], [110, 33, 155], [230, 60, 230], [370, 30, 120]] },
    /* Somebody stands behind a code. */
    found: { notes: [[0, "pluck", 659, 659, 0.11, 310], [70, "pluck", 880, 880, 0.12, 540]], buzz: [[0, 20, 110], [70, 20, 130]] }
  };

  /* The same arithmetic as in Kotlin: loudness falls evenly to silence, noise is a fixed sequence. */
  function voice(mix, note) {
    var start = Math.round(note[0] * RATE / 1000), kind = note[1], from = note[2], to = note[3], loud = note[4];
    var size = Math.round(note[5] * RATE / 1000), attack = 0.004 * RATE, phase = 0, seed = 1, y1 = 0, y2 = 0, x1 = 0, x2 = 0;
    var w = 2 * Math.PI * from / RATE, alpha = Math.sin(w) / 2, a0 = 1 + alpha, b0 = alpha / a0, a1 = -2 * Math.cos(w) / a0, a2 = (1 - alpha) / a0;
    for (var i = 0; i < size && start + i < mix.length; i++) {
      var part = i / size, gain, value;
      if (kind === "swell") gain = loud * part * Math.min(1, (size - i) / (0.03 * RATE));
      else gain = loud * Math.min(1, i / attack) * Math.pow(FLOOR / loud, part);
      if (kind === "noise") {
        seed = (seed * 16807) % 2147483647;
        var x = seed / 1073741823.5 - 1, y = b0 * (x - x2) - a1 * y1 - a2 * y2;
        x2 = x1; x1 = x; y2 = y1; y1 = y;
        value = y * 3;
      } else {
        phase += 2 * Math.PI * from * Math.pow(to / from, part) / RATE;
        value = Math.sin(phase);
        if (kind === "pluck") value += 0.3 * Math.pow(1 - part, 6) * Math.sin(4 * phase);
        if (kind === "swell") value += 0.3 * Math.sin(2 * phase);
      }
      mix[start + i] += gain * value;
    }
  }
  function length(cue) { return cue.notes.reduce(function (end, n) { return Math.max(end, n[0] + n[5]); }, 0); }
  function render(cue, ms) {
    var mix = new Float32Array(Math.round((ms || length(cue) + TAIL) * RATE / 1000));
    cue.notes.forEach(function (note) { voice(mix, note); });
    return mix;
  }

  var ctx = null, made = {};
  function quiet() { try { return !!root.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { return false; } }
  /* A phone lets a page sound only after a touch, so the sound opens with the first one. */
  function context() {
    var Ctx = root.AudioContext || root.webkitAudioContext;
    if (!ctx && Ctx) ctx = new Ctx();
    if (ctx && ctx.state === "suspended") ctx.resume();
    return ctx;
  }
  function play(name, loopMs) {
    var stop = function () {};
    try {
      var out = context(), cue = SCORE[name];
      if (!out || !cue || !cue.notes.length) return stop;
      if (!made[name]) {
        var pcm = render(cue, loopMs), buffer = out.createBuffer(1, pcm.length, RATE);
        buffer.getChannelData(0).set(pcm);
        made[name] = buffer;
      }
      var node = out.createBufferSource();
      node.buffer = made[name];
      node.loop = !!loopMs;
      node.connect(out.destination);
      node.start();
      stop = function () { try { node.stop(); } catch (e) { /* It has ended already. */ } };
    } catch (e) { /* A phone without sound still shows the moment. */ }
    return stop;
  }
  /* Telegram and the PWA know three strengths instead of a number. */
  function buzz(name) {
    if (typeof root.haptic !== "function" || (quiet() && name === "tick")) return;
    SCORE[name].buzz.forEach(function (beat) {
      var kind = beat[2] >= 200 ? "heavy" : beat[2] >= 120 ? "med" : "light";
      if (beat[0]) root.setTimeout(function () { root.haptic(kind); }, beat[0]); else root.haptic(kind);
    });
  }
  /* Sound and vibration of one moment; `play` alone stays silent in the hand. */
  function cue(name) { if (!SCORE[name]) return; buzz(name); play(name); }
  var ticked = 0;
  /* A wheel turned fast must not rattle. */
  function tick() {
    var now = Date.now();
    if (now - ticked < 45) return;
    ticked = now;
    cue("tick");
  }

  root.HSKCues = { score: SCORE, rate: RATE, render: render, wake: context, play: play, cue: cue, tick: tick, length: length };
})(typeof window === "undefined" ? globalThis : window);
