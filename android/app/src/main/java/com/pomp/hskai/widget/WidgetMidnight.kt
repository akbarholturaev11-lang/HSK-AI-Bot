package com.pomp.hskai.widget

import android.content.Context
import android.os.PowerManager
import com.pomp.hskai.core.notify.StreakCountdown
import com.pomp.hskai.core.time.LearnerNow
import java.time.temporal.ChronoUnit

/**
 * The moment the widgets are drawn for. Android runs the last hour's clock itself and does not stop it at
 * zero, so it must be gone from the home screen before midnight:
 *
 * - a redraw in the day's last [NEW_DAY_MILLIS] already draws the new day. Its pictures come a second or two
 *   later, and the clock says 00:00 from a second before midnight to a second after it;
 * - [asleep] no clock runs. Nobody looks at it, and nobody might be woken in time to take it away; the number
 *   and the evening's last look stay.
 */
internal fun LearnerNow.drawn(asleep: Boolean): LearnerNow {
    val left = StreakCountdown.millisToMidnight(at)
    return when {
        left <= NEW_DAY_MILLIS -> copy(at = at.plus(left, ChronoUnit.MILLIS), elapsed = elapsed + left)
        asleep -> copy(exact = false)
        else -> this
    }
}

/** When the last redraw of a running clock starts, before midnight. */
internal const val MIDNIGHT_LEAD_MILLIS = 2_000L
private const val NEW_DAY_MILLIS = MIDNIGHT_LEAD_MILLIS + 500

/** Nobody looks at the widgets, and Android may hold this app's jobs back. */
internal fun dark(context: Context): Boolean = context.getSystemService(PowerManager::class.java)?.isInteractive == false

/** Deep sleep (Doze) on top of a dark screen: jobs wait there for hours, and alarms come rarely. */
internal fun asleep(context: Context): Boolean = dark(context) &&
    context.getSystemService(PowerManager::class.java)?.isDeviceIdleMode == true
