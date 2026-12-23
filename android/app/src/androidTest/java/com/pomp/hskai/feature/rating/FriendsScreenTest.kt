package com.pomp.hskai.feature.rating

import android.content.ContentValues
import android.content.Context
import android.content.res.Configuration
import android.graphics.Bitmap
import android.provider.MediaStore
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.assertHeightIsAtLeast
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.hasScrollToNodeAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToIndex
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.BuildConfig
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.core.design.components.HSK_SKELETON_TAG
import com.pomp.hskai.data.api.FriendInviteDto
import com.pomp.hskai.data.api.FriendPersonDto
import com.pomp.hskai.data.api.FriendState
import com.pomp.hskai.data.api.FriendsOverviewResponse
import com.pomp.hskai.data.api.RatingEntryDto
import com.pomp.hskai.data.api.RatingResponse
import com.pomp.hskai.data.api.ReferralItemDto
import com.pomp.hskai.data.api.ReferralOverviewResponse
import java.util.Calendar
import java.util.Locale
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** Course friends on the real Compose screens, with made-up people and no network. */
@RunWith(AndroidJUnit4::class)
class FriendsScreenTest {
    @get:Rule val compose = createComposeRule()

    private val target: Context get() = InstrumentationRegistry.getInstrumentation().targetContext
    private val language = mutableStateOf("uz")
    private var host: Context? = null
    private val state = mutableStateOf(FriendsUiState())
    private val opened = mutableListOf<RatingEntryDto>()
    private val sent = mutableListOf<Any>()

    /** Remembers what was asked for; sheets open as in the app. */
    private val actions = object : FriendsActions {
        override fun ensureLoaded() = Unit
        override fun retry() { sent += "retry" }
        override fun refresh() { sent += "refresh" }
        override fun act(action: FriendAction, person: FriendPersonDto) { sent += action to person.name }
        override fun addFound(found: FriendsSheet.Found) { sent += found.code }
        override fun setFriendsOn(on: Boolean) { sent += on }
        override fun setQuestSwitch(questsOn: Boolean?, remindersOn: Boolean?) { sent += "quests $questsOn, reminders $remindersOn" }
        override fun findCode(input: String) { sent += input }
        override fun tellBirthYear(year: Int) { sent += "year $year" }
        override fun askWhoWaits() { sent += "who waits" }
        override fun show(sheet: FriendsSheet) { state.value = state.value.copy(sheet = sheet) }
        override fun closeSheet() { state.value = state.value.copy(sheet = null) }
        override fun noticeShown() { state.value = state.value.copy(notice = null) }
    }

    private fun person(id: Char, name: String, state: String, invite: String? = null) =
        FriendPersonDto(id.toString().repeat(32), name, state = state, invite = invite)

    private val akmal = person('a', "Akmal", FriendState.ASKS_YOU)
    private val aziza = person('b', "Aziza", FriendState.FRIEND)
        .copy(weeklyXp = 860, streak = 12, studiedToday = true)
    private val list = FriendsOverviewResponse(
        ok = true, enabled = true, friendsOn = true,
        invite = FriendInviteDto("7f3a9c21", "https://hskai.app/i/7f3a9c21", sampleQr()),
        people = listOf(
            akmal, aziza,
            person('c', "Bekzod Rahmonov", FriendState.FRIEND, invite = "active").copy(weeklyXp = 420, streak = 3),
            person('d', "Dilnoza", FriendState.ASKED),
            person('e', "Farhod", FriendState.NONE, invite = "pending"),
            person('f', "Umid", FriendState.BLOCKED),
        ),
    )
    private val referral = ReferralOverviewResponse(
        ok = true, link = "https://hskai.app/today", invited = 4, activated = 2, trialRequired = 5,
        items = listOf(ReferralItemDto(rank = 1, name = "Farhod", status = "pending")),
    )

    @Composable
    private fun Localized(width: Int = 320, content: @Composable () -> Unit) {
        val base = LocalContext.current
        host = base
        val config = Configuration(base.resources.configuration).apply {
            setLocale(Locale.forLanguageTag(language.value))
        }
        CompositionLocalProvider(
            LocalContext provides base.createConfigurationContext(config),
            LocalConfiguration provides config,
        ) {
            PompHskAiTheme {
                Box(Modifier.width(width.dp).fillMaxHeight().testTag("friends-surface")) { content() }
            }
        }
    }

