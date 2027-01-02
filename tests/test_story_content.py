"""A part may be published only when it is complete: one test for every refusal, and the demo part passes."""
import contextlib
import io
import json
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app.services import course_training_hub, story_content as content
from scripts import story_part

VIDEO, LIGHT, POSTER = (f"fire-mountain/1-{end}" for end in ("0123456789ab.mp4", "ba9876543210.mp4", "0123456789ab.webp"))


def demo() -> content.Series:
    """The demo part with media, as `publish` would leave it."""
    series = content.load(content.ROOT / "fire-mountain.json")
    part = series.parts[0]
    part.video, part.light, part.poster, part.seconds = VIDEO, LIGHT, POSTER, 31.0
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
        self.refused("lines: 1, a part has 2-80")

    def test_new_word_share_is_reported_without_rejecting_the_original_film(self):
        with patch.object(content, "is_new", return_value=True):
            self.assertEqual(content.new_share(self.part, "hsk2"), 1)
            self.assertEqual(content.problems(self.series, self.part), [])

    def test_the_owners_film_needs_no_papers_and_a_maker_who_must_be_named_is(self):
        self.series.source = content.Source()
        self.assertEqual((content.problems(self.series, self.part), content.credit(self.series)), ([], ""))
        self.series.source = content.Source(owner="Blender Foundation", license="CC BY 3.0")
        self.assertEqual(content.credit(self.series), "Blender Foundation · CC BY 3.0")

    def test_the_length_and_the_shape_of_the_video(self):
        for seconds, height, said in ((8.0, 608, "video: 8.0 seconds"), (181.0, 608, "video: 181.0 seconds"),
                                      (31.0, 1280, "video: 1280 high"), (31.0, 405, "video: 405 high")):
            self.part.seconds, self.part.height = seconds, height
            self.refused(said)

    def test_a_clip_that_is_whole_by_itself_may_be_longer_than_a_part_of_a_film(self):
        """The owner, 2027-01-02: each of three clips stays whole. A film is still divided."""
        self.part.seconds = 127.0
        self.part.lines = [line.model_copy(update={"at": n * 2.0, "to": n * 2.0 + 1}) for n, line in enumerate((self.part.lines * 9)[:60])]
        self.assertEqual(content.problems(self.series, self.part), [])
        self.series.parts.append(self.part.model_copy(update={"n": 2}))
        self.refused("lines: 60, a part has 2-40", "video: 127.0 seconds, a part has 10-100")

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
        self.part.poster, self.part.light = POSTER, ""
        self.assertEqual(self.refused(content.NO_MEDIA), [content.NO_MEDIA])  # a slow connection has nothing to play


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

    def test_the_full_owner_story_keeps_opening_and_every_scene_but_excludes_credits(self):
        series = content.load(content.ROOT / "xin-linju-full.json")
        manifest = json.loads((Path(__file__).parent / "fixtures/xin-linju-full-timeline.json").read_text())
        ranges = manifest["ranges"]
        self.assertEqual(len(manifest["sha256"]), 64)
        self.assertEqual(len(series.parts), 19)
        self.assertEqual(len(series.shown), 19)
        self.assertEqual(len(series.parts), len(ranges))
        self.assertEqual(manifest["retired_credit_only_parts"], [20])
        self.assertTrue(manifest["ending_credits_excluded"])
        self.assertEqual(ranges[0][0], 0)
        self.assertAlmostEqual(ranges[-1][1], manifest["story_end"], places=3)
        self.assertEqual(manifest["story_end"], 692.0)
        self.assertGreater(manifest["seconds"], manifest["story_end"])
        for before, after in zip(ranges, ranges[1:]):
            self.assertEqual(before[1], after[0])
        self.assertAlmostEqual(sum(b-a for a,b in ranges), manifest["story_end"], places=3)
        for part, (start, end) in zip(series.parts, ranges):
            self.assertAlmostEqual(part.seconds, end-start, delta=.12)
            self.assertEqual(part.height, 576, "the whole 600x480 source frame is kept")
            self.assertEqual(content.problems(series, part), [])
        self.assertIn("冬眠假期刚刚结束", series.parts[0].lines[0].zh)
        self.assertTrue(any("笨蛋" in line.zh for part in series.parts for line in part.lines))
        self.assertTrue(any("子弹" in line.zh for part in series.parts for line in part.lines))
        last = series.parts[-1]
        self.assertEqual(last.n, 19)
        self.assertEqual(last.lines[-1].zh, "就是，就是。")
        self.assertEqual([last.video, last.light, last.poster],
                         [row["key"] for row in manifest["ending_media"]])
        self.assertTrue(last.end.gaps())
        self.assertFalse(any("Titrdagi" in line.tr.uz for p in series.shown for line in p.lines))
        # Even the canary must not expose retired credits; progress IDs 1..19 remain unchanged.
        self.assertEqual([part.n for part in series.parts], list(range(1, 20)))

    def test_the_four_clips_of_the_owner_are_whole_and_separate(self):
        """2027-01-02: «each whole, one clip, not cut into parts». The seconds are those of the clips the owner gave."""
        for name, level, seconds, first, last in (
                ("mama-zuofan", "2", 85.775, "今天妈妈给你们做饭吃。", "那就都吃完，一点都不许剩！"),
                ("zuoye-mei-xiewan", "2", 125.594, "我作业没写完。", "那你先松开我的手啊！"),
                ("chidao-yi-miao", "3", 127.034, "送我上学吧！", "老师，下次早点起床。"),
                ("yao-chidao-le", "2", 78.694, "要迟到了！", "还是这个管用。")):
            series = content.load(content.ROOT / f"{name}.json")
            self.assertEqual((series.levels, len(series.parts), len(series.shown)), ([f"hsk{level}", f"nhsk{level}"], 1, 1))
            part = series.parts[0]
            self.assertAlmostEqual(part.seconds, seconds, delta=0.1)
            self.assertEqual((part.lines[0].zh, part.lines[-1].zh), (first, last))
            self.assertEqual(part.height, 544, "the whole 952x718 source frame is kept")
            self.assertEqual(len({part.video, part.light, part.flow, part.flow_light, part.poster}), 5)
            self.assertEqual(content.problems(series, part), [])

    def test_no_learner_opens_an_empty_lenta(self):
        """Lenta is open to everybody: every level of both courses has a series, its own or of the level beside it."""
        for level in content.LEVELS:
            self.assertTrue([one.id for one in content.published() if content.fits(one, level)], level)

    def test_peppa_s1_complete_story_preserves_all_13_episodes_without_gaps_or_end_card(self):
        manifest = json.loads((Path(__file__).parent / "fixtures/peppa-s1-timeline.json").read_text())
        self.assertEqual(len(manifest["sha256"]), 64)
        self.assertEqual(len(manifest["episodes"]), 13)
        self.assertGreater(manifest["source_seconds"], manifest["story_end"])
        self.assertEqual(manifest["excluded_post_story"], [manifest["story_end"], manifest["source_seconds"]])
        all_ranges = []
        for episode in manifest["episodes"]:
            series = content.load(content.ROOT / f"{episode['series']}.json")
            ranges = episode["ranges"]
            self.assertEqual(series.levels, ["hsk2", "nhsk2"])
            self.assertEqual(len(series.parts), len(ranges))
            self.assertEqual(ranges[0][0], episode["from"])
            self.assertEqual(ranges[-1][1], episode["to"])
            for part, (start, end) in zip(series.parts, ranges):
                found = content.problems(series, part)
                if part.video:
                    self.assertEqual(found, [], (series.id, part.n))
                    self.assertAlmostEqual(part.seconds, end - start, delta=0.15)
                    self.assertEqual(part.height, 404, "the whole 1280x720 source frame is kept")
                else:
                    self.assertEqual([one for one in found if one != content.NO_MEDIA], [], (series.id, part.n))
                all_ranges.append((start, end))
        self.assertEqual(len(all_ranges), 92)
        last = content.load(content.ROOT / "peppa-s1e52.json").parts[-1]
        self.assertEqual(last.lines[-1].zh, "是的，我知道你会的。")
        self.assertLess(last.lines[-1].to, manifest["story_end"] - all_ranges[-1][0])
        self.assertEqual(all_ranges[0][0], 0)
        self.assertAlmostEqual(all_ranges[-1][1], manifest["story_end"], places=3)
        for before, after in zip(all_ranges, all_ranges[1:]):
            self.assertEqual(before[1], after[0])
        self.assertAlmostEqual(sum(b - a for a, b in all_ranges), manifest["story_end"], places=3)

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
            self.assertEqual(content.published(), ())
            self.assertEqual([part.n for one in content.published(True) for part in one.shown], [1])
            settings = SimpleNamespace(COURSE_STORIES_MEDIA_URL="https://media.test", COURSE_STORIES_ALLOWLIST="7")
            self.assertEqual([course_training_hub.series(settings, SimpleNamespace(id=uid)) for uid in (7, 8)], [1, 0])

    def test_the_texts_are_in_memory_once(self):
        """They take megabytes: neither the accounts that check hidden parts nor Admin bring a second copy, and nobody
        builds a film that was replaced. What the learners see stays closed to them after the others have looked."""
        film = demo()
        film.hidden = False
        film.parts.append(film.parts[0].model_copy(update={"n": 2, "hidden": True}))
        short = film.model_copy(update={"id": "fire-short", "replaced_by": film.id})
        load, built = content.load, []

        def slowly(path):
            built.append(path.stem)
            time.sleep(0.05)
            return load(path)

        with tempfile.TemporaryDirectory() as folder, patch.object(content, "ROOT", Path(folder)), \
                patch.object(content, "load", slowly):
            for one in (film, short):
                (Path(folder) / f"{one.id}.json").write_text(one.model_dump_json(), encoding="utf-8")
            with ThreadPoolExecutor(2) as both:  # the start of the server and a request that comes during it
                learners, testers = both.map(content.published, (False, True))
            self.assertEqual(content.names(), {film.id: film.zh, short.id: film.zh})
            self.assertEqual(built, [film.id])
            self.assertEqual([[part.n for part in one.shown] for one in (*learners, *testers)], [[1], [1, 2]])
            for mine, theirs in zip(learners[0].parts, testers[0].parts, strict=True):
                self.assertTrue(mine.lines is theirs.lines and mine.words is theirs.words, mine.n)

    def test_a_file_that_was_repaired_is_read_again(self):
        """An error is not kept, and one clearing forgets everything: the lists and the names."""
        film = demo()
        film.hidden = False
        with tempfile.TemporaryDirectory() as folder, patch.object(content, "ROOT", Path(folder)):
            file = Path(folder) / "fire-mountain.json"
            file.write_text(film.model_dump_json()[:-9], encoding="utf-8")
            for ask in (content.published, content.names):
                self.assertRaises(ValueError, ask)
            file.write_text(film.model_dump_json(), encoding="utf-8")
            self.assertEqual((len(content.published()), len(content.published(True)), content.names()),
                             (1, 1, {film.id: film.zh}))
            film.zh, film.hidden = "新", True
            file.write_text(film.model_dump_json(), encoding="utf-8")
            content._library.cache_clear()
            self.assertEqual((content.published(), content.published(True)[0].zh, content.names()), ((), "新", {film.id: "新"}))

    def test_the_same_film_is_there_once(self):
        """The four parts brought out first are the parts 4-7 of the whole film, so nobody meets a scene twice."""
        short, whole, film = (content.load(content.ROOT / f"{name}.json") for name in ("xin-linju", "xin-linju-full", "xin-linju-film"))
        self.assertEqual([[line.zh for line in part.lines] for part in short.parts],
                         [[line.zh for line in part.lines] for part in whole.parts[3:7]])
        for preview in (False, True):
            shown = {one.id for one in content.published(preview)}
            self.assertIn(film.id, shown)
            self.assertFalse({short.id, whole.id, "mimimishki-star"} & shown)
        self.assertEqual(content.names()[short.id], "新邻居")  # its records keep their name in Admin
        for one in content.everything():
            self.assertTrue(not one.replaced_by or one.replaced_by in content.names(), one.id)

    def test_what_was_watched_in_an_older_edition_is_known(self):
        """The films came back under new names on 2026-12-27, and their scenes are not new to whoever saw them before."""
        replaced = {one.replaced_by for one in content.everything() if one.replaced_by}
        for one in content.published():
            older = content.editions(one.id)
            self.assertEqual(bool(older), one.id in replaced, one.id)
            for part in one.parts if older else ():
                with self.subTest(series=one.id, part=part.n):  # whoever finished the old parts finished this one
                    self.assertGreaterEqual(sum(older[part.n].values()), content.SAME_SCENES)
                    self.assertLessEqual(max(older[part.n].values()), 1)
        self.assertEqual(content.editions("no-such-film"), {})
        film = demo()
        copies = [content._Name.model_validate({"id": "old", "zh": "旧", "parts": [
            {"n": 1, "lines": [{"zh": line.zh} for line in film.parts[0].lines[:1]] * 2}, {"n": 2, "lines": [{"zh": "别的"}]}]})]
        # A line counts as often as the part says it, and a scene with other words is not there at all.
        self.assertEqual(content._same_scenes(film, copies), {1: {("old", 1): 1 / len(film.parts[0].lines)}})

    def test_longer_parts_say_everything_the_short_ones_said(self):
        """The owner, 2026-12-27: a part takes one to one and a half minutes. Nothing of the film or its texts is lost."""
        editions = [(old, content.load(content.ROOT / f"{old.replaced_by}.json")) for old in content.everything()
                    if old.replaced_by and old.id != "xin-linju"]  # its four parts are in the whole film
        self.assertEqual(len(editions), 17)
        for old, new in editions:
            self.assertEqual((new.levels, new.zh, new.title, new.replaced_by), (old.levels, old.zh, old.title, ""))
            self.assertEqual(len(new.parts), len(new.shown))
            rest = list(old.parts)
            for part in new.parts:
                some, begin, lines = [], 0.0, iter(part.lines)
                while sum(len(one.lines) for one in some) < len(part.lines):
                    some.append(rest.pop(0))
                with self.subTest(series=new.id, part=part.n):
                    # A part that no neighbour fits stays as it was: only whole parts are joined, a scene is not cut anew.
                    self.assertTrue((57 if len(some) > 1 else 38) <= part.seconds <= 97, part.seconds)
                    self.assertAlmostEqual(part.seconds, sum(one.seconds for one in some), delta=0.25)
                    self.assertEqual((part.end, part.height), (some[-1].end, some[0].height))
                    self.assertIn(part.check[0], some[-1].check)
                    for one in some:
                        for line in one.lines:
                            now = next(lines)
                            self.assertEqual((now.zh, now.tr, now.ask), (line.zh, line.tr, line.ask))
                            if now.words != line.words:  # another line of the same part made one word of two, as 给我 in an order
                                self.assertTrue(set(now.words) - set(line.words) - set(one.words), line.zh)
                            self.assertAlmostEqual(now.at, line.at + begin, delta=0.25)
                            self.assertAlmostEqual(now.to - now.at, line.to - line.at, delta=0.02)
                        self.assertLessEqual(set(one.words), set(part.words))
                        begin += one.seconds
                    self.assertIsNone(next(lines, None))
            self.assertEqual(rest, [], new.id)

    def test_the_answer_of_the_check_never_leaves_with_the_part(self):
        series = demo()
        shown = content.layer(series, series.parts[0], "tj", "https://media.test")
        self.assertNotIn("check", shown)
        self.assertEqual((shown["video"], shown["lines"][0]["tr"], shown["words"]["热"]["g"]),
                         (f"https://media.test/{VIDEO}", "Хеле гарм аст!", "гарм"))
        self.assertEqual((shown["words"]["不行"]["say"], "say" in shown["words"]["热"]), (["不", "行"], False))
        self.assertEqual(shown["chars"]["热"]["parts"][1], ["灬", "huǒ", "оташ"])
        closed = content.layer(series, series.parts[0], "uz", "https://media.test", closed=True)
        self.assertEqual((closed["video"], closed["light"], closed["poster"], closed["ratio"]),
                         (None, None, f"https://media.test/{POSTER}", 1.184))
        self.assertEqual((shown["light"], "flow" in shown), (f"https://media.test/{LIGHT}", False))
        series.parts[0].flow, series.parts[0].flow_light = VIDEO, LIGHT
        shown = content.layer(series, series.parts[0], "uz", "https://media.test")
        self.assertEqual((shown["flow"], shown["flow_light"]), (f"https://media.test/{VIDEO}", f"https://media.test/{LIGHT}"))
        self.assertNotIn("flow", content.layer(series, series.parts[0], "uz", "https://media.test", closed=True))

    def test_what_learners_see_starts_from_its_first_piece(self):
        for path in content.ROOT.glob("*.json"):
            series = content.load(path)
            if not series.replaced_by:
                for part in series.shown:
                    self.assertTrue(part.flow and part.flow_light, f"{series.id} {part.n}")


