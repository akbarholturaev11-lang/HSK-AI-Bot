package com.pomp.hskai.feature.rating

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Block
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.PersonAdd
import androidx.compose.material.icons.filled.PersonRemove
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Popup
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskCenteredModal
import com.pomp.hskai.core.design.components.HskGlassIconButton
import com.pomp.hskai.core.design.components.HskModalDestructiveButton
import com.pomp.hskai.core.design.components.HskModalSecondaryButton
import com.pomp.hskai.core.design.components.HskModalTone
import com.pomp.hskai.core.design.components.HskSkeletonBlock
import com.pomp.hskai.data.api.FriendInviteDto
import com.pomp.hskai.data.api.FriendPersonDto
import com.pomp.hskai.data.api.FriendState
import com.pomp.hskai.data.api.ReferralOverviewResponse
import com.pomp.hskai.feature.assistant.AssistantModalBottomSheet
import kotlinx.coroutines.delay

/** Every sheet, question and short message of course friends, over any screen. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FriendsSheets(
    state: FriendsUiState,
    actions: FriendsActions,
    /** Today's invitation, for its counts and for when there is no friend link. */
    referral: ReferralOverviewResponse?,
    onShare: (String) -> Unit,
) {
    val sheet = state.sheet
    if (sheet is FriendsSheet.Confirm) {
        ConfirmQuestion(sheet, state.sending, actions)
    } else if (sheet != null) {
        AssistantModalBottomSheet(
            onDismissRequest = actions::closeSheet,
            sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
            containerColor = PompColors.Paper,
            showAssistant = false,
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .imePadding()
                    .navigationBarsPadding()
                    .verticalScroll(rememberScrollState())
                    .padding(start = 20.dp, end = 20.dp, bottom = 20.dp)
                    .testTag("friends-sheet"),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                when (sheet) {
                    FriendsSheet.Invite -> InviteSheet(state, referral, onShare)
                    FriendsSheet.EnterCode -> CodeSheet(state, actions)
                    FriendsSheet.Settings -> SettingsSheet(state, actions)
                    is FriendsSheet.Found -> FoundSheet(sheet, state.sending, actions)
                    is FriendsSheet.More -> MoreSheet(sheet.person, actions)
                    is FriendsSheet.Confirm -> Unit
                }
            }
        }
    }
    state.notice?.let { FriendsNoticePopup(it, actions::noticeShown) }
}

@Composable
private fun SheetTitle(text: String) {
    Text(
        text = text,
        style = MaterialTheme.typography.titleLarge,
        color = PompColors.Ink,
        textAlign = TextAlign.Center,
        modifier = Modifier.fillMaxWidth().padding(top = 4.dp, bottom = 14.dp).semantics { heading() },
    )
}

@Composable
private fun SheetHint(text: String) {
    Text(
        text = text,
        style = MaterialTheme.typography.bodyMedium,
        color = PompColors.InkSecondary,
        textAlign = TextAlign.Center,
        modifier = Modifier.fillMaxWidth().padding(vertical = 10.dp),
    )
}

@Composable
private fun InviteSheet(state: FriendsUiState, referral: ReferralOverviewResponse?, onShare: (String) -> Unit) {
    val invite = state.data?.invite
    // Without an answer today's invitation still works.
    val link = invite?.link?.ifBlank { null } ?: referral?.link?.takeIf { state.failed && it.isNotBlank() }
    val message = stringResource(R.string.hsk_course_rating_invite_fallback_share)
    SheetTitle(stringResource(R.string.hsk_course_friends_invite))
    if (invite != null || !state.failed) {
        FriendQrCard(invite)
        SheetHint(stringResource(R.string.hsk_course_friends_scan_hint))
        CodeRow(invite?.code.orEmpty().uppercase())
        Spacer(Modifier.height(10.dp))
    }
    FriendButton(
        stringResource(R.string.hsk_course_friends_share),
        onClick = { link?.let { onShare("$message\n$it") } },
        modifier = Modifier.fillMaxWidth(),
        icon = Icons.Filled.Share,
        primary = true,
        enabled = link != null,
    )
    if (referral != null) {
        Row(
            modifier = Modifier.padding(top = 14.dp),
            horizontalArrangement = Arrangement.spacedBy(22.dp),
        ) {
            InviteCount(referral.invited.toString(), stringResource(R.string.hsk_course_rating_referral_joined))
            InviteCount(
                "${referral.activated}/${referral.trialRequired}",
                stringResource(R.string.hsk_course_rating_referral_active),
            )
        }
    }
}

