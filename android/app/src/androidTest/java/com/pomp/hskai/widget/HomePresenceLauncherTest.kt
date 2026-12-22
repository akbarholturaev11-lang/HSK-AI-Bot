package com.pomp.hskai.widget

import android.accessibilityservice.AccessibilityServiceInfo
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Rect
import android.os.Build
import android.os.ParcelFileDescriptor
import android.os.SystemClock
import android.view.KeyEvent
import android.view.accessibility.AccessibilityNodeInfo
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import com.pomp.hskai.AppActivity
import com.pomp.hskai.BuildConfig
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.i18n.AppLocale
import com.pomp.hskai.core.network.ApiResult
import java.io.File
import java.time.ZonedDateTime
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.encodeToJsonElement
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.FixMethodOrder
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.MethodSorters

/**
 * Opt-in checks of the 2x1/4x2 cards and the state icons on the system launcher
 * of an owned emulator, with the isolated synthetic QA APK (`-e presenceHost true`).
 *
 * Every state is seeded into the real store and drawn by the real renderer with
 * an explicit time, so one run walks the whole day without touching the clock.
 * Contact sheets of what the launcher really showed land in the output folder.
 * Run it in airplane mode: a refresh of this signed-out install clears the seeded state.
 */
@RunWith(AndroidJUnit4::class)
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
class HomePresenceLauncherTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context = instrumentation.targetContext
    private val app get() = context.applicationContext as HskAiApplication
    private val ui get() = instrumentation.uiAutomation
    private val manager get() = AppWidgetManager.getInstance(context)
    private val output by lazy {
        File(context.getExternalFilesDir(null), InstrumentationRegistry.getArguments()
            .getString("presenceOutput") ?: "home-presence-qa").apply { mkdirs() }
    }

    @Before fun isolate() {
        assumeTrue(InstrumentationRegistry.getArguments().getString("presenceHost") == "true")
        check(BuildConfig.QA_BUILD && BuildConfig.APPLICATION_ID.endsWith(".qa")) { "Use the isolated QA build" }
        check(Build.HARDWARE in setOf("ranchu", "goldfish")) { "Use the owned QA emulator" }
        // A signed-in install would refresh from its server over the seeded states.
        check(runBlocking { app.authRepository.authenticatedSession() } is ApiResult.Failure) { "Use a signed-out QA install" }
        ui.serviceInfo = ui.serviceInfo.apply { flags = flags or AccessibilityServiceInfo.FLAG_REPORT_VIEW_IDS }
    }

    @After fun restore() = runBlocking {
        if (InstrumentationRegistry.getArguments().getString("presenceHost") != "true") return@runBlocking
        app.appSettings.clearLessonResume(LEVEL, LESSON)
        app.widgetStore.clear()
        HomePresenceRenderer.renderAll(app)
        quiet()
    }

    @Test fun a_everyLookIsDrawnByTheLauncherInThreeLanguages() = runBlocking {
        PresenceSize.entries.forEach(::place)
        quiet()
        showBothCards()
        for (language in AppLanguage.entries) {
            AppLocale.sync(context, language)
            assertEquals(language, AppLocale.current(context))
            // A locale change makes the launcher rebind and return to its first page.
            SystemClock.sleep(3_000)
            showBothCards()
            val rows = mutableListOf<Pair<String, List<Bitmap>>>()
            for ((state, looks) in HomePresence.CATALOG) looks.forEachIndexed { index, look ->
                val name = "$state.$index.${look.pose}"
                val now = seed(state, index)
                val frame = HomePresenceRenderer.renderAll(app, now)
                assertEquals(name, state, frame.state)
                assertEquals(name, "medium.$state.$index", frame.medium.key)
                val words = words(frame)
                await("$language $name shows $words") {
                    // The launcher may return to its first page after any rebind.
                    if (hosts().size < 2) showBothCards()
                    val shown = appTexts()
                    words.all { it in shown }
                }
                SystemClock.sleep(250) // the launcher applies images in the same pass; let it draw
                rows += name to bothCards("$language $name", listOf(words(frame.medium), words(frame.small)))
                // An offline card asks for one refresh at once; let it end before the next seed.
                if (state == "offline" || state == "signed_out") quiet()
            }
            assertEquals(HomePresence.CATALOG.values.sumOf { it.size }, rows.size)
            sheet("looks-${language.androidTag}", rows)
        }
    }

    @Test fun b_theIconFollowsOnlyWhenAllowedAndStaysOneEntry() = runBlocking {
        quiet()
        val seen = linkedSetOf<String>()
        for (state in HomePresence.CATALOG.keys) {
            val frame = HomePresenceRenderer.renderAll(app, seed(state, 0, dynamicIcon = true, live = true))
            val wanted = if (state == "signed_out" || state == "offline") LauncherIcons.DEFAULT else frame.icon
            assertEquals(state, wanted, LauncherIcons.current(context))
            assertOneEntry(LauncherIcons.VARIANTS.getValue(wanted))
            if (seen.add(wanted)) {
                // The launcher learns about the switch from a package broadcast; give it time to redraw.
                home(); SystemClock.sleep(4_000); capture("icon-$wanted-home")
                drawer(); SystemClock.sleep(2_000); capture("icon-$wanted-drawer")
                home()
                // Otherwise the two pictures would show some other icon than their name says.
                assertEquals("$state after the pictures", wanted, LauncherIcons.current(context))
            }
            // As above: let the refresh these two ask for end before the next seed.
            if (state == "offline" || state == "signed_out") quiet()
        }
        assertEquals(LauncherIcons.VARIANTS.keys, seen)

        // The server's answer alone decides: the same state without it is the brand icon.
        val frame = HomePresenceRenderer.renderAll(app, seed("final", 0, dynamicIcon = false))
        assertEquals("at_risk", frame.icon)
        assertEquals(LauncherIcons.DEFAULT, LauncherIcons.current(context))
        assertOneEntry(LauncherIcons.VARIANTS.getValue(LauncherIcons.DEFAULT))
    }

    @Test fun c_theIconNeverSwitchesWhileTheAppIsOpen() = runBlocking {
        quiet()
        HomePresenceRenderer.renderAll(app, seed("waiting", 0, dynamicIcon = true, live = true))
        assertEquals("waiting", LauncherIcons.current(context))
        // The state entry must open the app exactly as the brand entry does.
        val monitor = instrumentation.addMonitor(AppActivity::class.java.name, null, false)
        context.startActivity(requireNotNull(context.packageManager.getLaunchIntentForPackage(context.packageName))
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        val opened = instrumentation.waitForMonitorWithTimeout(monitor, 15_000)
        instrumentation.removeMonitor(monitor)
        assertNotNull("The state icon did not open the app", opened)
        await("the app is started") { AppForeground.isStarted() }
        assertEquals("waiting", LauncherIcons.sync(context, "at_risk"))
        assertEquals("waiting", LauncherIcons.current(context))
        home()
        await("the app is in the background") { !AppForeground.isStarted() }
        assertEquals("at_risk", LauncherIcons.sync(context, "at_risk"))
        instrumentation.runOnMainSync { opened.finish() }
    }

    /**
     * Puts [state] with look [index] into the real store and returns the time it belongs to.
     * An icon switch makes Android ask the widgets for an update, which draws with the wall
     * clock: a [live] state is therefore true right now, by its study time, not by the time.
     */
    private suspend fun seed(state: String, index: Int, dynamicIcon: Boolean = false, live: Boolean = false): ZonedDateTime {
        val completed = state in setOf("secured", "new_streak", "comeback", "milestone")
        val due = state in setOf("waiting", "evening", "late", "final", "lesson_paused")
        val today = ZonedDateTime.now()
        val now = if (live) today else when (state) { // the personal time is 19:00, so the steps are 20:39, 22:18 and 23:15
            "evening" -> today.withHour(21).withMinute(0)
            "late" -> today.withHour(22).withMinute(30)
            "final" -> today.withHour(23).withMinute(30)
            else -> if (due) today.withHour(19).withMinute(20) else today.withHour(12).withMinute(0)
        }.withSecond(0).withNano(0)
        val day = now.toLocalDate()
        val studyTime = if (live) liveStudyTime(state, now) else "19:00"
        app.appSettings.clearLessonResume(LEVEL, LESSON)
        if (state == "signed_out") { app.widgetStore.clear(); return now }
        // A look is a pure function of the install key, so draw keys until it is this one's turn.
        do app.widgetStore.linked(newSession = true)
        while (HomePresence.pick(app.widgetStore.read().epoch, day, state) != index)
        if (state == "offline") return now
        if (state == "lesson_paused") app.appSettings.setLessonResumeIndex(LEVEL, LESSON, 3)

        val streak = when (state) {
            "calm", "waiting", "evening", "late", "final", "lesson_paused" -> 4
            "frozen", "secured" -> 5
            "new_streak", "comeback" -> 1
            "milestone" -> 30
            else -> 0
        }
        val awayDays = mapOf("inactive_1" to 10L, "inactive_2" to 40L, "inactive_3" to 120L)[state] ?: 1L
        val epoch = app.widgetStore.read().epoch
        val raw = Json.encodeToJsonElement(WidgetPersonalContext(
            version = 2, policyVersion = "smart-widget-context-v2", binding = "a".repeat(64), requestEpoch = epoch,
            revision = 1, generatedAt = now.minusMinutes(1).toInstant().toString(),
            validUntil = day.plusDays(1).atStartOfDay(now.zone).toInstant().toString(),
            level = LEVEL, track = "hsk20", localDay = day.toString(), timezoneName = now.zone.id,
            completedParts = LESSON - 1, totalParts = 100, verifiedTodayXp = if (completed) 20 else 0, goalXp = 20,
            goalState = if (completed) "met" else "not_proven", planCompleted = false,
            timeLocal = if (completed) null else studyTime, timeSource = if (completed) "unknown" else "saved",
            timeReason = "qa_fixture",
            phase = if (completed) "completed" else if (due) "study_time_reached" else "before_study",
            reason = if (completed) "goal_completed" else if (due) "personal_time_reached" else "before_personal_time",
            action = if (completed) "course" else "continue", lessonOrder = if (completed) null else LESSON,
            coverageLimits = emptyList(), calibrationVersion = null, dispatchAllowed = false,
            actionRequiresAuthorization = true, lastObservedStudyAt = now.minusDays(awayDays).toInstant().toString()))
        val snapshot = WidgetSnapshot(
            fetchedAtMillis = now.toInstant().toEpochMilli(), localDay = day.toString(), zoneId = now.zone.id,
            level = LEVEL, lessonOrder = LESSON, xp = if (state == "first_lesson") 0 else 500, streak = streak,
            dayComplete = completed, foundationRequired = state == "foundation", personalContext = raw,
            streakRecordedToday = completed,
            special = mapOf("streak_broken" to "streak_broken", "new_streak" to "new_user", "comeback" to "comeback")[state],
            specialStreak = if (state == "streak_broken") 9 else streak,
            repairUntil = if (state == "repairable") day.plusDays(1).toString() else null,
            repairStreak = if (state == "repairable") 12 else 0,
            recentDays = (4L downTo 0L).map { back ->
                val kind = when {
                    back == 0L -> if (completed) "studied" else "none"
                    back > (if (completed) streak - 1 else streak) -> "none"
                    back == 1L && state == "frozen" -> "freeze"
                    else -> "studied"
                }
                WidgetRecentDay(day.minusDays(back).toString(), kind)
            }, dynamicIcon = dynamicIcon)
        val ticket = requireNotNull(app.widgetStore.beginRefresh(epoch))
        assertTrue("$state was refused by the store", app.widgetStore.savePersonal(snapshot, raw, ticket, now))
        return now
    }

    /** The study time that puts [now] inside the step of [state] (steps at 33, 66 and 85% of the rest of the day). */
    private fun liveStudyTime(state: String, now: ZonedDateTime): String {
        val minute = now.hour * 60 + now.minute
        val share = when (state) { "evening" -> .5; "late" -> .75; "final" -> .92; else -> .15 }
        val start = if (state == "calm") minute + 20 else Math.round((minute - share * 1440) / (1 - share)).toInt()
        check(start in 0 until 1440) { "Run the icon check in a time zone where it is 22:10-23:30 now" }
        return "%02d:%02d".format(java.util.Locale.ROOT, start / 60, start % 60)
    }

    /** The texts both cards must show for [frame], in the language on screen. */
    private fun words(frame: PresenceFrame): Set<String> =
        words(frame.small) + words(frame.medium) + listOfNotNull(frame.small.count?.toString())

    private fun words(card: PresenceCard): Set<String> {
        val localized = AppLocale.wrap(context)
        return (if (card.count == null) listOf(card.headline ?: card.line) else listOf(card.line, card.headline))
            .mapNotNull { it?.let { text -> HomePresenceResources.text(localized, text) } }
            .filter { it.isNotEmpty() }.toSet()
    }

    /** Pins one card through the launcher's own dialog, unless it is already placed. */
    private fun place(size: PresenceSize) {
        if (HomePresenceRenderer.ids(context, size).isNotEmpty()) return
        assertTrue(manager.isRequestPinAppWidgetSupported)
        ActivityScenario.launch(AppActivity::class.java).use {
            assertTrue(manager.requestPinAppWidget(ComponentName(context, size.receiver), null, null))
            var add: AccessibilityNodeInfo? = null
            await("the launcher offers $size") {
                add = nodes(ui.rootInActiveWindow).firstOrNull { node ->
                    visible(node) && node.isClickable && node.text?.toString()?.lowercase() in ADD_LABELS
                }
                add != null
            }
            capture("pin-${size.name.lowercase()}")
            assertTrue(requireNotNull(add).performAction(AccessibilityNodeInfo.ACTION_CLICK))
            await("$size is placed") { HomePresenceRenderer.ids(context, size).isNotEmpty() }
        }
    }

    /**
     * The pin events and the first refresh have run; nothing may redraw with the wall clock from here.
     *
     * One far job stays queued: with an empty queue WorkManager disables its own receiver, Android
     * reports the package as changed and asks the widgets for an update, and the refresh that follows
     * finds this install signed out and clears the seeded state. A learner's queue is never empty.
     * The schedule version stays too, so such an update does not start the hourly refresh again.
     */
    private fun quiet() {
        val work = WorkManager.getInstance(context)
        work.enqueueUniqueWork(HOLD_WORK, ExistingWorkPolicy.KEEP, OneTimeWorkRequestBuilder<WidgetRefreshWorker>()
            .setInitialDelay(1, TimeUnit.DAYS).setInputData(workDataOf(WidgetScheduler.RENDER_ONLY to true)).build()).result.get()
        SystemClock.sleep(2_000)
        WidgetScheduler.schedule(context)
        listOf(WidgetScheduler.WORK_NAME, WidgetScheduler.BOUNDARY_WORK, WidgetScheduler.RECOVER_WORK)
            .forEach { work.cancelUniqueWork(it).result.get() }
        SystemClock.sleep(500)
    }

    private fun showBothCards() {
        home()
        repeat(4) {
            if (hosts().size >= 2) return
            // Pixel Launcher does not page on ACTION_SCROLL_FORWARD; a swipe works on every launcher.
            val metrics = context.resources.displayMetrics
            shell("input swipe ${metrics.widthPixels * 5 / 6} ${metrics.heightPixels / 2} " +
                "${metrics.widthPixels / 6} ${metrics.heightPixels / 2} 250")
            SystemClock.sleep(1_500)
        }
        assertTrue("Put the 2x1 and the 4x2 card on one page by hand and run again; ${dump()}", hosts().size >= 2)
    }

    /** This app's cards on the page, the wider 4x2 first. */
    private fun hostNodes(): List<AccessibilityNodeInfo> = nodes(ui.rootInActiveWindow)
        .filter { it.className?.toString()?.contains("AppWidgetHostView") == true && visible(it) }
        .filter { host -> nodes(host).any { it.packageName?.toString() == context.packageName } }
        .sortedByDescending { Rect().also(it::getBoundsInScreen).width() }

    private fun hosts(): List<Rect> = hostNodes().map { Rect().also(it::getBoundsInScreen) }

    private fun hostTexts(): List<Set<String>> =
        hostNodes().map { host -> nodes(host).mapNotNull { it.text?.toString() }.toSet() }

    /** The launcher may page away or redraw between the text check and the picture; keep it only when neither did. */
    private fun bothCards(name: String, words: List<Set<String>>): List<Bitmap> {
        repeat(5) {
            if (hosts().size < 2) showBothCards()
            val before = hosts()
            val crops = cards()
            if (before.size == 2 && crops.size == 2 && hosts() == before &&
                hostTexts().zip(words).all { (shown, wanted) -> shown.containsAll(wanted) }) return crops
            crops.forEach(Bitmap::recycle)
            SystemClock.sleep(500)
        }
        error("$name: both cards never stayed on screen with $words; ${dump()}")
    }

    private fun cards(): List<Bitmap> {
        val screen = requireNotNull(ui.takeScreenshot()).let { hard ->
            hard.copy(Bitmap.Config.ARGB_8888, false).also { hard.recycle() }
        }
        return hosts().map { Bitmap.createBitmap(screen, it.left, it.top, it.width(), it.height()) }
            .also { crops -> if (crops.none { it === screen }) screen.recycle() }
    }

    /** One picture per language: each look as the launcher drew it, 4x2 above 2x1, with its key. */
    private fun sheet(name: String, rows: List<Pair<String, List<Bitmap>>>) {
        val width = rows.maxOf { row -> row.second.maxOf { it.width } } + 24
        val height = rows.maxOf { row -> row.second.sumOf { it.height + 8 } } + 56
        val columns = 5
        val sheet = Bitmap.createBitmap(width * columns, height * ((rows.size + columns - 1) / columns),
            Bitmap.Config.ARGB_8888)
        val canvas = Canvas(sheet).apply { drawColor(Color.rgb(31, 46, 52)) }
        val label = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE; textSize = 32f }
        rows.forEachIndexed { index, (key, bitmaps) ->
            val left = index % columns * width + 12f
            var top = index / columns * height + 40f
            canvas.drawText(key, left, top - 8f, label)
            for (bitmap in bitmaps) {
                canvas.drawBitmap(bitmap, left, top, null)
                top += bitmap.height + 8
                bitmap.recycle()
            }
        }
        File(output, "$name.png").outputStream().use { sheet.compress(Bitmap.CompressFormat.PNG, 100, it) }
        sheet.recycle()
    }

    private fun assertOneEntry(alias: String) {
        val entries = context.packageManager.queryIntentActivities(
            Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER).setPackage(context.packageName), 0)
        assertEquals(listOf(LauncherIcons.NAMESPACE + alias), entries.map { it.activityInfo.name })
    }

    private fun appTexts(): Set<String> = nodes(ui.rootInActiveWindow)
        .filter { it.packageName?.toString() == context.packageName && visible(it) }
        .mapNotNull { it.text?.toString() }.toSet()

    private fun home() {
        ui.injectInputEvent(KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_HOME), true)
        ui.injectInputEvent(KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_HOME), true)
        await("the home screen") {
            nodes(ui.rootInActiveWindow).any { it.viewIdResourceName?.endsWith("/workspace") == true && visible(it) }
        }
    }

    /** Opens the app list and waits for this app in it; a busy host can drop the first swipe. */
    private fun drawer() {
        val metrics = context.resources.displayMetrics
        val label = context.applicationInfo.loadLabel(context.packageManager).toString()
        repeat(3) {
            shell("input swipe ${metrics.widthPixels / 2} ${metrics.heightPixels * 4 / 5} " +
                "${metrics.widthPixels / 2} ${metrics.heightPixels / 5} 200")
            SystemClock.sleep(1_500)
            if (nodes(ui.rootInActiveWindow).any { it.text?.toString() == label && visible(it) }) return
        }
        capture("timeout")
        error("$label is not in the app list; ${dump()}")
    }

    private fun shell(command: String) = ui.executeShellCommand(command).use { descriptor ->
        ParcelFileDescriptor.AutoCloseInputStream(descriptor).bufferedReader().use { it.readText() }
    }

    private fun visible(node: AccessibilityNodeInfo) = node.isVisibleToUser &&
        !Rect().also(node::getBoundsInScreen).isEmpty

    private fun nodes(node: AccessibilityNodeInfo?): List<AccessibilityNodeInfo> =
        if (node == null) emptyList() else listOf(node) + (0 until node.childCount).flatMap { nodes(node.getChild(it)) }

    private fun await(what: String, predicate: () -> Boolean) {
        val deadline = SystemClock.uptimeMillis() + 15_000
        while (SystemClock.uptimeMillis() < deadline) {
            if (predicate()) return
            SystemClock.sleep(60)
        }
        capture("timeout")
        error("Timed out: $what; ${dump()}")
    }

    private fun dump() = nodes(ui.rootInActiveWindow).filter { it.text != null || it.contentDescription != null }
        .joinToString("\n") { "${it.packageName} ${it.className} ${it.text} ${it.contentDescription}" }

    private fun capture(name: String) {
        ui.takeScreenshot()?.let { bitmap ->
            File(output, "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
            bitmap.recycle()
        }
    }

    private companion object {
        const val HOLD_WORK = "home_presence_qa_hold"
        const val LEVEL = "hsk1"
        const val LESSON = 6
        val ADD_LABELS = setOf("add to home screen", "add automatically", "add to homescreen", "add")
    }
}
