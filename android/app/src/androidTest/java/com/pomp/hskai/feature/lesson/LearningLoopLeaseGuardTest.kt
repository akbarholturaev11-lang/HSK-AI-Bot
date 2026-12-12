package com.pomp.hskai.feature.lesson

import android.accessibilityservice.AccessibilityService
import android.content.Context
import android.content.ContextWrapper
import android.net.ConnectivityManager
import android.os.Build
import android.os.ParcelFileDescriptor
import androidx.activity.ComponentActivity
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.lifecycle.Lifecycle
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.core.testing.bringActivityToForeground
import com.pomp.hskai.data.api.LoopReceiptDto
import com.pomp.hskai.data.learningloop.LearningLoopLease
import java.util.concurrent.atomic.AtomicInteger
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** Real Android events for D4; the deterministic lease and ViewModel cases are separate. */
@RunWith(AndroidJUnit4::class)
class LearningLoopLeaseGuardTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()

    private val instrumentation = InstrumentationRegistry.getInstrumentation()

    @Test fun backgroundAndRestoreInvalidateTheOriginalFirstDisplayPermission() {
        // Isolate lifecycle from network callbacks: only the real ON_STOP may interrupt this case.
        val context = object : ContextWrapper(compose.activity.applicationContext) {
            override fun getApplicationContext(): Context = this
            override fun getSystemService(name: String): Any? =
                if (name == Context.CONNECTIVITY_SERVICE) null else super.getSystemService(name)
        }
        val lease = LearningLoopLease().apply { setContext("background-attempt") }
        val interrupted = renderGuard(lease, context)
        val ticket = checkNotNull(lease.begin())
        val receipt = LoopReceiptDto(id = "pending-background", requestId = ticket.requestId)
        assertNotNull(lease.bind(ticket, receipt))
        val before = interrupted.get()

        assertTrue(instrumentation.uiAutomation.performGlobalAction(AccessibilityService.GLOBAL_ACTION_HOME))
        try {
            compose.waitUntil(timeoutMillis = 5_000) { interrupted.get() > before }
            assertFalse(compose.activity.lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED))
        } finally {
            compose.bringActivityToForeground()
        }

        assertFalse("Restoring the same task cannot revive its old ticket", lease.start(ticket, receipt.id))
        assertFreshRequestCanStart(lease)
    }

    @Test fun losingTheDefaultNetworkInvalidatesTheOriginalFirstDisplayPermission() {
        // Never change a physical phone's radios when someone runs a wider instrumentation suite.
        assumeTrue("Guest radio control is emulator-only", Build.HARDWARE in setOf("ranchu", "goldfish", "cuttlefish"))
        val manager = checkNotNull(compose.activity.getSystemService(ConnectivityManager::class.java))
        compose.waitUntil(timeoutMillis = 10_000) { manager.activeNetwork != null }
        val wifi = radioState("wifi_on")
        val mobile = radioState("mobile_data")
        val lease = LearningLoopLease().apply { setContext("network-attempt") }
        val interrupted = renderGuard(lease, compose.activity.applicationContext)
        val ticket = checkNotNull(lease.begin())
        val receipt = LoopReceiptDto(id = "pending-network", requestId = ticket.requestId)
        assertNotNull(lease.bind(ticket, receipt))
        val before = interrupted.get()

        try {
            shell("svc wifi disable")
            shell("svc data disable")
            compose.waitUntil(timeoutMillis = 15_000) { manager.activeNetwork == null }
            // Foreground throughout: this interruption must come from the actual network callback.
            assertEquals(Lifecycle.State.RESUMED, compose.activity.lifecycle.currentState)
            compose.waitUntil(timeoutMillis = 5_000) { interrupted.get() > before }
            assertFalse("A known lost network cannot leave an old ticket usable", lease.start(ticket, receipt.id))
        } finally {
            shell("svc data ${if (mobile) "enable" else "disable"}")
            shell("svc wifi ${if (wifi) "enable" else "disable"}")
            compose.waitUntil(timeoutMillis = 15_000) { manager.activeNetwork != null }
        }

        assertFreshRequestCanStart(lease)
    }

    private fun renderGuard(lease: LearningLoopLease, context: Context): AtomicInteger {
        val interrupted = AtomicInteger()
        compose.setContent {
            CompositionLocalProvider(LocalContext provides context) {
                LearningLoopLeaseGuard {
                    lease.invalidate()
                    interrupted.incrementAndGet()
                }
                Box(Modifier.fillMaxSize())
            }
        }
        compose.bringActivityToForeground()
        return interrupted
    }

    private fun assertFreshRequestCanStart(lease: LearningLoopLease) {
        val fresh = checkNotNull(lease.begin())
        val receipt = LoopReceiptDto(id = "fresh-receipt", requestId = fresh.requestId)
        assertNotNull(lease.bind(fresh, receipt))
        assertTrue(lease.start(fresh, receipt.id))
    }

    private fun radioState(key: String): Boolean {
        val value = shell("settings get global $key").trim()
        check(value == "0" || value == "1") { "Unknown initial guest radio state: $key" }
        return value == "1"
    }

    private fun shell(command: String): String = ParcelFileDescriptor.AutoCloseInputStream(
        instrumentation.uiAutomation.executeShellCommand(command),
    ).bufferedReader().use { it.readText() }
}