    private fun showFriends() = compose.setContent {
        Localized {
            FriendsScreen(
                state = state.value, actions = actions, invited = referral.items,
                onOpenUser = { opened += it }, onOpenRating = { sent += "rating" },
            )
            FriendsSheets(state = state.value, actions = actions, referral = referral, onShare = { sent += it })
        }
    }

    private fun text(id: Int): String = target.createConfigurationContext(
        Configuration(target.resources.configuration).apply { setLocale(Locale.forLanguageTag(language.value)) },
    ).getString(id)

    /** A sheet is a window of its own and reads the activity's language, not the composition's. */
    private fun switchTo(locale: String) = compose.runOnIdle {
        val resources = requireNotNull(host).resources
        @Suppress("DEPRECATION")
        resources.updateConfiguration(
            Configuration(resources.configuration).apply { setLocale(Locale.forLanguageTag(locale)) },
            resources.displayMetrics,
        )
        language.value = locale
    }

    private fun set(value: FriendsUiState) = compose.runOnIdle { state.value = value }

    private fun shot(tag: String, name: String) {
        compose.waitForIdle()
        val bitmap = compose.onNodeWithTag(tag).captureToImage().asAndroidBitmap()
        // The report collector of the emulator run reads this folder.
        val values = ContentValues().apply {
            put(MediaStore.Images.Media.DISPLAY_NAME, "${BuildConfig.FLAVOR}-friends-${language.value}-$name.png")
            put(MediaStore.Images.Media.MIME_TYPE, "image/png")
            put(MediaStore.Images.Media.RELATIVE_PATH, "Pictures/hsk-inbox-qa/${BuildConfig.FLAVOR}")
        }
        val uri = requireNotNull(target.contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values))
        requireNotNull(target.contentResolver.openOutputStream(uri)).use {
            check(bitmap.compress(Bitmap.CompressFormat.PNG, 100, it))
        }
    }

    @Test fun everyScreenFitsANarrowPhoneInThreeLanguages() {
        showFriends()
        compose.waitForIdle()
        for (locale in listOf("ru", "tg", "uz")) {
            switchTo(locale)
            set(FriendsUiState(data = list))
            compose.onNodeWithText(text(R.string.hsk_course_friends_requests)).assertIsDisplayed()
            val screen = compose.onNodeWithTag("friends-surface").getUnclippedBoundsInRoot()
            val accept = compose.onNodeWithText(text(R.string.hsk_course_friends_accept_short))
                .assertIsDisplayed().getUnclippedBoundsInRoot()
            val decline = compose.onNodeWithContentDescription(text(R.string.hsk_course_friends_decline))
                .assertIsDisplayed().getUnclippedBoundsInRoot()
            assertTrue("$locale: the two answers must not overlap", accept.right <= decline.left)
            assertTrue("$locale: decline must stay on screen", decline.right <= screen.right)
            shot("friends-surface", "list")
            set(FriendsUiState(data = list.copy(people = emptyList())))
            compose.onNodeWithText(text(R.string.hsk_course_friends_open_rating)).assertIsDisplayed()
            shot("friends-surface", "empty")
            set(FriendsUiState(data = list, sheet = FriendsSheet.Invite))
            compose.onNodeWithText("7F3A9C21").assertIsDisplayed()
            compose.onNodeWithText("2/5").assertIsDisplayed()
            shot("friends-sheet", "invite")
            set(FriendsUiState(data = list.copy(questsOn = true, remindersOn = true), sheet = FriendsSheet.Settings))
            compose.onNodeWithText(text(R.string.hsk_course_friends_unblock)).assertIsDisplayed()
            shot("friends-sheet", "settings")
        }
    }

    @Test fun requestsAreAnsweredAndPeopleOpenFromTheList() {
        showFriends()
        set(FriendsUiState(data = list))
        compose.onNodeWithText(text(R.string.hsk_course_friends_accept_short)).assertHeightIsAtLeast(48.dp).performClick()
        compose.onNodeWithContentDescription(text(R.string.hsk_course_friends_decline)).performClick()
        compose.onNodeWithText("Aziza").performClick()
        compose.runOnIdle {
            assertEquals(listOf(FriendAction.ADD to "Akmal", FriendAction.REMOVE to "Akmal"), sent)
            assertEquals(listOf(aziza.asRatingEntry()), opened)
        }
        // While one answer is on its way no second one can be sent.
        set(FriendsUiState(data = list, sending = true))
        compose.onNodeWithContentDescription(text(R.string.hsk_course_friends_decline)).assertIsNotEnabled()
    }

    @Test fun theListTakesThePlaceOfItsSkeleton() {
        showFriends()
        val waiting = compose.onNodeWithTag(HSK_SKELETON_TAG).assertIsDisplayed().getUnclippedBoundsInRoot()
        val friendsOnly = list.copy(people = listOf(aziza))
        set(FriendsUiState(data = friendsOnly))
        compose.onNodeWithTag(HSK_SKELETON_TAG).assertDoesNotExist()
        val row = compose.onNodeWithText("Aziza", useUnmergedTree = true).getUnclippedBoundsInRoot()
        // Section title, then the first 60 dp row: the name must land inside it.
        assertTrue(row.top >= waiting.top && row.bottom <= waiting.top + 24.dp + 24.dp + 60.dp)
    }

    @Test fun aFailedReadAndASwitchedOffListKeepTodaysInvitedPeople() {
        showFriends()
        set(FriendsUiState(failed = true))
        compose.onNodeWithText(text(R.string.hsk_course_friends_load_error)).assertIsDisplayed()
        compose.onNodeWithText("Farhod").assertIsDisplayed()
        compose.onNodeWithText(text(R.string.hsk_course_lesson_flow_retry)).performClick()
        set(FriendsUiState(data = list.copy(friendsOn = false, people = emptyList())))
        compose.onNodeWithText(text(R.string.hsk_course_friends_off_title)).assertIsDisplayed()
        compose.onNodeWithText(text(R.string.hsk_course_friends_enter_code)).assertDoesNotExist()
        compose.onNodeWithText("Farhod").assertIsDisplayed()
        compose.onNodeWithText(text(R.string.hsk_course_friends_turn_on)).performClick()
        compose.runOnIdle { assertEquals(listOf("retry", true), sent) }
        // Under the age rule the rating is not offered.
        set(FriendsUiState(data = list.copy(ratingAdd = false, people = emptyList())))
        compose.onNodeWithText(text(R.string.hsk_course_friends_link_only)).assertIsDisplayed()
        compose.onNodeWithText(text(R.string.hsk_course_friends_open_rating)).assertDoesNotExist()
    }

    @Test fun theInvitationSharesTheFriendLinkAndACodeCanBeTyped() {
        showFriends()
        set(FriendsUiState(data = list))
        compose.onNodeWithText(text(R.string.hsk_course_friends_invite)).performClick()
        compose.onNodeWithText("hskai.app/i/7f3a9c21").assertIsDisplayed()
        compose.onNodeWithText(text(R.string.hsk_course_friends_share)).performClick()
        compose.runOnIdle { assertTrue((sent.single() as String).endsWith("\nhttps://hskai.app/i/7f3a9c21")) }
        set(FriendsUiState(data = list, sheet = FriendsSheet.EnterCode, codeError = R.string.hsk_course_friends_code_unknown))
        compose.onNodeWithText(text(R.string.hsk_course_friends_code_unknown)).assertIsDisplayed()
        compose.onNodeWithText(text(R.string.hsk_course_friends_code)).performTextInput("7F3A9C21")
        compose.onNodeWithText(text(R.string.hsk_course_friends_find)).performClick()
        compose.runOnIdle { assertEquals("7F3A9C21", sent.last()) }
        shot("friends-sheet", "code")
    }

    @Test fun theSwitchesOfFriendQuestsWaitForTheFirstOne() {
        fun settings(on: Boolean, quests: Boolean?) =
            FriendsUiState(data = list.copy(friendsOn = on, questsOn = quests, remindersOn = quests), sheet = FriendsSheet.Settings)
        state.value = settings(on = true, quests = null)
        showFriends()
        compose.onNodeWithText(text(R.string.hsk_course_friends_remind_switch)).assertDoesNotExist()
        set(settings(on = true, quests = true))
        compose.onNodeWithText(text(R.string.hsk_course_quests_friend_title)).performClick()
        compose.onNodeWithText(text(R.string.hsk_course_friends_remind_switch)).performClick()
        val saved = listOf<Any>("quests false, reminders null", "quests null, reminders false")
        assertEquals(saved, sent.filter { "$it".startsWith("quests") })
        set(settings(on = false, quests = true))
        compose.onNodeWithText(text(R.string.hsk_course_quests_friend_title)).assertIsOff().assertIsNotEnabled()
        assertEquals(saved, sent.filter { "$it".startsWith("quests") })
    }

    @Test fun anUnknownAgeIsAskedWithOneWheel() {
        showFriends()
        set(FriendsUiState(data = list.copy(people = emptyList(), ageNeeded = true, waiting = 2)))
        compose.onNodeWithText(text(R.string.hsk_course_friends_empty)).assertDoesNotExist()
        compose.runOnIdle { assertEquals(listOf<Any>("who waits"), sent); sent.clear() }
        shot("friends-surface", "waiting")
        compose.onNodeWithText(text(R.string.hsk_course_friends_waiting_show)).performClick()
        compose.onNodeWithText(text(R.string.hsk_course_friends_age_title)).assertIsDisplayed()
        // The year it opens with is nobody's answer.
        val next = compose.onNodeWithText(text(R.string.hsk_common_action_continue))
        next.assertIsNotEnabled()
        // Straight to the year before, so the tap itself brings 1995 to the middle. Looking for
        // it one year at a time reads the tree some eighty times while the window may still
        // draw, which Compose refuses from two threads.
        val oldest = Calendar.getInstance().get(Calendar.YEAR) - 110
        compose.onNodeWithTag("birth-year").performScrollToIndex(1994 - oldest)
        compose.onNodeWithText("1995").performClick()
        compose.waitForIdle()
        shot("friends-sheet", "year")
        next.assertIsEnabled().performClick()
        compose.runOnIdle { assertEquals(listOf<Any>("year 1995"), sent) }
    }

    @Test fun aBlockedPersonHasNoChallengeButton() {
        val blocked = aziza.copy(state = FriendState.BLOCKED)
        compose.setContent {
            Localized {
                RatingUserScreen(
                    user = RatingEntryDto(rank = 2, name = "Aziza", xp = 860, challengeRef = aziza.personRef),
                    league = "vermilion", currentWeeklyXp = 180, isChallengeBusy = false,
                    challengeDelivery = null, challengeError = null, onChallenge = {}, onMessage = {}, onBack = {},
                    friends = state.value, friendsActions = actions,
                )
            }
        }
        set(FriendsUiState(data = list))
        compose.onNode(hasScrollToNodeAction()).performScrollToNode(hasText(text(R.string.challenge_invite_send)))
        compose.onNodeWithText(text(R.string.challenge_invite_send)).assertIsDisplayed()
        set(FriendsUiState(data = list.copy(people = listOf(blocked))))
        compose.onNodeWithText(text(R.string.challenge_invite_send)).assertDoesNotExist()
        compose.onNode(hasScrollToNodeAction()).performScrollToNode(hasText(text(R.string.hsk_course_friends_unblock)))
        compose.onNodeWithText(text(R.string.hsk_course_friends_unblock)).assertIsDisplayed()
    }

    @Test fun aRatingProfileAddsAFriendAndRemovalIsAskedFirst() {
        val rival = RatingEntryDto(rank = 2, name = "Aziza", xp = 860, courseLevel = "hsk2", challengeRef = aziza.personRef)
        val shown = mutableStateOf(rival)
        compose.setContent {
            Localized {
                RatingUserScreen(
                    user = shown.value, league = "vermilion", currentWeeklyXp = 180, isChallengeBusy = false,
                    challengeDelivery = null, challengeError = null, onChallenge = {}, onMessage = {}, onBack = {},
                    friends = state.value, friendsActions = actions,
                )
                FriendsSheets(state = state.value, actions = actions, referral = null, onShare = {})
            }
        }
        set(FriendsUiState(data = list.copy(people = emptyList())))
        compose.onNodeWithContentDescription(text(R.string.hsk_course_friends_more)).assertDoesNotExist()
        compose.onNodeWithText(text(R.string.hsk_course_friends_add)).assertHeightIsAtLeast(48.dp).performClick()
        compose.runOnIdle { assertEquals(listOf(FriendAction.ADD to "Aziza"), sent) }

        // Under the age rule the profile leads to the code instead.
        set(FriendsUiState(data = list.copy(ratingAdd = false, people = emptyList())))
        compose.onNodeWithText(text(R.string.hsk_course_friends_add)).assertDoesNotExist()
        compose.onNodeWithText(text(R.string.hsk_course_friends_link_only)).assertIsDisplayed()

        set(FriendsUiState(data = list))
        compose.onNodeWithText(text(R.string.hsk_course_friends_is_friend)).assertIsDisplayed()
        compose.onNodeWithText(text(R.string.hsk_course_friends_studied_today)).assertIsDisplayed()
        shot("friends-surface", "person")
        compose.onNodeWithContentDescription(text(R.string.hsk_course_friends_more)).performClick()
        compose.onNodeWithText(text(R.string.hsk_course_friends_remove)).performClick()
        compose.onNodeWithText(text(R.string.hsk_course_friends_remove_ask)).assertIsDisplayed()
        compose.runOnIdle { assertEquals(1, sent.size) }
        compose.onNodeWithText(text(R.string.hsk_course_friends_remove_yes)).performClick()
        compose.runOnIdle { assertEquals(FriendAction.REMOVE to "Aziza", sent.last()) }

        // The rating shows a protected friend under another name; the profile keeps the known one.
        set(FriendsUiState(data = list))
        compose.runOnIdle { shown.value = rival.copy(name = "Malika") }
        compose.onNodeWithText("Malika").assertDoesNotExist()

        // A friend outside this rating has nothing to compare with.
        set(FriendsUiState(data = list))
        compose.runOnIdle { shown.value = aziza.asRatingEntry() }
        compose.onNodeWithText(text(R.string.hsk_course_friends_is_friend)).assertIsDisplayed()
        compose.onNodeWithText(text(R.string.hsk_course_rating_weekly_heading)).assertDoesNotExist()
        compose.onNodeWithText("#0").assertDoesNotExist()
    }

    @Test fun theLeagueShowsTheWayToFriendsOnlyWhileTheyAreOpen() {
        val open = mutableStateOf(false)
        compose.setContent {
            Localized {
                RatingScreen(
                    state = RatingUiState(isLoading = false, rating = RatingResponse(ok = true, league = "vermilion")),
                    onSelectTab = {}, onOpenUser = {}, onInviteFriends = {}, onChallenge = {}, onRetry = {},
                    onOpenFriends = { sent += "friends"; Unit }.takeIf { open.value },
                    friendRequests = 12,
                )
            }
        }
        compose.onNodeWithContentDescription(text(R.string.hsk_course_friends)).assertDoesNotExist()
        compose.onNodeWithText("9+").assertDoesNotExist()
        compose.runOnIdle { open.value = true }
        compose.onNodeWithText("9+", useUnmergedTree = true).assertIsDisplayed()
        shot("friends-surface", "league")
        compose.onNodeWithContentDescription(text(R.string.hsk_course_friends)).assertHeightIsAtLeast(48.dp).performClick()
        compose.runOnIdle { assertEquals(listOf("friends"), sent) }
    }

    /** Only the shape of a code: three corners and a pattern. It names nobody. */
    private fun sampleQr(): List<String> = List(25) { y ->
        String(CharArray(25) { x ->
            fun corner(cx: Int, cy: Int): Boolean? {
                val dx = kotlin.math.abs(x - cx); val dy = kotlin.math.abs(y - cy)
                val ring = maxOf(dx, dy)
                return if (ring > 4) null else ring != 2 && ring != 4
            }
            val dark = corner(3, 3) ?: corner(21, 3) ?: corner(3, 21) ?: ((x * 7 + y * 5 + x * y) % 3 == 0)
            if (dark) '1' else '0'
        })
    }
}
