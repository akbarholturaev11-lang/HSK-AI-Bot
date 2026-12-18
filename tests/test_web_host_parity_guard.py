"""Keep the Telegram Mini App and the learner PWA one web product.

AGENTS.md ("Web parity by default") forbids PWA-only learner features. This
guard makes the rule mechanical: host gates and PWA-only assets are counted
against ``tests/fixtures/web_host_parity_baseline.json``, which only goes down.

- A new gate or PWA-only asset fails until the baseline records it with a
  platform-exception reason (sign-in, bot chat vs Push/Inbox, ads, analytics,
  checkout provider return/receipt, referral share, device/install). Review
  that reason in the same PR.
- A parity change that removes a gate fails until the baseline is lowered,
  so the gain cannot silently come back.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app" / "static"
BASELINE = ROOT / "tests" / "fixtures" / "web_host_parity_baseline.json"
LEARNER_WEB_GLOBS = (
    "course-v3.html",
    "course_v3_*.html",
    "subscription.html",
    "hsk-lugat.html",
    "hsk-gaplar.html",
    "course_v3_data/*.js",
    "course_v3_data/*.css",
    "assets/characters/*.js",
)
ASSET_URL = re.compile(r"/(?:course_v3_data|assets)/[A-Za-z0-9_./-]+\.(?:js|css|woff2)")


def _baseline():
    return json.loads(BASELINE.read_text(encoding="utf-8"))


def _learner_files():
    seen = set()
    for pattern in LEARNER_WEB_GLOBS:
        for path in sorted(STATIC.glob(pattern)):
            if path.is_file() and path not in seen:
                seen.add(path)
                yield path


def _rel(path):
    return path.relative_to(ROOT).as_posix()


class WebHostParityGuard(unittest.TestCase):
    def test_host_gates_only_go_down(self):
        baseline = _baseline()
        markers, expected = baseline["markers"], baseline["gate_counts"]
        actual = {}
        for path in _learner_files():
            text = path.read_text(encoding="utf-8")
            counts = {m: text.count(m) for m in markers if text.count(m)}
            if counts:
                actual[_rel(path)] = counts
        problems = []
        for name in sorted(set(actual) | set(expected)):
            for marker in markers:
                now = actual.get(name, {}).get(marker, 0)
                allowed = expected.get(name, {}).get(marker, 0)
                if now > allowed:
                    problems.append(
                        f"{name}: {marker} {allowed} -> {now}. A new PWA-only path. Share the "
                        "feature with the Telegram Mini App, or record a platform-exception "
                        "reason and the new count in the baseline (AGENTS.md, Web parity by default)."
                    )
                elif now < allowed:
                    problems.append(
                        f"{name}: {marker} {allowed} -> {now}. Parity improved: lower the "
                        "baseline to the new count so the gate cannot come back."
                    )
        self.assertEqual(problems, [], "\n".join(problems))

    def test_pwa_only_pages_are_listed_with_a_reason(self):
        listed = _baseline()["pwa_only_assets"]
        for path in sorted(STATIC.glob("iphone-pwa-*")):
            self.assertIn(_rel(path), listed,
                          f"{_rel(path)} is a PWA-only page or script without a recorded reason")

    def test_server_injected_pwa_assets_are_shared_or_listed(self):
        """pwa_auth.py adds assets to the PWA response only; each must also be
        loaded by course-v3.html for Telegram, or be a recorded exception."""
        baseline = _baseline()
        listed, shared = baseline["pwa_only_assets"], baseline.get("server_shared_assets", {})
        server = (ROOT / "app" / "api" / "pwa_auth.py").read_text(encoding="utf-8")
        course = (STATIC / "course-v3.html").read_text(encoding="utf-8")
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        telegram_route = main.split('@app.get("/course-v3")', 1)[1].split("@app.get", 1)[0]
        telegram_builder = server.split("def miniapp_course_response(", 1)[1].split("\ndef ", 1)[0]
        for url in sorted(set(ASSET_URL.findall(server))):
            stem = url.rsplit(".", 1)[0]
            if stem in course or url in listed:
                continue
            if url in shared:
                # Built into both hosts' course pages by the server: Telegram's
                # route must keep using the shared builder.
                self.assertTrue(shared[url].strip(), f"{url} needs a reason")
                self.assertIn("miniapp_course_response(", telegram_route, url)
                self.assertIn("_pwa_course_runtime()", telegram_builder, url)
                continue
            self.fail(f"{url} is injected only into the PWA course; load it for Telegram too "
                      "or record a platform-exception reason in the baseline")

    def test_listed_exceptions_still_exist(self):
        listed = _baseline()["pwa_only_assets"]
        server = (ROOT / "app" / "api" / "pwa_auth.py").read_text(encoding="utf-8")
        course = (STATIC / "course-v3.html").read_text(encoding="utf-8")
        for name, reason in listed.items():
            self.assertTrue(reason.strip(), f"{name} needs a reason")
            if name.startswith("app/"):
                self.assertTrue((ROOT / name).is_file(), f"{name} no longer exists; remove it from the baseline")
            else:
                self.assertIn(name, server, f"{name} is no longer injected; remove it from the baseline")
                self.assertNotIn(name.rsplit(".", 1)[0], course,
                                 f"{name} is now shared; remove it from the PWA-only list")


if __name__ == "__main__":
    unittest.main()
