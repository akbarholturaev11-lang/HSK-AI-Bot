package com.pomp.hskai.core.design.components

import com.pomp.hskai.feature.course.PandaMood
import com.pomp.hskai.feature.course.coursePandaScene
import com.pomp.hskai.feature.onboarding.LiPandaPose
import com.pomp.hskai.feature.onboarding.liPandaScene
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PandaSceneTest {
    @Test
    fun course_and_onboarding_keep_their_roles_and_costume() {
        assertEquals(PandaScene.Course, coursePandaScene(PandaMood.Happy))
        assertEquals(PandaScene.Attention, coursePandaScene(PandaMood.Talk))
        assertEquals(PandaScene.Celebration, coursePandaScene(PandaMood.Celebrate))
        val li = LiPandaPose.entries.map { pose -> pandaSceneArt(liPandaScene(pose)) }
        assertEquals(LiPandaPose.entries.size, li.toSet().size)
        assertTrue(li.all { it.scarf && it.mood == HskCharacterMood.Idle })
        assertEquals(PandaProp.Book, pandaSceneArt(liPandaScene(LiPandaPose.Read)).prop)
        assertEquals(PandaProp.Pencil, pandaSceneArt(liPandaScene(LiPandaPose.Write)).prop)
        assertEquals(PandaPaw.Wave, pandaSceneArt(liPandaScene(LiPandaPose.Wave)).paw)
    }

    @Test
    fun purchase_waiting_and_offer_art_do_not_signal_activation() {
        val pro = pandaSceneArt(PandaScene.Pro)
        val paid = pandaSceneArt(PandaScene.ProCelebration)
        val wait = pandaSceneArt(PandaScene.ProRead)
        val gift = pandaSceneArt(PandaScene.Gift)
        assertEquals(PandaProp.ProCard, pro.prop)
        assertEquals(PandaProp.Book, wait.prop)
        assertEquals(PandaProp.Gift, gift.prop)
        assertTrue(listOf(pro, paid, wait, gift).none { it.scarf })
        assertEquals(HskCharacterMood.Celebrate, paid.mood)
        assertFalse(listOf(pro, gift, wait).any { it.mood == HskCharacterMood.Celebrate })
    }

    @Test
    fun contextual_gestures_move_their_own_joint_then_settle() {
        val wave = PandaGesture.Wave
        val writing = PandaGesture.Write
        assertTrue(wave.poseAt(240f).leftArm > 10f)
        assertTrue(writing.poseAt(180f).rightArm < -10f)
        for (scene in PandaScene.entries) {
            val gesture = pandaSceneArt(scene).gesture
            assertTrue(gesture.durationMs in 0..2500)
            assertEquals(PandaPose(), gesture.poseAt(gesture.durationMs.toFloat()))
        }
    }
}
