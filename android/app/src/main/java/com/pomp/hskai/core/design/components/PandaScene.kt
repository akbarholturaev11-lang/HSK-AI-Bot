package com.pomp.hskai.core.design.components

import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext

/** Contextual styling, never a source of access, offer, learning or reward state. */
internal enum class PandaScene {
    Course, Attention, Celebration, Guide, Thinking, Wave, Point, Read, Write, Cheer, Hug,
    Pro, ProCelebration, ProRead, Gift,
}

internal enum class PandaProp { None, Notebook, Pencil, Book, ProCard, Gift }
internal enum class PandaPaw { Rest, Wave, Point, Hug }

internal data class PandaSceneArt(
    val gesture: PandaGesture,
    val mood: HskCharacterMood = HskCharacterMood.Idle,
    val prop: PandaProp = PandaProp.None,
    val paw: PandaPaw = PandaPaw.Rest,
    val scarf: Boolean = false,
)

internal fun pandaSceneArt(scene: PandaScene): PandaSceneArt = when (scene) {
    PandaScene.Course -> PandaSceneArt(PandaGesture.LookLeft, scarf = true)
    PandaScene.Attention -> PandaSceneArt(PandaGesture.Listen, paw = PandaPaw.Point, scarf = true)
    PandaScene.Celebration -> PandaSceneArt(PandaGesture.Streak, HskCharacterMood.Celebrate, scarf = true)
    PandaScene.Guide -> PandaSceneArt(PandaGesture.Wave, prop = PandaProp.Pencil, paw = PandaPaw.Wave, scarf = true)
    PandaScene.Thinking -> PandaSceneArt(PandaGesture.Think, prop = PandaProp.Notebook, scarf = true)
    PandaScene.Wave -> PandaSceneArt(PandaGesture.Wave, paw = PandaPaw.Wave, scarf = true)
    PandaScene.Point -> PandaSceneArt(PandaGesture.Point, paw = PandaPaw.Point, scarf = true)
    PandaScene.Read -> PandaSceneArt(PandaGesture.Think, prop = PandaProp.Book, scarf = true)
    PandaScene.Write -> PandaSceneArt(PandaGesture.Write, prop = PandaProp.Pencil, scarf = true)
    // Encouragement while choosing a goal is not an earned lesson celebration.
    PandaScene.Cheer -> PandaSceneArt(PandaGesture.Hold, paw = PandaPaw.Wave, scarf = true)
    PandaScene.Hug -> PandaSceneArt(PandaGesture.Hold, paw = PandaPaw.Hug, scarf = true)
    PandaScene.Pro -> PandaSceneArt(PandaGesture.Hold, prop = PandaProp.ProCard)
    PandaScene.ProCelebration -> PandaSceneArt(PandaGesture.Streak, HskCharacterMood.Celebrate)
    PandaScene.ProRead -> PandaSceneArt(PandaGesture.Think, prop = PandaProp.Book)
    PandaScene.Gift -> PandaSceneArt(PandaGesture.Hold, prop = PandaProp.Gift)
}

/** One bounded cue using the lesson Panda's geometry and draw-only clock. */
@Composable
internal fun PandaCompanion(
    scene: PandaScene,
    modifier: Modifier = Modifier,
    cue: Any? = null,
    allowMotion: Boolean = true,
    startDelayMillis: Int = 0,
) {
    val context = LocalContext.current
    val motionOff = remember(context) { hskMotionOff(context) }
    val art = pandaSceneArt(scene)
    PandaLessonStage(
        gesture = if (motionOff || !allowMotion) PandaGesture.Still else art.gesture,
        mood = art.mood,
        reactionKey = cue,
        modifier = modifier,
        art = art,
        startDelayMillis = startDelayMillis,
    )
}
