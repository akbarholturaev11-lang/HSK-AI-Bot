package com.pomp.hskai.feature.moments

import android.content.res.Resources
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import com.pomp.hskai.R
import com.pomp.hskai.data.api.CourseMomentDto

/** The panda's line for a recap card; lessons, XP and words reuse the year's lines. */
internal fun recapLine(resources: Resources, moment: CourseMomentDto, story: YearStory): String {
    val n = story.number
    val week = moment.period == "week"
    return when (story.card) {
        YearCard.INTRO -> resources.getString(
            if (week) R.string.moments_recap_week_intro else R.string.moments_recap_month_intro,
        )
        YearCard.DAYS -> resources.getQuantityString(
            if (week) R.plurals.moments_recap_week_days else R.plurals.moments_recap_month_days, n, n,
        )
        YearCard.STREAK -> resources.getQuantityString(R.plurals.moments_recap_streak, n, n)
        YearCard.SHARE -> resources.getString(
            if (week) R.string.moments_recap_week_closing else R.string.moments_recap_month_closing,
        )
        else -> yearLine(resources, story)
    }
}

/** The big value: the period's label on the intro, else the number. */
internal fun recapBig(story: YearStory): String = when (story.card) {
    YearCard.SHARE -> ""
    YearCard.INTRO -> story.text.orEmpty()
    else -> story.number.toString()
}

/** What a card shares: its own line, the tiles for the share card, the label for the intro. */
internal fun recapShareText(resources: Resources, moment: CourseMomentDto, story: YearStory): String {
    val line = when (story.card) {
        YearCard.SHARE -> RecapPlan.tiles(moment)
            .joinToString(" · ") { "${it.number} ${yearTileLabel(resources, it)}" }
        YearCard.INTRO -> story.text.orEmpty()
        else -> recapLine(resources, moment, story)
    }
    return resources.getString(
        if (moment.period == "week") R.string.moments_recap_week_share_text else R.string.moments_recap_month_share_text,
        line,
    )
}

/**
 * ALR-20: the week's or the month's recap, with the same story cards as the
 * year in review. [report] sends `shown`, `share`, `close` and `done` with
 * the card they came from.
 */
@Composable
internal fun RecapScreen(
    moment: CourseMomentDto,
    report: (action: String, card: String) -> Unit,
    onDone: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val resources = LocalContext.current.resources
    val cards = remember(moment.key) { RecapPlan.cards(moment) }
    StoryCardsScreen(
        key = moment.key,
        cards = cards,
        big = { recapBig(it) },
        line = { recapLine(resources, moment, it) },
        tiles = RecapPlan.tiles(moment),
        shareText = { recapShareText(resources, moment, it) },
        report = report,
        onDone = onDone,
        tag = "recap",
        modifier = modifier,
    )
}
