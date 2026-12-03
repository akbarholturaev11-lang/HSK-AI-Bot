package com.pomp.hskai.lab

import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.Until
import com.pomp.hskai.lab.LabDevice.Companion.COURSE_LESSON
import com.pomp.hskai.lab.LabDevice.Companion.COURSE_TAB
import com.pomp.hskai.lab.LabDevice.Companion.OFFLINE_BANNER
import com.pomp.hskai.lab.LabDevice.Companion.STALE_BANNER
import org.junit.After
import org.junit.Test
import org.junit.runner.RunWith

/**
 * NXT-001 3.6: the app started without a network opens offline on the
 * learner's last course, and when the network returns it goes back online
 * by itself. The test never taps the banner.
 *
 * Precondition: the QA build is signed in to the lab backend with an
 * onboarded lab account (android/README.md, "Lab").
 */
@RunWith(AndroidJUnit4::class)
class AutomaticReconnectTest {
    private val lab = LabDevice()

    @After fun networkBack() {
        airplaneMode(false)
    }

    @Test fun theNetworkComingBackClearsOfflineWithoutATap() {
        lab.launchFromLauncher()
        checkNotNull(lab.find(COURSE_LESSON)) { "Course is not loaded:\n${lab.screenText()}" }

        airplaneMode(true)
        lab.shell("am force-stop ${lab.target}")
        lab.launchFromLauncher()
        checkNotNull(lab.find(OFFLINE_BANNER)) { "no offline banner without a network:\n${lab.screenText()}" }
        checkNotNull(lab.find(COURSE_LESSON)) { "offline start shows no course:\n${lab.screenText()}" }

        airplaneMode(false)
        val bannerGone = lab.device.wait(Until.gone(OFFLINE_BANNER), RECONNECT_TIMEOUT_MS)
        lab.check(bannerGone) { "the offline banner stayed after the network came back" }
        checkNotNull(lab.find(COURSE_TAB)) { "no Course after reconnecting:\n${lab.screenText()}" }
        checkNotNull(lab.find(COURSE_LESSON)) { "no lessons after reconnecting:\n${lab.screenText()}" }
        val fresh = lab.device.wait(Until.gone(STALE_BANNER), LabDevice.SCREEN_TIMEOUT_MS)
        lab.check(fresh) { "Course still says its data is offline" }
        lab.assertNoSystemErrorDialog()
    }

    private fun airplaneMode(on: Boolean) {
        lab.shell("cmd connectivity airplane-mode ${if (on) "enable" else "disable"}")
        val deadline = SystemClock.uptimeMillis() + NETWORK_SETTLE_MS
        // Wait until the default network matches, so the next step tests the app, not the radio.
        while (SystemClock.uptimeMillis() < deadline) {
            val hasNetwork = lab.shell("dumpsys connectivity").lineSequence()
                .any { it.trimStart().startsWith("Active default network:") && !it.contains("none") }
            if (hasNetwork != on) return
            SystemClock.sleep(250)
        }
    }

    private companion object {
        const val RECONNECT_TIMEOUT_MS = 45_000L
        const val NETWORK_SETTLE_MS = 20_000L
    }
}
