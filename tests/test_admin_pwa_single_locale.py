
"""Keep the Admin interface Uzbek Cyrillic without narrowing learner content."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import unicodedata
import unittest


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "app/static/admin-pwa"
PREFIX = "ui.admin_pwa."
ALLOWED = (
    "HSK", "AI", "Pro", "PWA", "Android", "Telegram", "Mini App", "MCP", "ID",
    "QR", "CSV", "JSON", "Apple", "Google", "iPhone", "Lava", "Visa", "Alipay",
    "WeChat", "Push", "@username",
    # Android distribution channels as written in the Penpot "Admin PWA" file
    # ("Google Play сиёсати устувор", "PWA + Android Direct"), 2026-12-20.
    "Google Play", "Play", "Direct",
)
# These are structural spans, not extra UI words: interpolation, markup
# syntax, entities and the actual URL/service address.
STRUCTURAL = (
    r"\{[A-Za-z_][A-Za-z0-9_]*\}|</?[A-Za-z][^<>]*>|"
    r"&(?:#[xX]?[A-Za-z0-9]+|[A-Za-z][A-Za-z0-9]+);|"
    r"https?://[^\s<>{}]+|(?<![\w.@-])lava\.top(?![\w.-])"
)
LITERALS = "|".join(re.escape(word) for word in sorted(ALLOWED, key=len, reverse=True))
PROTECTED = re.compile(rf"{STRUCTURAL}|(?<![A-Za-z0-9_@])(?:{LITERALS})(?![A-Za-z0-9_])")


def has_unapproved_latin(text):
    return any("LATIN" in unicodedata.name(char, "") for char in PROTECTED.sub("", text))


def read_global(script, marker):
    return json.loads(script.split(marker, 1)[1].splitlines()[0].removesuffix(";"))


class AdminPwaSingleLocaleTests(unittest.TestCase):
    def test_admin_bundle_is_uzbek_cyrillic_but_learner_bundle_keeps_all_locales(self):
        admin = read_global((ASSETS / "catalog.js").read_text(encoding="utf-8"),
                            "window.HSKAI_ADMIN_I18N=")
        self.assertEqual(set(admin), {"uz"})
        learner_path = ROOT / "app/static/course_v3_data/hsk-miniapp-i18n.js"
        learner = read_global(learner_path.read_text(encoding="utf-8"), "var messages=")
        self.assertEqual(set(learner), {"uz", "ru", "tj"})
        self.assertEqual(set(learner["uz"]), set(learner["ru"]))
        self.assertEqual(set(learner["uz"]), set(learner["tj"]))
        for locale in ("uz", "ru", "tj"):
            file = ROOT / f"localization/ui/{locale}/miniapp.json"
            messages = json.loads(file.read_text(encoding="utf-8"))["messages"]
            only_admin = {key.removeprefix(PREFIX): value for key, value in messages.items()
                          if key.startswith(PREFIX)}
            if locale == "uz":
                self.assertEqual(admin["uz"], only_admin)
            else:
                self.assertEqual(only_admin, {}, locale)
            self.assertEqual(learner[locale], {key: value for key, value in messages.items()
                                               if not key.startswith(PREFIX)})
        self.assertEqual({name: admin["uz"][name] for name in ("close", "logout", "retry", "loading")},
                         {"close": "Ёпиш", "logout": "Чиқиш", "retry": "Қайта уриниш",
                          "loading": "Юкланмоқда…"})
        unexpected = sorted(key for key, text in admin["uz"].items() if has_unapproved_latin(text))
        self.assertEqual(unexpected, [])

    def test_admin_and_mcp_shells_have_no_language_setting_but_keep_content_selectors(self):
        for filename in ("index.html", "mcp-consent.html", "mcp-status.html"):
            with self.subTest(filename=filename):
                html = (ASSETS / filename).read_text(encoding="utf-8")
                self.assertIn('<html lang="uz-Cyrl">', html)
                self.assertNotIn('id="mcp-locale"', html)
                self.assertNotIn('class="locale-select"', html)
        for filename in ("app.js", "mcp-consent.js"):
            with self.subTest(filename=filename):
                runtime = (ASSETS / filename).read_text(encoding="utf-8")
                self.assertNotIn("hsk-admin-locale", runtime)
                self.assertIn("window.HSKAI_ADMIN_I18N?.uz", runtime)
        app = (ASSETS / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("drawerLocale", app)
        self.assertNotIn("languageSelect(", app)
        self.assertIn('id="noticeLanguage"', app)
        self.assertIn("select('newAdLanguage','language',[['uz','UZ'],['ru','RU'],['tj','TJ']", app)
        self.assertIn("['uz','ru','tj']", app)

    def test_fixed_push_copy_keeps_the_category_and_never_uses_delivery_payload_text(self):
        # Execute the public worker's push handler with a stub registration.
        # No real notification, network, service worker or provider is used.
        worker = str(ASSETS / "sw.js")
        js = r'''
const fs = require('node:fs');
const vm = require('node:vm');
const handlers = {};
const calls = [];
const mock = {
  addEventListener: (name, handler) => { handlers[name] = handler; },
  registration: {showNotification: (title, options) => {
    calls.push({title, body: options.body, path: options.data.path});
    return Promise.resolve();
  }},
};
vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), {self: mock}, {timeout: 1000});
for (const source of ['payment','android','technical','diagnostic','bot','release']) {
  handlers.push({
    data: {json: () => ({kind: 'important', source, title: 'Ignore this title', body: 'Ignore this body'})},
    waitUntil: () => {},
  });
}
handlers.push({data: {json: () => ({kind: 'reopened', source: 'diagnostic'})}, waitUntil: () => {}});
handlers.push({data: null, waitUntil: () => {}});
process.stdout.write(JSON.stringify(calls));
'''
        result = subprocess.run(["node", "-e", js, worker], check=True, capture_output=True,
                                text=True, timeout=10)
        delivered = json.loads(result.stdout)
        self.assertEqual(len(delivered), 8)
        self.assertEqual(delivered[0]["title"], "🧾 Янги тўлов чеки")
        self.assertEqual(delivered[6]["title"], "🔁 Тузатилган хато яна такрорланди")
        self.assertEqual(delivered[7]["title"], "HSK AI · Бошқарув")
        for index, item in enumerate(delivered):
            self.assertFalse(has_unapproved_latin(item["title"]), item["title"])
            self.assertFalse(has_unapproved_latin(item["body"]), item["body"])
            self.assertEqual(item["path"], "/admin/?inbox=diagnostic" if index in (3, 6)
                             else "/admin/?inbox=1")
