package com.pomp.hskai.feature.rating

import com.pomp.hskai.R
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.AndroidFeatureApi
import com.pomp.hskai.data.api.FriendActionRequest
import com.pomp.hskai.data.api.FriendCodeRequest
import com.pomp.hskai.data.api.FriendInviteDto
import com.pomp.hskai.data.api.FriendPersonDto
import com.pomp.hskai.data.api.FriendPersonResponse
import com.pomp.hskai.data.api.FriendState
import com.pomp.hskai.data.api.FriendsOverviewRequest
import com.pomp.hskai.data.api.FriendsOverviewResponse
import com.pomp.hskai.data.api.FriendsSettingsRequest
import com.pomp.hskai.data.api.FriendsSettingsResponse
import com.pomp.hskai.data.api.RatingEntryDto
import com.pomp.hskai.data.api.RatingResponse
import com.pomp.hskai.data.repository.FeatureRepository
import java.lang.reflect.Proxy
import kotlin.coroutines.Continuation
import kotlin.coroutines.intrinsics.startCoroutineUninterceptedOrReturn
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response

@OptIn(ExperimentalCoroutinesApi::class)
class FriendsViewModelTest {
    private val dispatcher = StandardTestDispatcher()

    @Before fun setup() = Dispatchers.setMain(dispatcher)
    @After fun cleanup() = Dispatchers.resetMain()

    private val anna = FriendPersonDto("a".repeat(32), "Anna", state = FriendState.FRIEND, weeklyXp = 40)
    private val bek = FriendPersonDto("b".repeat(32), "Bek", state = FriendState.ASKS_YOU)
    private val chen = FriendPersonDto("c".repeat(32), "Chen", state = FriendState.NONE, invite = "active")
    private val list = FriendsOverviewResponse(
        ok = true, enabled = true, friendsOn = true,
        invite = FriendInviteDto("7f3a9c21", "https://hskai.app/i/7f3a9c21", listOf("101")),
        people = listOf(bek, anna, chen),
    )

    /** Each call waits until the test answers it, in the order it was made. */
    private class Fixture {
        val calls = mutableListOf<Pair<String, Any>>()
        val replies = mutableListOf<CompletableDeferred<Response<*>>>()
        var time = 0L

        @Suppress("UNCHECKED_CAST")
        private val api = Proxy.newProxyInstance(
            AndroidFeatureApi::class.java.classLoader, arrayOf(AndroidFeatureApi::class.java),
        ) { _, method, args ->
            check(method.name.startsWith("friend")) { "Friends must not call ${method.name}" }
            assertEquals("Bearer test-token", args!![0])
            val reply = CompletableDeferred<Response<*>>()
            calls += method.name to args[1]
            replies += reply
            (suspend { reply.await() }).startCoroutineUninterceptedOrReturn(args.last() as Continuation<Response<*>>)
        } as AndroidFeatureApi

        val vm = FriendsViewModel(FeatureRepository(api, { ApiResult.Success("test-token") }), now = { time })
        val state get() = vm.state.value

        fun ok(body: Any) = replies.last().complete(Response.success(body))
        fun refuse(status: Int, code: String) = replies.last()
            .complete(Response.error<Any>(status, """{"ok":false,"error":"$code"}""".toResponseBody()))
    }

    private fun friendsTest(block: suspend kotlinx.coroutines.test.TestScope.(Fixture) -> Unit) =
        runTest(dispatcher) { block(Fixture()) }

    private fun kotlinx.coroutines.test.TestScope.loaded(f: Fixture, answer: FriendsOverviewResponse = list) {
        f.vm.ensureLoaded(); runCurrent()
        f.ok(answer); runCurrent()
    }

    @Test fun `nothing is asked until a screen needs it and one read serves a minute`() = friendsTest { f ->
        runCurrent()
        assertTrue(f.calls.isEmpty())
        f.vm.ensureLoaded(); f.vm.ensureLoaded(); runCurrent()
        assertEquals(1, f.calls.size)
        f.ok(list); runCurrent()
        assertEquals(1, f.state.requestCount)
        assertEquals(listOf(chen), f.state.invited)
        f.time = 59_999; f.vm.ensureLoaded(); runCurrent()
        assertEquals(1, f.calls.size)
        f.time = 60_000; f.vm.ensureLoaded(); runCurrent()
        assertEquals(2, f.calls.size)
    }

