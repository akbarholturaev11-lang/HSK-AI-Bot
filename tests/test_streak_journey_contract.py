"""What the server really answers in the four moments of the streak journey.

The same file is read by Android (StreakJourneyContractTest), so a field that
changes its name or its shape on one side fails on both. Write it anew with
STREAK_JOURNEY_WRITE=1 after a deliberate change.
"""
import json
import os
import unittest
from datetime import timedelta
from pathlib import Path

from tests.test_course_streak_journey import START, JourneyFlowChecks

FILE = Path(__file__).resolve().parents[1] / "android/app/src/test/resources/streak_journey_awards.json"
FIELDS = ("streak", "previous_streak", "streak_updated", "local_date", "week_start", "week_activity_dates", "moment",
          "streak_journey", "streak_freezes", "double_xp", "awarded_xp", "duplicate")


class StreakJourneyContract(JourneyFlowChecks, unittest.IsolatedAsyncioTestCase):
    """The real award on SQLite; only this file's test runs here."""

    @staticmethod
    def kept(snapshot):
        value = json.loads(json.dumps({key: snapshot[key] for key in FIELDS if key in snapshot}, default=str))
        boost = value["streak_journey"]["boost"]
        if boost and boost["seconds_left"] is not None:
            assert 590 <= boost["seconds_left"] <= 600
            boost.update(seconds_left=600, until_ms=0)  # the clock of the day the file was written
        return value

    async def test_the_answers_are_the_ones_android_reads(self):
        day, first = await self.broken()
        await self.award(day, "second")
        won = await self.award(day + timedelta(days=1), "third")
        start = START + timedelta(days=60)
        await self.set_profile(user_id=2, current_streak=49, longest_streak=60, last_activity_date=start, streak_target_days=50)
        fifty = await self.award(start + timedelta(days=1), "fifty", 2)
        away = start + timedelta(days=21)
        found = {"back": self.kept(first), "won": self.kept(won), "fifty": self.kept(fifty),
                 "home": self.kept(await self.snapshot(away, 2)), "return": self.kept(await self.award(away, "again", 2))}
        if os.getenv("STREAK_JOURNEY_WRITE"):
            FILE.parent.mkdir(parents=True, exist_ok=True)
            FILE.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        self.assertEqual(found, json.loads(FILE.read_text(encoding="utf-8")))


# The inherited checks run in tests/test_course_streak_journey.py.
for _name in [name for name in dir(JourneyFlowChecks) if name.startswith("test_")]:
    setattr(StreakJourneyContract, _name, None)
del JourneyFlowChecks  # not a test case of this module


if __name__ == "__main__":
    unittest.main()
