package com.pomp.hskai.feature.moments

import android.content.res.Resources
import androidx.activity.compose.BackHandler
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.data.api.YearReviewDto
import com.pomp.hskai.feature.onboarding.LiPanda
import com.pomp.hskai.feature.onboarding.LiPandaPose
import kotlinx.coroutines.delay

/* The web's card colours (`YEAR_BG`), white text, gold numbers. */
private val YearBg = mapOf(
    YearCard.INTRO to Color(0xFF1453A3), YearCard.DAYS to Color(0xFF0F7D8C), YearCard.LESSONS to Color(0xFF3C7A00),
    YearCard.XP to Color(0xFFB35C00), YearCard.WORDS to Color(0xFF7B3FB5), YearCard.STREAK to Color(0xFFC2410C),
    YearCard.LEVEL to Color(0xFF1D4ED8), YearCard.REVEAL to Color(0xFF131F24), YearCard.PERSONA to Color(0xFF7C2D92),
    YearCard.SHARE to Color(0xFF131F24),
)
private val YearGold = Color(0xFFFFE16B)
private val YearInk = Color(0xFFF1F7FB)
private val YearSoft = Color(0xFFDCE6EC)

private val YearPose = mapOf(
    YearCard.INTRO to LiPandaPose.Wave, YearCard.DAYS to LiPandaPose.Read, YearCard.LESSONS to LiPandaPose.Write,
    YearCard.XP to LiPandaPose.Cheer, YearCard.WORDS to LiPandaPose.Read, YearCard.STREAK to LiPandaPose.Hug,
    YearCard.LEVEL to LiPandaPose.Point, YearCard.REVEAL to LiPandaPose.Think, YearCard.PERSONA to LiPandaPose.Cheer,
    YearCard.SHARE to LiPandaPose.Wave,
)

/** The panda's line for a card, in the device language; empty for the persona card. */
internal fun yearLine(resources: Resources, story: YearStory): String {
    val n = story.number
    return when (story.card) {
        // RU plan copy names no year, so the year goes in as a token, not a format slot.
        YearCard.INTRO -> resources.getString(R.string.moments_year_intro).replace("{year}", n.toString())
        YearCard.DAYS -> resources.getQuantityString(R.plurals.moments_year_days, n, n)
        YearCard.LESSONS -> resources.getQuantityString(R.plurals.moments_year_lessons, n, n)
        YearCard.XP -> resources.getString(R.string.moments_year_xp, n)
        YearCard.WORDS -> resources.getQuantityString(R.plurals.moments_year_words, n, n)
        YearCard.STREAK -> resources.getQuantityString(R.plurals.moments_year_streak, n, n)
        YearCard.LEVEL -> resources.getString(R.string.moments_year_level, story.text.orEmpty())
        YearCard.REVEAL -> resources.getString(R.string.moments_year_reveal)
        YearCard.PERSONA -> ""
        YearCard.SHARE -> resources.getString(R.string.moments_year_share)
    }
}

/** The big highlighted value: the number, the level label or the persona's name. */
internal fun yearBig(resources: Resources, story: YearStory): String = when (story.card) {
    YearCard.REVEAL, YearCard.SHARE -> ""
    YearCard.LEVEL -> story.text.orEmpty()
    YearCard.PERSONA -> when (story.text) {
        "lessons" -> resources.getString(R.string.moments_year_persona_lessons)
        "practice" -> resources.getString(R.string.moments_year_persona_practice)
        "voice" -> resources.getString(R.string.moments_year_persona_voice)
        "streak" -> resources.getString(R.string.moments_year_persona_streak)
        else -> ""
    }
    else -> story.number.toString()
}

/** A share-card tile's label, in the count's plural form. */
internal fun yearTileLabel(resources: Resources, story: YearStory): String {
    val n = story.number
    return when (story.card) {
        YearCard.DAYS -> resources.getQuantityString(R.plurals.moments_year_tile_days, n)
        YearCard.LESSONS -> resources.getQuantityString(R.plurals.moments_year_tile_lessons, n)
        YearCard.WORDS -> resources.getQuantityString(R.plurals.moments_year_tile_words, n)
        YearCard.STREAK -> resources.getQuantityString(R.plurals.moments_year_tile_streak, n)
        else -> resources.getString(R.string.moments_year_tile_xp)
    }
}

