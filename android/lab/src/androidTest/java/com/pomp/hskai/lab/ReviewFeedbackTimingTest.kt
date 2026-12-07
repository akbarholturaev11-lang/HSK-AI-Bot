package com.pomp.hskai.lab

import android.graphics.Rect
import android.os.SystemClock
import android.util.Log
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import androidx.test.uiautomator.StaleObjectException
import androidx.test.uiautomator.UiObject2
import java.util.regex.Pattern
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/**
 * NXT-001 3.7, the 1.3-style timing: Tekshirish to the verdict in Mistakes
 * review, on whatever build is installed.
 *
 * Not a pass/fail test of speed: it answers every question of one round and
 * logs `HskLab: timing review_feedback_ms=<ms> question=<n>` for each, which
 * the host collects. The "server held" case is the host's: the lab backend
 * holds `/api/v3/android/mistakes/review/answer` while its hold file lists it
 * (android/README.md, "Lab"). The signed-in lab account needs recorded
 * mistakes (`seed-mistakes`). Runs only with `-e timing 1`.
 */
@RunWith(AndroidJUnit4::class)
class ReviewFeedbackTimingTest {
    private val lab = LabDevice()

    @Test
    fun mistakesReviewFeedbackTiming() {
        lab.requireTimingRun()
        // A fresh start on Course, wherever the last run left the app.
        lab.shell("am force-stop ${lab.target}")
        lab.launchFromLauncher()
        lab.tap(PRACTICE_TAB, "the Practice tab")
        lab.tapScrolling(MISTAKES_CARD, "the Mistakes card")
        lab.tap(START_REVIEW, "Boshlash")
        var answered = 0
        while (answered < MAX_QUESTIONS) {
            val check = checkButton() ?: break
            answer(check)
            lab.check(isEnabled(checkButton())) { "Tekshirish never became enabled" }
            val target = checkButton() ?: break
            val started = SystemClock.uptimeMillis()
            target.click()
            val clicked = SystemClock.uptimeMillis()
            val deadline = started + FEEDBACK_TIMEOUT_MS
            while (!lab.has(FEEDBACK) && SystemClock.uptimeMillis() < deadline) {
                // Poll as fast as the accessibility tree answers: the default
                // UiAutomator wait checks once a second.
            }
            val shown = SystemClock.uptimeMillis()
            lab.check(lab.has(FEEDBACK)) { "no verdict within ${FEEDBACK_TIMEOUT_MS} ms" }
            answered++
            Log.i(LabDevice.LOG_TAG, "timing review_feedback_ms=${shown - started} click_ms=${clicked - started} question=$answered")
            val last = lab.has(FINISH)
            lab.tap(FEEDBACK, "Keyingi / Yakunlash")
            if (last) break
        }
        assertTrue("no question was answered", answered > 0)
        lab.assertNoSystemErrorDialog()
    }

    private fun checkButton(): UiObject2? = lab.find(CHECK, 10_000L)?.let(::clickableOf)

    private fun isEnabled(node: UiObject2?): Boolean =
        try { node?.isEnabled == true } catch (_: StaleObjectException) { false }

    /**
     * Picks an answer: the lowest enabled control above the footer is an
     * answer option, or a tile in the pool under the sentence being built,
     * so laying tiles until Tekshirish is enabled builds any sentence.
     */
    private fun answer(check: UiObject2) {
        val footerTop = check.visibleBounds.top
        repeat(MAX_TILES) {
            if (isEnabled(checkButton())) return
            val candidate = try {
                lab.device.findObjects(By.pkg(lab.target).clickable(true).enabled(true))
                    .map { it to it.visibleBounds }
                    .filter { (_, bounds) -> bounds.bottom <= footerTop && bounds.height() > 0 }
                    .maxByOrNull { (_, bounds: Rect) -> bounds.centerY() }
                    ?.first
            } catch (_: StaleObjectException) {
                null
            } ?: return
            candidate.click()
            lab.device.waitForIdle()
        }
    }

    private fun clickableOf(node: UiObject2): UiObject2 {
        var clickable: UiObject2? = node
        while (clickable != null && !clickable.isClickable) clickable = clickable.parent
        return clickable ?: node
    }

    companion object {
        const val MAX_QUESTIONS = 30
        const val MAX_TILES = 12
        const val FEEDBACK_TIMEOUT_MS = 70_000L
        // Buttons may draw their label in capitals (TEKSHIRISH).
        fun label(text: String) = By.text(Pattern.compile(text, Pattern.CASE_INSENSITIVE))
        val PRACTICE_TAB = By.text("Mashq")
        val MISTAKES_CARD = By.text("Xatolarim")
        val START_REVIEW = label("Boshlash")
        val CHECK = label("Tekshirish")
        val FINISH = label("Yakunlash")
        val FEEDBACK = label("Keyingi|Yakunlash")
    }
}
