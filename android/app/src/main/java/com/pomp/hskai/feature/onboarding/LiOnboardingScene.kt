package com.pomp.hskai.feature.onboarding

/** Live PWA order. Loading is system work, never a numbered question. */
internal enum class LiOnboardingScene {
    Hello, Intro, CourseLoading, Version, Level, Goal, Time, Focus, Ready,
    LessonLoading, Habit, Streak, Profile, ProIntro;

    val question: Int get() = when (this) {
        Version -> 1
        Level -> 2
        Goal -> 3
        Time -> 4
        Focus -> 5
        else -> 0
    }
}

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
        LiOnboardingScene.CourseLoading, LiOnboardingScene.LessonLoading -> error
        LiOnboardingScene.ProIntro -> false
        else -> true
    }
