"""Exact user-demo Li Panda copy and local-first generated catalog contract."""
import hashlib
import json
import re
import unittest
from pathlib import Path

from scripts import i18n_build_li_onboarding as li


class LiOnboardingCanonicalCatalogTests(unittest.TestCase):
    def test_all_three_locales_have_exact_demo_copy_and_reactions(self):
        sources = li.read_sources()
        self.assertEqual(set(sources), {"uz", "ru", "tj"})
        self.assertEqual(len({k for k in sources["ru"] if k.startswith("copy.")}), 69)
        self.assertEqual(sources["uz"]["copy.firstTime"], "HSK AI'da birinchi marta")
        self.assertEqual(sources["ru"]["copy.loadCourse"], "Загружаем курс…")
        self.assertEqual(sources["tj"]["STREAKS.14.say"],
                         "Ду ҳафта — ин дигар тасодуф нест!")

    def test_final_profile_keeps_original_user_demo_speech_in_three_languages(self):
        source = li.read_sources()
        expected = {
            "uz": "Progressingizni yo'qotmang! Keling, sizga profil ochamiz.",
            "ru": "Не потеряйте свой прогресс! Давайте создадим вам профиль.",
            "tj": "Пешрафти худро гум накунед! Биёед, барои шумо профил созем.",
        }
        for lang, message in expected.items():
            with self.subTest(lang=lang):
                self.assertEqual(source[lang]["copy.profile"], message)

    def test_home_screen_guide_strings_are_canonical_in_three_languages(self):
        sources = li.read_sources()
        for lang in ("uz", "ru", "tj"):
            for key in li.INSTALL_KEYS:
                self.assertTrue(sources[lang][key].strip(), (lang, key))
        self.assertEqual(len(li.INSTALL_KEYS), 23)
        self.assertEqual(len(li.PRO_GOAL_KEYS), 10)
        for lang in ("uz", "ru", "tj"):
            for key in li.PRO_GOAL_KEYS:
                self.assertTrue(sources[lang][key].strip(), (lang, key))
        self.assertEqual(len({k for k in sources["uz"] if k.startswith("copy.")}), 69)

    def test_the_reminder_and_widget_screens_ship_only_what_each_phone_shows(self):
        sources = li.read_sources()
        files = li.output_files(sources)
        web = files[li.OUTPUT]
        android = "".join(text for path, text in files.items() if str(path).endswith(".xml"))
        own = {"iphone": li.OPTIN_IPHONE_KEYS, "android": li.OPTIN_ANDROID_KEYS}
        self.assertEqual({key for keys in own.values() for key in keys} | set(li.OPTIN_KEYS),
                         {key for key in sources["uz"] if key.startswith("optin.")})
        for lang in ("uz", "ru", "tj"):
            for key in (*li.OPTIN_KEYS, *li.OPTIN_IPHONE_KEYS, *li.OPTIN_ANDROID_KEYS):
                self.assertTrue(sources[lang][key].strip(), (lang, key))
        for key in (*li.OPTIN_KEYS, *li.OPTIN_IPHONE_KEYS):
            self.assertIn(json.dumps(sources["tj"][key], ensure_ascii=False), web)
        for key in li.OPTIN_ANDROID_KEYS:
            self.assertNotIn(json.dumps(sources["tj"][key], ensure_ascii=False), web)
        for key in (*li.OPTIN_KEYS, *li.OPTIN_ANDROID_KEYS):
            self.assertIn('"li_' + key.replace(".", "_").lower() + '"', android)
        for key in li.OPTIN_IPHONE_KEYS:
            self.assertNotIn('"li_' + key.replace(".", "_").lower() + '"', android)

    def test_telegram_handoff_landing_strings_are_canonical_in_three_languages(self):
        sources = li.read_sources()
        self.assertEqual(len(li.HANDOFF_KEYS), 6)
        bundle = li.output_files(sources)[li.OUTPUT]
        script = Path("app/static/iphone-pwa-handoff.js").read_text(encoding="utf-8")
        used = set(re.findall(r'"(handoff\.[A-Za-z]+)"', script))
        # The landing page may only name strings the catalog really ships.
        self.assertEqual(used, set(li.HANDOFF_KEYS))
        for lang in ("uz", "ru", "tj"):
            for key in li.HANDOFF_KEYS:
                self.assertTrue(sources[lang][key].strip(), (lang, key))
                self.assertIn(json.dumps(sources[lang][key], ensure_ascii=False), bundle)
        for key in ("handoff.accountMismatch", "handoff.switchAccount"):
            for lang in ("uz", "ru", "tj"):
                # This same landing now serves verified Android and Mini App
                # accounts, including Google-only Android users.
                self.assertNotIn("Telegram", sources[lang][key])
                self.assertIn({"uz": "Ilovadagi", "ru": "приложения", "tj": "барнома"}[lang].lower(),
                              sources[lang][key].lower())

    def test_hsk30_access_gate_is_localized_without_changing_original_demo(self):
        sources = li.read_sources()
        keys = ("copy.hsk30AccessNeeded", "copy.hsk30OpenInCourse", "copy.hsk30Use20")
        for lang in ("uz", "ru", "tj"):
            with self.subTest(lang=lang):
                for key in keys:
                    self.assertIn("HSK", sources[lang][key])
                self.assertIn("3.0", sources[lang]["copy.hsk30AccessNeeded"])

    def test_generated_bundle_matches_reviewed_local_sources(self):
        output = li.output_files(li.read_sources())
        for relative, data in output.items():
            self.assertEqual((Path(relative)).read_text(encoding="utf-8"), data)

    def test_android_art_is_exported_from_current_original_pwa_renderer(self):
        # ALR-28: only the streak flame is a bundled export; the Panda is the
        # one canonical model on Android (no exported Li panda images).
        manifest = json.loads(Path("android/tools/li_onboarding_art.json").read_text())
        source = Path(manifest["source"]).read_text()
        flame = source[source.index("function flame()"):source.index("function books()")]
        self.assertEqual(hashlib.sha256(flame.encode()).hexdigest(), manifest["renderer_sha256"])
        self.assertEqual(list(manifest["images"]), ["android/app/src/main/res/drawable-nodpi/li_streak_flame.png"])
        for path, digest in manifest["images"].items():
            data = Path(path).read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, path)

    def test_guest_li_install_assets_use_current_versioned_blobs(self):
        # The guest Li page is outside the shared cache-token generator.
        # Stale versions make Safari PWA Cache First serve old UI and copy.
        html = Path("app/static/course_v3_li_onboarding.html").read_text(encoding="utf-8")
        for asset in ("li-onboarding-install.js", "li-onboarding-install.css",
                      "hsk-li-onboarding-i18n.js"):
            raw = (Path("app/static/course_v3_data") / asset).read_bytes()
            digest = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii")
                                  + b"\0" + raw).hexdigest()[:12]
            pattern = rf'(?:href|src)="/course_v3_data/{re.escape(asset)}\?v=\d{{8}}-{digest}"'
            self.assertRegex(html, pattern, asset)

    def test_visual_demo_pinned_and_real_app_uses_catalog_not_copy_duplicates(self):
        demo = Path("docs/onboarding-li/DEMO_REFERENCE_ONLY.html").read_bytes()
        self.assertEqual(hashlib.sha256(demo).hexdigest(),
                         "767c2de59116229dab9304e3036ae589399379340013f1d137eae7df82644b30")
        html = Path("app/static/course_v3_li_onboarding.html").read_text(encoding="utf-8")
        self.assertIn("hsk-li-onboarding-i18n.js?v=", html)
        self.assertIn("var T=window.HSKAI_LI_I18N||{};", html)
        self.assertNotIn('accountTitle:"У вас есть аккаунт', html)
        self.assertIn("window.HSKAI_LI_OPTIONS", html)


class PwaTrialCopyTests(unittest.TestCase):
    def test_trial_copy_has_localized_time_placeholders_and_exact_native_projection(self):
        sources = li.read_sources()
        generated = li.output_files(sources)
        for language, messages in sources.items():
            for key in li.TRIAL_OFFER_KEYS:
                self.assertIn(json.dumps(messages[key], ensure_ascii=False), generated[li.OUTPUT])
            self.assertEqual(re.findall(r"\{\w+\}", messages["trialOffer.daily"]), ["{minutes}"])
            self.assertEqual(re.findall(r"\{\w+\}", messages["trialOffer.streak"]), ["{days}"])
            self.assertIn("0.00$", messages["trialOffer.start"])
        for path, text in generated.items():
            if path.startswith("android/"):
                self.assertIn('name="li_trialoffer_daily"', text)
                self.assertIn('name="li_trialoffer_streak"', text)
                self.assertIn('name="li_trialoffer_activated"', text)
                self.assertNotIn('name="li_trialoffer_start"', text)
                self.assertNotIn('name="li_install_', text)
