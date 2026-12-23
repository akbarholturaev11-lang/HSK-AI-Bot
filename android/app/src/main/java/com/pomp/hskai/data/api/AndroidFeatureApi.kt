package com.pomp.hskai.data.api

import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.Headers
import retrofit2.http.PATCH
import retrofit2.http.Path
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Query

interface AndroidFeatureApi {

    @POST("api/v3/android/bug-report")
    suspend fun sendBugReport(
        @Header("Authorization") authorization: String,
        @Body body: AndroidBugReportRequest,
    ): Response<AndroidBugReportResponse>

    @GET("api/v3/android/notifications")
    suspend fun notifications(
        @Header("Authorization") authorization: String,
        @Query("channel") channel: String,
    ): Response<AndroidInboxResponse>

    @Headers("X-HSK-Profile: compact")
    @GET("api/v3/android/profile")
    suspend fun profile(
        @Header("Authorization") authorization: String,
    ): Response<AndroidProfileResponse>

    @Headers("X-HSK-Profile: compact")
    @PATCH("api/v3/android/profile")
    suspend fun updateProfile(
        @Header("Authorization") authorization: String,
        @Body body: AndroidProfileUpdateRequest,
    ): Response<AndroidProfileResponse>

    @GET("api/v3/android/subscription/overview")
    suspend fun subscriptionOverview(
        @Header("Authorization") authorization: String,
    ): Response<AndroidSubscriptionOverviewResponse>

    @GET("api/v3/android/subscription/checkout/overview")
    suspend fun checkoutOverview(
        @Header("Authorization") authorization: String,
        @Query("origin") origin: String,
        @Query("provider_entry_id") providerEntryId: Int? = null,
    ): Response<SubscriptionCheckoutOverviewDto>

    @GET("api/v3/android/subscription/currency-preference")
    suspend fun subscriptionCurrencyPreference(
        @Header("Authorization") authorization: String,
    ): Response<AndroidSubscriptionCurrencyPreferenceResponse>

    @PUT("api/v3/android/subscription/currency-preference")
    suspend fun updateSubscriptionCurrencyPreference(
        @Header("Authorization") authorization: String,
        @Body body: AndroidSubscriptionCurrencyPreferenceRequest,
    ): Response<AndroidSubscriptionCurrencyPreferenceResponse>

    @POST("api/v3/android/subscription/checkout/discount-start")
    suspend fun checkoutDiscountStart(
        @Header("Authorization") authorization: String,
    ): Response<SubscriptionDiscountStartResponse>

    @POST("api/v3/android/subscription/checkout/event")
    suspend fun checkoutEvent(
        @Header("Authorization") authorization: String,
        @Body body: SubscriptionCheckoutEventRequest,
    ): Response<SubscriptionCheckoutEventResponse>

    @POST("api/v3/android/subscription/checkout/quote")
    suspend fun checkoutQuote(
        @Header("Authorization") authorization: String,
        @Body body: SubscriptionQuoteRequest,
    ): Response<SubscriptionQuoteResponse>

    @POST("api/v3/android/subscription/checkout/submit")
    suspend fun checkoutSubmit(
        @Header("Authorization") authorization: String,
        @Body body: SubscriptionSubmitRequest,
    ): Response<SubscriptionSubmitResponse>

    @GET("api/v3/android/subscription/payments/{payment_id}/status")
    suspend fun checkoutPaymentStatus(
        @Header("Authorization") authorization: String,
        @Path("payment_id") paymentId: Int,
    ): Response<PaymentDecisionStatusResponse>

    @GET("api/v3/android/trial/status")
    suspend fun trialStatus(
        @Header("Authorization") authorization: String,
    ): Response<AndroidTrialStatusResponse>

    /**
     * A trial is not a purchase, so the Play build may offer it too: the store
     * rule bars external payment, not a free trial.
     */
    @POST("api/v3/android/trial/start")
    suspend fun trialStart(
        @Header("Authorization") authorization: String,
        /** The Pro offer it started from; null leaves the header out. */
        @Header("X-HSK-Offer-Door") door: String? = null,
    ): Response<AndroidTrialStartResponse>

    @POST("api/v3/android/subscription/open")
    suspend fun subscriptionOpen(
        @Header("Authorization") authorization: String,
    ): Response<AndroidSubscriptionOpenResponse>

    @POST("api/v3/android/practice/start")
    suspend fun practiceStart(
        @Header("Authorization") authorization: String,
        @Body body: PracticeStartRequest,
    ): Response<PracticeStartResponse>

    @POST("api/v3/android/practice/complete")
    suspend fun practiceComplete(
        @Header("Authorization") authorization: String,
        @Body body: PracticeCompleteRequest,
    ): Response<PracticeCompleteResponse>

    @POST("api/v3/android/exams/start")
    suspend fun examStart(
        @Header("Authorization") authorization: String,
        @Body body: ExamStartRequest,
    ): Response<ExamStartResponse>

    @POST("api/v3/android/exams/complete")
    suspend fun examComplete(
        @Header("Authorization") authorization: String,
        @Body body: ExamCompleteRequest,
    ): Response<ExamCompleteResponse>

    @GET("api/v3/android/mistakes")
    suspend fun mistakes(
        @Header("Authorization") authorization: String,
        @Query("category") category: String? = null,
        @Query("limit") limit: Int = 30,
        @Query("offset") offset: Int = 0,
        @Query("view") view: String? = null,
    ): Response<MistakesOverviewResponse>

    @POST("api/v3/android/mistakes/review/start")
    suspend fun mistakeReviewStart(
        @Header("Authorization") authorization: String,
        @Body body: MistakeReviewStartRequest = MistakeReviewStartRequest(),
    ): Response<MistakeReviewStartResponse>

