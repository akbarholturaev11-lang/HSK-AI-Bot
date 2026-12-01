package com.pomp.hskai.feature.rating

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.dp
import androidx.activity.OnBackPressedDispatcherOwner
import androidx.activity.compose.LocalOnBackPressedDispatcherOwner
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.data.api.RatingEntryDto
import com.pomp.hskai.data.api.RatingResponse
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/**
 * NXT-001 3.4: Rating → a learner's profile → back is one step and lands on
 * the same row. The profile takes the tabs' place in MainActivity, which keeps
 * the tabs' saved state in a SaveableStateHolder; this composes the same
 * shape and checks the league list scroll survives it.
 */
@RunWith(AndroidJUnit4::class)
class RatingBackStateTest {
    @get:Rule val compose = createComposeRule()
    private var backOwner: OnBackPressedDispatcherOwner? = null

    private val rows = (1..30).map { rank ->
        RatingEntryDto(rank = rank, name = "Learner $rank", xp = 1_000 - rank * 10, courseLevel = "hsk2",
            challengeRef = "opaque-$rank")
    }
    private val state = RatingUiState(
        isLoading = false,
        rating = RatingResponse(ok = true, league = "vermilion", weeklyXp = 180, leaderboard = rows),
    )

    @Test fun backFromALearnersProfileIsOneStepAndKeepsTheListScroll() {
        val open = mutableStateOf<RatingEntryDto?>(null)
        compose.setContent {
            backOwner = LocalOnBackPressedDispatcherOwner.current
            PompHskAiTheme {
                val tabs = rememberSaveableStateHolder()
                Box(Modifier.fillMaxWidth().height(600.dp)) {
                    val user = open.value
                    if (user != null) {
                        RatingUserScreen(user = user, league = "vermilion", currentWeeklyXp = 180,
                            isChallengeBusy = false, challengeDelivery = null, challengeError = null,
                            onChallenge = {}, onMessage = {}, onBack = { open.value = null })
                    } else tabs.SaveableStateProvider("main-tabs") {
                        RatingScreen(state = state, onSelectTab = {}, onOpenChallenges = {},
                            onOpenUser = { open.value = it }, onInviteFriends = {}, onChallenge = {}, onRetry = {})
                    }
                }
            }
        }
        val row = compose.onNodeWithText("Learner 24")
        row.performScrollTo()
        val before = row.getUnclippedBoundsInRoot().top
        row.performClick()
        compose.runOnIdle { assertEquals("Learner 24", open.value?.name) }

        compose.runOnIdle { checkNotNull(backOwner).onBackPressedDispatcher.onBackPressed() }
        compose.runOnIdle { assertEquals(null, open.value) }
        val after = compose.onNodeWithText("Learner 24").assertIsDisplayed().getUnclippedBoundsInRoot().top
        assertEquals("the league list came back where it was", before.value, after.value, 1f)
    }
}
