package com.pomp.hskai.feature.foundation

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.heightIn
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.res.stringResource
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompSpacing
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.vectorResource
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompTextStyles

@Composable
internal fun FoundationStepPill(index: Int, total: Int, label: String, modifier: Modifier = Modifier) {
    Surface(color = PompColors.CinnabarSoft, shape = RoundedCornerShape(999.dp), modifier = modifier) {
        Row(
            modifier = Modifier.padding(horizontal = PompSpacing.Medium, vertical = PompSpacing.Small),
            horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = "${index + 1} / ${total.coerceAtLeast(1)}",
                style = MaterialTheme.typography.labelSmall.copy(fontSize = 11.sp, fontWeight = FontWeight.Bold),
                color = PompColors.CinnabarInk,
            )
            if (label.isNotBlank()) Text(
                text = label,
                style = MaterialTheme.typography.labelSmall.copy(fontSize = 11.sp, fontWeight = FontWeight.Bold),
                color = PompColors.CinnabarInk,
            )
        }
    }
}

@Composable
internal fun FoundationHero(example: FoundationExample, title: String, text: String, modifier: Modifier = Modifier) {
    Column(modifier = modifier, horizontalAlignment = Alignment.CenterHorizontally) {
        if (example.zh.isNotBlank()) Text(
            text = example.zh,
            style = PompTextStyles.hanziLarge.copy(fontSize = 72.sp, lineHeight = 76.sp),
            color = PompColors.Ink,
            textAlign = TextAlign.Center,
        )
        if (example.pinyin.isNotBlank()) {
            Spacer(Modifier.height(PompSpacing.Small))
            Text(
                text = example.pinyin,
                style = MaterialTheme.typography.titleMedium.copy(fontSize = 21.sp, fontWeight = FontWeight.SemiBold),
                color = PompColors.CinnabarInk,
                textAlign = TextAlign.Center,
            )
        }
        if (title.isNotBlank()) {
            Spacer(Modifier.height(PompSpacing.Large))
            Text(
                text = title,
                style = MaterialTheme.typography.headlineSmall.copy(fontSize = 22.sp, lineHeight = 28.sp, fontWeight = FontWeight.Medium),
                color = PompColors.Ink,
                textAlign = TextAlign.Center,
            )
        }
        if (text.isNotBlank()) {
            Spacer(Modifier.height(PompSpacing.Small))
            Text(
                text = text,
                style = MaterialTheme.typography.bodyLarge,
                color = PompColors.InkSecondary,
                textAlign = TextAlign.Center,
            )
        }
    }
}

@Composable
internal fun FoundationCircularAudio(onClick: () -> Unit, modifier: Modifier = Modifier) {
    Box(modifier = modifier, contentAlignment = Alignment.Center) {
        Surface(
            onClick = onClick,
            color = PompColors.CinnabarSoft,
            shape = CircleShape,
            modifier = Modifier.size(64.dp),
        ) {
            Box(contentAlignment = Alignment.Center) {
                Icon(ImageVector.vectorResource(R.drawable.ic_phosphor_speaker_high), stringResource(R.string.lesson_play_audio), tint = PompColors.CinnabarInk, modifier = Modifier.size(24.dp))
            }
        }
    }
}

@Composable
internal fun FoundationPartsGrid(
    examples: List<FoundationExample>,
    onPlayExample: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier, verticalArrangement = Arrangement.spacedBy(PompSpacing.Medium)) {
        examples.chunked(if (LocalDensity.current.fontScale >= 1.5f) 1 else 2).forEach { rowExamples ->
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium)) {
                rowExamples.forEach { example ->
                    FoundationMiniCard(
                        example = example,
                        modifier = Modifier.weight(1f),
                        hanziSize = 42,
                        verticalPadding = 17,
                        onClick = { if (example.zh.isNotBlank()) onPlayExample(example.zh) },
                    )
                }
                if (rowExamples.size == 1 && LocalDensity.current.fontScale < 1.5f) Spacer(Modifier.weight(1f))
            }
        }
    }
}

@Composable
internal fun FoundationToneGrid(
    examples: List<FoundationExample>,
    onPlayExample: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    BoxWithConstraints(modifier.fillMaxWidth()) {
        val columns = if (maxWidth < 360.dp || LocalDensity.current.fontScale >= 1.5f) 2 else 4
        Column(verticalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
            examples.take(4).chunked(columns).forEach { row ->
                Row(horizontalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
                    row.forEach { example ->
                        FoundationMiniCard(example, Modifier.weight(1f), 24, 12) {
                            example.zh.ifBlank { example.pinyin }.takeIf { it.isNotBlank() }?.let(onPlayExample)
                        }
                    }
                    repeat(columns - row.size) { Spacer(Modifier.weight(1f)) }
                }
            }
        }
    }
}

