"""Lenta must cost the course nothing: its code stays small and comes only on the first visit
(openspec/changes/story-series-training-hub/design.md, section 6)."""
import gzip
import re
import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "app/static"
DATA = STATIC / "course_v3_data"
BUDGET = 25 * 1024


class StoriesAssetTests(unittest.TestCase):
    def test_the_screen_is_within_its_budget(self):
        sizes = {name: len(gzip.compress((DATA / name).read_bytes(), 9, mtime=0))
                 for name in ("course-stories.js", "course-stories.css")}
        self.assertLessEqual(sum(sizes.values()), BUDGET, sizes)

    def test_the_course_page_does_not_ask_for_it(self):
        page = (STATIC / "course-v3.html").read_text(encoding="utf-8")
        for name in ("course-stories.js", "course-stories.css"):
            self.assertEqual(len(re.findall(re.escape(name), page)), 1, "one address, for the first visit")
            self.assertNotRegex(page, rf"<(?:script|link)[^>]*{re.escape(name)}")
        for worker in STATIC.glob("*sw*.js"):
            self.assertNotIn("course-stories", worker.read_text(encoding="utf-8"), worker.name)

    def test_one_video_element_serves_the_feed(self):
        # An iPhone allows sound only for the element a tap has started.
        script = (DATA / "course-stories.js").read_text(encoding="utf-8")
        self.assertEqual(script.count("<video"), 1)
        self.assertEqual(script.count('createElement("video")'), 1, "the next part, loaded ahead without sound")


if __name__ == "__main__":
    unittest.main()
