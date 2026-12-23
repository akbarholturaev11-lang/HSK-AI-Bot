package com.pomp.hskai.feature.course

import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidCourseApi
import com.pomp.hskai.data.api.CourseLessonDto
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.api.CourseProgressDto
import com.pomp.hskai.data.api.CourseQuestsDto
import com.pomp.hskai.data.api.CourseTodayDto
import com.pomp.hskai.data.api.CourseTodayTaskDto
import com.pomp.hskai.data.api.CourseUnitDto
import com.pomp.hskai.data.api.QuestChestDto
import com.pomp.hskai.data.api.QuestChestRequest
import com.pomp.hskai.data.api.QuestChestResponse
import com.pomp.hskai.data.api.QuestMonthDto
import com.pomp.hskai.data.api.QuestRewardDto
import com.pomp.hskai.data.api.QuestWeekDto
import com.pomp.hskai.data.local.CourseMapCacheEntity
import com.pomp.hskai.data.local.CourseMapDao
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.domain.model.QuestChest
import com.pomp.hskai.domain.model.QuestMonth
import com.pomp.hskai.domain.model.QuestWeek
import com.pomp.hskai.domain.model.QuestChestState
import com.pomp.hskai.domain.model.TodayTask
import com.pomp.hskai.domain.model.TodayTaskAccess
import java.io.IOException
import java.lang.reflect.Proxy
import java.time.Instant
import java.time.ZoneId
import kotlin.collections.ArrayDeque
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

/** Opening a quest chest, and the small rules the card, the map and the page share. */
@OptIn(ExperimentalCoroutinesApi::class)
class CourseQuestsTest {
    private val dispatcher = StandardTestDispatcher()
    @Before fun setUp() = Dispatchers.setMain(dispatcher)
    @After fun tearDown() = Dispatchers.resetMain()

    private val first = QuestChestDto(day = "2026-12-22", chest = "first")

    private fun quests(chest: QuestChestDto? = first, week: String = "locked", opened: Int = 12) = CourseQuestsDto(
        localDay = "2026-12-22", chest = chest,
        week = QuestWeekDto(start = "2026-12-21", goal = 390, me = 165, panda = 100, pace = 20, chest = week),
        month = QuestMonthDto(month = "2026-12", opened = opened, goal = 20),
    )

    private fun map(quests: CourseQuestsDto?) = CourseMapDto(
        ok = true, level = "hsk4", progress = CourseProgressDto(xp = 2371),
        units = listOf(CourseUnitDto(number = 1, lessons = listOf(CourseLessonDto(order = 1, status = "current")))),
        today = CourseTodayDto(goalXp = 50, doneXp = 20, tasks = listOf(CourseTodayTaskDto(type = "continue_lesson", done = true))),
        quests = quests,
    )

    /** Answers map reads and chest openings from two lists; a `null` map is a lost connection. */
    private inner class Server(vararg answers: CourseMapDto?) {
        private val maps = ArrayDeque(answers.toList())
        val asked = mutableListOf<QuestChestRequest>()
        var mapCalls = 0
        var answer: () -> Response<QuestChestResponse> = { error("unexpected chest") }

        private val api = Proxy.newProxyInstance(
            AndroidCourseApi::class.java.classLoader, arrayOf(AndroidCourseApi::class.java),
        ) { _, method, args ->
            when (method.name) {
                "courseMap" -> {
                    mapCalls++
                    Response.success(maps.removeFirst() ?: throw IOException("offline"))
                }
                "openQuestChest" -> {
                    asked += args!![1] as QuestChestRequest
                    answer()
                }
                else -> error("Unexpected API call: ${method.name}")
            }
        } as AndroidCourseApi

        private val dao = object : CourseMapDao {
            private val rows = mutableMapOf<String, CourseMapCacheEntity>()
            override suspend fun find(level: String) = rows[level]
            override suspend fun findMostRecent() = rows.values.firstOrNull()
            override suspend fun upsert(entity: CourseMapCacheEntity) { rows[entity.level] = entity }
            override suspend fun clear() = rows.clear()
        }

        val model = CourseViewModel(CourseRepository(
            api = api, accessToken = { ApiResult.Success("test-token") }, dao = dao,
            json = Json { ignoreUnknownKeys = true },
        ))
    }