    @Test fun `a failed refresh keeps the list and a failed first read can be retried`() = friendsTest { f ->
        f.vm.ensureLoaded(); runCurrent()
        f.refuse(500, "friends_failed"); runCurrent()
        assertTrue(f.state.failed)
        assertNull(f.state.data)
        f.vm.retry()
        assertFalse(f.state.failed)
        runCurrent(); f.ok(list); runCurrent()
        f.vm.refresh()
        assertTrue(f.state.refreshing)
        runCurrent(); f.refuse(500, "friends_failed"); runCurrent()
        assertFalse(f.state.refreshing)
        assertEquals(list, f.state.data)
    }

    @Test fun `accepting sends the reference once and the friend moves by weekly XP`() = friendsTest { f ->
        loaded(f)
        f.vm.act(FriendAction.ADD, bek); f.vm.act(FriendAction.ADD, bek); runCurrent()
        assertEquals(2, f.calls.size)
        assertEquals("friendAction" to FriendActionRequest("add", personRef = bek.personRef), f.calls.last())
        assertTrue(f.state.sending)
        f.ok(FriendPersonResponse(true, bek.copy(state = FriendState.FRIEND, weeklyXp = 90))); runCurrent()
        assertFalse(f.state.sending)
        assertEquals(listOf("Bek", "Anna"), f.state.people(FriendState.FRIEND).map { it.name })
        assertEquals(0, f.state.requestCount)
        assertEquals(FriendsNotice(R.string.hsk_course_friends_now_friends, "Bek", avatarKey = bek.avatarKey), f.state.notice)
        f.vm.noticeShown()
        assertNull(f.state.notice)
    }

    private val dilya = FriendPersonDto("d".repeat(32), "Dilya")

    @Test fun `an unknown age is asked before a stranger from the rating and only then`() = friendsTest { f ->
        loaded(f, list.copy(ageNeeded = true, waiting = 2))
        assertEquals(3, f.state.requestCount) // Bek, and two who are not named yet
        // Bek asked by a link and Chen came by an invitation: nothing is asked.
        f.vm.act(FriendAction.ADD, bek); runCurrent()
        assertEquals("friendAction", f.calls.last().first)
        f.ok(FriendPersonResponse(true, bek.copy(state = FriendState.FRIEND))); runCurrent()

        f.vm.act(FriendAction.ADD, dilya); runCurrent()
        assertEquals(FriendsSheet.BirthYear(dilya), f.state.sheet)
        assertEquals(2, f.calls.size)

        f.vm.tellBirthYear(1995); f.vm.tellBirthYear(1995); runCurrent()
        assertEquals("friendsSettings" to FriendsSettingsRequest(birthYear = 1995), f.calls.last())
        assertEquals(3, f.calls.size)
        f.ok(FriendsSettingsResponse(true, ratingAdd = true)); runCurrent()
        assertNull(f.state.sheet)
        // The list is read again for the hidden requests, and the tapped person is asked.
        assertEquals(
            setOf("friendsOverview", "friendAction"), f.calls.drop(3).map { it.first }.toSet(),
        )
        assertTrue(FriendActionRequest("add", personRef = dilya.personRef) in f.calls.map { it.second })
    }

    @Test fun `a protected learner is led to the code and a failed answer can be repeated`() = friendsTest { f ->
        loaded(f, list.copy(ageNeeded = true, waiting = 1))
        f.vm.show(FriendsSheet.BirthYear(dilya))
        f.vm.tellBirthYear(2016); runCurrent()
        f.refuse(503, "friends_unavailable"); runCurrent()
        assertEquals(R.string.hsk_course_friends_action_error, f.state.codeError)
        assertEquals(FriendsSheet.BirthYear(dilya), f.state.sheet)
        assertFalse(f.state.sending)

        f.vm.tellBirthYear(2016); runCurrent()
        f.ok(FriendsSettingsResponse(true, ratingAdd = false)); runCurrent()
        assertNull(f.state.sheet)
        assertEquals(FriendsNotice(R.string.hsk_course_friends_link_only), f.state.notice)
        assertFalse(f.state.canAdd(dilya))
        assertEquals(0, f.state.waiting)
        assertEquals("friendsOverview", f.calls.last().first)
        assertFalse(f.calls.any { it.first == "friendAction" })
    }

