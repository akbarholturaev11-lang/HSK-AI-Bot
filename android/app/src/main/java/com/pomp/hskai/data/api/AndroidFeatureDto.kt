package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
data class AndroidProfileResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("support_url") val supportUrl: String = "",
    @SerialName("user") val user: AndroidProfileUserDto = AndroidProfileUserDto(),
    @SerialName("stats") val stats: AndroidProfileStatsDto = AndroidProfileStatsDto(),
    @SerialName("subscription") val subscription: AndroidProfileSubscriptionDto =
        AndroidProfileSubscriptionDto(),
)

@Serializable
data class AndroidBugReportRequest(
    val description: String,
    @SerialName("screenshot_data_url") val screenshotDataUrl: String = "",
    @SerialName("app_version") val appVersion: String,
    val screen: String = "",
)

@Serializable
data class AndroidBugReportResponse(
    val ok: Boolean = false,
)

@Serializable
data class AndroidProfileUserDto(
    @SerialName("name") val name: String = "",
    @SerialName("avatar") val avatar: String = "",
    @SerialName("avatar_key") val avatarKey: String = "",
    @SerialName("telegram_username") val telegramUsername: String = "",
    @SerialName("phone") val phone: String = "",
    @SerialName("level") val level: String = "hsk1",
    @SerialName("language") val language: String = "uz",
)

@Serializable
data class AndroidProfileUpdateRequest(
    @SerialName("display_name") val displayName: String,
    @SerialName("avatar_key") val avatarKey: String,
)

@Serializable
data class AndroidProfileStatsDto(
    @SerialName("xp") val xp: Int = 0,
    @SerialName("streak") val streak: Int = 0,
    @SerialName("league") val league: String = "",
    @SerialName("weekly_xp") val weeklyXp: Int = 0,
    @SerialName("completed_lessons") val completedLessons: Int = 0,
    @SerialName("mistakes") val mistakes: Int = 0,
    @SerialName("answer_accuracy") val answerAccuracy: AndroidProfileAccuracyDto = AndroidProfileAccuracyDto(),
)

@Serializable
data class AndroidAnswerAccuracyBreakdownDto(
    @SerialName("percent") val percent: Int? = null,
    @SerialName("correct") val correct: Int = 0,
    @SerialName("total") val total: Int = 0,
    @SerialName("wrong") val wrong: Int = 0,
)

@Serializable
data class AndroidProfileAccuracyDto(
    @SerialName("overall") val overall: AndroidAnswerAccuracyBreakdownDto = AndroidAnswerAccuracyBreakdownDto(),
    @SerialName("today") val today: AndroidAnswerAccuracyBreakdownDto = AndroidAnswerAccuracyBreakdownDto(),
    @SerialName("local_date") val localDate: String = "",
    @SerialName("scope") val scope: String = "",
    @SerialName("partial_history") val partialHistory: Boolean = true,
)

@Serializable
data class AndroidProfileSubscriptionDto(
    @SerialName("status") val status: String = "",
    @SerialName("is_paid") val isPaid: Boolean = false,
    @SerialName("until") val until: String? = null,
)

/**
 * Whether the learner may still take the seven free days, and why not.
 *
 * The client never works this out for itself: one Telegram account gets one
 * trial and only the server knows that. The reason is carried so a refusal can
 * be shown rather than swallowed.
 */
@Serializable
data class AndroidTrialDto(
    @SerialName("eligible") val eligible: Boolean = false,
    @SerialName("active") val active: Boolean = false,
    @SerialName("reason") val reason: String = "",
    @SerialName("days") val days: Int = 0,
    @SerialName("ends_at") val endsAt: String? = null,
)

@Serializable
data class AndroidTrialStatusResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("trial") val trial: AndroidTrialDto = AndroidTrialDto(),
)

@Serializable
data class AndroidTrialStartResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("error") val error: String = "",
    @SerialName("days") val days: Int = 0,
    @SerialName("ends_at") val endsAt: String? = null,
)

@Serializable
data class AndroidSubscriptionOverviewResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("checkout_allowed") val checkoutAllowed: Boolean = false,
    @SerialName("read_only_reason") val readOnlyReason: String = "",
    @SerialName("access") val access: AndroidSubscriptionAccessDto =
        AndroidSubscriptionAccessDto(),
    @SerialName("billing") val billing: AndroidBillingDto = AndroidBillingDto(),
)

/** Canonical Mini App checkout payloads, consumed by the APK flavor only. */
@Serializable
data class SubscriptionPriceDto(
    @SerialName("base_amount") val baseAmount: Int = 0,
    @SerialName("final_amount") val finalAmount: Int = 0,
    @SerialName("currency") val currency: String = "",
    @SerialName("display_base_amount") val displayBaseAmount: String = "",
    @SerialName("display_final_amount") val displayFinalAmount: String = "",
    @SerialName("display_currency") val displayCurrency: String = "",
    @SerialName("discount_percent") val discountPercent: Int = 0,
    @SerialName("discount_applied") val discountApplied: Boolean = false,
)

