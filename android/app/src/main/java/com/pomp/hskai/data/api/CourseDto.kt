package com.pomp.hskai.data.api

import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.text.ResetTime
import com.pomp.hskai.core.time.AppClock
import java.time.Instant
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/**
 * Course v3 ships its user-facing strings as a `{uz, ru, tj}` object.
 *
 * `tj` is the backend code for Tajik; the Android resource qualifier `tg` never
 * appears in payloads.
 */
@Serializable
data class LocalizedText(
    @SerialName("uz") val uz: String = "",
    @SerialName("ru") val ru: String = "",
    @SerialName("tj") val tj: String = "",
) {
    fun forLanguage(language: AppLanguage): String = when (language) {
        AppLanguage.UZBEK -> uz.ifBlank { ru }
        AppLanguage.RUSSIAN -> ru.ifBlank { uz }
        AppLanguage.TAJIK -> tj.ifBlank { ru }
    }.ifBlank { uz }
}

/** The `lesson_limit` block the course map has always carried. */
@Serializable
data class CourseLessonLimitDto(
    @SerialName("allowed") val allowed: Boolean = true,
    @SerialName("limit_text") val limitText: String? = null,
    @SerialName("reset_at") val resetAt: String? = null,
    @SerialName("remaining") val remaining: Int? = null,
    @SerialName("limit") val limit: Int? = null,
    /** Sent only to a learner whose Pro offer is open; without it the limit window is the previous one. */
    @SerialName("offer") val offer: ProOfferDto? = null,
    /** The crown in the course header: this learner's lessons are counted and the place is open. */
    @SerialName("icon") val icon: Boolean = false,
)

/**
 * What the server offers at a limit (`app/services/pro_offer.py`): the free Pro
 * once, or the price. The app only shows the answer and holds no rule of its own.
 */
@Serializable
data class ProOfferDto(
    @SerialName("door") val door: String = "",
    /** `trial`, `price` or `none`. */
    @SerialName("offer") val offer: String = "",
    @SerialName("opens_at") val opensAt: String? = null,
    /** Whether Practice is open to a free learner now. */
    @SerialName("practice") val practice: Boolean = false,
    /** Lessons still left today when the learner opened it with the crown; 0 at a limit. */
    @SerialName("left") val left: Int = 0,
    /** A video that gives one lesson back. The server names it only to Direct and only at a limit. */
    @SerialName("video") val video: ProOfferVideoDto? = null,
) {
    val isTrial: Boolean get() = offer == "trial"

    /** A map kept from yesterday offers nothing: its lessons are open again. The server's clock says so. */
    fun isCurrent(now: Instant = Instant.ofEpochMilli(AppClock.now())): Boolean =
        door.isNotBlank() && (isTrial || offer == "price") &&
            (left > 0 || ResetTime.instant(opensAt)?.isAfter(now) == true)
}

@Serializable
data class ProOfferVideoDto(
    @SerialName("id") val id: String = "",
    @SerialName("media_url") val mediaUrl: String = "",
    @SerialName("link_url") val linkUrl: String? = null,
    @SerialName("button_text") val buttonText: String? = null,
    @SerialName("duration_seconds") val durationSeconds: Int = 0,
)

