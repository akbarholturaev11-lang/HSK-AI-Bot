package com.pomp.hskai.feature.optin

import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.notify.ReminderPermission
import com.pomp.hskai.core.notify.ReminderPermission.ASKABLE
import com.pomp.hskai.core.notify.ReminderPermission.BLOCKED
import com.pomp.hskai.core.notify.ReminderPermission.GRANTED
import com.pomp.hskai.data.api.AndroidStudyPreferencesApi
import com.pomp.hskai.data.api.CourseCompleteResponse
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseOptinDto
import com.pomp.hskai.data.api.LessonAskDto
import com.pomp.hskai.data.api.LessonOptinDto
import com.pomp.hskai.data.api.LessonWidgetDto
import com.pomp.hskai.data.api.OptinReportDto
import com.pomp.hskai.data.api.OptinScreenDto
import com.pomp.hskai.data.api.WidgetLooksDto
import com.pomp.hskai.data.api.StudyPreferencesRequestDto
import com.pomp.hskai.data.api.StudyPreferencesResponseDto
import com.pomp.hskai.data.repository.CourseMapper
import com.pomp.hskai.data.repository.StudyPreferencesRepository
import com.pomp.hskai.widget.WidgetScenes
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Response

/** The reminder asks on Android: the server decides, the phone adds its own permission. */
@OptIn(ExperimentalCoroutinesApi::class)
class ReminderOptinTest {
    private val json = Json { ignoreUnknownKeys = true; explicitNulls = false }
    private val due = CourseOptinDto(banner = OptinScreenDto("banner:1"), sheet = OptinScreenDto("sheet:1"))
    private val ask = LessonOptinDto(LessonAskDto("lesson_end:1:streak", "streak", "19:40"))
    private val sent = mutableListOf<OptinReportDto>()
    private var windows = 0
    private var settings = 0
    private var granted = 0

    /** The server's next answer; the same block again unless a test says otherwise. */
    private var reply: ApiResult<CourseOptinDto?> = ApiResult.Success(due)

    private fun TestScope.optin(
        permission: ReminderPermission? = ASKABLE,
        wanted: Boolean = true,
        owner: String? = "one",
        block: CourseOptinDto? = due,
    ) = ReminderOptin(this) { sent += it; reply }.apply {
        openWindow = { windows++ }
        openPhoneSettings = { settings++; true }
        onGranted = { granted++ }
        phone(owner, wanted, permission)
        due(block)
    }

    private fun told() = sent.map { it.key + " " + it.action + (it.permission?.let { state -> " $state" } ?: "") }

    @Test
    fun thePermissionIsWhatTheSystemSaysNow() {
        fun now(canPost: Boolean, sdk: Int = 34, held: Boolean = false, asked: Boolean = false) =
            ReminderPermission.of(canPost, sdk, held, asked)
        assertEquals(GRANTED, now(canPost = true, held = true, asked = true))
        assertEquals(ASKABLE, now(canPost = false))
        // One refusal is enough: the button leads to the settings from then on.
        assertEquals(BLOCKED, now(canPost = false, asked = true))
        // The app may post, but its reminder channel is muted: no window can help.
        assertEquals(BLOCKED, now(canPost = false, held = true))
        // Before Android 13 there is no window at all.
        assertEquals(BLOCKED, now(canPost = false, sdk = 32, held = true))
        assertEquals(listOf("granted", "askable", "blocked"), ReminderPermission.entries.map { it.wire })
    }

    @Test
    fun withoutTheServersBlockNothingChanges() = runTest {
        val optin = optin(block = null)
        assertFalse(optin.open)
        assertNull(optin.banner)
        assertNull(optin.sheet)
        // An open block with nothing due still keeps other prompts away.
        optin.due(CourseOptinDto())
        assertTrue(optin.open)
        assertNull(optin.banner)
    }

    @Test
    fun nobodyIsAskedWhoAllowedTurnedOffOrIsNotKnownYet() = runTest {
        for (quiet in listOf(
            optin(permission = GRANTED), optin(permission = null), optin(wanted = false), optin(owner = null),
        )) {
            assertNull(quiet.banner)
            assertNull(quiet.sheet)
            assertNull(quiet.ask(ask))
        }
        for (state in listOf(ASKABLE, BLOCKED)) {
            val optin = optin(permission = state)
            assertEquals("banner:1", optin.banner)
            assertEquals("sheet:1", optin.sheet)
            assertEquals(ask.ask, optin.ask(ask))
        }
    }

