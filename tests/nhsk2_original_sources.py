"""The nhsk2 lessons as the P3 translation work found them: 272 blank examples.

The lessons now carry their own example text. The P3 editor tools and catalog
are pinned to the earlier bytes, so their tests run on this restored copy.
"""
import atexit

from scripts.course_nhsk2_example_review import original_source_root

_view = original_source_root()
ORIGINAL_ROOT = _view.__enter__()
atexit.register(_view.__exit__, None, None, None)
