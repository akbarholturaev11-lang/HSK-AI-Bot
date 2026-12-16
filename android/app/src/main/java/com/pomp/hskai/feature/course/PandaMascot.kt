package com.pomp.hskai.feature.course

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import com.pomp.hskai.core.design.components.PandaCompanion
import com.pomp.hskai.core.design.components.PandaScene

enum class PandaMood { Happy, Celebrate, Talk }

internal fun coursePandaScene(mood: PandaMood): PandaScene = when (mood) {
    PandaMood.Happy -> PandaScene.Course
    PandaMood.Celebrate -> PandaScene.Celebration
    PandaMood.Talk -> PandaScene.Attention
}

/** The canonical lesson Panda with its existing red course scarf. */
@Composable
fun CoursePandaMascot(
    modifier: Modifier = Modifier,
    mood: PandaMood = PandaMood.Happy,
    animationDelayMillis: Int = 0,
) {
    Box(modifier = modifier, contentAlignment = Alignment.Center) {
        PandaCompanion(
            scene = coursePandaScene(mood),
            modifier = Modifier.fillMaxSize(),
            startDelayMillis = animationDelayMillis,
        )
    }
}
