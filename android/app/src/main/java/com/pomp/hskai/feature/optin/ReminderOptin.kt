package com.pomp.hskai.feature.optin

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.platform.LocalContext
import androidx.core.app.ActivityCompat
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.core.navigation.foregroundReturnObserver
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.notify.ReminderPermission
import com.pomp.hskai.core.notify.StudyNotifications
import com.pomp.hskai.core.notify.StudyReminderScheduler
import com.pomp.hskai.core.notify.openSettings
import com.pomp.hskai.core.notify.permission
import com.pomp.hskai.data.api.CourseOptinDto
import com.pomp.hskai.data.api.LessonAskDto
import com.pomp.hskai.data.api.LessonOptinDto
import com.pomp.hskai.data.api.OptinReportDto
import com.pomp.hskai.widget.WidgetSession
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/**
 * Reminder asks (openspec `course-reminder-optin`), the Android half of the
 * same screens the installed iPhone app has.
 *
 * The server says what may be shown now and counts it. This class adds what
 * only the phone knows: whether a reminder would be shown here. The system
 * window opens from a tap on our button, never by itself; where it cannot open
 * any more, the same button leads to the phone's settings. A learner who
 * turned study reminders off in our own settings is asked nothing.
 */
@Stable
internal class ReminderOptin(
    private val scope: CoroutineScope,
    private val send: suspend (OptinReportDto) -> ApiResult<CourseOptinDto?>,
) {
    private var block by mutableStateOf<CourseOptinDto?>(null)
    private var owner by mutableStateOf<String?>(null)
    private var wanted by mutableStateOf(false)
    private val told = mutableSetOf<String>()
    private var waiting: Waiting? = null
    private val line = Mutex()
    private val sent = AtomicInteger()

    private data class Waiting(val key: String, val inSettings: Boolean)

    /** Null until the system was asked. */
    var permission by mutableStateOf<ReminderPermission?>(null)
        private set

    /** The key whose answer has come: its screen closes. */
    var finished by mutableStateOf<String?>(null)
        private set

    /** The sheet on the course home is up; nothing else may cover it. */
    var openSheet by mutableStateOf<String?>(null)
        private set

    /** What the button does on this phone; set by [ProvideReminderOptin]. */
    var openWindow: () -> Unit = {}
    var openPhoneSettings: () -> Boolean = { false }
    var onGranted: () -> Unit = {}

    /** The asks are open for this learner, so nothing else may ask by itself. */
    val open: Boolean get() = block != null

    private val asking: Boolean
        get() = owner != null && wanted &&
            (permission == ReminderPermission.ASKABLE || permission == ReminderPermission.BLOCKED)

    val banner: String? get() = block?.banner?.key?.takeIf { it.isNotBlank() && asking }

    val sheet: String? get() = block?.sheet?.key?.takeIf { it.isNotBlank() && asking && it !in told }

    /** The last screen of a lesson's end; null when there is nothing to ask. */
    fun ask(due: LessonOptinDto?): LessonAskDto? =
        due?.ask?.takeIf { asking && it.key.isNotBlank() && OptinReason.of(it.reason) != null }

    /** The course map's word; null when the asks are closed or the map is an old copy. */
    fun due(value: CourseOptinDto?) {
        block = value
    }

    /** Who is signed in here, whether they want study reminders, and what the phone allows. */
    fun phone(owner: String?, wanted: Boolean, permission: ReminderPermission?) {
        if (owner != this.owner) {
            told.clear()
            waiting = null
            finished = null
            openSheet = null
            this.owner = owner
        }
        this.wanted = wanted
        this.permission = permission
    }

    /** Counted once, when the learner can really see it. */
    fun shown(key: String) {
        if (told.add(key)) report(key, "shown")
    }

    fun seen(key: String): Boolean = key in told

    /** A screen that closed on its answer leaves none behind for the next one. */
    fun closed() {
        finished = null
    }

    fun answer(key: String, action: String) = report(key, action)

    fun openSheet(key: String) {
        openSheet = key
        shown(key)
    }

    fun answerSheet(key: String, action: String) {
        openSheet = null
        report(key, action)
    }

    fun closeBanner(key: String) {
        block = block?.copy(banner = null)
        report(key, "close")
    }

    /** Our button. Refused before means the phone's settings, as only they can allow it. */
    fun accept(key: String) {
        if (waiting != null) return
        report(key, "accept")
        val inSettings = permission != ReminderPermission.ASKABLE
        waiting = Waiting(key, inSettings)
        if (!inSettings) openWindow() else if (!openPhoneSettings()) finish(key)
    }

    /** The system window closed with an answer. */
    fun answered(now: ReminderPermission) {
        permission = now
        val key = waiting?.takeIf { !it.inSettings }?.key ?: return
        report(key, "result", now)
        if (now == ReminderPermission.GRANTED) onGranted()
        finish(key)
    }

    /** The app is in front again, maybe from the phone's settings. */
    fun returned(now: ReminderPermission) {
        permission = now
        val key = waiting?.takeIf { it.inSettings }?.key ?: return
        if (now == ReminderPermission.GRANTED) {
            report(key, "result", now)
            onGranted()
        }
        finish(key)
    }

    private fun finish(key: String) {
        waiting = null
        if (key == openSheet) openSheet = null
        if (key.startsWith("banner:") && asking) closeBanner(key)
        finished = key
    }

    /** One event per real change; true once the server has it. */
    suspend fun tellPermission(now: ReminderPermission): Boolean =
        deliver(OptinReportDto("state", "changed", now.wire))

    private fun report(key: String, action: String, permission: ReminderPermission? = null) {
        scope.launch(start = CoroutineStart.UNDISPATCHED) { deliver(OptinReportDto(key, action, permission?.wire)) }
    }

    /** One report at a time and in order, as the server counts them. */
    private suspend fun deliver(body: OptinReportDto): Boolean {
        val sender = owner
        val turn = sent.incrementAndGet()
        val reply = line.withLock { send(body) } as? ApiResult.Success ?: return false
        // Only the newest answer describes what is due now, and only for the account that asked.
        if (turn == sent.get() && sender != null && sender == owner && block != null) {
            reply.value?.let { block = it }
        }
        return true
    }
}