FILM = {"codec": "h264", "size": (720, 608), "pixels": "yuv420p", "fps": 30.0, "sound": ("aac", 1), "loudness": -17.0,
        "seconds": 31.0, "bytes": 1_200_000, "fast_start": True}
GOOD = {**FILM, "light": {**FILM, "size": (480, 406), "bytes": 600_000},
        "poster": {"format": "WEBP", "size": (720, 608), "bytes": 20_000}}


class MediaTests(unittest.TestCase):
    def test_every_wrong_file_is_refused_with_its_reason(self):
        self.assertEqual(story_part.media_problems(GOOD), [])
        for change, reason in (
            ({"sound": None, "loudness": None}, "video: no sound"), ({"sound": ("aac", 6)}, "needs aac mono or stereo"),
            ({"loudness": -48.0}, "-48.0 LUFS"), ({"loudness": float("-inf")}, "LUFS"),
            ({"bytes": 3_000_000}, "at most 95000 a second"), ({"size": (540, 608), "poster": {**GOOD["poster"], "size": (540, 608)}}, "needs a width of 720"),
            ({"codec": "hevc"}, "needs h264"), ({"fps": 25.0}, "needs 30"), ({"fast_start": False}, "not fast start"),
            ({"poster": {**GOOD["poster"], "bytes": 40_001}}, "poster: "), ({"size": (720, 404)}, "the video's size"),
            ({"poster": {**GOOD["poster"], "format": "PNG"}}, "poster: PNG"),
            ({"light": {**GOOD["light"], "bytes": 800_000}}, "light copy: 800000 bytes, at most 24000 a second"),
            ({"light": {**GOOD["light"], "fast_start": False}}, "light copy: not fast start"),
            ({"light": {**GOOD["light"], "seconds": 29.0}}, "light copy: 29.0 seconds, the video has 31.0"),
        ):
            with self.subTest(change=change):
                found = story_part.media_problems({**GOOD, **change})
                self.assertEqual(len(found), 1, found)
                self.assertIn(reason, found[0])

    def upload(self, **change):
        """Cloudflare that takes a file and gives it back as a phone asks for it; `change` is what it does wrong."""
        asked = []

        def ask(method, url, body=None, **headers):
            asked.append((method, url, headers))
            if url.endswith("/accounts"):
                return 200, {}, json.dumps({"result": [{"id": "acc"}] * change.get("accounts", 1)}).encode()
            if method == "PUT":
                return change.get("put", 200), {}, b"refused"
            self.assertEqual(headers, {"Range": "bytes=100-199"})
            return change.get("status", 206), {
                "Content-Type": "video/mp4", "Cache-Control": story_part.CACHE, "ETag": '"abc"', "Content-Range": "bytes 100-199/300",
                **change.get("headers", {})}, b"x" * 100

        story_part._account.cache_clear()
        self.addCleanup(story_part._account.cache_clear)
        with tempfile.TemporaryDirectory() as folder, patch.object(story_part, "_ask", ask), patch.dict("os.environ") as env:
            env.pop("STORY_MEDIA_TOKEN", None)
            env.pop("STORY_MEDIA_ACCOUNT_ID", None)
            video = Path(folder) / "a.MP4"
            video.write_bytes(b"f" * 300)
            target = story_part.name("fire-mountain", 1, video)
            self.assertRegex(target, content.MEDIA_NAME)
            return story_part.upload({target: video}), asked, target

    def test_a_file_is_sent_once_and_read_back_from_the_public_address(self):
        found, asked, target = self.upload()
        self.assertEqual(found, [])
        self.assertEqual([one[:2] for one in asked], [
            ("GET", f"{story_part.API}/accounts"),
            ("PUT", f"{story_part.API}/accounts/acc/r2/buckets/hsk-ai-lenta-media/objects/{target}"),
            ("GET", f"https://media.hskai.app/{target}")])
        self.assertEqual(asked[1][2], {"Authorization": "Bearer added-by-the-proxy", "Content_Type": "video/mp4",
                                       "Cache_Control": "public, max-age=31536000, immutable"})
        self.assertNotIn("Authorization", asked[2][2])  # the key goes nowhere else

    def test_what_a_phone_could_not_play_is_said(self):
        for change, reason in (({"put": 403}, "403 refused"), ({"status": 200}, "answers 200"),
                               ({"headers": {"ETag": 'W/"abc"'}}, "Safari needs a strong one"),
                               ({"headers": {"Content-Type": "application/octet-stream"}}, "is application/octet-stream"),
                               ({"headers": {"Cache-Control": None}}, "is kept by")):
            with self.subTest(change=change):
                found, _, _ = self.upload(**change)
                self.assertEqual(len(found), 1, found)
                self.assertIn(reason, found[0])
        with self.assertRaisesRegex(SystemExit, "the upload key is missing"):
            self.upload(accounts=0)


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


