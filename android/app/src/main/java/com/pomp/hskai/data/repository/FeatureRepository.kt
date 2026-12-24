package com.pomp.hskai.data.repository

import com.pomp.hskai.BuildConfig
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.diagnostics.DiagTag
import com.pomp.hskai.core.diagnostics.DiagTags
import com.pomp.hskai.core.network.apiCall
import com.pomp.hskai.core.settings.AppSettings
import com.pomp.hskai.data.api.AndroidAdListResponse
import com.pomp.hskai.data.api.AndroidTrialStartResponse
import com.pomp.hskai.data.api.AndroidTrialStatusResponse
import com.pomp.hskai.data.api.AndroidAdViewRequest
import com.pomp.hskai.data.api.AndroidAdViewResponse
import com.pomp.hskai.data.api.AndroidInboxResponse
import com.pomp.hskai.data.api.AndroidFeatureApi
import com.pomp.hskai.data.api.PaymentDecisionStatusResponse
import com.pomp.hskai.data.api.AndroidHintDismissRequest
import com.pomp.hskai.data.api.AndroidHintDismissResponse
import com.pomp.hskai.data.api.AndroidBugReportRequest
import com.pomp.hskai.data.api.AndroidBugReportResponse
import com.pomp.hskai.data.api.AndroidProfileResponse
import com.pomp.hskai.data.api.AndroidProfileUpdateRequest
import com.pomp.hskai.data.api.AndroidSubscriptionCurrencyPreferenceRequest
import com.pomp.hskai.data.api.AndroidSubscriptionCurrencyPreferenceResponse
import com.pomp.hskai.data.api.AndroidSubscriptionOpenResponse
import com.pomp.hskai.data.api.AndroidSubscriptionOverviewResponse
import com.pomp.hskai.data.api.SubscriptionCheckoutOverviewDto
import com.pomp.hskai.data.api.SubscriptionCheckoutEventRequest
import com.pomp.hskai.data.api.SubscriptionCheckoutEventResponse
import com.pomp.hskai.data.api.SubscriptionDiscountStartResponse
import com.pomp.hskai.data.api.SubscriptionQuoteRequest
import com.pomp.hskai.data.api.SubscriptionQuoteResponse
import com.pomp.hskai.data.api.SubscriptionSubmitRequest
import com.pomp.hskai.data.api.SubscriptionSubmitResponse
import com.pomp.hskai.data.api.ExamAnswerDto
import com.pomp.hskai.data.api.ExamCompleteRequest
import com.pomp.hskai.data.api.ExamCompleteResponse
import com.pomp.hskai.data.api.ExamStartRequest
import com.pomp.hskai.data.api.ExamStartResponse
import com.pomp.hskai.data.api.FriendActionRequest
import com.pomp.hskai.data.api.FriendCodeRequest
import com.pomp.hskai.data.api.FriendPersonResponse
import com.pomp.hskai.data.api.FriendsOverviewRequest
import com.pomp.hskai.data.api.FriendsOverviewResponse
import com.pomp.hskai.data.api.FriendsSettingsRequest
import com.pomp.hskai.data.api.FriendsSettingsResponse
import com.pomp.hskai.data.api.MistakeReviewAnswerRequest
import com.pomp.hskai.data.api.MistakeReviewAnswerResponse
import com.pomp.hskai.data.api.MistakeReviewCompleteAnswerDto
import com.pomp.hskai.data.api.MistakeReviewCompleteRequest
import com.pomp.hskai.data.api.MistakeReviewCompleteResponse
import com.pomp.hskai.data.api.MistakeReviewStartRequest
import com.pomp.hskai.data.api.MistakeReviewStartResponse
import com.pomp.hskai.data.api.MistakesOverviewResponse
import com.pomp.hskai.data.api.PracticeAnswerDto
import com.pomp.hskai.data.api.PracticeCompleteRequest
import com.pomp.hskai.data.api.PracticeCompleteResponse
import com.pomp.hskai.data.api.PracticeStartRequest
import com.pomp.hskai.data.api.PracticeStartResponse
import com.pomp.hskai.data.api.RatingResponse
import com.pomp.hskai.data.api.ReferralOverviewResponse
import com.pomp.hskai.data.api.VoiceEndRequest
import com.pomp.hskai.data.api.VoiceEndResponse
import com.pomp.hskai.data.api.VoiceMessageRequest
import com.pomp.hskai.data.api.VoiceMessageResponse
import com.pomp.hskai.data.api.ChallengeActionResponse
import com.pomp.hskai.data.api.ChallengeAnswerDto
import com.pomp.hskai.data.api.ChallengeCreateRequest
import com.pomp.hskai.data.api.ChallengeListResponse
import com.pomp.hskai.data.api.ChallengeRespondRequest
import com.pomp.hskai.data.api.ChallengeStartResponse
import com.pomp.hskai.data.api.ChallengeSubmitRequest
import com.pomp.hskai.data.api.DrillGateRequest
import com.pomp.hskai.data.api.DrillGateResponse
import com.pomp.hskai.data.api.DrillMistakeDto
import com.pomp.hskai.data.api.DrillReportRequest
import com.pomp.hskai.data.api.DrillReportResponse
import com.pomp.hskai.data.api.DrillResultDto
import com.pomp.hskai.data.api.DrillWordsRequest
import com.pomp.hskai.data.api.DrillWordsResponse
import com.pomp.hskai.data.api.VoicePronounceRequest
import com.pomp.hskai.data.api.VoicePronounceResponse
import com.pomp.hskai.data.api.VoiceStartRequest
import com.pomp.hskai.data.api.VoiceStartResponse
import com.pomp.hskai.data.api.VoiceStatusResponse
import java.util.TimeZone

