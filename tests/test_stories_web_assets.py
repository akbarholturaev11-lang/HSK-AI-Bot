"""Lenta must cost the course nothing: its code stays small and comes only on the first visit
(openspec/changes/story-series-training-hub/design.md, section 6)."""
import gzip
import hashlib
import re
import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "app/static"
DATA = STATIC / "course_v3_data"
BUDGET = 27 * 1024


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

    def test_a_changed_file_has_a_new_address(self):
        """A phone keeps the file of an address for good, so an old address would keep the old screen."""
        page = (STATIC / "course-v3.html").read_text(encoding="utf-8")
        for name in ("course-stories.js", "course-stories.css"):
            version = re.search(re.escape(name) + r"\?v=\d{8}-([0-9a-f]{12})", page)
            self.assertEqual(version and version[1], hashlib.sha256((DATA / name).read_bytes()).hexdigest()[:12], name)

    def test_one_video_element_serves_the_feed(self):
        # An iPhone allows sound only for the element a tap has started.
        script = (DATA / "course-stories.js").read_text(encoding="utf-8")
        self.assertEqual((script.count("<video"), script.count('createElement("video")')), (1, 0))


if __name__ == "__main__":
    unittest.main()
