package com.pomp.hskai.feature.rating

import androidx.activity.compose.BackHandler
import androidx.annotation.StringRes
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.EmojiEvents
import androidx.compose.material.icons.filled.Group
import androidx.compose.material.icons.filled.HowToReg
import androidx.compose.material.icons.filled.LocalFireDepartment
import androidx.compose.material.icons.filled.MoreHoriz
import androidx.compose.material.icons.filled.PersonAdd
import androidx.compose.material.icons.filled.QrCode2
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Schedule
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompTextStyles
import com.pomp.hskai.core.design.components.HSK_SKELETON_TAG
import com.pomp.hskai.core.design.components.HskGlassIconButton
import com.pomp.hskai.core.design.components.HskSceneSurface
import com.pomp.hskai.core.design.components.HskSectionTitle
import com.pomp.hskai.core.design.components.HskSkeletonBlock
import com.pomp.hskai.core.navigation.LocalMainBottomInset
import com.pomp.hskai.data.api.FriendPersonDto
import com.pomp.hskai.data.api.FriendState
import com.pomp.hskai.data.api.RatingEntryDto
import com.pomp.hskai.data.api.RatingResponse
import com.pomp.hskai.data.api.ReferralItemDto
import com.pomp.hskai.feature.assistant.AssistantScreen
import com.pomp.hskai.feature.assistant.friendsAssistantContext

/**
 * Course friends: requests, friends, sent requests and people who came by an
 * invitation. It takes the place of the invited list of the Rating tab while
 * the server says this learner has friends; the same screen as on the web.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FriendsScreen(
    state: FriendsUiState,
    actions: FriendsActions,
    /** Today's invited list, for when there is no list of friends to show. */
    invited: List<ReferralItemDto>,
    onOpenUser: (RatingEntryDto) -> Unit,
    onOpenRating: () -> Unit,
    modifier: Modifier = Modifier,
    /** Back returns to the league the learner came from; null leaves Back to the tabs. */
    onBack: (() -> Unit)? = null,
) {
    AssistantScreen(friendsAssistantContext(state), bottomBar = true)
    BackHandler(enabled = onBack != null) { onBack?.invoke() }
    LaunchedEffect(Unit) { actions.ensureLoaded() }
    LaunchedEffect(state.waiting > 0) { if (state.waiting > 0) actions.askWhoWaits() }
    val data = state.data
    HskSceneSurface(modifier = modifier.fillMaxSize()) {
        PullToRefreshBox(
            isRefreshing = state.refreshing,
            onRefresh = actions::refresh,
            modifier = Modifier.fillMaxSize().testTag("friends-refresh"),
        ) {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(
                    start = 20.dp, end = 20.dp, top = 6.dp, bottom = 20.dp + LocalMainBottomInset.current,
                ),
            ) {
                item {
                    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp), verticalAlignment = Alignment.CenterVertically) {
                        HskSectionTitle(stringResource(R.string.hsk_course_friends), Modifier.weight(1f))
                        HskGlassIconButton(
                            icon = Icons.Filled.Settings,
                            contentDescription = stringResource(R.string.profile_mini_settings),
                            onClick = { actions.show(FriendsSheet.Settings) },
                            enabled = data != null,
                            size = 48.dp,
                            iconSize = 22.dp,
                        )
                    }
                }
                item {
                    Row(
                        Modifier.fillMaxWidth().padding(top = 6.dp),
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        FriendButton(
                            stringResource(R.string.hsk_course_friends_invite),
                            onClick = { actions.show(FriendsSheet.Invite) },
                            modifier = Modifier.weight(1f),
                            icon = Icons.Filled.QrCode2,
                            primary = true,
                        )
                        if (data == null || state.on) {
                            FriendButton(
                                stringResource(R.string.hsk_course_friends_enter_code),
                                onClick = { actions.show(FriendsSheet.EnterCode) },
                                modifier = Modifier.weight(1f),
                            )
                        }
                    }
                }
                when {
                    data == null && !state.failed -> friendsSkeleton()
                    data == null -> {
                        item {
                            FriendsMessage(
                                title = stringResource(R.string.hsk_course_friends_load_error),
                                button = stringResource(R.string.hsk_course_lesson_flow_retry),
                                icon = Icons.Filled.Refresh,
                                onClick = actions::retry,
                            )
                        }
                        invitedToday(invited, onOpenUser)
                    }
                    !state.on -> {
                        item {
                            FriendsMessage(
                                title = stringResource(R.string.hsk_course_friends_off_title),
                                body = stringResource(R.string.hsk_course_friends_off_hint),
                                button = stringResource(R.string.hsk_course_friends_turn_on),
                                enabled = !state.sending,
                                onClick = { actions.setFriendsOn(true) },
                            )
                        }
                        invitedToday(invited, onOpenUser)
                    }
                    else -> friendsLists(state, actions, onOpenUser, onOpenRating)
                }
            }
        }
    }
}

