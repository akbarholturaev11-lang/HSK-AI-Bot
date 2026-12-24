package com.pomp.hskai.feature.moments

import android.content.ClipData
import android.content.Context
import android.content.Intent
import android.content.res.Resources
import android.graphics.Bitmap
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.EnterTransition
import androidx.compose.animation.ExitTransition
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectVerticalDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowDownward
import androidx.compose.material.icons.filled.Close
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
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.rememberGraphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.FileProvider
import com.pomp.hskai.R
import com.pomp.hskai.data.api.CourseMomentDto
import com.pomp.hskai.core.design.components.PandaCompanion
import com.pomp.hskai.core.design.components.PandaScene
import com.pomp.hskai.core.design.components.hskMotionOff
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.util.Locale
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/** A story's period: the reviewed year, or the month (0 = January) of the recap. */
internal enum class StoryKind { YEAR, MONTH }

internal data class StoryPeriod(val kind: StoryKind, val year: Int, val month: Int = 0)

/** One card's colours: [top] fades through [mid] to white; [deep] and [ped] draw the pedestal. */
internal data class StoryPal(val top: Color, val mid: Color, val deep: Color, val ped: Color, val ink: Color, val soft: Color)

/**
 * ALR-30 (owner 2026-12-15): colours chosen by meaning, the same as the web's
 * `ST_PAL`/`ST_CARD`. Growth is green, steadiness ice, reward gold, energy
 * flame, knowledge violet, mastery indigo, suspense night; never a red
 * background (red reads as danger and is the brand button's own colour).
 * The Panda is the canonical model in a pose of its own per card.
 */
internal object StoryLook {
    val BLUE = StoryPal(Color(0xFF2E86C1), Color(0xFFBCDCF1), Color(0xFF1F6596), Color(0xFF4E9FD4), Color(0xFF1D5F8C), Color(0xFFE8F2FA))
    val JADE = StoryPal(Color(0xFF2FA06A), Color(0xFFBFE6CF), Color(0xFF1F7A4E), Color(0xFF4DB883), Color(0xFF175B3A), Color(0xFFE3F4EA))
    val ICE = StoryPal(Color(0xFF3FA9E0), Color(0xFFCBE9F8), Color(0xFF2380B3), Color(0xFF6CC2EC), Color(0xFF1D5F8C), Color(0xFFE6F5FD))
    val GOLD = StoryPal(Color(0xFFE9A916), Color(0xFFF7E2A4), Color(0xFFB98207), Color(0xFFF2C03F), Color(0xFF725000), Color(0xFFFAF0D3))
    val FLAME = StoryPal(Color(0xFFFF9600), Color(0xFFFFD6A0), Color(0xFFC96F00), Color(0xFFFFAB33), Color(0xFF873800), Color(0xFFFFEFD6))
    val VIOLET = StoryPal(Color(0xFF7C5CD6), Color(0xFFDAD0F6), Color(0xFF5A3FB0), Color(0xFF9479E2), Color(0xFF4A3295), Color(0xFFEFEAFC))
    val INDIGO = StoryPal(Color(0xFF4357C8), Color(0xFFCBD2F4), Color(0xFF2E3D99), Color(0xFF6676D6), Color(0xFF2E3D99), Color(0xFFECEFFC))
    val NIGHT = StoryPal(Color(0xFF1B3A78), Color(0xFF2B56A8), Color(0xFF10285A), Color(0xFF3E6BC4), Color(0xFF1B3A78), Color(0xFFE8F2FA))

    fun pal(story: YearStory): StoryPal = when (story.card) {
        YearCard.INTRO, YearCard.SHARE -> BLUE
        YearCard.DAYS -> ICE
        YearCard.LESSONS -> JADE
        YearCard.XP -> GOLD
        YearCard.WORDS -> VIOLET
        YearCard.STREAK -> FLAME
        YearCard.LEVEL -> INDIGO
        YearCard.REVEAL -> NIGHT
        YearCard.PERSONA -> when (story.text) {
            "practice", "streak" -> FLAME
            "voice" -> VIOLET
            else -> JADE
        }
    }