@Serializable
data class SubscriptionPendingDto(
    @SerialName("id") val id: Int = 0,
    @SerialName("plan_type") val planType: String = "",
    @SerialName("provisional_access") val provisionalAccess: Boolean = false,
)

@Serializable
data class SubscriptionCheckoutOverviewDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("language") val language: String = "uz",
    @SerialName("mode") val mode: String = "subscription",
    @SerialName("checkout_allowed") val checkoutAllowed: Boolean = false,
    @SerialName("read_only_reason") val readOnlyReason: String? = null,
    @SerialName("pending_payment") val pendingPayment: SubscriptionPendingDto? = null,
    @SerialName("prices") val prices: Map<String, Map<String, SubscriptionPriceDto>> = emptyMap(),
    @SerialName("discount") val discount: SubscriptionDiscountDto? = null,
    @SerialName("offer") val offer: SubscriptionOfferDto? = null,
    /** Card plan prices in UZS, RUB and USD for the region step; TJS is `prices`. */
    @SerialName("card_prices") val cardPrices: Map<String, Map<String, SubscriptionCardPriceDto>> = emptyMap(),
    @SerialName("support_url") val supportUrl: String = "",
    @SerialName("attempt_id") val attemptId: String? = null,
    @SerialName("access") val access: AndroidSubscriptionAccessDto = AndroidSubscriptionAccessDto(),
    @SerialName("preferred_currency") val preferredCurrency: String? = null,
    @SerialName("display_currency") val displayCurrency: String = "",
)

@Serializable
data class AndroidSubscriptionCurrencyPreferenceResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("currency") val currency: String? = null,
    @SerialName("display_currency") val displayCurrency: String = "",
    @SerialName("prices") val prices: Map<String, Map<String, SubscriptionPriceDto>> = emptyMap(),
    @SerialName("error") val error: String = "",
)

@Serializable
data class AndroidSubscriptionCurrencyPreferenceRequest(
    @SerialName("currency") val currency: String,
)

@Serializable
data class SubscriptionDiscountDto(
    @SerialName("referral_20_available") val referral20Available: Boolean = false,
    @SerialName("referral_count") val referralCount: Int = 0,
    @SerialName("referral_required") val referralRequired: Int = 3,
    @SerialName("discount_used") val discountUsed: Boolean = false,
    @SerialName("offer_started") val offerStarted: Boolean = false,
    @SerialName("referral_link") val referralLink: String = "",
)

@Serializable
data class SubscriptionCardPriceDto(
    @SerialName("final_amount") val finalAmount: String = "",
    @SerialName("base_amount") val baseAmount: String = "",
    @SerialName("currency") val currency: String = "",
)

@Serializable
data class SubscriptionOfferDto(
    /** `admin_discount` also arrives in the regular checkout when a campaign applied. */
    @SerialName("type") val type: String = "",
    @SerialName("available") val available: Boolean = false,
    @SerialName("percent") val percent: Int = 0,
    @SerialName("title") val title: String = "",
    @SerialName("title_uz") val titleUz: String = "",
    @SerialName("title_ru") val titleRu: String = "",
    @SerialName("title_tj") val titleTj: String = "",
    @SerialName("reason") val reason: String = "",
    @SerialName("reason_uz") val reasonUz: String = "",
    @SerialName("reason_ru") val reasonRu: String = "",
    @SerialName("reason_tj") val reasonTj: String = "",
)

@Serializable
data class SubscriptionDiscountStartResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("discount") val discount: SubscriptionDiscountDto = SubscriptionDiscountDto(),
)

@Serializable
data class SubscriptionCheckoutEventRequest(
    @SerialName("attempt_id") val attemptId: String,
    @SerialName("stage") val stage: String,
    @SerialName("plan_type") val planType: String,
    @SerialName("payment_method") val paymentMethod: String,
)

@Serializable
data class SubscriptionCheckoutEventResponse(
    @SerialName("ok") val ok: Boolean = false,
)

@Serializable
data class SubscriptionQuoteRequest(
    @SerialName("plan_type") val planType: String,
    @SerialName("payment_method") val paymentMethod: String,
    @SerialName("card_country") val cardCountry: String? = null,
    /** `dc_city` or `alif`; only for cards. Omitted (null) by older builds. */
    @SerialName("card_bank") val cardBank: String? = null,
)

@Serializable
data class SubscriptionQrDto(
    @SerialName("available") val available: Boolean = false,
    @SerialName("image_data_url") val imageDataUrl: String = "",
)

@Serializable
data class SubscriptionQuoteDto(
    @SerialName("pay_amount") val payAmount: String = "",
    @SerialName("pay_currency") val payCurrency: String = "",
    @SerialName("pay_base_amount") val payBaseAmount: String = "",
    @SerialName("pay_base_currency") val payBaseCurrency: String = "",
    @SerialName("exchange_rate") val exchangeRate: String = "",
    @SerialName("discount_applied") val discountApplied: Boolean = false,
    @SerialName("discount_percent") val discountPercent: Int = 0,
    @SerialName("payment_details") val paymentDetails: String = "",
    @SerialName("qr") val qr: SubscriptionQrDto? = null,
)

