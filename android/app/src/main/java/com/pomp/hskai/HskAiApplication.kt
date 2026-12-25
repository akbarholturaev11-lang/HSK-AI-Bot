package com.pomp.hskai

import android.app.Application
import androidx.room.Room
import com.pomp.hskai.core.audio.AndroidLessonAudioPlayer
import com.pomp.hskai.core.audio.AndroidLiveVoiceAudioEngine
import com.pomp.hskai.core.audio.AndroidVoiceRecorder
import com.pomp.hskai.core.audio.DiskTtsCache
import com.pomp.hskai.core.audio.LessonAudioPlayer
import com.pomp.hskai.core.audio.LiveVoiceAudioEngine
import com.pomp.hskai.core.audio.TtsCache
import com.pomp.hskai.core.audio.VoiceRecorder
import com.pomp.hskai.core.auth.AuthRepository
import com.pomp.hskai.core.diagnostics.AndroidDiagnostics
import com.pomp.hskai.core.diagnostics.AndroidDiagnosticsApi
import com.pomp.hskai.core.network.ClientPlaceInterceptor
import com.pomp.hskai.core.network.OriginGuardInterceptor
import com.pomp.hskai.core.network.evictPooledConnectionsOnNetworkChange
import com.pomp.hskai.core.settings.AppSettings
import com.pomp.hskai.core.storage.SecureCredentialStore
import com.pomp.hskai.core.auth.CredentialManagerGoogleIdTokenProvider
import com.pomp.hskai.data.api.AndroidAuthApi
import com.pomp.hskai.data.api.AccountDeletionApi
import com.pomp.hskai.data.api.NativeOAuthApi
import com.pomp.hskai.data.api.AndroidCourseApi
import com.pomp.hskai.data.api.AndroidFeatureApi
import com.pomp.hskai.data.api.AndroidFoundationApi
import com.pomp.hskai.data.api.AndroidOnboardingApi
import com.pomp.hskai.data.api.AndroidGuestOnboardingApi
import com.pomp.hskai.feature.onboarding.GuestLiDraftStore
import com.pomp.hskai.data.api.AndroidStudyPreferencesApi
import com.pomp.hskai.data.api.AndroidStreakMonthApi
import com.pomp.hskai.data.api.AndroidYearReviewApi
import com.pomp.hskai.data.api.AndroidAdaptiveApi
import com.pomp.hskai.data.api.AndroidLearningLoopApi
import com.pomp.hskai.data.repository.AdaptiveLessonRepository
import com.pomp.hskai.data.repository.LearningLoopRepository
import com.pomp.hskai.data.repository.PrefsLoopObservationStore
import com.pomp.hskai.data.local.BundledDictionaryInsights
import com.pomp.hskai.data.local.BundledStrokes
import com.pomp.hskai.data.local.CdnWordAudio
import com.pomp.hskai.data.local.WordAudioSource
import com.pomp.hskai.data.local.HskAiDatabase
import com.pomp.hskai.data.repository.AssetBundledDictionarySource
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.data.repository.AccountDeletionRepository
import com.pomp.hskai.data.repository.DictionaryInsightsSource
import com.pomp.hskai.data.repository.DictionaryRepository
import com.pomp.hskai.data.repository.FeatureRepository
import com.pomp.hskai.data.repository.OnboardingRepository
import com.pomp.hskai.data.repository.StudyPreferencesRepository
import com.pomp.hskai.data.repository.StreakMonthRepository
import com.pomp.hskai.data.repository.YearReviewRepository
import java.io.File
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import com.pomp.hskai.widget.*
import com.pomp.hskai.core.notify.StudyReminderCoordinator
import com.pomp.hskai.core.notify.StudyReminderScheduler
import com.pomp.hskai.feature.update.UpdateWatch
import com.pomp.hskai.feature.voice.AndroidLiveVoiceGateway
import com.pomp.hskai.feature.voice.LiveVoiceGateway
import com.pomp.hskai.core.notify.StudyNotifications
import com.pomp.hskai.core.notify.AccountNoticeMonitor
import com.pomp.hskai.core.notify.PaymentDecisionMonitor
import com.pomp.hskai.data.api.AndroidPushApi
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

/**
 * Manual service locator.
 *
 * A DI framework would add a second annotation processor and a lot of build
 * surface for a single-module app; this stays explicit and easy to follow.
 */
class HskAiApplication : Application() {

