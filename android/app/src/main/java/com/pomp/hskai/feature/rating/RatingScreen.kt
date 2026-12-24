package com.pomp.hskai.feature.rating

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Message
import androidx.compose.material.icons.filled.ArrowUpward
import androidx.compose.material.icons.filled.Group
import androidx.compose.material.icons.filled.PersonAdd
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskSceneSurface
import com.pomp.hskai.core.design.components.HskBrandLoader
import com.pomp.hskai.core.design.components.HskContentSkeleton
import com.pomp.hskai.core.design.components.HskGlassIconButton
import com.pomp.hskai.core.design.components.HskGlassSurface
import com.pomp.hskai.core.design.components.HskProCrownBadge
import com.pomp.hskai.core.design.components.HskSectionTitle
import com.pomp.hskai.core.design.components.HskSkeletonBlock
import com.pomp.hskai.core.navigation.LocalMainBottomInset
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.data.api.AndroidHintDto
import com.pomp.hskai.feature.hint.SectionHint
import com.pomp.hskai.core.design.PompTextStyles
import com.pomp.hskai.core.design.components.HskNewLabel
import com.pomp.hskai.data.api.FriendPersonDto
import com.pomp.hskai.data.api.FriendState
import com.pomp.hskai.data.api.RatingEntryDto
import com.pomp.hskai.data.api.ChallengeDto
import com.pomp.hskai.data.api.ReferralItemDto
import com.pomp.hskai.feature.assistant.AssistantScreen
import com.pomp.hskai.feature.assistant.ratingAssistantContext
import com.pomp.hskai.feature.assistant.ratingChallengesAssistantContext
import com.pomp.hskai.feature.assistant.ratingUserAssistantContext

