package com.pomp.hskai.feature.lesson

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.ShellShortest
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.core.design.components.shellHeight
import com.pomp.hskai.domain.model.BlocksTask
import com.pomp.hskai.domain.model.HanziBlock

/**
 * A listening card answered with syllables, the native twin of the `blocks` card
 * in `hsk-writing-card.js` (owner-approved mock-up A, sheet 2, 2026-12-22): the
 * phrase at two speeds, a line for the answer and a bank in which a used block
 * keeps its place. [onDraft] gets the whole line, or null while it is not full.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun LessonBlocks(
    task: BlocksTask,
    showPinyin: Boolean,
    isAnswered: Boolean,
    isAudioLoading: Boolean,
    onPlay: () -> Unit,
    onPlaySlow: () -> Unit,
    onDraft: (List<String>?) -> Unit,
) {
    val cues = rememberHskCues()
    var line by rememberSaveable(task.hanzi, stateSaver = listSaver<List<Int>, Int>(save = { it }, restore = { it })) { mutableStateOf(emptyList()) }
    val full = line.size == task.answer.size
    // The same step as `hsk-writing-card.css`: on a short phone the bank must not start under the button.
    val short = shellHeight() < ShellShortest
    fun change(next: List<Int>) {
        line = next
        cues.play(HskMoment.TILE)
        onDraft(next.takeIf { it.size == task.answer.size }?.map { task.blocks[it].hanzi })
    }
    Column(Modifier.fillMaxWidth()) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium)) {
            ShellSpeaker(loading = isAudioLoading, onClick = onPlay, size = if (short) 64.dp else 80.dp)
            SlowButton(enabled = !isAudioLoading, onClick = onPlaySlow)
        }
        Spacer(Modifier.height(if (short) 10.dp else PompSpacing.Large))
        HorizontalDivider(thickness = 2.dp, color = PompColors.Divider)
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterVertically),
            modifier = Modifier.fillMaxWidth().heightIn(min = if (short) 78.dp else 88.dp).padding(vertical = if (short) 6.dp else 10.dp).testTag(BLOCKS_LINE_TAG),
        ) {
            line.forEach { index -> HanziBlockTile(task.blocks[index], showPinyin, enabled = !isAnswered) { change(line - index) } }
        }
        HorizontalDivider(thickness = 2.dp, color = PompColors.Divider)
        Spacer(Modifier.height(if (short) 12.dp else PompSpacing.Large))
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
            modifier = Modifier.fillMaxWidth().testTag(BLOCKS_BANK_TAG),
        ) {
            task.blocks.forEachIndexed { index, block ->
                HanziBlockTile(block, showPinyin, enabled = !isAnswered && !full, ghost = index in line, dim = full) { change(line + index) }
            }
        }
    }
}

/** One syllable: its pinyin above its character. A [ghost] keeps a used block's place, a [dim] one has to wait. */
@Composable
private fun HanziBlockTile(
    block: HanziBlock,
    showPinyin: Boolean,
    enabled: Boolean,
    ghost: Boolean = false,
    dim: Boolean = false,
    onClick: () -> Unit,
) {
    val shape = RoundedCornerShape(15.dp)
    val edge = if (ghost) Color.Transparent else PompColors.Divider
    Box(Modifier.padding(bottom = 2.dp).alpha(if (dim && !ghost) .45f else 1f)) {
        Box(Modifier.matchParentSize().offset(y = 2.dp).clip(shape).background(edge))
        Surface(
            onClick = onClick,
            enabled = enabled && !ghost,
            shape = shape,
            color = if (ghost) PompColors.Divider else PompColors.PaperRaised,
            border = BorderStroke(2.dp, edge),
            modifier = Modifier.heightIn(min = 62.dp).widthIn(min = 58.dp)
                .then(if (ghost) Modifier.clearAndSetSemantics {} else Modifier),
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center,
                modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp).alpha(if (ghost) 0f else 1f),
            ) {
                if (showPinyin && block.pinyin.isNotBlank()) {
                    Text(block.pinyin, fontSize = 13.sp, lineHeight = 17.sp, fontWeight = FontWeight.Medium, color = PompColors.InkSecondary)
                }
                Text(block.hanzi, fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.SemiBold, fontSize = 25.sp, lineHeight = 31.sp, color = PompColors.Ink)
            }
        }
    }
}

@Composable
private fun SlowButton(enabled: Boolean, onClick: () -> Unit) {
    val shape = RoundedCornerShape(15.dp)
    Box(Modifier.padding(bottom = 4.dp)) {
        Box(Modifier.matchParentSize().offset(y = 4.dp).clip(shape).background(SlowEdge))
        Surface(onClick = onClick, enabled = enabled, shape = shape, color = SlowFace, modifier = Modifier.testTag(BLOCKS_SLOW_TAG)) {
            Box(Modifier.heightIn(min = 54.dp).widthIn(min = 88.dp).padding(horizontal = 16.dp, vertical = 8.dp), contentAlignment = Alignment.Center) {
                Text(stringResource(R.string.writing_card_blocks_slow), fontSize = 16.sp, lineHeight = 21.sp, fontWeight = FontWeight.ExtraBold, color = Color.White)
            }
        }
    }
}

/** The web's two browns; white on the face is 5.3:1 in both themes. */
private val SlowFace = Color(0xFF75695B)
private val SlowEdge = Color(0xFF51483E)

internal const val BLOCKS_LINE_TAG = "lesson-blocks-line"
internal const val BLOCKS_BANK_TAG = "lesson-blocks-bank"
internal const val BLOCKS_SLOW_TAG = "lesson-blocks-slow"