    @Test
    fun aReasonThisVersionCannotDrawIsNotAsked() = runTest {
        val optin = optin()
        assertNull(optin.ask(LessonOptinDto(LessonAskDto("lesson_end:1:friend", "friend"))))
        assertNull(optin.ask(LessonOptinDto()))
        assertNull(optin.ask(null))
        for (reason in listOf("streak", "freeze", "league")) {
            assertNotNull(optin.ask(LessonOptinDto(LessonAskDto("lesson_end:1:$reason", reason))))
        }
    }

    private fun widget(key: String, withoutReminders: Boolean = false) =
        LessonOptinDto(widget = LessonWidgetDto(key, withoutReminders))

    @Test
    fun theDaysOffersDoNotDependOnTheReminders() = runTest {
        for (permission in listOf(ASKABLE, BLOCKED, GRANTED, null)) for (day in 1..3) {
            assertEquals("widget_day:$day", optin(permission = permission).offer(widget("widget_day:$day"))?.key)
        }
        assertNull(optin().offer(null))
        assertNull(optin().offer(ask))
    }

    @Test
    fun theQuietOfferIsOnlyForAPhoneWithoutReminders() = runTest {
        val quiet = widget("widget_quiet:1", withoutReminders = true)
        for (permission in listOf(ASKABLE, BLOCKED)) assertNotNull(optin(permission = permission).offer(quiet))
        for (permission in listOf(GRANTED, null)) assertNull(optin(permission = permission).offer(quiet))
    }

    @Test
    fun nothingIsOfferedAfterTheLearnersOwnOffOrWithoutAnAccount() = runTest {
        assertNull(optin(wanted = false).offer(widget("widget_day:1")))
        assertNull(optin(owner = null).offer(widget("widget_day:1")))
    }

    @Test
    fun anOfferThisVersionCannotDrawIsLeftOut() = runTest {
        // The reward promises 2x XP, which nothing gives yet.
        for (key in listOf("widget_reward:1", "widget_day:4", "widget_onboarding:1", "")) {
            assertNull(key, optin().offer(widget(key)))
        }
        // Each offer has its own drawn scene, and a day's number is that day.
        for (offer in WidgetOffer.entries) assertTrue(offer.name, offer.scene in WidgetScenes.ART)
        assertEquals(listOf(1, 2, 3), (1..3).map { WidgetOffer.of("widget_day:$it")?.days })
        assertEquals(WidgetOffer.QUIET, WidgetOffer.of("widget_quiet:2"))
    }

    private val looks = WidgetLooksDto(total = 20, open = mapOf("4" to null, "5" to "2026-12-23"), newest = 5,
        newestDay = "2026-12-23", momentKey = "widget-look:2026-12-23:5")

    @Test
    fun aLessonEndsWithOneWidgetScreenInTheServersOrder() {
        fun offer(key: String) = LessonWidgetDto(key)
        // The day's offer stands for the scene it opened, the quiet offer waits behind a new scene.
        assertEquals(LessonClosing.Offer(offer("widget_day:2")), LessonClosing.of(offer("widget_day:2"), looks))
        assertEquals(LessonClosing.NewScene(looks, null), LessonClosing.of(offer("widget_quiet:1"), looks))
        assertEquals(LessonClosing.Offer(offer("widget_quiet:1")), LessonClosing.of(offer("widget_quiet:1"), null))
        // Without a widget the scene's own screen is the offer; with one there is no offer at all.
        assertEquals(LessonClosing.NewScene(looks, "widget_look:2"), LessonClosing.of(offer("widget_look:2"), looks))
        assertEquals(LessonClosing.NewScene(looks, null), LessonClosing.of(null, looks))
        // Shown already, unknown here or nothing new: nothing follows.
        for (nothing in listOf(null, looks.copy(momentKey = null), looks.copy(newest = 33))) {
            assertNull(LessonClosing.of(null, nothing))
            assertNull(LessonClosing.of(offer("widget_look:2"), nothing))
        }
        assertEquals(LessonClosing.NewScene(looks, null), LessonClosing.of(offer("widget_reward:1"), looks))
    }

    @Test
    fun aNewSceneIsAnOfferOnlyForALearnerWhoMayBeAsked() = runTest {
        val home = CourseOptinDto(look = OptinScreenDto("widget_look:2"))
        for (permission in listOf(ASKABLE, GRANTED, null)) {
            val optin = optin(permission = permission).apply { due(home) }
            assertEquals("widget_look:2", optin.look)
            assertEquals("widget_look:2", optin.offer(widget("widget_look:2"))?.key)
        }
        assertNull(optin(wanted = false).apply { due(home) }.look)
        assertNull(optin(owner = null).apply { due(home) }.look)
        assertNull(optin(wanted = false).offer(widget("widget_look:2")))
        assertNull(optin().apply { due(CourseOptinDto()) }.look)
    }

