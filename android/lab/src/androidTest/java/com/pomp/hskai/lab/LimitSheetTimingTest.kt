package com.pomp.hskai.lab

import android.os.SystemClock
import android.util.Log
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import androidx.test.uiautomator.BySelector
import java.util.regex.Pattern
import org.junit.Test
import org.junit.runner.RunWith

/**
 * NXT-001 3.7, the 1.3-style timing of the native limit sheet: from the tap
 * that hits a spent allowance to the sheet's structure, and to its prices.
 *
 * Run with `-e timing 1` on a free lab account whose Mistakes review
 * allowance is spent. The host may hold `/api/v3/android/subscription/` (the
 * prices) to show that the structure does not wait for them. Logs
 * `HskLab: timing limit_title_ms=<ms> limit_price_ms=<ms> loading_text=<bool>`.
 */
@RunWith(AndroidJUnit4::class)
class LimitSheetTimingTest {
    private val lab = LabDevice()

    @Test
    fun limitSheetStructureTiming() {
        lab.requireTimingRun()
        lab.shell("am force-stop ${lab.target}")
        lab.launchFromLauncher()
        lab.tap(ReviewFeedbackTimingTest.PRACTICE_TAB, "the Practice tab")
        lab.tapScrolling(ReviewFeedbackTimingTest.MISTAKES_CARD, "the Mistakes card")
        val start = lab.find(ReviewFeedbackTimingTest.START_REVIEW)
            ?: throw AssertionError("Boshlash is not on screen:\n${lab.screenText()}")
        var clickable = start
        while (!clickable.isClickable && clickable.parent != null) clickable = clickable.parent
        val started = SystemClock.uptimeMillis()
        clickable.click()
        val title = waitFor(LIMIT_TITLE, started)
        var loadingSeen = false
        var price: Long? = null
        val deadline = started + TIMEOUT_MS
        while (price == null && SystemClock.uptimeMillis() < deadline) {
            if (lab.has(LOADING_TEXT)) loadingSeen = true
            if (lab.has(PRICE)) price = SystemClock.uptimeMillis() - started
        }
        lab.check(title != null) { "the limit sheet never showed its title" }
        Log.i(LabDevice.LOG_TAG, "timing limit_title_ms=$title limit_price_ms=$price loading_text=$loadingSeen")
        lab.assertNoSystemErrorDialog()
    }

    private fun waitFor(selector: BySelector, started: Long): Long? {
        val deadline = started + TIMEOUT_MS
        while (SystemClock.uptimeMillis() < deadline) {
            if (lab.has(selector)) return SystemClock.uptimeMillis() - started
        }
        return null
    }

    companion object {
        const val TIMEOUT_MS = 30_000L
        val LIMIT_TITLE: BySelector = By.text("Limit tugadi")
        /** A plan price as the sheet draws it: "12.99". */
        val PRICE: BySelector = By.text(Pattern.compile("\\d+\\.\\d{2}"))
        val LOADING_TEXT: BySelector = By.text(Pattern.compile("(?i).*(yuklan|kuting|loading).*"))
    }
}