@Serializable
data class CourseMapDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("level") val level: String = "hsk1",
    @SerialName("units") val units: List<CourseUnitDto> = emptyList(),
    @SerialName("progress") val progress: CourseProgressDto = CourseProgressDto(),
    @SerialName("user") val user: CourseUserDto = CourseUserDto(),
    @SerialName("notify") val notify: CourseNotifyDto = CourseNotifyDto(),
    @SerialName("study_setup") val studySetup: CourseStudySetupDto? = null,
    @SerialName("today") val today: CourseTodayDto? = null,
    /** Absent for a learner without Quests, and then nothing about them is shown. */
    @SerialName("quests") val quests: CourseQuestsDto? = null,
    @SerialName("foundation") val foundation: CourseFoundationDto? = null,
    @SerialName("hsk30") val hsk30: CourseHsk30Dto? = null,
    /**
     * What the server says about today's free lesson allowance.
     *
     * The map already carried it; the client simply never read it, so a spent
     * allowance had no reason and no reopening hour to show. The hour is never
     * assumed here — an absent value means the server did not say.
     */
    @SerialName("lesson_limit") val lessonLimit: CourseLessonLimitDto? = null,
    /**
     * Small explanation blocks the server decided this learner should see.
     *
     * Empty is the normal case. Which blocks exist, who they are for and
     * whether a long absence brings one back are all decided server-side, so
     * one closed here stays closed in the Mini App and on the desktop.
     */
    @SerialName("hints") val hints: List<AndroidHintDto> = emptyList(),
    @SerialName("pro_expiry_notice") val proExpiryNotice: String? = null,
    @SerialName("pro_expiry_title") val proExpiryTitle: String? = null,
    /** The bot a shared moment links to (`https://t.me/<bot>`), as the Mini App uses. */
    @SerialName("bot_username") val botUsername: String? = null,
    /** 2 while the shared card shell is switched on for this learner; absent = the previous cards. */
    @SerialName("card_shell") val cardShell: Int? = null,
    /** The run of correct answers the next lesson continues; sent with [cardShell]. */
    @SerialName("run") val run: CourseRunDto? = null,
    /** Home presence switches; absent from older servers, which keeps the brand icon. */
    @SerialName("home_presence") val homePresence: HomePresenceDto? = null,
    /** Only where the phone's own zone is wrong ([com.pomp.hskai.core.time.LearnerZone]). */
    @SerialName("learner_zone") val learnerZone: String? = null,
    /** Course friends are open for this learner; without it nothing about them is asked or shown. */
    @SerialName("friends") val friends: Boolean = false,
    /** The reminder asks are open for this learner; absent leaves the app as it was. */
    @SerialName("optin") val optin: CourseOptinDto? = null,
    /** Google Play only: the limit window's button opens the subscription window in the browser. */
    @SerialName("pro_in_browser") val proInBrowser: Boolean = false,
)

/** Today's run of correct answers and the learner's best; [record] only after a lesson that beat it. */
@Serializable
data class CourseRunDto(
    @SerialName("n") val n: Int = 0,
    @SerialName("best") val best: Int = 0,
    @SerialName("record") val record: Int = 0,
)

/** A finished lesson's run, sent only when the course map carried one. */
@Serializable
data class CourseRunReportDto(
    @SerialName("graded") val graded: Int,
    @SerialName("max") val max: Int,
    @SerialName("end") val end: Int,
)

@Serializable
data class CourseHsk30AccessDto(
    @SerialName("feature_enabled") val featureEnabled: Boolean = false,
    @SerialName("paid_access") val paidAccess: Boolean = false,
    @SerialName("permanently_unlocked") val permanentlyUnlocked: Boolean = false,
    @SerialName("payment_pending") val paymentPending: Boolean = false,
    @SerialName("provisional_access") val provisionalAccess: Boolean = false,
    @SerialName("payment_rejected") val paymentRejected: Boolean = false,
    @SerialName("allowed") val allowed: Boolean = false,
    @SerialName("reason") val reason: String = "",
)

@Serializable
data class CourseHsk30PromoDto(
    @SerialName("eligible") val eligible: Boolean = false,
    @SerialName("reason") val reason: String = "",
    @SerialName("recommended_level") val recommendedLevel: String = "nhsk1",
    @SerialName("shown_count") val shownCount: Int = 0,
    @SerialName("max_shows") val maxShows: Int = 2,
)

@Serializable
data class CourseHsk30NewBadgeDto(
    @SerialName("is_new") val isNew: Boolean = false,
    @SerialName("enabled_at") val enabledAt: String? = null,
    @SerialName("new_until") val newUntil: String? = null,
)