    private fun refused(status: Int, code: String): Response<QuestChestResponse> =
        Response.error(status, """{"ok":false,"error":"$code"}""".toResponseBody("application/json".toMediaType()))

    @Test
    fun `the plan chest opens with the server's own words and the numbers follow`() = runTest(dispatcher) {
        val after = quests(chest = null, opened = 13)
        val server = Server(map(quests()), map(after))
        server.answer = {
            Response.success(QuestChestResponse(
                ok = true, rewards = listOf(QuestRewardDto("xp", 5)), xp = 2376, dailyXp = 25, weeklyXp = 25, quests = after))
        }
        runCurrent()
        server.model.openQuestChest()
        assertEquals(QuestOpening(), server.model.state.value.questOpening) // closed until the answer
        server.model.continueQuestOpening()
        assertEquals(QuestOpening(), server.model.state.value.questOpening) // and nothing to leave to
        server.model.openQuestChest()
        runCurrent()

        assertEquals(listOf(QuestChestRequest(chest = "first", day = "2026-12-22")), server.asked)
        assertEquals(listOf(QuestReward.Xp(5)), server.model.state.value.questOpening!!.rewards)
        assertNull(server.model.state.value.map!!.quests!!.chest)
        assertEquals(13, server.model.state.value.map!!.quests!!.month.opened)
        server.model.continueQuestOpening()
        assertNull(server.model.state.value.questOpening)
    }

    @Test
    fun `a connection lost after the chest does not bring it back`() = runTest(dispatcher) {
        val server = Server(map(quests()), null)
        server.answer = {
            Response.success(QuestChestResponse(
                ok = true, rewards = listOf(QuestRewardDto("xp", 5)), xp = 2376, dailyXp = 25, weeklyXp = 25,
                quests = quests(chest = null, opened = 13)))
        }
        runCurrent()
        server.model.openQuestChest()
        runCurrent()
        val state = server.model.state.value
        assertTrue("the learner still sees that the map is an old one", state.isStale)
        assertNull(state.map!!.quests!!.chest)
        assertEquals(13, state.map!!.quests!!.month.opened)
        assertEquals(2376, state.map!!.progress.xp)
        assertEquals(25, state.map!!.today!!.doneXp)
    }

    @Test
    fun `one task gives both rewards and the twentieth chest shows its badge after them`() = runTest(dispatcher) {
        val server = Server(map(quests(first.copy(chest = "both"))), map(quests(null)))
        server.answer = {
            Response.success(QuestChestResponse(
                ok = true, rewards = listOf(QuestRewardDto("xp", 5), QuestRewardDto("freeze", 1)),
                badge = "2026-12", quests = quests(null, opened = 20)))
        }
        runCurrent()
        server.model.openQuestChest()
        runCurrent()
        val opening = server.model.state.value.questOpening!!
        assertEquals(listOf(QuestReward.Xp(5), QuestReward.Freeze), opening.rewards)
        assertFalse(opening.showsBadge)
        server.model.continueQuestOpening()
        assertTrue(server.model.state.value.questOpening!!.showsBadge)
        server.model.continueQuestOpening()
        assertNull(server.model.state.value.questOpening)
    }

    @Test
    fun `the week chest is asked by its Monday and only when it is ready`() = runTest(dispatcher) {
        val server = Server(map(quests(null)), map(quests(null, week = "ready")), map(quests(null, week = "opened")))
        runCurrent()
        server.model.openWeekChest()
        server.model.openQuestChest() // no plan chest waits either
        assertNull(server.model.state.value.questOpening)
        server.model.load()
        runCurrent()
        server.answer = {
            Response.success(QuestChestResponse(ok = true, rewards = listOf(QuestRewardDto("xp", 20)), quests = quests(null, week = "opened")))
        }
        server.model.openWeekChest()
        runCurrent()
        assertEquals(listOf(QuestChestRequest(chest = "week", day = "2026-12-21")), server.asked)
        assertEquals(QuestChestState.OPENED, server.model.state.value.map!!.quests!!.week.chest)
    }

