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
