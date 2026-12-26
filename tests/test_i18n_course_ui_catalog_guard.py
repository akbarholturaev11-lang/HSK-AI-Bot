"""Fail-closed tests for three local-first Mini App course UI catalogs."""
import json
from pathlib import Path
import tempfile
import unittest

from scripts.i18n_course_ui_catalog_guard import (
    EXPECTED_COUNT, LOCALES, ROOT, review_sources, signature,
)


class CourseUICatalogGuardTests(unittest.TestCase):
    def test_existing_three_locale_1019_key_contract(self):
        result = review_sources(ROOT)
        self.assertEqual(result["status"], "SOURCE_CONTRACT_VALID_RUNTIME_NOT_TESTED")
        self.assertEqual(result["message_keys"], 1435)
        self.assertEqual(result["locales"], list(LOCALES))
        self.assertEqual(result["placeholder_keys"], 86)
        self.assertEqual(len(result["sources"]), 3)
        for locale in LOCALES:
            source = json.loads(
                (ROOT / "localization/ui" / locale / "course.json").read_text(
                    encoding="utf-8")
            )["messages"]
            actual = {key for key, value in source.items() if signature(value)}
            self.assertEqual(actual, {
                "streakJourney.lessonsLeft", "streakJourney.daysLeft", "streakJourney.card",
                "streakJourney.more",
                "stories.yourself", "stories.left", "stories.source",
                "training.words.one", "training.words.few", "training.words.many", "training.words.other",
                "training.items.other",
                "streakJourney.keep", "streakJourney.boost", "streakJourney.clock",
                "trialLeft", "trialLeftHours", "levelUp.cpH", "proOffer.until", "proOffer.left",
                "proOffer.watchLeft",
                "mistakesPage.reviewCount", "mistakesPage.reviewCat",
                "mistakesPage.progress", "mistakesPage.resCleared",
                "readyPhrases.count", "downloadPage.version",
                "subscriptionPage.adminDiscountTitle", "subscriptionPage.renewalCurrent",
                "subscriptionPage.renewalNext", "subscriptionPage.renewalBody",
                "subscriptionPage.discountProgress", "subscriptionPage.uploaded",
                "subscriptionPage.screenshotReady", "subscriptionPage.screenshotHeavy",
                "subscriptionPage.screenshotTooBig", "subscriptionPage.screenshotFormat",
                "courseVoiceInline.turnOf",
                "rating.rankSummary", "lessonFlow.partPrefix",
                "lessonFlow.lessonPrefix", "voicePage.quotaRemaining",
                "rating.challengeCooldown", "rating.writeTemplate0",
                "rating.writeTemplate1", "rating.writeTemplate2",
                "rating.countdownDaysHours", "rating.countdownHoursMinutes",
                "rating.countdownMinutes",
                "memorize.prompt.confusion",
                "dictionaryPage.countAll.one", "dictionaryPage.countAll.few",
                "dictionaryPage.countAll.many", "dictionaryPage.countResults.one",
                "dictionaryPage.countResults.few", "dictionaryPage.countResults.many",
                "dictionaryPage.strokeCount.one", "dictionaryPage.strokeCount.few",
                "dictionaryPage.strokeCount.many",
                "track.permanent", "track.promoUnlock", "rating.leagueName",
                "pwaFeedback.title", "pwaProgress.left",
                "learningLoop.goalExam", "learningLoop.goalTasks", "learningLoop.scope",
                "learningLoop.wordsChecked", "studyTime.cta",
                "quests.title", "quests.monthGoal", "quests.badge", "quests.weekGoal",
                "quests.pace", "quests.days", "quests.hours", "quests.minutes",
                "quests.friendWaits", "quests.friendCalls", "quests.friendGoal",
                "quests.friendTill", "quests.friendLeft",
                "friends.nowFriends", "friends.inviteStatus",
                "optinIphone.step1", "optinIphone.step2",
            })
        self.assertNotIn("HSK AI Pro открыт", str(result))

    def test_pro_expiry_copy_preserves_restore_or_lose_unlimited_access(self):
        expected = {
            "ru": ("Хотите вернуть безлимит?", "ПОТЕРЯТЬ БЕЗЛИМИТ"),
            "uz": ("Limitsiz rejimni qaytarishni xohlaysizmi?", "LIMITSIZ REJIMNI YO‘QOTISH"),
            "tj": ("Мехоҳед дастрасии бемаҳдудро баргардонед?", "АЗ ДАСТ ДОДАНИ ДАСТРАСИИ БЕМАҲДУД"),
        }
        for locale, (body, limited) in expected.items():
            source = json.loads((ROOT / "localization/ui" / locale / "course.json").read_text(encoding="utf-8"))["messages"]
            self.assertEqual(source["proExpiry.body"], body)
            self.assertEqual(source["proExpiry.limited"], limited)

    def test_placeholders_are_multisets_not_just_names(self):
        self.assertEqual(signature("Remaining {n} / {n}"), (("n", 2),))
        with self.assertRaises(ValueError):
            signature("Broken {n")

    def test_duplicate_keys_and_drift_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for locale in LOCALES:
                dst = root / "localization/ui" / locale / "course.json"
                dst.parent.mkdir(parents=True, exist_ok=True)
                src = ROOT / "localization/ui" / locale / "course.json"
                dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
            self.assertEqual(review_sources(root)["message_keys"], EXPECTED_COUNT)

            ru = root / "localization/ui/ru/course.json"
            data = json.loads(ru.read_text(encoding="utf-8"))
            data["messages"]["trialLeft"] = "days remaining {other}"
            ru.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "placeholder mismatch"):
                review_sources(root)

            data["messages"]["trialLeft"] = "days remaining {n}"
            data["messages"]["correct_index"] = "private grading metadata"
            ru.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(ValueError):
                review_sources(root)

            data["messages"].pop("correct_index")
            data["messages"]["trialLeft"] = "<script>not UI copy</script>"
            ru.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(ValueError):
                review_sources(root)

            data["messages"]["trialLeft"] = "days remaining {n}"
            data["messages"].pop("trialLeftHours")
            ru.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(ValueError):
                review_sources(root)

            # A hand-written duplicate in JSON cannot silently override text.
            source = (ROOT / "localization/ui/ru/course.json").read_text(encoding="utf-8")
            ru.write_text(source.replace('"schema_version": 1,',
                                         '"schema_version": 1, "schema_version": 1,', 1),
                          encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate source JSON key"):
                review_sources(root)


if __name__ == "__main__":
    unittest.main()