@Composable
internal fun FoundationWinRow(text: String, mastered: Boolean, modifier: Modifier = Modifier) {
    Surface(
        color = if (mastered) PompColors.JadeSoft else PompColors.PaperRaised,
        shape = RoundedCornerShape(13.dp),
        border = BorderStroke(1.dp, if (mastered) PompColors.Jade.copy(alpha = 0.20f) else PompColors.Divider),
        modifier = modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = PompSpacing.Medium, vertical = PompSpacing.Medium),
            horizontalArrangement = Arrangement.spacedBy(PompSpacing.Medium),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (mastered) Icon(
                imageVector = ImageVector.vectorResource(R.drawable.ic_phosphor_check),
                contentDescription = null,
                tint = if (mastered) PompColors.Jade else PompColors.InkSecondary,
                modifier = Modifier.size(24.dp),
            ) else Spacer(Modifier.size(24.dp))
            Text(
                text = text,
                style = MaterialTheme.typography.labelLarge.copy(fontSize = 13.sp, fontWeight = FontWeight.SemiBold),
                color = if (mastered) PompColors.JadeInk else PompColors.InkSecondary,
            )
        }
    }
}

@Composable
internal fun FoundationSandhiCard(
    card: FoundationCard,
    writtenLabel: String,
    naturalLabel: String,
    onPlayAudio: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val example = card.example
    Column(modifier = modifier, horizontalAlignment = Alignment.CenterHorizontally) {
        if (card.title.isNotBlank()) {
            Text(
                text = card.title,
                style = MaterialTheme.typography.headlineSmall.copy(fontSize = 22.sp, lineHeight = 28.sp, fontWeight = FontWeight.Medium),
                color = PompColors.Ink,
                textAlign = TextAlign.Center,
            )
        }
        if (card.text.isNotBlank()) {
            Spacer(Modifier.height(PompSpacing.Small))
            Text(
                text = card.text,
                style = MaterialTheme.typography.bodyLarge,
                color = PompColors.InkSecondary,
                textAlign = TextAlign.Center,
            )
        }
        if (example != null) {
            Spacer(Modifier.height(PompSpacing.Large))
            if (example.zh.isNotBlank()) Text(
                text = example.zh,
                style = PompTextStyles.hanziLarge.copy(fontSize = 72.sp, lineHeight = 76.sp),
                color = PompColors.Ink,
                textAlign = TextAlign.Center,
            )
            if (example.pinyin.isNotBlank()) {
                Spacer(Modifier.height(PompSpacing.Small))
                Text(
                    text = example.pinyin,
                    style = MaterialTheme.typography.titleMedium.copy(fontSize = 21.sp, fontWeight = FontWeight.SemiBold),
                    color = PompColors.CinnabarInk,
                    textAlign = TextAlign.Center,
                )
            }
            if (example.translation.isNotBlank()) {
                Spacer(Modifier.height(PompSpacing.Small))
                Text(
                    text = example.translation,
                    style = MaterialTheme.typography.bodyLarge,
                    color = PompColors.InkSecondary,
                    textAlign = TextAlign.Center,
                )
            }
        }
        Spacer(Modifier.height(PompSpacing.Medium))
        Surface(
            color = PompColors.PaperRaised,
            shape = RoundedCornerShape(16.dp),
            border = BorderStroke(1.dp, PompColors.Divider),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(Modifier.padding(PompSpacing.Large), verticalArrangement = Arrangement.spacedBy(PompSpacing.Small)) {
                Text(
                    text = "${example?.pinyin.orEmpty()} — $writtenLabel",
                    color = PompColors.InkSecondary,
                    style = MaterialTheme.typography.bodyLarge,
                )
                Text(
                    text = "${card.naturalPinyin} — $naturalLabel",
                    color = PompColors.InkSecondary,
                    style = MaterialTheme.typography.bodyLarge,
                )
            }
        }
        if (card.audioText.isNotBlank()) {
            Spacer(Modifier.height(PompSpacing.Large))
            FoundationCircularAudio(onClick = onPlayAudio)
            Spacer(Modifier.height(PompSpacing.XSmall))
        }
    }
}

@Composable
private fun FoundationMiniCard(
    example: FoundationExample,
    modifier: Modifier,
    hanziSize: Int,
    verticalPadding: Int,
    onClick: () -> Unit,
) {
    Surface(
        color = PompColors.PaperRaised,
        shape = RoundedCornerShape(if (hanziSize >= 40) 16.dp else 13.dp),
        border = BorderStroke(1.dp, PompColors.Divider),
        onClick = onClick,
        modifier = modifier.heightIn(min = 48.dp),
    ) {
        Column(
            modifier = Modifier.padding(horizontal = PompSpacing.Small, vertical = PompSpacing.Medium),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            if (example.zh.isNotBlank()) Text(
                text = example.zh,
                style = PompTextStyles.hanziSmall.copy(fontSize = hanziSize.sp, lineHeight = (hanziSize * 1.35f).sp),
                color = PompColors.Ink,
                textAlign = TextAlign.Center,
            )
            if (example.pinyin.isNotBlank()) Text(
                text = example.pinyin,
                style = MaterialTheme.typography.labelMedium.copy(
                    fontSize = 16.sp,
                    fontWeight = FontWeight.SemiBold,
                ),
                color = PompColors.CinnabarInk,
                textAlign = TextAlign.Center,
            )
            if (example.translation.isNotBlank()) {
                Spacer(Modifier.height(PompSpacing.XSmall))
                Text(
                    text = example.translation,
                    style = MaterialTheme.typography.labelSmall.copy(fontSize = 16.sp),
                    color = PompColors.InkSecondary,
                    textAlign = TextAlign.Center,
                )
            }
        }
    }
}