@Serializable
data class SubscriptionQuoteResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("quote") val quote: SubscriptionQuoteDto = SubscriptionQuoteDto(),
)

@Serializable
data class SubscriptionSubmitRequest(
    @SerialName("plan_type") val planType: String,
    @SerialName("payment_method") val paymentMethod: String,
    @SerialName("card_country") val cardCountry: String? = null,
    @SerialName("card_bank") val cardBank: String? = null,
    @SerialName("screenshot_data_url") val screenshotDataUrl: String,
    @SerialName("attempt_id") val attemptId: String? = null,
)

@Serializable
data class SubscriptionSubmitResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("payment_id") val paymentId: Int = 0,
    @SerialName("status") val status: String = "",
    @SerialName("already_pending") val alreadyPending: Boolean = false,
    @SerialName("provisional_access") val provisionalAccess: Boolean = false,
)

@Serializable
data class AndroidSubscriptionAccessDto(
    @SerialName("state") val state: String = "",
    @SerialName("is_paid") val isPaid: Boolean = false,
    @SerialName("expires_at") val expiresAt: String? = null,
)

@Serializable
data class AndroidSubscriptionOpenResponse(
    @SerialName("ok") val ok: Boolean = false,
    /** Where to send the learner. Empty when the server has no bot username. */
    @SerialName("bot_url") val botUrl: String = "",
    /** Whether the bot managed to post the subscription menu into the chat. */
    @SerialName("message_sent") val messageSent: Boolean = false,
)

@Serializable
data class AndroidBillingDto(
    @SerialName("provider") val provider: String = "",
    @SerialName("configured") val configured: Boolean = false,
    @SerialName("bot_url") val botUrl: String = "",
    @SerialName("required_external_config") val requiredExternalConfig: List<String> =
        emptyList(),
)

@Serializable
data class AndroidAdListResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("ads") val ads: List<AndroidAdDto> = emptyList(),
    @SerialName("slot") val slot: String = "",
    /** Echoed back so a mismatch with the build is visible, not silent. */
    @SerialName("channel") val channel: String = "",
)

@Serializable
data class AndroidAdDto(
    @SerialName("id") val id: Int = 0,
    @SerialName("title") val title: String = "",
    /** "video" or "photo". */
    @SerialName("media_type") val mediaType: String = "video",
    /** Server-relative path; the client joins it to the API origin. */
    @SerialName("media_url") val mediaUrl: String = "",
    @SerialName("link_url") val linkUrl: String? = null,
    @SerialName("ad_type") val adType: String = "",
    @SerialName("button_text") val buttonText: String? = null,
    /** How long the learner must watch before the section opens. */
    @SerialName("duration_seconds") val durationSeconds: Int = 0,
    /** Which of the two places this was served for. */
    @SerialName("placement") val placement: String = "",
    /**
     * How long before the learner may close it. The server owns this number:
     * an ad the client could dismiss on its own timing would be no ad at all.
     */
    @SerialName("skip_after_seconds") val skipAfterSeconds: Int = 0,
)

/**
 * Reports that an ad was shown.
 *
 * This is the whole protocol now. There used to be a step before it — an
 * "attempt" that bound a token to the section the ad would unlock — because
 * watching an ad was a way past a limit. It is not any more: a spent
 * allowance shows the paywall, and an ad is only ever shown and counted.
 *
 * The count matters even so: the screen-centre ad has a daily cap, and the
 * server keeps it per Telegram account rather than per device, so what is
 * reported here is what the learner's other devices will also have used up.
 */
@Serializable
data class AndroidAdViewRequest(
    @SerialName("ad_id") val adId: Int,
    @SerialName("watched_seconds") val watchedSeconds: Int,
    @SerialName("placement") val placement: String,
    @SerialName("lesson_order") val lessonOrder: Int = 0,
)

@Serializable
data class AndroidAdViewResponse(
    /**
     * True only when the ad was on screen long enough to count. False is not
     * an error — the learner simply closed it early — and nothing depends on
     * it beyond the daily tally.
     */
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("required_seconds") val requiredSeconds: Int = 0,
    @SerialName("watched_seconds") val watchedSeconds: Int = 0,
)

/**
 * One small explanation block, as the server decided to show it.
 *
 * The client draws it and nothing else: which blocks exist, who sees them,
 * which section each belongs to and whether a long absence brings one back
 * are all server decisions, so a block closed on the phone stays closed in
 * the Mini App.
 */
@Serializable
data class AndroidHintDto(
    @SerialName("key") val key: String = "",
    @SerialName("title") val title: String = "",
    @SerialName("body") val body: String = "",
    /** Which screen it belongs to; null means it is not tied to one. */
    @SerialName("section") val section: String? = null,
)

@Serializable
data class AndroidHintDismissRequest(
    @SerialName("hint") val hint: String,
)

@Serializable
data class AndroidHintDismissResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("saved") val saved: Boolean = false,
)