internal val LocalReminderOptin = staticCompositionLocalOf<ReminderOptin?> { null }

/** The one place that asks the system; every screen of the app shares it. */
@Composable
internal fun ProvideReminderOptin(app: HskAiApplication, content: @Composable () -> Unit) {
    val context = LocalContext.current
    val optin = remember { ReminderOptin(app.applicationScope, app.studyPreferencesRepository::reportOptin) }
    val session by app.widgetStore.state.collectAsStateWithLifecycle(initialValue = WidgetSession())
    // Null until read, so the first answer is never a guess.
    val asked by app.appSettings.notificationWindowSeen.collectAsStateWithLifecycle(initialValue = null)
    var returns by remember { mutableIntStateOf(0) }

    fun now(askedBefore: Boolean): ReminderPermission =
        StudyNotifications.permission(context, askedBefore || context.refusedNotifications())

    val window = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        app.applicationScope.launch { app.appSettings.setNotificationWindowSeen() }
        optin.answered(now(askedBefore = true))
    }
    optin.openWindow = {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            window.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }
    optin.openPhoneSettings = { StudyNotifications.openSettings(context) }
    val epoch = session.epoch
    optin.onGranted = { app.applicationScope.launch { app.setStudyReminder(true, epoch) } }

    LaunchedEffect(session.epoch, session.linked, session.studyNotificationsEnabled, asked) {
        optin.phone(
            owner = session.epoch.takeIf { session.linked },
            wanted = session.studyNotificationsEnabled,
            permission = asked?.let(::now),
        )
    }
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val latest by rememberUpdatedState { asked?.let { optin.returned(now(it)) } }
    DisposableEffect(lifecycle) {
        val observer = foregroundReturnObserver {
            latest()
            returns++
        }
        lifecycle.addObserver(observer)
        onDispose { lifecycle.removeObserver(observer) }
    }
    // A permission changed in the phone's settings is one event, told once from this phone.
    LaunchedEffect(optin.open, optin.permission, session.epoch, returns) {
        val current = optin.permission ?: return@LaunchedEffect
        if (!optin.open || !session.linked) return@LaunchedEffect
        val mark = session.epoch + ":" + current.wire
        if (app.appSettings.reminderPermissionTold() != mark && optin.tellPermission(current)) {
            app.appSettings.setReminderPermissionTold(mark)
        }
    }
    // Allowed while the app is open: the reminder and the push token do not wait for the next start.
    var refused by remember { mutableStateOf(false) }
    LaunchedEffect(optin.permission) {
        val current = optin.permission ?: return@LaunchedEffect
        val arrived = refused && current == ReminderPermission.GRANTED
        refused = current != ReminderPermission.GRANTED
        if (!arrived || !optin.open) return@LaunchedEffect
        if (app.widgetStore.read().reminderEnabled) StudyReminderScheduler.schedule(context)
        app.paymentDecisionMonitor.syncRegistration()
        app.paymentDecisionMonitor.syncPreferences()
    }
    CompositionLocalProvider(LocalReminderOptin provides optin, content = content)
}

/** The system itself remembers one refusal; after it the button goes to the settings. */
private fun Context.refusedNotifications(): Boolean = Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
    activity()?.let {
        ActivityCompat.shouldShowRequestPermissionRationale(it, Manifest.permission.POST_NOTIFICATIONS)
    } == true

internal tailrec fun Context.activity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.activity()
    else -> null
}