def heard(*rows):
    """(start, text, mood) of lines that last two seconds."""
    return [story_part.Heard(float(at), at + 2.0, text, mood) for at, text, mood in rows]


class PlanTests(unittest.TestCase):
    """How a long film becomes parts."""

    TALK = heard(*((at, "他在哪儿呢？" if n % 3 == 2 else "今天很热。", "happy" if n % 2 else "neutral")
                   for n, at in enumerate(range(20, 110, 5))))

    def assert_full(self, chosen, seconds):
        self.assertEqual(chosen[0]["from"], 0)
        self.assertEqual(chosen[-1]["to"], seconds)
        self.assertAlmostEqual(sum(p["to"]-p["from"] for p in chosen), seconds)
        for p, after in zip(chosen, chosen[1:]):
            self.assertEqual(p["to"], after["from"])
        for p in chosen:
            self.assertGreater(p["to"], p["from"])
            self.assertLessEqual(p["to"] - p["from"], content.SECONDS[1] if len(chosen) == 1 else story_part.BEST[1] + 0.01)

    def test_whole_film_in_order_with_no_lost_or_repeated_lines(self):
        chosen = story_part.plan(self.TALK, [], 200)
        self.assert_full(chosen, 200)
        self.assertEqual([line for p in chosen for line in p["lines"]], [r.text for r in self.TALK])
        for p in chosen:
            for line in self.TALK:
                self.assertFalse(line.at < p["to"] < line.to, (p, line))

    def test_a_part_takes_one_to_one_and_a_half_minutes_and_the_last_one_is_no_crumb(self):
        for seconds in (45, 95, 100, 101, 130, 165, 171, 180, 200, 324, 692, 1500):
            lengths = [one["to"] - one["from"] for one in story_part.plan([], [], seconds)]
            with self.subTest(seconds=seconds, lengths=lengths):
                self.assert_full(story_part.plan([], [], seconds), seconds)
                self.assertEqual(len(lengths) == 1, seconds <= content.SECONDS[1])
                if seconds > 171:
                    self.assertGreaterEqual(min(lengths), 59)
                elif len(lengths) > 1:
                    self.assertGreaterEqual(min(lengths), 40)

    def test_a_boundary_prefers_a_scene_change_in_the_pause(self):
        chosen = story_part.plan([], [71.4], 160)
        self.assert_full(chosen, 160)
        self.assertEqual(chosen[0]["to"], 71.4)

    def test_silence_music_and_hard_words_are_all_retained(self):
        quiet = heard(*((at, "嗯。", "neutral") for at in range(120, 240, 14)))
        chosen = story_part.plan([*self.TALK, *quiet], [], 260)
        self.assert_full(chosen, 260)
        with patch.object(content, "is_new", return_value=True):
            self.assertEqual(story_part.plan([*self.TALK, *quiet], [], 260, ["hsk2"]), chosen)
        self.assert_full(story_part.plan([], [], 200), 200)
        self.assertNotIn("left out", story_part.tell(chosen, [*self.TALK, *quiet], 260))
        self.assertEqual(story_part.plan([], [], 0), [])

    def test_reviewed_end_must_be_within_source(self):
        self.assertEqual(story_part.reviewed_story_end(80, None), 80)
        self.assertEqual(story_part.reviewed_story_end(80, 65), 65)
        for bad in (0, -1, 80.001, float("nan"), float("inf")):
            with self.assertRaises(SystemExit):
                story_part.reviewed_story_end(80, bad)
        cut = [{"from": 0, "to": 30}, {"from": 30, "to": 65}]
        self.assertEqual(story_part.coverage_problems(cut, 65), [])
        self.assertTrue(story_part.coverage_problems(cut, 80))

    def test_make_refuses_gaps_overlaps_reordering_and_a_missing_end(self):
        self.assertEqual(story_part.coverage_problems([{"from": 0, "to": 35}, {"from": 35, "to": 70}], 70), [])
        for rows in ([], [{"from": 1, "to": 70}], [{"from": 0, "to": 69}],
                     [{"from": 0, "to": 35}, {"from": 34, "to": 70}],
                     [{"from": 0, "to": 35}, {"from": 36, "to": 70}],
                     [{"from": 0, "to": 35}, {"from": 35, "to": 30}]):
            self.assertTrue(story_part.coverage_problems(rows, 70))


