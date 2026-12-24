import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const read = name => readFileSync(new URL(`../app/static/${name}`, import.meta.url), "utf8");

for (const rate of [16000, 44100, 48000, 96000]) {
  test(`capture produces 20 ms little-endian PCM16 chunks from ${rate} Hz`, () => {
    const messages = [];
    let Capture;
    vm.runInNewContext(read("voice-live-worklet.js"), {
      sampleRate: rate,
      AudioWorkletProcessor: class { constructor() { this.port = { postMessage: message => messages.push(message) }; } },
      registerProcessor: (_, type) => { Capture = type; }
    });
    const capture = new Capture();
    const input = new Float32Array(rate / 10).fill(-0.25); // 100 ms at the device rate
    for (let offset = 0; offset < input.length; offset += 128) capture.process([[input.slice(offset, offset + 128)]]);
    // A loud sound is only sent on: the server alone decides about interrupting.
    assert.equal(messages.length, 5);
    for (const { type, data: packet } of messages) {
      assert.equal(type, "pcm");
      assert.equal(packet.byteLength, 640);
      const view = new DataView(packet);
      for (let i = 0; i < 320; i++) assert.equal(view.getInt16(i * 2, true), -8192);
    }
  });
}

/* voice-live.js with a fake socket, clock and speaker. */
function liveVoice() {
  const sockets = [], timers = [], sources = [], events = [];
  class Socket {
    constructor() { this.readyState = 0; this.bufferedAmount = 0; this.sent = []; sockets.push(this); }
    send(data) { this.sent.push(JSON.parse(data)); }
    close() { this.readyState = 3; }
    accept() { this.readyState = 1; this.onopen(); this.say({ type: "ready", input_sample_rate: 16000, output_sample_rate: 24000 }); }
    say(message) { this.onmessage({ data: JSON.stringify(message) }); }
    drop() { this.readyState = 3; this.onclose(); }
  }
  Socket.OPEN = 1;
  const window = { location: { href: "https://example.com/voice" }, navigator: { onLine: true } };
  vm.runInNewContext(read("voice-live.js"), {
    window, navigator: window.navigator, WebSocket: Socket, URL,
    atob: text => Buffer.from(text, "base64").toString("latin1"),
    setTimeout: (run, ms) => timers.push({ run, ms }), clearTimeout: id => { if (id) timers[id - 1].run = () => {}; },
  });
  const voice = window.PompLiveVoice.create({
    onstate: value => events.push(value), ontext: message => events.push(message.text),
    onturn: message => events.push(`check ${message.turn}`), onerror: code => events.push(`error ${code}`),
  });
  voice.context = {
    state: "running", currentTime: 10, destination: {}, close: async () => {},
    createBuffer: (_, length) => ({ duration: length / 24000, getChannelData: () => new Float32Array(length) }),
    createBufferSource: () => {
      const source = { playbackRate: {}, connect() {}, disconnect() {}, stop() { source.stopped = true; }, start(at) { source.at = at; } };
      sources.push(source);
      return source;
    },
  };
  return { voice, sockets, timers, sources, events };
}
const AUDIO = { type: "audio", data: Buffer.alloc(2400).toString("base64") }; // 50 ms

test("playback keeps a reserve at the start and after silence, and plays without gaps between", async () => {
  const { voice, sockets, sources } = liveVoice();
  const ready = voice.connect("session-1", "signed", null);
  sockets[0].accept();
  await ready;
  sockets[0].say(AUDIO);
  voice.context.currentTime = 10.1; // the next piece is late, but inside the reserve
  sockets[0].say(AUDIO);
  assert.ok(Math.abs(sources[0].at - 10.15) < 1e-9);
  assert.ok(Math.abs(sources[1].at - 10.2) < 1e-9);
  voice.context.currentTime = 11;
  sockets[0].say(AUDIO);
  assert.ok(Math.abs(sources[2].at - 11.15) < 1e-9);
});

test("only the server's interruption stops the reply", async () => {
  const { voice, sockets, sources, events } = liveVoice();
  const ready = voice.connect("session-1", "signed", null);
  sockets[0].accept();
  await ready;
  sockets[0].say(AUDIO);
  // A check that arrives while the next reply is spoken changes nothing else.
  sockets[0].say({ type: "turn_complete", turn: 1 });
  assert.equal(events.at(-1), "check 1");
  assert.equal(events.at(-2), "speaking");
  assert.ok(!sources[0].stopped);
  sockets[0].say({ type: "interrupted" });
  assert.ok(sources[0].stopped);
  assert.equal(events.at(-1), "listening");
});

test("a dropped call is picked up three times with the same proof, then given up", async () => {
  const { voice, sockets, timers, events } = liveVoice();
  const ready = voice.connect("session-1", "", "csrf-1");
  sockets[0].accept();
  await ready;
  for (const [attempt, wait] of [1200, 2400, 3600].entries()) {
    sockets.at(-1).drop();
    assert.equal(events.at(-1), "reconnecting");
    assert.equal(voice.sendText("你好"), false);
    assert.equal(timers.at(-1).ms, wait);
    timers.at(-1).run();
    assert.equal(sockets.length, attempt + 2);
  }
  // The old connection may still be closing on the server: that is temporary too.
  sockets[3].readyState = 1;
  sockets[3].onopen();
  assert.deepEqual(sockets[3].sent, [{ type: "auth", session_id: "session-1", csrf: "csrf-1" }]);
  sockets[3].say({ type: "error", code: "LIVE_SESSION_BUSY" });
  assert.equal(events.at(-1), "error LIVE_SESSION_BUSY");
});

test("an answered reconnect earns three new attempts; a limit ends the call at once", async () => {
  const { voice, sockets, timers, events } = liveVoice();
  const ready = voice.connect("session-1", "signed", null);
  sockets[0].accept();
  await ready;
  sockets[0].drop();
  timers.at(-1).run();
  sockets[1].accept();
  sockets[1].say({ type: "ai_text", turn: 1, text: "好！", final: true });
  sockets[1].drop();
  assert.equal(timers.at(-1).ms, 1200);
  timers.at(-1).run();
  sockets[2].accept();
  sockets[2].say({ type: "time_limit" });
  assert.equal(events.at(-1), "error time_limit");
  assert.equal(sockets.length, 3);
});

test("a first connection that fails is reported at once, without retrying", async () => {
  const { voice, sockets, events } = liveVoice();
  const ready = voice.connect("session-1", "signed", null);
  sockets[0].drop();
  await assert.rejects(ready, /live_voice_unavailable/);
  assert.equal(events.at(-1), "error live_voice_unavailable");
  assert.equal(sockets.length, 1);
});
