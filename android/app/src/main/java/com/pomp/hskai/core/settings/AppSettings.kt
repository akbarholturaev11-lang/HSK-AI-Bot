package com.pomp.hskai.core.settings

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.core.stringSetPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import java.util.concurrent.atomic.AtomicLong

private val Context.settingsDataStore: DataStore<Preferences> by preferencesDataStore(
    name = "pomp_settings",
)

private val subscriptionDisplayCurrencies = setOf("TJS", "UZS", "RUB", "CNY", "USD")

/** Default ON for installs that never changed the setting; explicit OFF is persistent. */
internal const val DEFAULT_SHAKE_TO_REPORT = true

internal fun resolveShakeToReportPreference(saved: Boolean?): Boolean =
    saved ?: DEFAULT_SHAKE_TO_REPORT

private fun normalizeSubscriptionDisplayCurrency(value: String?): String? =
    value?.trim()?.uppercase()?.takeIf { it in subscriptionDisplayCurrencies }

/**
 * How much pinyin the learner wants to see, mirroring the Course v3 setting
 * stored as `hsk_v3_pinyin` in the Mini App.
 *
 * The wire values are kept identical so the preference means the same thing on
 * every client.
 */
enum class PinyinVisibility(val wireValue: String) {
    /** Everywhere. */
    ALL("all"),

    /** Only on new-word cards; hidden in questions, grammar and dialogue. */
    NEW_WORDS_ONLY("new"),

    /** Nowhere. */
    OFF("off"),
    ;

    companion object {
        val DEFAULT = ALL

        fun fromWireValue(value: String?): PinyinVisibility =
            entries.firstOrNull { it.wireValue == value?.trim()?.lowercase() } ?: DEFAULT
    }
}

/** Android-only appearance preference: the current white theme, Cosmos Blue dark, or system. */
enum class AppThemeMode(val wireValue: String) {
    LIGHT("light"),
    DARK("dark"),
    SYSTEM("system"),
    ;

    companion object {
        val DEFAULT = LIGHT

        fun fromWireValue(value: String?): AppThemeMode =
            entries.firstOrNull { it.wireValue == value?.trim()?.lowercase() } ?: DEFAULT
    }
}

/**
 * The learner's daily XP target, mirroring the Mini App's `dailyGoal`.
 *
 * It is a personal display preference, not an entitlement: the server neither
 * stores nor enforces it, exactly as in the Mini App, so it lives on the
 * device and is clamped to the same four choices the Mini App offers.
 */
object DailyGoal {
    const val DEFAULT = 50

    /**
     * What the picker offers, copied from the Mini App's own list
     * (`course-v3.html`: `opts=[20,30,40,50,80]`). They have to match: a goal
     * chosen in one product must be selectable in the other, and 40 used not
     * to be offered here at all.
     */
    val CHOICES = listOf(20, 30, 40, 50, 80)

    /** The server's bounds (`miniapp_preferences.py`: ge=10, le=500). */
    private val RANGE = 10..500

    /**
     * Accepts anything the server would, not only what the picker offers.
     *
     * This used to be an allowlist, which silently rewrote a stored goal the
     * list did not contain — a learner who chose 40 in the Mini App had it
     * turned into 50 on the way in, which is precisely how one account showed
     * two different goals.
     */
    fun sanitize(value: Int?): Int = value?.takeIf { it in RANGE } ?: DEFAULT
}

class AppSettings(context: Context) : LessonResumeStore {
    private val lessonResumeGeneration = AtomicLong()