@Serializable
data class CourseHsk30Dto(
    @SerialName("active_track") val activeTrack: String = "hsk20",
    @SerialName("active_level") val activeLevel: String = "",
    @SerialName("saved_level_hsk20") val savedLevelHsk20: String = "hsk1",
    @SerialName("saved_level_hsk30") val savedLevelHsk30: String = "nhsk1",
    @SerialName("has_saved_hsk30") val hasSavedHsk30: Boolean = false,
    @SerialName("access") val access: CourseHsk30AccessDto = CourseHsk30AccessDto(),
    @SerialName("live_levels") val liveLevels: List<String> = listOf("nhsk1"),
    @SerialName("new_badge") val newBadge: CourseHsk30NewBadgeDto = CourseHsk30NewBadgeDto(),
    @SerialName("payment_enabled") val paymentEnabled: Boolean = false,
    @SerialName("price_tjs") val priceTjs: Int = 0,
    @SerialName("price_display") val priceDisplay: String = "",
    @SerialName("promo") val promo: CourseHsk30PromoDto = CourseHsk30PromoDto(),
)

@Serializable
data class CourseTrackSwitchRequest(
    @SerialName("target_track") val targetTrack: String,
    @SerialName("level") val level: String? = null,
)

@Serializable
data class Hsk30PromoMarkResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("recorded") val recorded: Boolean = false,
    @SerialName("recommended_level") val recommendedLevel: String = "nhsk1",
    @SerialName("eligible") val eligible: Boolean = false,
    @SerialName("reason") val reason: String = "",
    @SerialName("shown_count") val shownCount: Int = 0,
    @SerialName("max_shows") val maxShows: Int = 2,
)

@Serializable
data class CourseStudySetupDto(
    @SerialName("goal") val goal: String = "hsk_exam",
    @SerialName("goal_chosen") val goalChosen: Boolean = false,
    @SerialName("daily_minutes") val dailyMinutes: Int = 10,
    @SerialName("preferred_focus") val preferredFocus: String? = null,
    @SerialName("daily_goal_xp") val dailyGoalXp: Int = 30,
    @SerialName("daily_goal_is_custom") val dailyGoalIsCustom: Boolean = false,
    @SerialName("plan_size") val planSize: Int = 2,
    @SerialName("pending_goal") val pendingGoal: Boolean = false,
    @SerialName("pending") val pending: Boolean = false,
)

@Serializable
data class CourseFoundationDto(
    @SerialName("id") val id: String = "starter0_hsk1",
    @SerialName("version") val version: Int = 1,
    @SerialName("required") val required: Boolean = false,
    @SerialName("completed") val completed: Boolean = false,
    @SerialName("status") val status: String = "optional",
)

@Serializable
data class CourseTodayDto(
    @SerialName("goal_xp") val goalXp: Int = 0,
    @SerialName("done_xp") val doneXp: Int = 0,
    @SerialName("streak") val streak: Int = 0,
    @SerialName("total") val total: Int = 0,
    @SerialName("done") val done: Int = 0,
    @SerialName("complete") val complete: Boolean = false,
    @SerialName("tasks") val tasks: List<CourseTodayTaskDto> = emptyList(),
    @SerialName("level") val level: String = "",
    @SerialName("local_day") val localDay: String = "",
)

@Serializable
data class CourseTodayTaskDto(
    @SerialName("type") val type: String = "",
    @SerialName("ref") val ref: String? = null,
    @SerialName("skill") val skill: String? = null,
    @SerialName("role") val role: String? = null,
    @SerialName("done") val done: Boolean = false,
    @SerialName("access") val access: String = "open",
    @SerialName("available") val available: Boolean = true,
)

@Serializable
data class CourseUnitDto(
    @SerialName("no") val number: Int = 0,
    @SerialName("title") val title: LocalizedText = LocalizedText(),
    @SerialName("status") val status: String? = null,
    @SerialName("milestone") val milestone: CourseMilestoneDto? = null,
    @SerialName("lessons") val lessons: List<CourseLessonDto> = emptyList(),
)

@Serializable
data class CourseMilestoneDto(
    @SerialName("title") val title: LocalizedText = LocalizedText(),
    @SerialName("status") val status: String = "locked",
)