@Serializable
data class PracticeStartRequest(
    @SerialName("mode") val mode: String,
    @SerialName("level") val level: String,
    @SerialName("language") val language: String,
    @SerialName("skill") val skill: String = "",
    /** Ties this session to the ad that opened it. Empty when none did. */
    @SerialName("access_ref") val accessRef: String = "",
    /**
     * Asks the server to open this section on the strength of a watched ad.
     * It is only a request: the server checks its own record of the watch.
     */
    @SerialName("ad_supported") val adSupported: Boolean = false,
)

@Serializable
data class PracticeCompleteRequest(
    @SerialName("mode") val mode: String,
    @SerialName("level") val level: String,
    @SerialName("language") val language: String,
    @SerialName("skill") val skill: String = "",
    @SerialName("session_id") val sessionId: String,
    @SerialName("answers") val answers: List<PracticeAnswerDto>,
    /**
     * The same values the session was started with. Finishing an ad-opened
     * session without them would be judged against the daily limit, and the
     * learner would lose a practice they had already completed.
     */
    @SerialName("access_ref") val accessRef: String = "",
    @SerialName("ad_supported") val adSupported: Boolean = false,
)

@Serializable
data class PracticeAnswerDto(
    @SerialName("question_id") val questionId: String,
    @SerialName("selected") val selected: Int,
)

/**
 * The HSK exam the test centre opens. This is the Mini App's exam, served by
 * `CourseHskExamService` — not the ten-question level drill behind
 * `PracticeStartRequest`, which is a different thing under a similar name.
 */
@Serializable
data class ExamStartRequest(
    @SerialName("level") val level: String,
    @SerialName("language") val language: String,
    @SerialName("access_ref") val accessRef: String = "",
    @SerialName("ad_supported") val adSupported: Boolean = false,
)

@Serializable
data class ExamAnswerDto(
    @SerialName("question_id") val questionId: String,
    @SerialName("selected_index") val selectedIndex: Int,
)

@Serializable
data class ExamCompleteRequest(
    @SerialName("session_id") val sessionId: String,
    @SerialName("level") val level: String = "",
    @SerialName("language") val language: String = "",
    @SerialName("answers") val answers: List<ExamAnswerDto> = emptyList(),
)

@Serializable
data class ExamStartResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("session") val session: ExamSessionDto? = null,
)

@Serializable
data class ExamSessionDto(
    @SerialName("id") val id: String = "",
    @SerialName("level") val level: String = "",
    @SerialName("duration_min") val durationMin: Int = 0,
    @SerialName("pass_score") val passScore: Int = 0,
    @SerialName("questions") val questions: List<ExamQuestionDto> = emptyList(),
)

@Serializable
data class ExamQuestionDto(
    @SerialName("id") val id: String = "",
    @SerialName("format") val format: String = "",
    @SerialName("section") val section: String = "",
    @SerialName("prompt") val prompt: String = "",
    @SerialName("sentence") val sentence: String = "",
    @SerialName("audio_text") val audioText: String = "",
    @SerialName("options") val options: List<String> = emptyList(),
)

@Serializable
data class ExamCompleteResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("duplicate") val duplicate: Boolean = false,
    @SerialName("score") val score: Int = 0,
    @SerialName("total") val total: Int = 0,
    @SerialName("percent") val percent: Int = 0,
    @SerialName("pass_score") val passScore: Int = 0,
    @SerialName("passed") val passed: Boolean = false,
    @SerialName("section_scores") val sectionScores: Map<String, ExamSectionScoreDto> = emptyMap(),
    @SerialName("reward") val reward: CourseGamificationDto = CourseGamificationDto(),
    @SerialName("wrong_items") val wrongItems: List<PracticeWrongDto> = emptyList(),
)

@Serializable
data class ExamSectionScoreDto(
    @SerialName("score") val score: Int = 0,
    @SerialName("total") val total: Int = 0,
    @SerialName("percent") val percent: Int = 0,
)

@Serializable
data class PracticeStartResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("session") val session: PracticeSessionDto? = null,
)

@Serializable
data class PracticeSessionDto(
    @SerialName("id") val id: String = "",
    @SerialName("mode") val mode: String = "",
    @SerialName("skill") val skill: String = "",
    @SerialName("level") val level: String = "",
    @SerialName("questions") val questions: List<PracticeQuestionDto> = emptyList(),
)

@Serializable
data class PracticeQuestionDto(
    @SerialName("id") val id: String = "",
    @SerialName("level") val level: String = "",
    @SerialName("lesson") val lesson: Int = 0,
    @SerialName("type") val type: String = "",
    @SerialName("subtype") val subtype: String = "",
    @SerialName("prompt") val prompt: String = "",
    @SerialName("sentence") val sentence: String = "",
    @SerialName("audio_text") val audioText: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("options") val options: List<String> = emptyList(),
    @SerialName("answer_index") val answerIndex: Int = -1,
    @SerialName("explanation") val explanation: String = "",
)

