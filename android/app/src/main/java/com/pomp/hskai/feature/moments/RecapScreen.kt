package com.pomp.hskai.feature.moments

import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import com.pomp.hskai.data.api.CourseMomentDto

/**
 * ALR-20/30: the month's recap as story cards (see [StoryScreen]), from the
 * 25th to the end of the month. It opens by itself once and afterwards from
 * the course map badge; its facts come with the course home.
 */
@Composable
internal fun RecapScreen(
    moment: CourseMomentDto,
    report: (action: String, card: String) -> Unit,
    onDone: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val cards = remember(moment.key, moment.end) { RecapPlan.cards(moment) }
    StoryScreen(
        key = moment.key,
        period = StoryPeriod(StoryKind.MONTH, RecapPlan.year(moment), RecapPlan.month(moment)),
        cards = cards,
        tiles = RecapPlan.tiles(moment),
        days = moment.days,
        report = report,
        onDone = onDone,
        tag = "recap",
        modifier = modifier,
    )
}