@Serializable
data class CourseLessonDto(
    @SerialName("n") val order: Int = 0,
    @SerialName("src") val sourceLesson: Int = 0,
    @SerialName("part") val part: Int = 0,
    @SerialName("part_count") val partCount: Int = 0,
    @SerialName("checkpoint") val checkpoint: Boolean = false,
    @SerialName("status") val status: String = "locked",
    @SerialName("zh") val hanzi: String = "",
    @SerialName("py") val pinyin: String = "",
    @SerialName("tr") val subtitle: LocalizedText = LocalizedText(),
    @SerialName("completion_allowed") val completionAllowed: Boolean = false,
    @SerialName("completion_error") val completionError: String? = null,
    @SerialName("preview_half") val previewHalf: Boolean = false,
    @SerialName("locked_premium") val lockedPremium: Boolean = false,
    /** The admin put the course in "ads" mode: a watched ad opens this one. */
    @SerialName("ad_unlockable") val adUnlockable: Boolean = false,
)

@Serializable
data class CourseProgressDto(
    @SerialName("completed") val completed: Int = 0,
    @SerialName("xp") val xp: Int = 0,
    @SerialName("daily_xp") val dailyXp: Int = 0,
    @SerialName("weekly_xp") val weeklyXp: Int = 0,
    @SerialName("streak") val streak: Int = 0,
    @SerialName("longest_streak") val longestStreak: Int = 0,
    @SerialName("league") val league: String = "",
    @SerialName("week_activity_dates") val weekActivityDates: List<String> = emptyList(),
    @SerialName("local_date") val localDate: String? = null,
    @SerialName("last_activity_date") val lastActivityDate: String? = null,
    @SerialName("week_start") val weekStart: String? = null,
    @SerialName("reward_chest") val rewardChest: RewardChestDto? = null,
    /** ALR-15: a moment still pending, e.g. a streak started in the bot or by voice. */
    @SerialName("moment") val moment: CourseMomentDto? = null,
    /** ALR-30: the year in review or the month's recap, kept on the course map for its window. */
    @SerialName("recap_badge") val recapBadge: CourseMomentDto? = null,
    /** ALR-05: the freeze reserve and this week's kept days. */
    @SerialName("streak_freezes") val streakFreezes: StreakFreezesDto? = null,
    /** ALR-05: the Pro learner's monthly repair offer. */
    @SerialName("streak_repair") val streakRepair: StreakRepairDto? = null,
    /** ALR-22: the widget panda looks unlocked by streak days. */
    @SerialName("widget_looks") val widgetLooks: WidgetLooksDto? = null,
    /** ALR-22: the widget's special state (new_user, comeback, streak_broken), or null. */
    @SerialName("widget_special") val widgetSpecial: WidgetSpecialDto? = null,
    /** Home presence: today and the four days before it (studied, freeze, repair or none). */
    @SerialName("recent_days") val recentDays: List<RecentDayDto> = emptyList(),
    /** ALR-33 to ALR-35: the streak journey, only for a learner who has it. */
    @SerialName("streak_journey") val streakJourney: StreakJourneyDto? = null,
)

/** Home presence: one day of the widget calendar, exactly as the server kept it. */
@Serializable
data class RecentDayDto(
    @SerialName("date") val date: String = "",
    @SerialName("kind") val kind: String = "none",
)

/** Home presence: what this learner's Android home screen may follow. */
@Serializable
data class HomePresenceDto(
    @SerialName("version") val version: Int = 0,
    /** The launcher icon may follow the learner's day (server allowlist, default off). */
    @SerialName("dynamic_icon") val dynamicIcon: Boolean = false,
    /** The running clock of a streak that ends tonight (server allowlist, default off; never in quiet time). */
    @SerialName("countdown") val countdown: Boolean = false,
    /** The server's time at this very answer; the phone carries it on by its time since boot. */
    @SerialName("server_time_ms") val serverTimeMs: Long = 0,
    /** Null where this answer did not read it: the last one known stays. */
    @SerialName("rest") val rest: HomePresenceRestDto? = null,
)

