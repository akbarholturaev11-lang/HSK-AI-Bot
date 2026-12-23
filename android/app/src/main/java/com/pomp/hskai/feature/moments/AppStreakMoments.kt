package com.pomp.hskai.feature.moments

import com.pomp.hskai.HskAiApplication
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.feature.studytime.StudyTimeGate
import com.pomp.hskai.feature.studytime.telling
import com.pomp.hskai.widget.WidgetScheduler
import kotlinx.coroutines.launch

/**
 * The one wiring of the streak moments, for every activity that can show them
 * (the course home and Starter 0). ALR-15: a moment reports through the
 * study-preferences call, in the application's scope, so a report outlives the
 * screen that sent it. ALR-31: the study time goes the same way, and a saved
 * one reaches the home cards at once.
 */
internal fun HskAiApplication.streakMoments(): StreakMomentEnvironment = StreakMomentEnvironment(
    scope = applicationScope,
    studyTime = StudyTimeGate { change ->
        (studyPreferencesRepository.studyTime(change) as? ApiResult.Success)?.value
    }.telling {
        if (WidgetScheduler.followsLearner(this)) applicationScope.launch { widgetCoordinator.refresh() }
    },
) { key, action, days ->
    (studyPreferencesRepository.reportMoment(key, action, days) as? ApiResult.Success)?.value
}
