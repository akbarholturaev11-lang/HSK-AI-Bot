package com.pomp.hskai.feature.optin

import android.animation.ValueAnimator
import androidx.activity.compose.BackHandler
import androidx.annotation.StringRes
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.core.notify.ReminderPermission
import com.pomp.hskai.data.api.LessonWidgetDto
import com.pomp.hskai.feature.assistant.AssistantHidden
import com.pomp.hskai.widget.SceneCard
import com.pomp.hskai.widget.WidgetPin
import com.pomp.hskai.widget.WidgetPlacedNotice
import com.pomp.hskai.widget.WidgetSample
import com.pomp.hskai.widget.rememberWidgetPin
import kotlinx.coroutines.delay

/**
 * E3-E6 and E13 (openspec `course-reminder-optin`): the home-screen widget is
 * offered at a lesson's end when the server says so, and has its own place in
 * Settings until one is installed. The launcher owns the confirmation, so the
 * outcome is what [WidgetPin] can see.
 */
internal enum class WidgetOffer(@StringRes val title: Int, val scene: Int, val days: Int, val quiet: Boolean = false) {
    DAY_1(R.string.hsk_course_optin_widget_day1, scene = 4, days = 1),
    DAY_2(R.string.hsk_course_optin_widget_day2, scene = 5, days = 2),
    DAY_3(R.string.hsk_course_optin_widget_day3, scene = 6, days = 3),
    QUIET(R.string.hsk_course_optin_widget_quiet, scene = 12, days = 9, quiet = true),
    ;

    val sample get() = WidgetSample(scene, days)

    companion object {
        /** Null for an offer this version cannot draw; then nothing is offered. */
        fun of(key: String): WidgetOffer? = when {
            key == "widget_day:1" -> DAY_1
            key == "widget_day:2" -> DAY_2
            key == "widget_day:3" -> DAY_3
            key.startsWith("widget_quiet:") -> QUIET
            else -> null
        }
    }
}

/** The row in Settings; it is always there, so only its answers are told. */
internal const val SETTINGS_WIDGET = "widget_settings:1"

/** The offer that follows a lesson's last scene and its ask; [onDone] leaves the lesson. */
@Composable
internal fun LessonEndOffer(optin: ReminderOptin, due: LessonWidgetDto, onDone: () -> Unit) {
    val offer = WidgetOffer.of(due.key) ?: return
    val pin = rememberWidgetPin(offer.sample)
    val done by rememberUpdatedState(onDone)
    LaunchedEffect(due.key) { optin.answer(due.key, "shown") }
    // The launcher's sheet was closed: that is the answer, the learner goes on.
    LaunchedEffect(pin.declined) { if (pin.declined) done() }
    WidgetOfferFlow(optin, due.key, offer, stringResource(offer.title), pin, onLeave = onDone)
    if (pin.installed) WidgetPlacedNotice(onDone = { done() })
}

/** What the card in Settings opens; it stays until the widget lands or the learner leaves. */
@Composable
internal fun SettingsWidgetOffer(optin: ReminderOptin, onLeave: () -> Unit, onPlaced: () -> Unit) {
    val pin = rememberWidgetPin(WidgetOffer.QUIET.sample)
    val placed by rememberUpdatedState(onPlaced)
    AssistantHidden()
    LaunchedEffect(pin.installed) { if (pin.installed) placed() }
    // «No reminders? Try the widget» is said only where reminders are really off.
    val off = optin.permission == ReminderPermission.ASKABLE || optin.permission == ReminderPermission.BLOCKED
    val title = if (off) WidgetOffer.QUIET else WidgetOffer.DAY_1
    WidgetOfferFlow(optin, SETTINGS_WIDGET, WidgetOffer.QUIET, stringResource(title.title), pin, onLeave)
}

@Composable
private fun WidgetOfferFlow(
    optin: ReminderOptin,
    key: String,
    offer: WidgetOffer,
    title: String,
    pin: WidgetPin,
    onLeave: () -> Unit,
) {
    var accepted by remember(key) { mutableStateOf(false) }
    WidgetOfferScreen(
        offer = offer,
        title = title,
        blocked = pin.blocked,
        unsupported = pin.unsupported,
        busy = pin.requesting,
        onAdd = {
            if (!accepted) optin.answer(key, "accept")
            accepted = true
            pin.request()
        },
        onLater = {
            // After a tap on «add» the phone stood in the way; that is no refusal.
            if (!accepted) optin.answer(key, "later")
            onLeave()
        },
    )
}

