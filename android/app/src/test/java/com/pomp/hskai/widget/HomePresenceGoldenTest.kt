package com.pomp.hskai.widget

import com.pomp.hskai.core.time.LearnerNow
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime
import kotlinx.serialization.json.*
import org.junit.Assert.*
import org.junit.Test

/**
 * Home presence v1: the Android projection gives exactly the frames the
 * platform-neutral reference (`app/services/home_presence.py`) froze in
 * `home_presence_v1.json`. Regenerate with
 * `python -m scripts.export_home_presence_goldens --write`.
 */
class HomePresenceGoldenTest {
    private val golden = Json.parseToJsonElement(requireNotNull(javaClass.classLoader?.getResourceAsStream(
        "home_presence_v1.json")).bufferedReader().readText()).jsonObject

    private fun JsonElement?.str(): String? = (this as? JsonPrimitive)?.contentOrNull
    private fun JsonElement?.int(): Int? = (this as? JsonPrimitive)?.intOrNull

    private fun facts(raw: JsonObject) = PresenceFacts(
        access = raw["access"].str()!!, state = raw["state"].str()!!,
        localDate = LocalDate.parse(raw["local_date"].str()), minute = raw["minute"].int()!!, key = raw["key"].str()!!,
        streak = raw["streak"].int() ?: 0, xp = raw["xp"].int() ?: 0,
        secured = raw["secured"]?.jsonPrimitive?.booleanOrNull == true,
        atRisk = raw["at_risk"]?.jsonPrimitive?.booleanOrNull == true,
        returnBand = raw["return_band"].int() ?: 0, special = raw["special"].str(),
        specialDays = raw["special_days"].int() ?: 0, freezes = raw["freezes"].int() ?: 0,
        repairUntil = raw["repair_until"].str()?.let(LocalDate::parse), repairStreak = raw["repair_streak"].int() ?: 0,
        recentDays = (raw["recent_days"] as? JsonArray).orEmpty().map {
            LocalDate.parse(it.jsonObject["date"].str()) to it.jsonObject["kind"].str()!!
        },
        lessonInProgress = raw["lesson_in_progress"]?.jsonPrimitive?.booleanOrNull == true,
        studyMinute = raw["study_minute"].int(), phase = raw["phase"].str() ?: "neutral",
        countdown = raw["countdown"]?.jsonPrimitive?.booleanOrNull == true,
        quietMinutes = (raw["quiet_minutes"] as? JsonArray).orEmpty().map { it.jsonPrimitive.int },
    )

    private fun text(value: PresenceText?): JsonElement = if (value == null) JsonNull else buildJsonObject {
        put("key", value.key)
        value.quantity?.let { put("quantity", it) }
        if (value.args.isNotEmpty()) put("args", JsonArray(value.args.map { JsonPrimitive(it) }))
    }

    private fun card(card: PresenceCard, medium: Boolean) = buildJsonObject {
        put("key", card.key); put("pose", card.pose); put("badge", card.badge?.let(::JsonPrimitive) ?: JsonNull)
        put("background", card.background); put("flame", card.flame)
        put("count", card.count?.let(::JsonPrimitive) ?: JsonNull)
        if (medium) {
            put("headline", text(card.headline)); put("line", text(card.line))
            put("calendar", JsonArray(card.calendar.map { day -> buildJsonObject {
                put("date", day.date.toString()); put("weekday", day.weekday); put("kind", day.kind); put("today", day.today)
            } }))
        } else put("line", text(card.line))
    }

    private fun moment(now: ZonedDateTime) = LearnerNow(now, 0, exact = true)

    private fun encode(frame: PresenceFrame) = buildJsonObject {
        put("version", frame.version); put("state", frame.state)
        put("small", card(frame.small, medium = false)); put("medium", card(frame.medium, medium = true))
        put("icon", frame.icon); put("action", frame.action); put("countdown", frame.countdown)
        put("recompute_minute", frame.recomputeMinute?.let(::JsonPrimitive) ?: JsonNull)
    }

    @Test fun `every shared case gives the reference frame`() {
        val cases = golden.getValue("cases").jsonArray
        assertTrue(cases.size >= 30)
        for (case in cases) {
            val name = case.jsonObject["name"].str()
            val frame = HomePresence.project(facts(case.jsonObject.getValue("facts").jsonObject))
            assertEquals(name, case.jsonObject.getValue("frame"), encode(frame))
        }
    }

    /**
     * The reference counts facts over the night; the phone counts its cached
     * answer and asks the engine. Both must draw the same card.
     */
    @Test fun `an old answer carried over the night gives the reference frame`() {
        val utc = ZoneId.of("Etc/UTC")
        val rolls = golden.getValue("rolls").jsonArray
        assertTrue(rolls.size >= 15)
        for (row in rolls) {
            val name = row.jsonObject["name"].str()
            val told = facts(row.jsonObject.getValue("facts").jsonObject)
            val fetched = told.localDate.atTime(told.minute / 60, told.minute % 60).atZone(utc)
            // A return band comes from the last study the server observed.
            val context = if (told.returnBand == 0) null else JsonObject(PersonalFixtures.raw() + mapOf(
                "version" to JsonPrimitive(2), "policy_version" to JsonPrimitive("smart-widget-context-v2"),
                "generated_at" to JsonPrimitive(fetched.toInstant().toString()),
                "valid_until" to JsonPrimitive(fetched.plusMinutes(15).toInstant().toString()),
                "local_day" to JsonPrimitive(told.localDate.toString()),
                "last_observed_study_at" to JsonPrimitive(fetched.minusDays(listOf(0L, 7, 30, 90)[told.returnBand]).toInstant().toString())))
            val session = WidgetSession(epoch = told.key, linked = true, contextBinding = PersonalFixtures.BINDING,
                snapshot = WidgetSnapshot(fetched.toInstant().toEpochMilli(), told.localDate.toString(), utc.id, "hsk1", 6,
                    told.xp, told.streak, false, false, streakRecordedToday = told.secured, special = told.special,
                    freezes = told.freezes, repairUntil = told.repairUntil?.toString(), repairStreak = told.repairStreak,
                    recentDays = told.recentDays.map { (date, kind) -> WidgetRecentDay(date.toString(), kind) },
                    countdown = told.countdown, personalContext = context,
                    rest = if (row.jsonObject["resting"]?.jsonPrimitive?.booleanOrNull == true)
                        WidgetRest(quietStart = "00:00", quietEnd = "00:00") else null))
            val minute = row.jsonObject["minute"].int()!!
            val now = LocalDate.parse(row.jsonObject["to"].str()).atTime(minute / 60, minute % 60).atZone(utc)
            assertEquals(name, row.jsonObject.getValue("frame"), encode(HomePresence.frame(session, moment(now), told.lessonInProgress)))
        }
    }

