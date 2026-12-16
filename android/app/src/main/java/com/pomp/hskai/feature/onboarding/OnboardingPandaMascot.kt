package com.pomp.hskai.feature.onboarding

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import com.pomp.hskai.core.design.components.PandaCompanion
import com.pomp.hskai.core.design.components.PandaScene

/** The same lesson Panda carries the Li onboarding scarf and workbook. */
@Composable
internal fun OnboardingPandaMascot(
    reactionKey: Int = 0,
    motionEnabled: Boolean = true,
    happy: Boolean = true,
    modifier: Modifier = Modifier,
) {
    Box(modifier = modifier, contentAlignment = Alignment.Center) {
        PandaCompanion(
            scene = when {
                happy -> PandaScene.Guide
                reactionKey > 0 -> PandaScene.Write
                else -> PandaScene.Thinking
            },
            cue = reactionKey,
            modifier = Modifier.fillMaxSize(),
            allowMotion = motionEnabled,
        )
    }
}
