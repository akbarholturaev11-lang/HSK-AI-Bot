"""Home presence v1: the platform-neutral projection and its shared goldens.

The frame for both widgets, the launcher icon and the tap comes from one
learner state. These checks pin the priority order, the stable pick, the
engine boundaries and the localization keys every client maps.
"""
import json
import re
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
from dataclasses import replace
from datetime import date
from pathlib import Path

from app.services import home_presence as hp
from scripts.export_home_presence_goldens import TARGET, output

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "android/app/src/main/java/com/pomp/hskai/widget/WidgetVisualState.kt"
LOCALES = ("values", "values-ru", "values-tg")
MANIFEST = ROOT / "android/app/src/main/AndroidManifest.xml"
CONTRACT = ROOT / "docs/smart-reminders/panda-widgets-icons/HOME_PRESENCE_CONTRACT.md"
WIDGETS = ROOT / "android/app/src/main/java/com/pomp/hskai/widget"
ICON_ALIASES = {"default": ".MainActivity", "waiting": ".LauncherWaiting",
                "evening": ".LauncherEvening", "at_risk": ".LauncherAtRisk", "frozen": ".LauncherFrozen",
                "repair": ".LauncherRepair", "inactive_1": ".LauncherInactive1",
                "inactive_2": ".LauncherInactive2", "inactive_3": ".LauncherInactive3"}


def facts(**values):
    base = dict(access="active", state="DAY", local_date=date(2026, 12, 22), minute=600,
                key="00000000-0000-4000-8000-000000000001", streak=4, xp=240)
    base.update(values)
    return hp.PresenceFacts(**base)


def card_backgrounds():
    """Neutral background key -> the gradient the Android cards draw for it."""
    source = (WIDGETS / "HomePresenceResources.kt").read_text(encoding="utf-8")
    pairs = re.findall(r'"(\w+)" to R\.drawable\.((?:widget|presence)_bg_\w+)', source)
    return {key: ROOT / "android/app/src/main/res/drawable" / (name + ".xml") for key, name in pairs}


