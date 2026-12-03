/* One unstarted item, measured from request SEND. No storage or polling.
 * Renderer wiring/capability declaration belongs to Learning Loop task 3.3.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory;
  else root.createLearningLoopReceiptLease = factory;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (options) {
  'use strict';
  options = options || {};
  var scope = options.scope || (typeof window !== 'undefined' ? window : null);
  var mono = options.monotonicNow || function () { return performance.now(); };
  var wall = options.wallNow || Date.now;
  var newRequestId = options.newRequestId || function () {
    return typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : null;
  };
  var pending = null, owner = null, session = null, disposed = false;
  var listeners = [];

  function invalidate() { pending = null; }
  function available() {
    return !disposed && !(scope && scope.navigator && scope.navigator.onLine === false) &&
      !(scope && scope.document && scope.document.hidden);
  }
  function fresh(ticket) {
    if (!available() || pending !== ticket) return false;
    var elapsed = mono() - ticket.sentMono, wallElapsed = wall() - ticket.sentWall;
    if (!Number.isFinite(elapsed) || !Number.isFinite(wallElapsed) || elapsed < 0 ||
        elapsed >= 45000 || wallElapsed < 0 || Math.abs(elapsed - wallElapsed) > 1000) {
      invalidate();
      return false;
    }
    return true;
  }
  function listen(target, event) {
    if (target && target.addEventListener) {
      target.addEventListener(event, invalidate);
      listeners.push([target, event]);
    }
  }
  ['pagehide', 'pageshow', 'freeze', 'offline'].forEach(function (event) { listen(scope, event); });
  listen(scope && scope.document, 'visibilitychange');

  return {
    setContext: function (nextOwner, nextSession) {
      if (nextOwner !== owner || nextSession !== session) invalidate();
      owner = nextOwner; session = nextSession;
    },
    begin: function () {
      if (!available() || pending || !owner || !session) return null;
      // Each NEW send uses a fresh UUID. A retry of an existing send keeps
      // its original ticket/clock; it cannot rebind an old receipt to now.
      var requestId = newRequestId();
      if (typeof requestId !== 'string' || !requestId) return null;
      // Capture immediately before fetch; response delivery never changes it.
      pending = Object.freeze({ requestId: requestId, sentMono: mono(), sentWall: wall() });
      return pending;
    },
    bind: function (ticket, response) {
      if (!fresh(ticket)) return null;
      var receipt = response && response.enabled === true && response.receipt;
      if (!receipt || receipt.request_id !== ticket.requestId || typeof receipt.id !== 'string' ||
          receipt.started !== false) { invalidate(); return null; }
      // Retain the exact response binding in memory, never localStorage/outbox.
      pending = { ticket: ticket, receiptId: receipt.id, sentMono: ticket.sentMono, sentWall: ticket.sentWall };
      return receipt;
    },
    start: function (ticket, receiptId) {
      var bound = pending;
      if (!bound || bound.ticket !== ticket || bound.receiptId !== receiptId || !fresh(bound)) return false;
      invalidate();
      return true;
    },
    invalidate: invalidate,
    dispose: function () {
      invalidate(); disposed = true;
      listeners.forEach(function (entry) { entry[0].removeEventListener(entry[1], invalidate); });
      listeners = [];
    }
  };
});
