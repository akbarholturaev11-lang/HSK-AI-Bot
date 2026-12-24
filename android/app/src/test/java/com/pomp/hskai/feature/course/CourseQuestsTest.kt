package com.pomp.hskai.feature.course

import com.pomp.hskai.R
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
import com.pomp.hskai.data.api.QuestFriendRequest
import com.pomp.hskai.data.api.QuestFriendResponse
import com.pomp.hskai.data.api.QuestFriendsDto
import com.pomp.hskai.data.api.QuestMonthDto
import com.pomp.hskai.data.api.QuestPersonDto
import com.pomp.hskai.data.api.QuestRewardDto
import com.pomp.hskai.data.api.QuestWeekDto
import com.pomp.hskai.data.api.RewardChestDto
import com.pomp.hskai.data.api.RewardChestOpenResponse
import com.pomp.hskai.data.local.CourseMapCacheEntity
import com.pomp.hskai.data.local.CourseMapDao
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.domain.model.QuestChest
import com.pomp.hskai.domain.model.QuestMonth
import com.pomp.hskai.domain.model.QuestWeek
import com.pomp.hskai.domain.model.QuestChestState
import com.pomp.hskai.domain.model.QuestMate
import com.pomp.hskai.domain.model.QuestPerson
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

    private fun map(quests: CourseQuestsDto?, pathChest: Boolean = false) = CourseMapDto(
        ok = true, level = "hsk4", progress = CourseProgressDto(xp = 2371, rewardChest = RewardChestDto(ready = pathChest)),
        units = listOf(CourseUnitDto(number = 1, lessons = listOf(CourseLessonDto(order = 1, status = "current")))),
        today = CourseTodayDto(goalXp = 50, doneXp = 20, tasks = listOf(CourseTodayTaskDto(type = "continue_lesson", done = true))),
        quests = quests,
    )

    /** Answers map reads from a list and commands one by one; a `null` map is a lost connection. */
    private inner class Server(vararg answers: CourseMapDto?) {
        private val maps = ArrayDeque(answers.toList())
        val asked = mutableListOf<QuestChestRequest>()
        var mapCalls = 0
        var answer: () -> Response<QuestChestResponse> = { error("unexpected chest") }
        var pathChests = 0
        val commands = mutableListOf<QuestFriendRequest>()
        var command: () -> Response<QuestFriendResponse> = { error("unexpected command") }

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
                "openRewardChest" -> {
                    pathChests++
                    Response.success(RewardChestOpenResponse(ok = true, rewardType = "freeze", rewardValue = 1))
                }
                "questFriend" -> {
                    commands += args!![1] as QuestFriendRequest
                    command()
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

    private fun <T> refused(status: Int, code: String): Response<T> =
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
    fun `after a lesson one chest opens by itself and the plan's is the first`() = runTest(dispatcher) {
        val server = Server(map(quests(), pathChest = true), map(quests(null), pathChest = true), map(quests(null)))
        server.answer = {
            Response.success(QuestChestResponse(ok = true, rewards = listOf(QuestRewardDto("xp", 5)), quests = quests(null)))
        }
        runCurrent()
        assertFalse(server.model.state.value.chestOnScreen)
        server.model.openEarnedChest()
        assertTrue("the next part waits for it", server.model.state.value.chestOnScreen)
        runCurrent()
        assertEquals(1, server.asked.size)
        assertEquals(0, server.pathChests)
        server.model.continueQuestOpening()
        assertFalse(server.model.state.value.chestOnScreen)

        server.model.openEarnedChest() // the next lesson: the chest of the path has waited
        assertTrue(server.model.state.value.chestOnScreen)
        runCurrent()
        assertEquals(1, server.pathChests)
        assertTrue(server.model.state.value.chestRewardIsFreeze)
        assertTrue(server.model.state.value.chestOnScreen)
        server.model.consumeChestReward()
        assertFalse(server.model.state.value.chestOnScreen)

        server.model.openEarnedChest() // nothing is left
        assertFalse(server.model.state.value.chestOnScreen)
        assertEquals(1, server.asked.size + server.pathChests - 1)
    }

    @Test
    fun `an old map opens no chest after a lesson`() = runTest(dispatcher) {
        val server = Server(map(quests(), pathChest = true), null)
        runCurrent()
        server.model.load()
        runCurrent()
        assertTrue(server.model.state.value.isStale)
        server.model.openEarnedChest()
        runCurrent()
        assertFalse(server.model.state.value.chestOnScreen)
        assertEquals(2, server.mapCalls)
        assertTrue(server.asked.isEmpty())
        assertEquals(0, server.pathChests)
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

    private val bek = QuestPersonDto(personRef = "b".repeat(32), name = "Bek", streak = 3)

    /** The own week with friends beside it, or the shared one. */
    private fun alone(friends: QuestFriendsDto = QuestFriendsDto(canOffer = true)) = quests(null).copy(friends = friends)
    private fun shared(xp: Int = 190, nudge: Boolean = true, chest: String = "locked") = quests(null).copy(
        week = QuestWeekDto(start = "2026-12-21", goal = 600, me = 215, chest = chest, friend = bek.copy(xp = xp, canNudge = nudge), endsAt = "2026-12-27T19:00:00+00:00"),
    )

    @Test
    fun `a friend is chosen from the server's list and the question waits for an answer`() = runTest(dispatcher) {
        val server = Server(map(alone()))
        runCurrent()
        server.command = { Response.success(QuestFriendResponse(ok = true, people = listOf(bek))) }
        server.model.choosePartner()
        assertEquals(QuestSheet.Partners(null), server.model.state.value.questSheet) // open before the answer
        server.model.choosePartner() // one command at a time
        runCurrent()
        val person = (server.model.state.value.questSheet as QuestSheet.Partners).people!!.single()
        assertEquals("Bek", person.name)

        val waits = alone(QuestFriendsDto(waiting = bek))
        server.command = { Response.success(QuestFriendResponse(ok = true, quests = waits)) }
        server.model.offer(person)
        runCurrent()
        val state = server.model.state.value
        assertEquals(listOf(QuestFriendRequest("partners"), QuestFriendRequest("offer", personRef = bek.personRef)), server.commands)
        assertNull(state.questSheet)
        assertEquals(R.string.hsk_course_quests_friend_offered, state.questNotice)
        assertEquals("Bek", state.map!!.quests!!.friends!!.waiting!!.name)
        assertEquals(1, server.mapCalls) // the answer carried the new state

        server.command = { Response.success(QuestFriendResponse(ok = true, quests = alone())) }
        server.model.cancelOffer()
        runCurrent()
        assertEquals(QuestFriendRequest("cancel"), server.commands.last())
        assertTrue(server.model.state.value.map!!.quests!!.friends!!.canOffer)
    }

    @Test
    fun `an accepted question begins the shared week and a refused one says nothing`() = runTest(dispatcher) {
        val asks = alone(QuestFriendsDto(invites = listOf(bek.copy(goal = 600))))
        val server = Server(map(asks))
        runCurrent()
        val invite = server.model.state.value.map!!.quests!!.friends!!.invites.single()
        assertEquals(600, invite.goal)
        server.command = { Response.success(QuestFriendResponse(ok = true, started = bek, quests = shared())) }
        server.model.answer(invite, accept = true)
        runCurrent()
        assertEquals(QuestFriendRequest("accept", personRef = bek.personRef), server.commands.single())
        assertEquals("Bek", server.model.state.value.questBegan!!.name)
        val week = server.model.state.value.map!!.quests!!.week
        assertEquals(190, week.mate!!.xp)
        assertEquals("2026-12-27T19:00:00Z", Instant.ofEpochMilli(week.endsAtMillis(ZoneId.of("Asia/Tokyo"))!!).toString())
        server.model.questBeganSeen()

        server.command = { Response.success(QuestFriendResponse(ok = true, quests = alone())) }
        server.model.answer(invite, accept = false)
        runCurrent()
        assertEquals("decline", server.commands.last().action)
        assertNull(server.model.state.value.questBegan)
        assertNull(server.model.state.value.questNotice)
    }

    @Test
    fun `a reminder sends its line and what changed meanwhile asks for the map`() = runTest(dispatcher) {
        val server = Server(map(shared()), map(alone()))
        runCurrent()
        server.command = { Response.success(QuestFriendResponse(ok = true, quests = shared(nudge = false))) }
        server.model.askReminder()
        assertEquals(QuestSheet.Reminder, server.model.state.value.questSheet)
        server.model.remind(QuestLine.TOGETHER)
        runCurrent()
        assertEquals(QuestFriendRequest("nudge", line = "together"), server.commands.single())
        assertNull(server.model.state.value.questSheet)
        assertEquals(R.string.hsk_course_quests_nudge_sent, server.model.state.value.questNotice)
        assertFalse(server.model.state.value.map!!.quests!!.week.mate!!.canNudge)
        server.model.questNoticeShown()

        server.command = { refused(409, "friend_nudge_unavailable") }
        server.model.askReminder()
        server.model.remind(QuestLine.GO)
        runCurrent()
        val state = server.model.state.value
        assertEquals(R.string.hsk_course_quests_friend_not_now, state.questNotice)
        assertNull(state.questError)
        assertNull(state.questSheet)
        assertEquals(2, server.mapCalls)
        assertNull(state.map!!.quests!!.week.mate)
    }

    @Test
    fun `a failed command keeps the page and an old map asks nobody`() = runTest(dispatcher) {
        val server = Server(map(alone()), null, map(alone()))
        runCurrent()
        server.command = { refused(503, "quests_unavailable") }
        server.model.choosePartner()
        runCurrent()
        assertNull(server.model.state.value.questSheet)
        assertTrue(server.model.state.value.questError is ApiError)
        assertTrue(server.model.state.value.map!!.quests!!.friends!!.canOffer)
        assertEquals(1, server.mapCalls)
        server.model.consumeQuestError()

        server.model.load() // the connection is lost
        runCurrent()
        assertTrue(server.model.state.value.isStale)
        server.model.choosePartner()
        assertNull(server.model.state.value.questSheet)
        runCurrent()
        assertEquals(1, server.commands.size)
        assertEquals(3, server.mapCalls)
    }

    @Test
    fun `the chest of a shared week opens between the two`() = runTest(dispatcher) {
        val server = Server(map(shared(chest = "ready")), map(shared(chest = "opened")))
        runCurrent()
        server.answer = { Response.success(QuestChestResponse(ok = true, rewards = listOf(QuestRewardDto("xp", 20)), quests = shared(chest = "opened"))) }
        server.model.openWeekChest()
        assertEquals("Bek", server.model.state.value.questOpening!!.friend!!.name)
        runCurrent()
        assertEquals("Bek", server.model.state.value.questOpening!!.friend!!.name)
        assertEquals(listOf(QuestReward.Xp(20)), server.model.state.value.questOpening!!.rewards)
    }

    @Test
    fun `a full goal says who still has to study`() {
        val person = QuestPerson("b", "Bek", "", 0, false)
        fun week(me: Int, mate: Int, chest: QuestChestState = QuestChestState.LOCKED) =
            QuestWeek("2026-12-21", 600, me, 0, 0, chest, mate = QuestMate(person, mate, canNudge = false))
        assertNull(sharedWeekWaitsFor(week(200, 0)))
        assertEquals("Bek", sharedWeekWaitsFor(week(600, 0)))
        assertEquals("", sharedWeekWaitsFor(week(0, 600)))
        assertNull(sharedWeekWaitsFor(week(300, 300, QuestChestState.READY)))
        assertNull(sharedWeekWaitsFor(QuestWeek("2026-12-21", 390, 400, 0, 20, QuestChestState.LOCKED)))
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
