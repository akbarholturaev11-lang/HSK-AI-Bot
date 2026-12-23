package com.pomp.hskai.feature.profile

import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.*
import com.pomp.hskai.data.repository.FeatureRepository
import com.pomp.hskai.feature.rating.RatingViewModel
import java.lang.reflect.Proxy
import kotlin.coroutines.Continuation
import kotlin.coroutines.intrinsics.startCoroutineUninterceptedOrReturn
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.*
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import retrofit2.Response

@OptIn(ExperimentalCoroutinesApi::class)
class InboxViewModelTest {
    private val dispatcher = StandardTestDispatcher()
    @Before fun setup() = Dispatchers.setMain(dispatcher)
    @After fun cleanup() = Dispatchers.resetMain()

    private class Fixture {
        var calls = 0
        var challengeCalls = 0
        var reply = CompletableDeferred<Response<AndroidInboxResponse>>()
        var challengeReply = CompletableDeferred<Response<ChallengeListResponse>>()
        @Suppress("UNCHECKED_CAST")
        val api = Proxy.newProxyInstance(AndroidFeatureApi::class.java.classLoader,
            arrayOf(AndroidFeatureApi::class.java)) { _, method, args ->
            when (method.name) {
                "notifications" -> {
                    calls++
                    assertEquals("Bearer test-token", args!![0])
                    (suspend { reply.await() }).startCoroutineUninterceptedOrReturn(args.last() as Continuation<Response<AndroidInboxResponse>>)
                }
                "challenges" -> {
                    challengeCalls++
                    (suspend { challengeReply.await() }).startCoroutineUninterceptedOrReturn(args!!.last() as Continuation<Response<ChallengeListResponse>>)
                }
                else -> error("Inbox must not load ${method.name}")
            }
        } as AndroidFeatureApi
        val repository = FeatureRepository(api, { ApiResult.Success("test-token") })
    }

    @Test fun lazyReadDeduplicatesRefreshAndRetainsRowsOnFailure() = runTest(dispatcher) {
        val f = Fixture()
        val vm = InboxViewModel(f.repository)
        runCurrent()
        assertEquals(0, f.calls)
        vm.load(); vm.load(); runCurrent()
        assertEquals(1, f.calls)
        assertTrue(vm.state.value.loading)
        val feed = AndroidInboxResponse(true, notifications = listOf(InboxNoticeDto(7, title = "Lesson")))
        f.reply.complete(Response.success(feed)); runCurrent()
        assertEquals(feed, vm.state.value.feed)
        f.reply = CompletableDeferred()
        vm.load(); runCurrent()
        f.reply.complete(Response.error(503, "{}".toResponseBody())); runCurrent()
        assertEquals(feed, vm.state.value.feed)
        assertNotNull(vm.state.value.error)
        assertFalse(vm.state.value.loading)
        f.reply = CompletableDeferred()
        vm.load(); runCurrent()
        f.reply.complete(Response.success(AndroidInboxResponse(true))); runCurrent()
        assertTrue(vm.state.value.feed!!.notifications.isEmpty())
        assertNull(vm.state.value.error)
    }

    @Test fun friendNoticesOpenFriendsAndOthersKeepTheirAction() {
        val feed = AndroidInboxResponse(true, notifications = listOf(
            InboxNoticeDto(1, key = "friend_request", action = "rating"),
            InboxNoticeDto(2, key = "friend_accepted", action = "rating"),
            InboxNoticeDto(3, key = "rating_overtaken", action = "rating"),
        ))
        assertEquals(listOf("friends", "friends", "rating"),
            inboxRows(feed, externalCheckout = false).sortedBy { it.id }.map { it.action })
    }

    @Test fun friendQuestNoticesOpenQuests() {
        val keys = listOf("friend_quest_offer", "friend_quest_started", "friend_nudge_go", "friend_nudge_waiting")
        val feed = AndroidInboxResponse(true, notifications = keys.mapIndexed { index, key -> InboxNoticeDto(index + 1, key = key, action = "course") })
        assertEquals(List(4) { "quests" }, inboxRows(feed, externalCheckout = false).map { it.action })
    }

    @Test fun challengesLoadWithoutWakingLeaderboardOrReferral() = runTest(dispatcher) {
        val f = Fixture()
        val vm = RatingViewModel(f.repository)
        vm.loadChallenges(); vm.loadChallenges(); runCurrent()
        assertEquals(1, f.challengeCalls)
        assertEquals(0, f.calls)
        f.challengeReply.complete(Response.error(503, "{}".toResponseBody())); runCurrent()
        assertNotNull(vm.state.value.challengesError)
        assertFalse(vm.state.value.challengesLoading)
        f.challengeReply = CompletableDeferred()
        vm.loadChallenges(); runCurrent()
        f.challengeReply.complete(Response.success(ChallengeListResponse(ok = true))); runCurrent()
        assertNull(vm.state.value.challengesError)
    }

    @Test fun feedMergesSourcesSortsAndOnlyRetriesLatestRejection() {
        val old = InboxPaymentDto(1, "rejected", reviewedAt = "2026-12-01T10:00:00Z")
        val latest = InboxPaymentDto(2, "rejected", reviewedAt = "2026-12-02T10:00:00Z")
        val feed = AndroidInboxResponse(true,
            notifications = listOf(InboxNoticeDto(1, action = "rating", createdAt = "2026-12-02T09:00:00Z")),
            notices = listOf(InboxNoticeDto(1, key = "discount_offer", action = "subscription")),
            paymentReviews = listOf(old, latest), paymentAction = latest)
        val rows = inboxRows(feed, true)
        assertEquals(listOf("payment-2", "course-1", "payment-1", "account-1"), rows.map { it.id })
        assertEquals("subscription", rows.first().action)
        assertEquals("", rows.first { it.id == "payment-1" }.action)
        val play = inboxRows(feed, false)
        assertFalse(play.any { it.id == "account-1" || it.action == "subscription" })
        assertEquals(2, play.count { it.payment != null })
    }
    @Test fun rejectedHsk30NoticeKeepsItsProductAndPlayHasNoCheckoutAction() {
        val rejected = InboxPaymentDto(8, "rejected", planType = "hsk30_unlock")
        val feed = AndroidInboxResponse(true, paymentReviews = listOf(rejected), paymentAction = rejected)
        assertEquals("hsk30_subscription", inboxRows(feed, true).single().action)
        assertEquals("", inboxRows(feed, false).single().action)
    }

}