    @Test fun `one day picks the reference looks and never repeats a panda or line`() {
        val rows = golden.getValue("day_path").jsonArray
        assertTrue(rows.size >= 60)
        for (row in rows) {
            val key = row.jsonObject["key"].str()!!
            val day = LocalDate.parse(row.jsonObject["local_date"].str())
            val picks = row.jsonObject.getValue("picks").jsonObject
            assertEquals(picks.keys.toList(), HomePresence.DAY_PATH)
            val shown = mutableListOf<String>()
            for (state in HomePresence.DAY_PATH) {
                val index = HomePresence.pick(key, day, state)
                assertEquals("$key $day $state", picks.getValue(state).int(), index)
                val look = HomePresence.CATALOG.getValue(state)[index]
                assertFalse("$key $day $state ${look.pose}", look.pose in shown)
                assertFalse("$key $day $state ${look.line}", look.line in shown)
                shown += listOf(look.pose, look.line)
            }
        }
    }

    @Test fun `the catalog is the reference catalog in the same order`() {
        val catalog = golden.getValue("catalog").jsonObject
        val looks = catalog.filterKeys { !it.startsWith("_") }
        assertEquals(looks.keys.toList(), HomePresence.CATALOG.keys.toList())
        for ((state, list) in looks) {
            assertEquals(state, list.jsonArray.map {
                    Triple(it.jsonObject["pose"].str(), it.jsonObject["line"].str(), it.jsonObject["short"].str()) },
                HomePresence.CATALOG.getValue(state).map { Triple(it.pose, it.line, it.short) })
        }
        assertEquals(catalog.getValue("_background").jsonObject.mapValues { it.value.str() }, HomePresence.BACKGROUND)
    }

    @Test fun `an old account or cache can never reach the frame`() {
        val now = ZonedDateTime.of(2026, 12, 22, 21, 0, 0, 0, ZoneId.of("Asia/Tashkent"))
        val snapshot = WidgetSnapshot(now.toInstant().toEpochMilli(), "2026-12-22", "Asia/Tashkent", "hsk1", 4,
            900, 12, false, false, freezes = 2, recentDays = listOf(WidgetRecentDay("2026-12-21", "freeze")),
            dynamicIcon = true)
        val unlinked = WidgetSession(epoch = "e", linked = false, snapshot = snapshot)
        val access = WidgetStateResolver.resolve(unlinked, now)
        val frame = HomePresence.project(HomePresence.facts(unlinked, access,
            WidgetVisualResolver.resolve(unlinked, now), moment(now), lessonInProgress = true))
        assertEquals("signed_out", frame.state)
        assertNull(frame.small.count)
        assertEquals("default", frame.icon)
        val stale = WidgetSession(epoch = "e", linked = true, snapshot = snapshot.copy(localDay = "2026-12-21"))
        val staleFrame = HomePresence.project(HomePresence.facts(stale, WidgetStateResolver.resolve(stale, now),
            WidgetVisualResolver.resolve(stale, now), moment(now), lessonInProgress = true))
        assertEquals("offline", staleFrame.state)
        assertTrue(staleFrame.medium.calendar.isEmpty())
    }

    @Test fun `a fresh linked session feeds the server streak facts`() {
        val now = ZonedDateTime.of(2026, 12, 22, 9, 30, 0, 0, ZoneId.of("Asia/Tashkent"))
        val snapshot = WidgetSnapshot(now.toInstant().toEpochMilli(), "2026-12-22", "Asia/Tashkent", "hsk1", 4,
            900, 5, false, false, freezes = 0, recentDays = listOf(
                WidgetRecentDay("2026-12-18", "studied"), WidgetRecentDay("2026-12-19", "studied"),
                WidgetRecentDay("2026-12-20", "studied"), WidgetRecentDay("2026-12-21", "freeze"),
                WidgetRecentDay("2026-12-22", "none")))
        val session = WidgetSession(epoch = "e", linked = true, snapshot = snapshot)
        val access = WidgetStateResolver.resolve(session, now)
        assertEquals(WidgetAccess.ACTIVE, access)
        val facts = HomePresence.facts(session, access, WidgetVisualResolver.resolve(session, now), moment(now), false)
        assertEquals(570, facts.minute)
        val frame = HomePresence.project(facts)
        assertEquals("frozen", frame.state)
        assertEquals("frozen", frame.icon)
        assertEquals(listOf("studied", "studied", "studied", "freeze", "none"), frame.medium.calendar.map { it.kind })
        val resumed = HomePresence.project(HomePresence.facts(session, access,
            WidgetVisualResolver.resolve(session, now), moment(now), lessonInProgress = true))
        assertEquals("resume_lesson", resumed.action)
    }
}
