package com.pomp.hskai.core.navigation

import java.net.URI
import com.pomp.hskai.BuildConfig

/**
 * Every internal destination the app is willing to open from a URI.
 *
 * Resolving a URI is **not** authorisation. Any destination that can show
 * premium material — [Lesson] above all — is only a *request*; the navigation
 * layer must still confirm it against the server's progress and entitlement
 * before showing anything. A URI alone never unlocks content.
 */
sealed interface AppDestination {
    /**
     * Kept for reminder links already in the wild. The app no longer has a
     * Bugun tab — the next action lives at the top of the path — so this
     * resolves onto Kurs instead of a screen of its own.
     */
    data object Today : AppDestination
    data object Course : AppDestination
    /** Published APK fix notification: open the channel-specific update flow. */
    data object Update : AppDestination

    /** The lesson the server currently reports as next. Always safe to ask for. */
    data object CurrentLesson : AppDestination

    /**
     * A specific mini-lesson, as used by the existing reminder flows
     * (`motivation_reminder_service` sends `target_level` + `target_lesson`
     * with `autostart`). Carrying the number here does not mean the lesson is
     * unlocked; the caller resolves entitlement from the server.
     */
    data class Lesson(val order: Int) : AppDestination

    data object Voice : AppDestination
    data object Rating : AppDestination
    data object Profile : AppDestination
    data object Subscription : AppDestination
    data object WidgetSetup : AppDestination
    /** "Add friend" for the owner of this code: a scanned QR or a shared link. */
    data class Friend(val code: String) : AppDestination
    /**
     * Mashq. A null [tool] is the section's own home — `practice` with no tail,
     * which is the link the release-feedback "try it" button sends.
     */
    data class Practice(val tool: PracticeTool? = null) : AppDestination
}

enum class PracticeTool(val slug: String) {
    MISTAKES("mistakes"),
    RECOGNITION("recognition"),
    MEMORIZE("memorize"),
    PRONUNCIATION("pronunciation"),
    TESTS("tests"),
    ;

    companion object {
        fun fromSlug(value: String?): PracticeTool? =
            entries.firstOrNull { it.slug == value?.trim()?.lowercase() }
    }
}

object DeepLinkRouter {

    const val SCHEME = BuildConfig.DEEP_LINK_SCHEME

    /**
     * Canonical mini-lesson bounds, matching the backend contract in
     * `app/api/desktop_course.py` (`lesson_order: int = Field(ge=1, le=500)`).
     */
    val LESSON_ORDER_RANGE = 1..500

    /** The web address behind a friend link and its QR (`app/api/friend_link.py`). */
    private const val FRIEND_LINK = "https://hskai.app/i/"
    private val FRIEND_CODE = Regex("^[0-9a-f]{8}$")

    /** Digits only, no leading zero and no sign, so `01`/`+5` are rejected. */
    private val LESSON_ORDER_FORMAT = Regex("^[1-9][0-9]{0,2}$")

    /** Fixed wake-up only: identity and tokens come from the existing bound proof poll. */
    fun isAuthReturn(raw: String?): Boolean = runCatching {
        val uri = URI(raw?.trim().orEmpty())
        uri.scheme == SCHEME && uri.rawAuthority == "oauth-return" &&
            uri.rawPath.orEmpty().isEmpty() && uri.rawQuery == null && uri.rawFragment == null
    }.getOrDefault(false)

    /** Fixed wake-up only for Shop return: never grants sign-in or carries credentials. */
    fun isShopReturn(raw: String?): Boolean = runCatching {
        val uri = URI(raw?.trim().orEmpty())
        uri.scheme == SCHEME && uri.rawAuthority == "shop-return" &&
            uri.rawPath.orEmpty().isEmpty() && uri.rawQuery == null && uri.rawFragment == null
    }.getOrDefault(false)

    /**
     * Resolves a deep link to a known destination, or null when the URI is not
     * on the allowlist. Callers must treat null as "ignore", never as
     * "open whatever the URI said".
     *
     * Matching is exact-arity, mirroring the desktop client's exact path
     * allowlist: an unexpected trailing segment makes the whole URI
     * unrecognised instead of silently resolving to its prefix.
     *
     * Parsing is deliberately done here rather than via `android.net.Uri`, so
     * the allowlist is plain Kotlin and fully covered by JVM unit tests.
     */
    fun resolve(raw: String?): AppDestination? {
        val value = raw?.trim().orEmpty()
        val prefix = "$SCHEME://"
        if (value.startsWith(FRIEND_LINK, ignoreCase = true)) {
            val code = value.substring(FRIEND_LINK.length).substringBefore('?').substringBefore('#')
            return friend(code.removeSuffix("/"))
        }
        if (!value.startsWith(prefix, ignoreCase = true)) return null
        val body = value.substring(prefix.length)
            .substringBefore('?')
            .substringBefore('#')
        val segments = body.split('/')
            .map { it.trim().lowercase() }
            .filter { it.isNotEmpty() }

        val head = segments.firstOrNull() ?: return null
        val tail = segments.drop(1)

        return when (head) {
            "today" -> AppDestination.Today.takeIf { tail.isEmpty() }
            "course" -> AppDestination.Course.takeIf { tail.isEmpty() }
            "update" -> AppDestination.Update.takeIf { tail.isEmpty() }
            "voice" -> AppDestination.Voice.takeIf { tail.isEmpty() }
            "rating" -> AppDestination.Rating.takeIf { tail.isEmpty() }
            "subscription" -> AppDestination.Subscription.takeIf { tail.isEmpty() }

            "profile" -> when {
                tail.isEmpty() -> AppDestination.Profile
                tail.size == 1 && tail[0] == "widget" -> AppDestination.WidgetSetup
                else -> null
            }

            "friend" -> tail.singleOrNull()?.let(::friend)

            "lesson" -> when {
                tail.size != 1 -> null
                tail[0] == "current" -> AppDestination.CurrentLesson
                else -> lessonOrder(tail[0])?.let { AppDestination.Lesson(it) }
            }

            "practice" -> when {
                tail.isEmpty() -> AppDestination.Practice()
                tail.size == 1 -> PracticeTool.fromSlug(tail[0])
                    ?.let { AppDestination.Practice(it) }
                else -> null
            }

            else -> null
        }
    }

    fun uriFor(destination: AppDestination): String = when (destination) {
        AppDestination.Today -> "$SCHEME://today"
        AppDestination.Course -> "$SCHEME://course"
        AppDestination.Update -> "$SCHEME://update"
        AppDestination.CurrentLesson -> "$SCHEME://lesson/current"
        AppDestination.Voice -> "$SCHEME://voice"
        AppDestination.Rating -> "$SCHEME://rating"
        AppDestination.Profile -> "$SCHEME://profile"
        AppDestination.Subscription -> "$SCHEME://subscription"
        AppDestination.WidgetSetup -> "$SCHEME://profile/widget"
        is AppDestination.Friend -> "$SCHEME://friend/${destination.code}"
        is AppDestination.Lesson -> "$SCHEME://lesson/${destination.order}"
        is AppDestination.Practice -> destination.tool
            ?.let { "$SCHEME://practice/${it.slug}" }
            ?: "$SCHEME://practice"
    }

    private fun friend(code: String): AppDestination? =
        code.lowercase().takeIf(FRIEND_CODE::matches)?.let { AppDestination.Friend(it) }

    private fun lessonOrder(segment: String): Int? =
        segment.takeIf(LESSON_ORDER_FORMAT::matches)
            ?.toIntOrNull()
            ?.takeIf { it in LESSON_ORDER_RANGE }
}