private fun LazyListScope.friendsLists(
    state: FriendsUiState,
    actions: FriendsActions,
    onOpenUser: (RatingEntryDto) -> Unit,
    onOpenRating: () -> Unit,
) {
    val asks = state.people(FriendState.ASKS_YOU)
    val friends = state.people(FriendState.FRIEND)
    val sent = state.people(FriendState.ASKED)
    val byRating = state.data?.ratingAdd != false
    val open = { person: FriendPersonDto -> onOpenUser(person.asRatingEntry()) }
    if (asks.isEmpty() && friends.isEmpty() && sent.isEmpty() && state.waiting == 0) {
        item {
            FriendsMessage(
                title = stringResource(R.string.hsk_course_friends_empty),
                body = stringResource(
                    if (byRating) R.string.hsk_course_friends_empty_hint else R.string.hsk_course_friends_link_only
                ),
                button = if (byRating) stringResource(R.string.hsk_course_friends_open_rating) else null,
                icon = Icons.Filled.EmojiEvents,
                glyph = true,
                onClick = onOpenRating,
            )
        }
    }
    if (state.waiting > 0) {
        item {
            Column {
                FriendsSectionTitle(stringResource(R.string.hsk_course_friends_requests), state.requestCount.toString())
                WaitingRow(onClick = { actions.show(FriendsSheet.BirthYear()) })
            }
        }
    }
    peopleSection(R.string.hsk_course_friends_requests.takeIf { state.waiting == 0 }, asks) { person ->
        FriendPersonRow(person, { open(person) }) {
            FriendButton(
                stringResource(R.string.hsk_course_friends_accept_short),
                onClick = { actions.act(FriendAction.ADD, person) },
                enabled = !state.sending,
                primary = true,
                small = true,
            )
            FriendCloseButton(R.string.hsk_course_friends_decline, !state.sending) {
                actions.act(FriendAction.REMOVE, person)
            }
        }
    }
    peopleSection(R.string.hsk_course_friends, friends, right = R.string.hsk_course_friends_week_xp) { person ->
        FriendPersonRow(person, { open(person) }, small = { FriendFacts(person, withInvite = true) }) {
            Text(
                text = person.weeklyXp.toString(),
                style = MaterialTheme.typography.titleSmall,
                color = PompColors.InkSecondary,
            )
        }
    }
    peopleSection(R.string.hsk_course_friends_sent, sent) { person ->
        FriendPersonRow(
            person,
            { open(person) },
            small = { SmallText(stringResource(R.string.hsk_course_friends_waiting)) },
        ) {
            FriendCloseButton(R.string.hsk_course_friends_cancel_request, !state.sending) {
                actions.act(FriendAction.REMOVE, person)
            }
        }
    }
    peopleSection(R.string.hsk_course_friends_by_invite, state.invited) { person ->
        FriendPersonRow(person, { open(person) }, small = { SmallText(inviteLabel(person)) }) {
            FriendButton(
                stringResource(R.string.hsk_course_friends_add_short),
                onClick = { actions.act(FriendAction.ADD, person) },
                enabled = !state.sending,
                small = true,
            )
        }
    }
}

private fun LazyListScope.peopleSection(
    @StringRes title: Int?,
    people: List<FriendPersonDto>,
    @StringRes right: Int? = null,
    row: @Composable (FriendPersonDto) -> Unit,
) {
    if (people.isEmpty()) return
    if (title != null) item { FriendsSectionTitle(stringResource(title), right?.let { stringResource(it) }) }
    people.forEachIndexed { index, person ->
        item(key = person.personRef) {
            Column {
                row(person)
                if (index != people.lastIndex) HorizontalDivider(color = PompColors.Divider)
            }
        }
    }
}

/** Requests that show who asked once the age is known. */
@Composable
private fun WaitingRow(onClick: () -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = 60.dp).clickable(role = Role.Button, onClick = onClick),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Box(
            Modifier.size(42.dp).padding(1.dp).background(PompColors.PaperRaised, CircleShape)
                .border(1.dp, PompColors.Divider, CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            Text("?", style = MaterialTheme.typography.titleMedium, color = PompColors.InkSecondary)
        }
        Text(
            text = stringResource(R.string.hsk_course_friends_waiting_show),
            style = MaterialTheme.typography.bodyLarge,
            color = PompColors.Ink,
            modifier = Modifier.weight(1f),
        )
        Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = PompColors.InkSecondary)
    }
}

