package com.pomp.hskai.core.notify

import android.content.Context
import android.os.Build
import android.util.TypedValue
import android.widget.FrameLayout
import android.widget.RemoteViews
import com.pomp.hskai.R

/**
 * The countdown card in its two sizes. The time itself is the title and the
 * system runs it, so the app wakes up only to change the light. Android 12 and
 * newer draw their own header around it; before that the app owns the whole
 * card and shows its small icon.
 */
internal object StreakCardViews {
    val CARD = listOf(R.drawable.streak_panda_card_1, R.drawable.streak_panda_card_2, R.drawable.streak_panda_card_3)
    val MARK = listOf(R.drawable.streak_panda_mark_1, R.drawable.streak_panda_mark_2, R.drawable.streak_panda_mark_3)

    val framed: Boolean get() = Build.VERSION.SDK_INT >= Build.VERSION_CODES.S

    fun folded(context: Context, stage: Int, midnight: Long, framed: Boolean = this.framed): RemoteViews =
        views(context, if (framed) R.layout.streak_card_small else R.layout.streak_card_small_old, MARK, stage, midnight)

    fun open(context: Context, stage: Int, midnight: Long, framed: Boolean = this.framed): RemoteViews =
        views(context, if (framed) R.layout.streak_card_big else R.layout.streak_card_big_old, CARD, stage, midnight).apply {
            // The folded card shrinks its text by itself; here the text wraps, so its size is told.
            val screen = context.resources.configuration
            val (time, line) = textSizes(screen.fontScale, screen.screenWidthDp, framed)
            setTextViewTextSize(R.id.streak_card_time, TypedValue.COMPLEX_UNIT_DIP, time)
            setTextViewTextSize(R.id.streak_card_line, TypedValue.COMPLEX_UNIT_DIP, line)
        }

    /**
     * The open card's time and line in dp: 25 and 17 as drawn, larger with the
     * learner's font size, and never so large that the time or the longest word
     * would run into the Panda on a narrow screen.
     */
    internal fun textSizes(fontScale: Float, screenWidthDp: Int, framed: Boolean): Pair<Float, Float> {
        val scale = fontScale.coerceIn(0.8f, MAX_FONT_SCALE)
        val room = (screenWidthDp - if (framed) FRAMED_TAKEN else PLAIN_TAKEN).coerceAtLeast(MIN_ROOM)
        return minOf(25f * scale, room / TIME_EMS) to minOf(17f * scale, room / WORD_EMS)
    }

    private fun views(context: Context, layout: Int, pictures: List<Int>, stage: Int, midnight: Long) =
        RemoteViews(context.packageName, layout).apply {
            setChronometerCountDown(R.id.streak_card_time, true)
            setChronometer(R.id.streak_card_time, midnight, null, true)
            // The shade resolves resources in the phone's language; the account's language is ours to give.
            setTextViewText(R.id.streak_card_line, context.getString(R.string.streak_countdown_line))
            setContentDescription(R.id.streak_card_line, context.getString(R.string.streak_countdown_spoken))
            setImageViewResource(R.id.streak_card_panda, pictures[stage.coerceIn(pictures.indices)])
        }

    /** Draws it here first: a card the shade could not draw would lose the whole reminder. */
    fun proven(context: Context, vararg views: RemoteViews): Boolean = runCatching {
        views.forEach { checkNotNull(it.apply(context, FrameLayout(context))) }
    }.isSuccess

    private const val MAX_FONT_SCALE = 1.3f

    /** What the shade, the card's own space and the 110 dp Panda take of the screen's width. */
    private const val FRAMED_TAKEN = 81 + 12 + 6 + 110
    private const val PLAIN_TAKEN = 24 + 14 + 32 + 6 + 110
    private const val MIN_ROOM = 80

    /** The widths of "4:00:00" in bold and of the longest word, in ems. */
    private const val TIME_EMS = 3.7f
    private const val WORD_EMS = 5.6f
}
