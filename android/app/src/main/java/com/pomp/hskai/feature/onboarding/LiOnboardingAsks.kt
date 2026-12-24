package com.pomp.hskai.feature.onboarding

import android.content.Context
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.notify.ReminderPermission
import com.pomp.hskai.feature.optin.DrawnPhone
import com.pomp.hskai.feature.optin.LocalReminderOptin
import com.pomp.hskai.feature.optin.ONBOARDING_REMINDER
import com.pomp.hskai.feature.optin.ONBOARDING_WIDGET
import com.pomp.hskai.feature.optin.PhoneLook
import com.pomp.hskai.feature.optin.PhoneTiles
import com.pomp.hskai.feature.optin.ReminderOptin
import com.pomp.hskai.feature.optin.WidgetOffer
import com.pomp.hskai.widget.SceneCard
import com.pomp.hskai.widget.WidgetPin
import com.pomp.hskai.widget.rememberWidgetPin

/**
 * E1 and E2 (openspec `course-reminder-optin`): the only two screens that join
 * the onboarding, between the daily minutes and the focus. Each has one button
 * that opens the system's own window; whatever the answer is, the questions go
 * on.
 */

/** The asks that fit this phone now: a window that can still open, a home screen without our widget. */
internal fun Context.onboardingAsks(optin: ReminderOptin?): Set<LiOnboardingScene> = buildSet {
    if (optin?.permission == ReminderPermission.ASKABLE) add(LiOnboardingScene.Remind)
    if (WidgetPin.fits(this@onboardingAsks)) add(LiOnboardingScene.Widget)
}

/** The footer of an ask: its button, and the way on where the phone itself stands in the way. */
internal class LiAsk(val label: Int, val hint: Int? = null, val skip: (() -> Unit)? = null, val accept: () -> Unit)

@Composable
internal fun rememberRemindAsk(onNext: () -> Unit): LiAsk {
    val optin = LocalReminderOptin.current
    val next by rememberUpdatedState(onNext)
    val permission = optin?.permission
    LaunchedEffect(Unit) { optin?.shown(ONBOARDING_REMINDER) }
    // Answered, or allowed or refused elsewhere: the window has nothing more to ask.
    LaunchedEffect(permission) { if (permission != null && permission != ReminderPermission.ASKABLE) next() }
    return LiAsk(R.string.li_optin_cta) { optin?.accept(ONBOARDING_REMINDER) ?: next() }
}

@Composable
internal fun rememberWidgetAsk(onNext: () -> Unit): LiAsk {
    val optin = LocalReminderOptin.current
    val pin = rememberWidgetPin(WidgetOffer.DAY_1.sample)
    val next by rememberUpdatedState(onNext)
    LaunchedEffect(Unit) { optin?.shown(ONBOARDING_WIDGET) }
    val over = pin.installed || pin.declined || pin.unsupported
    LaunchedEffect(over) { if (over) next() }
    // Xiaomi drops the request until its own permission is on, so that is said
    // here, and the learner may also go on without the widget.
    return if (pin.blocked) LiAsk(R.string.widget_prompt_open_permission, R.string.widget_prompt_blocked_hint, skip = {
        optin?.answer(ONBOARDING_WIDGET, "later")
        next()
    }) { pin.request() } else LiAsk(R.string.li_optin_widgetcta) {
        optin?.answer(ONBOARDING_WIDGET, "accept")
        pin.request()
    }
}

@Composable
internal fun LiAskSkip(ask: LiAsk) {
    if (ask.skip != null) TextButton(ask.skip, Modifier.fillMaxWidth().heightIn(min = 48.dp).testTag("li-ask-skip")) {
        Text(stringResource(R.string.li_copy_cont), color = PompColors.CinnabarInk, fontSize = 15.sp, fontWeight = FontWeight.Bold)
    }
}

