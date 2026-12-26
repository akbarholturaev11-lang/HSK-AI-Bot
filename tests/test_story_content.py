"""A part may be published only when it is complete: one test for every refusal, and the demo part passes."""
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.services import course_training_hub, story_content as content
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
            "word 热, short meaning: no uz translation")), 3)

    def test_a_word_the_dictionary_does_not_know_needs_its_own_description(self):
        self.part.lines[5].words, self.part.lines[5].zh = ["妖怪", "！"], "妖怪！"
        self.refused("word 妖怪: not described", "word 不行: in no line")
        monster = self.part.words["妖怪"] = self.part.words.pop("不行").model_copy(update={"rows": [], "p": ""})
        self.assertEqual(self.refused("word 妖怪: no pinyin"), ["word 妖怪: no pinyin"])
        monster.p = "yāoguài"
        self.assertEqual(content.problems(self.series, self.part), [])
        # It has no recording either: the client asks the app's voice for the whole word.
        self.assertNotIn("say", content.layer(self.series, self.part, "uz", "https://media.test")["words"]["妖怪"])
        monster.rows = ["妖", "怪"]
        self.refused("word 妖怪: rows that the dictionary does not have")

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
        self.part.lines = self.part.lines[:1]
        self.refused("lines: 1, a part has 2-20")

    def test_a_clip_that_is_too_hard_for_the_level(self):
        self.assertLess(content.new_share(self.part, "hsk2"), 0.1)
        with patch.object(content, "is_new", side_effect=lambda word, level: level == "hsk2"):
            self.assertEqual(self.refused("words: "), ["words: 100% are new for hsk2, at most 50%"])

    def test_a_clip_without_its_source_is_never_published(self):
        for field in ("url", "owner", "license"):
            kept = getattr(self.series.source, field)
            setattr(self.series.source, field, " ")
            self.assertEqual(self.refused(f"source: no {field}"), [f"source: no {field}"])
            setattr(self.series.source, field, kept)

    def test_the_length_and_the_shape_of_the_video(self):
        for seconds, height, said in ((8.0, 608, "video: 8.0 seconds"), (90.0, 608, "video: 90.0 seconds"),
                                      (31.0, 1280, "video: 1280 high"), (31.0, 405, "video: 405 high")):
            self.part.seconds, self.part.height = seconds, height
            self.refused(said)

    def test_only_the_last_part_may_end_without_a_question(self):
        self.part.end = content.Text()
        self.assertEqual(content.problems(self.series, self.part), [])
        self.series.parts.append(self.part.model_copy(update={"n": 2}))
        self.refused("end: no uz, ru, tj translation")

    def test_a_level_twice_or_two_levels_of_one_course(self):
        for levels in (["hsk1", "hsk2"], ["hsk9"]):
            self.series.levels = levels
            self.refused("levels: ")

    def test_a_word_without_pinyin(self):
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

    def test_a_hidden_part_with_media_is_seen_only_by_the_accounts_that_check_it(self):
        series = demo()
        with tempfile.TemporaryDirectory() as folder, patch.object(content, "ROOT", Path(folder)):
            series.parts.append(series.parts[0].model_copy(update={"n": 2, "video": ""}))
            (Path(folder) / "fire-mountain.json").write_text(series.model_dump_json(), encoding="utf-8")
            content.published.cache_clear()
            self.addCleanup(content.published.cache_clear)
            self.assertEqual(content.published(), ())
            self.assertEqual([part.n for one in content.published(True) for part in one.shown], [1])
            settings = SimpleNamespace(COURSE_STORIES_MEDIA_URL="https://media.test", COURSE_STORIES_ALLOWLIST="7")
            self.assertEqual([course_training_hub.series(settings, SimpleNamespace(id=uid)) for uid in (7, 8)], [1, 0])

    def test_the_answer_of_the_check_never_leaves_with_the_part(self):
        series = demo()
        shown = content.layer(series, series.parts[0], "tj", "https://media.test")
        self.assertNotIn("check", shown)
        self.assertEqual((shown["video"], shown["lines"][0]["tr"], shown["words"]["热"]["g"]),
                         (f"https://media.test/{VIDEO}", "Хеле гарм аст!", "гарм"))
        self.assertEqual((shown["words"]["不行"]["say"], "say" in shown["words"]["热"]), (["不", "行"], False))
        self.assertEqual(shown["chars"]["热"]["parts"][1], ["灬", "huǒ", "оташ"])
        closed = content.layer(series, series.parts[0], "uz", "https://media.test", closed=True)
        self.assertEqual((closed["video"], closed["poster"], closed["ratio"]), (None, f"https://media.test/{POSTER}", 1.184))


GOOD = {"codec": "h264", "size": (720, 608), "pixels": "yuv420p", "fps": 30.0, "sound": ("aac", 1), "loudness": -17.0,
        "seconds": 31.0, "bytes": 1_200_000, "fast_start": True,
        "poster": {"format": "WEBP", "size": (720, 608), "bytes": 20_000}}