    @POST("api/v3/android/mistakes/review/answer")
    suspend fun mistakeReviewAnswer(
        @Header("Authorization") authorization: String,
        @Body body: MistakeReviewAnswerRequest,
    ): Response<MistakeReviewAnswerResponse>

    @POST("api/v3/android/mistakes/review/complete")
    suspend fun mistakeReviewComplete(
        @Header("Authorization") authorization: String,
        @Body body: MistakeReviewCompleteRequest,
    ): Response<MistakeReviewCompleteResponse>

    @GET("api/v3/android/rating/leaderboard")
    suspend fun rating(
        @Header("Authorization") authorization: String,
        @Query("tz") timezoneOffsetMinutes: Int,
    ): Response<RatingResponse>

    @GET("api/v3/android/referral/overview")
    suspend fun referral(
        @Header("Authorization") authorization: String,
        @Query("tz") timezoneOffsetMinutes: Int,
    ): Response<ReferralOverviewResponse>

    @GET("api/v3/android/voice/status")
    suspend fun voiceStatus(
        @Header("Authorization") authorization: String,
    ): Response<VoiceStatusResponse>

    @POST("api/v3/android/voice/session/start")
    suspend fun voiceStart(
        @Header("Authorization") authorization: String,
        @Body body: VoiceStartRequest,
    ): Response<VoiceStartResponse>

    @POST("api/v3/android/voice/message")
    suspend fun voiceMessage(
        @Header("Authorization") authorization: String,
        @Body body: VoiceMessageRequest,
    ): Response<VoiceMessageResponse>

    @POST("api/v3/android/friends/overview")
    suspend fun friendsOverview(
        @Header("Authorization") authorization: String,
        @Body body: FriendsOverviewRequest,
    ): Response<FriendsOverviewResponse>

    @POST("api/v3/android/friends/person")
    suspend fun friendByCode(
        @Header("Authorization") authorization: String,
        @Body body: FriendCodeRequest,
    ): Response<FriendPersonResponse>

    @POST("api/v3/android/friends/action")
    suspend fun friendAction(
        @Header("Authorization") authorization: String,
        @Body body: FriendActionRequest,
    ): Response<FriendPersonResponse>

    @POST("api/v3/android/friends/settings")
    suspend fun friendsSettings(
        @Header("Authorization") authorization: String,
        @Body body: FriendsSettingsRequest,
    ): Response<FriendsSettingsResponse>

    @GET("api/v3/android/challenges")
    suspend fun challenges(
        @Header("Authorization") authorization: String,
    ): Response<ChallengeListResponse>

    @POST("api/v3/android/challenges")
    suspend fun createChallenge(
        @Header("Authorization") authorization: String,
        @Body body: ChallengeCreateRequest,
    ): Response<ChallengeActionResponse>

    @POST("api/v3/android/challenges/{id}/respond")
    suspend fun respondToChallenge(
        @Header("Authorization") authorization: String,
        @Path("id") challengeId: Int,
        @Body body: ChallengeRespondRequest,
    ): Response<ChallengeActionResponse>

    @POST("api/v3/android/challenges/{id}/start")
    suspend fun startChallenge(
        @Header("Authorization") authorization: String,
        @Path("id") challengeId: Int,
    ): Response<ChallengeStartResponse>

    @POST("api/v3/android/challenges/{id}/submit")
    suspend fun submitChallenge(
        @Header("Authorization") authorization: String,
        @Path("id") challengeId: Int,
        @Body body: ChallengeSubmitRequest,
    ): Response<ChallengeActionResponse>

    @POST("api/v3/android/practice/gate")
    suspend fun drillGate(
        @Header("Authorization") authorization: String,
        @Body body: DrillGateRequest,
    ): Response<DrillGateResponse>

    @POST("api/v3/android/practice/words")
    suspend fun drillWords(
        @Header("Authorization") authorization: String,
        @Body body: DrillWordsRequest,
    ): Response<DrillWordsResponse>

    @POST("api/v3/android/practice/report")
    suspend fun drillReport(
        @Header("Authorization") authorization: String,
        @Body body: DrillReportRequest,
    ): Response<DrillReportResponse>

    @POST("api/v3/android/voice/pronounce")
    suspend fun voicePronounce(
        @Header("Authorization") authorization: String,
        @Body body: VoicePronounceRequest,
    ): Response<VoicePronounceResponse>

    @POST("api/v3/android/voice/session/end")
    suspend fun voiceEnd(
        @Header("Authorization") authorization: String,
        @Body body: VoiceEndRequest,
    ): Response<VoiceEndResponse>

    /**
     * The ads this distribution channel is allowed to show in one place.
     *
     * The server decides everything that matters here: which types the
     * channel may receive, whether the place is switched on, whether this
     * learner is in its audience, and whether the daily cap is already
     * spent. A 404 means "nothing to show", which is an ordinary answer.
     */
    @GET("api/v3/android/ad")
    suspend fun ads(
        @Header("Authorization") authorization: String,
        @Query("slot") slot: String,
        @Query("channel") channel: String,
    ): Response<AndroidAdListResponse>

    @POST("api/v3/android/ad/view")
    suspend fun adView(
        @Header("Authorization") authorization: String,
        @Body body: AndroidAdViewRequest,
    ): Response<AndroidAdViewResponse>

    /**
     * Puts one explanation block away.
     *
     * The key is all that is sent: the server builds the record, including
     * the day, because a block that comes back after a long absence has to
     * be closable again — and a client clock must not decide that.
     */
    @POST("api/v3/android/hints/dismiss")
    suspend fun dismissHint(
        @Header("Authorization") authorization: String,
        @Body body: AndroidHintDismissRequest,
    ): Response<AndroidHintDismissResponse>
}