/** What a card shares: its own line, the tiles for the summary cards, the persona's name. */
internal fun yearShareText(resources: Resources, review: YearReviewDto, story: YearStory): String {
    val line = when (story.card) {
        YearCard.SHARE, YearCard.REVEAL -> YearReviewPlan.tiles(review)
            .joinToString(" · ") { "${it.number} ${yearTileLabel(resources, it)}" }
        YearCard.PERSONA -> yearBig(resources, story)
        else -> yearLine(resources, story)
    }
    return resources.getString(R.string.moments_year_share_text, review.year, line)
}

/**
 * ALR-19: the year in review as full-screen story cards, as on the web: a
 * «N / T» pager, tap or swipe to the next card (swipe right goes back), a
 * share button on every card, a reveal card opened by a swipe up, then the
 * persona and the share card with four tiles. [report] sends `shown`,
 * `share`, `close` and `done` with the card they came from.
 */
@Composable
internal fun YearReviewScreen(
    review: YearReviewDto,
    report: (action: String, card: String) -> Unit,
    onDone: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val resources = LocalContext.current.resources
    val cards = remember(review) { YearReviewPlan.cards(review) }
    StoryCardsScreen(
        key = review.key,
        cards = cards,
        big = { yearBig(resources, it) },
        line = { yearLine(resources, it) },
        tiles = YearReviewPlan.tiles(review),
        shareText = { yearShareText(resources, review, it) },
        report = report,
        onDone = onDone,
        tag = "year-review",
        modifier = modifier,
    )
}

/**
 * The story-card pager shared by the year in review (ALR-19) and the week's
 * and the month's recap (ALR-20), so both look and behave the same as the
 * web's `yearShow`. [big], [line] and [shareText] give each card's words;
 * a card with [YearStory.text] shows its big value as a word, not a number.
 */
