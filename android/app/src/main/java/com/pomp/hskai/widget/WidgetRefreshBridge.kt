package com.pomp.hskai.widget

import com.pomp.hskai.core.auth.AuthRepository
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.time.LearnerZone
import com.pomp.hskai.core.time.PhoneLook
import com.pomp.hskai.core.time.ServerClock
import com.pomp.hskai.data.api.CourseMapDto
import com.pomp.hskai.data.repository.CourseMapper
import com.pomp.hskai.domain.model.CourseMap
import java.time.Instant
import kotlinx.serialization.json.*

internal fun widgetSnapshot(map: CourseMap, fetchedAt: Long, zoneId: String) = WidgetSnapshot(
    fetchedAtMillis = fetchedAt,
    localDay = map.today?.localDay ?: map.progress.localDate.orEmpty(),
    zoneId = zoneId,
    level = map.level,
    lessonOrder = map.currentLesson?.order,
    xp = map.progress.xp,
    streak = map.progress.streak,
    dayComplete = map.today?.complete ?: false,
    foundationRequired = map.foundation?.mustComeFirst == true,
    dailyXp = map.progress.dailyXp,
    goalXp = map.today?.goalXp ?: 0,
    streakRecordedToday = map.progress.localDate?.let { day ->
        day == (map.today?.localDay ?: map.progress.localDate) && day in map.progress.weekActivityDates
    } ?: false,
    scenes = WidgetScenes.open(map.progress.widgetLooks),
    newestScene = map.progress.widgetLooks?.newest,
    newestSceneDay = map.progress.widgetLooks?.newestDay,
    special = map.progress.widgetSpecial?.kind?.takeIf { it.isNotBlank() },
    specialStreak = map.progress.widgetSpecial?.streak?.coerceAtLeast(0) ?: 0,
    freezes = map.progress.streakFreezes?.count?.coerceAtLeast(0) ?: 0,
    repairUntil = map.progress.streakRepair?.until?.takeIf { it.isNotBlank() },
    repairStreak = map.progress.streakRepair?.streak?.coerceAtLeast(0) ?: 0,
    recentDays = map.progress.recentDays
        .filter { it.kind in WidgetRecentDay.KINDS && runCatching { java.time.LocalDate.parse(it.date) }.isSuccess }
        .takeLast(5).map { WidgetRecentDay(it.date, it.kind) },
    dynamicIcon = map.homePresence?.dynamicIcon == true,
    countdown = map.homePresence?.countdown == true,
    rest = WidgetRest.of(map.homePresence?.rest),
)

/** Live passive reads only: no Room replay, consent, notification or learning event. */
internal class WidgetRefreshBridge(
    private val store: WidgetStore,
    private val session: suspend () -> ApiResult<AuthRepository.AuthenticatedSession>,
    private val commitCurrent: suspend (Long, suspend () -> Unit) -> Boolean,
    private val invalidate: suspend (Long) -> Unit,
    private val fetch: suspend (String, String, Int) -> ApiResult<JsonObject>,
    private val phone: () -> PhoneLook,
) {
    private val json = Json { ignoreUnknownKeys = true }

    /**
     * Whether a failure speaks of the account itself: then its facts leave the
     * home screen. A missing network or a busy server says nothing about the
     * learner, so the number and the look stay.
     */
    private fun endsTheFacts(error: ApiError): Boolean = error is ApiError.SessionExpired ||
        error is ApiError.Server && error.code.startsWith("smart_account_")

    suspend fun refresh() {
        val local = store.read()
        if (!local.linked) return
        val ticket = store.beginRefresh(local.epoch) ?: return
        val proof = when (val result = session()) {
            is ApiResult.Success -> result.value
            is ApiResult.Failure -> { if (endsTheFacts(result.error)) store.failedRefresh(ticket); return }
        }
        val sent = phone()
        val offset = sent.phone.rules.getOffset(Instant.ofEpochMilli(local.now(sent).millis)).totalSeconds / 60
        val response = fetch(proof.token, ticket.epoch, offset)
        if (response is ApiResult.Failure) {
            if (response.error is ApiError.SessionExpired) invalidate(proof.generation)
            else if (endsTheFacts(response.error)) commitCurrent(proof.generation) { store.failedRefresh(ticket) }
            return
        }
        val raw = (response as ApiResult.Success).value
        val dto = runCatching { json.decodeFromJsonElement(CourseMapDto.serializer(), raw) }.getOrNull()
        commitCurrent(proof.generation) {
            if (dto?.ok == true) LearnerZone.told(sent.phone, dto.learnerZone)
            val look = phone()
            val context = raw["widget_context"]?.takeUnless { it == JsonNull }
            // An older server stamps only the context.
            val told = dto?.homePresence?.serverTimeMs?.takeIf { it > 0 } ?: WidgetPersonalContext.parse(context)?.generatedMillis
            told?.let { store.hear(ticket.epoch, ServerClock.heard(it, sent.elapsed, look)) }
            if (dto == null || !dto.ok || dto.units.isEmpty() || sent.phone.id != look.phone.id) {
                store.failedRefresh(ticket)
            } else {
                val now = store.read().now(look)
                store.savePersonal(widgetSnapshot(CourseMapper.toDomain(dto), told ?: now.millis, look.zone.id),
                    context, ticket, now.at)
            }
        }
    }
}