    /** A lesson opened by an old login cannot read, write or clear the next login's position. */
    fun sessionLessonResumeStore(): LessonResumeStore {
        val generation = lessonResumeGeneration.get()
        return object : LessonResumeStore {
            override suspend fun lessonResumeIndex(level: String, order: Int) = lessonResumePoint(level, order).index
            override suspend fun lessonResumePoint(level: String, order: Int): LessonResumePoint =
                this@AppSettings.lessonResumePoint(level, order)
                    .takeIf { generation == lessonResumeGeneration.get() } ?: LessonResumePoint(0)
            override suspend fun setLessonResumeIndex(level: String, order: Int, index: Int) =
                setLessonResumePoint(level, order, LessonResumePoint(index))
            override suspend fun setLessonResumePoint(level: String, order: Int, point: LessonResumePoint) =
                writeLessonResumePoint(level, order, point, generation)
            override suspend fun clearLessonResume(level: String, order: Int) =
                clearLessonResumePoint(level, order, generation)
        }
    }

    suspend fun clearLessonResumePositions() {
        lessonResumeGeneration.incrementAndGet()
        appContext.settingsDataStore.edit { prefs ->
            prefs.asMap().keys.filter { it.name.startsWith("lesson_resume_") }.forEach { prefs.remove(it) }
        }
    }

    private val appContext = context.applicationContext

    val pinyinVisibility: Flow<PinyinVisibility> = appContext.settingsDataStore.data
        .map { PinyinVisibility.fromWireValue(it[PINYIN_KEY]) }

    /** Enabled by default, but only listens in the foreground and honors saved OFF. */
    val shakeToReport: Flow<Boolean> = appContext.settingsDataStore.data
        .map { resolveShakeToReportPreference(it[SHAKE_TO_REPORT_KEY]) }

    suspend fun setShakeToReport(enabled: Boolean) {
        appContext.settingsDataStore.edit { it[SHAKE_TO_REPORT_KEY] = enabled }
    }

    val themeMode: Flow<AppThemeMode> = appContext.settingsDataStore.data
        .map { AppThemeMode.fromWireValue(it[THEME_MODE_KEY]) }

    val dailyGoal: Flow<Int> = appContext.settingsDataStore.data
        .map { DailyGoal.sanitize(it[DAILY_GOAL_KEY]) }

    /** Cached server-owned price display preference; payment routing remains server controlled. */
    val subscriptionDisplayCurrency: Flow<String?> = appContext.settingsDataStore.data
        .map { normalizeSubscriptionDisplayCurrency(it[SUBSCRIPTION_DISPLAY_CURRENCY_KEY]) }

    /**
     * Mini App parity for `hsk_v3_setup_asked`.
     *
     * Once the post-lesson personalization sheet is shown, the same pending
     * setup must not interrupt the learner again for 24 hours if they dismiss
     * it or leave the app before answering.
     */
    val lastStudySetupAskedAtMillis: Flow<Long?> = appContext.settingsDataStore.data
        .map { it[LAST_STUDY_SETUP_ASKED_AT_KEY] }

    /**
     * The server-local date this device last posted a study reminder on.
     *
     * It is the server's date, not the device's, so the "one reminder a day"
     * rule agrees with the day the backend counts progress in.
     */
    val lastReminderDate: Flow<String?> = appContext.settingsDataStore.data
        .map { it[LAST_REMINDER_DATE_KEY] }

    /**
     * AI Voice V8 settings sheet, the same three switches and defaults as the
     * PWA's `hsk_voice_pinyin`, `hsk_voice_translation` and `hsk_voice_backdrop`.
     */
    val voiceV8Pinyin: Flow<Boolean> = appContext.settingsDataStore.data
        .map { it[VOICE_V8_PINYIN_KEY] ?: false }

    val voiceV8Translation: Flow<Boolean> = appContext.settingsDataStore.data
        .map { it[VOICE_V8_TRANSLATION_KEY] ?: true }

    val voiceV8Backdrop: Flow<Boolean> = appContext.settingsDataStore.data
        .map { it[VOICE_V8_BACKDROP_KEY] ?: true }

    /**
     * Whether the one-time notification primer has been answered.
     *
     * Android grants notifications once for the whole app, not per kind, and
     * it only ever shows its dialog twice. So this is asked once, at the end
     * of onboarding, and never again — whatever the answer was. A learner who
     * said no keeps the update card and the banner; nothing else changes.
     */
    val notificationPrimerSeen: Flow<Boolean> = appContext.settingsDataStore.data
        .map { it[NOTIFICATION_PRIMER_SEEN_KEY] ?: false }

