"""A part may be published only when it is complete: one test for every refusal, and the demo part passes."""
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from app.services import story_content as content
from scripts import story_part

VIDEO, POSTER = "fire-mountain/1-0123456789ab.mp4", "fire-mountain/1-0123456789ab.webp"


def demo() -> content.Series:
    """The demo part with media, as `publish` would leave it."""
    series = content.load(content.ROOT / "fire-mountain.json")
    part = series.parts[0]
    part.video, part.poster, part.seconds = VIDEO, POSTER, 31.0
    return series


class PartTests(unittest.TestCase):
    def setUp(self):
        self.series = demo()
        self.part = self.series.parts[0]

    def refused(self, *reasons):
        found = content.problems(self.series, self.part)
        for reason in reasons:
            self.assertTrue(any(reason in one for one in found), (reason, found))
        return found

    def test_the_demo_part_passes(self):
        self.assertEqual(content.problems(self.series, self.part), [])

    def test_a_missing_translation_names_its_line(self):
        self.part.lines[2].tr.tj = " "
        self.part.lines[0].ask[1].a.ru = ""
        self.part.words["热"].g.uz = ""
        self.part.end.tj = ""
        self.assertEqual(len(self.refused(
            "line 3: no tj translation", "line 1, answer 2: no ru translation",
            "word 热, short meaning: no uz translation", "end: no tj translation")), 4)

    def test_a_word_the_dictionary_does_not_know(self):
        self.part.lines[5].words, self.part.lines[5].zh = ["妖怪", "！"], "妖怪！"
        self.refused("word 妖怪: not described", "word 不行: in no line")
        self.part.words["妖怪"] = self.part.words.pop("不行").model_copy(update={"rows": []})
        self.refused("word 妖怪: unknown to the dictionary")

    def test_words_that_do_not_make_the_line(self):
        self.part.lines[0].words.remove("了")
        self.refused("line 1: its words do not make «太热了！»")

    def test_wrong_times(self):
        self.part.lines[1].at = 3.0  # before the first line has ended
        self.refused("line 2: wrong times")
        self.part.seconds = 26.0
        self.refused("line 7: ends at 26.33, the video at 26.0")

    def test_the_number_of_lines_and_ready_questions(self):
        self.part.lines[3].ask = []
        self.refused("line 4: 0 ready questions")
        self.part.lines = self.part.lines[:5]
        self.refused("lines: 5, a part has 6-9")

    def test_too_many_new_words_for_the_level(self):
        self.series.levels = ["hsk1"]
        self.refused("new for hsk1")

    def test_a_level_twice_or_two_levels_of_one_course(self):
        for levels in (["hsk1", "hsk2"], ["hsk9"]):
            self.series.levels = levels
            self.refused("levels: ")

    def test_a_word_without_sound_or_pinyin(self):
        with patch.object(content, "has_sound", side_effect=lambda word: word != "担心"):
            self.refused("word 担心: no sound")
        self.part.words["担心"].p = ""
        self.refused("word 担心: no pinyin")

    def test_the_check(self):
        self.part.check = ["热", "热", "帮"]
        self.refused("check: 3-5 different words")
        self.part.check = ["热", "不行", "学校"]
        self.refused("check: the course does not teach 不行", "check: 学校 is not a word of the part")
        self.part.check = ["热", "帮", "担心"]
        self.part.words["帮"].g.ru = self.part.words["热"].g.ru.upper()
        self.assertEqual(self.refused("check: two answers are the same in ru"), ["check: two answers are the same in ru"])

    def test_no_media_or_a_name_without_the_hash(self):
        self.part.poster = "fire-mountain/poster.webp"
        self.refused("media: wrong name")
        self.part.video = ""
        self.refused(content.NO_MEDIA)


class PublishedTests(unittest.TestCase):
    def test_every_file_reads_and_every_shown_part_is_complete(self):
        paths = sorted(content.ROOT.glob("*.json"))
        self.assertTrue(paths)
        for path in paths:
            series = content.load(path)
            self.assertEqual(path.stem, series.id)
            numbers = [part.n for part in series.parts]
            self.assertEqual(numbers, list(range(1, len(numbers) + 1)), path.name)
            for part in series.shown:
                self.assertEqual(content.problems(series, part), [], (path.name, part.n))

    def test_one_field_hides_a_part_or_a_series(self):
        series = demo()
        self.assertEqual(series.shown, [])
        series.hidden = False
        self.assertEqual([part.n for part in series.shown], [1])
        series.parts[0].hidden = True
        self.assertEqual(series.shown, [])

    def test_the_answer_of_the_check_never_leaves_with_the_part(self):
        series = demo()
        shown = content.layer(series, series.parts[0], "tj", "https://media.test")
        self.assertNotIn("check", shown)
        self.assertEqual((shown["video"], shown["lines"][0]["tr"], shown["words"]["热"]["g"]),
                         (f"https://media.test/{VIDEO}", "Хеле гарм аст!", "гарм"))
        self.assertEqual(shown["words"]["不行"]["rows"], ["不", "行"])
        self.assertEqual(shown["chars"]["热"]["parts"][1], ["灬", "huǒ", "оташ"])
        self.assertIsNone(content.layer(series, series.parts[0], "uz", None)["video"])