def contrast(one, two):
    def luminance(colour):
        parts = [part / 255 for part in colour]
        parts = [p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
    low, high = sorted((luminance(one), luminance(two)))
    return (high + 0.05) / (low + 0.05)


def android_names(locale):
    names = set()
    for path in (ROOT / "localization/android/main" / locale).glob("*.xml"):
        names.update(node.attrib["name"] for node in ET.parse(path).getroot() if "name" in node.attrib)
    return names


class HomePresenceTests(unittest.TestCase):
    def test_android_goldens_are_current(self):
        self.assertEqual((ROOT / TARGET).read_text(encoding="utf-8"), output())

    def test_every_catalog_key_exists_in_all_three_languages(self):
        keys = {key for looks in hp.CATALOG.values() for look in looks for key in (look.line, look.short) if key}
        keys |= {"presence_streak_days"}
        for locale in LOCALES:
            with self.subTest(locale=locale):
                self.assertEqual(keys - android_names(locale), set())
        self.assertEqual({look.pose for looks in hp.CATALOG.values() for look in looks} - set(hp.POSES), set())
        self.assertEqual(set(hp.BACKGROUND), set(hp.CATALOG))
        for state in hp.CATALOG:
            with self.subTest(state=state):
                self.assertIn(hp.BACKGROUND[state], card_backgrounds())

    def test_text_is_readable_on_every_card(self):
        def rgb(code):
            return [int(code[-6:][at:at + 2], 16) for at in (0, 2, 4)]

        source = (WIDGETS / "HomePresenceWidgets.kt").read_text(encoding="utf-8")
        inks = {key: pair for key, *pair in
                re.findall(r'"(\w+)" to \(0x(\w{8})\.toInt\(\) to 0x(\w{8})\.toInt\(\)\)', source)}
        self.assertEqual(set(inks), set(hp.BACKGROUND.values()))
        for key, pair in inks.items():
            shape = card_backgrounds()[key].read_text(encoding="utf-8")
            stops = [rgb(re.search(name + r'="#(\w+)"', shape).group(1)) for name in ("startColor", "endColor")]
            self.assertIn('android:angle="270"', shape)
            self.assertNotIn("centerColor", shape)
            # Text sits between 5% and 80% of the card height; it is 10-32 sp, so
            # the small-text threshold counts for all of it.
            for step in range(16):
                at = 0.05 + step * 0.05
                ground = [one + (two - one) * at for one, two in zip(*stops)]
                for ink in pair:
                    with self.subTest(background=key, ink=ink, at=round(at, 2)):
                        self.assertGreaterEqual(contrast(rgb(ink), ground), 4.5)

    def test_access_outranks_everything_and_hides_the_count(self):
        for access, state in (("unlinked", "signed_out"), ("stale", "offline"), ("foundation", "foundation")):
            frame = hp.project(facts(access=access, state="CRITICAL", at_risk=True, secured=True, streak=40))
            self.assertEqual(frame["state"], state)
            self.assertIsNone(frame["small"]["count"])
            self.assertEqual(frame["small"]["flame"], "none")
            self.assertEqual(frame["medium"]["calendar"], [])
            self.assertEqual(frame["icon"], "default")

    def test_a_secured_day_wins_over_freeze_repair_and_urgency(self):
        frozen = ((date(2026, 12, 21), "freeze"), (date(2026, 12, 22), "studied"))
        frame = hp.project(facts(secured=True, state="CRITICAL", at_risk=False, recent_days=frozen,
                                 repair_until=date(2026, 12, 23), lesson_in_progress=True))
        self.assertEqual((frame["state"], frame["icon"], frame["action"]), ("secured", "default", "open_course"))
        self.assertEqual(frame["medium"]["calendar"][-1], {"date": "2026-12-22", "weekday": 2,
                                                            "kind": "studied", "today": True})

    def test_today_is_never_drawn_as_studied_before_the_server_says_so(self):
        early = ((date(2026, 12, 22), "studied"),)
        frame = hp.project(facts(secured=False, recent_days=early))
        self.assertEqual(frame["medium"]["calendar"][-1]["kind"], "none")

    def test_the_pick_is_stable_per_day_and_install(self):
        first = hp.project(facts(secured=True, state="COMPLETED"))
        self.assertEqual(first, hp.project(facts(secured=True, state="COMPLETED", minute=1300)))
        days = {hp.project(facts(secured=True, state="COMPLETED", local_date=date(2026, 12, d)))["small"]["key"]
                for d in range(1, 29)}
        self.assertGreater(len(days), 1)

    def test_one_day_never_shows_the_same_panda_or_line_twice(self):
        # Along the clock path of an unfinished day no pose or line comes back,
        # for any install and day; the choice needs no memory of earlier draws.
        engine = {"calm": "DAY", "waiting": "WAITING", "evening": "EVENING", "late": "LATE", "final": "CRITICAL"}
        self.assertEqual(tuple(engine), hp.DAY_PATH)
        for n in range(400):
            key = "00000000-0000-4000-8000-%012d" % n
            day = date.fromordinal(date(2026, 1, 1).toordinal() + n % 365)
            seen, path = [], []
            for state in hp.DAY_PATH:
                frame = hp.project(facts(key=key, local_date=day, state=engine[state]))
                self.assertEqual(frame["state"], state)
                index = int(frame["small"]["key"].rsplit(".", 1)[1])
                look = hp.CATALOG[state][index]
                path.append(index)
                with self.subTest(key=key, state=state):
                    self.assertNotIn(look.pose, seen)
                    self.assertNotIn(look.line, seen)
                seen += [look.pose, look.line]
            self.assertEqual(path, [hp.pick(key, day, state) for state in hp.DAY_PATH])
        # Each step has its own faces today, so the hash is never bent. The rule still
        # holds when a later look shares a pose with an earlier step of the day.
        shared = {"late": (hp.Look("bored", "a"), hp.Look("protect", "b"))}
        bent = 0
        with mock.patch.dict(hp.CATALOG, shared):
            for n in range(60):
                day, key = date(2026, 12, 22), "shared-%d" % n
                evening, late = (hp.CATALOG[s][hp.pick(key, day, s)].pose for s in ("evening", "late"))
                self.assertNotEqual((evening, late), ("bored", "bored"))
                bent += evening == "bored" and hp.fnv1a("%s|2026-12-22|late" % key) % 2 == 0
        self.assertGreater(bent, 0)
        self.assertEqual(hp.pick("k", date(2026, 12, 22), "secured"),
                         hp.fnv1a("k|2026-12-22|secured") % len(hp.CATALOG["secured"]))

    def test_fnv1a_matches_the_engine_reference_values(self):
        self.assertEqual(hp.fnv1a(""), 2_166_136_261)
        self.assertEqual(hp.fnv1a("a"), 0xE40C292C)

    def test_recompute_uses_only_the_engine_boundaries(self):
        before = facts(phase="before_study", study_minute=1140, minute=600)
        self.assertEqual(hp.project(before)["recompute_minute"], 1140)
        # 300 minutes to midnight: .33 -> 99, .66 -> 198, .85 -> 255.
        marks = [hp.project(replace(before, state="WAITING", minute=m))["recompute_minute"]
                 for m in (1140, 1238, 1239, 1338, 1395)]
        self.assertEqual(marks, [1239, 1239, 1338, 1395, None])
        self.assertIsNone(hp.project(facts(study_minute=None, minute=1380))["recompute_minute"])
        self.assertIsNone(hp.project(replace(before, secured=True))["recompute_minute"])

    def test_the_last_hour_is_the_reminder_card_s_condition(self):
        """One rule for the card and the widgets: whoever may see the clock sees it on both."""
        tonight = facts(countdown=True, minute=1380)
        self.assertEqual(hp.project(tonight)["state"], "last_hour")
        for name, change in {"switched off": {"countdown": False}, "freeze": {"freezes": 1},
                             "no streak": {"streak": 0}, "studied": {"secured": True}, "stale": {"access": "stale"},
                             "rest": {"phase": "paused"}, "quiet": {"phase": "quiet"}, "early": {"minute": 1379}}.items():
            with self.subTest(name=name):
                frame = hp.project(replace(tonight, **change))
                self.assertNotEqual(frame["state"], "last_hour")
                self.assertFalse(frame["countdown"])
        # Whatever the engine's own step is, the hour starts at 23:00 and is redrawn exactly then.
        for state in hp.ENGINE_STATES[:-1]:
            frame = hp.project(replace(tonight, state=state, lesson_in_progress=True))
            self.assertEqual((frame["state"], frame["countdown"], frame["action"]), ("last_hour", True, "resume_lesson"))
            self.assertEqual(hp.project(replace(tonight, state=state, minute=1200))["recompute_minute"], 1380)
        self.assertIsNone(hp.project(tonight)["recompute_minute"])
        self.assertIsNone(hp.project(replace(tonight, minute=1200, freezes=1))["recompute_minute"])
        source = (WIDGETS / "HomePresence.kt").read_text(encoding="utf-8")
        self.assertIn("const val LAST_HOUR_MINUTE = 23 * 60", source)

    def test_engine_and_reference_share_the_urgency_steps(self):
        engine = ENGINE.read_text(encoding="utf-8")
        self.assertIn("val URGENCY_STEPS = listOf(%s)" % ", ".join(str(step) for step in hp.URGENCY_STEPS), engine)

    def test_frozen_and_repair_states_follow_the_server_facts(self):
        frozen = hp.project(facts(streak=5, recent_days=((date(2026, 12, 21), "freeze"),)))
        self.assertEqual((frozen["state"], frozen["icon"], frozen["small"]["flame"], frozen["small"]["badge"]),
                         ("frozen", "frozen", "frozen", "snow"))
        repair = hp.project(facts(streak=0, repair_until=date(2026, 12, 22), repair_streak=12))
        self.assertEqual((repair["state"], repair["icon"], repair["action"]), ("repairable", "repair", "open_course"))
        self.assertEqual(repair["small"]["line"], {"key": "presence_line_repair", "args": [12]})
        expired = hp.project(facts(streak=0, repair_until=date(2026, 12, 21), repair_streak=12))
        self.assertEqual(expired["state"], "start")

    def test_a_freeze_never_hides_tonight_s_risk(self):
        # Yesterday's freeze is news until the engine's evening step. After it the
        # streak can break again at midnight, so the urgency speaks.
        kept = ((date(2026, 12, 21), "freeze"),)
        seen = []
        for state in ("DAY", "WAITING", "EVENING", "LATE", "CRITICAL"):
            frame = hp.project(facts(streak=5, recent_days=kept, state=state, at_risk=state != "DAY",
                                     phase="study_time_reached", study_minute=1140, minute=1150))
            seen.append((frame["state"], frame["icon"], frame["small"]["flame"]))
            self.assertEqual(frame["medium"]["calendar"][3]["kind"], "freeze")
            self.assertIsNotNone(frame["recompute_minute"])
        self.assertEqual(seen, [("frozen", "frozen", "frozen"), ("frozen", "frozen", "frozen"),
                                ("evening", "evening", "risk"), ("late", "at_risk", "risk"),
                                ("final", "at_risk", "risk")])

    def test_a_long_break_has_its_own_varied_looks(self):
        # Someone away for weeks sees the widget every day: one picture would go stale.
        for band in (1, 2, 3):
            state = "inactive_%d" % band
            looks = hp.CATALOG[state]
            self.assertGreaterEqual(len(looks), 3)
            self.assertEqual(len({look.pose for look in looks}), len(looks))
            seen = {hp.pick("one-learner", date.fromordinal(date(2026, 1, 1).toordinal() + n), state) for n in range(30)}
            self.assertEqual(seen, set(range(len(looks))))

    def test_a_paused_lesson_waits_for_dated_and_returning_states(self):
        paused = facts(streak=0, lesson_in_progress=True)
        self.assertEqual(hp.project(paused)["state"], "lesson_paused")
        # The repair window closes in two days; the open lesson is still there after it.
        self.assertEqual(hp.project(replace(paused, repair_until=date(2026, 12, 23), repair_streak=9))["state"],
                         "repairable")
        for band in (1, 2, 3):
            back = hp.project(replace(paused, return_band=band))
            self.assertEqual((back["state"], back["icon"], back["action"]),
                             ("inactive_%d" % band, "inactive_%d" % band, "open_lesson"))

    def test_quiet_unknown_days_never_invent_risk(self):
        for state in ("MORNING", "DAY", "COMPLETED"):
            frame = hp.project(facts(state=state))
            self.assertEqual((frame["state"], frame["icon"], frame["small"]["flame"]), ("calm", "default", "calm"))

    def test_every_frame_uses_only_contract_values(self):
        golden = json.loads((ROOT / TARGET).read_text(encoding="utf-8"))
        self.assertEqual(golden["catalog"], hp.catalog_json())
        for case in golden["cases"]:
            frame = case["frame"]
            with self.subTest(case=case["name"]):
                self.assertIn(frame["icon"], hp.ICONS)
                self.assertIn(frame["action"], hp.ACTIONS)
                for size in ("small", "medium"):
                    self.assertRegex(frame[size]["key"], r"^%s\.[a-z_0-9]+\.\d+$" % size)
                    self.assertIn(frame[size]["pose"], hp.POSES)
                for row in frame["medium"]["calendar"]:
                    self.assertIn(row["kind"], hp.CALENDAR_KINDS)
                # No platform resource, intent or account identifier in the shared frame.
                self.assertIsNone(re.search(r"R\.|Intent|Activity|user_id|telegram", json.dumps(frame)))

    def test_dynamic_icon_switch_needs_the_flag_and_the_allowlist(self):
        class Settings:
            ANDROID_DYNAMIC_APP_ICON_ENABLED = True
            ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS = "3,x"

        class User:
            id = 3

        self.assertFalse(hp.home_presence_flags(Settings, User)["dynamic_icon"])
        Settings.ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS = " 3 , 4"
        self.assertTrue(hp.home_presence_flags(Settings, User)["dynamic_icon"])
        Settings.ANDROID_DYNAMIC_APP_ICON_ENABLED = False
        self.assertFalse(hp.home_presence_flags(Settings, User)["dynamic_icon"])
        self.assertFalse(hp.home_presence_flags(object(), User)["dynamic_icon"])
        # The countdown is another module's answer; it is only carried here.
        self.assertFalse(hp.home_presence_flags(Settings, User)["countdown"])
        self.assertTrue(hp.home_presence_flags(Settings, User, countdown=True)["countdown"])

    def test_manifest_has_one_enabled_launcher_entry(self):
        android = "{http://schemas.android.com/apk/res/android}"
        app = ET.parse(MANIFEST).getroot().find("application")

        def launches(node):
            return any(c.attrib.get(android + "name") == "android.intent.category.LAUNCHER"
                       for f in node.findall("intent-filter") for c in f.findall("category"))

        for activity in app.findall("activity"):
            self.assertFalse(launches(activity), activity.attrib.get(android + "name"))
        aliases = {a.attrib[android + "name"]: a for a in app.findall("activity-alias") if launches(a)}
        self.assertEqual(set(aliases), set(ICON_ALIASES.values()))
        enabled = [name for name, alias in aliases.items() if alias.attrib.get(android + "enabled") != "false"]
        # Every shipped version put `.MainActivity` on the home screen. A launcher
        # drops an icon whose component is gone, so the default entry keeps it.
        self.assertEqual(enabled, [".MainActivity"])
        self.assertEqual([a.attrib[android + "name"] for a in app.findall("activity")
                          if a.attrib[android + "name"] == ".MainActivity"], [])
        for icon, name in ICON_ALIASES.items():
            alias = aliases[name]
            self.assertEqual(alias.attrib[android + "targetActivity"], ".AppActivity")
            self.assertEqual(alias.attrib[android + "label"], "${pompApplicationLabel}")
            if icon == "default":
                self.assertEqual(alias.attrib[android + "icon"], "@mipmap/ic_launcher")
                continue
            mipmap = "ic_launcher_presence_" + icon
            self.assertEqual(alias.attrib[android + "icon"], "@mipmap/" + mipmap)
            adaptive = (ROOT / "android/app/src/main/res/mipmap-anydpi-v26" / (mipmap + ".xml")).read_text()
            # Themed icons keep the HSK AI knot, so the brand stays recognizable.
            self.assertIn('@drawable/ic_launcher_monochrome', adaptive)
            self.assertIn('@drawable/presence_icon_%s_ground' % icon, adaptive)

    def test_each_state_icon_has_its_own_face(self):
        # The state is read from the face alone, so no two icons may share one.
        res = ROOT / "android/app/src/main/res"
        faces = {}
        for icon in hp.ICONS[1:]:
            adaptive = (res / "mipmap-anydpi-v26" / ("ic_launcher_presence_%s.xml" % icon)).read_text()
            face = re.search(r'<foreground android:drawable="@drawable/(\w+)"', adaptive).group(1)
            drawing = (res / "drawable" / (face + ".xml")).read_text()
            layered = re.search(r"@drawable/(panda_pose_\w+)", drawing)
            faces[icon] = layered.group(1) if layered else face
            self.assertTrue(faces[icon].startswith("panda_pose_icon"), faces[icon])
        self.assertEqual(len(set(faces.values())), len(hp.ICONS) - 1)

    def test_icon_adapter_names_the_manifest_aliases_in_every_build(self):
        source = (WIDGETS / "LauncherIcons.kt").read_text(encoding="utf-8")
        names = dict(re.findall(r'(DEFAULT|"\w+") to "(\.\w+)"', source))
        self.assertEqual({key.strip('"').replace("DEFAULT", "default"): name for key, name in names.items()},
                         ICON_ALIASES)
        # Debug and QA builds suffix the application id, never the class names.
        gradle = (ROOT / "android/app/build.gradle.kts").read_text(encoding="utf-8")
        namespace = re.search(r'namespace = "([\w.]+)"', gradle).group(1)
        self.assertIn('const val NAMESPACE = "%s"' % namespace, source)
        self.assertIn("ComponentName(context.packageName, NAMESPACE + alias)", source)
        self.assertNotIn("context.packageName + alias", source)

    def test_nothing_starts_the_switchable_launcher_entry(self):
        # The default entry is disabled while a state icon is shown, so an
        # explicit intent to it would fail exactly for those learners.
        for flavor in ("main", "direct", "play", "debug", "androidTest", "androidTestDirect"):
            for path in (ROOT / "android/app/src" / flavor).rglob("*.kt"):
                with self.subTest(path=path.name):
                    self.assertNotIn("MainActivity::class", path.read_text(encoding="utf-8").replace(
                        "may start `MainActivity::class.java`", ""))

    def test_the_first_look_is_a_calm_card_without_empty_parts(self):
        """Android drops the drawn views of every widget when the launcher icon
        switches (PACKAGE_CHANGED) and shows this layout until the redraw."""
        ns = "{http://schemas.android.com/apk/res/android}"
        for name, hidden in {"small": {"presence_count_row", "presence_line", "presence_badge"},
                             "medium": {"presence_head_row", "presence_line", "presence_badge",
                                        "presence_calendar"}}.items():
            info = ET.parse(ROOT / f"android/app/src/main/res/xml/presence_widget_{name}_info.xml").getroot()
            self.assertEqual(info.get(ns + "initialLayout"), f"@layout/presence_widget_{name}")
            parts = {(part.get(ns + "id") or "").rpartition("/")[2]: part
                     for part in ET.parse(ROOT / f"android/app/src/main/res/layout/presence_widget_{name}.xml").iter()}
            gone = {key for key, part in parts.items() if part.get(ns + "visibility") == "gone"}
            self.assertEqual(gone, hidden, name)
            self.assertEqual(parts["presence_message"].get(ns + "text"), "@string/widget_name")
            self.assertTrue(parts["presence_panda"].get(ns + "src"))
        # Every redraw sets each part's visibility itself, so nothing stays hidden.
        views = (WIDGETS / "HomePresenceWidgets.kt").read_text(encoding="utf-8")
        for part in ("count_row", "head_row", "line", "calendar", "message", "badge"):
            self.assertRegex(views, rf"setViewVisibility\(R\.id\.presence_{part}, ")

    def test_the_day_columns_and_the_panda_share_the_width(self):
        """The first emulator pass found today's circle behind the panda on narrow cells (X-2):
        both are now shares of one width, in the live card and in the picker's sample alike."""
        ns = "{http://schemas.android.com/apk/res/android}"
        layouts = ROOT / "android/app/src/main/res/layout"
        geometry = ("layout_width", "layout_height", "layout_weight", "weightSum", "layout_gravity", "layout_marginBottom",
                    "paddingStart", "paddingEnd", "autoSizeMinTextSize", "autoSizeMaxTextSize", "fontFamily", "maxLines")

        def shape(name):
            return [(part.tag, *(part.get(ns + key) for key in geometry)) for part in ET.parse(layouts / name).iter()
                    if isinstance(part.tag, str)]

        for size in ("small", "medium"):
            self.assertEqual(shape(f"presence_widget_{size}.xml"), shape(f"presence_widget_{size}_preview.xml"), size)
        root = ET.parse(layouts / "presence_widget_medium.xml").getroot()
        parents = {child: parent for parent in root.iter() for child in parent}
        panda = next(part for part in root.iter() if part.get(ns + "id") == "@+id/presence_panda")
        layer = parents[parents[panda]]
        before = float(list(layer)[0].get(ns + "layout_weight"))
        dots = [part for part in root.iter() if (part.get(ns + "id") or "").endswith("_dot")]
        row = parents[parents[dots[0]]]
        self.assertEqual(len(dots), 5)
        self.assertEqual(row.get(ns + "weightSum"), layer.get(ns + "weightSum"))
        self.assertLessEqual(sum(float(column.get(ns + "layout_weight")) for column in row), before)

    def test_widget_fonts_carry_one_weight_each(self):
        """API 28 ignored a variable font's weight inside a widget: hair-thin letters, words split."""
        fonts = sorted((ROOT / "android/app/src/main/res/font").glob("widget_round_*.ttf"))
        self.assertEqual([font.stem for font in fonts],
                         ["widget_round_black", "widget_round_extrabold", "widget_round_medium"])
        for font in fonts:
            data = font.read_bytes()
            tables = {data[12 + 16 * index:16 + 16 * index] for index in range(int.from_bytes(data[4:6], "big"))}
            self.assertNotIn(b"fvar", tables, font.name)
            self.assertIn(b"glyf", tables, font.name)
        for layout in (ROOT / "android/app/src/main/res/layout").glob("*widget*.xml"):
            self.assertNotIn('"@font/widget_round"', layout.read_text(encoding="utf-8"), layout.name)

    def test_redraw_origins_and_install_offer_stay_separate(self):
        android = "{http://schemas.android.com/apk/res/android}"
        app = ET.parse(MANIFEST).getroot().find("application")
        clock = next(r for r in app.findall("receiver") if r.attrib[android + "name"] == ".widget.WidgetClockReceiver")
        actions = {a.attrib[android + "name"] for f in clock.findall("intent-filter") for a in f.findall("action")}
        self.assertEqual(actions, {"android.intent.action.TIME_SET", "android.intent.action.TIME_CHANGED",
                                   "android.intent.action.TIMEZONE_CHANGED",
                                   "android.intent.action.MY_PACKAGE_REPLACED",
                                   "android.intent.action.LOCALE_CHANGED"})
        source = (ROOT / "android/app/src/main/java/com/pomp/hskai/widget/WidgetRefreshWorker.kt").read_text()
        placed = re.search(r"fun hasWidgets\(context: Context\): Boolean =(.*?)\n\n", source, re.S).group(1)
        # The install offer asks only for placed widgets: a following launcher
        # icon must never hide it. The refresh jobs ask for both.
        self.assertIn("HskAiWidgetReceiver", placed)
        self.assertIn("HomePresenceRenderer.hasWidgets", placed)
        self.assertNotIn("LauncherIcons", placed)
        follows = re.search(r"fun followsLearner\(context: Context\): Boolean =(.*?)\n\n", source, re.S).group(1)
        self.assertIn("hasWidgets(context)", follows)
        self.assertIn("LauncherIcons.current", follows)
        # The hourly refresh, the clock boundary and the stale-cache recovery.
        self.assertEqual(source.count("if (!followsLearner(context)) return"), 3)

    def test_contract_doc_lists_every_state_and_variant(self):
        doc = CONTRACT.read_text(encoding="utf-8")
        for state, looks in hp.CATALOG.items():
            self.assertIn("| `%s` |" % state, doc)
            for index in range(len(looks)):
                for size in ("small", "medium"):
                    self.assertIn("`%s.%s.%d`" % (size, state, index), doc)
        for icon in hp.ICONS:
            self.assertIn("`%s`" % icon, doc)


if __name__ == "__main__":
    unittest.main()