class DraftTests(unittest.TestCase):
    """What a machine writes of a new part, without the speech model."""

    HEARD = [story_part.Heard(*row) for row in ((0.8, 1.6, "太热了。"), (2.8, 4.5, "蘑菇来了！"), (5.0, 6.0, "我帮你。"))]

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

    def test_a_host_that_asks_to_slow_down_is_asked_again(self):
        answers = [(429, {}, b""), (200, {}, b"")]
        with patch.object(story_part, "_ask", side_effect=lambda *_, **__: answers.pop(0)), \
                patch.object(story_part, "_account", return_value="one"), patch.object(story_part, "served", return_value=[]), \
                patch.object(story_part.time, "sleep") as slept:
            self.assertEqual(story_part.upload({"a/1.mp4": Path(__file__)}), [])
        self.assertEqual((slept.call_args.args, answers), ((10,), []))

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
        series = content.load(content.ROOT / "fire-mountain.json")
        part = series.parts[0]  # as before its video was made
        part.video, part.light, part.poster, part.seconds = "", "", "", 0
        self.file.write_text(series.model_dump_json(), encoding="utf-8")
        root = patch.object(content, "ROOT", self.folder / "stories")
        root.start()
        self.addCleanup(root.stop)

    def clip(self, size="640x360", *options):
        path = self.folder / "found.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=s={size}:r=24:d=32",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=32", "-af", "volume=0.05",
                        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-ac", "2", *options, str(path)], check=True)
        return str(path)

    def pictures(self, video):
        return [line.split(",")[-1] for line in subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v", "-fps_mode", "passthrough", "-f", "framemd5", "-"],
            check=True, capture_output=True, text=True).stdout.splitlines() if not line.startswith("#")]

    def run_it(self, command, *options, part="1", name="fire-mountain"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = story_part.main(["--out", str(self.folder / "out"), command, name, *([part] if part else []), *options])
        return code, out.getvalue()

    def test_from_a_found_clip_to_the_learner(self):
        self.assertIn("the text is ready", self.run_it("check")[1])
        self.assertEqual(self.run_it("show")[0], 1)  # nothing to show yet
        code, said = self.run_it("cut", self.clip(), "--from", "0:02", "--to", "0:30")
        self.assertEqual((code, len(said.splitlines())), (0, 2), said)
        self.assertIn("published, only for the accounts that check it", self.run_it("publish", "--local")[1])
        series = content.load(self.file)
        part = series.parts[0]
        self.assertTrue(all((self.folder / "out" / one).is_file() for one in (part.video, part.light, part.poster)))
        self.assertAlmostEqual(part.seconds, 28, delta=0.2)
        for whole, flow in ((part.video, part.flow), (part.light, part.flow_light)):
            whole, flow = (self.folder / "out" / one for one in (whole, flow))
            self.assertEqual((flow.read_bytes().count(b"elst"), flow.read_bytes().count(b"moof") > 28), (0, True))
            self.assertEqual(self.pictures(flow), self.pictures(whole))
            # A player of pieces reads only these times: both begin at zero, and an uneven length costs a picture.
            self.assertEqual(story_part.from_zero(flow.read_bytes()), flow.read_bytes())
            pictures, sound = (sorted(float(one.strip(",")) for one in story_part._run(
                "ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", "packet=pts_time", "-of", "csv=p=0",
                str(flow)).stdout.split()) for stream in "va")
            steps = [b - a for a, b in zip(pictures, pictures[1:])]
            self.assertEqual((sound[0], max(steps) - min(steps) < 2e-5), (0, True))
        self.assertEqual((part.height, series.shown), (404, []))
        self.assertEqual(self.run_it("show"), (0, "fire-mountain 1: open to learners\n"))
        self.assertEqual([one.n for one in content.load(self.file).shown], [1])

    def test_a_part_that_did_not_arrive_is_not_written_down(self):
        self.run_it("cut", self.clip(), "--from", "0:02", "--to", "0:30")
        with patch.object(story_part, "upload", return_value=["https://media.hskai.app/x: answers 404"]) as sent:
            code, said = self.run_it("publish")
        self.assertEqual((code, len(sent.call_args.args[0])), (1, 5))
        self.assertIn("answers 404", said)
        self.assertEqual(content.load(self.file).parts[0].video, "")

    def test_a_long_film_becomes_hidden_parts(self):
        film = self.clip("640x360", "-t", "32")
        lines = heard(*((at, "今天很热！", "happy") for at in range(3, 28, 4)))
        with patch.object(story_part, "hear", return_value=lines):
            code, said = self.run_it("split", film, part=None, name="long-film")
            self.assertEqual((code, "1 parts, " in said), (0, True), said)
            code, said = self.run_it("make", film, "--level", "hsk2", part=None, name="long-film")
        self.assertEqual(code, 0, said)
        series = content.load(self.folder / "stories/long-film.json")
        self.assertEqual(([part.n for part in series.parts], series.shown, len(series.parts[0].lines)), ([1], [], 7))
        work = self.folder / "out/work/long-film"
        self.assertEqual(sorted(one.name for one in work.iterdir()), ["1-light.mp4", "1.mp4", "1.webp", "plan.json"])
        self.assertEqual(self.run_it("check", part="all", name="long-film")[0], 1)  # the agent's texts are missing

    def test_published_parts_become_a_longer_one(self):
        series = content.load(self.file)
        series.parts.append(series.parts[0].model_copy(update={"n": 2}))
        series.parts[0].end = series.parts[1].end = content.Text(uz="a?", ru="b?", tj="c?")
        self.file.write_text(series.model_dump_json(), encoding="utf-8")
        film = self.clip()
        for part, start, end in (("1", "0", "28"), ("2", "4", "32")):
            self.run_it("cut", film, "--from", start, "--to", end, part=part)
            if part == "2":  # encoded with another header, as two parts of the first film were
                video = self.folder / "out/work/fire-mountain/2.mp4"
                other = video.with_name("other.mp4")
                subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-c:a", "copy", "-c:v", "libx264", "-profile:v", "main",
                                "-crf", "20", "-g", "60", "-movflags", "+faststart", str(other)], check=True)
                other.replace(video)
                self.assertNotEqual(story_part._header(video), story_part._header(video.with_name("1.mp4")))
            self.assertIn("published", self.run_it("publish", "--local", part=part)[1])
        for wrong in (["1"], ["2", "1"], ["1", "1-2"]):
            with self.assertRaisesRegex(SystemExit, "name each one once and in order"):
                self.run_it("join", "fire-mountain", *wrong, part=None, name="longer")
        code, said = self.run_it("join", "fire-mountain", "1-2", part=None, name="longer")
        self.assertEqual(code, 0, said)
        old, new = content.load(self.file), content.load(self.folder / "stories/longer.json")
        self.assertEqual((old.replaced_by, len(old.parts), len(new.parts), new.shown), ("longer", 2, 1, []))
        part, count = new.parts[0], len(old.parts[0].lines)
        self.assertEqual([line.zh for line in part.lines], [line.zh for one in old.parts for line in one.lines])
        self.assertAlmostEqual(part.lines[count].at, old.parts[1].lines[0].at + 28, places=2)
        video = self.folder / "out/work/longer/1.mp4"
        self.assertEqual(story_part._pictures(video), 56)
        hole = subprocess.run(["ffmpeg", "-nostats", "-i", str(video), "-vn", "-af", "silencedetect=n=-60dB:d=0.012", "-f", "null", "-"],
                              capture_output=True, text=True, check=True).stderr
        self.assertFalse([one for one in re.findall(r"silence_start: ([\d.]+)", hole) if float(one) > 1])  # it goes on over the seam
        sound = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "8000", "-f", "u8", "-"],
                               capture_output=True, check=True).stdout
        self.assertAlmostEqual(len(sound) / 8000, 56, delta=0.03)  # and none of it is lost, so it stays with the picture
        self.assertIn("ready", self.run_it("check", name="longer")[1])
        with self.assertRaisesRegex(SystemExit, "is there already"):
            self.run_it("join", "fire-mountain", "1-2", part=None, name="longer")
        with tempfile.TemporaryDirectory() as folder:  # the other one may also be the first
            other, plain = (self.folder / f"out/work/fire-mountain/{one}.mp4" for one in (2, 1))
            self.assertEqual([story_part._header(one) for one in story_part._alike([other, plain], Path(folder))],
                             [story_part._header(plain)] * 2)

    def test_split_excludes_post_story_credits_and_make_requires_same_endpoint(self):
        lines = [story_part.Heard(3, 4, "你好！"), story_part.Heard(20, 22, "再见！"),
                 story_part.Heard(28, 30, "片尾曲")]
        with patch.object(story_part, "_facts", return_value=(640, 360, 32)), \
             patch.object(story_part, "hear", return_value=lines), \
             patch.object(story_part, "scenes", return_value=[]):
            code, _ = self.run_it("split", "film.mp4", "--story-end", "24", part=None, name="story-only")
            self.assertEqual(code, 0)
            selected = json.loads((self.folder / "out/work/story-only/plan.json").read_text())
            self.assertEqual(selected[-1]["to"], 24)
            self.assertEqual([line for part in selected for line in part["lines"]], ["你好！", "再见！"])
            with self.assertRaises(SystemExit):
                self.run_it("make", "film.mp4", "--level", "hsk2", part=None, name="story-only")
            with self.assertRaises(SystemExit):
                self.run_it("split", "film.mp4", "--story-end", "21", part=None, name="crosses-speech")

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
