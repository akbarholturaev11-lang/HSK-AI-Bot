package com.pomp.hskai.data.api

import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.Headers
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

interface AndroidCourseApi {

    /**
     * @param timezoneOffsetMinutes device offset, sent so the server can keep
     * streak day boundaries correct. UTC+0 is a real value and is always sent.
     */
    // Learning Loop (3.4): this client renders scenes, missions, their result
    // lines and the Profile words block; the server alone picks the arm.
    @Headers(LEARNING_LOOP_CAPABILITY_HEADER)
    @GET("api/v3/android/course/map")
    suspend fun courseMap(
        @Header("Authorization") authorization: String,
        @Query("tz") timezoneOffsetMinutes: Int,
    ): Response<CourseMapDto>

    @POST("api/v3/android/course/tracks/switch")
    suspend fun switchCourseTrack(
        @Header("Authorization") authorization: String,
        @Body body: CourseTrackSwitchRequest,
    ): Response<OkResponse>

    @POST("api/v3/android/course/hsk30/promo-shown")
    suspend fun markHsk30PromoShown(
        @Header("Authorization") authorization: String,
    ): Response<Hsk30PromoMarkResponse>

    // Clients with conditional N1 remediation advertise the capability.
    // Older APKs omit this header and receive only standard exit questions.
    @Headers("X-HSK-N1-Transfer: v1", LEARNING_LOOP_CAPABILITY_HEADER)
    @GET("api/v3/android/course/lesson/{lessonOrder}")
    suspend fun lesson(
        @Header("Authorization") authorization: String,
        @Path("lessonOrder") lessonOrder: Int,
        /** The ad view that opened a premium lesson; empty when it was open. */
        @Query("access_ref") accessRef: String = "",
    ): Response<CourseLessonResponse>

    /** Quiz material only; this request never starts or unlocks the lesson. */
    @GET("api/v3/android/course/skip-test/{lessonOrder}")
    suspend fun skipTestQuestions(
        @Header("Authorization") authorization: String,
        @Path("lessonOrder") lessonOrder: Int,
    ): Response<CourseSkipTestResponse>

    @GET("api/v3/android/stroke")
    suspend fun stroke(
        @Header("Authorization") authorization: String,
        @Query("char") char: String,
    ): Response<StrokeDataDto>

    @GET("api/v3/android/tts")
    suspend fun tts(
        @Header("Authorization") authorization: String,
        @Query("text") text: String,
        @Query("rate") rate: String = "-10%",
    ): Response<ResponseBody>

    @Headers(LEARNING_LOOP_CAPABILITY_HEADER)
    @POST("api/v3/android/course/complete")
    suspend fun complete(
        @Header("Authorization") authorization: String,
        @Body body: CourseCompleteRequest,
    ): Response<CourseCompleteResponse>

    @POST("api/v3/android/lesson/unlock")
    suspend fun unlockLesson(
        @Header("Authorization") authorization: String,
        @Body body: LessonUnlockRequest,
    ): Response<LessonUnlockResponse>

    @POST("api/v3/android/course/reward-chest/open")
    suspend fun openRewardChest(
        @Header("Authorization") authorization: String,
    ): Response<RewardChestOpenResponse>

    @POST("api/v3/android/quests/chest")
    suspend fun openQuestChest(
        @Header("Authorization") authorization: String,
        @Body body: QuestChestRequest,
    ): Response<QuestChestResponse>

    @POST("api/v3/android/quests/friend")
    suspend fun questFriend(
        @Header("Authorization") authorization: String,
        @Body body: QuestFriendRequest,
    ): Response<QuestFriendResponse>

    @GET("api/v3/android/dictionary")
    suspend fun dictionary(
        @Header("Authorization") authorization: String,
        @Header("If-None-Match") ifNoneMatch: String? = null,
    ): Response<DictionaryResponse>

    @POST("api/v3/android/preferences/language")
    suspend fun setLanguage(
        @Header("Authorization") authorization: String,
        @Body body: LanguageRequest,
    ): Response<OkResponse>

    @POST("api/v3/android/preferences/notifications")
    suspend fun setNotifications(
        @Header("Authorization") authorization: String,
        @Body body: NotificationsRequest,
    ): Response<OkResponse>
}