@Serializable
data class PracticeCompleteResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("score") val score: Int = 0,
    @SerialName("total") val total: Int = 0,
    @SerialName("percent") val percent: Int = 0,
    @SerialName("recommendation") val recommendation: String = "",
    @SerialName("wrong_items") val wrongItems: List<PracticeWrongDto> = emptyList(),
    @SerialName("reward") val reward: JsonObject? = null,
)

@Serializable
data class PracticeWrongDto(
    @SerialName("question") val question: String = "",
    @SerialName("selected_answer") val selectedAnswer: String = "",
    @SerialName("correct_answer") val correctAnswer: String = "",
    @SerialName("explanation") val explanation: String = "",
    @SerialName("pinyin") val pinyin: String = "",
)

@Serializable
data class MistakesOverviewResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("summary") val summary: MistakeSummaryDto = MistakeSummaryDto(),
    @SerialName("items") val items: List<MistakeItemDto> = emptyList(),
    /** `view=targets`: one row per word/sentence the learner got wrong. */
    @SerialName("targets") val targets: List<MistakeTargetDto> = emptyList(),
)

/**
 * What the learner did not know — a word or a Chinese sentence — rather than
 * the question that caught it. The review drills it in three different
 * exercises; [passed] of [required] shows how far that has come.
 */
@Serializable
data class MistakeTargetDto(
    @SerialName("id") val id: Int = 0,
    @SerialName("category") val category: String = "",
    @SerialName("kind") val kind: String = "",
    @SerialName("zh") val zh: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("meaning") val meaning: String = "",
    @SerialName("translation") val translation: String = "",
    @SerialName("wrong") val wrong: String = "",
    @SerialName("passed") val passed: Int = 0,
    @SerialName("required") val required: Int = 3,
    @SerialName("count") val count: Int = 0,
    @SerialName("level") val level: String? = null,
    @SerialName("sources") val sources: List<String> = emptyList(),
    /** Only for `kind == "question"`: an old question kept as it was asked. */
    @SerialName("question") val question: String = "",
    @SerialName("answer") val answer: String = "",
)

@Serializable
data class MistakeSummaryDto(
    @SerialName("total") val total: Int = 0,
    @SerialName("categories") val categories: Map<String, Int> = emptyMap(),
)

@Serializable
data class MistakeItemDto(
    @SerialName("id") val id: Int = 0,
    @SerialName("category") val category: String = "",
    @SerialName("source") val source: String = "",
    @SerialName("level") val level: String? = null,
    @SerialName("lesson") val lesson: Int? = null,
    @SerialName("question") val question: String = "",
    @SerialName("sentence") val sentence: String = "",
    @SerialName("audio_text") val audioText: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("user_answer") val userAnswer: String? = null,
    @SerialName("correct_answer") val correctAnswer: String = "",
    @SerialName("explanation") val explanation: String? = null,
    @SerialName("count") val count: Int = 0,
)

@Serializable
data class MistakeReviewStartRequest(
    @SerialName("ad_supported") val adSupported: Boolean = false,
    @SerialName("access_ref") val accessRef: String = "",
    /** A category scopes the review; null is every category. */
    @SerialName("category") val category: String? = null,
    /**
     * The exercise kinds this build can draw. Omitted, the server assumes an
     * old build and sends only option questions.
     */
    @SerialName("formats") val formats: List<String>? = null,
    /**
     * NXT-001 3.7: this build grades on the phone, so each question carries
     * its `key`. Left false (and so unsent), the server keeps today's shape.
     */
    @SerialName("local_grading") val localGrading: Boolean = false,
)

@Serializable
data class MistakeReviewStartResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("session") val session: MistakeReviewSessionDto? = null,
)

@Serializable
data class MistakeReviewSessionDto(
    @SerialName("id") val id: String = "",
    @SerialName("questions") val questions: List<MistakeReviewQuestionDto> = emptyList(),
    @SerialName("version") val version: Int = 0,
    @SerialName("category") val category: String = "all",
    @SerialName("targets") val targets: Int = 0,
)

@Serializable
data class MistakeReviewQuestionDto(
    @SerialName("id") val id: String = "",
    @SerialName("category") val category: String = "",
    @SerialName("prompt") val prompt: String = "",
    @SerialName("options") val options: List<String> = emptyList(),
    @SerialName("sentence") val sentence: String = "",
    @SerialName("audio_text") val audioText: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("format") val format: String = "",
    /** Sentence building: the shuffled tiles. Empty for an option question. */
    @SerialName("tokens") val tokens: List<String> = emptyList(),
    /** A listening exercise: the audio plays by itself when it opens. */
    @SerialName("autoplay") val autoplay: Boolean = false,
    /** What the server grades with; sent only when the request asked for local grading. */
    @SerialName("key") val key: MistakeReviewKeyDto? = null,
) {
    val isBuilder: Boolean get() = tokens.isNotEmpty()
}

/** NXT-001 3.7: one of [answerIndex] / [answerTokens], as `mistake_drill_factory.grading_key` builds it. */
@Serializable
data class MistakeReviewKeyDto(
    @SerialName("answer_index") val answerIndex: Int? = null,
    @SerialName("answer_tokens") val answerTokens: List<String>? = null,
    @SerialName("correct_answer") val correctAnswer: String = "",
    @SerialName("explanation") val explanation: String = "",
)