    /**
     * Whether the system's notification window was ever opened on this phone.
     * After one answer the reminder asks lead to the phone's settings instead.
     * [notificationPrimerSeen] counts too: that is how earlier versions asked.
     */
    val notificationWindowSeen: Flow<Boolean?> = appContext.settingsDataStore.data
        .map { it[NOTIFICATION_WINDOW_SEEN_KEY] == true || it[NOTIFICATION_PRIMER_SEEN_KEY] == true }

    /**
     * Ads stay completely silent until this account has actually hit a limit
     * screen once on this device. This is a product-timing gate only: the
     * server still decides which ad, audience and daily cap apply.
     */
    val adsUnlockedAfterLimit: Flow<Boolean> = appContext.settingsDataStore.data
        .map { it[ADS_UNLOCKED_AFTER_LIMIT_KEY] ?: false }

    suspend fun setNotificationPrimerSeen() {
        appContext.settingsDataStore.edit { it[NOTIFICATION_PRIMER_SEEN_KEY] = true }
    }

    suspend fun setNotificationWindowSeen() {
        appContext.settingsDataStore.edit { it[NOTIFICATION_WINDOW_SEEN_KEY] = true }
    }

    /** The last notification permission the server was told, with this sign-in's own id. */
    suspend fun reminderPermissionTold(): String? =
        appContext.settingsDataStore.data.first()[REMINDER_PERMISSION_TOLD_KEY]

    suspend fun setReminderPermissionTold(mark: String) {
        appContext.settingsDataStore.edit { it[REMINDER_PERMISSION_TOLD_KEY] = mark }
    }

    /** What was answered on the onboarding's asks, until the account's server has it (feature/optin). */
    val onboardingOptin: Flow<String?> = appContext.settingsDataStore.data.map { it[ONBOARDING_OPTIN_KEY] }

    suspend fun editOnboardingOptin(change: (String?) -> String?) {
        appContext.settingsDataStore.edit { prefs ->
            change(prefs[ONBOARDING_OPTIN_KEY])?.let { prefs[ONBOARDING_OPTIN_KEY] = it } ?: prefs.remove(ONBOARDING_OPTIN_KEY)
        }
    }

    suspend fun unlockAdsAfterLimit() {
        appContext.settingsDataStore.edit { it[ADS_UNLOCKED_AFTER_LIMIT_KEY] = true }
    }

    /** Account-local product timing must not leak to the next login on this phone. */
    suspend fun clearAdsUnlockedAfterLimit() {
        appContext.settingsDataStore.edit { it.remove(ADS_UNLOCKED_AFTER_LIMIT_KEY) }
    }

    /**
     * The payment region the learner confirmed in checkout, mirroring the Mini
     * App's `hsk_sub_region_v1:<telegram_id>`: the next checkout opens on the
     * plans instead of asking again. It belongs to the account, so logout
     * clears it like the other account-local values.
     */
    /** Atomically claim a server-issued, account-bound expiry period on this install. */
    suspend fun claimProExpiryNotice(token: String): Boolean {
        if (!token.matches(Regex("[a-f0-9]{64}"))) return false
        var claimed = false
        appContext.settingsDataStore.edit { prefs ->
            val seen = prefs[PRO_EXPIRY_SEEN_KEY].orEmpty()
            if (token !in seen) {
                prefs[PRO_EXPIRY_SEEN_KEY] = seen.take(63).toSet() + token
                claimed = true
            }
        }
        return claimed
    }

    suspend fun paymentRegion(): String? =
        appContext.settingsDataStore.data.first()[PAYMENT_REGION_KEY]

    suspend fun setPaymentRegion(value: String) {
        appContext.settingsDataStore.edit { it[PAYMENT_REGION_KEY] = value }
    }

    suspend fun clearPaymentRegion() {
        appContext.settingsDataStore.edit { it.remove(PAYMENT_REGION_KEY) }
    }

