"""Real worker/network overlap, cookie replacement and expired-session redirect.

Activation is gated before measurements so active-but-activating is exercised.
Only the fixture's navigation-handler dispatch is delayed during measurement.
Network arriving before that handler proves preload overlaps worker work,
without claiming a physical iPhone startup measurement. No production
service/account is used.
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
nativeListen('activate', event => {
  event.waitUntil(fetch('/__lab/activation-gate'));
});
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
    release_activation = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            headers, status = {}, 200
            if path == "/iphone-pwa/sw.js":
                body = DELAY_DISPATCH + WORKER
                headers = {"Content-Type": "application/javascript",
                           "Service-Worker-Allowed": "/iphone-pwa/", "Cache-Control": "no-store"}
            elif path == "/__lab/activation-gate":
                if not release_activation.wait(timeout=30):
                    status = 503
                body = b"ok"
                headers = {"Cache-Control": "no-store"}
            elif path == "/__lab/release-activation":
                release_activation.set()
                body = b"ok"
                headers = {"Cache-Control": "no-store"}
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
        release_activation.set()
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
              const worker = reg.installing || reg.waiting || reg.active;
              if (!reg.active) await new Promise(resolve => {
                function becameActive() {
                  if (reg.active) {
                    worker.removeEventListener('statechange', becameActive);
                    resolve();
                  }
                }
                worker.addEventListener('statechange', becameActive);
                becameActive();
              });
              const initialState = reg.active.state;
              let completed = false;
              const activated = new Promise((resolve, reject) => {
                function activationFinished() {
                  if (worker.state === 'activated' || worker.state === 'redundant') {
                    worker.removeEventListener('statechange', activationFinished);
                    if (worker.state === 'activated') resolve();
                    else reject(new Error('Fixture worker became redundant'));
                  }
                }
                worker.addEventListener('statechange', activationFinished);
                activationFinished();
              });
              activated.then(() => {completed = true;});
              await reg.navigationPreload.getState();
              const completedBeforeRelease = completed;
              await fetch('/__lab/release-activation');
              await activated;
              return {enabled:(await reg.navigationPreload.getState()).enabled,
                initialState, finalState:reg.active.state, completedBeforeRelease};
            }""")
            assert state == {"enabled": True, "initialState": "activating",
                             "finalState": "activated", "completedBeforeRelease": False}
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
