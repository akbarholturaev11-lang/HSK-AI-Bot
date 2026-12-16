package com.pomp.hskai.core.design.components

import android.graphics.Bitmap
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.size
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.unit.dp
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class PandaSceneRenderTest {
    @get:Rule val compose = createComposeRule()

    @Test
    fun reducedMotion_uses_identical_faces_with_distinct_wardrobes() {
        val scenes = listOf(PandaScene.Course, PandaScene.Guide, PandaScene.Pro, PandaScene.Gift)
        compose.setContent {
            Column {
                scenes.forEach { scene ->
                    PandaCompanion(
                        scene = scene,
                        allowMotion = false,
                        modifier = Modifier.size(96.dp, 106.dp).background(Color.White).testTag(scene.name),
                    )
                }
            }
        }
        fun capture(scene: PandaScene): Bitmap =
            compose.onNodeWithTag(scene.name).captureToImage().asAndroidBitmap()

        val course = capture(PandaScene.Course)
        for (scene in scenes.drop(1)) {
            val variant = capture(scene)
            assertTrue(scene.name, faceCrop(course).sameAs(faceCrop(variant)))
            assertFalse(scene.name, course.sameAs(variant))
        }
        assertFalse(capture(PandaScene.Pro).sameAs(capture(PandaScene.Gift)))
    }

    private fun faceCrop(image: Bitmap): Bitmap = Bitmap.createBitmap(
        image, image.width * 3 / 10, image.height / 5, image.width * 4 / 10, image.height / 4,
    )
}
