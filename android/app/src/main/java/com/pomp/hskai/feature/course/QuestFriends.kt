package com.pomp.hskai.feature.course

import androidx.annotation.StringRes
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.LocalFireDepartment
import androidx.compose.material.icons.filled.Schedule
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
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
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.FullScreenDialogInsets
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.HskSkeletonBlock
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.domain.model.QuestChestState
import com.pomp.hskai.domain.model.QuestDouble
import com.pomp.hskai.domain.model.QuestInvite
import com.pomp.hskai.domain.model.QuestPerson
import com.pomp.hskai.domain.model.QuestWeek
import com.pomp.hskai.feature.assistant.AssistantModalBottomSheet
import com.pomp.hskai.feature.rating.InitialsAvatar
import com.pomp.hskai.feature.rating.ratingAvatarDrawable

/*
 * The week with a friend (openspec/changes/course-friends, stage 3) as in the
 * web module (`course-quests.js`): who asks, whom to ask, both shares, the
 * reminder. People are shown by themselves, never by the Panda. The server
 * decides who can study with whom and what each command did.
 */

internal const val QUEST_ASKS_TAG = "quest-friend-asks"
internal const val QUEST_WAITS_TAG = "quest-friend-waits"
internal const val QUEST_SHEET_TAG = "quest-friend-sheet"
internal const val QUEST_BEGAN_TAG = "quest-friend-began"
internal const val QUEST_DOUBLE_TAG = "quest-double-xp"

/** What the page asks about a friend. */
sealed interface QuestSheet {
    /** Whom to study with; `null` while the server says who is free. */
    data class Partners(val people: List<QuestPerson>? = null) : QuestSheet
    data object Reminder : QuestSheet
}

/** The ready lines of a friend's reminder; [code] goes to the server. The Chinese is met early in HSK 1. */
enum class QuestLine(val code: String, val hanzi: String, val pinyin: String, @StringRes val meaning: Int) {
    GO("go", "加油！", "jiāyóu", R.string.hsk_course_quests_say_go),
    TOGETHER("together", "一起学习吧！", "yìqǐ xuéxí ba", R.string.hsk_course_quests_say_together),
    GREAT("great", "太好了！", "tài hǎo le", R.string.hsk_course_quests_say_great),
    WAITING("waiting", "我等你。", "wǒ děng nǐ", R.string.hsk_course_quests_say_waiting),
}

interface QuestFriendActions {
    fun choosePartner()
    fun offer(person: QuestPerson)
    fun cancelOffer()
    fun answer(invite: QuestInvite, accept: Boolean)
    fun askReminder()
    fun remind(line: QuestLine)
    fun closeQuestSheet()
    fun questNoticeShown()
    fun questBeganSeen()
}

/** Under a full goal, who still has to study: the friend's name, an empty one for the learner; `null` when nobody. */
internal fun sharedWeekWaitsFor(week: QuestWeek): String? {
    val mate = week.mate ?: return null
    if (week.chest != QuestChestState.LOCKED || week.me + mate.xp < week.goal) return null
    return if (mate.xp > 0) "" else mate.person.name
}

@Composable
internal fun questName(person: QuestPerson): String = person.name.ifBlank { stringResource(R.string.rating_unnamed) }

/* ---------- parts of the page ---------- */

/** A friend asks: both people, the goal it would start with, and the two answers. */
@Composable
internal fun QuestAsks(invite: QuestInvite, enabled: Boolean, onAnswer: (Boolean) -> Unit) {
    Column(Modifier.fillMaxWidth().testTag(QUEST_ASKS_TAG)) {
        Text(
            stringResource(R.string.hsk_course_quests_friend_calls).replace("{name}", questName(invite.person)),
            fontSize = 17.5.sp, lineHeight = 23.sp, fontWeight = FontWeight.SemiBold, color = PompColors.Ink,
        )
        Text(
            stringResource(R.string.hsk_course_quests_friend_till).replace("{n}", "${invite.goal}"),
            fontSize = 15.sp, lineHeight = 20.sp, fontWeight = FontWeight.Medium, color = PompColors.InkSecondary,
            modifier = Modifier.padding(top = 3.dp),
        )
        Row(Modifier.fillMaxWidth().padding(top = 14.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            QuestButton(stringResource(R.string.hsk_course_friends_decline), { onAnswer(false) }, Modifier.weight(1f), primary = false, enabled = enabled)
            QuestButton(stringResource(R.string.hsk_course_friends_accept), { onAnswer(true) }, Modifier.weight(1f), enabled = enabled)
        }
    }
}

/** The question that has no answer yet, and the way to take it back. */
@Composable
internal fun QuestWaits(person: QuestPerson, enabled: Boolean, onCancel: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(top = 14.dp).border(2.dp, PompColors.Divider, RoundedCornerShape(14.dp))
            .padding(start = 12.dp, end = 2.dp, top = 2.dp, bottom = 2.dp).testTag(QUEST_WAITS_TAG),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(Icons.Filled.Schedule, contentDescription = null, tint = PompColors.InkSecondary, modifier = Modifier.size(20.dp))
        Text(
            stringResource(R.string.hsk_course_quests_friend_waits).replace("{name}", questName(person)),
            fontSize = 15.sp, lineHeight = 20.sp, color = PompColors.InkSecondary, modifier = Modifier.weight(1f),
        )
        IconButton(onClick = onCancel, enabled = enabled, modifier = Modifier.size(48.dp)) {
            Icon(Icons.Filled.Close, stringResource(R.string.hsk_course_quests_friend_cancel), tint = PompColors.InkSecondary)
        }
    }
}

