package com.pomp.hskai.feature.streak

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.HskPrimaryButton
import com.pomp.hskai.core.design.components.PandaCompanion
import com.pomp.hskai.core.design.components.PandaScene
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.core.time.AppClock
import com.pomp.hskai.data.api.StreakJourneyDto
import com.pomp.hskai.feature.moments.HybridLooks
import com.pomp.hskai.feature.moments.JourneyBubble
import com.pomp.hskai.feature.moments.JourneyLook
import com.pomp.hskai.feature.moments.StoryHero
import com.pomp.hskai.feature.moments.journeyText
import com.pomp.hskai.feature.moments.motionEnabled
import kotlinx.coroutines.delay

/** On the course: the ten minutes of double XP and the lost streak that waits for a lesson. */
@Composable
internal fun StreakCourseCards(journey: StreakJourneyDto, onStudy: () -> Unit, modifier: Modifier = Modifier, now: () -> Long = AppClock::now) {
    var left by remember(journey.boost) { mutableIntStateOf(StreakMonthPlan.boostLeft(journey.boost, now())) }
    LaunchedEffect(journey.boost) {
        while (left > 0) {
            delay(1000)
            left = StreakMonthPlan.boostLeft(journey.boost, now())
        }
    }
    if (left <= 0 && journey.earnback == null) return
    Column(modifier.fillMaxWidth().padding(horizontal = 14.dp).padding(top = 2.dp, bottom = 14.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        if (left > 0) Row(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(PompColors.GoldSoft).padding(horizontal = 14.dp, vertical = 11.dp).testTag("streak-boost"),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(Modifier.size(44.dp).background(Color(0xFFF4C95D), RoundedCornerShape(14.dp)), contentAlignment = Alignment.Center) {
                Text("2×", color = Color(0xFF3A2C08), fontSize = 17.sp, fontWeight = FontWeight.ExtraBold)
            }
            Text(
                stringResource(R.string.hsk_course_streak_journey_boost_on), color = PompColors.Ink, fontSize = 16.sp, fontWeight = FontWeight.Bold,
                modifier = Modifier.weight(1f).padding(horizontal = 12.dp),
            )
            Text(
                journeyText(R.string.hsk_course_streak_journey_clock, null, "m" to left / 60, "s" to left % 60), color = PompColors.GoldInk,
                fontSize = 16.sp, fontWeight = FontWeight.Bold,
            )
        }
        journey.earnback?.let { LostStreakCard(it, onStudy, Modifier.border(1.dp, PompColors.Divider, RoundedCornerShape(18.dp))) }
    }
}

/** ALR-35: once on the day the learner is back after a long pause. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun StreakReturnSheet(minutes: Int, onShown: () -> Unit, onStudy: () -> Unit, onDismiss: () -> Unit) {
    val cues = rememberHskCues()
    val motion = remember { motionEnabled() }
    LaunchedEffect(Unit) {
        onShown()
        cues.play(HskMoment.TWICE)
    }
    ModalBottomSheet(
        onDismissRequest = onDismiss, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = Color.White, dragHandle = null, shape = RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp),
    ) {
        Column(
            Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).navigationBarsPadding().padding(bottom = 16.dp).testTag("streak-return"),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Box(Modifier.fillMaxWidth().height(300.dp)) {
                StoryHero(
                    pal = JourneyLook.WARM, scene = null, cue = "streak-return", motionOff = !motion, toWhite = true, pandaBottom = 0.dp,
                    modifier = Modifier.fillMaxSize(),
                    stage = {
                        PandaCompanion(
                            scene = PandaScene.Guide, cue = "streak-return", allowMotion = motion, startDelayMillis = 500,
                            modifier = Modifier.align(Alignment.BottomCenter).padding(bottom = 42.dp).size(166.dp, 183.dp),
                        )
                    },
                )
                JourneyBubble(stringResource(R.string.hsk_course_streak_journey_miss), Modifier.align(Alignment.TopCenter).padding(top = 18.dp))
                Box(
                    Modifier.align(Alignment.BottomCenter).offset(x = 96.dp, y = (-48).dp).rotate(8f).size(68.dp).background(Color.White, CircleShape).padding(5.dp)
                        .background(Color(0xFFF4C95D), CircleShape),
                    contentAlignment = Alignment.Center,
                ) { Text("2×", color = Color(0xFF3A2C08), fontSize = 25.sp, fontWeight = FontWeight.Black) }
            }
            Text(
                stringResource(R.string.moments_line_comeback),
                style = TextStyle(color = HybridLooks.Ink, fontSize = 27.sp, lineHeight = 32.sp, fontWeight = FontWeight.ExtraBold, textAlign = TextAlign.Center, lineBreak = LineBreak.Heading),
                modifier = Modifier.padding(horizontal = 20.dp).semantics { heading() },
            )
            Text(
                journeyText(R.string.hsk_course_streak_journey_boost, minutes), color = HybridLooks.InkSoft, fontSize = 18.sp, lineHeight = 24.sp,
                fontWeight = FontWeight.Bold, textAlign = TextAlign.Center, modifier = Modifier.padding(start = 24.dp, end = 24.dp, top = 8.dp),
            )
            HskPrimaryButton(
                text = stringResource(R.string.hsk_course_streak_journey_start).uppercase(), onClick = onStudy,
                modifier = Modifier.fillMaxWidth().padding(start = 20.dp, end = 20.dp, top = 22.dp).testTag("streak-return-start"),
            )
        }
    }
}
