package com.pomp.hskai.core.design.components

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.core.settings.AppSettings
import java.time.LocalDate
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/**
 * «Yangi» beside a new entry (owner, 2026-12-23): the word slides out from
 * beside it, stays a moment and goes back in. A learner is told twice, once
 * each time the app is opened, and never again. The same rule and times as
 * `HSKMoments.fresh` on the web.
 */
internal class NewLabels(
    private val count: suspend (String) -> Int,
    private val add: suspend (String) -> Unit,
    private val told: MutableMap<String, String> = mutableMapOf(),
    private val today: () -> String = { LocalDate.now().toString() },
) {
    private val turn = Mutex()

    suspend fun due(key: String): Boolean = told[key] != today() && count(key) < TIMES

    suspend fun seen(key: String) {
        told[key] = today()
        add(key)
    }

    /** Two new entries on one screen speak one after the other. */
    suspend fun inTurn(tell: suspend () -> Unit) = turn.withLock { tell() }

    companion object {
        const val TIMES = 2

        /** Since the app was opened: turning the phone draws the screen again and must not repeat the word. */
        private val toldSinceStart = HashMap<String, String>()

        fun of(settings: AppSettings) =
            NewLabels(count = settings::newLabelCount, add = settings::countNewLabel, told = toldSinceStart)
    }
}

internal val LocalNewLabels = staticCompositionLocalOf<NewLabels?> { null }

internal const val NEW_LABEL_TAG = "new-label"

private const val WAIT_MILLIS = 900L
private const val OUT_MILLIS = 420
private const val SEEN_MILLIS = 480L
private const val STAY_MILLIS = 800L
private const val BACK_MILLIS = 340
private val OutEase = CubicBezierEasing(.2f, 1.1f, .4f, 1f)
private val BackEase = CubicBezierEasing(.5f, 0f, .75f, 0f)

/** [key] names the entry, the same name as on the web. [toStart]: the word leaves the entry's start side. */
@Composable
internal fun HskNewLabel(key: String, modifier: Modifier = Modifier, toStart: Boolean = false) {
    val labels = LocalNewLabels.current ?: return
    // A dialog or a sheet above the entry takes the window's focus: nobody would see the word.
    val focused = LocalWindowInfo.current.isWindowFocused
    val still = hskMotionOff(LocalContext.current)
    var due by remember(key) { mutableStateOf(false) }
    var inSight by remember(key) { mutableStateOf(false) }
    val out = remember(key) { Animatable(0f) }
    LaunchedEffect(key, focused) {
        out.snapTo(0f)
        due = focused && labels.due(key)
        if (!due) return@LaunchedEffect
        snapshotFlow { inSight }.first { it }
        labels.inTurn {
            delay(WAIT_MILLIS)
            snapshotFlow { inSight }.first { it }
            if (still) out.snapTo(1f) else out.animateTo(1f, tween(OUT_MILLIS, easing = OutEase))
            delay(SEEN_MILLIS)
            labels.seen(key)
            delay(STAY_MILLIS)
            if (still) out.snapTo(0f) else out.animateTo(0f, tween(BACK_MILLIS, easing = BackEase))
        }
        due = false
    }
    if (!due) return
    Box(
        modifier
            .onGloballyPositioned { place ->
                val shown = place.boundsInWindow()
                inSight = shown.width >= place.size.width * .9f && shown.height >= place.size.height * .9f
            }
            .clipToBounds()
            .padding(horizontal = 5.dp)
            .clearAndSetSemantics { }
            .testTag(NEW_LABEL_TAG),
    ) {
        Box(
            Modifier
                .graphicsLayer {
                    translationX = (1f - out.value) * 1.2f * size.width * if (toStart) 1f else -1f
                    alpha = if (out.value == 0f) 0f else 1f
                }
                .height(24.dp)
                .background(LabelGreen, RoundedCornerShape(12.dp))
                .padding(horizontal = 10.dp),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                stringResource(R.string.hsk_course_new_label),
                color = Color.White,
                // As large on every phone: the pill has one height.
                fontSize = with(LocalDensity.current) { 12.dp.toSp() },
                fontWeight = FontWeight.ExtraBold,
                maxLines = 1,
                softWrap = false,
            )
        }
    }
}

private val LabelGreen = Color(0xFF1F7A4E)
