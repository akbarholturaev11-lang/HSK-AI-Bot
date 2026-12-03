"""Exercise the installed QA app with a private, loopback-only learner fixture."""
import json
import ssl
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


class Learner(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/api/v3/android-auth/refresh" and json.loads(body).get("refresh_token") == "inbox-test-refresh":
            self.reply(200, dict(ok=True, access_token="inbox-test-access", access_expires_in=3600,
                                 refresh_token="inbox-test-refresh", refresh_expires_in=7200))
        else:
            self.reply(404, dict(ok=False))

    def do_GET(self):
        url = urlsplit(self.path)
        if self.headers.get("Authorization") != "Bearer inbox-test-access":
            self.reply(401, dict(ok=False))
        elif url.path == "/api/v3/android/bootstrap":
            self.reply(200, dict(ok=True, authenticated=True, device=dict(id="inbox-qa"),
                                 user=dict(name="Inbox QA", language="uz", level="hsk1")))
        elif url.path == "/api/v3/android/course/onboarding":
            self.reply(200, dict(ok=True, completed=True, level="hsk1"))
        elif url.path == "/api/v3/android/profile":
            self.reply(200, dict(ok=True, user=dict(name="Inbox QA", language="uz")))
        elif url.path == "/api/v3/android/notifications":
            channel = parse_qs(url.query).get("channel", [""])[0]
            self.reply(200, dict(ok=True, notifications=[dict(id=1, title="Inbox QA " + channel)]))
        else:
            self.reply(404, dict(ok=False))


def main():
    with tempfile.TemporaryDirectory(prefix="inbox-launcher-") as directory:
        cert = Path(directory, "cert.pem")
        key = Path(directory, "key.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-subj", "/CN=Android Inbox QA", "-addext", "subjectAltName=IP:10.0.2.2",
                        "-keyout", str(key), "-out", str(cert)], check=True)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, key)
        with ThreadingHTTPServer(("127.0.0.1", 0), Learner) as server:
            server.socket = tls.wrap_socket(server.socket, server_side=True)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            subprocess.run(["./gradlew", "--no-daemon", "connectedDirectDebugAndroidTest",
                            "connectedPlayDebugAndroidTest",
                            f"-PPOMP_QA_API_ORIGIN=https://10.0.2.2:{server.server_port}",
                            f"-PPOMP_QA_TRUSTED_CA={cert}",
                            "-Pandroid.testInstrumentationRunnerArguments.class="
                            "com.pomp.hskai.feature.profile.InboxLauncherTest"], check=True)


if __name__ == "__main__":
    main()
