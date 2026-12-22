"""A full-screen Android dialog must cover the screen, or its last button hangs under the lower edge."""
import re
from pathlib import Path

SOURCES = Path(__file__).resolve().parents[1] / "android/app/src"


def test_every_full_screen_dialog_covers_a_phone_with_a_camera_cutout():
    seen = 0
    for path in SOURCES.glob("*/java/**/*.kt"):
        text = path.read_text(encoding="utf-8")
        dialogs = len(re.findall(r"decorFitsSystemWindows = false", text))
        if not dialogs or path.parts[-6:-5] == ("androidTest",):
            continue
        seen += dialogs
        assert text.count("HskFullScreenDialogWindow()") >= dialogs, path.name
    assert seen >= 6