    suspend fun setSubscriptionDisplayCurrency(value: String?) {
        val normalized = normalizeSubscriptionDisplayCurrency(value)
        appContext.settingsDataStore.edit { preferences ->
            if (normalized == null) {
                preferences.remove(SUBSCRIPTION_DISPLAY_CURRENCY_KEY)
            } else {
                preferences[SUBSCRIPTION_DISPLAY_CURRENCY_KEY] = normalized
            }
        }
    }

    suspend fun clearSubscriptionDisplayCurrency() {
        appContext.settingsDataStore.edit { it.remove(SUBSCRIPTION_DISPLAY_CURRENCY_KEY) }
    }

    suspend fun setVoiceV8Pinyin(value: Boolean) {
        appContext.settingsDataStore.edit { it[VOICE_V8_PINYIN_KEY] = value }
    }

    suspend fun setVoiceV8Translation(value: Boolean) {
        appContext.settingsDataStore.edit { it[VOICE_V8_TRANSLATION_KEY] = value }
    }

    suspend fun setVoiceV8Backdrop(value: Boolean) {
        appContext.settingsDataStore.edit { it[VOICE_V8_BACKDROP_KEY] = value }
    }

    /** The Panda card in the middle of a lesson; on until the learner switches it off. */
    val lessonHalfCard: Flow<Boolean> = appContext.settingsDataStore.data
        .map { it[LESSON_HALF_CARD_KEY] ?: true }

    suspend fun setLessonHalfCard(value: Boolean) {
        appContext.settingsDataStore.edit { it[LESSON_HALF_CARD_KEY] = value }
    }

    /**
     * "I have no pinyin keyboard" in a lesson: the typing card stays away for a
     * month, then asks once more. A clock set back does not hide it for longer.
     */
    suspend fun hasNoPinyinKeyboard(nowMillis: Long = System.currentTimeMillis()): Boolean =
        nowMillis - (appContext.settingsDataStore.data.first()[NO_PINYIN_KEYBOARD_KEY] ?: 0L) in 0 until NO_PINYIN_KEYBOARD_MILLIS

    suspend fun setNoPinyinKeyboard(nowMillis: Long = System.currentTimeMillis()) {
        appContext.settingsDataStore.edit { it[NO_PINYIN_KEYBOARD_KEY] = nowMillis }
    }

    /** How often the learner has been told that this entry is new (HskNewLabel). */
    suspend fun newLabelCount(key: String): Int =
        appContext.settingsDataStore.data.first()[intPreferencesKey(NEW_LABEL_PREFIX + key)] ?: 0

    suspend fun countNewLabel(key: String) {
        val name = intPreferencesKey(NEW_LABEL_PREFIX + key)
        appContext.settingsDataStore.edit { it[name] = (it[name] ?: 0) + 1 }
    }

    suspend fun setPinyinVisibility(value: PinyinVisibility) {
        appContext.settingsDataStore.edit { it[PINYIN_KEY] = value.wireValue }
    }

    suspend fun setThemeMode(value: AppThemeMode) {
        appContext.settingsDataStore.edit { it[THEME_MODE_KEY] = value.wireValue }
    }

    suspend fun setDailyGoal(value: Int) {
        appContext.settingsDataStore.edit { it[DAILY_GOAL_KEY] = DailyGoal.sanitize(value) }
    }

    suspend fun setLastStudySetupAskedAtMillis(value: Long) {
        appContext.settingsDataStore.edit { it[LAST_STUDY_SETUP_ASKED_AT_KEY] = value }
    }

    suspend fun setLastReminderDate(value: String) {
        appContext.settingsDataStore.edit { it[LAST_REMINDER_DATE_KEY] = value }
    }

    suspend fun dictionaryLastCheckedAtMillis(language: String): Long? =
        appContext.settingsDataStore.data.first()[dictionaryCheckedAtKey(language)]

    suspend fun dictionaryLastCheckedClientVersion(language: String): Int? =
        appContext.settingsDataStore.data.first()[dictionaryCheckedVersionKey(language)]