/** The invited people exactly as the Rating tab lists them today. */
private fun LazyListScope.invitedToday(invited: List<ReferralItemDto>, onOpenUser: (RatingEntryDto) -> Unit) {
    if (invited.isEmpty()) return
    item { FriendsSectionTitle(stringResource(R.string.hsk_course_friends_by_invite)) }
    invited.forEachIndexed { index, friend ->
        item {
            FriendRow(
                friend = friend,
                rank = friend.rank.takeIf { it > 0 } ?: (index + 1),
                onOpen = { onOpenUser(friend.asRatingEntry(index + 1)) },
                showDivider = index != invited.lastIndex,
            )
        }
    }
}

/** Four rows of the size the friends will have. */
private fun LazyListScope.friendsSkeleton() {
    item {
        Column(Modifier.fillMaxWidth().testTag(HSK_SKELETON_TAG)) {
            FriendsSectionTitle(
                stringResource(R.string.hsk_course_friends), stringResource(R.string.hsk_course_friends_week_xp),
            )
            listOf(132, 96, 150, 110).forEachIndexed { index, width ->
                Row(
                    Modifier.fillMaxWidth().heightIn(min = 60.dp).padding(vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    HskSkeletonBlock(Modifier.size(42.dp), CircleShape)
                    Column(Modifier.weight(1f).padding(start = 10.dp)) {
                        HskSkeletonBlock(Modifier.width(width.dp).height(14.dp))
                        Spacer(Modifier.height(7.dp))
                        HskSkeletonBlock(Modifier.width(74.dp).height(11.dp))
                    }
                    HskSkeletonBlock(Modifier.width(34.dp).height(14.dp))
                }
                if (index != 3) HorizontalDivider(color = PompColors.Divider)
            }
        }
    }
}

@Composable
private fun FriendsSectionTitle(text: String, right: String? = null) {
    Row(
        modifier = Modifier.fillMaxWidth().padding(top = 20.dp, bottom = 4.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.labelLarge,
            color = PompColors.InkSecondary,
            modifier = Modifier.weight(1f).semantics { heading() },
        )
        if (right != null) Text(right, style = MaterialTheme.typography.labelLarge, color = PompColors.InkSecondary)
    }
}

@Composable
private fun FriendPersonRow(
    person: FriendPersonDto,
    onOpen: () -> Unit,
    small: (@Composable () -> Unit)? = null,
    tail: @Composable RowScope.() -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = 60.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Row(
            modifier = Modifier.weight(1f).clickable(onClick = onOpen).heightIn(min = 60.dp).padding(vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            InitialsAvatar(friendName(person), person.avatarKey)
            Column(Modifier.padding(horizontal = 10.dp)) {
                FriendName(person)
                if (small != null) {
                    Spacer(Modifier.height(3.dp))
                    small()
                }
            }
        }
        tail()
    }
}

@Composable
internal fun FriendName(person: FriendPersonDto, modifier: Modifier = Modifier) {
    Text(
        text = friendName(person),
        style = MaterialTheme.typography.bodyLarge,
        color = PompColors.Ink,
        maxLines = 2,
        overflow = TextOverflow.Ellipsis,
        modifier = modifier,
    )
}

@Composable
internal fun friendName(person: FriendPersonDto): String =
    person.name.ifBlank { stringResource(R.string.rating_unnamed) }

@Composable
private fun SmallText(text: String, color: Color = PompColors.InkSecondary) {
    Text(text, style = MaterialTheme.typography.bodySmall, color = color)
}

@Composable
private fun inviteLabel(person: FriendPersonDto): String = stringResource(
    when (person.invite) {
        "inviter" -> R.string.hsk_course_friends_invited_you
        "active" -> R.string.rating_friend_active
        else -> R.string.rating_friend_pending
    }
)

/** The streak and today's lesson of a friend; nothing is shown for a quiet day. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun FriendFacts(person: FriendPersonDto, modifier: Modifier = Modifier, withInvite: Boolean = false) {
    FlowRow(modifier = modifier, horizontalArrangement = Arrangement.spacedBy(9.dp)) {
        if (person.streak > 0) FactLabel(Icons.Filled.LocalFireDepartment, person.streak.toString(), PompColors.FlameInk)
        if (person.studiedToday) {
            FactLabel(Icons.Filled.Check, stringResource(R.string.hsk_course_friends_studied_today), PompColors.JadeInk)
        }
        if (withInvite && person.invite != null && person.invite != "inviter") {
            SmallText(
                stringResource(R.string.hsk_course_friends_invite_status).replace("{status}", inviteLabel(person)),
            )
        }
    }
}

@Composable
private fun FactLabel(icon: ImageVector, text: String, color: Color) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(15.dp))
        Spacer(Modifier.width(3.dp))
        SmallText(text, color)
    }
}

@Composable
private fun FriendCloseButton(@StringRes label: Int, enabled: Boolean, onClick: () -> Unit) {
    HskGlassIconButton(
        icon = Icons.Filled.Close,
        contentDescription = stringResource(label),
        onClick = onClick,
        enabled = enabled,
        size = 48.dp,
    )
}

@Composable
private fun FriendsMessage(
    title: String,
    button: String?,
    onClick: () -> Unit,
    body: String? = null,
    icon: ImageVector? = null,
    glyph: Boolean = false,
    enabled: Boolean = true,
) {
    Column(
        modifier = Modifier.fillMaxWidth().padding(top = 24.dp, bottom = 8.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        if (glyph) {
            Text(
                text = "友",
                style = PompTextStyles.hanziMedium.copy(fontSize = 42.sp),
                color = PompColors.Cinnabar,
            )
            Spacer(Modifier.height(8.dp))
        }
        Text(
            text = title,
            style = MaterialTheme.typography.titleMedium,
            color = PompColors.Ink,
            textAlign = TextAlign.Center,
        )
        if (body != null) {
            Spacer(Modifier.height(6.dp))
            Text(
                text = body,
                style = MaterialTheme.typography.bodyMedium,
                color = PompColors.InkSecondary,
                textAlign = TextAlign.Center,
            )
        }
        if (button != null) {
            Spacer(Modifier.height(16.dp))
            FriendButton(button, onClick, Modifier.fillMaxWidth(), icon = icon, enabled = enabled)
        }
    }
}

/** The one button of the friends screens and sheets. */
@Composable
internal fun FriendButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    icon: ImageVector? = null,
    primary: Boolean = false,
    small: Boolean = false,
    enabled: Boolean = true,
) {
    Surface(
        onClick = onClick,
        modifier = if (small) modifier.widthIn(max = 160.dp) else modifier,
        enabled = enabled,
        shape = RoundedCornerShape(if (small) 12.dp else 14.dp),
        color = when {
            !primary -> PompColors.CardSurface
            enabled -> PompColors.Cinnabar
            else -> PompColors.Divider
        },
        contentColor = when {
            !enabled -> PompColors.InkDisabled
            primary -> PompColors.OnCinnabar
            else -> PompColors.Ink
        },
        border = if (primary) null else BorderStroke(1.dp, PompColors.Divider),
    ) {
        Row(
            modifier = Modifier
                .heightIn(min = 48.dp)
                .padding(horizontal = if (small) 14.dp else 10.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (icon != null) {
                Icon(icon, contentDescription = null, modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(8.dp))
            }
            Text(text = text, style = MaterialTheme.typography.labelLarge, textAlign = TextAlign.Center)
        }
    }
}

/** The way to Friends in the league's toolbar, with the number of requests that wait. */
@Composable
internal fun FriendsButton(requests: Int, onClick: () -> Unit) {
    Box {
        HskGlassIconButton(
            icon = Icons.Filled.Group,
            contentDescription = stringResource(R.string.hsk_course_friends),
            onClick = onClick,
            size = 48.dp,
            iconSize = 24.dp,
        )
        FriendRequestBadge(requests, Modifier.align(Alignment.TopEnd).padding(top = 3.dp, end = 1.dp))
    }
}

@Composable
internal fun FriendRequestBadge(requests: Int, modifier: Modifier = Modifier) {
    if (requests <= 0) return
    Surface(
        modifier = modifier.testTag("friend-requests"),
        color = PompColors.Cinnabar,
        contentColor = PompColors.OnCinnabar,
        shape = CircleShape,
    ) {
        Text(
            text = if (requests > 9) "9+" else requests.toString(),
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.Bold,
            textAlign = TextAlign.Center,
            modifier = Modifier.widthIn(min = 18.dp).padding(horizontal = 5.dp, vertical = 1.dp),
        )
    }
}

/** What the learner may do with this person, under the head of their rating profile. */
@Composable
internal fun FriendActionsBlock(
    person: FriendPersonDto,
    busy: Boolean,
    actions: FriendsActions,
    canAdd: Boolean = true,
) {
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(9.dp)) {
        when (person.state) {
            FriendState.FRIEND, FriendState.ASKED -> {
                FriendStateLabel(person.state)
                if (person.state == FriendState.ASKED) {
                    FriendButton(
                        stringResource(R.string.hsk_course_friends_cancel_request),
                        onClick = { actions.act(FriendAction.REMOVE, person) },
                        modifier = Modifier.fillMaxWidth(),
                        enabled = !busy,
                    )
                }
            }
            FriendState.ASKS_YOU -> {
                ActionNote(R.string.hsk_course_friends_asks_you)
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    FriendButton(
                        stringResource(R.string.hsk_course_friends_decline),
                        onClick = { actions.act(FriendAction.REMOVE, person) },
                        modifier = Modifier.weight(1f),
                        enabled = !busy,
                    )
                    FriendButton(
                        stringResource(R.string.hsk_course_friends_accept),
                        onClick = { actions.act(FriendAction.ADD, person) },
                        modifier = Modifier.weight(1f),
                        primary = true,
                        enabled = !busy,
                    )
                }
            }
            FriendState.BLOCKED -> FriendButton(
                stringResource(R.string.hsk_course_friends_unblock),
                onClick = { actions.act(FriendAction.UNBLOCK, person) },
                modifier = Modifier.fillMaxWidth(),
                enabled = !busy,
            )
            else -> if (canAdd) {
                FriendButton(
                    stringResource(R.string.hsk_course_friends_add),
                    onClick = { actions.act(FriendAction.ADD, person) },
                    modifier = Modifier.fillMaxWidth(),
                    icon = Icons.Filled.PersonAdd,
                    primary = true,
                    enabled = !busy,
                )
            } else {
                ActionNote(R.string.hsk_course_friends_link_only)
                FriendButton(
                    stringResource(R.string.hsk_course_friends_enter_code),
                    onClick = { actions.show(FriendsSheet.EnterCode) },
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }
    }
}

@Composable
private fun ActionNote(@StringRes text: Int) {
    Text(
        text = stringResource(text),
        style = MaterialTheme.typography.bodySmall,
        color = PompColors.InkSecondary,
        textAlign = TextAlign.Center,
        modifier = Modifier.fillMaxWidth(),
    )
}

/** "Your friend" or "Request sent": said, not a button. */
@Composable
internal fun FriendStateLabel(state: String) {
    val friend = state == FriendState.FRIEND
    val color = if (friend) PompColors.JadeInk else PompColors.InkSecondary
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(
            if (friend) Icons.Filled.HowToReg else Icons.Filled.Schedule,
            contentDescription = null,
            tint = color,
            modifier = Modifier.size(20.dp),
        )
        Spacer(Modifier.width(7.dp))
        Text(
            text = stringResource(if (friend) R.string.hsk_course_friends_is_friend else R.string.hsk_course_friends_asked),
            style = MaterialTheme.typography.titleSmall,
            color = color,
        )
    }
}