GOOD = {"codec": "h264", "size": (720, 608), "pixels": "yuv420p", "fps": 30.0, "sound": ("aac", 1), "loudness": -17.0,
        "seconds": 31.0, "bytes": 1_200_000, "fast_start": True,
        "poster": {"format": "WEBP", "size": (720, 608), "bytes": 20_000}}


class MediaTests(unittest.TestCase):
    def test_every_wrong_file_is_refused_with_its_reason(self):
        self.assertEqual(story_part.media_problems(GOOD), [])
        for change, reason in (
            ({"sound": None, "loudness": None}, "sound: none"), ({"sound": ("aac", 2)}, "needs aac mono"),
            ({"loudness": -48.0}, "-48.0 LUFS"), ({"loudness": float("-inf")}, "LUFS"),
            ({"bytes": 1_500_001}, "at most 1500000"), ({"size": (720, 1280)}, "needs 720x608"),
            ({"codec": "hevc"}, "needs h264"), ({"fps": 25.0}, "needs 30"), ({"fast_start": False}, "not fast start"),
            ({"poster": {**GOOD["poster"], "bytes": 30_001}}, "poster: "),
            ({"poster": {**GOOD["poster"], "format": "PNG"}}, "poster: PNG"),
        ):
            with self.subTest(change=change):
                found = story_part.media_problems({**GOOD, **change})
                self.assertEqual(len(found), 1, found)
                self.assertIn(reason, found[0])

    def test_files_are_sent_once_with_a_name_that_never_changes_its_content(self):
        client = Mock()
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "a.MP4"
            video.write_bytes(b"film")
            target = story_part.name("fire-mountain", 1, video)
            self.assertRegex(target, content.MEDIA_NAME)
            story_part.upload({target: video}, "bucket", client)
        client.put_object.assert_called_once_with(
            Bucket="bucket", Key=target, Body=b"film", CacheControl="public, max-age=31536000, immutable",
            ContentType="video/mp4")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
class CommandTests(unittest.TestCase):
    """The whole command on a real file; the content folder is a copy."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "stories").mkdir()
        self.file = self.folder / "stories/fire-mountain.json"
        shutil.copyfile(content.ROOT / "fire-mountain.json", self.file)
        root = patch.object(content, "ROOT", self.folder / "stories")
        root.start()
        self.addCleanup(root.stop)
        self.poster = self.folder / "p.webp"
        from PIL import Image

        Image.new("RGB", story_part.SIZE, "#e04a40").save(self.poster, "WEBP")

    def film(self, *options):
        path = self.folder / "v.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=720x608:r=30:d=27",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=27", "-af", "loudnorm=I=-17:TP=-2",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "1", "-b:a", "64k",
                        *options, str(path)], check=True)
        return path

    def run_it(self, command, *options):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = story_part.main([command, "fire-mountain", "1", "--out", str(self.folder / "out"), *options])
        return code, out.getvalue()

    def test_check_then_publish(self):
        self.assertEqual(self.run_it("check"), (0, "fire-mountain 1: the text is ready\n"))
        slow = self.film()
        media = ("--video", str(slow), "--poster", str(self.poster))
        code, said = self.run_it("publish", *media)
        self.assertEqual((code, "not fast start" in said), (1, True), said)
        self.assertNotIn("video", json.loads(self.file.read_text())["parts"][0])
        self.film("-movflags", "+faststart")
        self.assertEqual(self.run_it("publish", *media), (0, "fire-mountain 1: published\n"))
        part = content.load(self.file).parts[0]
        self.assertTrue((self.folder / "out" / part.video).is_file() and (self.folder / "out" / part.poster).is_file())
        self.assertAlmostEqual(part.seconds, 27, delta=0.2)

    def test_a_film_without_sound_is_refused(self):
        silent = self.film("-an", "-movflags", "+faststart")
        code, said = self.run_it("check", "--video", str(silent), "--poster", str(self.poster))
        self.assertEqual((code, "sound: none" in said), (1, True), said)


if __name__ == "__main__":
    unittest.main()