/**
 * Mistake-review exercises this build can draw (`MistakesReviewRun`): every
 * option question, plus sentence building from tiles. The server only issues
 * these; an older build sends none and receives option questions only.
 */
internal val MISTAKE_REVIEW_FORMATS = listOf(
    "meaning_choice",
    "hanzi_choice",
    "hanzi_from_pinyin",
    "pinyin_choice",
    "listening_choice",
    "listening_pinyin",
    "sentence_listening",
    "sentence_meaning",
    "gap_fill",
    "dialog_choice",
    "correct_choice",
    "sentence_builder",
    "listen_builder",
)

class FeatureRepository(
    private val api: AndroidFeatureApi,
    private val accessToken: suspend () -> ApiResult<String>,
    private val checkoutReceiptApi: AndroidFeatureApi = api,
    private val onSessionExpired: suspend () -> Unit = {},
    private val timezoneOffsetMinutes: () -> Int = {
        TimeZone.getDefault().getOffset(System.currentTimeMillis()) / 60_000
    },
    private val appSettings: AppSettings? = null,
) {

    suspend fun sendBugReport(description: String, screenshotDataUrl: String, screen: String): ApiResult<AndroidBugReportResponse> =
        authorized {
            checkoutReceiptApi.sendBugReport(
                it,
                AndroidBugReportRequest(
                    description = description,
                    screenshotDataUrl = screenshotDataUrl,
                    appVersion = BuildConfig.VERSION_NAME,
                    screen = screen,
                ),
            )
        }

    suspend fun profile(): ApiResult<AndroidProfileResponse> = authorized {
        api.profile(it)
    }

    suspend fun updateProfile(displayName: String, avatarKey: String): ApiResult<AndroidProfileResponse> =
        authorized {
            api.updateProfile(
                it,
                AndroidProfileUpdateRequest(
                    displayName = displayName,
                    avatarKey = avatarKey,
                ),
            )
        }

    suspend fun subscriptionOverview(): ApiResult<AndroidSubscriptionOverviewResponse> =
        authorized(DiagTags.SUBSCRIPTION) { api.subscriptionOverview(it) }

    suspend fun checkoutOverview(origin: String, providerEntryId: Int? = null): ApiResult<SubscriptionCheckoutOverviewDto> {
        val result = authorized(DiagTags.PAYMENT) { api.checkoutOverview(it, origin, providerEntryId) }
        if (result is ApiResult.Success) {
            appSettings?.setSubscriptionDisplayCurrency(result.value.preferredCurrency)
        }
        return result
    }

    suspend fun subscriptionCurrencyPreference(): ApiResult<AndroidSubscriptionCurrencyPreferenceResponse> {
        val result = authorized { api.subscriptionCurrencyPreference(it) }
        if (result is ApiResult.Success) {
            appSettings?.setSubscriptionDisplayCurrency(result.value.currency)
        }
        return result
    }

    suspend fun updateSubscriptionCurrencyPreference(
        currency: String,
    ): ApiResult<AndroidSubscriptionCurrencyPreferenceResponse> {
        val result = authorized {
            api.updateSubscriptionCurrencyPreference(
                it,
                AndroidSubscriptionCurrencyPreferenceRequest(currency),
            )
        }
        if (result is ApiResult.Success) {
            appSettings?.setSubscriptionDisplayCurrency(result.value.currency)
        }
        return result
    }

    suspend fun checkoutDiscountStart(): ApiResult<SubscriptionDiscountStartResponse> =
        authorized { api.checkoutDiscountStart(it) }

    suspend fun checkoutEvent(request: SubscriptionCheckoutEventRequest): ApiResult<SubscriptionCheckoutEventResponse> =
        authorized { api.checkoutEvent(it, request) }

    suspend fun checkoutQuote(request: SubscriptionQuoteRequest): ApiResult<SubscriptionQuoteResponse> =
        authorized(DiagTags.PAYMENT) { api.checkoutQuote(it, request) }

    suspend fun checkoutSubmit(request: SubscriptionSubmitRequest): ApiResult<SubscriptionSubmitResponse> =
        authorized(DiagTags.PAYMENT) { checkoutReceiptApi.checkoutSubmit(it, request) }

    suspend fun checkoutPaymentStatus(paymentId: Int): ApiResult<PaymentDecisionStatusResponse> =
        authorized(DiagTags.PAYMENT) { api.checkoutPaymentStatus(it, paymentId) }

    /**
     * Legacy handoff used by older clients. The APK now uses checkout* above;
     * the Play flavor has no manual payment screen.
     */
    suspend fun subscriptionOpen(): ApiResult<AndroidSubscriptionOpenResponse> =
        authorized(DiagTags.HANDOFF) { api.subscriptionOpen(it) }

    suspend fun trialStatus(): ApiResult<AndroidTrialStatusResponse> =
        authorized { api.trialStatus(it) }

    suspend fun trialStart(door: String? = null): ApiResult<AndroidTrialStartResponse> {
        val result = authorized { api.trialStart(it, door) }
        if (result is ApiResult.Failure && (result.error is com.pomp.hskai.core.network.ApiError.Timeout ||
                result.error is com.pomp.hskai.core.network.ApiError.Offline ||
                result.error is com.pomp.hskai.core.network.ApiError.Unknown)) {
            val status = trialStatus()
            if (status is ApiResult.Success && status.value.ok && status.value.trial.active &&
                !status.value.trial.endsAt.isNullOrBlank()) {
                return ApiResult.Success(AndroidTrialStartResponse(ok = true,
                    endsAt = status.value.trial.endsAt, days = status.value.trial.days))
            }
        }
        return result
    }

    suspend fun notifications(): ApiResult<AndroidInboxResponse> = authorized(DiagTags.NOTIFICATIONS) {
        api.notifications(it, BuildConfig.FLAVOR)
    }

    suspend fun rating(): ApiResult<RatingResponse> = authorized {
        api.rating(it, timezoneOffsetMinutes())
    }

    suspend fun referral(): ApiResult<ReferralOverviewResponse> = authorized {
        api.referral(it, timezoneOffsetMinutes())
    }

    suspend fun friends(): ApiResult<FriendsOverviewResponse> = authorized(DiagTags.FRIENDS) {
        api.friendsOverview(it, FriendsOverviewRequest())
    }

    suspend fun friendByCode(code: String): ApiResult<FriendPersonResponse> = authorized(DiagTags.FRIENDS) {
        api.friendByCode(it, FriendCodeRequest(code))
    }

    suspend fun friendAction(request: FriendActionRequest): ApiResult<FriendPersonResponse> =
        authorized(DiagTags.FRIENDS) { api.friendAction(it, request) }

    suspend fun tellBirthYear(year: Int): ApiResult<FriendsSettingsResponse> = authorized(DiagTags.FRIENDS) {
        api.friendsSettings(it, FriendsSettingsRequest(birthYear = year))
    }

    suspend fun setFriendsOn(on: Boolean): ApiResult<FriendsSettingsResponse> = authorized(DiagTags.FRIENDS) {
        api.friendsSettings(it, FriendsSettingsRequest(friendsOn = on))
    }

    /** Friend quests, or the reminders friends send; exactly one is given. */
    suspend fun setQuestSwitch(questsOn: Boolean? = null, remindersOn: Boolean? = null): ApiResult<FriendsSettingsResponse> =
        authorized(DiagTags.FRIENDS) { api.friendsSettings(it, FriendsSettingsRequest(questsOn = questsOn, remindersOn = remindersOn)) }

    /** One row per word/sentence the learner got wrong (`view=targets`). */
    suspend fun mistakes(
        category: String? = null,
        limit: Int = 30,
        offset: Int = 0,
    ): ApiResult<MistakesOverviewResponse> = authorized {
        api.mistakes(it, category = category, limit = limit, offset = offset, view = "targets")
    }

    suspend fun startMistakeReview(
        accessRef: String = "",
        category: String? = null,
    ): ApiResult<MistakeReviewStartResponse> =
        authorized {
            api.mistakeReviewStart(
                it,
                MistakeReviewStartRequest(
                    accessRef = accessRef,
                    category = category?.takeIf { value -> value != "all" },
                    formats = MISTAKE_REVIEW_FORMATS,
                    // NXT-001 3.7: each question carries its key; the phone grades at once.
                    localGrading = true,
                ),
            )
        }

    suspend fun answerMistakeReview(
        sessionId: String,
        questionId: String,
        selectedIndex: Int? = null,
        selectedTokens: List<String>? = null,
        localCorrect: Boolean? = null,
    ): ApiResult<MistakeReviewAnswerResponse> = authorized {
        api.mistakeReviewAnswer(
            it,
            MistakeReviewAnswerRequest(
                sessionId = sessionId,
                questionId = questionId,
                selectedIndex = selectedIndex,
                selectedTokens = selectedTokens,
                localCorrect = localCorrect,
            ),
        )
    }

    suspend fun completeMistakeReview(
        sessionId: String,
        answers: Map<String, Int>,
    ): ApiResult<MistakeReviewCompleteResponse> = authorized {
        api.mistakeReviewComplete(
            it,
            MistakeReviewCompleteRequest(
                sessionId = sessionId,
                answers = answers.map { (questionId, selectedIndex) ->
                    MistakeReviewCompleteAnswerDto(questionId, selectedIndex)
                },
            ),
        )
    }

    suspend fun examStart(
        level: String,
        language: String,
        accessRef: String = "",
        adSupported: Boolean = false,
    ): ApiResult<ExamStartResponse> = authorized {
        api.examStart(
            it,
            ExamStartRequest(
                level = level,
                language = language,
                accessRef = accessRef,
                adSupported = adSupported,
            ),
        )
    }

    suspend fun examComplete(
        sessionId: String,
        level: String,
        language: String,
        answers: Map<String, Int>,
    ): ApiResult<ExamCompleteResponse> = authorized {
        api.examComplete(
            it,
            ExamCompleteRequest(
                sessionId = sessionId,
                level = level,
                language = language,
                answers = answers.map { (questionId, selectedIndex) ->
                    ExamAnswerDto(questionId, selectedIndex)
                },
            ),
        )
    }

    suspend fun practiceStart(
        mode: String,
        level: String,
        language: String,
        skill: String,
        accessRef: String = "",
        adSupported: Boolean = false,
    ): ApiResult<PracticeStartResponse> = authorized(DiagTags.PRACTICE) {
        api.practiceStart(
            it,
            PracticeStartRequest(
                mode = mode,
                level = level,
                language = language,
                skill = skill,
                accessRef = accessRef,
                adSupported = adSupported,
            ),
        )
    }

    suspend fun practiceComplete(
        sessionId: String,
        mode: String,
        level: String,
        language: String,
        skill: String,
        answers: Map<String, Int>,
        accessRef: String = "",
        adSupported: Boolean = false,
    ): ApiResult<PracticeCompleteResponse> = authorized(DiagTags.PRACTICE) {
        api.practiceComplete(
            it,
            PracticeCompleteRequest(
                sessionId = sessionId,
                mode = mode,
                level = level,
                language = language,
                skill = skill,
                answers = answers.map { (questionId, selected) ->
                    PracticeAnswerDto(questionId, selected)
                },
                accessRef = accessRef,
                adSupported = adSupported,
            ),
        )
    }

    suspend fun voiceStatus(): ApiResult<VoiceStatusResponse> = authorized {
        api.voiceStatus(it)
    }

    suspend fun voiceStart(
        role: String,
        level: String,
        language: String,
        voice: String = "female",
        mode: String = "turn",
    ): ApiResult<VoiceStartResponse> = authorized {
        api.voiceStart(
            it,
            VoiceStartRequest(
                role = role,
                level = level.toVoiceLevel(),
                language = language,
                voice = voice,
                mode = mode.takeIf { it == "live" },
            ),
        )
    }

    suspend fun voiceMessage(
        sessionId: String,
        audioDataUrl: String,
    ): ApiResult<VoiceMessageResponse> = authorized {
        api.voiceMessage(
            it,
            VoiceMessageRequest(
                sessionId = sessionId,
                audioDataUrl = audioDataUrl,
            ),
        )
    }

    /** A typed turn. The server refuses one that also carries audio. */
    suspend fun voiceTypedMessage(
        sessionId: String,
        text: String,
    ): ApiResult<VoiceMessageResponse> = authorized {
        api.voiceMessage(
            it,
            VoiceMessageRequest(
                sessionId = sessionId,
                text = text,
            ),
        )
    }

    // ------------------------------------------------------------ duels

    suspend fun challenges(): ApiResult<ChallengeListResponse> =
        authorized { api.challenges(it) }

    suspend fun createChallenge(
        opponentRef: String,
        level: String,
        language: String,
    ): ApiResult<ChallengeActionResponse> = authorized {
        api.createChallenge(
            it,
            ChallengeCreateRequest(
                opponentRef = opponentRef,
                level = level,
                language = language,
            ),
        )
    }

    suspend fun respondToChallenge(
        challengeId: Int,
        accept: Boolean,
    ): ApiResult<ChallengeActionResponse> = authorized {
        api.respondToChallenge(
            it,
            challengeId,
            ChallengeRespondRequest(action = if (accept) "accept" else "decline"),
        )
    }

    suspend fun startChallenge(challengeId: Int): ApiResult<ChallengeStartResponse> =
        authorized { api.startChallenge(it, challengeId) }

    suspend fun submitChallenge(
        challengeId: Int,
        answers: List<ChallengeAnswerDto>,
        durationSeconds: Int,
    ): ApiResult<ChallengeActionResponse> = authorized {
        api.submitChallenge(
            it,
            challengeId,
            ChallengeSubmitRequest(answers = answers, durationSeconds = durationSeconds),
        )
    }

    /**
     * Asks whether the drill may open. A refusal is an ordinary answer, not a
     * failure: it carries what would reopen the section.
     */
    suspend fun drillGate(
        feature: String,
        ref: String,
        accessRef: String = "",
    ): ApiResult<DrillGateResponse> = authorized(DiagTags.PRACTICE) {
        api.drillGate(
            it,
            DrillGateRequest(feature = feature, ref = ref, accessRef = accessRef),
        )
    }

    /** The characters the server says are due for this drill. */
    suspend fun drillWords(feature: String, limit: Int = 10): ApiResult<DrillWordsResponse> =
        authorized(DiagTags.PRACTICE) { api.drillWords(it, DrillWordsRequest(feature = feature, limit = limit)) }

    /** Reports a client-built drill: what was missed and what was answered. */
    suspend fun reportDrill(
        feature: String,
        level: String,
        language: String,
        mistakes: List<DrillMistakeDto>,
        results: List<DrillResultDto>,
    ): ApiResult<DrillReportResponse> = authorized(DiagTags.PRACTICE) {
        api.drillReport(
            it,
            DrillReportRequest(
                feature = feature,
                level = level,
                language = language,
                mistakes = mistakes,
                results = results,
            ),
        )
    }

    /**
     * Scores one spoken phrase against a target.
     *
     * Starter 0's speaking step uses it: the bonus is awarded on what the
     * learner said, not on having pressed a button.
     */
    suspend fun scorePronunciation(
        target: String,
        targetPinyin: String,
        language: String,
        level: String,
        audioDataUrl: String,
    ): ApiResult<VoicePronounceResponse> = authorized {
        api.voicePronounce(
            it,
            VoicePronounceRequest(
                target = target,
                targetPinyin = targetPinyin,
                language = language,
                level = level,
                audioDataUrl = audioDataUrl,
            ),
        )
    }

    suspend fun voiceEnd(sessionId: String): ApiResult<VoiceEndResponse> =
        authorized { api.voiceEnd(it, VoiceEndRequest(sessionId)) }

    /**
     * The ads this build's channel is allowed to show.
     *
     * The channel is compiled in, and the server — not the client — decides
     * what each channel may receive. A 404 here means "no ad to show", which
     * is an ordinary outcome, not a failure of the screen.
     */
    /** The ads available in one place, or a failure meaning "none". */
    suspend fun ads(placement: String): ApiResult<AndroidAdListResponse> = authorized {
        api.ads(it, slot = placement, channel = BuildConfig.DISTRIBUTION_CHANNEL)
    }

    /**
     * Reports that an ad was shown, and for how long.
     *
     * Nothing is unlocked by this. It feeds the daily cap, which the server
     * keeps per Telegram account rather than per device — so two ads seen on
     * a phone are two ads gone on the desktop as well.
     */
    suspend fun recordAdView(
        adId: Int,
        watchedSeconds: Int,
        placement: String,
        lessonOrder: Int = 0,
    ): ApiResult<AndroidAdViewResponse> = authorized {
        api.adView(
            it,
            AndroidAdViewRequest(
                adId = adId,
                watchedSeconds = watchedSeconds,
                placement = placement,
                lessonOrder = lessonOrder,
            ),
        )
    }

    /** Puts one explanation block away for good. */
    suspend fun dismissHint(key: String): ApiResult<AndroidHintDismissResponse> =
        authorized { api.dismissHint(it, AndroidHintDismissRequest(hint = key)) }

    private suspend fun <T : Any> authorized(
        diag: DiagTag? = null,
        call: suspend (authorization: String) -> retrofit2.Response<T>,
    ): ApiResult<T> {
        val token = when (val result = accessToken()) {
            is ApiResult.Failure -> return result
            is ApiResult.Success -> result.value
        }
        val result = apiCall(diag, token) { call("Bearer $token") }
        if (result is ApiResult.Failure && result.error is ApiError.SessionExpired) {
            onSessionExpired()
        }
        return result
    }

    private fun String.toVoiceLevel(): String {
        val normalized = trim().lowercase()
        return if (normalized.startsWith("hsk4")) "hsk4" else normalized.ifBlank { "hsk1" }
    }
}