    @Test
    fun aSceneSaysWhyItOpened() {
        val lines = (1..20).map(::sceneReason)
        assertEquals("three special lessons and one line for the streak days", 4, lines.toSet().size)
        assertEquals(1, lines.drop(3).toSet().size)
    }

    @Test
    fun windowsOpenByThemselvesOnlyWhileTheAsksAreClosed() {
        val closed = CourseMapper.toDomain(CourseMapDto())
        val open = CourseMapper.toDomain(CourseMapDto(optin = CourseOptinDto()))
        assertTrue(opensByItself(closed, stale = false, offline = false))
        assertFalse(opensByItself(open, stale = false, offline = false))
        // An old copy may be from before the switch-on: online the fresh one is waited for.
        assertFalse(opensByItself(closed, stale = true, offline = false))
        assertTrue(opensByItself(closed, stale = true, offline = true))
        assertFalse(opensByItself(open, stale = true, offline = true))
        assertFalse(opensByItself(null, stale = false, offline = false))
    }

    @Test
    fun aScreenIsCountedOnce() = runTest {
        val optin = optin()
        assertFalse(optin.seen("banner:1"))
        optin.shown("banner:1")
        optin.shown("banner:1")
        runCurrent()
        assertTrue(optin.seen("banner:1"))
        assertEquals(listOf("banner:1 shown"), told())
    }

    @Test
    fun theSystemWindowOpensOnlyFromTheButton() = runTest {
        val optin = optin()
        optin.shown("banner:1")
        optin.openSheet("sheet:1")
        assertEquals(0, windows)
        optin.accept("banner:1")
        assertEquals(1, windows)
        // A second tap before the answer opens nothing more.
        optin.accept("banner:1")
        assertEquals(1, windows)
        assertEquals(0, settings)
    }

    @Test
    fun allowingItInTheWindowTurnsRemindersOnAndEndsEveryAsk() = runTest {
        val optin = optin()
        optin.accept("lesson_end:1:streak")
        assertNull(optin.finished)
        optin.answered(GRANTED)
        runCurrent()
        assertEquals("lesson_end:1:streak", optin.finished)
        assertEquals(1, granted)
        // The screen takes the answer away with it.
        optin.closed()
        assertNull(optin.finished)
        assertEquals(listOf("lesson_end:1:streak accept", "lesson_end:1:streak result granted"), told())
        assertNull(optin.banner)
        assertNull(optin.sheet)
    }

    @Test
    fun refusingItInTheWindowPutsTheBannerAwayForNow() = runTest {
        reply = ApiResult.Success(CourseOptinDto())
        val optin = optin()
        optin.accept("banner:1")
        optin.answered(BLOCKED)
        assertNull(optin.banner)
        runCurrent()
        assertEquals(0, granted)
        assertEquals(listOf("banner:1 accept", "banner:1 result blocked", "banner:1 close"), told())
        assertTrue(optin.open)
    }

    @Test
    fun afterARefusalTheSameButtonLeadsToTheSettings() = runTest {
        val optin = optin(permission = BLOCKED)
        optin.accept("sheet:1")
        assertEquals(0, windows)
        assertEquals(1, settings)
        optin.returned(GRANTED)
        runCurrent()
        assertEquals(1, granted)
        assertEquals("sheet:1", optin.finished)
        assertEquals(listOf("sheet:1 accept", "sheet:1 result granted"), told())
        assertNull(optin.banner)
    }

    @Test
    fun aPhoneThatRefusesWithoutItsWindowOpensTheSettings() = runTest {
        val optin = optin()
        optin.accept("sheet:1")
        assertEquals(1, windows)
        optin.answered(BLOCKED, unseen = true)
        assertEquals("the tap leads on to the phone's settings", 1, settings)
        assertNull(optin.finished)
        optin.returned(GRANTED)
        runCurrent()
        assertEquals(1, granted)
        assertEquals("sheet:1", optin.finished)
        assertEquals(listOf("sheet:1 accept", "sheet:1 result blocked", "sheet:1 result granted"), told())
    }

    @Test
    fun comingBackFromTheSettingsWithoutItIsNoSystemAnswer() = runTest {
        val optin = optin(permission = BLOCKED)
        optin.accept("lesson_end:2:league")
        optin.returned(BLOCKED)
        runCurrent()
        assertEquals(0, granted)
        assertEquals("lesson_end:2:league", optin.finished)
        assertEquals(listOf("lesson_end:2:league accept"), told())
    }