/** E1: the system window as it is about to look, with its first answer lit. A picture, not a control. */
@Composable
internal fun RemindPicture(motion: Boolean, tight: Boolean) {
    val quiet = if (PompColors.IsDark) PompColors.InkSecondary else PompColors.InkDisabled
    val nudge = if (motion) rememberInfiniteTransition(label = "li-ask-arrow").animateFloat(
        5f, -5f, infiniteRepeatable(tween(1000), RepeatMode.Reverse), label = "li-ask-arrow-nudge",
    ) else null
    Column(
        Modifier
            .testTag("li-ask-window")
            .clearAndSetSemantics { }
            .widthIn(max = 330.dp)
            .fillMaxWidth()
            .background(PompColors.PaperRaised, RoundedCornerShape(20.dp))
            .border(2.dp, PompColors.Divider, RoundedCornerShape(20.dp))
            .padding(22.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Icon(Icons.Filled.Notifications, contentDescription = null, tint = quiet)
        Text(
            branded(stringResource(R.string.li_optin_androidtext)),
            color = PompColors.Ink, fontSize = 16.sp, lineHeight = 22.sp, textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 10.dp, bottom = 14.dp),
        )
        Box(contentAlignment = Alignment.CenterEnd) {
            Answer(R.string.li_optin_androidallow, PompColors.CinnabarSoft, PompColors.CinnabarInk, FontWeight.Bold,
                RoundedCornerShape(14.dp, 14.dp, 4.dp, 4.dp))
            MiniAppOnboardingIcon(
                OnboardingIconKind.Back, PompColors.Cinnabar, size = 34.dp, strokeWidth = 2.6f,
                modifier = Modifier
                    .offset(x = if (tight) 37.dp else 45.dp)
                    .graphicsLayer { translationX = (nudge?.value ?: 0f) * density },
            )
        }
        Spacer(Modifier.height(3.dp))
        Answer(R.string.li_optin_androiddeny, if (PompColors.IsDark) PompColors.Divider else Color(0xFFF7F2E7), quiet,
            FontWeight.Medium, RoundedCornerShape(4.dp, 4.dp, 14.dp, 14.dp))
    }
}

@Composable
private fun Answer(text: Int, fill: Color, ink: Color, weight: FontWeight, shape: RoundedCornerShape) {
    Box(Modifier.fillMaxWidth().heightIn(min = 46.dp).background(fill, shape).padding(8.dp), contentAlignment = Alignment.Center) {
        Text(stringResource(text), color = ink, fontSize = 16.sp, lineHeight = 22.sp, fontWeight = weight, textAlign = TextAlign.Center)
    }
}

/** The system writes the app's own name in bold. */
private fun branded(text: String) = buildAnnotatedString {
    val at = text.indexOf(BRAND)
    if (at < 0) return@buildAnnotatedString append(text)
    append(text.substring(0, at))
    withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append(BRAND) }
    append(text.substring(at + BRAND.length))
}

/** E2: a phone with our widget, whose scenes take turns; one still scene with animations off. */
@Composable
internal fun WidgetPicture(motion: Boolean, tight: Boolean) {
    val clock = if (motion) rememberInfiniteTransition(label = "li-ask-scenes").animateFloat(
        0f, ROUND, infiniteRepeatable(tween((ROUND * 1000).toInt(), easing = LinearEasing)), label = "li-ask-scenes-clock",
    ) else null
    val gap = if (tight) 12.dp else 13.dp
    DrawnPhone(
        look = PhoneLook.PLAIN, edge = if (tight) 7.dp else 8.dp, corner = 40.dp, fade = 0.78f to 1f,
        modifier = Modifier.testTag("li-ask-phone").widthIn(max = 290.dp).fillMaxWidth(),
    ) {
        PhoneTiles(PhoneLook.PLAIN, gap = gap, rows = 3, modifier = Modifier.padding(start = 18.dp, end = 18.dp, top = 22.dp, bottom = 26.dp)) {
            if (clock == null) SceneCard(SCENES.first(), SCENES.first() - DAYS_BEHIND)
            else SCENES.forEachIndexed { index, scene ->
                SceneCard(scene, scene - DAYS_BEHIND, Modifier.graphicsLayer {
                    val (seen, size) = sceneAt(clock.value, index)
                    alpha = seen
                    scaleX = size
                    scaleY = size
                })
            }
        }
    }
}

/** How visible and how large one scene is at [clock] seconds of the round; the first one starts in full view. */
internal fun sceneAt(clock: Float, index: Int): Pair<Float, Float> {
    val since = (clock + FADE - index * TURN).mod(ROUND)
    return when {
        since < FADE -> since / FADE to 0.94f + 0.06f * since / FADE
        since <= TURN -> 1f to 1f
        since < TURN + FADE -> 1f - (since - TURN) / FADE to 1f + 0.03f * (since - TURN) / FADE
        else -> 0f to 1f
    }
}

private const val BRAND = "HSK AI"
private val SCENES = listOf(4, 8, 12, 20)

/** The number on a card is the day its scene belongs to in the drawing. */
private const val DAYS_BEHIND = 3
private const val TURN = 2f
private const val ROUND = 8f
private const val FADE = 0.32f
