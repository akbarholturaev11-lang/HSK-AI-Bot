"""A phone whose zone is wrong by whole hours (OpenSpec `learner-zone`, the owner's X9, second step)."""
import random
import re
import subprocess
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from app.config import Settings
from app.services import learner_zone
from app.services.course_daily_window import local_day_key

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 24, 19, 30, tzinfo=timezone.utc)
NOW_MS = int(NOW.timestamp() * 1000)
HOUR, MINUTE = 3_600_000, 60_000
MOSCOW, TASHKENT = 180, 300
OPEN = SimpleNamespace(LEARNER_ZONE_FIX_ENABLED=True)


def request(phone_ms=None):
    return SimpleNamespace(headers={} if phone_ms is None else {learner_zone.PHONE_CLOCK_HEADER: str(phone_ms)})


class RuleTests(unittest.TestCase):
    def offset(self, zone, ahead_ms):
        return learner_zone.corrected_offset(zone, NOW_MS + ahead_ms, NOW_MS)

    def test_the_owners_phone_moscow_is_chosen_and_the_screen_shows_tashkent(self):
        self.assertEqual(self.offset(MOSCOW, 2 * HOUR), TASHKENT)
        # Set by eye, so up to ten minutes from the true time.
        for minutes in (-10, -3, 3, 10):
            self.assertEqual(self.offset(MOSCOW, 2 * HOUR + minutes * MINUTE), TASHKENT)
        # The other way round: Tashkent is chosen, the person lives by Moscow.
        self.assertEqual(self.offset(TASHKENT, -2 * HOUR), MOSCOW)

    def test_a_clock_that_is_only_wrong_keeps_the_phones_zone(self):
        for minutes in (0, 1, 5, 20, 45, 49, 71, 90, 105):
            for sign in (1, -1):
                self.assertIsNone(self.offset(TASHKENT, sign * minutes * MINUTE), sign * minutes)
        self.assertEqual(self.offset(TASHKENT, 50 * MINUTE), 360)

    def test_a_lost_date_or_an_impossible_zone_is_no_zone(self):
        for ahead in (24 * HOUR, -24 * HOUR, 365 * 24 * HOUR, 10 * HOUR, -18 * HOUR):
            self.assertIsNone(self.offset(TASHKENT, ahead), ahead)
        # Half-hour zones have no fixed name, so nothing is guessed for them.
        self.assertIsNone(self.offset(330, 2 * HOUR))
        self.assertIsNone(learner_zone.corrected_offset(None, NOW_MS, NOW_MS))
        self.assertIsNone(learner_zone.corrected_offset(MOSCOW, None, NOW_MS))

    def test_midnight_is_the_true_one_in_every_zone_and_hour(self):
        """The owner's check: five zones, any hour of the year, a clock wrong by up to ten minutes."""
        rng = random.Random(20261224)
        chosen = [ZoneInfo(name) for name in ("Europe/Moscow", "Asia/Tashkent", "Asia/Almaty", "Asia/Shanghai", "UTC")]
        checked = 0
        for _ in range(5000):
            now = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=rng.randrange(365 * 86400))
            lives, phone = rng.choice(chosen), rng.choice(chosen)
            true = now.astimezone(lives).utcoffset()
            shown = now.astimezone(phone).utcoffset()
            wall = now + (true - shown) + timedelta(seconds=rng.randint(-600, 600))
            offset = int(shown.total_seconds() // 60)
            fixed = learner_zone.corrected_offset(offset, int(wall.timestamp() * 1000), int(now.timestamp() * 1000))
            self.assertEqual(offset if fixed is None else fixed, true.total_seconds() / 60)
            checked += fixed is not None
        self.assertGreater(checked, 3000)


class RequestTests(unittest.TestCase):
    def test_closed_nothing_changes_and_nothing_is_told(self):
        self.assertIs(Settings.model_fields["LEARNER_ZONE_FIX_ENABLED"].default, False)
        wrong = request(NOW_MS + 2 * HOUR)
        for closed in (SimpleNamespace(), SimpleNamespace(LEARNER_ZONE_FIX_ENABLED=False)):
            self.assertEqual(learner_zone.learner_offset(wrong, MOSCOW, closed, now=NOW), MOSCOW)
            self.assertEqual(learner_zone.map_fields(wrong, MOSCOW, closed, now=NOW), {})

    def test_open_the_day_and_the_name_agree(self):
        wrong = request(NOW_MS + 2 * HOUR)
        offset = learner_zone.learner_offset(wrong, MOSCOW, OPEN, now=NOW)
        name = learner_zone.map_fields(wrong, MOSCOW, OPEN, now=NOW)["learner_zone"]
        self.assertEqual((offset, name), (TASHKENT, "Etc/GMT-5"))
        self.assertEqual(NOW.astimezone(ZoneInfo(name)).utcoffset(), timedelta(minutes=offset))
        # 22:30 in Moscow is already the next day where the learner lives.
        self.assertEqual((local_day_key(MOSCOW, now=NOW), local_day_key(offset, now=NOW)), ("2026-12-24", "2026-12-25"))

    def test_a_client_that_sends_no_clock_is_left_alone(self):
        for old in (request(), request(""), request("soon"), request("-5"), request("9" * 16), request("²")):
            self.assertEqual(learner_zone.learner_offset(old, MOSCOW, OPEN, now=NOW), MOSCOW)
            self.assertEqual(learner_zone.map_fields(old, MOSCOW, OPEN, now=NOW), {})
        self.assertIsNone(learner_zone.learner_offset(request(NOW_MS), None, OPEN, now=NOW))


class ClientContractTests(unittest.TestCase):
    """One place that kept the phone's own offset would move the learner's day back at every visit."""

    def test_every_endpoint_that_keeps_an_offset_asks_the_rule(self):
        for path, calls in (("app/main.py", 4), ("app/api/pwa_auth.py", 3), ("app/api/android_course.py", 2),
                            ("app/api/android_features.py", 2)):
            text = (ROOT / path).read_text(encoding="utf-8")
            self.assertEqual(text.count("learner_zone.learner_offset("), calls, path)
            self.assertNotRegex(text, r"timezone_offset_minutes=(?:payload\.timezone_offset_minutes|tz|tz_offset|offset)\s*[,)]", path)
        for path in ("app/main.py", "app/api/android_course.py"):
            self.assertEqual((ROOT / path).read_text(encoding="utf-8").count("learner_zone.map_fields("), 1, path)

    def test_the_web_sends_the_clock_wherever_it_sends_the_zone(self):
        course = (ROOT / "app/static/course-v3.html").read_text(encoding="utf-8")
        # The map on both hosts, the invite on both screens, the rating with and without a deadline,
        # and the zone's name for the limit video (limit_restore.phone_place).
        self.assertEqual(course.count("phoneClock()"), 1 + 2 + 3 + 2 + 1)
        self.assertIn('{"X-HSK-Time-Zone":phoneZone()},phoneClock()', course)
        self.assertEqual(course.count("resolvedOptions().timeZone"), 1)
        for page in ("course_v3_onboarding.html", "course_v3_data/li-onboarding-runtime.js"):
            text = (ROOT / "app/static" / page).read_text(encoding="utf-8")
            self.assertIn('"X-Phone-Clock":String(Date.now())', text, page)

    def test_the_page_follows_the_zone_only_while_the_phone_keeps_its_own(self):
        course = (ROOT / "app/static/course-v3.html").read_text(encoding="utf-8")
        source = re.search(r"var LEARNER_ZONE=null;.*?(?=function phoneClock)", course).group(0)
        script = "var own='Europe/Moscow',Intl={DateTimeFormat:()=>({resolvedOptions:()=>({timeZone:own})})};" + source + """
var said=[deviceZone()];LEARNER_ZONE={phone:"Europe/Moscow",zone:"Etc/GMT-5"};said.push(deviceZone());
own="Asia/Tashkent";said.push(deviceZone());process.stdout.write(said.join(" "));"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
        self.assertEqual(out, "Europe/Moscow Etc/GMT-5 Asia/Tashkent")

    def test_the_page_counts_down_by_the_servers_clock(self):
        course = (ROOT / "app/static/course-v3.html").read_text(encoding="utf-8")
        source = re.search(r"var SERVER_AHEAD=0;.*?function serverNow\(\)\{[^}]*\}", course).group(0)
        script = source + """
var at=1766552400000;Date.now=()=>at+7200000;var said=[serverNow()-at];
hearServer({headers:{get:()=>new Date(at).toUTCString()}});said.push(serverNow()-at);
hearServer({});hearServer({headers:{get:()=>null}});said.push(serverNow()-at);process.stdout.write(said.join(" "));"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
        self.assertEqual(out, "7200000 0 0")
        # The short access, the trial's time left and the daily lesson limit.
        self.assertEqual(course.count("serverNow()"), 1 + 3)


if __name__ == "__main__":
    unittest.main()
