package com.pomp.hskai.feature.optin

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.Shadow
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors

/** The colours of a drawn phone: pink for the offers, plain among the onboarding questions, grey for the quiet offer. */
internal enum class PhoneLook(private val rimLight: Long, private val wallLight: List<Long>, private val tileLight: Long) {
    PINK(0xFFF6C6BD, listOf(0xFFFFEDE8, 0xFFFFF6F0), 0xFFFBDAD3),
    PLAIN(0xFF8A7E70, listOf(0xFFFFEDE8, 0xFFFFF6F0), 0xFFFBDAD3),
    GREY(0xFFA9A196, listOf(0xFFF3EEE4), 0xFFE7DFD0);

    val rim: Color @Composable get() = if (PompColors.IsDark) PompColors.Divider else Color(rimLight)
    val wall: List<Color>
        @Composable get() = (if (PompColors.IsDark) listOf(PompColors.PaperRaised) else wallLight.map(::Color)) + PompColors.Paper
    val tile: Color
        @Composable get() = when {
            !PompColors.IsDark -> Color(tileLight)
            this == GREY -> PompColors.Divider
            else -> PompColors.CinnabarSoft
        }
}

/**
 * The upper part of a phone that fades out towards the buttons. Decoration for
 * the eye, silent for the screen reader: the words beside it say the same.
 */
@Composable
internal fun DrawnPhone(
    look: PhoneLook,
    edge: Dp,
    corner: Dp,
    /** Where the fade begins and ends, as shares of the phone's height. */
    fade: Pair<Float, Float>,
    modifier: Modifier = Modifier,
    /** A fixed height the screen may cut off; without it the phone ends with its content. */
    height: Dp? = null,
    content: @Composable BoxScope.() -> Unit,
) {
    val rim = look.rim
    val wall = look.wall
    val shape = RoundedCornerShape(topStart = corner, topEnd = corner)
    Box(
        modifier
            .clearAndSetSemantics { }
            .graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }
            .drawWithContent {
                drawContent()
                val end = if (height == null) size.height else size.height.coerceAtMost(height.toPx())
                drawRect(
                    Brush.verticalGradient(fade.first to Color.Black, fade.second to Color.Transparent, endY = end),
                    blendMode = BlendMode.DstIn,
                )
            },
        contentAlignment = Alignment.TopCenter,
    ) {
        Box(
            Modifier
                .fillMaxWidth()
                .then(if (height == null) Modifier else Modifier.height(height))
                .background(rim, shape)
                // No rim below: there the phone fades out.
                .padding(start = edge, end = edge, top = edge)
                .clip(RoundedCornerShape(topStart = corner - edge, topEnd = corner - edge))
                .background(Brush.verticalGradient(wall)),
            content = content,
        )
    }
}

/** Three columns of blank tiles; [first] stands in the first two of them, two rows high. */
@Composable
internal fun PhoneTiles(
    look: PhoneLook,
    gap: Dp,
    rows: Int,
    modifier: Modifier = Modifier,
    first: (@Composable () -> Unit)? = null,
) {
    BoxWithConstraints(modifier.fillMaxWidth()) {
        val cell = (maxWidth - gap * 2) / 3
        val tile = look.tile
        @Composable fun Tile() = Spacer(Modifier.size(cell).background(tile, RoundedCornerShape(24)))
        Column(verticalArrangement = Arrangement.spacedBy(gap)) {
            if (first != null) {
                Row(horizontalArrangement = Arrangement.spacedBy(gap)) {
                    Box(Modifier.size(cell * 2 + gap)) { first() }
                    Column(verticalArrangement = Arrangement.spacedBy(gap)) { repeat(2) { Tile() } }
                }
            }
            repeat(if (first == null) rows else rows - 2) {
                Row(horizontalArrangement = Arrangement.spacedBy(gap)) { repeat(3) { Tile() } }
            }
        }
    }
}

/** The approved scenes by number (`scripts/widget_scene_art.mjs`); this version draws these. */
internal val WIDGET_SCENES = mapOf(
    4 to R.drawable.widget_scene_4,
    5 to R.drawable.widget_scene_5,
    6 to R.drawable.widget_scene_6,
    8 to R.drawable.widget_scene_8,
    12 to R.drawable.widget_scene_12,
    18 to R.drawable.widget_scene_18,
    20 to R.drawable.widget_scene_20,
)

/** One widget of the drawn phone: a scene with the flame and the days above it. */
@Composable
internal fun SceneCard(scene: Int, days: Int, modifier: Modifier = Modifier) {
    val shape = RoundedCornerShape(19)
    BoxWithConstraints(
        modifier
            .aspectRatio(1f)
            .shadow(6.dp, shape, ambientColor = Color(0x66211D17), spotColor = Color(0x66211D17))
            .clip(shape),
    ) {
        val side = maxWidth
        // A picture of a widget: its number keeps its place in it at every font size.
        val number = with(LocalDensity.current) { (side * 0.2f).toSp() }
        Image(painterResource(WIDGET_SCENES.getValue(scene)), contentDescription = null, modifier = Modifier.fillMaxSize())
        Row(
            Modifier.align(Alignment.TopCenter).offset(y = side * 0.075f),
            horizontalArrangement = Arrangement.spacedBy(side * 0.03f),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Image(
                painterResource(R.drawable.widget_scene_flame),
                contentDescription = null,
                modifier = Modifier.size(side * 0.15f, side * 0.17f),
            )
            Text(
                days.toString(),
                color = Color.White,
                style = TextStyle(
                    fontSize = number,
                    lineHeight = number,
                    fontWeight = FontWeight.ExtraBold,
                    shadow = Shadow(Color(0x2E000000), Offset(0f, 2f), 6f),
                ),
            )
        }
    }
}
