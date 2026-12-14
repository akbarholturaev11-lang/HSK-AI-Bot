"""D39 shadow decision boundaries (ALR-12 phase 2); nothing is sent."""
from datetime import datetime, time, timedelta, timezone
import unittest

from app.services.smart_reminder_followup import FOLLOWUP_GAP, FollowupFacts, decide

UTC = timezone.utc
CONTACT = datetime(2026, 12, 14, 13, 0, tzinfo=UTC)  # 18:00 in Asia/Tashkent (UTC+5); due 21:00.
DAY_END = datetime(2026, 12, 14, 19, 0, tzinfo=UTC)  # Local midnight.


def facts(**changes):
    values = dict(contact_at=CONTACT, zone="Asia/Tashkent", day_end=DAY_END,
                  studied_since_contact=False, ignored_days=0)
    return FollowupFacts(**(values | changes))


class FollowupDecisionTests(unittest.TestCase):
    def test_owner_numbers(self):
        self.assertEqual(FOLLOWUP_GAP, timedelta(hours=3))
        self.assertEqual(decide(facts()), "candidate")

    def test_never_at_or_after_22_local(self):
        self.assertEqual(decide(facts(contact_at=CONTACT + timedelta(minutes=59))), "candidate")  # Due 21:59.
        self.assertEqual(decide(facts(contact_at=CONTACT + timedelta(hours=1))), "too_late_local")  # Due 22:00.

    def test_study_since_contact_or_three_ignored_days_suppress(self):
        self.assertEqual(decide(facts(studied_since_contact=True)), "studied_since_contact")
        self.assertEqual(decide(facts(ignored_days=2)), "candidate")
        self.assertEqual(decide(facts(ignored_days=3)), "ignored_three_days")

    def test_off_pause_and_quiet_hours_are_respected(self):
        early = CONTACT - timedelta(hours=1)  # Due 20:00 local.
        self.assertEqual(decide(facts(contact_at=early, master_off=True)), "contact_off")
        self.assertEqual(decide(facts(contact_at=early, paused_until=early + timedelta(hours=4))), "paused")
        self.assertEqual(decide(facts(contact_at=early, paused_until=early + timedelta(hours=2))), "candidate")
        self.assertEqual(decide(facts(contact_at=early, quiet_start=time(19, 30), quiet_end=time(21))), "quiet_hours")
        self.assertEqual(decide(facts(contact_at=early, quiet_start=time(23), quiet_end=time(7))), "candidate")

    def test_the_local_day_end_is_a_hard_bound(self):
        self.assertEqual(decide(facts(contact_at=CONTACT - timedelta(hours=2),
                                      day_end=CONTACT)), "too_late_local")  # Due 19:00 local, day ended.


if __name__ == "__main__":
    unittest.main()