    @Test
    fun aReturnToTheAppAloneOnlyReadsThePermission() = runTest {
        val optin = optin(permission = BLOCKED)
        optin.returned(GRANTED)
        assertNull(optin.banner)
        optin.returned(BLOCKED)
        assertEquals("banner:1", optin.banner)
        // The window of our own Settings switch is not one of these asks.
        optin.answered(BLOCKED)
        runCurrent()
        assertNull(optin.finished)
        assertEquals(0, granted)
        assertTrue(sent.isEmpty())
    }

    @Test
    fun aPhoneWithoutThatSettingsPageStillLeavesTheScreen() = runTest {
        val optin = optin(permission = BLOCKED)
        optin.openPhoneSettings = { false }
        optin.accept("lesson_end:1:streak")
        assertEquals("lesson_end:1:streak", optin.finished)
    }

    @Test
    fun theSheetAnswersOnceAndStaysAway() = runTest {
        for ((action, key) in listOf("never" to "sheet:1", "close" to "sheet:1")) {
            sent.clear()
            val optin = optin()
            optin.openSheet(key)
            assertEquals(key, optin.openSheet)
            optin.answerSheet(key, action)
            runCurrent()
            assertNull(optin.openSheet)
            // Even if the server could not be told, this visit does not ask again.
            assertNull(optin.sheet)
            assertEquals(listOf("$key shown", "$key $action"), told())
        }
    }

    @Test
    fun theNewestAnswerWinsAndReportsGoInOrder() = runTest {
        val first = CompletableDeferred<ApiResult<CourseOptinDto?>>()
        val order = mutableListOf<String>()
        val optin = ReminderOptin(this) {
            order += it.action
            if (it.action == "shown") first.await() else ApiResult.Success(CourseOptinDto(sheet = OptinScreenDto("sheet:1")))
        }
        optin.phone("one", true, ASKABLE)
        optin.due(due)
        optin.shown("banner:1")
        optin.closeBanner("banner:1")
        runCurrent()
        assertEquals(listOf("shown"), order)
        first.complete(ApiResult.Success(due))
        runCurrent()
        assertEquals(listOf("shown", "close"), order)
        // The late answer still held the banner the learner has just put away.
        assertNull(optin.banner)
        assertEquals("sheet:1", optin.sheet)
    }

    @Test
    fun anotherAccountStartsCleanAndGetsNoLateAnswer() = runTest {
        val late = CompletableDeferred<ApiResult<CourseOptinDto?>>()
        val optin = ReminderOptin(this) { sent += it; late.await() }
        optin.phone("one", true, ASKABLE)
        optin.due(CourseOptinDto(banner = OptinScreenDto("banner:1")))
        optin.shown("banner:1")
        optin.openSheet("sheet:1")
        optin.phone("two", true, ASKABLE)
        optin.due(CourseOptinDto())
        late.complete(ApiResult.Success(due))
        runCurrent()
        assertNull(optin.banner)
        assertNull(optin.openSheet)
        assertFalse(optin.seen("banner:1"))
    }

    @Test
    fun aChangedPermissionIsToldAndAFailureIsNotTakenForSaved() = runTest {
        val optin = optin(permission = GRANTED)
        assertTrue(optin.tellPermission(GRANTED))
        assertEquals(listOf("state changed granted"), told())
        reply = ApiResult.Failure(ApiError.Unknown)
        assertFalse(optin.tellPermission(BLOCKED))
        assertTrue(optin.open)
    }

    @Test
    fun theServersAnswersAreReadAsSent() {
        val open = json.decodeFromString<CourseMapDto>("""{"optin":{"banner":{"key":"banner:3"},"sheet":null}}""")
        assertEquals("banner:3", CourseMapper.toDomain(open).optin?.banner?.key)
        assertNull(CourseMapper.toDomain(open).optin?.sheet)
        assertEquals(CourseOptinDto(), json.decodeFromString<CourseMapDto>("""{"optin":{"banner":null,"sheet":null}}""").optin)
        // The feature is closed, or the server is older.
        assertNull(CourseMapper.toDomain(json.decodeFromString<CourseMapDto>("{}")).optin)

        val end = json.decodeFromString<CourseCompleteResponse>(
            """{"ok":true,"optin":{"ask":{"key":"lesson_end:2:freeze","reason":"freeze"},"widget":null}}""",
        )
        assertEquals(LessonAskDto("lesson_end:2:freeze", "freeze", null), end.optin?.ask)
        assertNull(json.decodeFromString<CourseCompleteResponse>("""{"ok":true}""").optin)
        val offer = json.decodeFromString<CourseCompleteResponse>(
            """{"ok":true,"optin":{"ask":null,"widget":{"key":"widget_quiet:1","screen":"E6","reward":false,"without_reminders":true}}}""",
        )
        assertEquals(LessonOptinDto(widget = LessonWidgetDto("widget_quiet:1", withoutReminders = true)), offer.optin)
    }