/** Exactly one of [selectedIndex] / [selectedTokens]; the other stays null and is not sent. */
@Serializable
data class MistakeReviewAnswerRequest(
    @SerialName("session_id") val sessionId: String,
    @SerialName("question_id") val questionId: String,
    @SerialName("selected_index") val selectedIndex: Int? = null,
    @SerialName("selected_tokens") val selectedTokens: List<String>? = null,
    /** The verdict this phone showed. The server never uses it; a mismatch is only logged. */
    @SerialName("local_correct") val localCorrect: Boolean? = null,
)

@Serializable
data class MistakeReviewAnswerResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("question_id") val questionId: String = "",
    @SerialName("selected_index") val selectedIndex: Int = -1,
    @SerialName("correct") val correct: Boolean = false,
    @SerialName("correct_index") val correctIndex: Int = -1,
    @SerialName("correct_answer") val correctAnswer: String = "",
    @SerialName("explanation") val explanation: String = "",
    @SerialName("selected_tokens") val selectedTokens: List<String> = emptyList(),
)

@Serializable
data class MistakeReviewCompleteRequest(
    @SerialName("session_id") val sessionId: String,
    @SerialName("answers") val answers: List<MistakeReviewCompleteAnswerDto>,
)

@Serializable
data class MistakeReviewCompleteAnswerDto(
    @SerialName("question_id") val questionId: String,
    @SerialName("selected_index") val selectedIndex: Int,
)

@Serializable
data class MistakeReviewCompleteResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("duplicate") val duplicate: Boolean = false,
    @SerialName("score") val score: Int = 0,
    @SerialName("total") val total: Int = 0,
    @SerialName("percent") val percent: Int = 0,
    @SerialName("remaining") val remaining: Int = 0,
    /** Mistakes that passed all three exercises in this round and are closed. */
    @SerialName("cleared") val cleared: Int = 0,
    @SerialName("reward") val reward: JsonObject? = null,
)

@Serializable
data class RatingResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("rank") val rank: Int = 0,
    @SerialName("league") val league: String = "",
    @SerialName("league_size") val leagueSize: Int = 0,
    @SerialName("weekly_xp") val weeklyXp: Int = 0,
    @SerialName("daily_xp") val dailyXp: Int = 0,
    @SerialName("streak") val streak: Int = 0,
    /** Seconds until the weekly league reset. 0 when the server did not send one. */
    @SerialName("weekly_reset_seconds") val weeklyResetSeconds: Long = 0,
    @SerialName("leaderboard") val leaderboard: List<RatingEntryDto> = emptyList(),
)

/**
 * A duel with someone from the leaderboard: both answer the same short quiz.
 *
 * The opponent is named by an opaque reference the leaderboard carries — the
 * rows deliberately hold no telegram ids.
 */
@Serializable
data class ChallengeListResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("pending_count") val pendingCount: Int = 0,
    @SerialName("active_count") val activeCount: Int = 0,
    @SerialName("items") val items: List<ChallengeDto> = emptyList(),
)

@Serializable
data class ChallengeDto(
    @SerialName("id") val id: Int = 0,
    @SerialName("status") val status: String = "",
    @SerialName("viewer_role") val viewerRole: String = "",
    @SerialName("viewer_done") val viewerDone: Boolean = false,
    @SerialName("opponent_done") val opponentDone: Boolean = false,
    @SerialName("other_user") val otherUser: ChallengeUserDto = ChallengeUserDto(),
    @SerialName("challenger_score") val challengerScore: Int? = null,
    @SerialName("opponent_score") val opponentScore: Int? = null,
    @SerialName("winner_role") val winnerRole: String? = null,
)

@Serializable
data class ChallengeUserDto(
    @SerialName("name") val name: String = "",
    @SerialName("username") val username: String = "",
)

@Serializable
data class ChallengeCreateRequest(
    @SerialName("opponent_ref") val opponentRef: String,
    @SerialName("level") val level: String = "",
    @SerialName("language") val language: String = "",
)

@Serializable
data class ChallengeRespondRequest(
    @SerialName("action") val action: String,
)

@Serializable
data class ChallengeSubmitRequest(
    @SerialName("answers") val answers: List<ChallengeAnswerDto> = emptyList(),
    @SerialName("duration_seconds") val durationSeconds: Int = 0,
)

@Serializable
data class ChallengeAnswerDto(
    @SerialName("question_id") val questionId: String,
    @SerialName("selected_index") val selectedIndex: Int,
)

@Serializable
data class ChallengeActionResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("error") val error: String = "",
    @SerialName("duplicate") val duplicate: Boolean = false,
    /** True only when Telegram accepted the opponent notification. */
    @SerialName("notification_sent") val notificationSent: Boolean = false,
)

@Serializable
data class ChallengeStartResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("session") val session: ChallengeSessionDto = ChallengeSessionDto(),
)

