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
    /* No: a code that belongs to nobody. */
    no: { notes: [[0, "pluck", 233, 233, 0.16, 170], [90, "pluck", 185, 185, 0.16, 220]], buzz: [[0, 30, 160], [80, 30, 160]] }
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
  function length(cue) { return Math.max.apply(null, cue.notes.map(function (n) { return n[0] + n[5]; })); }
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
      if (!out || !cue) return stop;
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
