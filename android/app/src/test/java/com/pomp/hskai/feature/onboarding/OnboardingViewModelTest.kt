package com.pomp.hskai.feature.onboarding

import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.*
import com.pomp.hskai.data.repository.OnboardingRepository
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.*
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.*
import org.junit.Assert.*
import retrofit2.Response

@OptIn(ExperimentalCoroutinesApi::class)
class OnboardingViewModelTest {
    private val dispatcher = StandardTestDispatcher()
    @Before fun setup() = Dispatchers.setMain(dispatcher)
    @After fun teardown() = Dispatchers.resetMain()
    private class Fake(private var li: Boolean, completed: Boolean = false) : AndroidOnboardingApi {
        var request: AndroidOnboardingRequestDto? = null
        var statusReads = 0
        var writeAuthorization: String? = null
        var writes = 0
        var disableOnSave = false
        var track = AndroidHsk30OnboardingDto()
        var optin = false
        var done = completed
        fun status() = AndroidOnboardingStatusDto(ok = true, completed = done, liEnabled = li, level = "hsk1", hsk30 = track, optin = optin)
        override suspend fun status(authorization: String): Response<AndroidOnboardingStatusDto> {
            statusReads++; return Response.success(status())
        }
        override suspend fun complete(authorization: String, body: AndroidOnboardingRequestDto): Response<AndroidOnboardingCompleteDto> {
            writes++; request = body; writeAuthorization = authorization
            if (disableOnSave) {
                disableOnSave = false; li = false
                return Response.error(422, """{"ok":false,"error":"android_li_onboarding_disabled"}""".toResponseBody())
            }
            return Response.success(AndroidOnboardingCompleteDto(ok = true, level = "hsk1", lesson = 1))
        }
        fun repository() = OnboardingRepository(this, { ApiResult.Success("token") }, timezoneOffsetMinutes = { 480 })
        fun model() = OnboardingViewModel(repository(), "tj")
    }
    private fun TestScope.toLevel(vm: OnboardingViewModel) {
        vm.next(); assertEquals(LiOnboardingScene.Intro, vm.state.value.ui.liScene)
        vm.next(); assertEquals(LiOnboardingScene.Version, vm.state.value.ui.liScene)
        runCurrent(); assertEquals(LiOnboardingScene.Version, vm.state.value.ui.liScene)
        vm.next(); assertEquals(LiOnboardingScene.Level, vm.state.value.ui.liScene)
    }
    private fun TestScope.choosePlan(vm: OnboardingViewModel) {
        toLevel(vm)
        vm.selectLevel("beginner"); vm.next()
        vm.selectGoal("travel"); vm.next()
        vm.selectDailyMinutes(20); vm.next()
        vm.selectFocus("listening"); vm.next()
        runCurrent()
        assertEquals(LiOnboardingScene.Habit, vm.state.value.ui.liScene)
        vm.next(); vm.selectStreak(30); vm.next(); runCurrent()
    }
    @Test fun legacyFlagOffKeepsFourStepsAndNoOptionalPayload() = runTest(dispatcher) {
        val fake = Fake(false); val vm = fake.model(); runCurrent()
        repeat(4) { vm.next() }; runCurrent()
        assertTrue(vm.state.value.completed); assertNull(fake.request?.goals)
        assertNull(fake.request?.streakTargetDays); assertEquals(1, fake.writes)
    }
    @Test fun freshLiChoicesAreDeliberateAndCannotSkipRequiredAnswers() = runTest(dispatcher) {
        val fake = Fake(true); val vm = fake.model(); runCurrent(); toLevel(vm)
        assertEquals("", vm.state.value.ui.selectedLevel)
        assertTrue(vm.state.value.ui.selectedGoals.isEmpty())
        assertEquals(0, vm.state.value.ui.dailyMinutes)
        assertEquals("", vm.state.value.ui.preferredFocus)
        assertEquals(0, vm.state.value.ui.streakTargetDays)
        vm.next(); assertEquals(LiOnboardingScene.Level, vm.state.value.ui.liScene)
        vm.selectLevel("beginner"); vm.next(); vm.selectGoal("hsk_exam"); vm.selectGoal("hsk_exam")
        vm.next(); assertEquals(LiOnboardingScene.Goal, vm.state.value.ui.liScene)
        assertEquals(0, fake.writes)
    }
    @Test fun nativeChoicesSaveOnceBeforeRealProIntro() = runTest(dispatcher) {
        val fake = Fake(true); val vm = fake.model(); runCurrent(); choosePlan(vm)
        assertEquals(LiOnboardingScene.Profile, vm.state.value.ui.liScene)
        vm.next(); runCurrent()
        assertEquals(listOf("travel"), fake.request?.goals); assertEquals("travel", fake.request?.goal)
        assertEquals(20, fake.request?.dailyMinutes); assertEquals("listening", fake.request?.preferredFocus)
        assertEquals(30, fake.request?.streakTargetDays)
        assertFalse(vm.state.value.completed); assertEquals(LiOnboardingScene.ProIntro, vm.state.value.ui.liScene)
        vm.next(); vm.back(); runCurrent(); assertEquals(1, fake.writes)
        vm.finishIntro(); assertTrue(vm.state.value.completed)
    }
    @Test fun backPreservesAnswersAndTrackChangeClearsOnlyLevel() = runTest(dispatcher) {
        val fake = Fake(true).apply { track = AndroidHsk30OnboardingDto(enabled = true, liveLevels = listOf("nhsk1")) }
        val vm = fake.model(); runCurrent(); toLevel(vm)
        vm.selectLevel("hsk2"); vm.next(); vm.selectGoal("travel"); vm.selectGoal("study_china")
        vm.loadStatus(showSplash = false); runCurrent()
        assertEquals(listOf("travel", "study_china"), vm.state.value.ui.selectedGoals)
        vm.back(); assertEquals("hsk2", vm.state.value.ui.selectedLevel)
        vm.back(); vm.selectTrack("hsk30"); assertEquals("", vm.state.value.ui.selectedLevel)
        assertEquals(listOf("travel", "study_china"), vm.state.value.ui.selectedGoals)
        assertFalse(vm.state.value.ui.hsk30Allowed)
    }
    private fun TestScope.toMinutes(vm: OnboardingViewModel) {
        toLevel(vm); vm.selectLevel("beginner"); vm.next(); vm.selectGoal("travel"); vm.next()
        vm.selectDailyMinutes(20); assertEquals(LiOnboardingScene.Time, vm.state.value.ui.liScene)
    }
    private val both = { setOf(LiOnboardingScene.Remind, LiOnboardingScene.Widget) }
    @Test fun theTwoAsksStandBetweenTheMinutesAndTheFocusOnce() = runTest(dispatcher) {
        val vm = Fake(true).apply { optin = true }.model(); runCurrent(); toMinutes(vm)
        vm.next(both); assertEquals(LiOnboardingScene.Remind, vm.state.value.ui.liScene)
        assertEquals(4, vm.state.value.ui.liScene.question)
        // Back without an answer leads to the question and leaves the ask due.
        vm.back(); assertEquals(LiOnboardingScene.Time, vm.state.value.ui.liScene)
        vm.next(both); assertEquals(LiOnboardingScene.Remind, vm.state.value.ui.liScene)
        vm.next(both); assertEquals(LiOnboardingScene.Widget, vm.state.value.ui.liScene)
        assertEquals(4, vm.state.value.ui.liScene.question)
        vm.next(both); assertEquals(LiOnboardingScene.Focus, vm.state.value.ui.liScene)
        // Answered asks do not return, and Back never lands on one.
        vm.back(); assertEquals(LiOnboardingScene.Time, vm.state.value.ui.liScene)
        vm.next(both); assertEquals(LiOnboardingScene.Focus, vm.state.value.ui.liScene)
    }
    @Test fun onlyAnAskThatFitsThePhoneIsShown() = runTest(dispatcher) {
        for (fitting in LI_ASKS) {
            val vm = Fake(true).apply { optin = true }.model(); runCurrent(); toMinutes(vm)
            vm.next { setOf(fitting) }; assertEquals(fitting, vm.state.value.ui.liScene)
            vm.next { setOf(fitting) }; assertEquals(LiOnboardingScene.Focus, vm.state.value.ui.liScene)
        }
        val vm = Fake(true).apply { optin = true }.model(); runCurrent(); toMinutes(vm)
        vm.next(); assertEquals(LiOnboardingScene.Focus, vm.state.value.ui.liScene)
    }
    @Test fun withoutTheServersWordTheOnboardingIsAsItWas() = runTest(dispatcher) {
        val vm = Fake(true).model(); runCurrent(); toMinutes(vm)
        vm.next { error("The phone is not even asked") }
        assertEquals(LiOnboardingScene.Focus, vm.state.value.ui.liScene)
        vm.back(); assertEquals(LiOnboardingScene.Time, vm.state.value.ui.liScene)
    }
    @Test fun theOpenAsksAreRememberedAfterTheQuestionsAreSaved() = runTest(dispatcher) {
        val fake = Fake(true).apply { optin = true }; val vm = fake.model(); runCurrent(); choosePlan(vm)
        vm.next(); runCurrent(); assertTrue(vm.state.value.ui.optin)
        fake.optin = false; fake.done = true
        vm.loadStatus(showSplash = false); runCurrent()
        assertTrue(vm.state.value.completed); assertTrue(vm.state.value.ui.optin)
    }
    @Test fun returningAccountSkipsDraftAndCannotResubmit() = runTest(dispatcher) {
        val fake = Fake(true, completed = true); val vm = fake.model(); runCurrent()
        repeat(20) { vm.next() }; runCurrent(); assertEquals(0, fake.writes); assertTrue(vm.state.value.completed)
    }
    @Test fun rolloutDisabledDuringChoicesReturnsToUsableLegacyForm() = runTest(dispatcher) {
        val fake = Fake(true); val vm = fake.model(); runCurrent(); choosePlan(vm)
        fake.disableOnSave = true; vm.next(); runCurrent()
        assertFalse(vm.state.value.ui.liEnabled); assertEquals(3, vm.state.value.ui.step)
        assertFalse(vm.state.value.completed); vm.next(); runCurrent()
        assertNull(fake.request?.goals); assertTrue(vm.state.value.completed)
    }
    @Test fun olderStatusCannotUndoACommittedOnboardingSave() = runTest(dispatcher) {
        val late = CompletableDeferred<Response<AndroidOnboardingStatusDto>>()
        var reads = 0
        val api = object : AndroidOnboardingApi {
            override suspend fun status(authorization: String) = if (++reads == 1)
                Response.success(AndroidOnboardingStatusDto(ok = true)) else late.await()
            override suspend fun complete(authorization: String, body: AndroidOnboardingRequestDto) =
                Response.success(AndroidOnboardingCompleteDto(ok = true, level = "hsk1", lesson = 1))
        }
        val vm = OnboardingViewModel(OnboardingRepository(api, { ApiResult.Success("test") }), "uz")
        runCurrent(); vm.loadStatus(showSplash = false); runCurrent()
        repeat(4) { vm.next() }; runCurrent(); assertTrue(vm.state.value.completed)
        late.complete(Response.success(AndroidOnboardingStatusDto(ok = true, completed = false)))
        runCurrent(); assertTrue(vm.state.value.completed); assertEquals(1, vm.state.value.launch?.lesson)
    }
    @Test fun backDuringBackgroundRefreshCannotBeUndoneByLateResponse() = runTest(dispatcher) {
        val late = CompletableDeferred<Response<AndroidOnboardingStatusDto>>()
        var reads = 0
        val api = object : AndroidOnboardingApi {
            override suspend fun status(authorization: String) = if (++reads == 1)
                Response.success(AndroidOnboardingStatusDto(ok = true, liEnabled = true)) else late.await()
            override suspend fun complete(authorization: String, body: AndroidOnboardingRequestDto): Response<AndroidOnboardingCompleteDto> = error("No save")
        }
        val vm = OnboardingViewModel(OnboardingRepository(api, { ApiResult.Success("test") }), "uz")
        runCurrent(); vm.next(); vm.next(); runCurrent(); vm.back()
        late.complete(Response.success(AndroidOnboardingStatusDto(ok = true, liEnabled = true)))
        runCurrent(); assertEquals(LiOnboardingScene.Intro, vm.state.value.ui.liScene)
    }
    @Test fun slowOrFailedMetadataNeverBlocksChoicesOrFocusToHabit() = runTest(dispatcher) {
        for (failure in listOf(false, true)) {
            val late = CompletableDeferred<Response<AndroidOnboardingStatusDto>>()
            var reads = 0
            val api = object : AndroidOnboardingApi {
                override suspend fun status(authorization: String) = if (++reads == 1)
                    Response.success(AndroidOnboardingStatusDto(ok = true, liEnabled = true)) else late.await()
                override suspend fun complete(authorization: String, body: AndroidOnboardingRequestDto): Response<AndroidOnboardingCompleteDto> =
                    error("Background refresh must not save a profile or load a lesson")
            }
            val vm = OnboardingViewModel(OnboardingRepository(api, { ApiResult.Success("test") }), "uz")
            runCurrent(); toLevel(vm)
            vm.selectLevel("hsk1"); vm.next(); vm.selectGoal("travel"); vm.next()
            vm.selectDailyMinutes(20); vm.next(); vm.selectFocus("listening"); vm.next()
            assertEquals(LiOnboardingScene.Habit, vm.state.value.ui.liScene)
            runCurrent(); assertEquals(2, reads)
            late.complete(if (failure) Response.error(503, "".toResponseBody())
                else Response.success(AndroidOnboardingStatusDto(ok = true, liEnabled = true)))
            runCurrent()
            assertEquals(LiOnboardingScene.Habit, vm.state.value.ui.liScene)
            assertFalse(vm.state.value.ui.error)
            assertEquals(listOf("travel"), vm.state.value.ui.selectedGoals)
            assertNull(vm.state.value.launch)
        }
    }
    @Test fun successfulMetadataRefreshIsReusedOnBackAndReentry() = runTest(dispatcher) {
        val fake = Fake(true); val vm = fake.model(); runCurrent(); toLevel(vm)
        vm.back(); vm.back()
        assertEquals(LiOnboardingScene.Intro, vm.state.value.ui.liScene)
        vm.next(); runCurrent()
        assertEquals(LiOnboardingScene.Version, vm.state.value.ui.liScene)
        assertEquals(2, fake.statusReads)
    }
    @Test fun guestFinishesChoicesWithoutReadingBearerOrWritingProfile() = runTest(dispatcher) {
        val api = Fake(true); var saved: GuestLiDraft? = null
        val preview = object : AndroidGuestOnboardingApi {
            override suspend fun preview() = Response.success(api.status())
        }
        val model = OnboardingViewModel(OnboardingRepository(api, { error("No guest bearer") }, previewApi = preview), "uz",
            guestPreview = api.status(), onGuestReady = { saved = it })
        choosePlan(model)
        assertEquals(20, saved?.minutes); assertEquals(listOf("travel"), saved?.goals)
        assertEquals(0, api.statusReads); assertEquals(0, api.writes); assertNull(model.state.value.launch)
        model.back(); assertEquals(LiOnboardingScene.Streak, model.state.value.ui.liScene)
    }
    @Test fun guestDraftResumesOnceUsingTheSameVerifiedBearer() = runTest(dispatcher) {
        val api = Fake(true); var tokens = 0; var claims = 0
        val model = OnboardingViewModel(OnboardingRepository(api, { ApiResult.Success("session-${++tokens}") }), "uz",
            claimGuestDraft = { claims++; GuestLiDraft.from(OnboardingUiState(dailyMinutes = 20)) })
        model.loadStatus(); runCurrent()
        assertEquals(1, claims); assertEquals(1, tokens); assertEquals(1, api.writes)
        assertEquals("Bearer session-1", api.writeAuthorization)
        assertEquals("native_li_guest_v1", api.request?.activationVariant)
        assertEquals(LiOnboardingScene.ProIntro, model.state.value.ui.liScene)
    }
    @Test fun disabledGuestRolloutReturnsToNativeLoginWithoutSavingOrReadingBearer() = runTest(dispatcher) {
        val api = Fake(true)
        val preview = object : AndroidGuestOnboardingApi {
            override suspend fun preview() = Response.success(AndroidOnboardingStatusDto(ok = true, liEnabled = false))
        }
        val vm = OnboardingViewModel(OnboardingRepository(api, { error("No guest bearer") }, previewApi = preview), "uz",
            guestPreview = api.status())
        vm.next(); vm.next(); runCurrent()
        assertFalse(vm.state.value.ui.liEnabled)
        assertEquals(0, api.writes); assertEquals(0, api.statusReads)
    }
    @Test fun savedAccountAndDisabledFlagNeverReplayGuestDraft() = runTest(dispatcher) {
        listOf(Fake(true, completed = true), Fake(false)).forEach { api ->
            val model = OnboardingViewModel(api.repository(), "uz", claimGuestDraft = { GuestLiDraft.from(OnboardingUiState()) })
            runCurrent(); assertEquals(0, api.writes); assertEquals(0, model.state.value.ui.step)
        }
    }
    @Test fun guestTrackWithoutVerifiedAccessReturnsToTrackChoice() = runTest(dispatcher) {
        val api = Fake(true).apply { track = AndroidHsk30OnboardingDto(enabled = true, liveLevels = listOf("nhsk1")) }
        val model = OnboardingViewModel(api.repository(), "uz", claimGuestDraft = {
            GuestLiDraft.from(OnboardingUiState(selectedTrack = "hsk30", selectedLevel = "nhsk1", dailyMinutes = 20))
        })
        runCurrent(); assertEquals(0, api.writes); assertEquals(LiOnboardingScene.Version, model.state.value.ui.liScene)
        assertEquals("hsk20", model.state.value.ui.selectedTrack); assertEquals(20, model.state.value.ui.dailyMinutes)
    }
}