@Serializable
data class ChallengeSessionDto(
    @SerialName("id") val id: String = "",
    @SerialName("challenge_id") val challengeId: Int = 0,
    @SerialName("questions") val questions: List<ChallengeQuestionDto> = emptyList(),
)

@Serializable
data class ChallengeQuestionDto(
    @SerialName("id") val id: String = "",
    @SerialName("prompt") val prompt: String = "",
    @SerialName("sentence") val sentence: String = "",
    @SerialName("audio_text") val audioText: String = "",
    @SerialName("options") val options: List<String> = emptyList(),
)

@Serializable
data class RatingEntryDto(
    @SerialName("rank") val rank: Int = 0,
    @SerialName("name") val name: String = "",
    @SerialName("username") val username: String = "",
    @SerialName("avatar_key") val avatarKey: String = "",
    @SerialName("xp") val xp: Int = 0,
    @SerialName("course_level") val courseLevel: String = "",
    @SerialName("is_paid") val isPaid: Boolean = false,
    @SerialName("is_current_user") val isCurrentUser: Boolean = false,
    /** Opaque stand-in resolved only against a server-approved visible list. */
    @SerialName("challenge_ref") val challengeRef: String = "",
)

@Serializable
data class ReferralOverviewResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("code") val code: String = "",
    @SerialName("link") val link: String = "",
    @SerialName("invited") val invited: Int = 0,
    @SerialName("activated") val activated: Int = 0,
    @SerialName("trial_progress") val trialProgress: Int = 0,
    @SerialName("trial_required") val trialRequired: Int = 0,
    @SerialName("items") val items: List<ReferralItemDto> = emptyList(),
)

@Serializable
data class ReferralItemDto(
    @SerialName("rank") val rank: Int = 0,
    @SerialName("name") val name: String = "",
    @SerialName("username") val username: String = "",
    @SerialName("avatar_key") val avatarKey: String = "",
    @SerialName("status") val status: String = "",
    @SerialName("xp") val xp: Int = 0,
    @SerialName("total_xp") val totalXp: Int = 0,
    @SerialName("course_level") val courseLevel: String = "",
    @SerialName("completed_lessons") val completedLessons: Int = 0,
    @SerialName("is_paid") val isPaid: Boolean = false,
    @SerialName("challenge_ref") val challengeRef: String = "",
)

@Serializable
data class VoiceStatusResponse(
    @SerialName("limit_status") val limitStatus: ApiErrorBody? = null,
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("is_paid") val isPaid: Boolean = false,
    @SerialName("plan") val plan: String = "",
    @SerialName("remaining_voice_limit") val remainingVoiceLimit: Int = 0,
    @SerialName("level") val level: String = "hsk1",
    @SerialName("language") val language: String = "uz",
    @SerialName("completed_lessons") val completedLessons: Int = 0,
    @SerialName("live_available") val liveAvailable: Boolean = false,
    /**
     * When the daily free limit reopens, as a server instant. Null for a
     * subscriber (no limit) and whenever the server did not say.
     */
    @SerialName("reset_at") val resetAt: String? = null,
)

@Serializable
data class VoiceStartRequest(
    @SerialName("role") val role: String,
    @SerialName("level") val level: String,
    @SerialName("language") val language: String,
    @SerialName("voice") val voice: String = "female",
    @SerialName("mode") val mode: String? = null,
)

@Serializable
data class VoiceStartResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("session_id") val sessionId: String = "",
    @SerialName("mode") val mode: String = "turn",
    @SerialName("remaining_limit") val remainingLimit: Int = 0,
    @SerialName("character") val character: String = "",
    @SerialName("opening_message") val openingMessage: VoiceReplyDto =
        VoiceReplyDto(),
    @SerialName("scenario") val scenario: VoiceScenarioDto? = null,
    @SerialName("max_dialogs") val maxDialogs: Int = 0,
    /** The lesson this conversation is built on: the "what to say" material. */
    @SerialName("course_context") val courseContext: VoiceCourseContextDto =
        VoiceCourseContextDto(),
)

@Serializable
data class VoiceCourseContextDto(
    @SerialName("title") val title: String = "",
    @SerialName("words") val words: List<VoiceWordDto> = emptyList(),
    @SerialName("review_words") val reviewWords: List<VoiceWordDto> = emptyList(),
)

@Serializable
data class VoiceScenarioDto(
    @SerialName("id") val id: String = "",
    @SerialName("title") val title: String = "",
    @SerialName("goal") val goal: String = "",
)

@Serializable
data class VoiceWordDto(
    @SerialName("zh") val hanzi: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("meaning") val meaning: String = "",
)

@Serializable
data class VoiceSuggestionDto(
    @SerialName("zh") val hanzi: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("translation") val translation: String = "",
)

/**
 * One turn: spoken or typed, never both. The Mini App's call screen offers a
 * keyboard beside the microphone, and the server refuses a turn that carries
 * two answers.
 */
@Serializable
data class VoiceMessageRequest(
    @SerialName("session_id") val sessionId: String,
    @SerialName("audio_data_url") val audioDataUrl: String = "",
    @SerialName("text") val text: String = "",
)

