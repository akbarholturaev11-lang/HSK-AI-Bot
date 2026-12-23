package com.pomp.hskai.feature.foundation

import com.pomp.hskai.core.audio.LessonAudioPlayer
import com.pomp.hskai.core.audio.VoiceRecorder
import com.pomp.hskai.core.audio.VoiceRecording
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidCourseApi
import com.pomp.hskai.data.api.AndroidFeatureApi
import com.pomp.hskai.data.api.AndroidFoundationApi
import com.pomp.hskai.data.api.FoundationCompleteRequest
import com.pomp.hskai.data.api.FoundationCompleteResponse
import com.pomp.hskai.data.api.FoundationResponseDto
import com.pomp.hskai.data.local.CourseMapDao
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.data.repository.FeatureRepository
import com.pomp.hskai.feature.moments.MomentLedger
import com.pomp.hskai.feature.moments.StreakMoment
import java.io.IOException
import java.lang.reflect.Proxy
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.Json
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

private val json = Json { ignoreUnknownKeys = true }

private const val STARTER = """
{"ok":true,"foundation":{"id":"starter0_hsk1","version":1,"required_objectives":["meaning","build","listen"],"cards":[
  {"type":"choice","card_id":"a","objective_id":"meaning","options":["1","2"],"correct_index":0},
  {"type":"builder","card_id":"b","objective_id":"build","tokens":["你","好"],"answer_tokens":["你","好"]},
  {"type":"listen_choice","card_id":"c","objective_id":"listen","options":["1","2"],"correct_index":1},
  {"type":"result","card_id":"d"}]},
 "status":{"required":true,"completed":%s}}
"""

private const val DAY_ONE = """
"gamification":{"streak":1,"streak_updated":%s,"duplicate":%s,"awarded_xp":25,"local_date":"2026-12-21",
  "week_start":"2026-12-21","week_activity_dates":["2026-12-21"],
  "moment":{"kind":"ignite","key":"ignite:2026-12-21","trigger":"first","ask_goal":false}}
"""

/** Starter 0 counts as the first study day (owner, 2026-12-23). */
@OptIn(ExperimentalCoroutinesApi::class)
class FoundationFirstStudyDayTest {
    private val dispatcher = StandardTestDispatcher()

    @Before fun before() { Dispatchers.setMain(dispatcher); MomentLedger.clearForTest() }
    @After fun after() { Dispatchers.resetMain(); MomentLedger.clearForTest() }

    private inline fun <reified T> unused(): T = Proxy.newProxyInstance(
        T::class.java.classLoader, arrayOf(T::class.java),
    ) { _, method, _ -> error("Unexpected dependency: ${method.name}") } as T

    /** [answer] is the completion's body, or null when the answer is lost after the save. */
    private class Starter(private val answer: String?) : AndroidFoundationApi {
        val sent = mutableListOf<FoundationCompleteRequest>()
        override suspend fun foundation(authorization: String): Response<FoundationResponseDto> =
            Response.success(json.decodeFromString(STARTER.format(sent.isNotEmpty())))

        override suspend fun completeFoundation(
            authorization: String,
            body: FoundationCompleteRequest,
        ): Response<FoundationCompleteResponse> {
            sent += body
            return Response.success(json.decodeFromString(answer ?: throw IOException("answer lost")))
        }
    }

    private fun model(api: Starter) = FoundationViewModel(
        repository = CourseRepository(
            unused<AndroidCourseApi>(), { ApiResult.Success("token") }, unused<CourseMapDao>(),
            json = json, foundationApi = api, ioDispatcher = dispatcher,
        ),
        featureRepository = FeatureRepository(unused<AndroidFeatureApi>(), { ApiResult.Success("token") }),
        recorder = object : VoiceRecorder {
            override val isRecording = false
            override fun start() = Unit
            override suspend fun stop(): VoiceRecording = error("not recording")
            override fun cancel() = Unit
        },
        audioPlayer = object : LessonAudioPlayer {
            override suspend fun play(mp3: ByteArray, speed: Float) = Unit
            override fun release() = Unit
        },
        language = AppLanguage.UZBEK,
    )

    private fun finished(answer: String?): FoundationUiState {
        var state = FoundationUiState()
        runTest(dispatcher) {
            val api = Starter(answer)
            val vm = model(api)
            advanceUntilIdle()
            vm.choose(0); vm.advance()
            vm.addBuilderToken("你"); vm.addBuilderToken("好"); vm.submitBuilder(); vm.advance()
            vm.choose(1); vm.advance()
            vm.advance()
            advanceUntilIdle()
            state = vm.state.value
            assertEquals(1, api.sent.size)
        }
        return state
    }

    private fun answer(duplicate: Boolean, award: String = "") =
        """{"ok":true,"duplicate":$duplicate,"foundation":{"required":true,"completed":true}${if (award.isEmpty()) "" else ",$award"}}"""

    @Test fun theFirstCompletionBringsTheDayOneStreakScreen() {
        val state = finished(answer(false, DAY_ONE.format(true, false)))
        assertTrue(state.completed)
        val moment = checkNotNull(state.streakMoment)
        assertEquals(StreakMoment.Kind.IGNITE, moment.kind)
        assertEquals("ignite:2026-12-21", moment.key)
        assertEquals(0 to 1, moment.from to moment.to)
        assertNull("no offer, no time on the button", moment.studyTime)
    }

    /** ALR-31: the screen after Starter 0 names tomorrow's time like the one after a lesson. */
    @Test fun theDayOneScreenAfterStarterZeroCarriesTheTimeOffer() {
        val offered = DAY_ONE.replace("\"ask_goal\":false", "\"ask_goal\":false,\"study_time\":{\"time\":\"19:40\"}")
        assertEquals("19:40", finished(answer(false, offered.format(true, false))).streakMoment?.studyTime?.time)
    }

    @Test fun aResendStillBringsAScreenNobodyHasSeenButNeverASecondOne() {
        assertNotNull(finished(answer(true, DAY_ONE.format(false, true))).streakMoment)
        MomentLedger.mark("ignite:2026-12-21")
        val again = finished(answer(true, DAY_ONE.format(false, true)))
        assertTrue(again.completed)
        assertNull(again.streakMoment)
    }

    @Test fun anOlderServerOrALostAnswerOpensTheCourseWithoutAScreen() {
        val old = finished(answer(false))
        assertTrue(old.completed)
        assertNull(old.streakMoment)
        // The save is confirmed by reading the status; the server keeps the
        // moment, so the first lesson's end shows it.
        val lost = finished(null)
        assertTrue(lost.completed)
        assertNull(lost.streakMoment)
    }
}
