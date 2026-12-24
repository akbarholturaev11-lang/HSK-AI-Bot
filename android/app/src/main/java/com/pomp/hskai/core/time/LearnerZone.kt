package com.pomp.hskai.core.time

import android.content.Context
import android.content.SharedPreferences
import java.time.Instant
import java.time.ZoneId

/**
 * The zone the learner lives by. It is this phone's own, unless the server found
 * that the phone keeps a foreign zone under a clock set by hand (Moscow chosen,
 * the screen shows Tashkent; `app/services/learner_zone.py`). Then a course map
 * names the right one, and the streak's day, Smart and the widgets follow it.
 *
 * The rule itself is the server's alone: a request carries what the phone says,
 * its own offset and its own clock ([CLOCK_HEADER]), never what is kept here.
 */
internal object LearnerZone {
    const val CLOCK_HEADER = "X-Phone-Clock"
    private const val FILE = "learner_zone"
    private const val PHONE = "phone"
    private const val LEARNER = "learner"

    private var file: SharedPreferences? = null

    /** The phone's zone it was named for, and the learner's. */
    @Volatile private var named: Pair<String, String>? = null

    fun start(context: Context) {
        val saved = context.getSharedPreferences(FILE, Context.MODE_PRIVATE)
        file = saved
        named = saved.getString(PHONE, null)?.let { phone -> saved.getString(LEARNER, null)?.let { phone to it } }
    }

    /** What a fresh map said to this [phone] zone; no [learner] means that the phone's own is right. */
    fun told(phone: ZoneId, learner: String?) {
        val next = learner?.takeIf { it in ZoneId.getAvailableZoneIds() }?.let { phone.id to it }
        if (next == named) return
        named = next
        file?.edit()?.apply {
            if (next == null) clear() else putString(PHONE, next.first).putString(LEARNER, next.second)
        }?.apply()
    }

    /** Whoever sets another zone in the phone is believed until the next map. */
    fun of(phone: ZoneId): ZoneId = named?.takeIf { it.first == phone.id }?.let { ZoneId.of(it.second) } ?: phone

    fun current(): ZoneId = of(ZoneId.systemDefault())
}

/** One and the same time on the clock at [at]: Tashkent, Dushanbe and a fixed UTC+5 differ only in name. */
internal fun sameClock(name: String?, zone: ZoneId, at: Instant): Boolean = name == zone.id ||
    runCatching { ZoneId.of(name).rules.getOffset(at) == zone.rules.getOffset(at) }.getOrDefault(false)
