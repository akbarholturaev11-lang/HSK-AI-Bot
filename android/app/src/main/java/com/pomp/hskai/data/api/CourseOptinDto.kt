package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * `optin` of the course map: which reminder asks the server lets this phone
 * show now (`app/services/course_optin.py`). The block itself, even an empty
 * one, says the asks are open; without it the app stays as it was.
 */
@Serializable
data class CourseOptinDto(
    @SerialName("banner") val banner: OptinScreenDto? = null,
    @SerialName("sheet") val sheet: OptinScreenDto? = null,
    /** The widget's new scene, not shown at a lesson's end; for a phone without a widget its screen is an offer. */
    @SerialName("look") val look: OptinScreenDto? = null,
)

/** One screen with its number in the key; a report carries the same key back. */
@Serializable
data class OptinScreenDto(
    @SerialName("key") val key: String = "",
)

/** `optin` of a finished lesson: at most one ask and one widget offer at its end. */
@Serializable
data class LessonOptinDto(
    @SerialName("ask") val ask: LessonAskDto? = null,
    @SerialName("widget") val widget: LessonWidgetDto? = null,
)

/** One reason to turn reminders on; [time] is the learner's own study time once it is known. */
@Serializable
data class LessonAskDto(
    @SerialName("key") val key: String = "",
    @SerialName("reason") val reason: String = "",
    @SerialName("time") val time: String? = null,
)

/** The offer of a home-screen widget; [withoutReminders] is for a phone that shows no reminders. */
@Serializable
data class LessonWidgetDto(
    @SerialName("key") val key: String = "",
    @SerialName("without_reminders") val withoutReminders: Boolean = false,
)

/** `OptinReport`: what was shown, what the learner did, what the phone now allows. */
@Serializable
data class OptinReportDto(
    @SerialName("key") val key: String,
    @SerialName("action") val action: String,
    @SerialName("permission") val permission: String? = null,
)
