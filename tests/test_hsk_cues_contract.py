"""One score of small sounds for the web and Android: the same rows, made in the app."""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "app/static/course_v3_data/hsk-cues.js"
KOTLIN = ROOT / "android/app/src/main/java/com/pomp/hskai/core/design/components/HskCues.kt"
PAGE = ROOT / "app/static/course-v3.html"
ROW = r'\[[^\[\]]*\]'


def web_score():
    text = WEB.read_text(encoding="utf-8")
    body = text[text.index("var SCORE = {"):text.index("/* The same arithmetic")]
    found = re.findall(rf'(\w+): \{{ notes: \[((?:{ROW}(?:,\s*)?)*)\], buzz: \[((?:{ROW}(?:,\s*)?)+)\] \}}', body)
    return {name: (json.loads(f"[{notes}]"), json.loads(f"[{buzz}]")) for name, notes, buzz in found}


def kotlin_score():
    text = KOTLIN.read_text(encoding="utf-8")
    body = text[text.index("enum class HskMoment"):text.index("val lengthMillis")]
    score = {}
    for name, rows in re.findall(r"^    ([A-Z_0-9]+)\(\n(.*?)^    \),", body, re.S | re.M):
        notes = [[int(at), voice.lower(), int(a), int(b), float(loud), int(size)] for at, voice, a, b, loud, size in
                 re.findall(r"HskNote\((\d+), HskVoice\.(\w+), (\d+), (\d+), ([\d.]+), (\d+)\)", rows)]
        score[name.lower()] = (notes, [[int(v) for v in row] for row in re.findall(r"HskBuzz\((\d+), (\d+), (\d+)\)", rows)])
    return score


def test_web_and_android_play_the_same_rows():
    web = web_score()
    assert web and web == kotlin_score()
    assert len(web) == len(re.findall(r"^    \w+: \{ notes:", WEB.read_text(encoding="utf-8"), re.M)), "a row the test cannot read"


def test_the_rows_stay_short_soft_and_ours():
    for name, (notes, buzz) in web_score().items():
        # A moment that only the hand feels has no notes, but then it has a pulse.
        assert notes or buzz, name
        assert max((at + size for at, *_, size in notes), default=0) <= 2000, name
        assert all(0 < loud <= 0.36 for *_, loud, _size in notes), name
        assert all(0 < strength <= 255 for *_, strength in buzz), name
        # Pulses never overlap: Android plays them as one waveform.
        assert all(a[0] + a[1] <= b[0] for a, b in zip(buzz, buzz[1:])), name
    assert not list((ROOT / "app/static").rglob("*duolingo*"))


def test_the_page_loads_the_current_module_and_only_on_demand():
    page = PAGE.read_text(encoding="utf-8")
    blob = subprocess.check_output(["git", "hash-object", str(WEB)], cwd=ROOT, text=True)[:12]
    assert re.search(r'CUES_JS="/course_v3_data/hsk-cues\.js\?v=\d{8}-' + blob + '"', page)
    assert '<script src="/course_v3_data/hsk-cues.js' not in page