/** When the learner asked to be left alone: a rest until a moment, and quiet hours (`HH:MM`) of every day. */
@Serializable
data class HomePresenceRestDto(
    @SerialName("pause_until_ms") val pauseUntilMs: Long? = null,
    @SerialName("quiet_start") val quietStart: String? = null,
    @SerialName("quiet_end") val quietEnd: String? = null,
)

/** ALR-22: the widget's Panda collection, exactly as the server keeps it. */
@Serializable
data class WidgetLooksDto(
    @SerialName("total") val total: Int = 0,
    /** The open scenes by number, each with its day; null for the days before the dates were kept. */
    @SerialName("open") val open: Map<String, String?> = emptyMap(),
    /** The scene opened last and its day. */
    @SerialName("newest") val newest: Int? = null,
    @SerialName("newest_day") val newestDay: String? = null,
    /** The once-only unlock screen's report key (`widget-look:<day>:<scene>`), or null. */
    @SerialName("moment_key") val momentKey: String? = null,
)

@Serializable
data class WidgetSpecialDto(
    @SerialName("kind") val kind: String = "",
    @SerialName("streak") val streak: Int = 0,
)

/** Exact CourseGamificationService reward-chest snapshot used by Mini App. */
@Serializable
data class RewardChestDto(
    @SerialName("ready") val ready: Boolean = false,
    @SerialName("progress") val progress: Int = 0,
    @SerialName("next_xp") val nextXp: Int = 0,
)

@Serializable
data class RewardChestOpenResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("error") val error: String? = null,
    @SerialName("reward_type") val rewardType: String? = null,
    @SerialName("reward_value") val rewardValue: Int = 0,
    @SerialName("xp") val xp: Int = 0,
    @SerialName("daily_xp") val dailyXp: Int = 0,
    @SerialName("reward_chest") val rewardChest: RewardChestDto? = null,
)

@Serializable
data class CourseUserDto(
    @SerialName("name") val name: String = "",
    @SerialName("avatar") val avatar: String = "",
    /** The learner's Telegram photo, served from our own origin. */
    @SerialName("avatar_url") val avatarUrl: String = "",
    @SerialName("language") val language: String = "ru",
    @SerialName("is_paid") val isPaid: Boolean = false,
    @SerialName("referral_code") val referralCode: String = "",
)

@Serializable
data class CourseNotifyDto(
    @SerialName("enabled") val enabled: Boolean = true,
)

@Serializable
data class CourseCompleteRequest(
    @SerialName("lesson_order") val lessonOrder: Int,
    @SerialName("event_id") val eventId: String,
    /** The course that served this lesson, even if the account switched later. */
    @SerialName("expected_level") val expectedLevel: String,
    @SerialName("mistakes") val mistakes: List<CourseMistakeDto> = emptyList(),
    /** Present only for a lesson an ad opened; the server checks its record. */
    @SerialName("access_ref") val accessRef: String = "",
    /** Never sent to a server whose map had no `run`: an older one refuses unknown fields. */
    @SerialName("run") val run: CourseRunReportDto? = null,
)

@Serializable
data class CourseMistakeDto(
    @SerialName("material_ref") val materialRef: String,
    @SerialName("selected_index") val selectedIndex: Int? = null,
    @SerialName("selected_answer") val selectedAnswer: String? = null,
    @SerialName("selected_tokens") val selectedTokens: List<String>? = null,
    @SerialName("selected_left_index") val selectedLeftIndex: Int? = null,
    @SerialName("selected_right_index") val selectedRightIndex: Int? = null,
)