    @Test
    fun `a failure keeps the chest and a changed day asks for the map without a word`() = runTest(dispatcher) {
        val server = Server(map(quests()), map(quests(null)))
        runCurrent()
        server.answer = { refused(503, "quests_unavailable") }
        server.model.openQuestChest()
        runCurrent()
        assertNull(server.model.state.value.questOpening)
        assertTrue(server.model.state.value.questError is ApiError)
        assertEquals(1, server.mapCalls)
        server.model.consumeQuestError()
        server.answer = { refused(409, "quest_chest_not_ready") }
        server.model.openQuestChest()
        runCurrent()
        assertNull(server.model.state.value.questOpening)
        assertNull(server.model.state.value.questError)
        assertEquals(2, server.mapCalls)
        assertNull(server.model.state.value.map!!.quests!!.chest)
    }

    @Test
    fun `a map without the block has no quests at all`() = runTest(dispatcher) {
        val server = Server(map(null))
        runCurrent()
        assertNull(server.model.state.value.map!!.quests)
        server.model.openQuestChest()
        server.model.openWeekChest()
        assertNull(server.model.state.value.questOpening)
        assertTrue(server.asked.isEmpty())
    }

    @Test
    fun `the chest stands on the last finished step and yesterday's on none`() {
        fun task(done: Boolean) = TodayTask("skill_drill", null, null, null, done, TodayTaskAccess.OPEN, true)
        val tasks = listOf(task(true), task(false), task(true), task(false))
        val chest = QuestChest(day = "2026-12-22", kind = "first", yesterday = false)
        assertEquals(2, planChestIndex(tasks, chest))
        assertEquals(-1, planChestIndex(tasks, chest.copy(yesterday = true)))
        assertEquals(-1, planChestIndex(tasks, null))
    }

    @Test
    fun `the time left reads right in one form and in three`() {
        val hour = 3_600_000L
        fun uz(millis: Long) = questTimeLeft(millis, "{n} kun", "{n} soat", "{n} daqiqa")
        fun ru(days: Int) = questTimeLeft(days * 24 * hour + 1, "{n} день|дня|дней", "{n} ч", "{n} мин")
        assertEquals("1 daqiqa", uz(1))
        assertEquals("59 daqiqa", uz(hour - 60_000))
        assertEquals("23 soat", uz(24 * hour - 1))
        assertEquals("9 kun", uz(9 * 24 * hour))
        assertEquals(listOf("1 день", "2 дня", "5 дней", "11 дней", "12 дней", "21 день", "22 дня"), listOf(1, 2, 5, 11, 12, 21, 22).map(::ru))
    }

    @Test
    fun `the week and the month end at the learner's midnight`() {
        val zone = ZoneId.of("Asia/Dushanbe")
        val week = QuestWeek("2026-12-21", 390, 0, 0, 20, QuestChestState.LOCKED)
        val month = QuestMonth("2026-12", 0, 20)
        assertEquals("2026-12-27T19:00:00Z", Instant.ofEpochMilli(week.endsAtMillis(zone)!!).toString())
        assertEquals("2026-12-31T19:00:00Z", Instant.ofEpochMilli(month.endsAtMillis(zone)!!).toString())
        assertNull(week.copy(start = "").endsAtMillis(zone))
        assertNull(month.copy(month = "?").endsAtMillis(zone))
    }

    @Test
    fun `the badge names its month in Chinese`() {
        assertEquals(
            listOf("一月", "二月", "九月", "十月", "十一月", "十二月", "月"),
            listOf("2026-01", "2026-02", "2026-09", "2026-10", "2026-11", "2026-12", "").map(::questMonthHan),
        )
    }
}
