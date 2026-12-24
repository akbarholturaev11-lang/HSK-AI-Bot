package com.pomp.hskai.feature.optin

import android.animation.ValueAnimator
import androidx.activity.compose.BackHandler
import androidx.annotation.StringRes
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.EaseIn
import androidx.compose.animation.core.EaseInOut
import androidx.compose.animation.core.EaseOut
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ColorMatrix
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringArrayResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskKey
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.core.design.components.hskTrack
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.data.api.LessonWidgetDto
import com.pomp.hskai.data.api.WidgetLooksDto
import com.pomp.hskai.widget.SceneCard
import com.pomp.hskai.widget.WidgetPlacedNotice
import com.pomp.hskai.widget.WidgetSample
import com.pomp.hskai.widget.WidgetScenes
import com.pomp.hskai.widget.rememberWidgetPin
import java.time.LocalDate
import kotlinx.coroutines.delay

/** What the server calls the offer on a new scene's screen (E14); the number is how many are open. */
internal const val NEW_SCENE = "widget_look:"

/**
 * The widget screen of a lesson's end, one at most and the last word of it: the
 * day's offer (or the reward), then a new scene, then the quiet offer. A new
 * scene is shown with or without a widget; [offer] makes its screen an offer.
 */
internal sealed interface LessonClosing {
    data class Offer(val due: LessonWidgetDto) : LessonClosing
    data class NewScene(val looks: WidgetLooksDto, val offer: String?) : LessonClosing

    companion object {
        /** [offer] only where the widget can be placed; [looks] only when the asks are open. */
        fun of(offer: LessonWidgetDto?, looks: WidgetLooksDto?): LessonClosing? {
            val drawn = offer?.let { WidgetOffer.of(it.key) }
            return when {
                offer != null && drawn != null && !drawn.quiet -> Offer(offer)
                looks != null && WidgetScenes.new(looks) != null ->
                    NewScene(looks, offer?.key?.takeIf { it.startsWith(NEW_SCENE) })
                offer != null && drawn != null -> Offer(offer)
                else -> null
            }
        }
    }
}

/** Why a scene opened, in one short line. */
@StringRes
internal fun sceneReason(scene: Int): Int = when (scene) {
    WidgetScenes.MORNING -> R.string.widget_scene_morning
    WidgetScenes.EVENING -> R.string.widget_scene_evening
    WidgetScenes.AFTER_FREEZE -> R.string.widget_scene_freeze
    else -> R.string.widget_scene_daily
}

/** What opens a scene that is still locked. */
@StringRes
private fun sceneCondition(scene: Int): Int = when (scene) {
    WidgetScenes.MORNING -> R.string.widget_scene_how_morning
    WidgetScenes.EVENING -> R.string.widget_scene_how_evening
    WidgetScenes.AFTER_FREEZE -> R.string.widget_scene_how_freeze
    else -> R.string.widget_scene_how_daily
}

/**
 * The offer on a new scene that the course home shows. The server's word may
 * come a moment after the scene itself; once it is there it stays, also when
 * the next word says that nothing more is due.
 */
internal class HeldLook {
    private var held: String? = null
    fun of(now: String?): String? = held ?: now?.also { held = it }
}

/** The new scene that stands on the course home, until the learner closes it. */
internal class HeldLooks {
    private var held: WidgetLooksDto? = null
    fun of(now: WidgetLooksDto?, closed: String?): WidgetLooksDto? {
        if (held != null && held?.momentKey == closed) held = null
        if (held == null) held = now
        return held
    }
}

/**
 * E14: the scene today's lesson opened. [offer] is the server's key where the
 * screen also offers the widget; [report] tells the once-only screen itself.
 */
