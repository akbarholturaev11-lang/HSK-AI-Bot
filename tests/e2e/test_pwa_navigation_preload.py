"""Real worker/network overlap, cookie replacement and expired-session redirect.

Only the fixture's navigation-handler dispatch is delayed. Network arriving
before that handler proves preload overlaps worker work, without claiming a
physical iPhone startup measurement. No production service/account is used.
"""
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import pytest

pw = pytest.importorskip("playwright.sync_api")
WORKER = Path("app/static/iphone-pwa-sw.js").read_bytes()
DELAY_DISPATCH = b"""
const nativeListen = self.addEventListener.bind(self);
self.addEventListener = function(type, handler) {
  if (type !== 'fetch') return nativeListen(type, handler);
  nativeListen(type, function(event) {
    if (event.request.mode !== 'navigate') return handler(event);
    event.respondWith(new Promise(function(resolve, reject) {
      setTimeout(async function() {
        try {
          await fetch('/__lab/handler-enter');
          let used = false;
          handler({request:event.request, preloadResponse:event.preloadResponse,
            respondWith:response => {used = true; resolve(response);}});
          if (!used) resolve(fetch(event.request));
        } catch (error) { reject(error); }
      }, 150);
    }));
  });
};
"""


@pytest.fixture()
def server():
    reads = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            headers, status = {}, 200
            if path == "/iphone-pwa/sw.js":
                body = DELAY_DISPATCH + WORKER
                headers = {"Content-Type": "application/javascript",
                           "Service-Worker-Allowed": "/iphone-pwa/", "Cache-Control": "no-store"}
            elif path == "/iphone-pwa/course":
                cookie = self.headers.get("Cookie", "")
                owner = "second" if "fixture-session=second" in cookie else (
                    "first" if "fixture-session=first" in cookie else None)
                reads.append(("course", self.headers.get("Service-Worker-Navigation-Preload"), owner))
                body = ("<!doctype html><body>" + (owner or "expired") + "</body>").encode()
                headers = {"Content-Type": "text/html", "Cache-Control": "private, no-cache"}
                if owner is None:
                    status, headers["Location"] = 303, "/iphone-pwa?login=1"
            elif path == "/__lab/handler-enter":
                reads.append(("handler", None, None))
                body = b"ok"
            else:
                body = b"<!doctype html><body>login</body>"
                headers = {"Content-Type": "text/html", "Cache-Control": "no-store"}
            self.send_response(status)
            for key, value in headers.items():
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_port}", reads
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()


def test_navigation_starts_before_worker_dispatch_and_keeps_server_identity(server):
    origin, reads = server
    with pw.sync_playwright() as playwright:
        browser = getattr(playwright, os.environ.get("PWA_E2E_ENGINE", "chromium")).launch()
        try:
            context = browser.new_context()
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(origin + "/bootstrap")
            state = page.evaluate("""async () => {
              await navigator.serviceWorker.register('/iphone-pwa/sw.js', {scope:'/iphone-pwa/'});
              const reg = await navigator.serviceWorker.getRegistration('/iphone-pwa/course');
              if (!reg.active) await new Promise(resolve => {
                const worker = reg.installing || reg.waiting;
                worker.addEventListener('statechange', () => {
                  if (worker.state === 'activated') resolve();
                });
              });
              return (await reg.navigationPreload.getState()).enabled;
            }""")
            assert state is True
            for owner in ("first", "second", None):
                context.clear_cookies()
                if owner:
                    context.add_cookies([{"name": "fixture-session", "value": owner, "url": origin}])
                reads.clear()
                page.goto(origin + "/iphone-pwa/course?notice=1&lang=ru")
                assert page.locator("body").inner_text() == (owner or "login")
                assert reads == [("course", "true", owner), ("handler", None, None)], reads
                if owner is None:
                    assert page.url == origin + "/iphone-pwa?login=1"
            assert page.evaluate("async () => (await caches.keys()).length") == 0
            assert errors == []
        finally:
            browser.close()