    val applicationScope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    val widgetStore by lazy { WidgetStore(this) }
    val widgetCoordinator by lazy { WidgetCoordinator(this, retrofit.create(AndroidEventsApi::class.java)) }
    val paymentDecisionMonitor by lazy {
        PaymentDecisionMonitor(this, retrofit.create(AndroidPushApi::class.java))
    }
    val studyReminderCoordinator by lazy { StudyReminderCoordinator(this, retrofit.create(com.pomp.hskai.data.api.AndroidSmartReminderApi::class.java)) }
    internal val smartPreferenceBridge by lazy {
        val api = retrofit.create(com.pomp.hskai.data.api.AndroidSmartReminderApi::class.java)
        com.pomp.hskai.core.notify.SmartPreferenceBridge(widgetStore,
            authRepository::authenticatedSession, authRepository::withCurrentSession,
            authRepository::invalidateSessionIfCurrent,
            read = { com.pomp.hskai.core.network.apiCall { api.preferences(it) } },
            patch = { bearer, body -> com.pomp.hskai.core.network.apiCall { api.preferences(bearer, body) } },
            stopLocal = {
                StudyReminderScheduler.cancel(this@HskAiApplication)
                StudyNotifications.cancelReminder(this@HskAiApplication)
            }, queueSync = { WidgetScheduler.syncPreferences(this, it) })
    }

    suspend fun setStudyReminder(enabled: Boolean, expectedEpoch: String?): com.pomp.hskai.core.network.ApiResult<Unit> {
        val result = smartPreferenceBridge.setEnabled(enabled, expectedEpoch)
        if (widgetStore.read().epoch == expectedEpoch) {
            widgetCoordinator.render()
        }
        return result
    }
    val accountNoticeMonitor by lazy {
        AccountNoticeMonitor(this, retrofit.create(AndroidPushApi::class.java))
    }

    /** Unified error monitoring (D5): crash handler, exit reasons, owner-bound queue. */
    val diagnostics: AndroidDiagnostics by lazy {
        AndroidDiagnostics(
            context = this,
            api = { retrofit.create(AndroidDiagnosticsApi::class.java) },
            token = { authRepository.cachedDiagnosticToken() },
        )
    }

    override fun onCreate() {
        super.onCreate()
        // First, so a crash anywhere below is recorded.
        runCatching { diagnostics.start() }
        com.pomp.hskai.core.time.LearnerZone.start(this)
        // The API pool (shared by the assistant client) must not hand a request
        // a socket of the network the phone just left; see NetworkHandover.
        evictPooledConnectionsOnNetworkChange(this) {
            if (httpClientDelegate.isInitialized()) httpClient.connectionPool.evictAll()
        }
        paymentDecisionMonitor.initializeFirebase()
        // Home presence: leaving the app redraws the cards and lets the launcher
        // icon follow the day; nothing switches while an activity is started.
        com.pomp.hskai.widget.AppForeground.install(this) {
            applicationScope.launch { runCatching { widgetCoordinator.render() } }
        }
        applicationScope.launch {
            // Whether a newer build exists is asked here rather than from a
            // screen: the profile card only ever spoke to someone who opened
            // the profile. The Play build schedules nothing — Play updates
            // itself, and its flavour has an empty [UpdateWatch].
            UpdateWatch.schedule(this@HskAiApplication)
            if (widgetStore.read().linked) WidgetScheduler.schedule(this@HskAiApplication)
            widgetStore.read().let { if (it.linked && it.pendingStudyPreference != null)
                WidgetScheduler.syncPreferences(this@HskAiApplication, it.epoch) }
            // Migrate the old Telegram-coupled reminder: local reminders now default OFF.
            if (widgetStore.read().reminderEnabled) StudyReminderScheduler.schedule(this@HskAiApplication)
            else StudyReminderScheduler.cancel(this@HskAiApplication)
        }
    }

    private suspend fun clearWidgetSession() {
        paymentDecisionMonitor.clear()
        kotlinx.coroutines.withContext(Dispatchers.Main.immediate) { assistant.reset() }
        clearWidgetProjection()
    }

    private suspend fun clearWidgetProjection() {
        widgetStore.clear()
        StudyNotifications.cancelReminder(this)
        applicationScope.launch { widgetCoordinator.render() }
        WidgetScheduler.cancel(this)
        StudyReminderScheduler.cancel(this)
    }

    val json: Json by lazy {
        Json {
            ignoreUnknownKeys = true
            explicitNulls = false
        }
    }

