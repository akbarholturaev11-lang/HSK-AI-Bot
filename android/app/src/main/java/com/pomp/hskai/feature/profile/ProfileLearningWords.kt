package com.pomp.hskai.feature.profile

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Repeat
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.data.api.LoopCollectionDto
import com.pomp.hskai.data.api.LoopCollectionScopeDto
import com.pomp.hskai.data.api.LoopWordDto
import com.pomp.hskai.feature.rating.ratingLevelLabel

/**
 * «So'zlarim» (Learning Loop D5), in the place of the accuracy rings: one main
 * number (words met, out of the level's list), a bar, one secondary line and
 * the words due for review. Numbers are observed lower bounds; nothing here
 * says a word is "learned".
 */
@Composable
internal fun ProfileLearningWords(
    words: LoopCollectionDto,
    loading: Boolean,
    onRefresh: () -> Unit,
    onReview: () -> Unit,
) {
    val view = remember(words) { profileWordsView(words) }
    val target = if (view.total > 0) (view.seen.toFloat() / view.total).coerceIn(0f, 1f) else 0f
    val fill = remember { Animatable(0f) }
    LaunchedEffect(target) { fill.animateTo(target, animationSpec = tween(durationMillis = 550)) }
    Column(modifier = Modifier.fillMaxWidth().testTag("profile-words")) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = stringResource(R.string.hsk_course_learning_loop_words_title),
                style = MaterialTheme.typography.labelLarge.copy(fontSize = 13.sp),
                fontWeight = FontWeight.SemiBold,
                color = PompColors.InkSecondary,
                modifier = Modifier.weight(1f),
            )
            IconButton(onClick = onRefresh, enabled = !loading, modifier = Modifier.size(40.dp).testTag("profile-words-refresh")) {
                Icon(
                    Icons.Filled.Refresh,
                    contentDescription = stringResource(R.string.hsk_course_learning_loop_refresh),
                    tint = PompColors.InkSecondary,
                    modifier = Modifier.size(18.dp),
                )
            }
        }
        Surface(
            color = PompColors.PaperRaised,
            shape = RoundedCornerShape(16.dp),
            border = BorderStroke(1.dp, PompColors.Divider),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(
                modifier = Modifier.background(
                    Brush.linearGradient(listOf(PompColors.JadeSoft, PompColors.PaperRaised, PompColors.GoldSoft.copy(alpha = 0.65f))),
                ).padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = (if (view.bounded) "≥" else "") + view.seen,
                        fontSize = 28.sp,
                        lineHeight = 32.sp,
                        fontWeight = FontWeight.Bold,
                        color = PompColors.Ink,
                    )
                    if (view.total > 0) {
                        Text(
                            text = "/ ${view.total}",
                            fontSize = 15.sp,
                            color = PompColors.InkSecondary,
                            modifier = Modifier.padding(bottom = 3.dp),
                        )
                    }
                }
                Text(
                    text = stringResource(R.string.hsk_course_learning_loop_words_seen) + " · " +
                        stringResource(R.string.hsk_course_learning_loop_scope).replace("{scope}", view.scope),
                    style = MaterialTheme.typography.bodySmall,
                    color = PompColors.InkSecondary,
                )
                if (view.total > 0) {
                    LinearProgressIndicator(
                        progress = { fill.value },
                        color = PompColors.Jade,
                        trackColor = PompColors.Divider,
                        modifier = Modifier.fillMaxWidth().height(9.dp).clip(RoundedCornerShape(5.dp)),
                        gapSize = 0.dp,
                        drawStopIndicator = {},
                    )
                }
                if (view.checked > 0) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Icon(Icons.Filled.CheckCircle, null, tint = PompColors.JadeInk, modifier = Modifier.size(14.dp))
                        Text(
                            text = stringResource(R.string.hsk_course_learning_loop_words_checked).replace("{count}", "${view.checked}"),
                            style = MaterialTheme.typography.bodySmall,
                            color = PompColors.InkSecondary,
                        )
                    }
                }
                if (view.due.isNotEmpty()) {
                    Text(
                        text = stringResource(R.string.hsk_course_learning_loop_words_due),
                        style = MaterialTheme.typography.labelLarge,
                        color = PompColors.Ink,
                    )
                    view.due.forEach { word -> DueWord(word) }
                } else if (view.seen == 0) {
                    Text(
                        text = stringResource(R.string.hsk_course_learning_loop_words_empty),
                        style = MaterialTheme.typography.bodySmall,
                        color = PompColors.InkSecondary,
                    )
                }
                Surface(
                    onClick = onReview,
                    color = PompColors.CinnabarSoft,
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp).testTag("profile-words-review"),
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 11.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Icon(Icons.Filled.Repeat, null, tint = PompColors.CinnabarInk, modifier = Modifier.size(16.dp))
                        Text(
                            text = stringResource(R.string.hsk_course_learning_loop_review_due),
                            style = MaterialTheme.typography.labelLarge,
                            color = PompColors.CinnabarInk,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun DueWord(word: LoopWordDto) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        Text(word.zh, fontSize = 18.sp, fontWeight = FontWeight.SemiBold, color = PompColors.Ink)
        if (word.pinyin.isNotBlank()) Text(word.pinyin, fontSize = 13.sp, color = PompColors.CinnabarInk)
        if (word.translation.isNotBlank()) {
            Text(word.translation, fontSize = 13.sp, color = PompColors.InkSecondary, maxLines = 1, modifier = Modifier.weight(1f, fill = false))
        }
    }
}

/** What the block shows, derived once per read (the web's `loopWordsBody`). */
internal data class ProfileWordsView(
    val seen: Int,
    val total: Int,
    val checked: Int,
    val bounded: Boolean,
    val scope: String,
    val due: List<LoopWordDto>,
)

internal fun profileWordsView(words: LoopCollectionDto): ProfileWordsView {
    val scope = words.scope
    val seen = words.exposedWords.coerceAtLeast(0)
    return ProfileWordsView(
        seen = seen,
        total = words.vocabularyWords.coerceAtLeast(0),
        checked = words.skillCounts["recognition_choice"]?.assessedWords?.coerceAtLeast(0) ?: 0,
        bounded = scope.receiptHistory == "bounded" || scope.completionHistory == "bounded" || scope.vocabularyLimitReached,
        scope = scopeLabel(scope),
        due = words.items.filter { word -> word.zh.isNotBlank() && word.modes.values.any { it.dueForReview } }.take(MAX_DUE),
    )
}

internal fun scopeLabel(scope: LoopCollectionScopeDto): String {
    val levels = if (scope.kind != "current_band" && scope.levels.isNotEmpty()) scope.levels else listOf(scope.level)
    return levels.filter { it.isNotBlank() }.joinToString(", ") { ratingLevelLabel(it) }
}

private const val MAX_DUE = 4
