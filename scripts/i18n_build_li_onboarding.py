"""Build canonical RU/UZ/TJ Li Panda onboarding copy and option reactions.

Single local-first source: localization/ui/<locale>/li_onboarding.json.
Native Android uses a selected plain-text projection of the same canonical copy.
iOS install and demo-only strings are excluded from native resources.
"""
from __future__ import annotations

import argparse
import json
import html
import re
from xml.sax.saxutils import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCALES = ("uz", "ru", "tj")
NAMESPACE = "li_onboarding"
# Original demo has 66 copy keys; the HSK 3.0 gate adds 3 and paid-choice CTA 1.
COPY_COUNT = 69
INSTALL_KEYS = ("install.title", "install.description", "install.videoLabel", "install.videoFallback", "install.safariHint", "install.safariTitle", "install.step1", "install.step2", "install.step3", "install.step4", "install.note", "install.continue", "install.close", "install.how", "install.heroAlt", "install.back", "install.authWaitTitle", "install.authWaitSubtitle", "install.authSaveTitle", "install.authSaveSubtitle", "install.guideTitle", "install.copyLink", "install.copied",)
# Telegram Mini App -> PWA handoff landing (/iphone-pwa/handoff). It shares the
# install guide with onboarding, so its few strings live in the same catalog.
HANDOFF_KEYS = ("handoff.signingIn", "handoff.failed", "handoff.signIn", "handoff.accountMismatch", "handoff.switchAccount", "handoff.keepAccount",)
TRIAL_OFFER_KEYS = tuple("trialOffer." + key for key in ("start", "activated", "begin", "daily", "streak"))
# E1 and E2 (openspec course-reminder-optin): each copy of a system window goes
# only to its own platform, and the home-screen widget is Android's.
OPTIN_KEYS = ("optin.say", "optin.cta")
OPTIN_IPHONE_KEYS = tuple("optin.ios" + key for key in ("Title", "Text", "Allow", "Deny"))
OPTIN_ANDROID_KEYS = ("optin.androidText", "optin.androidAllow", "optin.androidDeny", "optin.widgetSay", "optin.widgetCta")
SHAPES = {
    "LV20": ("beginner", "hsk1", "hsk2", "hsk3", "hsk4"),
    "LV30": ("nhsk1", "nhsk2", "nhsk3"),
    "GOALS": ("hsk_exam", "daily_communication", "travel", "work_china", "study_china"),
    "TIMES": (5, 10, 15, 20, 30),
    "FOCUS": ("speaking", "listening", "vocabulary", "grammar", "none"),
    "STREAKS": (7, 14, 30, 50),
    "PERKS": ("mic", "exam", "infinity"),
}
PRO_GOAL_KEYS = tuple(f"proGoal.{goal}.{field}"
    for goal in SHAPES["GOALS"] for field in ("title", "subtitle"))
FIELDS = {
    "LV20": ("hd", "s", "say"),
    "LV30": ("hd", "s", "say"),
    "GOALS": ("hd", "s", "say"),
    "TIMES": ("say",),
    "FOCUS": ("hd", "say"),
    "STREAKS": ("len", "say"),
    "PERKS": ("t", "s"),
}
STATIC_HEADINGS = {
    "LV20": {"hsk1": "HSK 1", "hsk2": "HSK 2", "hsk3": "HSK 3", "hsk4": "HSK 4"},
    "LV30": {"nhsk1": "HSK 1", "nhsk2": "HSK 2", "nhsk3": "HSK 3"},
}
OUTPUT = "app/static/course_v3_data/hsk-li-onboarding-i18n.js"


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)


def read_sources(root: Path = ROOT) -> dict[str, dict[str, str]]:
    result = {}
    for lang in LOCALES:
        file = root / "localization/ui" / lang / (NAMESPACE + ".json")
        data = json.loads(file.read_text(encoding="utf-8"))
        if (type(data) is not dict or set(data) !=
                {"schema_version", "namespace", "locale", "messages"} or
                data["schema_version"] != 1 or
                data["locale"] != lang or data["namespace"] != NAMESPACE):
            raise ValueError("invalid Li locale source " + lang)
        messages = data["messages"]
        if (type(messages) is not dict or
                any(type(k) is not str or type(v) is not str or not v.strip()
                    for k, v in messages.items())):
            raise ValueError("invalid Li messages " + lang)
        result[lang] = messages
    keys = set(result["ru"])
    if any(set(result[lang]) != keys for lang in LOCALES):
        raise ValueError("Li locale key parity mismatch")
    copy_keys = {key for key in keys if key.startswith("copy.")}
    if len(copy_keys) != COPY_COUNT:
        raise ValueError("Li canonical copy count changed")
    required = set(copy_keys) | set(INSTALL_KEYS) | set(PRO_GOAL_KEYS) | set(HANDOFF_KEYS) | set(TRIAL_OFFER_KEYS)
    required.update(OPTIN_KEYS, OPTIN_IPHONE_KEYS, OPTIN_ANDROID_KEYS)
    for group, codes in SHAPES.items():
        for code in codes:
            for field in FIELDS[group]:
                if field == "hd" and code in STATIC_HEADINGS.get(group, {}):
                    continue
                required.add(f"{group}.{code}.{field}")
    if keys != required:
        raise ValueError("Li onboarding option catalog changed: " + repr(sorted(keys ^ required)))
    # Canonical text is exact from the supplied user demo; tags are only
    # intended in fixed copy fields, not in option keys/DOM attributes.
    for key in keys:
        if not key.startswith("copy."):
            if any("<" in result[lang][key] or ">" in result[lang][key] for lang in LOCALES):
                raise ValueError("unexpected Li option HTML " + key)
    return result