    private val httpClientDelegate = lazy {
        OkHttpClient.Builder()
            .addInterceptor(OriginGuardInterceptor(BuildConfig.API_ORIGIN))
            .addInterceptor(ClientPlaceInterceptor(BuildConfig.DISTRIBUTION_CHANNEL))
            // The phone's own clock beside its own zone; the server compares the two (LearnerZone).
            .addInterceptor { chain ->
                chain.proceed(chain.request().newBuilder()
                    .header(com.pomp.hskai.core.time.LearnerZone.CLOCK_HEADER, System.currentTimeMillis().toString()).build())
            }
            .connectTimeout(CONNECT_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .readTimeout(READ_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .writeTimeout(READ_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .callTimeout(CALL_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .retryOnConnectionFailure(false)
            .followRedirects(false)
            .followSslRedirects(false)
            .build()
    }
    private val httpClient: OkHttpClient by httpClientDelegate

    /** Long-lived duplex calls need independent timeouts and no HTTP redirects. */
    private val liveVoiceHttpClient: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(0, TimeUnit.MILLISECONDS)
            .writeTimeout(15, TimeUnit.SECONDS)
            .pingInterval(20, TimeUnit.SECONDS)
            .retryOnConnectionFailure(false)
            .followRedirects(false)
            .followSslRedirects(false)
            .build()
    }

    /** Flavor-owned transports use the same allowlisted network stack. */
    fun <T> nativeApi(type: Class<T>): T = retrofit.create(type)

    private val retrofit: Retrofit by lazy {
        Retrofit.Builder()
            .baseUrl("${BuildConfig.API_ORIGIN}/")
            .client(httpClient)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
    }

    /**
     * The assistant carries a photo inside its request body, so its upload is
     * megabytes where every other call is kilobytes.
     *
     * On a phone's uplink those megabytes take longer than the 30s write
     * budget that suits a lesson fetch, and the failure surfaced as "no
     * connection" on a working connection. It gets its own timeouts rather
     * than making every screen in the app wait three minutes before giving
     * up. `newBuilder` shares the connection pool and dispatcher, so this is
     * one more set of timeouts, not one more HTTP stack.
     */
    private val assistantRetrofit: Retrofit by lazy {
        retrofit.newBuilder()
            .client(
                httpClient.newBuilder()
                    .writeTimeout(ASSISTANT_WRITE_TIMEOUT_SECONDS, TimeUnit.SECONDS)
                    .callTimeout(ASSISTANT_CALL_TIMEOUT_SECONDS, TimeUnit.SECONDS)
                    .build()
            )
            .build()
    }

    val credentialStore: SecureCredentialStore by lazy { SecureCredentialStore(this) }

    val appSettings: AppSettings by lazy { AppSettings(this) }

    val lessonAudioPlayer: LessonAudioPlayer by lazy { AndroidLessonAudioPlayer(this) }

    // Pronunciation MP3/WAV files are durable study content, not a disposable cache.
    // Existing MP3s from the previous cacheDir are migrated on first use.
    val ttsCache: TtsCache by lazy {
        DiskTtsCache(
            dir = File(filesDir, "mandarin_audio"),
            legacyDir = File(cacheDir, "tts"),
        )
    }

    val voiceRecorder: VoiceRecorder by lazy { AndroidVoiceRecorder(this) }

    val liveVoiceAudioEngine: LiveVoiceAudioEngine by lazy { AndroidLiveVoiceAudioEngine(this) }

    val liveVoiceGateway: LiveVoiceGateway by lazy {
        AndroidLiveVoiceGateway(
            client = liveVoiceHttpClient,
            accessToken = authRepository::accessToken,
            onSessionExpired = authRepository::invalidateSession,
        )
    }

    val authRepository: AuthRepository by lazy {
        AuthRepository(
            api = retrofit.create(AndroidAuthApi::class.java),
            store = credentialStore,
            appVersion = BuildConfig.VERSION_NAME,
            oauthApi = retrofit.create(NativeOAuthApi::class.java),
            // Optional compatibility API only; browser-based Google buttons
            // use server discovery independently of this compiled client ID.
            googleIdTokens = CredentialManagerGoogleIdTokenProvider(
                context = this,
                webClientId = BuildConfig.GOOGLE_WEB_CLIENT_ID,
            ),
            onSessionCleared = {
                appSettings.clearLessonResumePositions()
                appSettings.clearPaymentRegion()
                runCatching { diagnostics.clearOwner() }
                clearWidgetSession()
            },
            onSessionReplacing = {
                appSettings.clearLessonResumePositions()
                appSettings.clearPaymentRegion()
                runCatching { diagnostics.clearOwner(keepPreSignIn = true) }
                clearWidgetProjection()
            },
            onSessionLinked = { widgetStore.linked(newSession = true) },
            onDiagnosticSession = { token -> runCatching { diagnostics.bindToken(token) } },
            onAuthenticated = { deviceId ->
                paymentDecisionMonitor.bindDevice(deviceId)
                widgetStore.linked()
                WidgetScheduler.schedule(this)
                applicationScope.launch { paymentDecisionMonitor.syncRegistration() }
            },
        )
    }

    private val courseApi: AndroidCourseApi by lazy {
        retrofit.create(AndroidCourseApi::class.java)
    }

    private val foundationApi: AndroidFoundationApi by lazy {
        retrofit.create(AndroidFoundationApi::class.java)
    }

    private val onboardingApi: AndroidOnboardingApi by lazy {
        retrofit.create(AndroidOnboardingApi::class.java)
    }

    private val studyPreferencesApi: AndroidStudyPreferencesApi by lazy {
        retrofit.create(AndroidStudyPreferencesApi::class.java)
    }

    val yearReviewRepository: YearReviewRepository by lazy {
        YearReviewRepository(
            api = retrofit.create(AndroidYearReviewApi::class.java),
            accessToken = authRepository::accessToken,
            onSessionExpired = authRepository::invalidateSession,
        )
    }

    val streakMonthRepository: StreakMonthRepository by lazy {
        StreakMonthRepository(
            api = retrofit.create(AndroidStreakMonthApi::class.java),
            accessToken = authRepository::accessToken,
            onSessionExpired = authRepository::invalidateSession,
        )
    }

    private val database: HskAiDatabase by lazy {
        Room.databaseBuilder(this, HskAiDatabase::class.java, HskAiDatabase.NAME)
            .fallbackToDestructiveMigration(dropAllTables = true)
            .build()
    }

    val courseRepository: CourseRepository by lazy {
        CourseRepository(
            api = courseApi,
            accessToken = authRepository::accessToken,
            dao = database.courseMapDao(),
            lessonDao = database.lessonCacheDao(),
            json = json,
            foundationApi = foundationApi,
            onSessionExpired = authRepository::invalidateSession,
            ttsCache = ttsCache,
            bundledStrokes = bundledStrokes,
            cdnAudio = cdnWordAudio,
            // UIUX-008: an emoji the system font cannot draw would be a blank
            // or tofu card; that word is left out of the picture deck.
            pictureDrawable = { emoji -> android.graphics.Paint().hasGlyph(emoji) },
            phone = { com.pomp.hskai.core.time.PhoneLook.of(this) },
        )
    }

    /** In-lesson personal review (UIUX-007); quiet on every failure. */
    val adaptiveLessonRepository: AdaptiveLessonRepository by lazy {
        AdaptiveLessonRepository(
            api = retrofit.create(AndroidAdaptiveApi::class.java),
            accessToken = authRepository::accessToken,
        )
    }

    /** Learning Loop receipts and the Profile words block (3.4). */
    val learningLoopRepository: LearningLoopRepository by lazy {
        LearningLoopRepository(
            api = retrofit.create(AndroidLearningLoopApi::class.java),
            accessToken = authRepository::accessToken,
            observations = PrefsLoopObservationStore(
                getSharedPreferences(PrefsLoopObservationStore.PREFERENCES, MODE_PRIVATE),
            ),
        )
    }

    val accountDeletionRepository: AccountDeletionRepository by lazy {
        AccountDeletionRepository(
            api = retrofit.create(AccountDeletionApi::class.java),
            accessToken = authRepository::accessToken,
            onSessionExpired = authRepository::invalidateSession,
        )
    }

    val activityFeedbackRepository by lazy {
        com.pomp.hskai.feature.feedback.ActivityFeedbackRepository(
            nativeApi(com.pomp.hskai.feature.feedback.AndroidActivityFeedbackApi::class.java),
            authRepository::accessToken, authRepository::invalidateSession)
    }

    val onboardingRepository: OnboardingRepository by lazy {
        OnboardingRepository(
            api = onboardingApi,
            accessToken = authRepository::accessToken,
            onSessionExpired = authRepository::invalidateSession,
            previewApi = retrofit.create(AndroidGuestOnboardingApi::class.java),
        )
    }

    internal val guestLiDraftStore by lazy { GuestLiDraftStore(this) }

    val studyPreferencesRepository: StudyPreferencesRepository by lazy {
        StudyPreferencesRepository(
            api = studyPreferencesApi,
            accessToken = authRepository::accessToken,
            onSessionExpired = authRepository::invalidateSession,
            readLastSetupPromptAskedAtMillis = {
                appSettings.lastStudySetupAskedAtMillis.first()
            },
            writeLastSetupPromptAskedAtMillis = appSettings::setLastStudySetupAskedAtMillis,
        )
    }

    val dictionaryRepository: DictionaryRepository by lazy {
        DictionaryRepository(
            api = courseApi,
            accessToken = authRepository::accessToken,
            dao = database.dictionaryDao(),
            onSessionExpired = authRepository::invalidateSession,
            bundledSource = AssetBundledDictionarySource(this, json),
            clientVersionCode = BuildConfig.VERSION_CODE,
            readLastCheckedAtMillis = appSettings::dictionaryLastCheckedAtMillis,
            readLastCheckedClientVersion = appSettings::dictionaryLastCheckedClientVersion,
            writeLastChecked = appSettings::setDictionaryLastChecked,
        )
    }

    /**
     * The writing order that ships with the app. The word list has its own
     * source (`AssetBundledDictionarySource`); together they are what makes
     * the dictionary work with no connection.
     */
    private val bundledStrokes: BundledStrokes by lazy {
        BundledStrokes(context = this, json = json)
    }

    /** CDN downloads are public and must never carry API credentials or redirects. */
    private val cdnWordAudio: WordAudioSource by lazy {
        CdnWordAudio(
            baseOrigin = BuildConfig.AUDIO_CDN_ORIGIN,
            client = OkHttpClient.Builder()
                .connectTimeout(5, TimeUnit.SECONDS)
                .readTimeout(10, TimeUnit.SECONDS)
                .callTimeout(15, TimeUnit.SECONDS)
                .retryOnConnectionFailure(false)
                .followRedirects(false)
                .followSslRedirects(false)
                .build(),
        )
    }

    /** Examples and character breakdowns for the dictionary entry. */
    val dictionaryInsights: DictionaryInsightsSource by lazy {
        BundledDictionaryInsights(context = this, json = json)
    }

    val featureRepository: FeatureRepository by lazy {
        FeatureRepository(
            api = retrofit.create(AndroidFeatureApi::class.java),
            // Receipt upload also waits for the bot to deliver the photo to
            // an admin; the ordinary 60-second lesson budget is too short.
            checkoutReceiptApi = assistantRetrofit.create(AndroidFeatureApi::class.java),
            accessToken = authRepository::accessToken,
            onSessionExpired = authRepository::invalidateSession,
            appSettings = appSettings,
        )
    }

    val assistant by lazy {
        com.pomp.hskai.feature.assistant.AssistantController(
            this,
            com.pomp.hskai.feature.assistant.AssistantRepository(
                assistantRetrofit.create(com.pomp.hskai.feature.assistant.AssistantApi::class.java),
                authRepository::accessToken,
                authRepository::invalidateSession,
                json,
            ),
            json,
        )
    }

    suspend fun clearLocalData() {
        // Server moment keys (such as year:2026) are shared across learners.
        com.pomp.hskai.feature.moments.MomentLedger.clearSession()
        courseRepository.clearCache()
        appSettings.clearDictionaryHistory()
        appSettings.clearReadyPhraseFavorites()
        appSettings.clearAdsUnlockedAfterLimit()
        appSettings.clearPaymentRegion()
        appSettings.clearSubscriptionDisplayCurrency()
        // Dictionary rows are public release data, not account data. Keeping
        // them across logout preserves the version that the ETag stamp refers to
        // and avoids replacing a newer server copy with the bundled APK seed.
        voiceRecorder.cancel()
    }

    private companion object {
        const val CONNECT_TIMEOUT_SECONDS = 15L
        const val READ_TIMEOUT_SECONDS = 30L
        const val CALL_TIMEOUT_SECONDS = 60L

        // A photo upload on a slow uplink, not a slow server: the answer
        // itself is written in the background and collected by polling.
        const val ASSISTANT_WRITE_TIMEOUT_SECONDS = 120L
        const val ASSISTANT_CALL_TIMEOUT_SECONDS = 180L
    }
}