@Composable
private fun InviteCount(value: String, label: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(value, style = MaterialTheme.typography.titleSmall, color = PompColors.Ink)
        Spacer(Modifier.width(5.dp))
        Text(label, style = MaterialTheme.typography.bodySmall, color = PompColors.InkSecondary)
    }
}

/** A white card in both themes: a camera needs dark squares on white. */
@Composable
private fun FriendQrCard(invite: FriendInviteDto?) {
    Surface(
        modifier = Modifier.width(228.dp),
        shape = RoundedCornerShape(18.dp),
        color = Color.White,
        border = BorderStroke(1.dp, PompColors.Divider),
    ) {
        Column(Modifier.padding(12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            if (invite == null) {
                HskSkeletonBlock(Modifier.fillMaxWidth().aspectRatio(1f), RoundedCornerShape(12.dp))
            } else {
                FriendQr(invite.qr, Modifier.fillMaxWidth().aspectRatio(1f))
            }
            Text(
                text = invite?.link.orEmpty().removePrefix("https://"),
                style = MaterialTheme.typography.bodySmall,
                color = PompColors.LightInkSecondary,
                textAlign = TextAlign.Center,
            )
        }
    }
}

@Composable
private fun FriendQr(rows: List<String>, modifier: Modifier) {
    Canvas(modifier.semantics { contentDescription = "QR" }) {
        // Whole pixels, so no light seams appear between the squares.
        val cell = kotlin.math.floor(size.width / (rows.size + 2 * QR_QUIET))
        val left = kotlin.math.floor((size.width - cell * rows.size) / 2)
        val top = kotlin.math.floor((size.height - cell * rows.size) / 2)
        rows.forEachIndexed { y, row ->
            qrRuns(row).forEach { run ->
                drawRect(
                    color = PompColors.LightInk,
                    topLeft = Offset(left + run.first * cell, top + y * cell),
                    size = Size((run.last - run.first + 1) * cell, cell),
                )
            }
        }
    }
}

/** Dark squares that touch each other, as column ranges. */
internal fun qrRuns(row: String): List<IntRange> =
    Regex("1+").findAll(row).map { it.range }.toList()

@Composable
private fun CodeRow(code: String) {
    @Suppress("DEPRECATION") // The app's other copy buttons use the same call.
    val clipboard = LocalClipboardManager.current
    Surface(
        shape = RoundedCornerShape(14.dp),
        color = PompColors.CardSurface,
        border = BorderStroke(1.dp, PompColors.Divider),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.heightIn(min = 52.dp).padding(start = 14.dp, end = 2.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = stringResource(R.string.hsk_course_friends_code),
                style = MaterialTheme.typography.bodyMedium,
                color = PompColors.InkSecondary,
            )
            Text(
                text = code,
                style = MaterialTheme.typography.titleMedium,
                fontFamily = FontFamily.Monospace,
                letterSpacing = 1.5.sp,
                color = PompColors.Ink,
                textAlign = TextAlign.End,
                modifier = Modifier.weight(1f).padding(start = 8.dp),
            )
            HskGlassIconButton(
                icon = Icons.Filled.ContentCopy,
                contentDescription = stringResource(R.string.hsk_course_friends_copy_code),
                onClick = { clipboard.setText(AnnotatedString(code)) },
                enabled = code.isNotBlank(),
                size = 48.dp,
            )
        }
    }
}

