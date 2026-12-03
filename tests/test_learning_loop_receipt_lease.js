const assert = require('node:assert/strict');
const test = require('node:test');
const createLease = require('../app/static/course_v3_data/learning-loop-receipt-lease.js');

function fixture() {
  const clock = { mono: 1000, wall: 100000 };
  function target() {
    const listeners = new Map();
    return {
      addEventListener(event, callback) { listeners.set(event, callback); },
      removeEventListener(event) { listeners.delete(event); },
      emit(event) { listeners.get(event)?.(); }
    };
  }
  const scope = Object.assign(target(), { navigator: { onLine: true }, document: Object.assign(target(), { hidden: false }) });
  let requestCounter = 0;
  const lease = createLease({ scope, monotonicNow: () => clock.mono, wallNow: () => clock.wall,
    newRequestId: () => 'request' + (++requestCounter) });
  lease.setContext('owner1', 'session1');
  return { lease, scope, clock, advance(ms) { clock.mono += ms; clock.wall += ms; } };
}
const response = id => ({ enabled: true, receipt: { id: 'opaque-receipt', request_id: id, started: false } });

test('age starts at request send, with strict 45s first-display boundary and one item ahead', () => {
  for (const delay of [0, 44999, 45000, 45001, 900000]) {
    const f = fixture(), ticket = f.lease.begin('request1');
    assert.equal(f.lease.begin('request2'), null);
    f.advance(delay);
    const receipt = f.lease.bind(ticket, response('request1'));
    assert.equal(!!receipt, delay < 45000);
    if (receipt) {
      assert.equal(f.lease.start(ticket, receipt.id), true);
      assert.equal(f.lease.start(ticket, receipt.id), false);
    }
  }
});

test('delivery does not renew the clock and a delayed start acknowledgement gives base', () => {
  const f = fixture(), ticket = f.lease.begin('request1');
  f.advance(44000);
  const receipt = f.lease.bind(ticket, response('request1'));
  assert.ok(receipt);
  f.advance(1000);
  assert.equal(f.lease.start(ticket, receipt.id), false);
});

test('receipt is bound to the exact outstanding request and response', () => {
  const f = fixture(), ticket = f.lease.begin('request1');
  assert.equal(f.lease.bind({ ...ticket }, response('request1')), null);
  assert.equal(f.lease.bind(ticket, response('other-request')), null);
  const next = f.lease.begin('request2');
  assert.ok(next);
  const receipt = f.lease.bind(next, response('request2'));
  assert.equal(f.lease.start(ticket, receipt.id), false);
  assert.equal(f.lease.start(next, 'wrong-receipt'), false);
  assert.equal(f.lease.start(next, receipt.id), true);
});

test('offline, background, restore, owner/session switch and process restart invalidate unstarted permission', () => {
  for (const event of ['offline', 'pagehide', 'pageshow', 'freeze', 'visibilitychange']) {
    const f = fixture(), ticket = f.lease.begin('request1');
    const receipt = f.lease.bind(ticket, response('request1'));
    (event === 'visibilitychange' ? f.scope.document : f.scope).emit(event);
    assert.equal(f.lease.start(ticket, receipt.id), false, event);
  }
  for (const change of [f => { f.scope.navigator.onLine = false; }, f => { f.scope.document.hidden = true; },
    f => f.lease.setContext('owner2', 'session1'), f => f.lease.setContext('owner1', 'session2'), f => f.lease.dispose()]) {
    const f = fixture(), ticket = f.lease.begin('request1');
    const receipt = f.lease.bind(ticket, response('request1'));
    change(f);
    assert.equal(f.lease.start(ticket, receipt.id), false);
  }
  const old = fixture(), oldTicket = old.lease.begin('request1'), restarted = fixture();
  assert.equal(restarted.lease.bind(oldTicket, response('request1')), null);
});

test('monotonic reset, wall-clock reset and silent suspension do not revive permission', () => {
  for (const reset of [f => { f.clock.mono = 0; }, f => { f.clock.wall = 0; },
    f => { f.clock.wall += 60000; }, f => { f.clock.mono = NaN; }]) {
    const f = fixture(), ticket = f.lease.begin('request1');
    reset(f);
    assert.equal(f.lease.bind(ticket, response('request1')), null);
  }
});
