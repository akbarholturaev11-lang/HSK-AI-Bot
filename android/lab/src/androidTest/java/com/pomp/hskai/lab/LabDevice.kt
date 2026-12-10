package com.pomp.hskai.lab

import android.content.Intent
import android.os.SystemClock
import android.util.Log
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.By
import androidx.test.uiautomator.BySelector
import androidx.test.uiautomator.StaleObjectException
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.UiObject2
import androidx.test.uiautomator.Until
import java.util.regex.Pattern
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue

/**
 * The installed HSK AI QA build, driven from outside its process.
 *
 * Lab accounts use the Uzbek interface, so screens are found by their Uzbek
 * text (the release build exposes no test tags to UiAutomator).
 */
class LabDevice {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    val device: UiDevice = UiDevice.getInstance(instrumentation)
    val target: String = InstrumentationRegistry.getArguments().getString("targetPackage") ?: DEFAULT_TARGET

    /**
     * Timing runs need an account prepared for them (seeded mistakes, or a
     * spent free allowance), so they are skipped unless asked for with
     * `-e timing 1`.
     */
    fun requireTimingRun() {
        assumeTrue(
            "a timing run: am instrument -e timing 1 (android/README.md, Lab)",
            InstrumentationRegistry.getArguments().getString("timing") == "1",
        )
    }

    fun shell(command: String): String = device.executeShellCommand(command).trim()

    fun pid(): String = shell("pidof $target")

    /** What the launcher does: bring back the task as Android left it, saved state included. */
    fun launchFromLauncher() {
        val context = instrumentation.context
        val intent = checkNotNull(context.packageManager.getLaunchIntentForPackage(target)) {
            "$target is not installed"
        }.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED)
        context.startActivity(intent)
        check(device.wait(Until.hasObject(By.pkg(target).depth(0)), LAUNCH_TIMEOUT_MS)) {
            "$target did not come to the front"
        }
    }

    /**
     * Real process death: the app goes to the background, the system kills
     * its process, and the learner comes back through the launcher.
     * ActivityScenario.recreate keeps the process and proves none of this.
     */
    fun killInBackgroundAndRelaunch() {
        val before = pid()
        assertTrue("$target is not running", before.isNotEmpty())
        device.pressHome()
        device.waitForIdle()
        val deadline = SystemClock.uptimeMillis() + KILL_TIMEOUT_MS
        while (pid().isNotEmpty() && SystemClock.uptimeMillis() < deadline) {
            shell("am kill $target")
            SystemClock.sleep(300)
        }
        assertTrue("the system did not kill $target in the background", pid().isEmpty())
        launchFromLauncher()
        assertNotEquals("the relaunch reused the old process", before, pid())
    }

    fun find(selector: BySelector, timeoutMs: Long = SCREEN_TIMEOUT_MS): UiObject2? =
        device.wait(Until.findObject(selector), timeoutMs)

    fun has(selector: BySelector): Boolean = device.hasObject(selector)

    fun tap(selector: BySelector, what: String, timeoutMs: Long = SCREEN_TIMEOUT_MS) {
        val node: UiObject2 = find(selector, timeoutMs)
            ?: throw AssertionError("$what is not on screen:\n${screenText()}")
        // Compose puts the click on the row that holds the text.
        var clickable: UiObject2? = node
        while (clickable != null && !clickable.isClickable) clickable = clickable.parent
        (clickable ?: node).click()
        device.waitForIdle()
    }

    /**
     * [tap] for a target below the fold on a small screen (the low-end
     * profile is 360×640 dp): scrolls the screen up a little at a time until
     * the target shows.
     */
    fun tapScrolling(selector: BySelector, what: String) {
        repeat(MAX_SCROLLS) {
            if (find(selector, SCROLL_LOOK_MS) != null) return tap(selector, what)
            val width = device.displayWidth
            val height = device.displayHeight
            device.swipe(width / 2, height * 7 / 10, width / 2, height * 4 / 10, SWIPE_STEPS)
            device.waitForIdle()
        }
        tap(selector, what)
    }

    /** Every text and description on screen, for failure messages. */
    fun screenText(): String {
        repeat(3) {
            try {
                return device.findObjects(By.pkg(target))
                    .flatMap { root -> collect(root) }
                    .distinct()
                    .joinToString(" | ")
            } catch (_: StaleObjectException) {
                // The screen changed while it was read; read it again.
            }
        }
        return "(the screen kept changing while it was read)"
    }

    /** Fails with what is on screen, read only when the check failed. */
    fun check(condition: Boolean, message: () -> String) {
        if (!condition) throw AssertionError("${message()}:\n${screenText()}")
    }

    private fun collect(node: UiObject2): List<String> =
        listOfNotNull(node.text, node.contentDescription).filter { it.isNotBlank() } +
            node.children.flatMap(::collect)

    /** A crash or ANR dialog anywhere on screen. */
    fun assertNoSystemErrorDialog() {
        val dialog = device.findObject(By.text(Pattern.compile(".*(keeps stopping|isn.t responding|has stopped).*")))
        assertTrue("system error dialog: ${dialog?.text}", dialog == null)
    }

    /** The host-side lab approver signs this device's pending link in as [telegramId]. */
    fun requestLinkApproval(telegramId: Long, fullName: String) {
        Log.i(LOG_TAG, "approve $telegramId $fullName")
    }

    companion object {
        const val DEFAULT_TARGET = "com.pomp.hskai.qa"
        const val LOG_TAG = "HskLab"
        const val LAUNCH_TIMEOUT_MS = 15_000L
        const val KILL_TIMEOUT_MS = 10_000L
        const val SCREEN_TIMEOUT_MS = 25_000L
        const val MAX_SCROLLS = 6
        const val SCROLL_LOOK_MS = 2_000L
        const val SWIPE_STEPS = 20

        // Uzbek interface strings of the screens the lab walks through.
        val COURSE_TAB: BySelector = By.text("Kurs")
        val PROFILE_TAB: BySelector = By.text("Profil")
        val RATING_TAB: BySelector = By.text("Reyting")
        /** A lesson card on the course map: "1-dars · 你好". */
        val COURSE_LESSON: BySelector = By.text(Pattern.compile("\\d+-dars.*"))
        val CONTINUE_PLAN: BySelector = By.text("Reja bo‘yicha davom etish")
        val LESSON_SETTINGS: BySelector = By.desc("Dars sozlamalari")
        /** The lesson's step counter: "3 / 18". */
        val LESSON_PROGRESS: BySelector = By.text(Pattern.compile("\\d+ / \\d+"))
        val OFFLINE_BANNER: BySelector = By.text("Internet yo‘q")
        val STALE_BANNER: BySelector = By.text("Oflayn ma'lumot — internet tiklanganda yangilanadi")
    }
}