@Composable
private fun CodeSheet(state: FriendsUiState, actions: FriendsActions) {
    var code by remember { mutableStateOf("") }
    val focus = remember { FocusRequester() }
    val error = state.codeError?.let { stringResource(it) }
    LaunchedEffect(Unit) { focus.requestFocus() }
    SheetTitle(stringResource(R.string.hsk_course_friends_code_title))
    OutlinedTextField(
        value = code,
        onValueChange = { if (it.length <= 80) code = it },
        label = { Text(stringResource(R.string.hsk_course_friends_code)) },
        singleLine = true,
        isError = error != null,
        shape = RoundedCornerShape(14.dp),
        keyboardOptions = KeyboardOptions(
            capitalization = KeyboardCapitalization.Characters,
            autoCorrectEnabled = false,
            imeAction = ImeAction.Search,
        ),
        keyboardActions = KeyboardActions(onSearch = { actions.findCode(code) }),
        modifier = Modifier.fillMaxWidth().focusRequester(focus),
    )
    Text(
        text = error.orEmpty(),
        style = MaterialTheme.typography.bodySmall,
        color = PompColors.CinnabarInk,
        textAlign = TextAlign.Center,
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 28.dp)
            .padding(vertical = 5.dp)
            .semantics { liveRegion = LiveRegionMode.Polite },
    )
    FriendButton(
        stringResource(R.string.hsk_course_friends_find),
        onClick = { actions.findCode(code) },
        modifier = Modifier.fillMaxWidth(),
        primary = true,
        enabled = !state.finding,
    )
}

@Composable
private fun FoundSheet(found: FriendsSheet.Found, busy: Boolean, actions: FriendsActions) {
    val person = found.person
    ProfileAvatar(name = friendName(person), premium = false, avatarKey = person.avatarKey)
    Spacer(Modifier.height(8.dp))
    SheetTitle(friendName(person))
    when (person.state) {
        FriendState.FRIEND, FriendState.ASKED -> FriendStateLabel(person.state)
        FriendState.BLOCKED -> FriendButton(
            stringResource(R.string.hsk_course_friends_unblock),
            onClick = { actions.act(FriendAction.UNBLOCK, person) },
            modifier = Modifier.fillMaxWidth(),
            enabled = !busy,
        )
        else -> FriendButton(
            stringResource(
                if (person.state == FriendState.ASKS_YOU) R.string.hsk_course_friends_accept
                else R.string.hsk_course_friends_add
            ),
            onClick = { actions.addFound(found) },
            modifier = Modifier.fillMaxWidth(),
            icon = Icons.Filled.PersonAdd,
            primary = true,
            enabled = !busy,
        )
    }
}

@Composable
private fun SettingsSheet(state: FriendsUiState, actions: FriendsActions) {
    SheetTitle(stringResource(R.string.profile_mini_settings))
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 56.dp)
            .toggleable(value = state.on, enabled = !state.sending, role = Role.Switch, onValueChange = actions::setFriendsOn),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Column(Modifier.weight(1f)) {
            Text(
                stringResource(R.string.hsk_course_friends),
                style = MaterialTheme.typography.bodyLarge,
                color = PompColors.Ink,
            )
            Text(
                stringResource(R.string.hsk_course_friends_switch_hint),
                style = MaterialTheme.typography.bodySmall,
                color = PompColors.InkSecondary,
            )
        }
        Switch(checked = state.on, onCheckedChange = null, enabled = !state.sending)
    }
    val blocked = if (state.on) state.people(FriendState.BLOCKED) else emptyList()
    if (blocked.isEmpty()) return
    Text(
        text = stringResource(R.string.hsk_course_friends_blocked_list),
        style = MaterialTheme.typography.labelLarge,
        color = PompColors.InkSecondary,
        modifier = Modifier.fillMaxWidth().padding(top = 20.dp, bottom = 4.dp).semantics { heading() },
    )
    blocked.forEach { person ->
        Row(
            modifier = Modifier.fillMaxWidth().heightIn(min = 60.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            InitialsAvatar(friendName(person), person.avatarKey)
            FriendName(person, Modifier.weight(1f).padding(horizontal = 10.dp))
            FriendButton(
                stringResource(R.string.hsk_course_friends_unblock),
                onClick = { actions.act(FriendAction.UNBLOCK, person) },
                enabled = !state.sending,
                small = true,
            )
        }
    }
}

