package com.pomp.hskai.widget

import android.Manifest
import android.appwidget.AppWidgetHost
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.os.Build
import android.os.Bundle
import android.os.ParcelFileDescriptor
import android.os.SystemClock
import android.util.SizeF
import android.view.View
import android.view.ViewGroup
import android.widget.Chronometer
import android.widget.TextView
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.work.WorkManager
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.R
import com.pomp.hskai.core.time.PhoneLook
import com.pomp.hskai.core.time.ServerClock
import java.time.ZonedDateTime
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/**
 * The learner's midnight on a real device, with its own alarms and jobs: the three widgets' last-hour clock
 * must be gone before it counts below zero. Android draws that clock itself, so no JVM test can see this.
 *
 * The phone's clock is never touched: the server's time in the widgets' store says that midnight is near.
 */
@RunWith(AndroidJUnit4::class)
class WidgetMidnightTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context = instrumentation.targetContext
    private val app = context.applicationContext as HskAiApplication
    private val manager = AppWidgetManager.getInstance(context)
    private val host = AppWidgetHost(context, 2359)
    private val placed = linkedMapOf<String, Int>()
    private val emulator = Build.HARDWARE in setOf("ranchu", "goldfish")

    @Before fun place() {
        assumeTrue("it puts the device to sleep and clears the widgets' store", emulator)
        shell("input keyevent KEYCODE_WAKEUP")
        instrumentation.uiAutomation.adoptShellPermissionIdentity(Manifest.permission.BIND_APPWIDGET)
        try {
            for (receiver in listOf(HskAiWidgetReceiver::class.java, StreakSmallWidgetReceiver::class.java,
                StreakMediumWidgetReceiver::class.java)) {
                val id = host.allocateAppWidgetId()
                val size = if (receiver == StreakMediumWidgetReceiver::class.java) SizeF(320f, 160f) else SizeF(170f, 210f)
                assertTrue(manager.bindAppWidgetIdIfAllowed(id, ComponentName(context, receiver), Bundle().apply {
                    putInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, size.width.toInt())
                    putInt(AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH, size.width.toInt())
                    putInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, size.height.toInt())
                    putInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, size.height.toInt())
                    if (Build.VERSION.SDK_INT >= 31)
                        putParcelableArrayList(AppWidgetManager.OPTION_APPWIDGET_SIZES, arrayListOf(size))
                }))
                placed[receiver.simpleName] = id
            }
        } finally { instrumentation.uiAutomation.dropShellPermissionIdentity() }
        // Android's own first update, then no network job: a refresh of this signed-out app clears the store.
        SystemClock.sleep(3_000)
        WidgetScheduler.schedule(context)
        listOf(WidgetScheduler.WORK_NAME, WidgetScheduler.BOUNDARY_WORK, WidgetScheduler.RECOVER_WORK)
            .forEach { WorkManager.getInstance(context).cancelUniqueWork(it).result.get() }
    }

    @After fun restore() {
        if (!emulator) return
        shell("dumpsys deviceidle unforce")
        shell("input keyevent KEYCODE_WAKEUP")
        shell("wm dismiss-keyguard")
        host.deleteHost()
        runBlocking { app.widgetStore.clear() }
        WidgetScheduler.cancel(context)
    }

    @Test fun aPhoneInDeepSleepPutsTheClockAwayBeforeMidnight() {
        startEvening(secondsToMidnight = 80)
        shell("input keyevent KEYCODE_SLEEP")
        val answer = shell("dumpsys deviceidle force-idle deep")
        await("deep sleep: $answer") { asleep(context) }
        val seen = watchOverMidnight()
        assertTrue("still asleep", asleep(context))
        for ((name, looks) in seen) assertTrue("$name keeps the streak while its clock is away: ${story(looks)}",
            looks.any { it.toMidnight > MIDNIGHT_LEAD_MILLIS && it.shown == null && it.words.any { word -> "7" in word } })
    }

    @Test fun aPhoneInUseChangesTheDayWithoutANegativeSecond() {
        startEvening(secondsToMidnight = 45)
        watchOverMidnight()
    }

    private class Look(val toMidnight: Long, val shown: Long?, val words: List<String>)

    private var midnight = 0L

    /** A streak of seven that ends tonight; the widgets run their clock, set by their own redraw. */
    private fun startEvening(secondsToMidnight: Long) = runBlocking {
        val now = ZonedDateTime.now().withHour(23).withMinute(59).withSecond(59).withNano(0).minusSeconds(secondsToMidnight - 1)
        val fetched = now.minusMinutes(50)
        app.widgetStore.linked(newSession = true)
        val epoch = app.widgetStore.read().epoch
        app.widgetStore.save(WidgetSnapshot(fetched.toInstant().toEpochMilli(), fetched.toLocalDate().toString(), now.zone.id,
            "hsk1", 6, 500, 7, false, false, countdown = true), epoch)
        val look = PhoneLook.of(app)
        app.widgetStore.hear(epoch, ServerClock.heard(now.toInstant().toEpochMilli(), look.elapsed, look))
        midnight = look.elapsed + secondsToMidnight * 1_000
        app.widgetCoordinator.render()
        for ((name, id) in placed) await("$name runs its clock") { look(id).shown != null }
    }

    /** Looks at all three until ten seconds after midnight. The view writes «−00:01» from one full second below zero. */
    private fun watchOverMidnight(): Map<String, List<Look>> {
        val seen = placed.keys.associateWith { mutableListOf<Look>() }
        while (SystemClock.elapsedRealtime() < midnight + 10_000) {
            for ((name, id) in placed) seen.getValue(name) += look(id)
            SystemClock.sleep(100)
        }
        for ((name, looks) in seen) {
            val last = looks.last { it.shown != null }
            val told = "$name: the clock was last seen ${last.toMidnight} ms before midnight; ${story(looks)}"
            println(told)
            assertTrue(told, requireNotNull(last.shown) > -1_000)
            assertTrue("$name has no clock after midnight", looks.last().shown == null)
        }
        return seen
    }

    /** Every change of what stood on the widget, for a person who reads the result. */
    private fun story(looks: List<Look>): String {
        fun Look.told() = if (shown != null) "clock" else words.filter { it.isNotBlank() }.distinct().joinToString("|")
        return looks.filterIndexed { index, look -> index == 0 || look.told() != looks[index - 1].told() }
            .joinToString("; ") { "${it.toMidnight} ms: ${it.told()}" }
    }

    /** The widget exactly as Android keeps it for the home screen at this moment. */
    private fun look(id: Int): Look {
        var look: Look? = null
        instrumentation.runOnMainSync {
            val view = host.createView(context, id, manager.getAppWidgetInfo(id))
            val now = SystemClock.elapsedRealtime()
            look = Look(midnight - now, view.findViewById<Chronometer>(R.id.presence_time)?.let { it.base - now }, words(view))
        }
        return look!!
    }

    private fun words(view: View): List<String> = when (view) {
        is ViewGroup -> (0 until view.childCount).flatMap { words(view.getChildAt(it)) }
        is TextView -> listOf(view.text.toString())
        else -> emptyList()
    }

    private fun await(what: String, done: () -> Boolean) {
        val end = SystemClock.elapsedRealtime() + 20_000
        while (!done()) { assertTrue(what, SystemClock.elapsedRealtime() < end); SystemClock.sleep(100) }
    }

    private fun shell(command: String): String = ParcelFileDescriptor.AutoCloseInputStream(
        instrumentation.uiAutomation.executeShellCommand(command)).bufferedReader().use { it.readText() }
}
