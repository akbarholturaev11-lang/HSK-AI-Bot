package com.pomp.hskai.widget

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shadow
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.pomp.hskai.R
import com.pomp.hskai.data.api.WidgetLooksDto
import java.time.LocalDate

/**
 * The widget's Panda collection (ALR-22, owner task 2026-12-23): 20 scenes the
 * widget draws once today's lesson is done. Numbers, order and conditions are
 * the server's (`course_widget_looks.py`); the art is `scripts/widget_scene_art.mjs`.
 */
internal object WidgetScenes {
    /** Special lessons open these three; streak days open the others in order. */
    const val MORNING = 1
    const val EVENING = 2
    const val AFTER_FREEZE = 3

    val ART: Map<Int, Int> = mapOf(
        1 to R.drawable.widget_scene_1,
        2 to R.drawable.widget_scene_2,
        3 to R.drawable.widget_scene_3,
        4 to R.drawable.widget_scene_4,
        5 to R.drawable.widget_scene_5,
        6 to R.drawable.widget_scene_6,
        7 to R.drawable.widget_scene_7,
        8 to R.drawable.widget_scene_8,
        9 to R.drawable.widget_scene_9,
        10 to R.drawable.widget_scene_10,
        11 to R.drawable.widget_scene_11,
        12 to R.drawable.widget_scene_12,
        13 to R.drawable.widget_scene_13,
        14 to R.drawable.widget_scene_14,
        15 to R.drawable.widget_scene_15,
        16 to R.drawable.widget_scene_16,
        17 to R.drawable.widget_scene_17,
        18 to R.drawable.widget_scene_18,
        19 to R.drawable.widget_scene_19,
        20 to R.drawable.widget_scene_20,
    )

    private val KEY = Regex("widget-look:\\d{4}-\\d{2}-\\d{2}:\\d{1,2}")

    /** The open scenes this version can draw. */
    fun open(looks: WidgetLooksDto?): List<Int> =
        looks?.open?.keys.orEmpty().mapNotNull(String::toIntOrNull).filter(ART::containsKey).sorted()

    /** The server speaks of this very collection, so its page can be shown. */
    fun known(looks: WidgetLooksDto?): Boolean = looks != null && looks.total == ART.size

    /** The scene whose screen is still to be shown today, or null. */
    fun new(looks: WidgetLooksDto?): Int? =
        looks?.newest?.takeIf { it in open(looks) && looks.momentKey?.matches(KEY) == true }

    fun openedOn(looks: WidgetLooksDto, scene: Int): LocalDate? =
        looks.open[scene.toString()]?.let { runCatching { LocalDate.parse(it) }.getOrNull() }

    /**
     * The scene of [day]: exactly the new one on the day it was opened, all the
     * open ones in turn afterwards. One day keeps one scene, so a refresh or a
     * launcher restart never changes the picture.
     */
    fun of(day: LocalDate, snapshot: WidgetSnapshot?): Int? {
        val open = snapshot?.scenes.orEmpty().filter(ART::containsKey)
        if (open.isEmpty()) return null
        return snapshot?.newestScene?.takeIf { it in open && snapshot.newestSceneDay == day.toString() }
            ?: open[Math.floorMod(day.toEpochDay(), open.size.toLong()).toInt()]
    }
}

/** A scene as the widget draws it: the flame and the [days] above it, or the picture alone. */
@Composable
internal fun SceneCard(scene: Int, days: Int?, modifier: Modifier = Modifier) {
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
        Image(
            painterResource(WidgetScenes.ART.getValue(scene)),
            contentDescription = null,
            contentScale = ContentScale.Crop,
            modifier = Modifier.fillMaxSize(),
        )
        if (days != null) Row(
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
