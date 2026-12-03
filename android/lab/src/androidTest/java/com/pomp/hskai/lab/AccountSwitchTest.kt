package com.pomp.hskai.lab

import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.By
import androidx.test.uiautomator.BySelector
import androidx.test.uiautomator.Direction
import com.pomp.hskai.lab.LabDevice.Companion.COURSE_LESSON
import com.pomp.hskai.lab.LabDevice.Companion.COURSE_TAB
import com.pomp.hskai.lab.LabDevice.Companion.PROFILE_TAB
import com.pomp.hskai.lab.LabDevice.Companion.RATING_TAB
import java.util.regex.Pattern
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/**
 * NXT-001 3.6: one learner leaves the phone and another signs in, without
 * the app being restarted. Nothing of the first account — its course, its
 * profile, its place in the rating — may be shown to the second, not even
 * for a frame while the new account loads.
 *
 * A device belongs to one account at a time, so the switch is the real one:
 * Settings → Privacy → "Bu qurilmani uzish", then Telegram sign-in, which the
 * host-side lab approver confirms for the other lab account.
 *
 * Precondition: two onboarded lab accounts on different course levels, named
 * "Lab A" and "Lab B", one of them signed in (android/README.md, "Lab").
 */
@RunWith(AndroidJUnit4::class)
class AccountSwitchTest {
    private val lab = LabDevice()
    private val args = InstrumentationRegistry.getArguments()
    private val accounts = listOf(
        LabAccount(args.getString("labAccountA")?.toLong() ?: 990_000_001L, "Lab A"),
        LabAccount(args.getString("labAccountB")?.toLong() ?: 990_000_002L, "Lab B"),
    )

    @Test fun theNextAccountNeverSeesThePreviousOnesData() {
        lab.launchFromLauncher()
        dismissPrompts()
        lab.tap(COURSE_TAB, "the Course tab")
        checkNotNull(lab.find(COURSE_LESSON)) { "Course is not loaded:\n${lab.screenText()}" }
        val previousLevel = courseLevel()
        lab.tap(PROFILE_TAB, "the Profile tab")
        val previous = accounts.firstOrNull { lab.find(By.text(it.name), 10_000) != null }
            ?: error("no lab account is signed in:\n${lab.screenText()}")
        val next = accounts.first { it != previous }

        unlinkThisDevice()
        lab.tap(By.text("Telegram"), "the Telegram sign-in button")
        lab.requestLinkApproval(next.telegramId, next.name)
        SystemClock.sleep(APPROVAL_SETTLE_MS)
        lab.launchFromLauncher()

        // From sign-in until the next account's course is on screen, sample
        // every frame-ish: the previous level must never be drawn.
        val deadline = SystemClock.uptimeMillis() + SIGN_IN_TIMEOUT_MS
        var nextLevel: String? = null
        while (SystemClock.uptimeMillis() < deadline) {
            dismissPrompts()
            if (lab.has(COURSE_TAB)) {
                val level = lab.device.findObject(LEVEL)?.text
                assertNotEquals("the previous account's course ($previousLevel) was shown to ${next.name}",
                    previousLevel, level)
                if (level != null && lab.has(COURSE_LESSON)) {
                    nextLevel = level
                    break
                }
            }
            SystemClock.sleep(SAMPLE_MS)
        }
        checkNotNull(nextLevel) { "${next.name} did not reach Course:\n${lab.screenText()}" }

        lab.tap(PROFILE_TAB, "the Profile tab")
        checkNotNull(lab.find(By.text(next.name))) { "Profile does not show ${next.name}:\n${lab.screenText()}" }
        assertFalse("Profile still shows ${previous.name}", lab.has(By.text(previous.name)))

        lab.tap(RATING_TAB, "the Rating tab")
        // Both lab accounts may share a league; the list must at least be the new session's own.
        checkNotNull(lab.find(By.desc(next.name))) { "Rating does not list ${next.name}:\n${lab.screenText()}" }
        lab.tap(COURSE_TAB, "the Course tab")
        assertEquals(nextLevel, courseLevel())
        lab.assertNoSystemErrorDialog()
    }

    private fun courseLevel(): String =
        lab.find(LEVEL)?.text ?: error("Course shows no level:\n${lab.screenText()}")

    private fun unlinkThisDevice() {
        lab.tap(By.desc("Sozlamalar"), "Profile settings")
        scrollTo(By.text("Maxfiylik va xavfsizlik"))
        lab.tap(By.text("Maxfiylik va xavfsizlik"), "Privacy and security")
        lab.tap(By.text("Bu qurilmani uzish"), "the unlink row")
        // The confirmation repeats the title on its button; it is the last match.
        val deadline = SystemClock.uptimeMillis() + LabDevice.SCREEN_TIMEOUT_MS
        var matches = lab.device.findObjects(By.text("Bu qurilmani uzish"))
        while (matches.size < 2 && SystemClock.uptimeMillis() < deadline) {
            SystemClock.sleep(SAMPLE_MS)
            matches = lab.device.findObjects(By.text("Bu qurilmani uzish"))
        }
        lab.check(matches.size > 1) { "no unlink confirmation" }
        matches.last().click()
        checkNotNull(lab.find(By.text("Telegram"))) { "the sign-in screen did not open:\n${lab.screenText()}" }
    }

    private fun scrollTo(selector: BySelector) {
        repeat(6) {
            if (lab.has(selector)) return
            lab.device.findObject(By.scrollable(true))?.scroll(Direction.DOWN, 0.8f)
            lab.device.waitForIdle()
        }
        lab.check(lab.has(selector)) { "$selector is not in Settings" }
    }

    /** Daily prompts (widget, notifications) that may cover the tabs after a sign-in. */
    private fun dismissPrompts() {
        lab.device.findObject(By.text("Hozir emas"))?.click()
    }

    private data class LabAccount(val telegramId: Long, val name: String)

    private companion object {
        val LEVEL: BySelector = By.text(Pattern.compile("(N?HSK) \\d"))
        const val APPROVAL_SETTLE_MS = 3_000L
        const val SIGN_IN_TIMEOUT_MS = 45_000L
        const val SAMPLE_MS = 120L
    }
}
