package com.pomp.hskai.feature.practice

import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.feature.moments.ResultGroup
import com.pomp.hskai.feature.moments.ResultPage
import com.pomp.hskai.feature.moments.ResultRules
import com.pomp.hskai.feature.moments.accuracyFigure
import com.pomp.hskai.feature.moments.rememberResultScene
import com.pomp.hskai.feature.moments.scoreFigure
import com.pomp.hskai.feature.moments.xpFigure

/** Which scenes fit: a test that did not pass is encouraged, never celebrated. */
internal fun PracticeCompletionOutcome.resultGroup(): ResultGroup = when (kind) {
    PracticeCompletionKind.HSK_EXAM -> if (passed == false) ResultGroup.CALM else if (percent >= 100) ResultGroup.PERFECT else ResultGroup.GOOD
    // A level, not a mark: few right answers are no failure here.
    PracticeCompletionKind.PLACEMENT -> ResultGroup.GOOD
    else -> ResultRules.group(score, total)
}

/** A drill, a test or a mistakes review ends like a lesson in the shared card shell. */
@Composable
internal fun PracticeResultPage(
    outcome: PracticeCompletionOutcome,
    primary: String,
    onPrimary: () -> Unit,
    modifier: Modifier = Modifier,
    title: String? = null,
    text: String = "",
    bottomInset: Dp = 0.dp,
    frozenAt: Float? = null,
    extra: @Composable ColumnScope.() -> Unit = {},
) {
    val group = outcome.resultGroup()
    val cue = "practice-${outcome.kind}-${outcome.score}-${outcome.total}"
    val scene = rememberResultScene(cue, group)
    val exam = outcome.kind == PracticeCompletionKind.HSK_EXAM
    val failed = group == ResultGroup.CALM
    ResultPage(
        scene = scene,
        cue = cue,
        title = title ?: stringResource(
            when {
                failed -> R.string.exam_result_failed
                exam -> R.string.hsk_course_test_exam_passed
                else -> scene.drillTitle
            },
        ),
        text = text,
        figures = listOfNotNull(
            if (outcome.awardedXp > 0) xpFigure(outcome.awardedXp, sign = true) else null,
            if (outcome.total > 0) scoreFigure(outcome.score, outcome.total) else null,
            // No praise beside a test that did not pass; a placement has a level, not a mark.
            if (outcome.kind == PracticeCompletionKind.PLACEMENT || outcome.total <= 0) null
            else accuracyFigure(outcome.percent, stringResource(R.string.result_score).takeIf { failed }),
        ),
        primary = primary,
        onPrimary = onPrimary,
        modifier = modifier,
        sound = group != ResultGroup.CALM && group != ResultGroup.HARD,
        bottomInset = bottomInset,
        long = exam || outcome.wrongItems.isNotEmpty(),
        frozenAt = frozenAt,
        extra = extra,
    )
}
