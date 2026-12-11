package com.pomp.hskai.core.design.components

import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shadow
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringArrayResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.data.api.CourseGamificationDto
import com.pomp.hskai.feature.profile.weekCalendarMeta

/**
 * The Mini App's `.levelup` overlay, shared by every celebration in the app.
 *
 * A lesson and a practice round end with the same kind of moment, so they use
 * one stage rather than two that slowly stop looking alike. The stage stays
 * dark in both themes — that is what the glow and the flame are drawn against.
 *
 * [raysVisible] is false during a cinematic entrance: the stage's soft glow
 * waits for the close-up to end and fades in with the scene. Each new
 * [rainKey] lets one shower of confetti fall over everything (`luRain()`).
 */
@Composable
fun HskCelebrationStage(
    modifier: Modifier = Modifier,
    raysVisible: Boolean = true,
    rainKey: Any? = null,
    content: @Composable () -> Unit,
) {
    val context = LocalContext.current
    val motionOff = remember(context) { hskMotionOff(context) }
    val rays by animateFloatAsState(
        targetValue = if (raysVisible) 1f else 0f,
        animationSpec = tween(durationMillis = if (motionOff) 0 else 400),
        label = "stage-rays",
    )
    Box(
        modifier = modifier
            .fillMaxSize()
            .background(HskStageInk),
    ) {
        HskStageGlow(modifier = Modifier.fillMaxSize().graphicsLayer { alpha = rays })
        content()
        HskConfettiRain(key = rainKey, modifier = Modifier.fillMaxSize())
    }
}

/**
 * The Mini App's flame screen: the streak, the seven days of this week and how
 * much of the week is already closed.
 *
 * Which days are lit is the server's answer (`week_start` +
 * `week_activity_dates`), read through the same helper the profile calendar
 * uses — the two must never disagree about the same week.
 *
 * A lesson and a practice round both report the same gamification snapshot,
 * so both get the same screen rather than two that drift apart. The lines
 * come in one after another (`luReveal`); the flame ignites, the number pops
 * and today's flame is stamped onto the week, as in the Mini App.
 */
@Composable
fun HskStreakCelebration(gamification: CourseGamificationDto) {
    val streak = gamification.streak
    val meta = remember(gamification) {
        weekCalendarMeta(
            weekStart = gamification.weekStart,
            activityDates = gamification.weekActivityDates.takeIf { it.isNotEmpty() },
            localDate = gamification.localDate,
        )
    }
    val done = meta.activeCount(streak).coerceIn(0, 7)
    val days = stringArrayResource(R.array.profile_week_days)

    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        HskReveal(delayMillis = 0) {
            // `.sk-flame` with `.sk-panda` sitting at its lower right.
            Box(modifier = Modifier.size(150.dp)) {
                HskStreakFlame(modifier = Modifier.fillMaxSize())
                HskCharacterStage(
                    character = HskCharacter.Panda,
                    mood = HskCharacterMood.Celebrate,
                    reaction = HskCharacterReaction.Pop,
                    reactionKey = streak,
                    modifier = Modifier
                        .align(Alignment.BottomEnd)
                        .offset(x = 52.dp, y = 8.dp)
                        .size(86.dp),
                )
            }
        }
        HskReveal(delayMillis = 90) {
            HskNumberPop(delayMillis = 90) {
                Text(
                    text = "$streak",
                    style = TextStyle(
                        fontSize = 74.sp,
                        lineHeight = 78.sp,
                        fontWeight = FontWeight.ExtraBold,
                        shadow = Shadow(color = Color.Black.copy(alpha = .35f), offset = Offset(0f, 6f)),
                    ),
                    color = PompColors.LightGold,
                    textAlign = TextAlign.Center,
                )
            }
        }
        HskReveal(delayMillis = 170) {
            Text(
                text = stringResource(R.string.hsk_course_streak_display_many),
                style = MaterialTheme.typography.headlineSmall,
                color = HskStageInkOn,
                fontWeight = FontWeight.Bold,
                textAlign = TextAlign.Center,
            )
        }
        HskReveal(delayMillis = 250) {
            Text(
                text = streakCopy(streak, gamification.streakReset),
                style = MaterialTheme.typography.bodyMedium,
                color = HskStageInkMuted,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(top = 8.dp),
            )
        }
        HskReveal(delayMillis = 320) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                modifier = Modifier.padding(top = PompSpacing.Large),
            ) {
                for (index in 0 until 7) {
                    val studied = meta.studied(index, streak)
                    StreakDay(
                        label = days.getOrNull(index).orEmpty(),
                        flame = when {
                            studied -> HskDayFlame.Lit
                            index < meta.todayIndex -> HskDayFlame.Frozen
                            else -> HskDayFlame.Ahead
                        },
                        isToday = index == meta.todayIndex,
                    )
                }
            }
        }
        HskReveal(delayMillis = 380) {
            WeekGoalCard(done = done, modifier = Modifier.padding(top = 16.dp))
        }
    }
}

/**
 * One weekday (`.sk-day`): lit when studied, frozen when missed, dim when
 * still ahead. Today's lit flame is stamped in once the row is in place.
 */