/** Remove and block live behind "…", for people there is something to do about. */
@Composable
internal fun FriendMoreButton(person: FriendPersonDto, actions: FriendsActions) {
    if (person.state != FriendState.FRIEND && person.state != FriendState.ASKS_YOU) return
    HskGlassIconButton(
        icon = Icons.Filled.MoreHoriz,
        contentDescription = stringResource(R.string.hsk_course_friends_more),
        onClick = { actions.show(FriendsSheet.More(person)) },
        iconSize = 24.dp,
        tint = PompColors.Ink,
    )
}

/** The name from the Friends list, when the rating shows this person under another one. */
internal fun FriendsUiState.knownName(user: RatingEntryDto): String? =
    if (user.isCurrentUser || user.challengeRef.isBlank()) null
    else person(user.challengeRef)?.name?.takeIf { it.isNotBlank() && !user.name.startsWith(it) }

/** Enough to open the person's rating profile at once; their row fills the rest. */
internal fun FriendPersonDto.asRatingEntry() =
    RatingEntryDto(name = name, avatarKey = avatarKey, xp = weeklyXp, challengeRef = personRef)

/** The full rating row of the same person, when the rating has one. */
internal fun RatingEntryDto.placedIn(rating: RatingResponse?): RatingEntryDto =
    if (rank > 0 || challengeRef.isBlank()) this
    else rating?.leaderboard?.firstOrNull { it.challengeRef == challengeRef } ?: this
