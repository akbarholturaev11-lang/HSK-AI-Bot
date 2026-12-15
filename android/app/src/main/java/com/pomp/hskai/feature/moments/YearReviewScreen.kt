package com.pomp.hskai.feature.moments

import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import com.pomp.hskai.data.api.YearReviewDto

/**
 * ALR-19/30: the year in review as story cards (see [StoryScreen]). It opens
 * by itself once in its window (20 – 31 December) and afterwards from the
 * course map badge; every number on its cards is the server's.
 */
@Composable
internal fun YearReviewScreen(
    review: YearReviewDto,
    report: (action: String, card: String) -> Unit,
    onDone: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val cards = remember(review) { YearReviewPlan.cards(review) }
    StoryScreen(
        key = review.key,
        period = StoryPeriod(StoryKind.YEAR, review.year),
        cards = cards,
        tiles = YearReviewPlan.tiles(review),
        days = review.days,
        report = report,
        onDone = onDone,
        tag = "year-review",
        modifier = modifier,
    )
}