    fun scene(card: YearCard): PandaScene = when (card) {
        YearCard.INTRO -> PandaScene.Wave
        YearCard.DAYS -> PandaScene.Read
        YearCard.LESSONS -> PandaScene.Write
        YearCard.XP -> PandaScene.Gift
        YearCard.WORDS -> PandaScene.Point
        YearCard.STREAK, YearCard.PERSONA -> PandaScene.Celebration
        YearCard.LEVEL -> PandaScene.Cheer
        YearCard.REVEAL -> PandaScene.Thinking
        YearCard.SHARE -> PandaScene.Celebration
    }

    /** The share image of an intro, reveal or summary card is the summary's. */
    fun shareStory(story: YearStory): YearStory =
        if (story.card == YearCard.INTRO || story.card == YearCard.REVEAL) YearStory(YearCard.SHARE) else story
}

/** The words of a card, in the device language. `[..]` marks the highlighted figure. */
internal object StoryText {
    fun group(n: Int): String = String.format(Locale.US, "%,d", n).replace(',', ' ')

    fun period(r: Resources, p: StoryPeriod): String = when (p.kind) {
        StoryKind.YEAR -> r.getString(R.string.moments_story_period_year)
        StoryKind.MONTH -> r.getString(R.string.moments_story_period_month, r.getStringArray(R.array.moments_story_months_in)[p.month])
    }

    fun tag(r: Resources, p: StoryPeriod): String = when (p.kind) {
        StoryKind.YEAR -> r.getString(R.string.moments_story_tag_year, p.year.toString())
        StoryKind.MONTH -> r.getString(R.string.moments_story_tag_month, r.getStringArray(R.array.moments_story_months_tag)[p.month])
    }

    fun persona(r: Resources, key: String?): String = when (key) {
        "lessons" -> r.getString(R.string.moments_year_persona_lessons)
        "practice" -> r.getString(R.string.moments_year_persona_practice)
        "voice" -> r.getString(R.string.moments_year_persona_voice)
        "streak" -> r.getString(R.string.moments_year_persona_streak)
        else -> ""
    }

    /** The big value: the year or the month on the intro, the level, the persona. */
    fun big(r: Resources, p: StoryPeriod, story: YearStory): String = when (story.card) {
        YearCard.INTRO -> if (p.kind == StoryKind.YEAR) p.year.toString() else r.getStringArray(R.array.moments_story_months)[p.month]
        YearCard.PERSONA -> persona(r, story.text)
        else -> ""
    }

    fun line(r: Resources, p: StoryPeriod, story: YearStory): String {
        val n = story.number
        val at = period(r, p)
        return when (story.card) {
            YearCard.INTRO -> r.getString(if (p.kind == StoryKind.YEAR) R.string.moments_story_intro_year else R.string.moments_story_intro_month)
            YearCard.DAYS -> r.getQuantityString(R.plurals.moments_story_days, n, at, group(n))
            YearCard.LESSONS -> r.getQuantityString(R.plurals.moments_story_lessons, n, at, group(n))
            YearCard.XP -> r.getString(R.string.moments_story_xp, at, group(n))
            YearCard.WORDS -> r.getQuantityString(R.plurals.moments_story_words, n, at, group(n))
            YearCard.STREAK -> r.getQuantityString(R.plurals.moments_story_streak, n, group(n))
            YearCard.LEVEL -> r.getString(R.string.moments_story_level, story.text.orEmpty())
            YearCard.REVEAL -> r.getString(R.string.moments_story_reveal)
            YearCard.PERSONA -> r.getString(R.string.moments_story_persona_label)
            YearCard.SHARE -> r.getString(if (p.kind == StoryKind.YEAR) R.string.moments_story_summary_year else R.string.moments_story_summary_month)
        }
    }

    fun quip(r: Resources, story: YearStory): String? = when (story.card) {
        YearCard.DAYS -> r.getString(R.string.moments_story_quip_days)
        YearCard.LESSONS -> r.getString(R.string.moments_story_quip_lessons)
        YearCard.XP -> r.getString(R.string.moments_story_quip_xp)
        YearCard.WORDS -> r.getString(R.string.moments_story_quip_words)
        YearCard.STREAK -> r.getString(R.string.moments_story_quip_streak)
        YearCard.LEVEL -> r.getString(R.string.moments_story_quip_level)
        else -> null
    }