@Composable
private fun StreakDay(label: String, flame: HskDayFlame, isToday: Boolean) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall,
            color = when {
                isToday -> HskStageInkOn
                flame == HskDayFlame.Lit -> PompColors.LightGold
                flame == HskDayFlame.Frozen -> HskStageIceLabel
                else -> HskStageInkDay
            },
            fontWeight = FontWeight.SemiBold,
        )
        Spacer(Modifier.height(4.dp))
        Box(
            modifier = Modifier.size(width = PompSpacing.XXLarge, height = 36.dp),
            contentAlignment = Alignment.BottomCenter,
        ) {
            if (isToday && flame == HskDayFlame.Lit) {
                HskStamp(delayMillis = 450) { HskMiniFlame(state = flame) }
            } else {
                HskMiniFlame(state = flame)
            }
        }
    }
}

/** `.sk-weekgoal` — how much of this week is already closed. */
@Composable
private fun WeekGoalCard(done: Int, modifier: Modifier = Modifier) {
    val left = (7 - done).coerceAtLeast(0)
    Surface(
        shape = RoundedCornerShape(PompSpacing.Large),
        color = HskStageTile,
        border = BorderStroke(1.dp, HskStageTileBorder),
        modifier = modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Medium)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = stringResource(R.string.lesson_week_title),
                    style = MaterialTheme.typography.labelLarge,
                    color = HskStageInkOn,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.weight(1f),
                )
                Text(
                    text = stringResource(R.string.lesson_week_count, done),
                    style = MaterialTheme.typography.labelLarge,
                    color = PompColors.LightGold,
                    fontWeight = FontWeight.Bold,
                )
            }
            Spacer(Modifier.height(PompSpacing.Small))
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(8.dp)
                    .clip(RoundedCornerShape(999.dp))
                    .background(HskStageTrack),
            ) {
                val width by animateFloatAsState(
                    targetValue = done / 7f,
                    animationSpec = tween(durationMillis = 800, easing = FastOutSlowInEasing),
                    label = "week-goal-fill",
                )
                if (width > 0f) {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth(width.coerceIn(0.01f, 1f))
                            .height(8.dp)
                            .clip(RoundedCornerShape(999.dp))
                            .background(PompColors.LightGold),
                    )
                }
            }
            Spacer(Modifier.height(PompSpacing.Small))
            Text(
                text = if (done >= 7) {
                    stringResource(R.string.lesson_week_done)
                } else {
                    stringResource(R.string.lesson_week_left, left)
                },
                style = MaterialTheme.typography.bodySmall,
                color = HskStageInkMuted,
            )
        }
    }
}

/**
 * The streak sentence, ported from the Mini App's `streakCopy()`. Coming back
 * after a break is its own message: the day count would otherwise read as a
 * loss rather than a return.
 */
@Composable
private fun streakCopy(streak: Int, reset: Boolean): String = stringResource(
    when {
        reset -> R.string.lesson_streak_reset
        streak >= 100 -> R.string.lesson_streak_d100
        streak >= 30 -> R.string.lesson_streak_d30
        streak >= 14 -> R.string.lesson_streak_d14
        streak >= 7 -> R.string.lesson_streak_d7
        streak >= 3 -> R.string.lesson_streak_d3
        streak >= 2 -> R.string.lesson_streak_d2
        else -> R.string.lesson_streak_d1
    },
)

/**
 * The Mini App's `.levelup::before`: a soft warm glow high on the dark stage.
 * It replaced the turning gold rays (owner, 2026-12-07): the result stays calm
 * and never pulls the eye away from what it says.
 */
@Composable
fun HskStageGlow(modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        // `radial-gradient(85% 50% at 50% 30%, …)`: an ellipse 85 % of the
        // width across and half the height tall, centred 30 % down.
        val centre = Offset(size.width / 2f, size.height * 0.3f)
        val radius = size.width * 0.85f
        scale(scaleX = 1f, scaleY = (size.height * 0.5f) / radius, pivot = centre) {
            drawCircle(
                brush = Brush.radialGradient(
                    0f to HskGlowGold,
                    0.42f to HskGlowCinnabar,
                    0.72f to Color.Transparent,
                    center = centre,
                    radius = radius,
                ),
                radius = radius,
                center = centre,
            )
        }
    }
}

// The stage is the Mini App's `.levelup`: `--ink` behind, white on top. These
// stay the light-palette values in both themes, because the stage is dark by
// design rather than by theme.
internal val HskStageInk = PompColors.LightInk
internal val HskStageInkOn = Color.White
internal val HskStageInkMuted = Color.White.copy(alpha = 0.72f)
internal val HskStageInkFaint = Color.White.copy(alpha = 0.22f)
internal val HskStageTile = Color.White.copy(alpha = 0.08f)
internal val HskStageTileBorder = Color.White.copy(alpha = 0.16f)
internal val HskStageTrack = Color.White.copy(alpha = 0.12f)
internal val HskStageIce = Color(0xFF7FB4D6)
/** `.sk-day` label: `rgba(255,255,255,.55)`, and `#9CC6DF` on a frozen day. */
internal val HskStageInkDay = Color.White.copy(alpha = 0.55f)
internal val HskStageIceLabel = Color(0xFF9CC6DF)
/** `fill="#FFC800"` on the Mini App's rays, at its own `.5` opacity. */
internal val HskGlowGold = Color(0xFFF6C75B).copy(alpha = 0.2f)
internal val HskGlowCinnabar = Color(0xFFE04A40).copy(alpha = 0.09f)