    @Test fun `the Friends screen asks by itself once and only when somebody waits`() = friendsTest { f ->
        f.vm.askWhoWaits()
        assertNull(f.state.sheet)
        loaded(f, list.copy(ageNeeded = true, waiting = 0))
        f.vm.askWhoWaits()
        assertNull(f.state.sheet)
        f.vm.refresh(); runCurrent()
        f.ok(list.copy(ageNeeded = true, waiting = 1)); runCurrent()
        f.vm.askWhoWaits()
        assertEquals(FriendsSheet.BirthYear(), f.state.sheet)
        f.vm.closeSheet(); f.vm.askWhoWaits()
        assertNull(f.state.sheet)
        assertEquals(2, f.calls.size)
    }

    @Test fun `closing the question asks and stores nothing`() = friendsTest { f ->
        loaded(f, list.copy(ageNeeded = true))
        f.vm.act(FriendAction.ADD, dilya)
        f.vm.closeSheet(); runCurrent()
        assertNull(f.state.sheet)
        assertEquals(1, f.calls.size)
    }

    @Test fun `asking keeps the invitation and says only that the request was sent`() = friendsTest { f ->
        loaded(f)
        f.vm.act(FriendAction.ADD, chen); runCurrent()
        f.ok(FriendPersonResponse(true, chen.copy(state = FriendState.ASKED, invite = null))); runCurrent()
        assertEquals("active", f.state.person(chen.personRef)?.invite)
        assertEquals(FriendsNotice(R.string.hsk_course_friends_asked), f.state.notice)
        f.vm.act(FriendAction.REMOVE, chen); runCurrent()
        f.ok(FriendPersonResponse(true, chen.copy(invite = null))); runCurrent()
        assertEquals(listOf(chen), f.state.invited)
    }

    @Test fun `a removed friend leaves the list and the question closes at once`() = friendsTest { f ->
        loaded(f)
        f.vm.show(FriendsSheet.Confirm(anna, FriendAction.REMOVE))
        f.vm.act(FriendAction.REMOVE, anna)
        assertNull(f.state.sheet)
        runCurrent()
        f.ok(FriendPersonResponse(true, anna.copy(state = FriendState.NONE, weeklyXp = 0))); runCurrent()
        assertNull(f.state.person(anna.personRef))
        assertNull(f.state.notice)
    }

    @Test fun `a refusal is named and an outdated list is read again`() = friendsTest { f ->
        loaded(f)
        f.vm.act(FriendAction.ADD, chen); runCurrent()
        f.refuse(409, "friend_request_limit"); runCurrent()
        assertEquals(R.string.hsk_course_friends_limit_requests, f.state.notice?.textRes)
        assertEquals(2, f.calls.size)
        f.vm.act(FriendAction.ADD, chen); runCurrent()
        f.refuse(404, "friend_not_found"); runCurrent()
        assertEquals(R.string.hsk_course_friends_action_error, f.state.notice?.textRes)
        assertEquals("friendsOverview", f.calls.last().first)
    }

    @Test fun `a list read before a command was answered is not shown`() = friendsTest { f ->
        loaded(f)
        f.vm.refresh(); runCurrent()
        val old = f.replies.last()
        f.vm.act(FriendAction.REMOVE, bek); runCurrent()
        f.ok(FriendPersonResponse(true, bek.copy(state = FriendState.NONE))); runCurrent()
        old.complete(Response.success(list)); runCurrent()
        assertNull(f.state.person(bek.personRef))
        assertEquals("friendsOverview", f.calls.last().first)
        f.ok(list.copy(people = listOf(anna))); runCurrent()
        assertEquals(listOf(anna), f.state.data?.people)
        assertFalse(f.state.refreshing)
    }