def output_files(catalogs: dict[str, dict[str, str]]) -> dict[str, str]:
    copy = {
        lang: {
            key.removeprefix("copy."): value
            for key, value in source.items() if key.startswith("copy.") or key in INSTALL_KEYS or key in PRO_GOAL_KEYS or key in HANDOFF_KEYS or key in TRIAL_OFFER_KEYS or key in OPTIN_KEYS + OPTIN_IPHONE_KEYS
        }
        for lang, source in catalogs.items()
    }
    options = {}
    for group, codes in SHAPES.items():
        items = []
        for code in codes:
            row = {("i" if group == "PERKS" else "k"): code}
            for field in FIELDS[group]:
                static = STATIC_HEADINGS.get(group, {}).get(code) if field == "hd" else None
                row[field] = static if static is not None else {
                    lang: catalogs[lang][f"{group}.{code}.{field}"] for lang in LOCALES
                }
            items.append(row)
        options[group] = items
    contents = (
        "/* Generated by scripts/i18n_build_li_onboarding.py; do not edit. */\n"
        '"use strict";\n'
        'if (typeof window !== "undefined") {\n'
        "  window.HSKAI_LI_I18N = " + _json(copy) + ";\n"
        "  window.HSKAI_LI_OPTIONS = " + _json(options) + ";\n"
        "}\n"
    )
    outputs = {OUTPUT: contents}
    native_copy = {"timeQ", "timeSub", "min", "focusQ", "focusSub", "streakQ", "days", "cont", "back", "first", "later", "proTitle", "proBody", "proCta", "noCharge", "trialOn", "multiHint", "t1", "t1s", "t2", "t2s", "t3", "t3s"}
    native_copy.update({"accountTitle", "firstTime", "haveAccount", "hello", "intro", "profile", "signupTitle", "signupSub"})
    # Native parity uses the live PWA scenes, not new platform-specific copy.
    native_copy.update({"ask", "askGoal", "askVersion", "levelHint", "goalHint", "versionHint",
                        "hsk20Note", "hsk30Note", "loadCourse", "loadCourseText", "loadLesson",
                        "loadLessonText", "habit", "streakCta", "endNote", "close", "letsGo",
                        "gotIt", "hello1", "hello1py", "hello1tr", "voiceTr", "voiceMe",
                        "q1", "optA", "optB", "optOk", "noAds"})
    for lang, tag in (("uz", "values"), ("ru", "values-ru"), ("tj", "values-tg")):
        rows = []
        for key, value in sorted(catalogs[lang].items()):
            if not (key.startswith(("LV20.", "LV30.", "GOALS.", "FOCUS.", "TIMES.", "STREAKS.", "proGoal."))
                    or key in set(TRIAL_OFFER_KEYS) - {"trialOffer.start"}
                    or key in OPTIN_KEYS + OPTIN_ANDROID_KEYS
                    or key in {"copy." + item for item in native_copy}):
                continue
            name = "li_" + re.sub(r"[^a-z0-9_]", "_", key.lower())
            plain = html.unescape(re.sub(r"<[^>]*>", "", value)).replace("\u00a0", " ")
            text = escape(plain).replace("'", "\\'").replace('"', '\\"')
            rows.append(f'    <string name="{name}" formatted="false">{text}</string>')
        outputs[f"android/app/src/main/res/{tag}/li_onboarding.xml"] = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<!-- Generated by i18n_build_li_onboarding.py; edit canonical li_onboarding.json. -->\n'
            '<resources>\n' + "\n".join(rows) + '\n</resources>\n')
    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    args = parser.add_mutually_exclusive_group(required=True)
    args.add_argument("--write", action="store_true")
    args.add_argument("--check", action="store_true")
    options = parser.parse_args()
    generated = output_files(read_sources(ROOT))
    changed = []
    for path, content in generated.items():
        output = ROOT / path
        if not output.is_file() or output.read_text(encoding="utf-8") != content:
            changed.append(path)
            if options.write:
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(content, encoding="utf-8")
    if options.check and changed:
        raise SystemExit("Stale Li onboarding bundles: " + ", ".join(changed))
    print("Li onboarding canonical catalogs:", len(LOCALES), "locales;",
          len(changed), "stale" if options.check else "written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