@Serializable
data class VoiceMessageResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("transcription") val transcription: String = "",
    @SerialName("chinese_reply") val chineseReply: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("translation") val translation: String = "",
    @SerialName("correction") val correction: String? = null,
    @SerialName("remaining_limit") val remainingLimit: Int = 0,
    @SerialName("turn_count") val turnCount: Int = 0,
    @SerialName("max_dialogs") val maxDialogs: Int = 0,
    @SerialName("session_should_end") val sessionShouldEnd: Boolean = false,
    @SerialName("suggestions") val suggestions: List<VoiceSuggestionDto> = emptyList(),
)

/**
 * The adaptive drill contract, shared with the Mini App.
 *
 * The server names the characters that are due; everything the learner reads
 * is built on the device from its own dictionary, so switching language never
 * changes what is being asked.
 */
/**
 * May this drill open? The free allowance is the Mini App's own — the section
 * once, not once a day — and an ad reopens it without spending it.
 */
@Serializable
data class DrillGateRequest(
    @SerialName("feature") val feature: String,
    @SerialName("ref") val ref: String = "",
    @SerialName("access_ref") val accessRef: String = "",
)

@Serializable
data class DrillGateResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("allowed") val allowed: Boolean = false,
    @SerialName("is_paid") val isPaid: Boolean = false,
    @SerialName("reset_at") val resetAt: String? = null,
)

@Serializable
data class DrillWordsRequest(
    @SerialName("feature") val feature: String,
    @SerialName("limit") val limit: Int = 10,
)

@Serializable
data class DrillWordsResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("skill") val skill: String = "",
    @SerialName("day") val day: String = "",
    @SerialName("words") val words: List<DrillWordDto> = emptyList(),
)

@Serializable
data class DrillWordDto(
    @SerialName("zh") val hanzi: String = "",
    /** `review` for a word whose interval came due, `new` for a fresh one. */
    @SerialName("kind") val kind: String = "new",
    @SerialName("box") val box: Int = 0,
)

@Serializable
data class DrillReportRequest(
    @SerialName("feature") val feature: String,
    @SerialName("level") val level: String = "",
    @SerialName("language") val language: String = "",
    @SerialName("mistakes") val mistakes: List<DrillMistakeDto> = emptyList(),
    @SerialName("results") val results: List<DrillResultDto> = emptyList(),
)

@Serializable
data class DrillMistakeDto(
    @SerialName("hanzi") val hanzi: String,
    @SerialName("selected") val selected: String = "",
)

@Serializable
data class DrillResultDto(
    @SerialName("hanzi") val hanzi: String,
    @SerialName("correct") val correct: Boolean,
)

@Serializable
data class DrillReportResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("recorded") val recorded: Int = 0,
    @SerialName("scheduled") val scheduled: Int = 0,
)

@Serializable
data class VoicePronounceRequest(
    @SerialName("target") val target: String,
    @SerialName("target_pinyin") val targetPinyin: String = "",
    @SerialName("language") val language: String,
    @SerialName("level") val level: String,
    @SerialName("audio_data_url") val audioDataUrl: String,
)

@Serializable
data class VoicePronounceResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("score") val score: Int = 0,
    @SerialName("passed") val passed: Boolean = false,
    /** What the server actually heard, so a miss can be explained. */
    @SerialName("heard") val heard: String = "",
    @SerialName("message") val message: String = "",
    /**
     * Nothing recognisable was heard (silence, noise, a cut recording). Not a
     * verdict: the learner is asked to say it again and the server records
     * neither mastery nor a mistake.
     */
    @SerialName("unclear") val unclear: Boolean = false,
)

@Serializable
data class VoiceEndRequest(
    @SerialName("session_id") val sessionId: String,
)

@Serializable
data class VoiceEndResponse(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("duration_seconds") val durationSeconds: Int = 0,
    @SerialName("message_count") val messageCount: Int = 0,
    @SerialName("good_count") val goodCount: Int = 0,
    @SerialName("mistake_count") val mistakeCount: Int = 0,
    @SerialName("scenario") val scenario: VoiceScenarioDto? = null,
    @SerialName("transcript") val transcript: List<VoiceTranscriptDto> = emptyList(),
    @SerialName("reward") val reward: JsonObject? = null,
)

@Serializable
data class VoiceReplyDto(
    @SerialName("chinese_reply") val chineseReply: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("translation") val translation: String = "",
    @SerialName("correction") val correction: String? = null,
    /** Phrases the learner can answer with, written by the same AI turn. */
    @SerialName("suggestions") val suggestions: List<VoiceSuggestionDto> = emptyList(),
)

@Serializable
data class VoiceTranscriptDto(
    @SerialName("user") val user: String = "",
    @SerialName("assistant") val assistant: String = "",
    @SerialName("pinyin") val pinyin: String = "",
    @SerialName("translation") val translation: String = "",
    @SerialName("correction") val correction: String? = null,
    @SerialName("good") val good: Boolean = false,
)