/** ALR-39: a lesson today, twice the XP for the first lesson of tomorrow. [time] is shown while it runs out. */
@Composable
internal fun DoubleXpRow(state: QuestDouble, time: @Composable () -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(top = 22.dp).background(PompColors.GoldSoft, RoundedCornerShape(16.dp))
            .padding(horizontal = 14.dp, vertical = 12.dp).semantics(mergeDescendants = true) {}.testTag(QUEST_DOUBLE_TAG),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        val shape = RoundedCornerShape(14.dp)
        Box(
            Modifier.size(44.dp).then(
                if (state == QuestDouble.EARN) Modifier.border(2.dp, PompColors.Gold, shape) else Modifier.background(DoubleGold, shape)),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                "2×", fontSize = steady(17), fontWeight = FontWeight.ExtraBold, maxLines = 1,
                color = if (state == QuestDouble.EARN) PompColors.GoldInk else DoubleInk, modifier = Modifier.clearAndSetSemantics {},
            )
        }
        Text(
            stringResource(
                when (state) {
                    QuestDouble.EARN -> R.string.hsk_course_quests_double_earn
                    QuestDouble.LOCKED -> R.string.hsk_course_quests_double_locked
                    QuestDouble.READY -> R.string.hsk_course_quests_double_ready
                },
            ),
            fontSize = 15.sp, lineHeight = 20.sp, fontWeight = FontWeight.SemiBold, color = PompColors.Ink, modifier = Modifier.weight(1f),
        )
        if (state == QuestDouble.READY) time()
    }
}

/** The mark of the doubled lesson on its step of the plan card. */
@Composable
internal fun DoubleXpMark(modifier: Modifier) {
    Box(modifier.background(DoubleGold, RoundedCornerShape(10.dp)).padding(horizontal = 5.dp, vertical = 1.dp)) {
        Text(
            "2×", fontSize = steady(11), lineHeight = steady(15), fontWeight = FontWeight.ExtraBold, color = DoubleInk, maxLines = 1,
            modifier = Modifier.clearAndSetSemantics {},
        )
    }
}