    suspend fun setDictionaryLastChecked(
        language: String,
        checkedAtMillis: Long,
        clientVersionCode: Int,
    ) {
        appContext.settingsDataStore.edit {
            it[dictionaryCheckedAtKey(language)] = checkedAtMillis
            it[dictionaryCheckedVersionKey(language)] = clientVersionCode
        }
    }

    /**
     * The dictionary entries the learner last opened from a search, newest
     * first. Kept by the characters alone: the meaning is read from the
     * dictionary in whatever language the account uses at the time.
     */
    suspend fun dictionaryHistory(): List<String> =
        appContext.settingsDataStore.data.first()[DICTIONARY_HISTORY_KEY]
            ?.split(HISTORY_SEPARATOR)
            ?.filter { it.isNotBlank() }
            .orEmpty()

    suspend fun setDictionaryHistory(words: List<String>) {
        appContext.settingsDataStore.edit {
            it[DICTIONARY_HISTORY_KEY] = words.joinToString(HISTORY_SEPARATOR)
        }
    }

    /** What someone searched for is theirs, not the next account's on this phone. */
    suspend fun clearDictionaryHistory() {
        appContext.settingsDataStore.edit { it.remove(DICTIONARY_HISTORY_KEY) }
    }

    val readyPhraseFavorites: Flow<Set<String>> = appContext.settingsDataStore.data
        .map { it[READY_PHRASE_FAVORITES_KEY].orEmpty() }

    suspend fun toggleReadyPhraseFavorite(id: String) {
        if (id.isBlank()) return
        appContext.settingsDataStore.edit { preferences ->
            val favorites = preferences[READY_PHRASE_FAVORITES_KEY].orEmpty().toMutableSet()
            if (!favorites.add(id)) favorites.remove(id)
            preferences[READY_PHRASE_FAVORITES_KEY] = favorites
        }
    }

    suspend fun clearReadyPhraseFavorites() {
        appContext.settingsDataStore.edit { it.remove(READY_PHRASE_FAVORITES_KEY) }
    }

    /**
     * Mini App `hsk_v3_lesson_resume:v2:<level>:<order>` — the card the learner
     * stopped on. Leaving a lesson halfway and starting it again from the top
     * is the fastest way to lose someone, so the position is kept for a week
     * and then forgotten, exactly as the Mini App forgets it.
     */
    override suspend fun lessonResumeIndex(level: String, order: Int): Int = lessonResumePoint(level, order).index

    override suspend fun lessonResumePoint(level: String, order: Int): LessonResumePoint {
        val prefs = appContext.settingsDataStore.data.first()
        val savedAt = prefs[resumeAtKey(level, order)] ?: return LessonResumePoint(0)
        if (System.currentTimeMillis() - savedAt > LESSON_RESUME_TTL_MILLIS) return LessonResumePoint(0)
        return LessonResumePoint((prefs[resumeIndexKey(level, order)] ?: 0).coerceAtLeast(0),
            prefs[resumeRefKey(level, order)])
    }

    override suspend fun setLessonResumeIndex(level: String, order: Int, index: Int) =
        setLessonResumePoint(level, order, LessonResumePoint(index))

    override suspend fun setLessonResumePoint(level: String, order: Int, point: LessonResumePoint) =
        writeLessonResumePoint(level, order, point, null)

    private suspend fun writeLessonResumePoint(level: String, order: Int, point: LessonResumePoint, generation: Long?) {
        appContext.settingsDataStore.edit {
            if (generation != null && generation != lessonResumeGeneration.get()) return@edit
            it[resumeIndexKey(level, order)] = point.index.coerceAtLeast(0)
            if (point.materialRef == null) it.remove(resumeRefKey(level, order))
            else it[resumeRefKey(level, order)] = point.materialRef
            it[resumeAtKey(level, order)] = System.currentTimeMillis()
        }
    }