@Composable
internal fun NewScene(
    looks: WidgetLooksDto,
    days: Int,
    offer: String?,
    optin: ReminderOptin?,
    report: (action: String) -> Unit,
    onDone: () -> Unit,
) {
    val scene = WidgetScenes.new(looks) ?: return
    val pin = rememberWidgetPin(WidgetSample(scene, days))
    var accepted by remember(offer) { mutableStateOf(false) }
    val leave by rememberUpdatedState {
        report("close")
        onDone()
    }
    LaunchedEffect(looks.momentKey) { report("shown") }
    // On the course home the offer may join the screen a moment later.
    LaunchedEffect(offer) { if (offer != null) optin?.answer(offer, "shown") }
    LaunchedEffect(pin.declined) { if (pin.declined) leave() }
    NewSceneScreen(
        scene = scene,
        days = days,
        open = WidgetScenes.open(looks),
        offering = offer != null && !(pin.installed && !accepted),
        hint = when {
            pin.blocked -> R.string.widget_prompt_blocked_hint
            pin.unsupported -> R.string.widget_prompt_manual_hint
            else -> R.string.widget_scene_add_to_see
        },
        blocked = pin.blocked,
        busy = pin.requesting,
        onAdd = {
            if (!accepted && offer != null) optin?.answer(offer, "accept")
            accepted = true
            pin.request()
        },
        onDone = {
            // After a tap on «add» the phone stood in the way; that is no refusal.
            if (offer != null && !accepted) optin?.answer(offer, "later")
            leave()
        },
    )
    if (offer != null && accepted && pin.installed) WidgetPlacedNotice(onDone = { leave() })
}

@Composable
internal fun NewSceneScreen(
    scene: Int,
    days: Int,
    open: List<Int>,
    offering: Boolean,
    @StringRes hint: Int,
    blocked: Boolean,
    busy: Boolean,
    onAdd: () -> Unit,
    onDone: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val motion = remember { ValueAnimator.areAnimatorsEnabled() }
    // The new picture is thrown up from its place in the row and lands on the stage; the buttons never wait.
    val flight = remember { Animatable(if (motion) 0f else 1f) }
    val landing = remember { Animatable(if (motion) 0f else 1f) }
    val cues = rememberHskCues()
    LaunchedEffect(Unit) {
        if (!motion) return@LaunchedEffect
        delay(200)
        cues.play(HskMoment.UNLOCK)
        flight.animateTo(1f, tween(FLIGHT_MILLIS, easing = LinearEasing))
        landing.animateTo(1f, tween(LANDING_MILLIS, easing = LinearEasing))
    }
    BackHandler(onBack = onDone)

    BoxWithConstraints(modifier.fillMaxSize().background(PompColors.Paper).testTag("widget-scene-new")) {
        val tight = maxWidth < 360.dp || maxHeight < 620.dp
        val side = if (tight) 16.dp else 24.dp
        Column(
            Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding(),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(
                stringResource(sceneReason(scene)),
                color = PompColors.CinnabarInk, fontSize = 16.sp, lineHeight = 22.sp,
                fontWeight = FontWeight.Bold, textAlign = TextAlign.Center,
                modifier = Modifier.padding(start = side, end = side, top = if (tight) 24.dp else 34.dp, bottom = 4.dp),
            )
            Text(
                stringResource(R.string.widget_scene_opened),
                color = PompColors.Ink,
                textAlign = TextAlign.Center,
                style = TextStyle(
                    fontSize = if (tight) 20.sp else 23.sp,
                    lineHeight = if (tight) 26.sp else 30.sp,
                    fontWeight = FontWeight.Bold,
                    lineBreak = LineBreak.Heading,
                ),
                modifier = Modifier.padding(horizontal = side).semantics { heading() },
            )
            BoxWithConstraints(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
                val tile = if (tight) 56.dp else 66.dp
                val gap = if (tight) 24.dp else 34.dp
                // The picture gives way first when the words are long or the font is large; then the row.
                val room = maxHeight - tile - gap - 28.dp
                val row = room >= 96.dp
                val card = minOf(maxWidth * (if (tight) 0.52f else 0.74f), 300.dp, if (row) room else maxHeight - 16.dp)
                    .coerceAtLeast(56.dp)
                Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(gap)) {
                    SceneCard(
                        scene, days,
                        Modifier
                            .size(card)
                            .graphicsLayer {
                                val size = hskTrack(FlightSize, flight.value)
                                alpha = (flight.value * 8f).coerceIn(0f, 1f)
                                translationY = hskTrack(FlightRise, flight.value) * this.size.height
                                rotationZ = hskTrack(FlightTurn, flight.value)
                                scaleX = size * hskTrack(LandWidth, landing.value)
                                scaleY = size * hskTrack(LandHeight, landing.value)
                            }
                            .rays { hskTrack(LandLight, landing.value) }
                            .clearAndSetSemantics { },
                    )
                    if (row) SceneReel(scene, open, tile)
                }
            }
            Column(
                Modifier.fillMaxWidth().widthIn(max = 480.dp)
                    .padding(start = side, end = side, top = 6.dp, bottom = if (tight) 12.dp else if (offering) 18.dp else 24.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                if (offering) {
                    Text(
                        stringResource(hint),
                        color = PompColors.InkSecondary, fontSize = 15.sp, lineHeight = 21.sp, textAlign = TextAlign.Center,
                        modifier = Modifier.padding(bottom = 6.dp).testTag("widget-scene-hint"),
                    )
                    HskPrimaryButton(
                        text = stringResource(
                            if (blocked) R.string.widget_prompt_open_permission else R.string.hsk_course_optin_widget_add,
                        ).uppercase(),
                        onClick = onAdd,
                        loading = busy,
                        modifier = Modifier.fillMaxWidth().testTag("widget-scene-add"),
                    )
                    QuietButton(stringResource(R.string.hsk_course_optin_not_now).uppercase(), onDone, "widget-scene-later")
                } else HskPrimaryButton(
                    text = stringResource(R.string.hsk_common_action_continue).uppercase(),
                    onClick = onDone,
                    modifier = Modifier.fillMaxWidth().testTag("widget-scene-continue"),
                )
            }
        }
    }
}

