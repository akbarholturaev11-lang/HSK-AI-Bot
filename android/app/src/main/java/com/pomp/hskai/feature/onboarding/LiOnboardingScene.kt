package com.pomp.hskai.feature.onboarding

/** Live PWA content order. Metadata refresh never becomes an onboarding screen. */
internal enum class LiOnboardingScene {
    Hello, Intro, Version, Level, Goal, Time, Remind, Widget, Focus,
    Habit, Streak, Profile, ProIntro;

    val question: Int get() = when (this) {
        Version -> 1
        Level -> 2
        Goal -> 3
        // The two asks (openspec course-reminder-optin) are no question of their own.
        Time, Remind, Widget -> 4
        Focus -> 5
        else -> 0
    }
}

/** E1 and E2: the reminder permission and the widget, only where the server and this phone allow them. */
internal val LI_ASKS = listOf(LiOnboardingScene.Remind, LiOnboardingScene.Widget)

internal val OnboardingUiState.liScene: LiOnboardingScene
    get() = LiOnboardingScene.entries.getOrNull(step) ?: LiOnboardingScene.Hello

internal val OnboardingUiState.liChoicesComplete: Boolean
    get() = selectedLevel.isNotBlank() && selectedGoals.isNotEmpty() &&
        dailyMinutes in setOf(5, 10, 15, 20, 30) &&
        preferredFocus in setOf("speaking", "listening", "vocabulary", "grammar", "none") &&
        streakTargetDays in setOf(7, 14, 30, 50)

internal val OnboardingUiState.liCanContinue: Boolean
    get() = !submitting && when (liScene) {
        LiOnboardingScene.Level -> selectedLevel.isNotBlank()
        LiOnboardingScene.Goal -> selectedGoals.isNotEmpty()
        LiOnboardingScene.Time -> dailyMinutes in setOf(5, 10, 15, 20, 30)
        LiOnboardingScene.Focus -> preferredFocus.isNotBlank()
        LiOnboardingScene.Streak, LiOnboardingScene.Profile -> liChoicesComplete
        LiOnboardingScene.ProIntro -> false
        else -> true
    }