    @Test fun `a typed code or a pasted link finds a person and adds by the code`() = friendsTest { f ->
        loaded(f)
        f.vm.show(FriendsSheet.EnterCode)
        f.vm.findCode("Anna")
        assertEquals(R.string.hsk_course_friends_code_unknown, f.state.codeError)
        f.vm.findCode("Anna")
        assertEquals("the same mistake is felt again", 2, f.state.codeMisses)
        assertEquals(1, f.calls.size)
        f.vm.findCode(" https://hskai.app/i/7F3A9C21/ "); runCurrent()
        assertEquals("friendByCode" to FriendCodeRequest("7f3a9c21"), f.calls.last())
        val dana = FriendPersonDto("d".repeat(32), "Dana")
        f.ok(FriendPersonResponse(true, dana)); runCurrent()
        val found = FriendsSheet.Found(dana, "7f3a9c21")
        assertEquals(found, f.state.sheet)
        assertEquals(2, f.state.codeMisses)
        f.vm.addFound(found); runCurrent()
        assertNull(f.state.sheet)
        assertEquals(FriendActionRequest("add", code = "7f3a9c21"), f.calls.last().second)
    }

    @Test fun `the learner's own and an unknown code are explained under the field`() = friendsTest { f ->
        loaded(f)
        f.vm.show(FriendsSheet.EnterCode)
        f.vm.findCode("7f3a9c21"); runCurrent()
        f.ok(FriendPersonResponse(true, FriendPersonDto(state = FriendState.SELF))); runCurrent()
        assertEquals(R.string.hsk_course_friends_code_own, f.state.codeError)
        assertEquals(FriendsSheet.EnterCode, f.state.sheet)
        f.vm.findCode("00000000"); runCurrent()
        f.refuse(404, "friend_not_found"); runCurrent()
        assertEquals(R.string.hsk_course_friends_code_unknown, f.state.codeError)
        assertEquals(2, f.state.codeMisses)
        assertFalse(f.state.finding)
    }

    @Test fun `a scanned code says what went wrong but stays silent while friends are closed`() = friendsTest { f ->
        f.vm.openCode("7f3a9c21"); runCurrent()
        f.refuse(404, "friends_disabled"); runCurrent()
        assertNull(f.state.notice)
        assertNull(f.state.sheet)
        f.vm.openCode("7f3a9c21"); runCurrent()
        f.refuse(404, "friend_not_found"); runCurrent()
        assertEquals(FriendsNotice(R.string.hsk_course_friends_code_unknown), f.state.notice)
    }

    @Test fun `switching off hides the people at once and keeps the invitation`() = friendsTest { f ->
        loaded(f)
        f.vm.show(FriendsSheet.Settings)
        f.vm.setFriendsOn(false); runCurrent()
        assertEquals("friendsSettings" to FriendsSettingsRequest(false), f.calls.last())
        f.ok(FriendsSettingsResponse(true, friendsOn = false)); runCurrent()
        assertFalse(f.state.on)
        assertEquals(0, f.state.requestCount)
        assertEquals(FriendsSheet.Settings, f.state.sheet)
        assertEquals("friendsOverview", f.calls.last().first)
        f.ok(list.copy(friendsOn = false, people = emptyList())); runCurrent()
        assertNotNull(f.state.data?.invite)
        f.vm.setFriendsOn(true); runCurrent()
        f.refuse(500, "friends_failed"); runCurrent()
        assertFalse(f.state.on)
        assertEquals(R.string.hsk_course_friends_action_error, f.state.notice?.textRes)
    }

    @Test fun `the switches of friend quests are saved one by one`() = friendsTest { f ->
        loaded(f, list.copy(questsOn = true, remindersOn = true))
        f.vm.setQuestSwitch(questsOn = false); f.vm.setQuestSwitch(remindersOn = false); runCurrent()
        assertEquals("friendsSettings" to FriendsSettingsRequest(questsOn = false), f.calls.last())
        assertEquals(2, f.calls.size)
        assertEquals(true, f.state.data?.questsOn) // until the server has it
        f.ok(FriendsSettingsResponse(true)); runCurrent()
        assertEquals(false to true, f.state.data?.questsOn to f.state.data?.remindersOn)
        f.vm.setQuestSwitch(remindersOn = false); runCurrent()
        assertEquals(FriendsSettingsRequest(remindersOn = false), f.calls.last().second)
        f.refuse(503, "friends_unavailable"); runCurrent()
        assertEquals(true, f.state.data?.remindersOn)
        assertEquals(R.string.hsk_course_friends_action_error, f.state.notice?.textRes)
    }

