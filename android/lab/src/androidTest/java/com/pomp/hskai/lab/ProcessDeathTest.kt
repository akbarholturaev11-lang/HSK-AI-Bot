package com.pomp.hskai.lab

import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import com.pomp.hskai.lab.LabDevice.Companion.CONTINUE_PLAN
import com.pomp.hskai.lab.LabDevice.Companion.COURSE_LESSON
import com.pomp.hskai.lab.LabDevice.Companion.COURSE_TAB
import com.pomp.hskai.lab.LabDevice.Companion.LESSON_PROGRESS
import com.pomp.hskai.lab.LabDevice.Companion.LESSON_SETTINGS
import org.junit.After
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/**
 * NXT-001 3.6: the system kills the app in the background and the learner
 * comes back through the launcher. The app restores where they were, or at
 * least opens Course with their progress — never a blank screen or a crash.
 *
 * Precondition: the QA build is signed in to the lab backend with an
 * onboarded lab account (android/README.md, "Lab").
 */
@RunWith(AndroidJUnit4::class)
class ProcessDeathTest {
    private val lab = LabDevice()

    @Before fun openCourse() {
        lab.launchFromLauncher()
        leaveLessonIfOpen()
        lab.tap(COURSE_TAB, "the Course tab")
        checkNotNull(lab.find(COURSE_LESSON)) { "Course has no lessons:\n${lab.screenText()}" }
    }

    @After fun backToCourse() {
        leaveLessonIfOpen()
    }

    @Test fun courseComesBackWithProgressAfterProcessDeath() {
        lab.killInBackgroundAndRelaunch()

        assertCourseWithProgress()
        lab.assertNoSystemErrorDialog()
    }

    @Test fun aLessonComesBackOrLandsOnCourseAfterProcessDeath() {
        lab.tap(CONTINUE_PLAN, "the continue-plan button")
        checkNotNull(lab.find(LESSON_SETTINGS)) { "the lesson did not open:\n${lab.screenText()}" }
        checkNotNull(lab.find(LESSON_PROGRESS)) { "the lesson shows no step:\n${lab.screenText()}" }

        lab.killInBackgroundAndRelaunch()

        val deadline = SystemClock.uptimeMillis() + LabDevice.SCREEN_TIMEOUT_MS
        while (SystemClock.uptimeMillis() < deadline) {
            if (lab.has(LESSON_SETTINGS) && lab.has(LESSON_PROGRESS)) break
            if (lab.has(COURSE_TAB) && lab.has(COURSE_LESSON)) break
            SystemClock.sleep(200)
        }
        val inLesson = lab.has(LESSON_SETTINGS) && lab.has(LESSON_PROGRESS)
        val onCourse = lab.has(COURSE_TAB) && lab.has(COURSE_LESSON)
        if (!inLesson && !onCourse) fail("neither the lesson nor Course came back:\n${lab.screenText()}")
        lab.assertNoSystemErrorDialog()
    }

    private fun assertCourseWithProgress() {
        checkNotNull(lab.find(COURSE_TAB)) { "no Course tab after relaunch:\n${lab.screenText()}" }
        checkNotNull(lab.find(COURSE_LESSON)) { "Course came back without lessons:\n${lab.screenText()}" }
        // Progress is drawn: the streak and XP counters of the header.
        lab.check(lab.has(By.descStartsWith("XP:")) && lab.has(By.descStartsWith("Ketma-ket kunlar:"))) {
            "no progress header"
        }
    }

    private fun leaveLessonIfOpen() {
        if (!lab.has(LESSON_SETTINGS)) return
        lab.device.pressBack()
        lab.find(By.text("Chiqish"), 5_000)?.click()
        lab.device.wait(androidx.test.uiautomator.Until.hasObject(COURSE_TAB), 10_000)
    }
}