@Serializable
data class CourseCompleteResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("completed_lesson") val completedLesson: Int = 0,
    @SerialName("next_lesson") val nextLesson: Int? = null,
    @SerialName("completed_lessons_count") val completedLessonsCount: Int = 0,
    @SerialName("gamification") val gamification: CourseGamificationDto = CourseGamificationDto(),
    @SerialName("rank_before") val rankBefore: Int = 0,
    @SerialName("rank_after") val rankAfter: Int = 0,
    @SerialName("duplicate") val duplicate: Boolean = false,
    @SerialName("learning_result") private val learningResultPayload: JsonElement? = null,
    /** Learning Loop (3.4): sent only to a client that declared the capability. */
    @SerialName("learning_loop_result") private val learningLoopPayload: JsonElement? = null,
    /** At most one reminder ask for the end of this lesson. */
    @SerialName("optin") val optin: LessonOptinDto? = null,
) {
    /** Read leniently, like [learningResult]: a bad frame hides only its own lines. */
    val learningLoopResult: LearningLoopResult?
        get() = parseLearningLoopResult(learningLoopPayload)

    /** Display data can fail independently of the saved completion acknowledgement. */
    val learningResult: CourseLearningResultDto?
        get() {
            val payload = learningResultPayload as? JsonObject ?: return null
            val review = payload["review"]
            if (review == JsonNull) return CourseLearningResultDto(review = null)
            val fields = review as? JsonObject ?: return null
            val prompt = fields.learningResultText("prompt") ?: return null
            val correction = fields.learningResultText("correction") ?: return null
            return CourseLearningResultDto(CourseLearningReviewDto(prompt, correction))
        }
}

data class CourseLearningResultDto(val review: CourseLearningReviewDto?)

data class CourseLearningReviewDto(val prompt: String, val correction: String)

private fun JsonObject.learningResultText(key: String): String? =
    (get(key) as? JsonPrimitive)?.takeIf { it.isString }?.content?.takeIf { it.isNotBlank() }

@Serializable
data class LessonUnlockRequest(
    @SerialName("lesson_order") val lessonOrder: Int,
    @SerialName("score") val score: Int,
    @SerialName("expected_level") val expectedLevel: String,
)

@Serializable
data class LessonUnlockResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("lesson_order") val lessonOrder: Int = 0,
    @SerialName("completed_lessons_count") val completedLessonsCount: Int = 0,
)

@Serializable
data class CourseSkipTestResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("level") val level: String = "",
    @SerialName("lesson_order") val lessonOrder: Int = 0,
    @SerialName("questions") val questions: List<CourseSkipQuestionDto>,
)

@Serializable
data class CourseSkipQuestionDto(
    @SerialName("material_ref") val materialRef: String,
    @SerialName("card") val card: JsonObject,
)

@Serializable
data class CourseLessonResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("level") val level: String = "hsk1",
    @SerialName("lesson_order") val lessonOrder: Int = 0,
    @SerialName("preview_half") val previewHalf: Boolean = false,
    @SerialName("preview_card_limit") val previewCardLimit: Int = 0,
    @SerialName("total_cards") val totalCards: Int = 0,
    @SerialName("completion_allowed") val completionAllowed: Boolean = false,
    @SerialName("completion_error") val completionError: String? = null,
    @SerialName("lesson") val lesson: JsonObject = JsonObject(emptyMap()),
)

@Serializable
data class LanguageRequest(
    @SerialName("language") val language: String,
)

@Serializable
data class DictionaryResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("version") val version: String = "",
    @SerialName("language") val language: String = "",
    @SerialName("words") val words: List<DictionaryWordDto> = emptyList(),
)

@Serializable
data class DictionaryWordDto(
    @SerialName("h") val hanzi: String = "",
    @SerialName("p") val pinyin: String = "",
    @SerialName("m") val meaning: String = "",
    @SerialName("lv") val level: String = "",
)

/**
 * How one character is written: each stroke as an SVG path, in the
 * hanzi-writer 1024-unit grid with its origin at the bottom left.
 */
@Serializable
data class StrokeDataDto(
    @SerialName("strokes") val strokes: List<String> = emptyList(),
    /**
     * The centre line of each stroke, as `[x, y]` points on the same 1024 grid.
     *
     * hanzi-writer has always sent these and the server passes the file
     * through untouched; Android simply never read them. They are what makes
     * the animation a stroke being written rather than an outline being
     * traced — see `StrokeAnimation`.
     */
    @SerialName("medians") val medians: List<List<List<Float>>> = emptyList(),
)

@Serializable
data class NotificationsRequest(
    @SerialName("enabled") val enabled: Boolean,
)

@Serializable
data class OkResponse(
    @SerialName("ok") val ok: Boolean = false,
)