    @Test
    fun aReportCarriesOnlyItsOwnField() = runTest {
        val bodies = mutableListOf<StudyPreferencesRequestDto>()
        fun repository(answer: StudyPreferencesResponseDto) = StudyPreferencesRepository(
            api = object : AndroidStudyPreferencesApi {
                override suspend fun setStudyPreferences(
                    authorization: String,
                    body: StudyPreferencesRequestDto,
                ): Response<StudyPreferencesResponseDto> {
                    bodies += body
                    return Response.success(answer)
                }
            },
            accessToken = { ApiResult.Success("token") },
        )
        val saved = repository(StudyPreferencesResponseDto(ok = true, optin = due))
            .reportOptin(OptinReportDto("banner:1", "result", "granted"))
        assertEquals(ApiResult.Success(due), saved)
        assertEquals("""{"optin":{"key":"banner:1","action":"result","permission":"granted"}}""", json.encodeToString(bodies.single()))
        assertTrue(repository(StudyPreferencesResponseDto(ok = false)).reportOptin(OptinReportDto("banner:1", "shown")) is ApiResult.Failure)
    }

    @Test
    fun theOnboardingsAnswersAreKeptForTheAccountThatFollows() = runTest {
        val kept = mutableListOf<OptinReportDto>()
        val optin = optin(owner = null, block = null).apply { keep = { kept += it } }
        optin.shown(ONBOARDING_REMINDER)
        optin.accept(ONBOARDING_REMINDER)
        assertEquals(1, windows)
        optin.answered(GRANTED)
        optin.shown(ONBOARDING_WIDGET)
        optin.answer(ONBOARDING_WIDGET, "accept")
        runCurrent()
        assertTrue(sent.isEmpty())
        assertEquals(ONBOARDING_REMINDER, optin.finished)
        assertEquals(
            listOf(
                OptinReportDto("onboarding:1", "shown"), OptinReportDto("onboarding:1", "accept"),
                OptinReportDto("onboarding:1", "result", "granted"),
                OptinReportDto("widget_onboarding:1", "shown"), OptinReportDto("widget_onboarding:1", "accept"),
            ),
            kept,
        )
        // Signed in: they go out like any other report.
        optin.phone("one", true, GRANTED)
        optin.due(due)
        assertTrue(optin.tell(kept.first()))
        assertEquals(listOf("onboarding:1 shown"), told())
    }

    @Test
    fun keptAnswersLeaveInOrderAndEachOnce() {
        val shown = OptinReportDto("onboarding:1", "shown")
        val result = OptinReportDto("onboarding:1", "result", "blocked")
        assertNull(KeptReports.first(null))
        var kept: String? = KeptReports.add(null, shown)
        kept = KeptReports.add(kept, result)
        kept = KeptReports.add(kept, shown)
        assertEquals(shown, KeptReports.first(kept))
        kept = KeptReports.drop(kept, shown)
        assertEquals(result, KeptReports.first(kept))
        // A line nobody can read does not stand in the way for ever.
        assertEquals(result, KeptReports.first("not json\n" + kept))
        assertNull(KeptReports.drop("not json\n" + kept, result))
    }

    @Test
    fun theWidgetIsOfferedOnANewSceneAlsoWhenTheServersWordComesAfterIt() {
        val held = HeldLook()
        assertNull("the scene is drawn first", held.of(null))
        assertEquals("widget_look:2", held.of("widget_look:2"))
        // The report «shown» brings the next word: nothing more is due. The screen keeps its button.
        assertEquals("widget_look:2", held.of(null))
    }

    @Test
    fun aNewSceneStaysOnTheCourseHomeUntilTheLearnerLeavesIt() {
        val scene = WidgetLooksDto(momentKey = "widget-look:2026-12-23:8")
        val open = HeldLooks()
        assertNull(open.of(null, closed = null))
        assertEquals(scene, open.of(scene, closed = null))
        assertEquals("the course is read again after the launcher's window", scene, open.of(null, closed = null))
        assertNull(open.of(null, closed = scene.momentKey))
        assertNull(open.of(null, closed = scene.momentKey))
    }
}