/**
 * Weekly league and invited friends, laid out like the Mini App's Reyting tab.
 *
 * The four ladder steps are the server's four leagues rather than a fixed
 * decoration, so the highlighted step is the learner's real standing.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RatingScreen(
    state: RatingUiState,
    hints: List<AndroidHintDto> = emptyList(),
    onDismissHint: (String) -> Unit = {},
    onSelectTab: (RatingTab) -> Unit,
    onOpenUser: (RatingEntryDto) -> Unit,
    onInviteFriends: (String) -> Unit,
    onChallenge: (String) -> Unit,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
    /** Set while the learner has course friends: the way to them, with the requests that wait. */
    onOpenFriends: (() -> Unit)? = null,
    friendRequests: Int = 0,
) {
    AssistantScreen(ratingAssistantContext(state), bottomBar = true)
    val rating = state.rating
    HskSceneSurface(modifier = modifier.fillMaxSize()) {
        PullToRefreshBox(
            isRefreshing = state.isLoading,
            onRefresh = { if (!state.isLoading && !state.isChallengeBusy) onRetry() },
            modifier = Modifier.fillMaxSize().testTag("rating-refresh"),
        ) {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(
                    start = 20.dp,
                    end = 20.dp,
                    top = 6.dp,
                    // The tab bar floats over the list; the last row clears it here.
                    bottom = 20.dp + LocalMainBottomInset.current,
                ),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                item {
                    Row(
                        modifier = Modifier.fillMaxWidth().heightIn(min = PompSpacing.XXXLarge).testTag("rating-toolbar"),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        HskSectionTitle(
                            stringResource(
                                if (state.tab == RatingTab.FRIENDS) R.string.rating_tab_friends
                                else R.string.hsk_common_navigation_rating
                            )
                        )
                        SectionHint(hints = hints, section = "rating", onDismiss = onDismissHint)
                        Spacer(Modifier.weight(1f))
                        onOpenFriends?.let {
                            HskNewLabel("friends", toStart = true)
                            FriendsButton(requests = friendRequests, onClick = it)
                        }
                    }
                }

                if (state.challengeDelivery != null || state.challengeError != null) {
                    item {
                        ChallengeFeedbackBanner(
                            delivery = state.challengeDelivery,
                            error = state.challengeError,
                        )
                    }
                }

                if (state.tab == RatingTab.LEAGUE && rating != null) {
                    item {
                        RatingPodium(
                            league = rating.league,
                            memberCount = rating.leagueSize,
                            resetSeconds = rating.weeklyResetSeconds,
                        )
                    }
                }

                if (state.isLoading) {
                    item {
                        HskContentSkeleton(
                            rows = 4,
                            compact = true,
                            modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                        )
                    }
                }

                when (state.tab) {
                    RatingTab.LEAGUE -> {
                        state.error?.let { error ->
                            item {
                                ErrorBlock(
                                    text = stringResource(error.messageRes),
                                    onRetry = onRetry,
                                )
                            }
                        }
                        val rows = rating?.leaderboard.orEmpty()
                        if (rows.size >= PROMOTION_ZONE) {
                            item { WeeklyTopFiveTitle() }
                        }
                        if (rows.isNotEmpty()) {
                            item {
                                Column(modifier = Modifier.fillMaxWidth()) {
                                    rows.forEachIndexed { index, row ->
                                        LeagueRow(
                                            row = row,
                                            onOpen = { onOpenUser(row) },
                                        )
                                        if (index != rows.lastIndex) {
                                            HorizontalDivider(color = PompColors.Divider)
                                        }
                                    }
                                }
                            }
                        }
                        if (rows.isEmpty() && !state.isLoading && state.error == null) {
                            item { EmptyBlock(stringResource(R.string.rating_empty)) }
                        }
                    }

                    RatingTab.FRIENDS -> {
                        val referral = state.referral
                        if (referral != null) {
                            item {
                                FriendInviteCard(
                                    link = referral.link,
                                    onInvite = onInviteFriends,
                                )
                            }
                            item {
                                FriendStats(
                                    invited = referral.invited,
                                    activated = referral.activated,
                                    required = referral.trialRequired,
                                )
                            }
                        }
                        val friends = state.referral?.items.orEmpty()
                        state.referralError?.let { error ->
                            item {
                                ErrorBlock(
                                    text = stringResource(error.messageRes),
                                    onRetry = onRetry,
                                )
                            }
                        }
                        if (friends.isNotEmpty()) {
                            item {
                                Column(modifier = Modifier.fillMaxWidth()) {
                                    friends.forEachIndexed { index, friend ->
                                        FriendRow(
                                            friend = friend,
                                            rank = friend.rank.takeIf { it > 0 } ?: index + 1,
                                            onOpen = { onOpenUser(friend.asRatingEntry(index + 1)) },
                                            showDivider = index != friends.lastIndex,
                                        )
                                    }
                                }
                            }
                        }
                        if (friends.isEmpty() && !state.isLoading && state.referralError == null) {
                            item { EmptyBlock(stringResource(R.string.rating_friends_empty)) }
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun RatingChallengesScreen(
    state: RatingUiState,
    onRespond: (Int, Boolean) -> Unit,
    onStartChallenge: (ChallengeDto) -> Unit,
    onBack: () -> Unit,
    modifier: Modifier = Modifier,
    onRetry: () -> Unit = {},
) {
    val challengesTitle = stringResource(R.string.hsk_common_navigation_challenges)
    AssistantScreen(
        ratingChallengesAssistantContext(state, challengesTitle),
        bottomBar = false,
        priority = 10,
    )
    BackHandler(onBack = onBack)
    Surface(modifier = modifier.fillMaxSize(), color = PompColors.Paper) {
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .navigationBarsPadding(),
            contentPadding = PaddingValues(horizontal = 20.dp, vertical = 14.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            item {
                RatingScreenHeader(
                    title = challengesTitle,
                    onBack = onBack,
                )
            }
            if (state.challengesLoading) item {
                HskContentSkeleton(rows = 3, compact = true, modifier = Modifier.fillMaxWidth())
            }
            state.challengesError?.let { error ->
                item { ErrorBlock(stringResource(error.messageRes), onRetry) }
            }
            if (state.pendingChallenges.isNotEmpty()) {
                item { ChallengeGroupLabel(stringResource(R.string.challenge_pending_title)) }
                items(state.pendingChallenges, key = { "pending-${it.id}" }) { duel ->
                    PendingChallengeRow(
                        duel = duel,
                        busy = state.isChallengeBusy,
                        onRespond = onRespond,
                    )
                }
            }
            if (state.activeChallenges.isNotEmpty()) {
                item { ChallengeGroupLabel(stringResource(R.string.challenge_active_title)) }
                items(state.activeChallenges, key = { "active-${it.id}" }) { duel ->
                    ActiveChallengeRow(duel = duel, onStart = onStartChallenge)
                }
            }
            if (!state.challengesLoading && state.challengesError == null &&
                state.pendingChallenges.isEmpty() && state.activeChallenges.isEmpty()) {
                item { EmptyBlock(stringResource(R.string.rating_challenges_empty)) }
            }
        }
    }
}

@Composable
fun RatingUserScreen(
    user: RatingEntryDto,
    league: String,
    currentWeeklyXp: Int,
    isChallengeBusy: Boolean,
    challengeDelivery: ChallengeDelivery?,
    challengeError: ApiError?,
    onChallenge: (String) -> Unit,
    onMessage: (String) -> Unit,
    onBack: () -> Unit,
    modifier: Modifier = Modifier,
    /** Null while the learner has no course friends: the profile stays as it was. */
    friends: FriendsUiState? = null,
    friendsActions: FriendsActions? = null,
) {
    AssistantScreen(ratingUserAssistantContext(user, league, currentWeeklyXp), bottomBar = false, priority = 10)
    BackHandler(onBack = onBack)
    // A younger friend stands in the rating under another name (the age rule);
    // their profile keeps the name this learner knows from the Friends list.
    val name = friends?.knownName(user) ?: user.name.ifBlank {
        user.username.ifBlank { stringResource(R.string.rating_unnamed) }
    }
    val level = ratingLevelLabel(user.courseLevel)
    // A friend may stand outside the learner's rating: then there is nothing to compare.
    val inRating = user.rank > 0
    val friend = friends?.takeIf { it.on && !user.isCurrentUser && user.challengeRef.isNotBlank() }?.let {
        it.person(user.challengeRef) ?: FriendPersonDto(personRef = user.challengeRef, name = name)
    }
    Surface(modifier = modifier.fillMaxSize(), color = PompColors.Paper) {
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .navigationBarsPadding(),
            contentPadding = PaddingValues(horizontal = 20.dp, vertical = 14.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            item {
                RatingScreenHeader(title = name, onBack = onBack) {
                    if (friend != null && friendsActions != null) FriendMoreButton(friend, friendsActions)
                }
            }
            item {
                Column(
                    modifier = Modifier.fillMaxWidth().padding(top = 10.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    ProfileAvatar(name = name, premium = user.isPaid, avatarKey = user.avatarKey)
                    Spacer(Modifier.height(12.dp))
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.Center,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = name,
                            style = MaterialTheme.typography.headlineSmall,
                            color = PompColors.Ink,
                            textAlign = TextAlign.Center,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f, fill = false),
                        )
                        if (user.isPaid) {
                            Spacer(Modifier.width(7.dp))
                            HskProCrownBadge(size = 18.dp)
                        }
                    }
                    if (inRating) {
                        Spacer(Modifier.height(4.dp))
                        Text(
                            text = stringResource(R.string.rating_league_name, leagueGlyph(league)),
                            style = MaterialTheme.typography.bodyMedium,
                            color = PompColors.InkSecondary,
                        )
                        Spacer(Modifier.height(12.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            ProfileBadge(
                                text = level,
                                containerColor = PompColors.CinnabarSoft,
                                contentColor = PompColors.CinnabarDark,
                            )
                            ProfileBadge(
                                text = leagueGlyph(league),
                                containerColor = PompColors.GoldSoft,
                                contentColor = PompColors.Gold,
                            )
                            if (user.isPaid) ProfileProBadge()
                        }
                    }
                    if (friend?.state == FriendState.FRIEND) {
                        FriendFacts(friend, modifier = Modifier.padding(top = 10.dp))
                    }
                }
            }
            if (friend != null && friendsActions != null) {
                item {
                    FriendActionsBlock(friend, friends.sending, friendsActions, canAdd = friends.canAdd(friend))
                }
            } else if (friends != null && friends.data == null && !friends.failed && !user.isCurrentUser) {
                item { HskSkeletonBlock(Modifier.fillMaxWidth().height(48.dp), RoundedCornerShape(14.dp)) }
            }
            if (inRating) item {
                HskGlassSurface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(18.dp),
                    shadowElevation = 8.dp,
                ) {
                    Row(modifier = Modifier.padding(vertical = 16.dp)) {
                        ProfileMetric(
                            value = user.xp.toString(),
                            label = stringResource(R.string.hsk_course_xp),
                            color = PompColors.CinnabarDark,
                        )
                        ProfileMetric(
                            value = "#${user.rank}",
                            label = stringResource(R.string.rating_rank),
                            color = PompColors.Gold,
                        )
                        ProfileMetric(
                            value = level,
                            label = stringResource(R.string.hsk_course_level_up_lvl),
                            color = PompColors.Jade,
                        )
                    }
                }
            }
            if (inRating && !user.isCurrentUser) {
                item {
                    RivalryCard(
                        opponentName = name,
                        currentXp = currentWeeklyXp,
                        opponentXp = user.xp,
                    )
                }
                // Between two people with a block there are no challenges and no chat.
                if (friend?.state != FriendState.BLOCKED &&
                    (user.challengeRef.isNotBlank() || user.username.isNotBlank())
                ) {
                    item {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            if (user.challengeRef.isNotBlank()) {
                                Surface(
                                    onClick = { onChallenge(user.challengeRef) },
                                    enabled = !isChallengeBusy && challengeDelivery == null,
                                    modifier = Modifier.weight(1f).heightIn(min = 52.dp),
                                    shape = RoundedCornerShape(14.dp),
                                    color = PompColors.CardSurface,
                                    contentColor = PompColors.Ink,
                                    border = BorderStroke(1.dp, PompColors.Divider),
                                ) {
                                    Row(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .heightIn(min = 52.dp)
                                            .padding(horizontal = 16.dp),
                                        horizontalArrangement = Arrangement.Center,
                                        verticalAlignment = Alignment.CenterVertically,
                                    ) {
                                        if (isChallengeBusy) {
                                            HskBrandLoader(compact = true)
                                            Spacer(Modifier.width(9.dp))
                                        }
                                        Text(
                                            text = stringResource(
                                                if (isChallengeBusy) {
                                                    R.string.challenge_sending
                                                } else {
                                                    R.string.challenge_invite_send
                                                }
                                            ),
                                            style = MaterialTheme.typography.labelLarge,
                                        )
                                    }
                                }
                            }
                            if (user.username.isNotBlank()) {
                                HskGlassSurface(
                                    modifier = Modifier.size(52.dp),
                                    shape = RoundedCornerShape(14.dp),
                                    shadowElevation = 5.dp,
                                    onClick = { onMessage(user.username) },
                                ) {
                                    Box(contentAlignment = Alignment.Center) {
                                        Icon(
                                            imageVector = Icons.AutoMirrored.Filled.Message,
                                            contentDescription = stringResource(
                                                R.string.rating_message_user
                                            ),
                                            modifier = Modifier.size(20.dp),
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
                if (challengeDelivery != null || challengeError != null) {
                    item {
                        ChallengeFeedbackBanner(
                            delivery = challengeDelivery,
                            error = challengeError,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun RatingScreenHeader(
    title: String,
    onBack: () -> Unit,
    action: @Composable () -> Unit = {},
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        HskGlassIconButton(
            icon = Icons.AutoMirrored.Filled.ArrowBack,
            contentDescription = stringResource(R.string.hsk_common_action_back),
            onClick = onBack,
            iconSize = 24.dp,
            tint = PompColors.Ink,
        )
        Spacer(Modifier.width(12.dp))
        Text(
            text = title,
            style = MaterialTheme.typography.titleMedium,
            color = PompColors.Ink,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f),
        )
        Box(Modifier.size(44.dp)) { action() }
    }
}

@Composable
internal fun ProfileAvatar(name: String, premium: Boolean, avatarKey: String) {
    Box {
        Box(
            modifier = Modifier
                .size(84.dp)
                .border(2.dp, PompColors.CinnabarDark, RoundedCornerShape(24.dp))
                .background(PompColors.GoldSoft, RoundedCornerShape(24.dp)),
            contentAlignment = Alignment.Center,
        ) {
            Image(
                painter = painterResource(ratingAvatarDrawable(avatarKey)),
                contentDescription = name,
                modifier = Modifier.size(78.dp),
            )
        }
        if (premium) HskProCrownBadge(modifier = Modifier.align(Alignment.BottomEnd), size = 23.dp)
    }
}

@Composable
private fun ProfileBadge(text: String, containerColor: Color, contentColor: Color) {
    Surface(color = containerColor, shape = RoundedCornerShape(999.dp)) {
        Text(
            text = text,
            style = MaterialTheme.typography.labelMedium,
            color = contentColor,
            modifier = Modifier.padding(horizontal = 11.dp, vertical = 6.dp),
        )
    }
}

@Composable
private fun ProfileProBadge() {
    Surface(color = PompColors.GoldSoft, shape = RoundedCornerShape(999.dp)) {
        Row(
            modifier = Modifier.padding(horizontal = 9.dp, vertical = 5.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(5.dp),
        ) {
            HskProCrownBadge(size = 15.dp)
            Text("Pro", style = MaterialTheme.typography.labelMedium, color = PompColors.GoldInk)
        }
    }
}

@Composable
private fun RowScope.ProfileMetric(value: String, label: String, color: androidx.compose.ui.graphics.Color) {
    Column(
        modifier = Modifier.weight(1f),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(text = value, style = MaterialTheme.typography.titleMedium, color = color)
        Spacer(Modifier.height(3.dp))
        Text(text = label, style = MaterialTheme.typography.labelSmall, color = PompColors.InkSecondary)
    }
}

@Composable
private fun RivalryCard(opponentName: String, currentXp: Int, opponentXp: Int) {
    val total = (currentXp + opponentXp).coerceAtLeast(1)
    val progress = currentXp.toFloat() / total.toFloat()
    val difference = kotlin.math.abs(currentXp - opponentXp)
    val note = when {
        currentXp > opponentXp -> stringResource(R.string.rating_xp_ahead, difference)
        currentXp < opponentXp -> stringResource(R.string.rating_xp_behind, difference)
        else -> stringResource(R.string.rating_xp_tied)
    }
    Surface(
        color = PompColors.Ink,
        shape = RoundedCornerShape(20.dp),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(18.dp)) {
            Text(
                text = stringResource(R.string.hsk_course_rating_weekly_heading),
                style = MaterialTheme.typography.titleSmall,
                color = PompColors.Paper,
            )
            Spacer(Modifier.height(12.dp))
            Row(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = stringResource(R.string.hsk_course_you),
                    style = MaterialTheme.typography.labelMedium,
                    color = PompColors.Paper,
                    modifier = Modifier.weight(1f),
                )
                Text(
                    text = opponentName,
                    style = MaterialTheme.typography.labelMedium,
                    color = PompColors.Paper,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    textAlign = TextAlign.End,
                    modifier = Modifier.weight(1f),
                )
            }
            Spacer(Modifier.height(8.dp))
            LinearProgressIndicator(
                progress = { progress },
                color = PompColors.Cinnabar,
                trackColor = PompColors.Paper.copy(alpha = 0.15f),
                modifier = Modifier.fillMaxWidth().height(7.dp),
            )
            Spacer(Modifier.height(7.dp))
            Row(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = currentXp.toString(),
                    style = MaterialTheme.typography.labelMedium,
                    color = PompColors.Paper,
                    modifier = Modifier.weight(1f),
                )
                Text(
                    text = opponentXp.toString(),
                    style = MaterialTheme.typography.labelMedium,
                    color = PompColors.Paper,
                )
            }
            Spacer(Modifier.height(8.dp))
            Text(
                text = note,
                style = MaterialTheme.typography.bodySmall,
                color = PompColors.Gold,
                modifier = Modifier.align(Alignment.CenterHorizontally),
            )
        }
    }
}

@Composable
private fun ChallengeFeedbackBanner(
    delivery: ChallengeDelivery?,
    error: ApiError?,
) {
    val title: String
    val body: String
    val containerColor: Color
    val contentColor: Color
    when {
        error != null -> {
            title = stringResource(R.string.challenge_invite_failed)
            body = stringResource(error.messageRes)
            containerColor = PompColors.CinnabarSoft
            contentColor = PompColors.CinnabarDark
        }
        delivery == ChallengeDelivery.TELEGRAM_SENT -> {
            title = stringResource(R.string.challenge_invite_sent_title)
            body = stringResource(R.string.challenge_invite_sent_body)
            containerColor = PompColors.JadeSoft
            contentColor = PompColors.Jade
        }
        else -> {
            title = stringResource(R.string.challenge_invite_app_only_title)
            body = stringResource(R.string.challenge_invite_app_only_body)
            containerColor = PompColors.GoldSoft
            contentColor = PompColors.Ink
        }
    }
    Surface(
        color = containerColor,
        shape = RoundedCornerShape(14.dp),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(horizontal = 16.dp, vertical = 13.dp)) {
            Text(
                text = title,
                style = MaterialTheme.typography.titleSmall,
                color = contentColor,
            )
            Spacer(Modifier.height(3.dp))
            Text(
                text = body,
                style = MaterialTheme.typography.bodySmall,
                color = PompColors.InkSecondary,
            )
        }
    }
}

@Composable
private fun WeeklyTopFiveTitle() {
    Row(
        modifier = Modifier.fillMaxWidth().padding(top = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(
            Icons.Filled.ArrowUpward,
            contentDescription = null,
            tint = PompColors.Gold,
            modifier = Modifier.size(15.dp),
        )
        Spacer(Modifier.width(6.dp))
        Text(
            text = stringResource(R.string.hsk_course_rating_weekly_top_five),
            style = MaterialTheme.typography.bodyMedium,
            color = PompColors.GoldInk,
        )
        Spacer(Modifier.width(8.dp))
        Box(
            modifier = Modifier.weight(1f).height(1.dp).background(PompColors.Divider),
        )
    }
}

@Composable
private fun LeagueRow(
    row: RatingEntryDto,
    onOpen: () -> Unit,
) {
    val name = row.name.ifBlank { row.username.ifBlank { stringResource(R.string.rating_unnamed) } }
    val rowTint = when {
        row.isCurrentUser -> PompColors.CinnabarSoft.copy(alpha = 0.42f)
        row.isPaid -> PompColors.GoldSoft.copy(alpha = 0.38f)
        else -> Color.Transparent
    }
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .background(rowTint, RoundedCornerShape(10.dp))
            .clickable(onClick = onOpen)
            .padding(horizontal = 8.dp, vertical = 9.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        RankBadge(row.rank)
        Spacer(Modifier.width(8.dp))
        InitialsAvatar(name, row.avatarKey, premium = row.isPaid)
        Spacer(Modifier.width(10.dp))
        Row(
            modifier = Modifier.weight(1f),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = name,
                style = MaterialTheme.typography.bodyLarge,
                color = if (row.isCurrentUser) PompColors.CinnabarDark else PompColors.Ink,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f, fill = false),
            )
            if (row.isPaid) {
                Spacer(Modifier.width(6.dp))
                HskProCrownBadge(size = 15.dp)
            }
        }
        Spacer(Modifier.width(8.dp))
        Text(
            text = row.xp.toString(),
            style = MaterialTheme.typography.titleSmall,
            color = if (row.isCurrentUser) PompColors.CinnabarDark else if (row.isPaid) PompColors.GoldInk else PompColors.InkSecondary,
        )
    }
}

@Composable
private fun ChallengeGroupLabel(text: String) {
    Text(
        text = text,
        style = MaterialTheme.typography.labelLarge.copy(fontSize = 13.sp),
        fontWeight = FontWeight.SemiBold,
        color = PompColors.InkSecondary,
        modifier = Modifier.padding(top = 6.dp),
    )
}

@Composable
private fun PendingChallengeRow(
    duel: ChallengeDto,
    busy: Boolean,
    onRespond: (Int, Boolean) -> Unit,
) {
    ChallengeCard(name = duel.otherUser.name) {
        Surface(
            onClick = { onRespond(duel.id, true) },
            enabled = !busy,
            shape = RoundedCornerShape(11.dp),
            color = PompColors.Cinnabar,
        ) {
            Text(
                text = stringResource(R.string.challenge_accept),
                style = MaterialTheme.typography.labelLarge,
                color = PompColors.Paper,
                modifier = Modifier.padding(horizontal = 14.dp, vertical = 9.dp),
            )
        }
        Spacer(Modifier.width(8.dp))
        Surface(
            onClick = { onRespond(duel.id, false) },
            enabled = !busy,
            shape = RoundedCornerShape(11.dp),
            color = PompColors.CardSurface,
            border = BorderStroke(1.dp, PompColors.Divider),
        ) {
            Text(
                text = stringResource(R.string.challenge_decline),
                style = MaterialTheme.typography.labelLarge,
                color = PompColors.InkSecondary,
                modifier = Modifier.padding(horizontal = 14.dp, vertical = 9.dp),
            )
        }
    }
}

@Composable
private fun ActiveChallengeRow(duel: ChallengeDto, onStart: (ChallengeDto) -> Unit) {
    ChallengeCard(name = duel.otherUser.name) {
        Surface(
            onClick = { onStart(duel) },
            shape = RoundedCornerShape(11.dp),
            color = PompColors.Cinnabar,
        ) {
            Text(
                text = stringResource(R.string.hsk_common_action_start),
                style = MaterialTheme.typography.labelLarge,
                color = PompColors.Paper,
                modifier = Modifier.padding(horizontal = 14.dp, vertical = 9.dp),
            )
        }
    }
}

@Composable
private fun ChallengeCard(name: String, actions: @Composable RowScope.() -> Unit) {
    HskGlassSurface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(14.dp),
        shadowElevation = 5.dp,
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = "战",
                style = PompTextStyles.hanziSmall,
                color = PompColors.Cinnabar,
            )
            Spacer(Modifier.width(12.dp))
            Text(
                text = name.ifBlank { stringResource(R.string.rating_unnamed) },
                style = MaterialTheme.typography.bodyLarge,
                color = PompColors.Ink,
                modifier = Modifier.weight(1f),
            )
            actions()
        }
    }
}

@Composable
private fun FriendInviteCard(link: String, onInvite: (String) -> Unit) {
    Column(
        modifier = Modifier.fillMaxWidth().padding(horizontal = 2.dp, vertical = 10.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(
            text = "友",
            style = PompTextStyles.hanziMedium.copy(fontSize = 42.sp),
            color = PompColors.Cinnabar,
        )
        Spacer(Modifier.height(8.dp))
        Text(
            text = stringResource(R.string.rating_friends_invite_body),
            style = MaterialTheme.typography.bodyMedium,
            color = PompColors.InkSecondary,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(14.dp))
        Surface(
            onClick = { onInvite(link) },
            enabled = link.isNotBlank(),
            color = PompColors.Cinnabar,
            contentColor = PompColors.Paper,
            shape = RoundedCornerShape(12.dp),
        ) {
            Row(
                modifier = Modifier.padding(horizontal = 20.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(
                    imageVector = Icons.Filled.PersonAdd,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                )
                Spacer(Modifier.width(7.dp))
                Text(
                    text = stringResource(R.string.rating_friends_invite),
                    style = MaterialTheme.typography.labelLarge,
                )
            }
        }
    }
}

@Composable
private fun FriendStats(invited: Int, activated: Int, required: Int) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        FriendStat(
            value = invited.toString(),
            label = stringResource(R.string.hsk_course_rating_referral_joined),
        )
        FriendStat(
            value = "$activated / $required",
            label = stringResource(R.string.rating_friends_active_count),
        )
    }
}

@Composable
private fun RowScope.FriendStat(value: String, label: String) {
    HskGlassSurface(
        modifier = Modifier.weight(1f),
        shape = RoundedCornerShape(13.dp),
        shadowElevation = 4.dp,
    ) {
        Column(
            modifier = Modifier.padding(horizontal = 4.dp, vertical = 10.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(
                text = value,
                style = MaterialTheme.typography.titleMedium,
                color = PompColors.Ink,
            )
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall,
                color = PompColors.InkSecondary,
            )
        }
    }
}

@Composable
internal fun FriendRow(
    friend: ReferralItemDto,
    rank: Int,
    onOpen: () -> Unit,
    showDivider: Boolean = true,
) {
    val name = friend.name.ifBlank { stringResource(R.string.rating_unnamed) }
    val active = friend.status == "active"
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(
                if (friend.isPaid) PompColors.GoldSoft.copy(alpha = 0.38f) else Color.Transparent,
                RoundedCornerShape(10.dp),
            )
            .clickable(onClick = onOpen),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 9.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = rank.toString(),
                style = MaterialTheme.typography.labelLarge,
                color = PompColors.InkSecondary,
                textAlign = TextAlign.Center,
                modifier = Modifier.width(28.dp),
            )
            InitialsAvatar(name, friend.avatarKey, premium = friend.isPaid)
            Spacer(Modifier.width(10.dp))
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = name,
                        style = MaterialTheme.typography.bodyLarge,
                        color = PompColors.Ink,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f, fill = false),
                    )
                    if (friend.isPaid) {
                        Spacer(Modifier.width(5.dp))
                        HskProCrownBadge(size = 15.dp)
                    }
                }
                Spacer(Modifier.height(3.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Surface(
                        color = if (active) PompColors.JadeSoft else PompColors.GoldSoft,
                        shape = RoundedCornerShape(10.dp),
                    ) {
                        Text(
                            text = stringResource(
                                if (active) {
                                    R.string.rating_friend_active
                                } else {
                                    R.string.rating_friend_pending
                                }
                            ),
                            style = MaterialTheme.typography.labelSmall,
                            color = if (active) PompColors.Jade else PompColors.Gold,
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                        )
                    }
                    Spacer(Modifier.width(6.dp))
                    Text(
                        text = stringResource(
                            R.string.rating_friend_details,
                            ratingLevelLabel(friend.courseLevel),
                            friend.totalXp,
                        ),
                        style = MaterialTheme.typography.labelSmall,
                        color = PompColors.InkSecondary,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
            Spacer(Modifier.width(8.dp))
            Text(
                text = friend.xp.toString(),
                style = MaterialTheme.typography.titleSmall,
                color = PompColors.InkSecondary,
            )
        }
        if (showDivider) {
            HorizontalDivider(color = PompColors.Divider)
        }
    }
}

internal fun ReferralItemDto.asRatingEntry(fallbackRank: Int) = RatingEntryDto(
    rank = rank.takeIf { it > 0 } ?: fallbackRank,
    name = name,
    username = username,
    avatarKey = avatarKey,
    xp = xp,
    courseLevel = courseLevel,
    isPaid = isPaid,
    challengeRef = challengeRef,
)

@Composable
private fun RankBadge(rank: Int) {
    val color = when (rank) {
        1 -> PompColors.Gold
        2 -> PompColors.InkDisabled
        3 -> PompColors.CinnabarDark
        else -> PompColors.InkSecondary
    }
    Box(
        modifier = Modifier.size(26.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = rank.toString(),
            style = MaterialTheme.typography.titleSmall,
            color = color,
            fontWeight = if (rank <= 3) FontWeight.Bold else FontWeight.Normal,
        )
    }
}

@Composable
internal fun InitialsAvatar(
    name: String,
    avatarKey: String = "",
    premium: Boolean = false,
) {
    Box(modifier = Modifier.size(42.dp)) {
        Box(
            modifier = Modifier
                .size(40.dp)
                .align(Alignment.Center)
                .background(
                    if (premium) PompColors.GoldSoft else PompColors.PaperRaised,
                    CircleShape,
                )
                .border(
                    width = if (premium) 2.dp else 1.dp,
                    color = if (premium) PompColors.Gold else PompColors.Divider,
                    shape = CircleShape,
                ),
            contentAlignment = Alignment.Center,
        ) {
            Image(
                painter = painterResource(ratingAvatarDrawable(avatarKey)),
                contentDescription = name,
                modifier = Modifier.size(35.dp),
            )
        }
        if (premium) HskProCrownBadge(modifier = Modifier.align(Alignment.BottomEnd), size = 15.dp)
    }
}

/** ALR-28: the profile's own canonical Panda avatars (scripts/sync_profile_avatar_drawables.mjs). */
internal fun ratingAvatarDrawable(key: String): Int = when (key) {
    "panda_streak" -> R.drawable.profile_avatar_panda_streak
    "panda_worried" -> R.drawable.profile_avatar_panda_worried
    else -> R.drawable.profile_avatar_panda_cheer
}

@Composable
private fun EmptyBlock(text: String) {
    HskGlassSurface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        shadowElevation = 5.dp,
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.bodyMedium,
            color = PompColors.InkSecondary,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(20.dp),
        )
    }
}

@Composable
private fun ErrorBlock(text: String, onRetry: () -> Unit) {
    Surface(
        color = PompColors.FlameSoft,
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, PompColors.Flame.copy(alpha = 0.35f)),
        modifier = Modifier.fillMaxWidth().clickable(onClick = onRetry),
    ) {
        Column(Modifier.padding(14.dp)) {
            Text(
                text = text,
                style = MaterialTheme.typography.bodyMedium,
                color = PompColors.Flame,
            )
            Spacer(Modifier.height(4.dp))
            Text(
                text = stringResource(R.string.hsk_course_lesson_flow_retry),
                style = MaterialTheme.typography.labelLarge,
                color = PompColors.Flame,
            )
        }
    }
}
