package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class AndroidOnboardingProfileDto(
    @SerialName("goal") val goal: String = "hsk_exam",
    @SerialName("goals") val goals: List<String> = emptyList(),
    @SerialName("streak_target_days") val streakTargetDays: Int? = null,
    @SerialName("preferred_focus") val preferredFocus: String? = null,
    @SerialName("daily_minutes") val dailyMinutes: Int = 10,
    @SerialName("start_mode") val startMode: String = "lesson_1",
    @SerialName("timezone_offset_minutes") val timezoneOffsetMinutes: Int = 0,
    @SerialName("onboarding_completed") val onboardingCompleted: Boolean? = null,
)

@Serializable
data class AndroidHsk30OnboardingDto(
    @SerialName("enabled") val enabled: Boolean = false,
    @SerialName("allowed") val allowed: Boolean = false,
    @SerialName("paid_access") val paidAccess: Boolean = false,
    @SerialName("permanently_unlocked") val permanentlyUnlocked: Boolean = false,
    @SerialName("live_levels") val liveLevels: List<String> = listOf("nhsk1"),
    @SerialName("new_badge") val newBadge: CourseHsk30NewBadgeDto = CourseHsk30NewBadgeDto(),
    @SerialName("payment_enabled") val paymentEnabled: Boolean = false,
    @SerialName("price_tjs") val priceTjs: Int = 0,
    @SerialName("price_display") val priceDisplay: String = "",
)

@Serializable
data class AndroidOnboardingStatusDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("completed") val completed: Boolean = false,
    @SerialName("li_enabled") val liEnabled: Boolean = false,
    @SerialName("level") val level: String = "",
    @SerialName("profile") val profile: AndroidOnboardingProfileDto = AndroidOnboardingProfileDto(),
    @SerialName("hsk30") val hsk30: AndroidHsk30OnboardingDto = AndroidHsk30OnboardingDto(),
    /** The reminder and widget asks may stand among the questions; absent while they are closed. */
    @SerialName("optin") val optin: Boolean = false,
)

@Serializable
data class AndroidOnboardingRequestDto(
    @SerialName("level") val level: String,
    @SerialName("goal") val goal: String,
    @SerialName("daily_minutes") val dailyMinutes: Int = 10,
    @SerialName("start_mode") val startMode: String = "lesson_1",
    @SerialName("language") val language: String,
    @SerialName("timezone_offset_minutes") val timezoneOffsetMinutes: Int,
    @SerialName("activation_variant") val activationVariant: String = "direct_start_v1",
    @SerialName("goals") val goals: List<String>? = null,
    @SerialName("streak_target_days") val streakTargetDays: Int? = null,
    @SerialName("preferred_focus") val preferredFocus: String? = null,
)

@Serializable
data class AndroidOnboardingCompleteDto(
    @SerialName("ok") val ok: Boolean = false,
    @SerialName("profile") val profile: AndroidOnboardingProfileDto? = null,
    @SerialName("level") val level: String = "",
    @SerialName("lesson") val lesson: Int? = null,
    @SerialName("tab") val tab: String = "course",
    @SerialName("placement") val placement: Boolean = false,
    @SerialName("review_only") val reviewOnly: Boolean = false,
    @SerialName("foundation_required") val foundationRequired: Boolean = false,
    @SerialName("error") val error: String? = null,
)
