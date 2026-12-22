package com.pomp.hskai.widget

import android.app.Activity
import android.app.Application
import android.content.ComponentName
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import java.util.concurrent.atomic.AtomicInteger

/**
 * Home presence: the launcher icon follows the same frame as the widgets.
 *
 * Each variant is a manifest `activity-alias` of AppActivity with its own
 * adaptive icon; exactly one is enabled. The neutral frame only names the
 * variant (`default`, `waiting`, ...); this adapter owns the component names.
 *
 * Rules (HOME_PRESENCE_CONTRACT.md, "Launcher icon"):
 * - the server allowlist must allow it, the learner must be signed in, and the
 *   variant must be one of [VARIANTS]; anything else is the brand icon;
 * - a switch happens only while no activity of the app is started, so the
 *   open task is never torn down under the learner;
 * - the wanted alias is enabled before the others are disabled, so there is
 *   never a moment without a launcher entry; API 33+ does it in one call;
 * - any failure puts the brand icon back.
 */
object LauncherIcons {
    const val DEFAULT = "default"

    /**
     * Manifest names resolve against the namespace, not the application id:
     * debug and QA builds carry an id suffix, their classes do not.
     */
    const val NAMESPACE = "com.pomp.hskai"

    /**
     * Neutral variant -> alias name (relative to [NAMESPACE]). The brand entry
     * keeps the shipped `.MainActivity` name; see [com.pomp.hskai.AppActivity].
     */
    val VARIANTS: Map<String, String> = linkedMapOf(
        DEFAULT to ".MainActivity",
        "waiting" to ".LauncherWaiting",
        "evening" to ".LauncherEvening",
        "at_risk" to ".LauncherAtRisk",
        "frozen" to ".LauncherFrozen",
        "repair" to ".LauncherRepair",
        "inactive_1" to ".LauncherInactive1",
        "inactive_2" to ".LauncherInactive2",
        "inactive_3" to ".LauncherInactive3",
    )

    /** The alias to show for a wanted variant; null or unknown means the brand icon. */
    fun target(wanted: String?): String = wanted?.takeIf { it in VARIANTS } ?: DEFAULT

    /**
     * Which components to change for [target], given what the package manager
     * reports now. Enable first, then disable; nothing when already right.
     */
    fun plan(target: String, enabled: Set<String>): List<Pair<String, Boolean>> {
        val wanted = VARIANTS.getValue(target(target))
        val changes = mutableListOf<Pair<String, Boolean>>()
        if (wanted !in enabled) changes += wanted to true
        VARIANTS.values.filter { it != wanted && it in enabled }.forEach { changes += it to false }
        return changes
    }

    private fun component(context: Context, alias: String) =
        ComponentName(context.packageName, NAMESPACE + alias)

    /** Aliases the package manager would show now (manifest default respected). */
    fun enabledAliases(context: Context): Set<String> {
        val pm = context.packageManager
        return VARIANTS.values.filter { alias ->
            when (pm.getComponentEnabledSetting(component(context, alias))) {
                PackageManager.COMPONENT_ENABLED_STATE_ENABLED -> true
                PackageManager.COMPONENT_ENABLED_STATE_DISABLED -> false
                else -> alias == VARIANTS.getValue(DEFAULT)
            }
        }.toSet()
    }

    /** The variant the launcher was last told to show; the brand icon when that cannot be read. */
    fun current(context: Context): String {
        val enabled = runCatching { enabledAliases(context) }.getOrElse { return DEFAULT }
        return VARIANTS.entries.firstOrNull { it.value in enabled }?.key ?: DEFAULT
    }

    /**
     * Brings the launcher entry to [wanted] when it is safe to. Returns the
     * variant that is now enabled.
     */
    fun sync(context: Context, wanted: String?): String {
        val target = target(wanted)
        val enabled = runCatching { enabledAliases(context) }.getOrElse { return DEFAULT }
        val changes = plan(target, enabled)
        if (changes.isEmpty()) return target
        if (AppForeground.isStarted()) return current(context)
        return try {
            apply(context, changes)
            target
        } catch (_: RuntimeException) {
            runCatching { apply(context, plan(DEFAULT, enabledAliases(context))) }
            DEFAULT
        }
    }

    private fun apply(context: Context, changes: List<Pair<String, Boolean>>) {
        val pm = context.packageManager
        val flags = PackageManager.DONT_KILL_APP
        fun state(on: Boolean) = if (on) PackageManager.COMPONENT_ENABLED_STATE_ENABLED
            else PackageManager.COMPONENT_ENABLED_STATE_DISABLED
        if (Build.VERSION.SDK_INT >= 33) {
            pm.setComponentEnabledSettings(changes.map { (alias, on) ->
                PackageManager.ComponentEnabledSetting(component(context, alias), state(on), flags)
            })
        } else changes.forEach { (alias, on) ->
            pm.setComponentEnabledSetting(component(context, alias), state(on), flags)
        }
    }
}

/**
 * Whether any activity of the app is started. The icon never switches while
 * the learner is looking at the app; leaving it redraws the home presence.
 */
object AppForeground : Application.ActivityLifecycleCallbacks {
    private val started = AtomicInteger()
    @Volatile private var onBackground: (() -> Unit)? = null

    fun install(application: Application, backgrounded: () -> Unit) {
        onBackground = backgrounded
        application.registerActivityLifecycleCallbacks(this)
    }

    fun isStarted(): Boolean = started.get() > 0

    override fun onActivityStarted(activity: Activity) { started.incrementAndGet() }
    override fun onActivityStopped(activity: Activity) {
        if (started.updateAndGet { (it - 1).coerceAtLeast(0) } == 0 && !activity.isChangingConfigurations) {
            onBackground?.invoke()
        }
    }
    override fun onActivityCreated(activity: Activity, savedInstanceState: Bundle?) = Unit
    override fun onActivityResumed(activity: Activity) = Unit
    override fun onActivityPaused(activity: Activity) = Unit
    override fun onActivitySaveInstanceState(activity: Activity, outState: Bundle) = Unit
    override fun onActivityDestroyed(activity: Activity) = Unit
}