/** A soft golden light behind the new picture, a third wider than it on each side. */
@Composable
private fun Modifier.rays(light: () -> Float): Modifier {
    val gold = PompColors.Gold
    return drawBehind {
        // It lights up only when the picture has landed.
        val lit = light()
        if (lit <= 0f) return@drawBehind
        val radius = size.width * 0.84f * lit
        drawCircle(
            Brush.radialGradient(listOf(gold.copy(alpha = 0.34f * lit.coerceAtMost(1.3f)), gold.copy(alpha = 0f)), center, radius),
            radius,
        )
    }
}

/** All the scenes in a ring with the new one in the middle; it can be turned by hand. */
@Composable
private fun SceneReel(scene: Int, open: List<Int>, tile: Dp) {
    val total = WidgetScenes.ART.size
    val ring = remember(scene) { List(total) { (scene - 1 - total / 2 + it + total) % total + 1 } }
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        LazyRow(
            state = rememberLazyListState(initialFirstVisibleItemIndex = total / 2),
            contentPadding = PaddingValues(horizontal = (maxWidth - tile) / 2, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            modifier = Modifier.fillMaxWidth().testTag("widget-scene-reel"),
        ) {
            items(ring, key = { it }) { number ->
                val shape = RoundedCornerShape(19)
                Box(contentAlignment = Alignment.Center) {
                    if (number == scene) Box(
                        // Outside the picture, so the row keeps its rhythm.
                        Modifier.matchParentSize()
                            .graphicsLayer { scaleX = 1f + 12.dp / tile; scaleY = scaleX }
                            .border(3.dp * (tile / (tile + 12.dp)), PompColors.Cinnabar, RoundedCornerShape(24)),
                    )
                    ScenePicture(number, number in open, Modifier.size(tile).clip(shape))
                }
            }
        }
    }
}

