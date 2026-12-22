package com.pomp.hskai.feature.rating

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.snapping.rememberSnapFlingBehavior
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.components.HskCenteredModal
import com.pomp.hskai.core.design.components.HskModalPrimaryButton
import com.pomp.hskai.core.design.components.PandaCompanion
import com.pomp.hskai.core.design.components.PandaScene
import com.pomp.hskai.core.design.components.rememberHskCues
import java.util.Calendar
import kotlinx.coroutines.launch

/** As on the server. */
private val AGES = 3..110

/** The wheel starts here, but the button waits until the learner turns it or taps this year. */
private const val START_AGE = 20

/** The Panda, one title and a wheel of years in a small window; it does not say which year leads where. */
@OptIn(ExperimentalFoundationApi::class)
@Composable
internal fun BirthYearQuestion(state: FriendsUiState, actions: FriendsActions) {
    val thisYear = remember { Calendar.getInstance().get(Calendar.YEAR) }
    val years = remember(thisYear) { (thisYear - AGES.last..thisYear - AGES.first).toList() }
    val start = years.indexOf(thisYear - START_AGE)
    val wheel = rememberLazyListState(initialFirstVisibleItemIndex = start)
    // Large text makes the rows higher, so a year is never cut.
    val row = with(LocalDensity.current) { 34.sp.toDp() }.coerceAtLeast(48.dp)
    val rowPx = with(LocalDensity.current) { row.roundToPx() }
    val at by remember(rowPx) {
        derivedStateOf {
            val half = if (wheel.firstVisibleItemScrollOffset * 2 >= rowPx) 1 else 0
            (wheel.firstVisibleItemIndex + half).coerceIn(years.indices)
        }
    }
    var picked by remember { mutableStateOf(false) }
    val cues = rememberHskCues()
    var last by remember { mutableIntStateOf(start) }
    LaunchedEffect(at) {
        if (at != start) picked = true
        if (at != last) cues.tick() // the wheel ticks under the finger
        last = at
    }
    val scope = rememberCoroutineScope()
    val title = stringResource(R.string.hsk_course_friends_age_title)
    HskCenteredModal(
        onDismissRequest = actions::closeSheet,
        modifier = Modifier.testTag("friends-sheet"),
        title = title,
        subtitle = stringResource(R.string.hsk_course_friends_age_hint),
        centeredHeader = true,
        maxWidth = 320.dp,
        onCloseClick = actions::closeSheet,
        closeContentDescription = stringResource(R.string.hsk_course_sheet_close_label),
        headerArt = { PandaCompanion(PandaScene.Wave, Modifier.size(88.dp, 97.dp)) },
        body = {
            Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.TopCenter) {
                Box(
                    Modifier
                        .offset(y = row)
                        .size(168.dp, row)
                        .background(PompColors.CinnabarSoft, RoundedCornerShape(14.dp)),
                )
                LazyColumn(
                    state = wheel,
                    flingBehavior = rememberSnapFlingBehavior(wheel),
                    contentPadding = PaddingValues(vertical = row),
                    modifier = Modifier
                        .width(168.dp)
                        .height(row * 3)
                        .testTag("birth-year")
                        .semantics {
                            contentDescription = title
                            stateDescription = years[at].toString()
                        },
                ) {
                    items(years.size) { index ->
                        val chosen = index == at
                        Box(
                            Modifier
                                .fillMaxWidth()
                                .height(row)
                                .clickable {
                                    picked = true
                                    scope.launch { wheel.animateScrollToItem(index) }
                                }
                                .semantics { selected = chosen },
                            contentAlignment = Alignment.Center,
                        ) {
                            Text(
                                text = years[index].toString(),
                                fontSize = if (chosen) 26.sp else 19.sp,
                                fontWeight = if (chosen) FontWeight.Bold else FontWeight.Medium,
                                color = if (chosen) PompColors.Ink else PompColors.InkSecondary,
                            )
                        }
                    }
                }
            }
            state.codeError?.let {
                Text(
                    text = stringResource(it),
                    style = MaterialTheme.typography.bodySmall,
                    color = PompColors.CinnabarInk,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite },
                )
            }
        },
        footer = {
            HskModalPrimaryButton(
                text = stringResource(R.string.hsk_common_action_continue),
                onClick = { actions.tellBirthYear(years[at]) },
                enabled = picked && !state.sending,
            )
        },
    )
}
