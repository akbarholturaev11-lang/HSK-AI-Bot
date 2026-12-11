# Installed PWA repeats can download the whole HTML

- **Sabab:** the ordinary lab revalidated repeat HTML as 304, while existing
  installed-iPhone beacons showed full 200 downloads. The main inline
  application script represented most compressed document bytes. Completing
  earlier script/loader changes did not establish fast physical launches.
- **Fix:** derive the exact classic-script bytes from the canonical shared
  page and serve only the current content hash as immutable public code.
  Keep the parser position, private/authenticated HTML, session gates and
  Mini App source. Navigation preload overlaps worker/network work.
- **Risk:** stale or failed asset requests must not return mismatched cached
  code or leave an endless skeleton. Unknown versions are no-store 404;
  source-anchor drift keeps the original inline form. A failed/ten-second
  stalled runtime shows the existing canonical error and explicit retry.
- **Prevention:** `--course-html-200` in the existing PWA lab reproduces full
  repeat document delivery. Source identity/hash/cache-bound tests and real
  Chromium/WebKit cache/failure/retry tests accompany the loader. Preload
  tests prove one original network response and preserved cookie/redirect
  ownership. Lab numbers and physical Home Screen acceptance remain separate.

## Preload fixture must finish activation

- **Sabab:** CI run `48709251431` recorded an extra course read before the
  fixture's delayed navigation handler. The registration check accepted any
  `reg.active`; that worker can still be `activating`, so the fully activated
  precondition had not been established before measuring its first navigation.
- **Fix:** await the actual worker's `activated` state, including the case in
  which `reg.active` already exists. Reject a redundant worker and remove the
  state listener when it settles. The production worker remains unchanged.
- **Risk:** this repairs the browser fixture, not physical launch performance.
  The first course navigation still starts from the original outside-scope
  bootstrap. One-request ordering, cookie replacement, expired-session 303,
  empty Cache Storage and absence of page errors remain strict assertions.
- **Prevention:** a separate native `activate.waitUntil` gate holds the worker
  in `activating`. Setup must stay pending until the fixture releases the gate;
  the old check fails this scenario deterministically. Chromium and WebKit
  each pass ten independent cold-context repetitions with Playwright 1.56.0;
  the original worker fallback/cache-isolation checks also pass. No retry,
  browser skip, longer navigation timeout or relaxed request count is added.