/** A small scene: in colour when open, a pale grey shape of what is ahead when not. */
@Composable
private fun ScenePicture(scene: Int, open: Boolean, modifier: Modifier) {
    val description = stringResource(if (open) R.string.widget_look_open else R.string.widget_look_locked)
    Image(
        painterResource(WidgetScenes.ART.getValue(scene)),
        contentDescription = description,
        colorFilter = if (open) null else LOCKED,
        alpha = if (open) 1f else 0.42f,
        modifier = modifier.background(if (PompColors.IsDark) PompColors.PaperRaised else Color(0xFFEFE7D8)),
    )
}

/** E15: the whole collection, from the widget's row in Settings. */
@Composable
internal fun WidgetScenesPage(
    looks: WidgetLooksDto,
    canAdd: Boolean,
    onAdd: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val open = WidgetScenes.open(looks)
    var picked by rememberSaveable { mutableStateOf<Int?>(null) }
    // Three narrow columns would break the words of a large font.
    val columns = if (LocalDensity.current.fontScale > 1.3f && LocalConfiguration.current.screenWidthDp < 480) 2 else 3
    Box(modifier.fillMaxSize().testTag("widget-scenes")) {
        LazyVerticalGrid(
            columns = GridCells.Fixed(columns),
            contentPadding = PaddingValues(start = 18.dp, top = 14.dp, end = 18.dp, bottom = if (canAdd) 110.dp else 28.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
            modifier = Modifier.fillMaxSize().then(if (canAdd) Modifier else Modifier.navigationBarsPadding()),
        ) {
            item(span = { GridItemSpan(maxLineSpan) }) { SceneCount(open.size) }
            items(WidgetScenes.ART.keys.toList(), key = { it }) { scene ->
                SceneTile(scene, open = scene in open, onOpen = { picked = scene })
            }
        }
        if (canAdd) Box(
            Modifier
                .align(Alignment.BottomCenter)
                .fillMaxWidth()
                .background(Brush.verticalGradient(0f to Color.Transparent, 0.3f to PompColors.Paper))
                .navigationBarsPadding()
                .padding(start = 24.dp, end = 24.dp, top = 30.dp, bottom = 24.dp),
            contentAlignment = Alignment.Center,
        ) {
            HskPrimaryButton(
                text = stringResource(R.string.hsk_course_optin_widget_add),
                onClick = onAdd,
                modifier = Modifier.fillMaxWidth().widthIn(max = 480.dp).testTag("widget-scenes-add"),
            )
        }
    }
    picked?.let { scene ->
        Dialog(onDismissRequest = { picked = null }) {
            SceneDetail(scene, WidgetScenes.openedOn(looks, scene), onClose = { picked = null })
        }
    }
}

/** «20 tadan 5 tasi ochiq», with the number in colour. */
@Composable
private fun SceneCount(count: Int) {
    val text = stringResource(R.string.widget_scenes_count, WidgetScenes.ART.size)
    Text(
        buildAnnotatedString {
            append(text.substringBefore(COUNT))
            withStyle(SpanStyle(color = PompColors.CinnabarInk, fontWeight = FontWeight.Bold)) { append(count.toString()) }
            append(text.substringAfter(COUNT))
        },
        color = PompColors.InkSecondary, fontSize = 16.sp, lineHeight = 22.sp,
    )
}

@Composable
private fun SceneTile(scene: Int, open: Boolean, onOpen: () -> Unit) {
    val shape = RoundedCornerShape(19)
    Column(
        Modifier.testTag("widget-scene-$scene").semantics(mergeDescendants = true) { },
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Box(
            Modifier.fillMaxWidth().aspectRatio(1f).clip(shape)
                .then(if (open) Modifier.clickable(role = Role.Button, onClick = onOpen) else Modifier),
        ) {
            ScenePicture(scene, open, Modifier.fillMaxSize())
            if (!open) Icon(
                Icons.Filled.Lock,
                contentDescription = null,
                tint = Color(0xFF8C8271),
                modifier = Modifier.align(Alignment.BottomEnd).padding(7.dp).size(24.dp)
                    .background(Color.White, CircleShape).padding(5.dp),
            )
        }
        if (!open) Text(
            stringResource(sceneCondition(scene)),
            color = PompColors.InkSecondary, textAlign = TextAlign.Center,
            style = TextStyle(fontSize = 12.sp, lineHeight = 15.sp, lineBreak = LineBreak.Heading),
            modifier = Modifier.padding(top = 5.dp),
        )
    }
}

/** An open scene large, with why and when it opened. */
@Composable
internal fun SceneDetail(scene: Int, openedOn: LocalDate?, onClose: () -> Unit, modifier: Modifier = Modifier) {
    Column(
        modifier
            .widthIn(max = 342.dp)
            .clip(RoundedCornerShape(26.dp))
            .background(PompColors.Paper)
            .verticalScroll(rememberScrollState())
            .padding(22.dp)
            .testTag("widget-scene-detail"),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        val name = stringResource(sceneReason(scene))
        SceneCard(scene, days = null, Modifier.widthIn(max = 280.dp).fillMaxWidth().semantics { contentDescription = name })
        Text(
            name,
            color = PompColors.Ink, fontSize = 20.sp, lineHeight = 26.sp, fontWeight = FontWeight.Bold,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 14.dp),
        )
        // The first scenes of a learner from before the collection have no day of their own.
        if (openedOn != null) Text(
            stringResource(
                R.string.widget_scene_opened_on,
                stringArrayResource(R.array.widget_scene_days)[openedOn.monthValue - 1].replace(DAY, openedOn.dayOfMonth.toString()),
            ),
            color = PompColors.InkSecondary, fontSize = 16.sp, lineHeight = 22.sp, textAlign = TextAlign.Center,
        )
        HskPrimaryButton(
            text = stringResource(R.string.hsk_common_action_close),
            onClick = onClose,
            modifier = Modifier.fillMaxWidth().padding(top = 16.dp).testTag("widget-scene-close"),
        )
    }
}