    override suspend fun clearLessonResume(level: String, order: Int) = clearLessonResumePoint(level, order, null)

    private suspend fun clearLessonResumePoint(level: String, order: Int, generation: Long?) {
        appContext.settingsDataStore.edit {
            if (generation != null && generation != lessonResumeGeneration.get()) return@edit
            it.remove(resumeIndexKey(level, order))
            it.remove(resumeRefKey(level, order))
            it.remove(resumeAtKey(level, order))
        }
    }

    private fun dictionaryCheckedAtKey(language: String) =
        longPreferencesKey("dictionary_checked_at:v1:${language.lowercase()}")

    private fun dictionaryCheckedVersionKey(language: String) =
        intPreferencesKey("dictionary_checked_version:v1:${language.lowercase()}")

    private fun resumeIndexKey(level: String, order: Int) =
        intPreferencesKey("lesson_resume_index:v2:${level.lowercase()}:$order")

    private fun resumeAtKey(level: String, order: Int) =
        longPreferencesKey("lesson_resume_at:v2:${level.lowercase()}:$order")

    private fun resumeRefKey(level: String, order: Int) =
        stringPreferencesKey("lesson_resume_ref:v1:${level.lowercase()}:$order")

    private companion object {
        /** The Mini App's `LESSON_RESUME_TTL_MS`. */
        const val LESSON_RESUME_TTL_MILLIS = 7L * 24 * 60 * 60 * 1000

        val PINYIN_KEY = stringPreferencesKey("pinyin_visibility")
        val LESSON_HALF_CARD_KEY = booleanPreferencesKey("lesson_half_card")
        val NO_PINYIN_KEYBOARD_KEY = longPreferencesKey("no_pinyin_keyboard_at")
        const val NO_PINYIN_KEYBOARD_MILLIS = 30L * 24 * 60 * 60 * 1000
        const val NEW_LABEL_PREFIX = "new_label_"
        val THEME_MODE_KEY = stringPreferencesKey("theme_mode")
        val SHAKE_TO_REPORT_KEY = booleanPreferencesKey("shake_to_report:v1")
        val DAILY_GOAL_KEY = intPreferencesKey("daily_goal_xp")
        val LAST_STUDY_SETUP_ASKED_AT_KEY = longPreferencesKey("hsk_v3_setup_asked")
        val LAST_REMINDER_DATE_KEY = stringPreferencesKey("last_reminder_date")
        val VOICE_V8_PINYIN_KEY = booleanPreferencesKey("hsk_voice_pinyin")
        val VOICE_V8_TRANSLATION_KEY = booleanPreferencesKey("hsk_voice_translation")
        val VOICE_V8_BACKDROP_KEY = booleanPreferencesKey("hsk_voice_backdrop")
        val NOTIFICATION_PRIMER_SEEN_KEY = booleanPreferencesKey("notification_primer_seen")
        val NOTIFICATION_WINDOW_SEEN_KEY = booleanPreferencesKey("notification_window_seen:v1")
        val REMINDER_PERMISSION_TOLD_KEY = stringPreferencesKey("reminder_permission_told:v1")
        val ONBOARDING_OPTIN_KEY = stringPreferencesKey("onboarding_optin:v1")
        val ADS_UNLOCKED_AFTER_LIMIT_KEY = booleanPreferencesKey("ads_unlocked_after_limit:v1")
        val PRO_EXPIRY_SEEN_KEY = stringSetPreferencesKey("pro_expiry_seen:v1")
        val PAYMENT_REGION_KEY = stringPreferencesKey("payment_region:v1")
        val SUBSCRIPTION_DISPLAY_CURRENCY_KEY = stringPreferencesKey("subscription_display_currency:v1")
        val DICTIONARY_HISTORY_KEY = stringPreferencesKey("dictionary_history:v1")
        val READY_PHRASE_FAVORITES_KEY = stringSetPreferencesKey("ready_phrase_favorites:v1")

        /** A dictionary entry never contains a line break. */
        const val HISTORY_SEPARATOR = "\n"
    }
}
