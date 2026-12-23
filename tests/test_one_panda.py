"""ALR-28 (owner 2026-12-15): one Panda everywhere.

The front-view model of the shared web character pack
(`app/static/assets/characters/hsk-character-pack.js`, PR #434) is the only
Panda in the product. Web pages draw it through `HSKCharacters`; Android draws
it with the Compose stage, or, where the rig cannot run (home-screen widget,
notifications, small icons), with VectorDrawables generated from the same pack.
This guard fails when another panda drawing or picture comes back.
"""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = re.compile(r"\.(png|webp|jpe?g|gif|riv)$", re.I)
# Outside the product today, each with the reason it is not migrated here.
ALLOWED_IMAGES = {
    "desktop/ui/assets/panda-real.webp": "Desktop development freeze (AGENTS.md); migrate when Desktop reopens",
    "output/instagram/hsk-ai-product-story/assets/panda-celebrate.png": "one-off marketing export, not shipped",
    "output/instagram/hsk-ai-product-story/assets/panda-happy.png": "one-off marketing export, not shipped",
    "output/instagram/hsk-ai-product-story/assets/panda-talk.png": "one-off marketing export, not shipped",
    "docs/smart-reminders/panda-widgets-icons/gallery/home_presence_icons.png": "layoutlib render of the generated pack drawables (home presence review), not shipped",
    "docs/smart-reminders/panda-widgets-icons/gallery/home_presence_ru.png": "layoutlib render of the generated pack drawables (home presence review), not shipped",
    "docs/smart-reminders/panda-widgets-icons/gallery/home_presence_sizes.png": "layoutlib render of the generated pack drawables (home presence review), not shipped",
    "docs/smart-reminders/panda-widgets-icons/gallery/home_presence_tg.png": "layoutlib render of the generated pack drawables (home presence review), not shipped",
    "docs/smart-reminders/panda-widgets-icons/gallery/home_presence_uz.png": "layoutlib render of the generated pack drawables (home presence review), not shipped",
    "docs/smart-reminders/panda-widgets-icons/gallery/streak_countdown.png": "layoutlib render of the countdown card (review), not shipped",
}
# Emulator screenshots of the app itself (home presence device report): the folder's name has "panda" in it.
ALLOWED_IMAGES |= {f"docs/smart-reminders/panda-widgets-icons/device-qa/{name}.jpg": "emulator screenshot, not shipped" for name in (
    "01-looks-ru", "01-looks-tg", "01-looks-uz", "02-icons", "03-widget-list", "04-live-states", "05-day-steps",
    "06-upgrade-midnight", "08-first-day", "09-study-time-sheet", "10-study-time-widget", "11-widget-flash",
    "12-lessons-and-button", "13-sizes", "14-small-screen", "15-api28")}
# The streak countdown's worried head and its three evening lights (owner-approved mock-up, 2026-12-23): the
# same front-view head, painted, because a VectorDrawable has no blur for the light and RemoteViews no Compose rig.
PAINTED = {f"android/app/src/main/res/drawable-nodpi/streak_panda_{name}.webp" for name in (
    "card_1", "card_2", "card_3", "mark_1", "mark_2", "mark_3", "last_hour")}
ALLOWED_IMAGES |= {name: "painted by scripts/streak_countdown_art.mjs" for name in PAINTED}
WEB_DELEGATES = {
    "app/static/course-v3.html": 'return window.HSKCharacters&&HSKCharacters.pandaWardrobe?HSKCharacters.pandaWardrobe("course",pose,anim):"";',
    "app/static/course_v3_li_onboarding.html": 'return window.HSKCharacters&&HSKCharacters.pandaWardrobe?HSKCharacters.pandaWardrobe("guide",pose||"write"):"";',
    "app/static/course_v3_onboarding.html": 'return window.HSKCharacters&&HSKCharacters.pandaWardrobe?HSKCharacters.pandaWardrobe("guide",m==="cheer"?"cheer":"write"):"";',
    "app/static/assets/characters/hsk-pro-panda.js": 'global.HSKCharacters.pandaWardrobe("pro",pose):""',
    "app/static/course_v3_data/iphone-pwa-inline-pro.js": 'window.HSKCharacters.pandaWardrobe("offer",pose):""',
}


def tracked():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return out.splitlines()


class OnePandaTests(unittest.TestCase):
    def test_no_other_panda_picture_is_shipped(self):
        pictures = [p for p in tracked() if "panda" in p.lower() and IMAGE.search(p)]
        self.assertEqual(sorted(set(pictures) - set(ALLOWED_IMAGES)), [])

    def test_android_panda_drawables_are_generated_from_the_pack(self):
        names = [p for p in tracked() if re.search(r"android/app/src/[^/]+/res/drawable[^/]*/[^/]*panda", p)]
        self.assertTrue(names)
        for name in sorted(set(names) - PAINTED):
            with self.subTest(name=name):
                self.assertRegex(Path(name).name, r"^(panda_pose_[a-z]+|profile_avatar_panda_[a-z]+)\.xml$")
                self.assertIn("Generated from the HSK AI web character pack", (ROOT / name).read_text(encoding="utf-8"))

    def test_generated_android_panda_is_current(self):
        for script in ("scripts/sync_panda_pose_drawables.mjs", "scripts/sync_profile_avatar_drawables.mjs",
                       "scripts/streak_countdown_art.mjs"):
            with self.subTest(script=script):
                done = subprocess.run(["node", script, "--check"], cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(done.returncode, 0, done.stderr)

    def test_android_code_uses_no_retired_panda_art(self):
        retired = re.compile(r"R\.drawable\.(widget_panda_|li_panda_|checkout_panda_|widget_prompt_panda)|"
                             r"@drawable/(widget_panda_|li_panda_)")
        found = [p for p in tracked() if p.startswith("android/") and p.endswith((".kt", ".xml"))
                 and retired.search((ROOT / p).read_text(encoding="utf-8", errors="ignore"))]
        self.assertEqual(found, [])

    def test_web_draws_only_the_canonical_panda(self):
        for name, delegate in WEB_DELEGATES.items():
            with self.subTest(name=name):
                source = (ROOT / name).read_text(encoding="utf-8")
                self.assertIn(delegate, source)
                # The legacy drawings all used this ink; the pack uses its own.
                self.assertNotIn("#2B2620", source)

    def test_the_public_pro_page_loads_the_pack_before_the_pro_panda(self):
        render = (ROOT / "app/public_site/render.py").read_text(encoding="utf-8")
        self.assertLess(render.index("/public-assets/character-pack.js"), render.index("/public-assets/pro-panda.js"))
        self.assertIn('"character-pack.js": (STATIC / "assets/characters/hsk-character-pack.js"',
                      (ROOT / "app/api/public_site.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