    /** The first-person line printed on the share image. */
    fun shareLine(r: Resources, p: StoryPeriod, story: YearStory, days: Int): String {
        val n = story.number
        val at = period(r, p)
        return when (story.card) {
            YearCard.LESSONS -> r.getQuantityString(R.plurals.moments_story_share_lessons, n, at, group(n))
            YearCard.XP -> r.getString(R.string.moments_story_share_xp, at, group(n))
            YearCard.WORDS -> r.getQuantityString(R.plurals.moments_story_share_words, n, at, group(n))
            YearCard.STREAK -> r.getQuantityString(R.plurals.moments_story_share_streak, n, group(n))
            YearCard.LEVEL -> r.getString(R.string.moments_story_share_level, story.text.orEmpty())
            YearCard.PERSONA -> r.getString(R.string.moments_story_share_persona, persona(r, story.text))
            YearCard.DAYS -> r.getQuantityString(R.plurals.moments_story_share_days, n, at, group(n))
            else -> if (days > 0) r.getQuantityString(R.plurals.moments_story_share_days, days, at, group(days)) else tag(r, p)
        }
    }

    fun tile(r: Resources, story: YearStory): String = when (story.card) {
        YearCard.DAYS -> r.getQuantityString(R.plurals.moments_story_tile_days, story.number)
        YearCard.LESSONS -> r.getQuantityString(R.plurals.moments_story_tile_lessons, story.number)
        YearCard.WORDS -> r.getQuantityString(R.plurals.moments_story_tile_words, story.number)
        else -> r.getString(R.string.moments_story_tile_xp)
    }

    /** The line without its markers, as read aloud. */
    fun plain(line: String): String = line.replace("[", "").replace("]", "")

    fun annotated(line: String, ink: Color): AnnotatedString = buildAnnotatedString {
        var bold = false
        val part = StringBuilder()
        fun flush() {
            if (part.isEmpty()) return
            if (bold) withStyle(SpanStyle(color = ink, fontWeight = FontWeight.ExtraBold)) { append(part.toString()) }
            else append(part.toString())
            part.clear()
        }
        line.forEach { c ->
            when (c) {
                '[' -> { flush(); bold = true }
                ']' -> { flush(); bold = false }
                else -> part.append(c)
            }
        }
        flush()
    }
}

private val SHARE_W = 360.dp
private val SHARE_H = 640.dp
private val Ink = Color(0xFF211D17)
private val InkSoft = Color(0xFF665D50)
private val Muted = Color(0xFFA89E8E)

/**
 * ALR-19/20/30: the year in review and the month's recap as story cards, as on
 * the web: hybrid cards (colour and shine on top, white below), the canonical
 * Panda centred on a pedestal and jumping into its pose, cards changed by a
 * vertical swipe (no Next button), a ready share image for every card and the
 * summary. [report] sends `shown`, `share`, `close` and `done` with the card.
 */
@Composable
internal fun StoryScreen(
    key: String,
    period: StoryPeriod,
    cards: List<YearStory>,
    tiles: List<YearStory>,
    days: Int,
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
    val scope = rememberCoroutineScope()
    val motionOff = remember(context) { hskMotionOff(context) }
    val shareUrl = StreakMoments.shareUrl(LocalStreakMoments.current?.botUsername)
    var index by remember(key) { mutableIntStateOf(0) }
    var direction by remember(key) { mutableIntStateOf(1) }
    var finished by remember(key) { mutableStateOf(false) }
    val layer = rememberGraphicsLayer()
    val swipePx = with(LocalDensity.current) { 48.dp.toPx() }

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
            else -> { direction = delta; index = next }
        }
    }
    fun share() {
        val story = cards[index]
        report("share", story.card.wire)
        val text = StoryText.shareLine(resources, period, StoryLook.shareStory(story), days)
        scope.launch {
            val shared = runCatching {
                val bitmap = layer.toImageBitmap().asAndroidBitmap()
                shareStoryImage(context, bitmap, if (shareUrl == null) text else "$text\n$shareUrl")
            }.getOrDefault(false)
            if (!shared) shareMoment(context, text, shareUrl)
        }
    }

    LaunchedEffect(key) {
        MomentLedger.mark(key)
        report("shown", YearCard.INTRO.wire)
    }
    BackHandler { finish("close") }

    Box(
        modifier = modifier
            .fillMaxSize()
            .background(Color.White)
            .testTag(tag)
            .pointerInput(key) {
                var total = 0f
                detectVerticalDragGestures(
                    onDragStart = { total = 0f },
                    onVerticalDrag = { change, amount -> change.consume(); total += amount },
                    onDragEnd = {
                        when {
                            total <= -swipePx -> step(1)
                            total >= swipePx -> step(-1)
                        }
                    },
                )
            },
    ) {
        // The current card's share image, drawn off screen and recorded for sharing.
        Box(Modifier.size(0.dp)) {
            ShareCard(
                period = period,
                story = StoryLook.shareStory(cards[index]),
                tiles = tiles,
                days = days,
                modifier = Modifier
                    .requiredSize(SHARE_W, SHARE_H)
                    .drawWithContent { layer.record { this@drawWithContent.drawContent() } },
            )
        }
        AnimatedContent(
            targetState = index,
            transitionSpec = {
                if (motionOff) EnterTransition.None togetherWith ExitTransition.None
                else (slideInVertically(tween(320)) { h -> h / 7 * direction } + fadeIn(tween(320))) togetherWith
                    (slideOutVertically(tween(220)) { h -> -h / 7 * direction } + fadeOut(tween(220)))
            },
            label = "story-card",
        ) { i ->
            StoryCard(
                key = key,
                period = period,
                story = cards[i],
                index = i,
                count = cards.size,
                tiles = tiles,
                days = days,
                motionOff = motionOff,
                tag = tag,
                onClose = { finish("close") },
                onNext = { step(1) },
                onShare = ::share,
            )
        }
    }
}

