"""Mini App request-load regressions.

These checks lock in the optimizations that keep a normal course open from
waking hidden screens or prefetching server state the learner did not ask for.
"""

import unittest
from pathlib import Path


COURSE = Path("app/static/course-v3.html").read_text(encoding="utf-8")
ONBOARDING = Path("app/static/course_v3_onboarding.html").read_text(encoding="utf-8")
DESKTOP = Path("app/static/course_v3_data/desktop-download.js").read_text(encoding="utf-8")
ADS = Path("app/static/course_v3_data/ads.js").read_text(encoding="utf-8")


class MiniAppRequestLoadTests(unittest.TestCase):
    def test_hidden_rating_does_not_fetch_on_render_all(self):
        start = COURSE.index("function renderAll()")
        body = COURSE[start:COURSE.index("\n}", start) + 2]
        self.assertIn('if(SCREEN==="rating")renderRating()', body)
        self.assertNotIn("renderMashq();renderRating();", body)

    def test_course_prefetch_does_not_prefetch_practice_limits_or_assets(self):
        self.assertNotIn("function prefetchPracticeLimitStatus()", COURSE)
        start = COURSE.index("function prefetchNearbyLessons()")
        body = COURSE[start:COURSE.index("\n}", start) + 2]
        self.assertNotIn("prefetchPracticeLimitStatus()", body)
        self.assertNotIn("prefetchPracticeAssets()", body)

    def test_large_memorize_bundle_is_not_prefetched(self):
        start = COURSE.index("function prefetchPracticeAssets()")
        end = COURSE.index("\n}", start) + 2
        body = COURSE[start:end]
        self.assertNotIn('fetch("course_v3_data/memo.js', body)
        self.assertIn("loadJsOnce(practiceWordsUrl())", body)
        self.assertIn("loadJsOnce(lessonGateUrl())", body)

    def test_trial_status_is_lazy_single_flight_and_shared(self):
        self.assertIn(
            "var TRIAL_STATE=null,TRIAL_PROMISE=null,TRIAL_LOADED=false",
            COURSE,
        )
        # One read in flight per verified owner, on both web hosts (NXT-019 8.2).
        self.assertIn("if(TRIAL_PROMISE&&trialReadOwner===owner)return TRIAL_PROMISE", COURSE)
        self.assertIn(
            "window.HskTrialState={get:trialFetchStatus,eligibility:trialEligibilityValue}",
            COURSE,
        )
        self.assertIn("window.HskTrialState.get", ADS)
        boot = COURSE[COURSE.index("(function(){\n  var bootLevel="):]
        marker = 'if(bootParams.get("onboarded")==="1")'
        self.assertNotIn("trialFetchStatus()", boot[:boot.index(marker)])

    def test_tts_playback_does_not_duplicate_same_phrase_with_prefetch(self):
        first = COURSE.index("function speak(t,slow)")
        first_body = COURSE[first:COURSE.index("\n}", first) + 2]
        self.assertNotIn("prefetchTTS(t)", first_body)

        voice = COURSE.index("function speak(t)", first)
        voice_body = COURSE[voice:COURSE.index("\n}", voice) + 2]
        self.assertNotIn("_ttsPrefetch(t)", voice_body)

    def test_internal_navigation_suppresses_false_exit_ping(self):
        self.assertIn("function beginInternalNavigation()", COURSE)
        self.assertIn(
            "if(internalNavigationActive()||EXIT_PINGED||!INIT_DATA)return",
            COURSE,
        )
        self.assertIn("openDict:function(){", COURSE)
        self.assertIn("beginInternalNavigation();", COURSE)
        # Dictionary is now an in-Mini-App resource, not an HTML redirect.
        # Only actual checkout navigation suppresses the exit ping.
        self.assertIn('openDict:function(){RESOURCE.open("dict")}', COURSE)
        self.assertIn(
            # NXT-019: the redirect now lives in openSubscriptionPage(), shared by the
            # paywall and the inline Pro sheet fallback.
            "beginInternalNavigation();\n  setTimeout(function(){location.href=url},40)",
            COURSE,
        )

    def test_hsk30_course_version_settings_confirm_before_switch(self):
        self.assertIn("function courseVersionSettingsRowHtml()", COURSE)
        self.assertIn("function confirmCourseTrackSwitch(target,status)", COURSE)
        self.assertIn(
            "pickCourseTrack:function(track){requestCourseTrackSwitch(track)}",
            COURSE,
        )
        self.assertIn("switchConfirmBody", COURSE)
        self.assertIn("switchConfirmAction", COURSE)

    def test_hsk30_onboarding_keeps_hsk20_escape_path(self):
        self.assertIn("function setTrack(next)", ONBOARDING)
        self.assertIn("onclick=\"setTrack(\\'hsk20\\')\"", ONBOARDING)
        self.assertIn("function hsk30LiveLevels()", ONBOARDING)
        self.assertIn("/^nhsk[1-3]$/", ONBOARDING)
        self.assertIn("h30PriceLabel", ONBOARDING)
        self.assertIn("if(h30Ready&&access&&!access.allowed&&hsk30PaymentEnabled())h30Meta.push(hsk30Price())", ONBOARDING)
        self.assertIn("var h30Meta=[]", ONBOARDING)
        self.assertNotIn('var h30Meta=["NEW"]', ONBOARDING)

    def test_hsk30_disabled_onboarding_uses_single_version_copy(self):
        self.assertIn('onlyHsk20:"Сейчас доступен HSK 2.0. Продолжим с него."', ONBOARDING)
        self.assertIn("var questionText=step===1?(hsk30Enabled()?L.askVersion:L.onlyHsk20)", ONBOARDING)

    def test_download_status_is_the_only_android_availability_request(self):
        self.assertNotIn('"/api/v3/apps/public-status"', DESKTOP)
        self.assertNotIn("function loadAndroidAvailability()", DESKTOP)
        self.assertIn("data.platforms && data.platforms.android", DESKTOP)

    def test_hidden_profile_cannot_emit_entry_seen(self):
        start = DESKTOP.index("function renderProfile()")
        body = DESKTOP[start:DESKTOP.index("\n  function ", start + 1)]
        self.assertIn('document.getElementById("s-profile")', body)
        self.assertIn('!screen.classList.contains("on")', body)
        visible = DESKTOP.split("function noteProfileAppsVisible()", 1)[1].split("function openProfileAppsSite()", 1)[0]
        self.assertIn('!screen.classList.contains("on")', visible)
        self.assertIn("document.hidden", visible)
        self.assertIn('card.classList.contains("hp-promo-apps")', visible)
        self.assertIn('trackEntrySeen("profile"', visible)



if __name__ == "__main__":
    unittest.main()
