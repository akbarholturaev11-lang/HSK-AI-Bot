package com.pomp.hskai.core.time

import android.content.Context
import android.os.SystemClock
import android.provider.Settings
import java.time.Instant
import java.time.ZoneId
import java.time.ZonedDateTime
import kotlin.math.abs
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.Serializable

/**
 * One look at this phone's clocks. [wall] is the clock on the screen and may be
 * wrong by any amount; [elapsed] is the time since start number [boot], which
 * nobody can move. [zone] is the learner's ([LearnerZone]), [phone] the one set in the phone.
 */
data class PhoneLook(val wall: Long, val elapsed: Long, val boot: Int, val zone: ZoneId, val phone: ZoneId = zone) {
    companion object {
        fun of(context: Context): PhoneLook {
            val phone = ZoneId.systemDefault()
            return PhoneLook(System.currentTimeMillis(), SystemClock.elapsedRealtime(),
                Settings.Global.getInt(context.contentResolver, Settings.Global.BOOT_COUNT, 0), LearnerZone.of(phone), phone)
        }
    }
}

/**
 * The learner's time. [exact] says that a running clock may be shown from it:
 * it is the server's time carried on, not a guess after a restart.
 */
data class LearnerNow(val at: ZonedDateTime, val elapsed: Long, val exact: Boolean) {
    val millis: Long get() = at.toInstant().toEpochMilli()
}

/**
 * The server's time, kept running without a network: [server] is its moment at
 * [elapsed] since the phone's start number [boot]. A restart loses that count,
 * so until the next answer the phone's own clock is used without its last known
 * error, [ahead] (server minus phone).
 */
@Serializable
data class ServerClock(
    val server: Long,
    val elapsed: Long,
    val boot: Int,
    val ahead: Long = 0,
    /** Carried over a restart by the phone's own clock; the next answer replaces it. */
    val restarted: Boolean = false,
    /** After the restart the phone's clock was moved: the hour is a guess. */
    val unsure: Boolean = false,
) {
    private fun runs(look: PhoneLook) = look.boot == boot && look.elapsed >= elapsed

    /** Never earlier than the last moment the server is known to have reached. */
    fun millis(look: PhoneLook): Long =
        if (runs(look)) server + look.elapsed - elapsed else maxOf(server, look.wall + ahead)

    fun exact(look: PhoneLook): Boolean = with(seen(look)) { runs(look) && !unsure }

    /**
     * This clock after [look]. While it runs, the look teaches the phone's own
     * error; after a restart it starts again from the phone's clock. [moved]:
     * the phone has just said that its clock was changed.
     */
    fun seen(look: PhoneLook, moved: Boolean = false): ServerClock {
        val now = millis(look)
        val error = now - look.wall
        return when {
            // The phone woke up in the past, before its network told it the time: wait for that.
            !runs(look) && error != ahead -> this
            !runs(look) -> ServerClock(now, look.elapsed, look.boot, ahead, restarted = true, unsure = unsure || moved)
            restarted && abs(error - ahead) > MOVED_MILLIS -> copy(ahead = error, unsure = true)
            !restarted && abs(error - ahead) >= WORTH_KEEPING_MILLIS -> copy(ahead = error)
            else -> this
        }
    }

    companion object {
        /** A phone's clock drifts by seconds; more than this is a hand or a network correcting it. */
        const val MOVED_MILLIS = 60_000L
        private const val WORTH_KEEPING_MILLIS = 1_000L

        /**
         * The server wrote [server] while a request that left at [from] (since
         * boot) was on its way; the answer came at [look]. Half way is the best
         * guess, and a wrong one is off by half the wait at most.
         */
        fun heard(server: Long, from: Long, look: PhoneLook): ServerClock {
            val half = (look.elapsed - from).coerceAtLeast(0) / 2
            return ServerClock(server, look.elapsed - half, look.boot, ahead = server + half - look.wall)
        }

        /** Without an answer yet there is only the phone's clock, and [floor], a moment that has surely passed. */
        fun now(clock: ServerClock?, look: PhoneLook, floor: Long = 0): LearnerNow = LearnerNow(
            Instant.ofEpochMilli(clock?.millis(look) ?: maxOf(look.wall, floor)).atZone(look.zone),
            look.elapsed, clock?.exact(look) == true)
    }
}

/**
 * The server's time for a screen that counts down to a moment the server named. The clock on the phone may be
 * wrong by any amount; until the first course map of this run it is all there is.
 */
internal object AppClock {
    @Volatile private var clock: ServerClock? = null
    private val told = MutableStateFlow(false)

    /** Turns true with the first course map; whoever counted by the phone's own clock until then counts again. */
    val known: StateFlow<Boolean> = told.asStateFlow()

    fun heard(answer: ServerClock?) {
        if (answer == null) return
        clock = answer
        told.value = true
    }

    fun now(): Long = now(System::currentTimeMillis, SystemClock::elapsedRealtime)

    /** One run of the app never outlives a restart of the phone, so the count since then is enough. */
    internal fun now(wall: () -> Long, elapsed: () -> Long): Long =
        clock?.let { it.server + elapsed() - it.elapsed } ?: wall()

    internal fun forget() { clock = null; told.value = false }
}