@Composable
internal fun WidgetOfferScreen(
    offer: WidgetOffer,
    title: String,
    blocked: Boolean,
    unsupported: Boolean,
    busy: Boolean,
    onAdd: () -> Unit,
    onLater: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val motion = remember { ValueAnimator.areAnimatorsEnabled() }
    val pop = remember { Animatable(if (motion) 0f else 1f) }
    LaunchedEffect(Unit) {
        if (!motion) return@LaunchedEffect
        delay(350)
        pop.animateTo(1f, tween(600, easing = POP))
    }
    BackHandler(onBack = onLater)

    OptinStage(
        title = title,
        modifier = modifier.testTag("optin-widget"),
        phone = { tight, place -> WidgetPhone(offer, arrived = { pop.value }, tight = tight, modifier = place) },
    ) {
        // Xiaomi drops the request until its own permission is on; a launcher
        // without the sheet leaves only the way by hand.
        val hint = when {
            blocked -> R.string.widget_prompt_blocked_hint
            unsupported -> R.string.widget_prompt_manual_hint
            else -> null
        }
        if (hint != null) Text(
            stringResource(hint),
            color = PompColors.InkSecondary, fontSize = 14.sp, lineHeight = 19.sp, textAlign = TextAlign.Center,
            modifier = Modifier.padding(bottom = 8.dp).testTag("optin-widget-hint"),
        )
        HskPrimaryButton(
            text = stringResource(if (blocked) R.string.widget_prompt_open_permission else R.string.hsk_course_optin_widget_add).uppercase(),
            onClick = onAdd,
            loading = busy,
            modifier = Modifier.fillMaxWidth().testTag("optin-widget-add"),
        )
        val no = if (offer.quiet) R.string.hsk_course_optin_widget_later else R.string.hsk_course_optin_not_now
        QuietButton(stringResource(no).uppercase(), onLater, "optin-widget-later")
    }
}

/** The widget on a home screen: pink for the day's offer, a smaller grey phone for the quiet one. */
@Composable
private fun WidgetPhone(offer: WidgetOffer, arrived: () -> Float, tight: Boolean, modifier: Modifier) {
    val quiet = offer.quiet
    val look = if (quiet) PhoneLook.GREY else PhoneLook.PINK
    val gap = if (tight) 12.dp else if (quiet) 13.dp else 16.dp
    val wide = LocalConfiguration.current.screenWidthDp >= 420
    DrawnPhone(
        look = look,
        edge = if (tight) 7.dp else if (quiet) 8.dp else 9.dp,
        corner = if (tight) 38.dp else if (quiet) 40.dp else 46.dp,
        fade = 0.72f to 0.97f,
        height = if (quiet) { if (wide) 400.dp else 350.dp } else { if (wide) 455.dp else 400.dp },
        modifier = modifier.widthIn(max = if (!quiet) 400.dp else if (wide) 320.dp else 290.dp).fillMaxSize(),
    ) {
        PhoneTiles(
            look = look,
            gap = gap,
            rows = 5,
            modifier = Modifier
                .wrapContentHeight(Alignment.Top, unbounded = true)
                .padding(horizontal = if (tight || quiet) 18.dp else 24.dp)
                .padding(top = if (tight) 20.dp else if (quiet) 22.dp else 26.dp),
        ) {
            SceneCard(offer.scene, offer.days, Modifier.graphicsLayer {
                val size = 0.55f + 0.45f * arrived()
                alpha = arrived().coerceIn(0f, 1f)
                scaleX = size
                scaleY = size
            })
        }
    }
}

/** E13: the widget's own place in Settings, until one is on the home screen. */
@Composable
internal fun WidgetCard(onOpen: () -> Unit, modifier: Modifier = Modifier) {
    Box(modifier.fillMaxWidth()) {
        Surface(
            onClick = onOpen,
            color = PompColors.CardSurface,
            shape = RoundedCornerShape(18.dp),
            border = BorderStroke(1.dp, PompColors.Divider),
            modifier = Modifier.fillMaxWidth().testTag("widget-card"),
        ) {
            Row(Modifier.padding(16.dp), Arrangement.spacedBy(14.dp), Alignment.CenterVertically) {
                SceneCard(scene = 18, days = 15, modifier = Modifier.width(96.dp).clearAndSetSemantics { })
                Column(Modifier.weight(1f)) {
                    Text(
                        stringResource(R.string.hsk_course_optin_widget_add),
                        color = PompColors.Ink, fontSize = 16.sp, lineHeight = 21.sp, fontWeight = FontWeight.Bold,
                    )
                    Text(
                        stringResource(R.string.widget_description),
                        color = PompColors.InkSecondary, fontSize = 14.sp, lineHeight = 19.sp,
                        modifier = Modifier.padding(top = 2.dp, bottom = 8.dp),
                    )
                    Text(
                        stringResource(R.string.hsk_course_optin_widget_start),
                        color = PompColors.CinnabarInk, fontSize = 15.sp, lineHeight = 20.sp, fontWeight = FontWeight.Bold,
                    )
                }
            }
        }
        Text(
            stringResource(R.string.hsk_course_optin_widget_new).uppercase(),
            color = if (PompColors.IsDark) PompColors.OnCinnabar else Color.White,
            fontSize = 11.5.sp, lineHeight = 15.sp, fontWeight = FontWeight.ExtraBold, letterSpacing = 0.4.sp,
            modifier = Modifier
                .align(Alignment.TopEnd)
                .offset(x = 5.dp)
                .graphicsLayer { translationY = -size.height / 2 }
                .background(if (PompColors.IsDark) PompColors.Cinnabar else PompColors.CinnabarInk, RoundedCornerShape(8.dp))
                .padding(horizontal = 9.dp, vertical = 4.dp),
        )
    }
}

private val POP = CubicBezierEasing(0.2f, 1.5f, 0.4f, 1f)