class MediaTests(unittest.TestCase):
    def test_every_wrong_file_is_refused_with_its_reason(self):
        self.assertEqual(story_part.media_problems(GOOD), [])
        for change, reason in (
            ({"sound": None, "loudness": None}, "sound: none"), ({"sound": ("aac", 2)}, "needs aac mono"),
            ({"loudness": -48.0}, "-48.0 LUFS"), ({"loudness": float("-inf")}, "LUFS"),
            ({"bytes": 3_000_000}, "at most 95000 a second"), ({"size": (540, 608), "poster": {**GOOD["poster"], "size": (540, 608)}}, "needs a width of 720"),
            ({"codec": "hevc"}, "needs h264"), ({"fps": 25.0}, "needs 30"), ({"fast_start": False}, "not fast start"),
            ({"poster": {**GOOD["poster"], "bytes": 40_001}}, "poster: "), ({"size": (720, 404)}, "the video's size"),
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


class ShapeTests(unittest.TestCase):
    def test_any_clip_gets_the_one_width_and_a_height_the_screen_has_room_for(self):
        for width, height, options, tall in (
            (1920, 1080, {}, 404), (2560, 1080, {}, 404), (640, 480, {}, 540), (1080, 1080, {}, 608), (1080, 1920, {}, 608),
            (1080, 1920, {"whole": True}, 608), (2560, 1080, {"whole": True}, 404), (1920, 1080, {"crop": "1000:800:0:0"}, 576),
        ):
            with self.subTest(size=(width, height), options=options):
                look, found = story_part.picture(width, height, **options)
                self.assertEqual((found, "gblur" in look), (tall, bool(options.get("whole"))))
        self.assertTrue(story_part.picture(1080, 1920)[0].startswith("crop=1080:912:0:504,"))  # the middle stays
        with self.assertRaises(SystemExit):
            story_part.picture(1920, 1080, "1920:1080:10:0")

    def test_times_as_people_write_them(self):
        self.assertEqual([story_part._seconds(text) for text in ("12.4", "1:12.5", "1:00:02")], [12.4, 72.5, 3602.0])


class DraftTests(unittest.TestCase):
    """What a machine writes of a new part, without the speech model."""

    HEARD = [(0.8, 1.6, "太热了。"), (2.8, 4.5, "蘑菇来了！"), (5.0, 6.0, "我帮你。")]

    def draft(self, path, number=1, levels=("hsk2",)):
        with patch.object(story_part, "hear", return_value=self.HEARD):
            return story_part.draft(path, number, Path("part.mp4"), list(levels))

    def test_lines_words_and_pinyin_are_there_and_nothing_is_shown(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "new-one.json"
            with self.assertRaisesRegex(SystemExit, "needs --level"):
                self.draft(path, levels=())
            self.draft(path)
            series = content.load(path)
            part = series.parts[0]
            self.assertEqual((series.id, series.levels, series.shown, part.lines[1].words),
                             ("new-one", ["hsk2"], [], ["蘑菇", "来", "了", "！"]))
            self.assertEqual((part.words["热"].p, part.words["热"].m.ru != "", part.words["蘑菇"].p), ("rè", True, ""))
            self.assertIn("line 1: no uz, ru, tj translation", content.problems(series, part))
            self.assertIn('"tj": ""', path.read_text(encoding="utf-8"))  # the agent sees what to fill
            with self.assertRaisesRegex(SystemExit, "the next part of new-one is 2"):
                self.draft(path, 3)
            self.draft(path, 2)
            series = content.load(path)
            series.parts[0].hidden = False
            path.write_text(series.model_dump_json(), encoding="utf-8")
            with self.assertRaises(SystemExit):  # a part learners already have is never written over
                self.draft(path, 1)

    def test_a_model_that_is_not_the_known_one_is_removed(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(story_part, "MODELS", Path(folder)):
            (Path(folder) / "tokens.txt").write_text("other")
            with self.assertRaisesRegex(SystemExit, "not the known model"):
                story_part._model("tokens.txt")
            self.assertEqual(list(Path(folder).iterdir()), [])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
class CommandTests(unittest.TestCase):
    """The whole way of a found clip: any size, rate and sound in, one format out; the content folder is a copy."""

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

    def clip(self, size="640x360", *options):
        path = self.folder / "found.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=s={size}:r=24:d=32",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=32", "-af", "volume=0.05",
                        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-ac", "2", *options, str(path)], check=True)
        return str(path)

    def run_it(self, command, *options, name="fire-mountain"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = story_part.main(["--out", str(self.folder / "out"), command, name, "1", *options])
        return code, out.getvalue()

    def test_from_a_found_clip_to_the_learner(self):
        self.assertIn("the text is ready", self.run_it("check")[1])
        self.assertEqual(self.run_it("show")[0], 1)  # nothing to show yet
        code, said = self.run_it("cut", self.clip(), "--from", "0:02", "--to", "0:30")
        self.assertEqual((code, len(said.splitlines())), (0, 2), said)
        self.assertIn("published, only for the accounts that check it", self.run_it("publish")[1])
        series = content.load(self.file)
        part = series.parts[0]
        self.assertTrue((self.folder / "out" / part.video).is_file() and (self.folder / "out" / part.poster).is_file())
        self.assertAlmostEqual(part.seconds, 28, delta=0.2)
        self.assertEqual((part.height, series.shown), (404, []))
        self.assertEqual(self.run_it("show"), (0, "fire-mountain 1: open to learners\n"))
        self.assertEqual([one.n for one in content.load(self.file).shown], [1])

    def test_a_clip_without_sound_is_refused(self):
        silent = self.clip("360x640", "-filter:a", "volume=0")
        code, said = self.run_it("cut", silent, "--from", "0", "--to", "28", "--whole")
        self.assertEqual((code, "LUFS" in said), (1, True), said)

    def test_the_sheet_of_frames(self):
        from PIL import Image

        made = story_part.sheet(Path(self.clip()), self.folder / "look")
        with Image.open(made[0]) as image:
            self.assertEqual((len(made), image.width), (1, 1440))


if __name__ == "__main__":
    unittest.main()
