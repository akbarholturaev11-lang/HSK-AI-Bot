package com.pomp.hskai.feature.course

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.pomp.hskai.core.design.PompHskAiTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** The Panda of the path says whole lines: «Davom etamiz!» used to end at «Davom». */
@RunWith(AndroidJUnit4::class)
class PathPandaBubbleTest {
    @get:Rule val compose = createComposeRule()

    @Test fun everyLineIsShownWhole() {
        val lines = listOf("Davom etamiz!", "У тебя получится!", "Идома медиҳем!")
        compose.mainClock.autoAdvance = false
        compose.setContent {
            PompHskAiTheme {
                Column {
                    lines.forEachIndexed { index, line ->
                        Spacer(Modifier.height(40.dp))
                        PathPanda(text = line, leftBubble = index % 2 == 0, animationDelayMillis = 0)
                    }
                }
            }
        }
        compose.mainClock.advanceTimeByFrame()
        lines.forEach { line ->
            val found = mutableListOf<TextLayoutResult>()
            compose.onNodeWithText(line).performSemanticsAction(SemanticsActions.GetTextLayoutResult) { it(found) }
            val layout = found.single()
            assertEquals(line, 1, layout.lineCount)
            assertEquals(line, line.length, layout.getLineEnd(0, visibleEnd = true))
        }
    }
}