@Composable
private fun MoreSheet(person: FriendPersonDto, actions: FriendsActions) {
    SheetTitle(friendName(person))
    if (person.state == FriendState.FRIEND) {
        MoreRow(Icons.Filled.PersonRemove, stringResource(R.string.hsk_course_friends_remove), PompColors.Ink) {
            actions.show(FriendsSheet.Confirm(person, FriendAction.REMOVE))
        }
        HorizontalDivider(color = PompColors.Divider)
    }
    MoreRow(Icons.Filled.Block, stringResource(R.string.hsk_course_friends_block), PompColors.CinnabarInk) {
        actions.show(FriendsSheet.Confirm(person, FriendAction.BLOCK))
    }
}

@Composable
private fun MoreRow(icon: ImageVector, text: String, color: Color, onClick: () -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp).clickable(role = Role.Button, onClick = onClick),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(22.dp))
        Text(text, style = MaterialTheme.typography.bodyLarge, color = color)
    }
}

@Composable
private fun ConfirmQuestion(question: FriendsSheet.Confirm, busy: Boolean, actions: FriendsActions) {
    val block = question.action == FriendAction.BLOCK
    HskCenteredModal(
        onDismissRequest = actions::closeSheet,
        title = stringResource(
            if (block) R.string.hsk_course_friends_block_ask else R.string.hsk_course_friends_remove_ask
        ),
        subtitle = stringResource(
            if (block) R.string.hsk_course_friends_block_hint else R.string.hsk_course_friends_remove_hint
        ),
        icon = if (block) Icons.Filled.Block else Icons.Filled.PersonRemove,
        tone = HskModalTone.DESTRUCTIVE,
        centeredHeader = true,
        headerExtra = {
            Text(
                text = friendName(question.person),
                style = MaterialTheme.typography.titleSmall,
                color = PompColors.Ink,
                textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth(),
            )
        },
        footer = {
            HskModalDestructiveButton(
                text = stringResource(
                    if (block) R.string.hsk_course_friends_block else R.string.hsk_course_friends_remove_yes
                ),
                onClick = { actions.act(question.action, question.person) },
                enabled = !busy,
            )
            HskModalSecondaryButton(
                text = stringResource(R.string.hsk_course_friends_no),
                onClick = actions::closeSheet,
            )
        },
    )
}

@Composable
private fun FriendsNoticePopup(notice: FriendsNotice, onShown: () -> Unit) {
    LaunchedEffect(notice) {
        delay(NOTICE_MS)
        onShown()
    }
    val lift = with(LocalDensity.current) { 112.dp.roundToPx() }
    Popup(alignment = Alignment.BottomCenter, offset = IntOffset(0, -lift)) {
        Surface(
            shape = RoundedCornerShape(16.dp),
            color = PompColors.Ink,
            contentColor = PompColors.Paper,
            shadowElevation = 8.dp,
            modifier = Modifier.padding(horizontal = 24.dp).testTag("friends-notice"),
        ) {
            Row(
                modifier = Modifier
                    .padding(horizontal = 16.dp, vertical = 11.dp)
                    .semantics { liveRegion = LiveRegionMode.Polite },
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(9.dp),
            ) {
                if (notice.celebrate) {
                    Image(painterResource(R.drawable.panda_pose_cheer), null, Modifier.size(32.dp))
                }
                Text(
                    text = stringResource(notice.textRes)
                        .replace("{name}", notice.name.ifBlank { stringResource(R.string.rating_unnamed) }),
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium,
                )
            }
        }
    }
}

private const val QR_QUIET = 2
private const val NOTICE_MS = 2_600L