    @Test fun `under the age rule only a code or an invitation adds`() = friendsTest { f ->
        val dana = FriendPersonDto("d".repeat(32), "Dana")
        loaded(f)
        assertTrue(f.state.canAdd(dana))
        f.vm.refresh(); runCurrent()
        f.ok(list.copy(ratingAdd = false)); runCurrent()
        assertFalse(f.state.canAdd(dana))
        assertTrue(f.state.canAdd(chen)) // came by an invitation
        // The rule may have begun after the list was read.
        f.vm.act(FriendAction.ADD, dana); runCurrent()
        f.refuse(409, "friend_link_only"); runCurrent()
        assertEquals(R.string.hsk_course_friends_link_only, f.state.notice?.textRes)
    }

    @Test fun `the server can close friends after the map was read`() = friendsTest { f ->
        loaded(f, FriendsOverviewResponse(ok = true, enabled = false))
        assertTrue(f.state.closed)
        assertFalse(f.state.on)
        assertEquals(0, f.state.requestCount)
    }

    /** The server refuses a body with an unknown or an empty field. */
    @Test fun `requests carry only the fields the server accepts`() {
        val json = Json { ignoreUnknownKeys = true; explicitNulls = false }
        assertEquals("{}", json.encodeToString(FriendsOverviewRequest()))
        assertEquals(
            """{"action":"add","code":"7f3a9c21"}""",
            json.encodeToString(FriendActionRequest("add", code = "7f3a9c21")),
        )
        assertEquals("""{"friends_on":false}""", json.encodeToString(FriendsSettingsRequest(false)))
        val person = json.decodeFromString<FriendsOverviewResponse>(
            """{"ok":true,"enabled":true,"friends_on":true,"invite":{"code":"7f3a9c21","link":"x","qr":["10"]},
               "people":[{"person_ref":"r","name":"Anna","avatar_key":"","state":"friend","weekly_xp":40,
               "streak":3,"studied_today":true}]}""",
        ).people.single()
        assertEquals(FriendPersonDto("r", "Anna", state = "friend", weeklyXp = 40, streak = 3, studiedToday = true), person)
    }

    @Test fun `a friend opens with the rating row when the rating has one`() {
        val row = RatingEntryDto(rank = 2, name = "Anna", xp = 40, courseLevel = "hsk2", challengeRef = anna.personRef)
        val entry = anna.asRatingEntry()
        assertEquals(0, entry.rank)
        assertEquals(row, entry.placedIn(RatingResponse(leaderboard = listOf(row))))
        assertSame(entry, entry.placedIn(RatingResponse()))
        assertSame(entry, entry.placedIn(null))
    }

    @Test fun `a protected friend keeps the name of the Friends list`() {
        val state = FriendsUiState(data = list)
        val row = RatingEntryDto(rank = 2, name = "Malika", challengeRef = anna.personRef)
        assertEquals("Anna", state.knownName(row))
        // An ordinary friend's rating name only adds the surname.
        assertNull(state.knownName(row.copy(name = "Anna Petrova")))
        assertNull(state.knownName(row.copy(challengeRef = "d".repeat(32))))
        assertNull(state.knownName(row.copy(isCurrentUser = true)))
    }

    @Test fun `QR rows become runs of dark squares`() {
        assertEquals(listOf(0..1, 3..3, 5..6), qrRuns("1101011"))
        assertTrue(qrRuns("000").isEmpty())
    }

    @Test fun `friends opened from the league go back to it`() = runTest(dispatcher) {
        val vm = RatingViewModel(FeatureRepository(
            Proxy.newProxyInstance(javaClass.classLoader, arrayOf(AndroidFeatureApi::class.java)) { _, _, _ -> null }
                as AndroidFeatureApi,
            { ApiResult.Success("test-token") },
        ))
        vm.openFriendsFromLeague()
        assertEquals(RatingTab.FRIENDS, vm.state.value.tab)
        assertTrue(vm.state.value.friendsFromLeague)
        vm.selectTab(RatingTab.FRIENDS)
        assertFalse(vm.state.value.friendsFromLeague)
    }
}