private const val COUNT = "{n}"
private const val DAY = "{d}"
/** The flight and the landing keep the times of [HskMoment.UNLOCK]. */
private const val FLIGHT_MILLIS = 1100
private const val LANDING_MILLIS = 520
private val FlightRise = arrayOf(HskKey(0f, .78f, EaseOut), HskKey(.32f, -.2f, EaseInOut), HskKey(.66f, -.24f, EaseIn), HskKey(1f, 0f))
private val FlightSize = arrayOf(HskKey(0f, .22f, EaseOut), HskKey(.32f, .62f, EaseInOut), HskKey(.66f, .68f, EaseIn), HskKey(1f, 1f))
private val FlightTurn = arrayOf(HskKey(0f, -4f, EaseOut), HskKey(.32f, -9f, EaseInOut), HskKey(.66f, 7f, EaseIn), HskKey(1f, 0f))
private val LandWidth = arrayOf(HskKey(0f, 1f, EaseOut), HskKey(.16f, 1.06f, EaseInOut), HskKey(.5f, .985f, EaseInOut), HskKey(1f, 1f))
private val LandHeight = arrayOf(HskKey(0f, 1f, EaseOut), HskKey(.16f, .92f, EaseInOut), HskKey(.5f, 1.025f, EaseInOut), HskKey(1f, 1f))
private val LandLight = arrayOf(HskKey(0f, 0f, EaseOut), HskKey(.3f, 1.25f, EaseInOut), HskKey(1f, 1f))

/** Grey and a little lighter, as drawn. */
private val LOCKED = ColorFilter.colorMatrix(ColorMatrix().apply {
    setToSaturation(0f)
    for (row in 0..2) for (column in 0..2) this[row, column] *= 1.12f
})