/** The page's button with its lower edge; the quiet one is for "no" and for a reminder. */
@Composable
internal fun QuestButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    primary: Boolean = true,
    enabled: Boolean = true,
    art: (@Composable () -> Unit)? = null,
) {
    val shape = RoundedCornerShape(14.dp)
    val fill = if (primary) PompColors.Cinnabar else PompColors.PaperRaised
    Box(modifier.fillMaxWidth()) {
        Box(
            Modifier.matchParentSize().padding(top = 4.dp)
                .background(if (primary) lerp(fill, Color.Black, .22f) else PompColors.Divider, shape),
        )
        Row(
            Modifier.fillMaxWidth().padding(bottom = 4.dp).clip(shape).background(fill)
                .then(if (primary) Modifier else Modifier.border(2.dp, PompColors.Divider, shape))
                .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
                .heightIn(min = 52.dp).padding(horizontal = 10.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            art?.invoke()
            Text(
                text, fontSize = 16.sp, lineHeight = 20.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center,
                color = if (primary) PompColors.OnCinnabar else PompColors.Ink, modifier = Modifier.weight(1f, fill = false),
            )
        }
    }
}

/* ---------- sheets ---------- */

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun QuestFriendSheet(sheet: QuestSheet, sending: Boolean, myAvatarKey: String, actions: QuestFriendActions) {
    AssistantModalBottomSheet(
        onDismissRequest = actions::closeQuestSheet,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = PompColors.Paper,
        showAssistant = false,
    ) {
        Column(
            Modifier.fillMaxWidth().navigationBarsPadding().verticalScroll(rememberScrollState())
                .padding(start = 20.dp, end = 20.dp, bottom = 20.dp).testTag(QUEST_SHEET_TAG),
        ) {
            when (sheet) {
                is QuestSheet.Partners -> PartnersSheet(sheet.people, sending, actions::offer)
                QuestSheet.Reminder -> ReminderSheet(sending, myAvatarKey, onSend = actions::remind, onLater = actions::closeQuestSheet)
            }
        }
    }
}

@Composable
private fun QuestSheetTitle(@StringRes text: Int) {
    Text(
        stringResource(text), fontSize = 19.sp, lineHeight = 24.sp, fontWeight = FontWeight.Bold, color = PompColors.Ink,
        textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth().padding(top = 4.dp, bottom = 14.dp).semantics { heading() },
    )
}

@Composable
internal fun PartnersSheet(people: List<QuestPerson>?, sending: Boolean, onOffer: (QuestPerson) -> Unit) {
    val cues = rememberHskCues()
    var picked by remember(people) { mutableStateOf(people?.firstOrNull()) }
    QuestSheetTitle(R.string.hsk_course_quests_friend_who)
    if (people == null) {
        repeat(2) { HskSkeletonBlock(Modifier.fillMaxWidth().padding(vertical = 6.dp).height(48.dp)) }
        return
    }
    Column(Modifier.selectableGroup()) {
        people.forEachIndexed { index, person ->
            if (index > 0) HorizontalDivider(color = PompColors.Divider)
            val on = person == picked
            Row(
                Modifier.fillMaxWidth().heightIn(min = 60.dp)
                    .selectable(selected = on, role = Role.RadioButton) { picked = person; cues.tick() }
                    .padding(vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(11.dp),
            ) {
                Box(Modifier.clearAndSetSemantics {}) { InitialsAvatar("", person.avatarKey) }
                Column(Modifier.weight(1f)) {
                    Text(questName(person), fontSize = 16.sp, lineHeight = 21.sp, color = PompColors.Ink, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    Row(horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                        if (person.streak > 0) PersonFact("${person.streak}", PompColors.FlameInk) {
                            Icon(Icons.Filled.LocalFireDepartment, contentDescription = null, tint = PompColors.FlameInk, modifier = Modifier.size(15.dp))
                        }
                        if (person.studiedToday) StudiedToday()
                    }
                }
                Box(
                    Modifier.size(26.dp).then(
                        if (on) Modifier.background(PompColors.Cinnabar, CircleShape) else Modifier.border(2.dp, PompColors.InkDisabled, CircleShape)),
                    contentAlignment = Alignment.Center,
                ) {
                    if (on) Icon(Icons.Filled.Check, contentDescription = null, tint = PompColors.OnCinnabar, modifier = Modifier.size(17.dp))
                }
            }
        }
    }
    QuestButton(stringResource(R.string.hsk_course_quests_friend_offer), { picked?.let(onOffer) }, Modifier.padding(top = 16.dp), enabled = !sending && picked != null)
}

@Composable
internal fun StudiedToday() = PersonFact(stringResource(R.string.hsk_course_friends_studied_today), PompColors.JadeInk) {
    Icon(Icons.Filled.Check, contentDescription = null, tint = PompColors.JadeInk, modifier = Modifier.size(15.dp))
}

@Composable
private fun PersonFact(text: String, color: Color, icon: @Composable () -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(3.dp)) {
        icon()
        Text(text, fontSize = 13.5.sp, lineHeight = 17.sp, fontWeight = FontWeight.SemiBold, color = color)
    }
}

@Composable
internal fun ReminderSheet(sending: Boolean, myAvatarKey: String, onSend: (QuestLine) -> Unit, onLater: () -> Unit) {
    val cues = rememberHskCues()
    var said by remember { mutableStateOf(QuestLine.GO) }
    QuestSheetTitle(R.string.hsk_course_quests_nudge_title)
    Row(Modifier.fillMaxWidth().padding(top = 6.dp, bottom = 22.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(
            Modifier.weight(1f).heightIn(min = 90.dp).background(PompColors.PaperRaised, RoundedCornerShape(18.dp))
                .border(2.dp, PompColors.Divider, RoundedCornerShape(18.dp)).padding(horizontal = 13.dp, vertical = 10.dp)
                .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(13.dp),
        ) {
            QuestLineArt(said, Modifier.size(46.dp))
            Column {
                Text(said.hanzi, fontSize = 20.sp, lineHeight = 25.sp, fontWeight = FontWeight.SemiBold, color = PompColors.Ink)
                Text(said.pinyin, fontSize = 13.5.sp, lineHeight = 17.sp, color = PompColors.InkSecondary)
                Text(stringResource(said.meaning), fontSize = 14.5.sp, lineHeight = 19.sp, color = PompColors.Ink)
            }
        }
        QuestAvatar(myAvatarKey, 74.dp, QuestMe)
    }
    Row(Modifier.fillMaxWidth().selectableGroup().padding(bottom = 22.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        QuestLine.entries.forEach { line ->
            val on = line == said
            val name = "${line.hanzi} ${stringResource(line.meaning)}"
            val shape = RoundedCornerShape(16.dp)
            Box(
                Modifier.weight(1f).aspectRatio(1f).clip(shape).background(if (on) PompColors.CinnabarSoft else PompColors.PaperRaised)
                    .border(2.dp, if (on) PompColors.Cinnabar else PompColors.Divider, shape)
                    .selectable(selected = on, role = Role.RadioButton) { said = line; cues.tick() }
                    .semantics { contentDescription = name }.padding(11.dp),
            ) { QuestLineArt(line, Modifier.fillMaxSize()) }
        }
    }
    QuestButton(stringResource(R.string.hsk_course_quests_nudge_send), { onSend(said) }, enabled = !sending)
    Text(
        stringResource(R.string.hsk_course_quests_nudge_later), fontSize = 15.sp, fontWeight = FontWeight.SemiBold, color = PompColors.CinnabarDark,
        textAlign = TextAlign.Center,
        modifier = Modifier.fillMaxWidth().padding(top = 6.dp).clickable(role = Role.Button, onClick = onLater).heightIn(min = 48.dp).padding(vertical = 13.dp),
    )
}

/* ---------- the start ---------- */

/** The learner's or the friend's own picture on their colour of the shared week. */
@Composable
internal fun QuestAvatar(avatarKey: String, size: Dp, tone: Color, modifier: Modifier = Modifier) {
    Box(
        modifier.size(size).background(PompColors.PaperRaised, CircleShape).padding(3.dp).background(tone.copy(alpha = .34f), CircleShape)
            .clearAndSetSemantics {},
        contentAlignment = Alignment.Center,
    ) { Image(painterResource(ratingAvatarDrawable(avatarKey)), contentDescription = null, modifier = Modifier.size(size * .74f)) }
}

/** The two by their chest. */
@Composable
internal fun QuestPair(friend: QuestPerson, myAvatarKey: String, ink: Color, modifier: Modifier = Modifier) {
    Row(modifier.widthIn(max = 290.dp).fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        listOf(
            Triple(myAvatarKey, QuestMe, stringResource(R.string.hsk_course_you)),
            Triple(friend.avatarKey, QuestMate, questName(friend)),
        ).forEach { (key, tone, name) ->
            Column(Modifier.widthIn(max = 120.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                QuestAvatar(key, 88.dp, tone)
                Text(
                    name, fontSize = 17.sp, lineHeight = 22.sp, fontWeight = FontWeight.Bold, color = ink, textAlign = TextAlign.Center,
                    maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 6.dp),
                )
            }
        }
    }
}

/** The shared week has begun: a quiet page, not a prize. */
@Composable
internal fun QuestBeganDialog(friend: QuestPerson, myAvatarKey: String, onContinue: () -> Unit) {
    Dialog(
        onDismissRequest = onContinue,
        properties = DialogProperties(dismissOnClickOutside = false, usePlatformDefaultWidth = false, decorFitsSystemWindows = false),
    ) {
        FullScreenDialogInsets()
        QuestBeganScreen(friend, myAvatarKey, onContinue)
    }
}

@Composable
internal fun QuestBeganScreen(friend: QuestPerson, myAvatarKey: String, onContinue: () -> Unit) {
    val cues = rememberHskCues()
    LaunchedEffect(friend.ref) { cues.play(HskMoment.FRIENDS) }
    Column(
        Modifier.fillMaxSize().background(PompColors.Paper).statusBarsPadding().navigationBarsPadding().padding(horizontal = 16.dp).testTag(QUEST_BEGAN_TAG),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Column(
            Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(vertical = 24.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(
                stringResource(R.string.hsk_course_quests_friend_began), fontSize = 28.sp, lineHeight = 34.sp, fontWeight = FontWeight.Bold,
                color = if (PompColors.IsDark) Color(0xFFF4C95D) else PompColors.CinnabarDark, textAlign = TextAlign.Center,
                modifier = Modifier.widthIn(max = 300.dp).semantics { heading() },
            )
            Spacer(Modifier.height(42.dp))
            Box(contentAlignment = Alignment.TopCenter) {
                QuestChestArt(Modifier.size(240.dp, 198.dp), friend = true)
                QuestPair(friend, myAvatarKey, PompColors.Ink, Modifier.padding(top = 150.dp))
            }
        }
        QuestButton(stringResource(R.string.hsk_course_quests_friend_see), onContinue, Modifier.widthIn(max = 480.dp).padding(bottom = 18.dp))
    }
}

private val DoubleGold = Color(0xFFF4C95D)
private val DoubleInk = Color(0xFF3A2C08)
