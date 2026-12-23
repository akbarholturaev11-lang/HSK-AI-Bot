/* Learner web failure reporter (unified error monitoring, design D5, D12).
 *
 * Sends content-free diag.v1 events: fixed feature, failure, page and
 * category codes only. It never queues or sends an error message, stack, URL,
 * learner text or credentials. The PWA uses its verified browser session;
 * a Telegram Mini App uses its signed init data only as the auth header.
 *
 * A JS failure may add debug evidence from fixed allowlists: the exception
 * name, a generic reason code and source coordinates (asset ID, line, column,
 * asset content token) inside first-party scripts listed in ASSET_FILES. The
 * message, stack text and script URL are read in memory only to derive these.
 *
 * HskDiag.report(feature, failure, site[, outcome | cause])
 *   outcome: "failed" (default) or "recovered".
 *   cause:   an HTTP status or an Error; the event is sent only for a server
 *            failure (5xx except 503) or an unreadable answer (SyntaxError).
 *            Offline, 4xx, limits and cancels are expected and never sent.
 */
(function (root) {
  "use strict";
  if (!root || root.HskDiag) return;

  var SCHEMA = "diag.v1";
  var KEY = "hsk-diag-v1";
  var PAUSE_KEY = "hsk-diag-pause-v1";
  var MAX_QUEUE = 30;
  var TTL_MS = 24 * 60 * 60 * 1000;
  var MAX_PER_PAGE = 10;
  var COALESCE_MS = 10 * 60 * 1000;
  var BATCH = 20;
  var MAX_BATCHES = 3;
  var MAX_ATTEMPTS = 3;
  var PAUSE_MS = 24 * 60 * 60 * 1000;
  var RETRY_MS = [30000, 120000];
  var CODE = /^[a-z][a-z0-9_]{0,47}$/;
  var TOKEN = /[?&]v=(\d{8})-([0-9a-f]{12})(?:&|$)/;
  var VERSION = /^\d{8}-[0-9a-f]{12}$/;
  var EVENT_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
  var MAX_BATCH_CHARS = 12000;  // the intake accepts 16 KB
  var MAX_FRAMES = 5;
  var MAX_POSITION = 1000000;
  var MAX_STACK_CHARS = 4096;
  var MAX_STACK_LINES = 24;
  var ASSET_VERSION = /^[0-9a-f]{12}$/;
  var ASSET_TOKEN = /[?&]v=(?:\d{8}-)?([0-9a-f]{12})(?:&|$)/;
  var FRAME = /(https?:\/\/[^\s()]+):(\d{1,7}):(\d{1,7})\)?\s*$/;

  // Page path -> [feature, site]; mirrors `pwa_pages` in the coverage registry.
  var PAGES = {
    "/iphone-pwa": ["auth_session", "pwa_login"],
    "/iphone-pwa/course": ["lessons", "course_v3"],
    "/iphone-pwa/onboarding": ["onboarding_activation", "pwa_onboarding"],
    "/iphone-pwa/onboarding/li": ["onboarding_activation", "li_onboarding"],
    "/iphone-pwa/practice/memorize": ["practice", "memorize"],
    "/iphone-pwa/practice/pronunciation": ["practice", "pronunciation"],
    "/iphone-pwa/practice/recognition": ["practice", "recognition"],
    "/iphone-pwa/practice/test": ["assessments", "test"],
    "/iphone-pwa/practice/mistakes": ["mistake_review", "mistakes"],
    "/iphone-pwa/practice/voice": ["voice_practice", "pwa_voice"],
    "/iphone-pwa/checkout": ["checkout_payments", "checkout"],
    "/iphone-pwa/handoff": ["distribution_handoff", "pwa_handoff"]
  };
  var MINIAPP_PAGES = {
    "/course-v3": ["lessons", "course_v3"],
    "/course-v3.html": ["lessons", "course_v3"],
    "/course_v3_li_onboarding.html": ["onboarding_activation", "li_onboarding"],
    "/course_v3_onboarding.html": ["onboarding_activation", "onboarding"],
    "/course_v3_memorize.html": ["practice", "memorize"],
    "/course_v3_pronunciation.html": ["practice", "pronunciation"],
    "/course_v3_recognition.html": ["practice", "recognition"],
    "/course_v3_test.html": ["assessments", "test"],
    "/course_v3_mistakes.html": ["mistake_review", "mistakes"],
    "/course_v3_voice.html": ["voice_practice", "voice"],
    "/subscription.html": ["checkout_payments", "checkout"]
  };
  var CATEGORIES = {
    TypeError: "type", ReferenceError: "reference", RangeError: "range", SyntaxError: "syntax",
    EvalError: "other", URIError: "argument", SecurityError: "security", NotAllowedError: "security",
    InvalidStateError: "state", DataCloneError: "serialization", NetworkError: "network",
    AbortError: "abort"
  };
  // Exception names sent as-is; every other name is omitted.
  var EXTRA_NAMES = ["Error", "AggregateError", "QuotaExceededError", "NotFoundError", "NotSupportedError",
    "InvalidAccessError", "OperationError", "TimeoutError"];
  var REASONS = ["null_access", "not_callable", "not_defined", "json_parse", "syntax", "stack_overflow",
    "storage_quota"];
  // First-party scripts a source location may name: directory -> file names.
  // The asset ID is the name with "-" as "_"; mirrors DEBUG_ASSETS in the
  // server catalog. Vendored, minified, data and inline scripts are absent.
  var ASSET_FILES = {
    "/": ["iphone-pwa-handoff", "iphone-pwa-login", "voice-live"],
    "/course_v3_data/": ["ads", "desktop-download", "hsk-common-i18n", "hsk-course-i18n", "hsk-diagnostics",
      "hsk-li-onboarding-i18n", "hsk-miniapp-i18n", "iphone-pwa-feedback", "iphone-pwa-fx",
      "iphone-pwa-inline-pro", "iphone-pwa-inline-pro-bridge", "iphone-pwa-invite", "iphone-pwa-notices",
      "iphone-pwa-perf", "iphone-pwa-practice-boot", "iphone-pwa-refresh", "iphone-pwa-shake-report",
      "lesson_gate", "lesson_gate_hsk30", "li-onboarding-install", "li-onboarding-runtime", "memo",
      "p3-grammar-reservation", "profile-carousel"],
    "/assets/characters/": ["hsk-character-motion", "hsk-character-pack", "hsk-lesson-presentation",
      "hsk-lesson-rhythm", "hsk-lesson-shell", "hsk-panda-results", "hsk-panda-scenes", "hsk-practice-coach", "hsk-result",
      "hsk-study-preparing"]
  };
  // Expected rejections an app flow already handles by navigating or retrying.
  var EXPECTED = /^(?:cancelled|pwa_actor_changed|pwa_session_required|pwa_route_unavailable|lesson_identity_changed)$/;
  var NETWORK = /failed to fetch|load failed|networkerror|network request failed/i;

  var path = String(root.location && root.location.pathname || "").replace(/\/+$/, "") || "/";
  var page = PAGES[path] || null;
  var pwa = !!page;
  var telegram = !pwa && !!MINIAPP_PAGES[path] && !!telegramProof();
  if (telegram) page = MINIAPP_PAGES[path];
  var active = pwa || telegram;
  var busy = false, sent = 0, flushing = false, failures = 0, timer = null, retryAt = 0;
  var documentOwner = "", documentGeneration = "", signedOut = false, pageVersion;
  var documentStartedAt = (root.performance && root.performance.timeOrigin) || Date.now();
  var volatileStorage = Object.create(null), storageUnavailable = false;
  var pending = { owner: "", events: [], seen: {} };
  var assets = null, assetIds = null, origin, plain = false;

  function telegramProof() {
    var app = root.Telegram && root.Telegram.WebApp;
    return app && typeof app.initData === "string" && app.initData.length <= 8192 ? app.initData : "";
  }

  function read(key) {
    if (Object.prototype.hasOwnProperty.call(volatileStorage, key)) return JSON.parse(volatileStorage[key]);
    try { var s = root.localStorage; return s ? JSON.parse(s.getItem(key) || "null") : null; } catch (_) { return null; }
  }
  function write(key, value) {
    var encoded = JSON.stringify(value);
    if (!storageUnavailable) {
      try {
        var s = root.localStorage;
        if (s) { s.setItem(key, encoded); return; }
      } catch (_) {}
      storageUnavailable = true;
    }
    volatileStorage[key] = encoded;
  }
  function load() {
    var state = read(KEY);
    if (!state || typeof state !== "object" || !Array.isArray(state.events)) state = {};
    var storedOwner = typeof state.owner === "string" && /^[1-9][0-9]{0,18}$/.test(state.owner) ? state.owner : "";
    return {
      owner: storedOwner,
      boundAt: Number.isFinite(state.boundAt) ? state.boundAt : 0,
      generation: typeof state.generation === "string" && EVENT_ID.test(state.generation) ? state.generation : "",
      events: Array.isArray(state.events) ? state.events.filter(function (e) {
        return e && e.owner === storedOwner && Number.isFinite(e.at) && wireEvent(e.event);
      }) : [],
      seen: state.seen && typeof state.seen === "object" ? state.seen : {}
    };
  }
  function save(state) { write(KEY, state); }
  function owns(state) {
    return state.owner === documentOwner && state.generation === documentGeneration;
  }

  function paused(now) {
    var until = Number(read(telegram ? PAUSE_KEY + "-telegram" : PAUSE_KEY)) || 0;
    return now < until;
  }

  function uuid() {
    var c = root.crypto;
    if (c && typeof c.randomUUID === "function") return c.randomUUID();
    var b = new Uint8Array(16);
    if (c && c.getRandomValues) c.getRandomValues(b);
    else for (var i = 0; i < 16; i++) b[i] = Math.floor(Math.random() * 256);
    b[6] = (b[6] & 15) | 64; b[8] = (b[8] & 63) | 128;
    var h = Array.prototype.map.call(b, function (x) { return (x + 256).toString(16).slice(1); }).join("");
    return h.slice(0, 8) + "-" + h.slice(8, 12) + "-" + h.slice(12, 16) + "-" + h.slice(16, 20) + "-" + h.slice(20);
  }

  /* The newest content token on the page: date-blobhash of its assets. Its
     date orders versions for the Inbox reopen rule; nothing else is read. */
  function version() {
    if (pageVersion !== undefined) return pageVersion;
    var best = null;
    try {
      var nodes = root.document.querySelectorAll("script[src],link[href]");
      for (var i = 0; i < nodes.length; i++) {
        var m = TOKEN.exec(nodes[i].getAttribute("src") || nodes[i].getAttribute("href") || "");
        if (m && (!best || m[1] + m[2] > best[1] + best[2])) best = m;
      }
    } catch (_) {}
    pageVersion = best ? { app_version: best[1] + "-" + best[2], build: Number(best[1]) } : null;
    return pageVersion;
  }

  function category(error) {
    var name = error && typeof error === "object" ? String(error.name || "") : "";
    return Object.prototype.hasOwnProperty.call(CATEGORIES, name) ? CATEGORIES[name] : "other";
  }

  function assetMap() {
    if (assets) return assets;
    assets = Object.create(null); assetIds = Object.create(null);
    Object.keys(ASSET_FILES).forEach(function (dir) {
      ASSET_FILES[dir].forEach(function (name) {
        var id = name.replace(/-/g, "_");
        assets[dir + name + ".js"] = id; assetIds[id] = true;
      });
    });
    return assets;
  }

  function position(value) { return Number.isSafeInteger(value) && value >= 1 && value <= MAX_POSITION; }

  /* The content token this document loaded a script path with. WebKit drops
     the query from stack URLs, so the page's own script element supplies it;
     two elements for one path with different tokens give no answer. */
  function loadedToken(pathname) {
    var found = null;
    try {
      var nodes = root.document.querySelectorAll("script[src]");
      for (var i = 0; i < nodes.length; i++) {
        var src = new URL(nodes[i].getAttribute("src") || "", root.location.href);
        if (src.origin !== origin || src.pathname !== pathname) continue;
        var token = ASSET_TOKEN.exec(src.search);
        if (!token || (found && found !== token[1])) return null;
        found = token[1];
      }
    } catch (_) { return null; }
    return found;
  }

  /* A script URL and position -> an allowlisted location, or null. Only a
     same-origin URL whose exact path is a listed first-party script passes;
     the URL itself, its query and fragment are never kept. */
  function place(url, line, column) {
    try {
      if (typeof url !== "string" || !url || url.length > 2048 || !position(line)) return null;
      if (origin === undefined) origin = new URL(root.location.href).origin;
      var parsed = new URL(url, root.location.href);
      if (parsed.origin !== origin || parsed.username || parsed.password) return null;
      var id = assetMap()[parsed.pathname];
      if (!id) return null;
      var out = { asset_id: id, line: line };
      if (position(column)) out.column = column;
      var token = ASSET_TOKEN.exec(parsed.search);
      var loaded = token ? token[1] : loadedToken(parsed.pathname);
      if (loaded) out.asset_version = loaded;
      return out;
    } catch (_) { return null; }
  }

  /* The first-party locations of a stack, innermost first: one that may be
     the primary location plus up to five frames. Each line
     is matched for a trailing url:line:column only; function names and any
     frame that is cross-origin, inline, eval or unlisted are discarded. */
  function stackPlaces(error) {
    var out = [];
    try {
      var stack = error && typeof error === "object" ? error.stack : null;
      if (typeof stack !== "string") return out;
      var lines = stack.slice(0, MAX_STACK_CHARS).split("\n", MAX_STACK_LINES);
      for (var i = 0; i < lines.length && out.length <= MAX_FRAMES; i++) {
        var match = FRAME.exec(lines[i]);
        var found = match && place(match[1], Number(match[2]), Number(match[3]));
        if (found) out.push(found);
      }
    } catch (_) {}
    return out;
  }

  function errorName(error) {
    var name = error && typeof error === "object" ? error.name : null;
    return typeof name === "string" && (Object.prototype.hasOwnProperty.call(CATEGORIES, name) ||
      EXTRA_NAMES.indexOf(name) >= 0) ? name : null;
  }

  /* A generic class of mistake from the engine's fixed wording. The message
     is matched in memory and never kept; an unrecognised one gives no reason. */
  function reasonCode(name, error) {
    if (name === "QuotaExceededError") return "storage_quota";
    var text = error && typeof error.message === "string" ? error.message.slice(0, 300) : "";
    if (!text) return null;
    if (name === "TypeError") {
      if (/^Cannot (?:read|set) propert(?:y|ies) (?:of (?:undefined|null)\b|'[^']*' of (?:undefined|null)$)/.test(text) ||
          /^(?:undefined|null) is not an object\b/.test(text) || /^can't access property /.test(text)) return "null_access";
      if (/ is not a (?:function|constructor)\b/.test(text)) return "not_callable";
    } else if (name === "ReferenceError") {
      if (/ is not defined$/.test(text) || /^Can't find variable: /.test(text)) return "not_defined";
    } else if (name === "SyntaxError") {
      return /JSON/.test(text) ? "json_parse" : "syntax";
    } else if (name === "RangeError") {
      if (/^Maximum call stack size exceeded/.test(text)) return "stack_overflow";
    }
    return null;
  }

  /* Debug evidence for one failure; `at` is an ErrorEvent position or null. */
  function evidence(error, at) {
    var out = {};
    try {
      var name = errorName(error);
      if (name) {
        out.error_name = name;
        var why = reasonCode(name, error);
        if (why) out.reason_code = why;
      }
      var frames = stackPlaces(error);
      var first = at || frames.shift();
      if (first) {
        out.location = first;
        if (at && frames.length && frames[0].asset_id === at.asset_id && frames[0].line === at.line) frames.shift();
        if (frames.length) out.frames = frames.slice(0, MAX_FRAMES);
      }
    } catch (_) {}
    return out;
  }

  function wirePlace(value) {
    if (!value || typeof value !== "object" || typeof value.asset_id !== "string" || !assetIds ||
        !assetIds[value.asset_id] || !position(value.line)) return null;
    var out = { asset_id: value.asset_id, line: value.line };
    if (position(value.column)) out.column = value.column;
    if (typeof value.asset_version === "string" && ASSET_VERSION.test(value.asset_version)) out.asset_version = value.asset_version;
    return out;
  }

  function serverSide(cause) {
    if (typeof cause === "number") return cause >= 500 && cause <= 599 && cause !== 503;
    return !!(cause && typeof cause === "object" && cause.name === "SyntaxError");
  }

  /* Drop expired and over-cap events; one queue_dropped marker replaces them. */
  function trim(state, now) {
    var dropped = false;
    var count = state.events.length;
    var marker = function (e) { return e.event.feature_code === "monitoring" && e.event.failure_code === "queue_dropped"; };
    state.events = state.events.filter(function (e) {
      var keep = now - e.at < TTL_MS && e.at <= now + TTL_MS;
      if (!keep && !marker(e)) dropped = true;
      return keep;
    });
    while (state.events.length > MAX_QUEUE) {
      var index = 0;
      while (index < state.events.length - 1 && marker(state.events[index])) index++;
      state.events.splice(index, 1);
      dropped = true;
    }
    if (dropped && !state.events.some(function (e) { return marker(e) && e.owner === state.owner; })) {
      if (state.events.length >= MAX_QUEUE) state.events.shift();
      state.events.push({ owner: state.owner, at: now, event: build("monitoring", "queue_dropped", "queue", "failed", null, now) });
    }
    Object.keys(state.seen).forEach(function (key) {
      if (!(now - state.seen[key] < COALESCE_MS)) delete state.seen[key];
    });
    return dropped || state.events.length !== count;
  }

  function build(feature, failure, site, outcome, cat, now, debug) {
    var event = {
      event_id: uuid(), client_time: now, feature_code: feature, failure_code: failure,
      site_code: site, outcome: outcome
    };
    var v = version();
    if (v) { event.app_version = v.app_version; event.build = v.build; }
    if (cat) event.category = cat;
    if (cat && debug) {
      ["error_name", "reason_code", "location", "frames"].forEach(function (key) {
        if (debug[key]) event[key] = debug[key];
      });
    }
    return event;
  }

  // Rebuild the outbound DTO even when storage has been modified. Never send
  // arbitrary fields, or derive codes from an exception or a server payload.
  function wireEvent(e) {
    if (!e || typeof e.event_id !== "string" || !EVENT_ID.test(e.event_id) ||
        !Number.isSafeInteger(e.client_time) || e.client_time <= 0 ||
        ![e.feature_code, e.failure_code, e.site_code].every(function (code) {
          return typeof code === "string" && CODE.test(code);
        }) || (e.outcome !== "failed" && e.outcome !== "recovered")) return null;
    var out = { event_id: e.event_id, client_time: e.client_time, feature_code: e.feature_code,
      failure_code: e.failure_code, site_code: e.site_code, outcome: e.outcome };
    if (typeof e.app_version === "string" && VERSION.test(e.app_version)) {
      out.app_version = e.app_version;
      out.build = Number(e.app_version.slice(0, 8));
    }
    if (typeof e.category === "string" && Object.values(CATEGORIES).indexOf(e.category) >= 0) out.category = e.category;
    // Debug evidence is rebuilt from the allowlists too, and left out for a
    // server that answered that it does not know these fields yet.
    if (plain || !out.category || (e.failure_code !== "js_uncaught" && e.failure_code !== "js_rejection")) return out;
    assetMap();
    if (typeof e.error_name === "string" && (EXTRA_NAMES.indexOf(e.error_name) >= 0 ||
        Object.prototype.hasOwnProperty.call(CATEGORIES, e.error_name))) {
      out.error_name = e.error_name;
      if (typeof e.reason_code === "string" && REASONS.indexOf(e.reason_code) >= 0) out.reason_code = e.reason_code;
    }
    var at = wirePlace(e.location);
    if (at) {
      out.location = at;
      var frames = Array.isArray(e.frames) ? e.frames.slice(0, MAX_FRAMES).map(wirePlace).filter(Boolean) : [];
      if (frames.length) out.frames = frames;
    }
    return out;
  }

  // Whole events only, within the intake's body limit.
  function wireBatch(events) {
    var batch = events.slice(0, BATCH);
    while (batch.length > 1 && JSON.stringify(batch.map(function (e) { return wireEvent(e.event); })).length > MAX_BATCH_CHARS) batch.pop();
    return batch;
  }
  function rich(batch) {
    return !plain && batch.some(function (e) { return e.event.error_name || e.event.location; });
  }

  /* The exception identity the server groups a JS incident by (NXT-011):
     name, generic reason and primary asset, never line or version. Distinct
     errors on one page are coalesced separately; none gives "". */
  function identity(debug) {
    if (!debug || (!debug.error_name && !debug.location)) return "";
    return "|" + (debug.error_name || "-") + "|" + (debug.error_name && debug.reason_code || "-") + "|" +
      (debug.location && debug.location.asset_id || "-");
  }

  function enqueue(feature, failure, site, outcome, cat, debug) {
    // Only the product's verified actor may bind a PWA document. The
    // diagnostic transport never adopts anonymous failures for a later login.
    if (busy || !active || signedOut || (pwa && !documentOwner)) return false;
    busy = true;
    try {
      if (![feature, failure, site].every(function (code) {
        return typeof code === "string" && CODE.test(code);
      })) return false;
      if (outcome !== "failed" && outcome !== "recovered") return false;
      var now = Date.now();
      if (sent >= MAX_PER_PAGE || paused(now)) return false;
      var state = telegram ? pending : load();
      if (pwa && !owns(state)) return false;
      var extra = cat && typeof debug === "function" ? debug() : null;
      var fp = feature + "|" + failure + "|" + site + "|" + outcome + identity(extra);
      if (now - (Number(state.seen[fp]) || 0) < COALESCE_MS) return false;
      state.seen[fp] = now;
      sent++;
      state.events.push({ owner: state.owner, at: now,
        event: build(feature, failure, site, outcome, cat, now, extra) });
      trim(state, now);
      if (state !== pending) save(state);
      schedule(0);
      return true;
    } catch (_) {
      return false;
    } finally {
      busy = false;
    }
  }

  function report(feature, failure, site, extra) {
    try {
      var outcome = "failed";
      if (typeof extra === "string") outcome = extra;
      else if (extra !== undefined && !serverSide(extra)) return false;
      return enqueue(feature, failure, site, outcome, null);
    } catch (_) { return false; }
  }

  /* Called by the app after verifying its own actor, never by a delivery probe. */
  function owner(id) {
    var value = id === null || id === undefined ? "" : String(id);
    if (!pwa || signedOut || !/^[1-9][0-9]{0,18}$/.test(value)) return false;
    if (documentOwner && documentOwner !== value) {
      logout(documentOwner);
      return false;
    }
    var state = load();
    // A stale document's late session reply cannot replace a newer tab's
    // queue or undo a logout performed after this document was opened.
    if (documentOwner) return owns(state);
    if (state.boundAt > documentStartedAt && state.owner !== value) return false;
    if (state.owner !== value) { state.events = []; state.seen = {}; state.generation = ""; }
    if (!state.generation) state.generation = uuid();
    state.owner = value;
    state.boundAt = Math.max(state.boundAt, documentStartedAt);
    documentOwner = value;
    documentGeneration = state.generation;
    trim(state, Date.now());
    save(state);
    if (state.events.length) schedule(0);
    return true;
  }

  function remove(ids) {
    var state = load();
    if (!owns(state)) return;
    state.events = state.events.filter(function (e) { return !ids[e.event.event_id]; });
    save(state);
  }
  function clear(unbind) {
    var state = load();
    if (!owns(state)) return;
    state.events = [];
    state.seen = {};
    if (unbind) {
      state.owner = "";
      state.generation = "";
      state.boundAt = Math.max(state.boundAt, Date.now());
    }
    save(state);
  }

  function logout(id) {
    signedOut = true;
    pending.events = [];
    if (pwa) {
      root.HskDiagVerifiedOwner = null;
      if (documentOwner && String(id || documentOwner) === documentOwner) clear(true);
    }
  }

  function schedule(delay) {
    if (!active || signedOut || timer || flushing || failures >= MAX_ATTEMPTS) return;
    delay = Math.max(delay, retryAt - Date.now());
    var run = function () { timer = null; flush(); };
    if (!delay && typeof root.requestIdleCallback === "function") {
      timer = true;
      root.requestIdleCallback(run, { timeout: 5000 });
    } else {
      timer = setTimeout(run, delay || 1500);
    }
  }

  function boundedFetch(path, options, consume) {
    var controller = typeof root.AbortController === "function" ? new root.AbortController() : null;
    var timeout = controller && setTimeout(function () { controller.abort(); }, 10000);
    return Promise.resolve().then(function () {
      if (controller) options.signal = controller.signal;
      return root.fetch(path, options);
    }).then(consume).finally(function () { if (timeout) clearTimeout(timeout); });
  }

  function pwaSession() {
    return boundedFetch("/api/v3/pwa-auth/session", { credentials: "same-origin", cache: "no-store", redirect: "error" },
      function (r) {
        if (r.status === 401 || r.status === 403) return null;
        if (!r.ok) throw new Error("retry");
        return r.json().then(function (a) {
          if (!a || a.ok !== true || !Number.isSafeInteger(a.user_id) || a.user_id <= 0 ||
              typeof a.csrf !== "string" || !a.csrf) throw new Error("retry");
          return a;
        });
      });
  }

  function pwaBatch(actor, round) {
    var id = String(actor.user_id);
    if (signedOut || documentOwner !== id) return Promise.resolve();
    var state = load();
    if (!owns(state)) return Promise.resolve();
    var batch = wireBatch(state.events);
    if (!batch.length || round >= MAX_BATCHES) return Promise.resolve();
    var ids = {};
    batch.forEach(function (e) { ids[e.event.event_id] = true; });
    return boundedFetch("/api/v3/pwa/diagnostics", {
      method: "POST", credentials: "same-origin", cache: "no-store", redirect: "error", keepalive: true,
      headers: { "Content-Type": "application/json", "X-HSK-PWA-CSRF": actor.csrf },
      body: JSON.stringify({ schema: SCHEMA, events: batch.map(function (e) { return wireEvent(e.event); }) })
    }, function (r) {
      if (r.status === 401 || r.status === 403) { logout(id); return; }
      if (r.status >= 500) throw new Error("retry");
      // An older server refuses the optional debug fields: resend without them.
      if (r.status === 422 && rich(batch)) { plain = true; return pwaBatch(actor, round); }
      if (!r.ok) { remove(ids); return pwaBatch(actor, round + 1); }
      return r.json().then(function (body) {
        if (!body || !Number.isSafeInteger(body.accepted)) throw new Error("retry");
        remove(ids);
        if (body.paused === true) {
          if (owns(load())) {
            write(PAUSE_KEY, Date.now() + PAUSE_MS);
            clear(false);
          }
          return;
        }
        return pwaBatch(actor, round + 1);
      });
    });
  }

  function flush() {
    if (!active || signedOut || flushing || failures >= MAX_ATTEMPTS || typeof root.fetch !== "function") return;
    if (pwa && !documentOwner) return;
    if (root.navigator && root.navigator.onLine === false) return;
    if (Date.now() < retryAt) { schedule(retryAt - Date.now()); return; }
    var state = telegram ? pending : load();
    if (pwa && !owns(state)) return;
    var now = Date.now();
    if (trim(state, now) && pwa) save(state);
    if (!state.events.length) return;
    if (paused(now)) { if (pwa) clear(false); else pending.events = []; return; }
    flushing = true;
    var delivery = telegram ? telegramBatch() : pwaSession().then(function (actor) {
      if (!actor || String(actor.user_id) !== documentOwner) {
        logout(documentOwner);
        return;
      }
      return pwaBatch(actor, 0);
    });
    delivery.then(function () {
      flushing = false;
      failures = 0;
      retryAt = 0;
      var remaining = telegram ? pending : load();
      if ((telegram || owns(remaining)) && remaining.events.length && !paused(Date.now())) schedule(0);
    }, function () {
      flushing = false;
      failures++;
      if (failures < MAX_ATTEMPTS) {
        retryAt = Date.now() + RETRY_MS[failures - 1];
        schedule(RETRY_MS[failures - 1]);
      }
    });
  }

  var initialTelegramProof = telegram ? telegramProof() : "";
  function telegramBatch() {
    var proof = telegramProof();
    if (!proof || proof !== initialTelegramProof) { logout(); return Promise.resolve(); }
    var batch = wireBatch(pending.events);
    if (!batch.length) return Promise.resolve();
    return boundedFetch("/api/miniapp/event", {
      method: "POST", credentials: "omit", cache: "no-store", redirect: "error", keepalive: true,
      headers: { "Content-Type": "application/json", "X-Telegram-Init-Data": proof, "X-HSK-Diagnostic": SCHEMA },
      body: JSON.stringify({ event: "app_error", schema: SCHEMA, events: batch.map(function (e) { return wireEvent(e.event); }) })
    }, function (r) {
      if (r.status === 401 || r.status === 403) { logout(); return; }
      if (r.status >= 500) throw new Error("retry");
      var sentIds = new Set(batch.map(function (e) { return e.event.event_id; }));
      var acknowledge = function () {
        pending.events = pending.events.filter(function (e) { return !sentIds.has(e.event.event_id); });
      };
      if (!r.ok) { acknowledge(); return; }
      return r.json().then(function (body) {
        if (body && body.error === "forbidden_field" && rich(batch)) { plain = true; return telegramBatch(); }
        if (!body || body.ok !== true || !Number.isSafeInteger(body.accepted)) { logout(); return; }
        acknowledge();
        if (body.paused === true) {
          pending.events = [];
          write(PAUSE_KEY + "-telegram", Date.now() + PAUSE_MS);
        }
      });
    });
  }

  function onError(event) {
    if (!page || !event) return;
    try {
      enqueue(page[0], "js_uncaught", page[1], "failed", category(event.error), function () {
        return evidence(event.error, place(event.filename, event.lineno, event.colno));
      });
    } catch (_) {}
  }
  function onRejection(event) {
    if (!page || !event) return;
    try {
      var reason = event.reason;
      var name = reason && typeof reason === "object" ? String(reason.name || "") : "";
      var message = reason && typeof reason === "object" ? String(reason.message || "") : String(reason || "");
      // Read locally to skip expected cases; never stored or sent.
      if (name === "AbortError" || name === "TimeoutError" || name === "NetworkError" || EXPECTED.test(message)) return;
      if (name === "TypeError" && NETWORK.test(message)) return;
      enqueue(page[0], "js_rejection", page[1], "failed", category(reason), function () {
        return evidence(reason, null);
      });
    } catch (_) {}
  }

  root.HskDiag = { report: report, owner: owner, logout: logout, flush: flush };
  if (!active) return;
  try {
    root.addEventListener("error", onError);
    root.addEventListener("unhandledrejection", onRejection);
    root.addEventListener("online", flush);
    root.addEventListener("pageshow", function (event) { if (event.persisted) schedule(0); });
    root.document.addEventListener("visibilitychange", function () {
      if (root.document.visibilityState === "hidden") flush();
    });
    if (pwa) owner(root.HskDiagVerifiedOwner);
  } catch (_) {}
})(typeof window !== "undefined" ? window : null);