@Composable
private fun StoryCard(
    key: String,
    period: StoryPeriod,
    story: YearStory,
    index: Int,
    count: Int,
    tiles: List<YearStory>,
    days: Int,
    motionOff: Boolean,
    tag: String,
    onClose: () -> Unit,
    onNext: () -> Unit,
    onShare: () -> Unit,
) {
    val r = LocalContext.current.resources
    val pal = StoryLook.pal(story)
    val reveal = story.card == YearCard.REVEAL
    val summary = story.card == YearCard.SHARE
    BoxWithConstraints(Modifier.fillMaxSize().background(if (reveal) pal.deep else Color.White)) {
        val heroHeight = when {
            reveal -> maxHeight
            summary -> maxHeight * 0.46f
            else -> maxHeight * 0.64f
        }
        StoryHero(
            pal = pal,
            scene = if (summary) null else StoryLook.scene(story.card),
            cue = "$key:${story.card.wire}",
            motionOff = motionOff,
            toWhite = !reveal,
            modifier = Modifier.fillMaxWidth().height(heroHeight),
            pandaBottom = if (reveal) maxHeight * 0.36f else maxHeight * 0.64f * 0.04f + 24.dp,
        )
        IconButton(
            onClick = onClose,
            modifier = Modifier
                .statusBarsPadding()
                .padding(start = 14.dp, top = 10.dp)
                .size(40.dp)
                .background(Color.Black.copy(alpha = 0.16f), CircleShape),
        ) {
            Icon(Icons.Filled.Close, contentDescription = r.getString(R.string.moments_story_close), tint = Color.White)
        }
        if (summary) {
            Text(
                text = StoryText.line(r, period, story),
                color = Color.White,
                fontSize = 24.sp,
                lineHeight = 29.sp,
                fontWeight = FontWeight.Black,
                textAlign = TextAlign.Center,
                modifier = Modifier
                    .statusBarsPadding()
                    .fillMaxWidth()
                    .padding(start = 24.dp, end = 24.dp, top = 60.dp)
                    .semantics { heading() }
                    .testTag("$tag-title"),
            )
            val previewHeight = minOf(maxHeight * 0.56f, 470.dp)
            val scale = previewHeight / SHARE_H
            Box(
                modifier = Modifier
                    .align(Alignment.TopCenter)
                    .statusBarsPadding()
                    .padding(top = 126.dp)
                    .size(previewHeight * (9f / 16f), previewHeight)
                    .clip(RoundedCornerShape(20.dp))
                    .testTag("$tag-preview"),
                contentAlignment = Alignment.Center,
            ) {
                ShareCard(
                    period = period,
                    story = story,
                    tiles = tiles,
                    days = days,
                    modifier = Modifier.requiredSize(SHARE_W, SHARE_H).graphicsLayer { scaleX = scale; scaleY = scale },
                )
            }
        } else {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .offset(y = if (reveal) maxHeight * 0.7f else maxHeight * 0.62f)
                    .padding(horizontal = 26.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                val big = StoryText.big(r, period, story)
                val line = StoryText.line(r, period, story)
                if (story.card == YearCard.PERSONA) {
                    Text(line, color = InkSoft, fontSize = 17.sp, textAlign = TextAlign.Center)
                }
                if (big.isNotEmpty()) {
                    Text(
                        text = big,
                        color = pal.ink,
                        fontSize = if (story.card == YearCard.INTRO && period.kind == StoryKind.YEAR) 60.sp else 38.sp,
                        lineHeight = if (story.card == YearCard.INTRO && period.kind == StoryKind.YEAR) 64.sp else 44.sp,
                        fontWeight = FontWeight.Black,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.semantics { heading() }.testTag("$tag-big"),
                    )
                }
                if (story.card != YearCard.PERSONA) {
                    Spacer(Modifier.height(8.dp))
                    Text(
                        text = StoryText.annotated(line, if (reveal) Color(0xFFFFD779) else pal.ink),
                        color = if (reveal) Color.White else Ink,
                        fontSize = if (reveal) 23.sp else 21.sp,
                        lineHeight = 27.sp,
                        fontWeight = if (reveal) FontWeight.ExtraBold else FontWeight.SemiBold,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.widthIn(max = 340.dp).testTag("$tag-line"),
                    )
                }
                StoryText.quip(r, story)?.let {
                    Spacer(Modifier.height(10.dp))
                    Text(it, color = InkSoft, fontSize = 17.sp, lineHeight = 23.sp, textAlign = TextAlign.Center)
                }
            }
        }
        Column(
            modifier = Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(bottom = 14.dp, start = 24.dp, end = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            when (story.card) {
                YearCard.SHARE -> Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .widthIn(max = 420.dp)
                        .height(52.dp)
                        .background(Color(0xFFB23530), RoundedCornerShape(16.dp))
                        .padding(bottom = 4.dp)
                        .background(Color(0xFFE04A40), RoundedCornerShape(16.dp))
                        .clickable(onClick = onShare)
                        .testTag("$tag-share"),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(r.getString(R.string.moments_share).uppercase(), color = Color(0xFF160C09), fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
                }
                YearCard.INTRO, YearCard.REVEAL -> Text(
                    r.getString(R.string.moments_swipe).uppercase(),
                    color = if (reveal) Color.White else Color(0xFF2E86C1),
                    fontWeight = FontWeight.ExtraBold,
                    fontSize = 15.sp,
                    modifier = Modifier.testTag("$tag-hint"),
                )
                else -> Row(
                    modifier = Modifier
                        .border(2.dp, Color(0xFFE2DACB), RoundedCornerShape(14.dp))
                        .clip(RoundedCornerShape(14.dp))
                        .clickable(onClick = onShare)
                        .padding(horizontal = 22.dp, vertical = 11.dp)
                        .testTag("$tag-share"),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Icon(Icons.Filled.Share, contentDescription = null, tint = Color(0xFF2E86C1), modifier = Modifier.size(18.dp))
                    Text(r.getString(R.string.moments_share).uppercase(), color = Color(0xFF2E86C1), fontWeight = FontWeight.ExtraBold, fontSize = 14.sp)
                }
            }
            Row(
                modifier = Modifier.clip(RoundedCornerShape(12.dp)).clickable(onClick = onNext).padding(horizontal = 10.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Box(Modifier.size(24.dp).background(Muted, CircleShape), contentAlignment = Alignment.Center) {
                    Icon(Icons.Filled.ArrowDownward, contentDescription = r.getString(R.string.moments_swipe), tint = Color.White, modifier = Modifier.size(15.dp))
                }
                if (story.card != YearCard.INTRO) {
                    Text(
                        r.getString(R.string.moments_story_page, index + 1, count),
                        color = Muted, fontSize = 14.sp, fontWeight = FontWeight.Bold,
                        modifier = Modifier.testTag("$tag-page"),
                    )
                }
            }
        }
    }
}

/** One keyframe of the Panda's jump into its pose (the web's `stPanda`). */
internal data class Pose(val at: Float, val dy: Float, val sx: Float, val sy: Float, val alpha: Float, val rot: Float)

private val JUMP = listOf(
    Pose(0f, 48f, 0.92f, 0.82f, 0f, 0f), Pose(0.16f, 8f, 1.07f, 0.86f, 1f, 0f), Pose(0.40f, -66f, 0.95f, 1.07f, 1f, -3f),
    Pose(0.66f, 0f, 1.09f, 0.89f, 1f, 0f), Pose(0.82f, -6f, 0.98f, 1.03f, 1f, 0f), Pose(1f, 0f, 1f, 1f, 1f, 0f),
)

internal fun pose(t: Float): Pose {
    val b = JUMP.indexOfFirst { it.at >= t }.coerceAtLeast(1)
    val a = JUMP[b - 1]
    val c = JUMP[b]
    val k = ((t - a.at) / (c.at - a.at)).coerceIn(0f, 1f)
    fun mix(x: Float, y: Float) = x + (y - x) * k
    return Pose(t, mix(a.dy, c.dy), mix(a.sx, c.sx), mix(a.sy, c.sy), mix(a.alpha, c.alpha), mix(a.rot, c.rot))
}

@Composable
internal fun StoryHero(
    pal: StoryPal,
    scene: PandaScene?,
    cue: String,
    motionOff: Boolean,
    toWhite: Boolean,
    pandaBottom: Dp,
    modifier: Modifier = Modifier,
    rays: Boolean = true,
    pedestal: Boolean = true,
    /** A result scene of its own in the Panda's place; the sky and the pedestal stay. */
    stage: (@Composable BoxScope.() -> Unit)? = null,
) {
    val jump = remember(cue) { Animatable(if (motionOff) 1f else 0f) }
    val shine = remember(cue) { Animatable(if (motionOff) 1f else 0f) }
    LaunchedEffect(cue) {
        if (motionOff) return@LaunchedEffect
        launch { shine.animateTo(1f, tween(1400, easing = LinearEasing)) }
        jump.animateTo(1f, tween(1140, delayMillis = 120, easing = LinearEasing))
    }
    BoxWithConstraints(modifier) {
        Canvas(Modifier.fillMaxSize()) {
            val s = shine.value
            drawRect(Brush.verticalGradient(0f to pal.top, 0.62f to pal.mid, 1f to if (toWhite) Color.White else pal.deep))
            val center = Offset(size.width / 2f, size.height * 0.54f)
            val scale = if (s < 0.45f) 0.45f + s / 0.45f * 0.63f else 1.08f - (s - 0.45f) / 0.55f * 0.08f
            if (rays) rotate(-14f + 20f * s, center) { drawRays(center, size.maxDimension * 1.2f * scale, 0.17f * minOf(1f, s * 2.2f)) }
            drawCircle(
                Brush.radialGradient(
                    0f to Color.White.copy(alpha = 0.9f), 0.5f to Color.White.copy(alpha = 0.34f), 1f to Color.Transparent,
                    center = center, radius = 170.dp.toPx() * minOf(1.12f, 0.35f + s),
                ),
                radius = 170.dp.toPx() * minOf(1.12f, 0.35f + s), center = center, alpha = minOf(1f, s * 1.8f),
            )
            drawSparkles(alpha = if (s < 0.35f) 0f else minOf(1f, (s - 0.35f) * 3f))
        }
        if (stage != null) {
            if (pedestal) Pedestal(pal, Modifier.align(Alignment.BottomCenter).padding(bottom = maxHeight * 0.06f))
            stage()
        } else if (scene != null) {
            Pedestal(pal, Modifier.align(Alignment.BottomCenter).padding(bottom = pandaBottom - 24.dp))
            val p = pose(jump.value)
            val width = minOf(232.dp, maxWidth * 0.56f)
            Box(
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .padding(bottom = pandaBottom)
                    .size(width, width * 1.1f)
                    .graphicsLayer {
                        transformOrigin = TransformOrigin(0.5f, 1f)
                        translationY = p.dy.dp.toPx()
                        scaleX = p.sx
                        scaleY = p.sy
                        alpha = p.alpha
                        rotationZ = p.rot
                    },
            ) {
                PandaCompanion(scene = scene, modifier = Modifier.fillMaxSize(), cue = cue, allowMotion = !motionOff, startDelayMillis = 900)
            }
        }
    }
}

/** The canonical Panda in its own pose, when a result scene cannot be drawn. */
@Composable
internal fun StoryPanda(scene: PandaScene, cue: String, motionOff: Boolean, height: Dp, modifier: Modifier = Modifier) {
    Box(modifier.size(height / 1.1f, height)) {
        PandaCompanion(scene = scene, modifier = Modifier.fillMaxSize(), cue = cue, allowMotion = !motionOff)
    }
}

@Composable
private fun Pedestal(pal: StoryPal, modifier: Modifier = Modifier) {
    Canvas(modifier.size(216.dp, 58.dp)) {
        drawOval(pal.deep, topLeft = Offset(0f, 6.dp.toPx()), size = Size(size.width, 52.dp.toPx()))
        drawOval(pal.ped, topLeft = Offset.Zero, size = Size(size.width, 50.dp.toPx()))
        drawOval(Color.White.copy(alpha = 0.28f), topLeft = Offset(size.width * 0.2f, 8.dp.toPx()), size = Size(size.width * 0.5f, 14.dp.toPx()))
    }
}

private fun DrawScope.drawRays(center: Offset, radius: Float, alpha: Float) {
    if (alpha <= 0f) return
    val half = (5.5f * PI / 180f).toFloat()
    for (i in 0 until 12) {
        val a = ((i * 30f + 8f) * PI / 180f).toFloat()
        val path = Path().apply {
            moveTo(center.x, center.y)
            lineTo(center.x + radius * cos(a - half), center.y + radius * sin(a - half))
            lineTo(center.x + radius * cos(a + half), center.y + radius * sin(a + half))
            close()
        }
        drawPath(path, Color.White.copy(alpha = alpha))
    }
}

private fun DrawScope.drawSparkles(alpha: Float) {
    if (alpha <= 0f) return
    listOf(Triple(0.16f, 0.22f, 10f), Triple(0.80f, 0.17f, 7.5f), Triple(0.85f, 0.52f, 5.5f), Triple(0.12f, 0.58f, 6f)).forEach { (x, y, r) ->
        val c = Offset(size.width * x, size.height * y)
        val d = r.dp.toPx()
        val path = Path().apply {
            moveTo(c.x, c.y - d); lineTo(c.x + d * .26f, c.y - d * .26f); lineTo(c.x + d, c.y); lineTo(c.x + d * .26f, c.y + d * .26f)
            lineTo(c.x, c.y + d); lineTo(c.x - d * .26f, c.y + d * .26f); lineTo(c.x - d, c.y); lineTo(c.x - d * .26f, c.y - d * .26f); close()
        }
        drawPath(path, Color.White.copy(alpha = alpha))
    }
}

/**
 * The ready share image (360 × 640 dp, recorded to a bitmap): the logo, the
 * period tag, the Panda on its pedestal, the big figure, a first-person line
 * and, for the summary, up to four real tiles. No reward is promised.
 */
@Composable
internal fun ShareCard(period: StoryPeriod, story: YearStory, tiles: List<YearStory>, days: Int, modifier: Modifier = Modifier) {
    val r = LocalContext.current.resources
    val summary = story.card == YearCard.SHARE
    val pal = StoryLook.pal(story)
    val big = when (story.card) {
        YearCard.SHARE -> StoryText.big(r, period, YearStory(YearCard.INTRO))
        YearCard.LEVEL -> story.text.orEmpty()
        YearCard.PERSONA -> StoryText.persona(r, story.text)
        else -> StoryText.group(story.number)
    }
    Box(modifier.background(Color.White)) {
        Canvas(Modifier.fillMaxWidth().height(SHARE_H * 0.72f)) {
            drawRect(Brush.verticalGradient(0f to pal.top, 0.6f to pal.mid, 1f to Color.White))
            val center = Offset(size.width / 2f, size.height * 0.62f)
            drawRays(center, size.maxDimension * 1.4f, 0.15f)
            drawCircle(
                Brush.radialGradient(0f to Color.White.copy(alpha = 0.9f), 0.55f to Color.White.copy(alpha = 0.35f), 1f to Color.Transparent,
                    center = center, radius = 160.dp.toPx()),
                radius = 160.dp.toPx(), center = center,
            )
            drawSparkles(1f)
        }
        Pedestal(pal, Modifier.align(Alignment.TopCenter).offset(y = 356.dp))
        Box(Modifier.align(Alignment.TopCenter).offset(y = 176.dp).size(170.dp, 187.dp)) {
            PandaCompanion(scene = StoryLook.scene(story.card), modifier = Modifier.fillMaxSize(), allowMotion = false)
        }
        Row(Modifier.padding(18.dp).fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(32.dp).clip(RoundedCornerShape(9.dp))) {
                Image(painterResource(R.drawable.ic_launcher_background), contentDescription = null, modifier = Modifier.fillMaxSize())
                Image(painterResource(R.drawable.ic_launcher_foreground), contentDescription = null, modifier = Modifier.fillMaxSize())
            }
            Spacer(Modifier.width(8.dp))
            Text("HSK AI", color = Color.White, fontSize = 17.sp, fontWeight = FontWeight.Black)
            Spacer(Modifier.weight(1f))
            Text(StoryText.tag(r, period).uppercase(), color = Color.White, fontSize = 10.sp, fontWeight = FontWeight.ExtraBold)
        }
        Column(
            modifier = Modifier.fillMaxWidth().offset(y = 414.dp).padding(horizontal = 18.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(big, color = pal.ink, fontSize = if (big.length > 8) 28.sp else 40.sp, lineHeight = 44.sp, fontWeight = FontWeight.Black, maxLines = 1)
            Text(
                StoryText.shareLine(r, period, story, days),
                color = Ink, fontSize = 16.sp, lineHeight = 21.sp, fontWeight = FontWeight.ExtraBold,
                textAlign = TextAlign.Center, maxLines = 2,
            )
            if (summary && tiles.isNotEmpty()) {
                Spacer(Modifier.height(8.dp))
                tiles.take(4).chunked(2).forEach { row ->
                    Row(Modifier.fillMaxWidth().padding(bottom = 6.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        row.forEach { t ->
                            Column(Modifier.weight(1f).background(pal.soft, RoundedCornerShape(12.dp)).padding(horizontal = 12.dp, vertical = 4.dp)) {
                                Text(StoryText.group(t.number), color = pal.ink, fontSize = 16.sp, fontWeight = FontWeight.ExtraBold)
                                Text(StoryText.tile(r, t), color = InkSoft, fontSize = 10.sp, fontWeight = FontWeight.SemiBold)
                            }
                        }
                    }
                }
            }
        }
        Text(
            r.getString(R.string.moments_story_brand),
            color = Muted, fontSize = 10.sp, fontWeight = FontWeight.SemiBold,
            modifier = Modifier.align(Alignment.BottomCenter).padding(bottom = 14.dp),
        )
    }
}

/**
 * Shares the ready image through the system sheet. The file stays in the
 * app's cache and is read through `ShareFileProvider`; false if anything
 * failed, so the caller can fall back to the link share.
 */
internal suspend fun shareStoryImage(context: Context, bitmap: Bitmap, text: String): Boolean = runCatching {
    val file = withContext(Dispatchers.IO) {
        val dir = File(context.cacheDir, "share").apply { mkdirs() }
        File(dir, "hsk-ai-story.png").also { out -> out.outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) } }
    }
    val uri = FileProvider.getUriForFile(context, context.packageName + ".share", file)
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "image/png"
        putExtra(Intent.EXTRA_STREAM, uri)
        putExtra(Intent.EXTRA_TEXT, text)
        clipData = ClipData.newRawUri(null, uri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    context.startActivity(Intent.createChooser(send, null).apply {
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_GRANT_READ_URI_PERMISSION)
    })
    true
}.getOrDefault(false)

/**
 * ALR-30: the course map badge of the year in review or the month's recap,
 * shown for the server's whole window (`recap_badge`); a tap reopens it.
 */
@Composable
internal fun RecapBadge(badge: CourseMomentDto, onOpen: () -> Unit, modifier: Modifier = Modifier) {
    val r = LocalContext.current.resources
    val label = if (badge.kind == "year") RecapPlan.year(badge).toString()
    else r.getStringArray(R.array.moments_story_months)[RecapPlan.month(badge)]
    val pal = StoryLook.BLUE
    Box(
        modifier = modifier
            .size(64.dp, 84.dp)
            .background(pal.deep, RoundedCornerShape(18.dp))
            .padding(bottom = 4.dp)
            .clip(RoundedCornerShape(18.dp))
            .background(Brush.verticalGradient(listOf(pal.mid, pal.top)))
            .clickable(onClickLabel = label, onClick = onOpen)
            .testTag("recap-badge"),
    ) {
        Box(Modifier.align(Alignment.TopCenter).padding(top = 3.dp).size(56.dp, 58.dp)) {
            PandaCompanion(scene = PandaScene.Celebration, modifier = Modifier.fillMaxSize(), allowMotion = false)
        }
        Box(
            modifier = Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(22.dp).background(pal.deep),
            contentAlignment = Alignment.Center,
        ) {
            Text(label, color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.Black, maxLines = 1)
        }
    }
}