@Composable
internal fun StoryCardsScreen(
    key: String,
    cards: List<YearStory>,
    big: (YearStory) -> String,
    line: (YearStory) -> String,
    tiles: List<YearStory>,
    shareText: (YearStory) -> String,
    report: (action: String, card: String) -> Unit,
    onDone: () -> Unit,
    tag: String,
    modifier: Modifier = Modifier,
) {
    if (cards.isEmpty()) {
        LaunchedEffect(key) { onDone() }
        return
    }
    val context = LocalContext.current
    val resources = context.resources
    val shareUrl = StreakMoments.shareUrl(LocalStreakMoments.current?.botUsername)
    var index by remember(key) { mutableIntStateOf(0) }
    var finished by remember(key) { mutableStateOf(false) }
    val story = cards[index]
    val last = index == cards.lastIndex

    fun finish(action: String) {
        if (finished) return
        finished = true
        report(action, cards[index].card.wire)
        onDone()
    }
    fun step(delta: Int) {
        val next = index + delta
        when {
            finished || next < 0 -> Unit
            next > cards.lastIndex -> finish("done")
            else -> index = next
        }
    }

    LaunchedEffect(key) {
        MomentLedger.mark(key)
        report("shown", YearCard.INTRO.wire)
    }
    BackHandler { finish("close") }

    val background by animateColorAsState(YearBg[story.card] ?: Color(0xFF131F24), tween(350), label = "year-bg")
    val swipePx = with(LocalDensity.current) { StreakMoments.SWIPE_DP.dp.toPx() }

    Column(
        modifier = modifier
            .fillMaxSize()
            .background(background)
            .systemBarsPadding()
            .padding(horizontal = 20.dp, vertical = 12.dp)
            .testTag(tag),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().widthIn(max = 380.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(modifier = Modifier.weight(1f), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                cards.indices.forEach { i ->
                    Box(
                        modifier = Modifier
                            .weight(1f)
                            .height(4.dp)
                            .background(if (i <= index) Color.White else Color.White.copy(alpha = 0.3f), RoundedCornerShape(2.dp)),
                    )
                }
            }
            Text(
                text = stringResource(R.string.moments_year_page, index + 1, cards.size),
                color = Color.White.copy(alpha = 0.85f),
                fontSize = 13.sp,
                fontWeight = FontWeight.ExtraBold,
                modifier = Modifier.testTag("$tag-page"),
            )
            IconButton(
                onClick = { finish("close") },
                modifier = Modifier.size(36.dp).background(Color.Black.copy(alpha = 0.18f), CircleShape),
            ) {
                Icon(Icons.Filled.Close, contentDescription = stringResource(R.string.moments_year_close), tint = Color.White)
            }
        }

        // The card: a tap or a swipe moves on; a swipe right goes back.
        Column(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null) { step(1) }
                .pointerInput(index) {
                    var total = Offset.Zero
                    detectDragGestures(
                        onDragStart = { total = Offset.Zero },
                        onDrag = { change, amount -> change.consume(); total += amount },
                        onDragEnd = {
                            val (dx, dy) = total
                            when {
                                dx >= swipePx && kotlin.math.abs(dx) > kotlin.math.abs(dy) -> step(-1)
                                kotlin.math.abs(dx) >= swipePx || kotlin.math.abs(dy) >= swipePx -> step(1)
                            }
                        },
                    )
                },
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            val bigText = big(story)
            Spacer(Modifier.height(30.dp))
            if (bigText.isNotEmpty()) {
                val word = story.text != null
                Text(
                    text = bigText,
                    color = if (word) Color.White else YearGold,
                    fontSize = if (word) 40.sp else 72.sp,
                    lineHeight = if (word) 46.sp else 76.sp,
                    fontWeight = FontWeight.Black,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.widthIn(max = 360.dp).testTag("$tag-big"),
                )
            }
            val lineText = line(story)
            if (lineText.isNotEmpty()) {
                Spacer(Modifier.height(20.dp))
                TypedBubble(text = lineText, key = "$key:${story.card.wire}", tag = "$tag-line")
            }
            Spacer(Modifier.height(20.dp))
            LiPanda(YearPose[story.card] ?: LiPandaPose.Wave, Modifier.size(width = 150.dp, height = 158.dp))
            if (story.card == YearCard.REVEAL) {
                Spacer(Modifier.height(16.dp))
                Text(stringResource(R.string.moments_swipe), color = YearInk, fontSize = 19.sp, fontWeight = FontWeight.ExtraBold)
                Icon(Icons.Filled.KeyboardArrowUp, contentDescription = null, tint = Color(0xFFFFC800), modifier = Modifier.size(30.dp))
            }
            if (story.card == YearCard.SHARE) {
                Spacer(Modifier.height(20.dp))
                YearTiles(resources, tiles)
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth().widthIn(max = 420.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            IconButton(
                onClick = {
                    report("share", story.card.wire)
                    shareMoment(context, shareText(story), shareUrl)
                },
                modifier = Modifier
                    .size(width = 56.dp, height = 52.dp)
                    .border(2.dp, Color.White.copy(alpha = 0.35f), RoundedCornerShape(16.dp)),
            ) {
                Icon(Icons.Filled.Share, contentDescription = stringResource(R.string.moments_share), tint = YearSoft)
            }
            if (story.card != YearCard.REVEAL) {
                HskPrimaryButton(
                    text = stringResource(if (index == 0) R.string.moments_year_start else R.string.moments_year_next),
                    onClick = { if (last) finish("done") else step(1) },
                    modifier = Modifier.weight(1f),
                )
            }
        }
    }
}

@Composable
private fun TypedBubble(text: String, key: String, tag: String) {
    var shown by remember(key) { mutableIntStateOf(0) }
    LaunchedEffect(key) {
        shown = 0
        while (shown < text.length) {
            delay(StreakMoments.TYPE_MS)
            shown += 1
        }
    }
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .widthIn(max = 350.dp)
            .heightIn(min = 48.dp)
            .background(Color.Black.copy(alpha = 0.22f), RoundedCornerShape(16.dp))
            .border(2.dp, Color.White.copy(alpha = 0.35f), RoundedCornerShape(16.dp))
            .padding(horizontal = 16.dp, vertical = 12.dp)
            .semantics { liveRegion = LiveRegionMode.Polite },
    ) {
        // The full line keeps the bubble's size while it is typed out.
        Text(text = text, color = Color.Transparent, fontSize = 16.sp, lineHeight = 22.sp)
        Text(text = text.take(shown), color = YearInk, fontSize = 16.sp, lineHeight = 22.sp, modifier = Modifier.testTag(tag))
    }
}

@Composable
private fun YearTiles(resources: Resources, tiles: List<YearStory>) {
    Column(modifier = Modifier.widthIn(max = 340.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        tiles.chunked(2).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                row.forEach { tile ->
                    Column(
                        modifier = Modifier
                            .width(165.dp)
                            .background(Color.White.copy(alpha = 0.1f), RoundedCornerShape(16.dp))
                            .border(2.dp, Color.White.copy(alpha = 0.18f), RoundedCornerShape(16.dp))
                            .padding(vertical = 12.dp, horizontal = 10.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                    ) {
                        Text(tile.number.toString(), color = YearGold, fontSize = 28.sp, fontWeight = FontWeight.Black)
                        Text(yearTileLabel(resources, tile), color = YearSoft, fontSize = 14.sp, fontWeight = FontWeight.Bold)
                    }
                }
            }
        }
    }
}
