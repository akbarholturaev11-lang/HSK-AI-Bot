package com.pomp.hskai.feature.stories

import androidx.annotation.StringRes
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.data.api.StoryCardDto
import com.pomp.hskai.data.api.StoryPartDto
import kotlinx.serialization.Serializable

/** What the learner has chosen in the settings of Lenta; it stays on the device. */
@Serializable
data class StoryLook(
    val pinyin: Boolean = true,
    val gloss: Boolean = true,
    val translation: Boolean = true,
    val slow: Boolean = false,
    /** Slower still (the owner, 2027-01-02); a phone that kept only [slow] goes on with it. */
    val slowest: Boolean = false,
    /** The last part stood still here, so the next one begins with its light copy. */
    val light: Boolean = false,
) {
    val speed: Float get() = if (slowest) 0.5f else if (slow) 0.75f else 1f

    fun at(speed: Float) = copy(slow = speed == 0.75f, slowest = speed == 0.5f)
}

/** What the phone says about its connection. */
data class StoryConnection(val online: Boolean = true, val saving: Boolean = false, val weak: Boolean = false)

enum class StoryMark { NEW, DUE, KNOWN }

/** A part a swipe can bring. */
data class StoryStop(val card: StoryCardDto, val part: Int, val poster: String?)

data class StoriesUiState(
    /** The series, in the order of the first feed. */
    val series: List<StoryCardDto> = emptyList(),
    /** The series on the screen, also while its part is still on its way. */
    val card: StoryCardDto? = null,
    val part: StoryPartDto? = null,
    val loading: Boolean = false,
    val rolling: Boolean = false,
    /** The part is at its end: the sign over the picture plays it once more. */
    val ended: Boolean = false,
    /** It stands and waits for the picture. */
    val slow: Boolean = false,
    /** The film shows its own first picture; until then the poster is there. */
    val picture: Boolean = false,
    /** Back, stop and the settings over the picture. */
    val buttons: Boolean = true,
    /** The line that is said now, and its word. */
    val line: Int = 0,
    val word: Int = -1,
    val panel: StoryPanel? = null,
    val sheet: StorySheet? = null,
    val marks: Map<String, StoryMark> = emptyMap(),
    val saved: Set<String> = emptySet(),
    val look: StoryLook = StoryLook(),
    /** Nothing for this learner's level yet. */
    val empty: Boolean = false,
    /** The switch was closed meanwhile: the old tabs come back. */
    val closed: Boolean = false,
    /** Nothing new is left: the place of the film says so. */
    val none: Boolean = false,
    /** The round of the watched films, and the one that also brings what was swiped away. */
    val again: Boolean = false,
    val rest: Boolean = false,
    /** The film and its question are over and nothing of the series is left: the page turns by itself. */
    val turns: Boolean = false,
    /** What this round has shown. */
    val seen: Set<Pair<String, Int>> = emptySet(),
    /** The parts in the order they were shown, and the one on the screen. */
    val trail: List<Pair<String, Int>> = emptyList(),
    val spot: Int = -1,
    val posters: Map<Pair<String, Int>, String> = emptyMap(),
) {
    val at: Int get() = series.indexOfFirst { it.series == card?.series }

    /**
     * What comes after a series in the order of the feed: another one at its own next part, so parts come in
     * their order and what was watched or swiped away does not come back; in the round of the watched ones,
     * each from its first.
     */
    fun pick(after: Int): StoryStop? = (1..series.size).firstNotNullOfOrNull { step ->
        val card = series[Math.floorMod(after + step, series.size)]
        val part = if (again) card.done.firstOrNull() else card.next.takeIf { rest || !card.left }
        part?.takeIf { (card.series to it) !in seen }?.let { stop(card, it) }
    }

    private fun stop(card: StoryCardDto, part: Int) = StoryStop(card, part, posters[card.series to part] ?: card.poster)

    /** Up (1): what was there after this part already, or a new one. Down (-1): the part before this one. */
    fun beside(step: Int): StoryStop? {
        val been = trail.getOrNull(spot + step) ?: return if (step > 0) pick(at) else null
        return series.firstOrNull { it.series == been.first }?.let { stop(it, been.second) }
    }

    /** Up there is always something: at last the page that nothing new is left. */
    fun may(step: Int): Boolean = if (step > 0) !none && series.isNotEmpty() else trail.getOrNull(spot - 1) != null

    /** Another series waits, for the button at the end of a part. */
    val another: Boolean get() = pick(at).let { it != null && it.card.series != card?.series }

    /** What can be gone on with, and what can be watched once more. */
    val unfinished: Boolean get() = series.any { it.next != null }
    val watched: Boolean get() = series.any { it.done.isNotEmpty() }

    fun shown(part: Pair<String, Int>): StoriesUiState =
        if (trail.getOrNull(spot) == part) copy(seen = seen + part)
        else (trail.take(spot + 1) + part).let { copy(seen = seen + part, trail = it, spot = it.lastIndex) }

    fun mark(word: String): StoryMark = marks[word] ?: StoryMark.KNOWN
}

/** What stands over the text. */
sealed interface StoryPanel {
    data object Wait : StoryPanel

    data class Trouble(
        @StringRes val title: Int,
        val offline: Boolean,
        val other: Boolean,
        val again: () -> Unit,
    ) : StoryPanel

    /** The one question of a part. [right] comes from the server with the answer. */
    data class Check(
        val word: String,
        val options: List<String>,
        val right: Int,
        val chosen: Int? = null,
    ) : StoryPanel

    data class More(val next: Int?, val left: Int?) : StoryPanel

    /** The day's new parts are watched. While [open], the limit window of the app stands over it. */
    data class Limit(val error: ApiError.LimitReached, val watched: Pair<String, Int>?, val open: Boolean = true) : StoryPanel
}

sealed interface StorySheet {
    data class Word(val word: String, val talk: StoryTalk) : StorySheet
    data class Line(val line: Int, val talk: StoryTalk) : StorySheet
    data object Settings : StorySheet
}

val StorySheet.talk: StoryTalk?
    get() = when (this) {
        is StorySheet.Word -> talk
        is StorySheet.Line -> talk
        StorySheet.Settings -> null
    }

/** Questions and answers of one sheet. */
data class StoryTalk(
    /** The ready questions that are not asked yet. */
    val ready: List<StoryReady> = emptyList(),
    val said: List<StorySaid> = emptyList(),
    val draft: String = "",
    val busy: Boolean = false,
)

sealed interface StoryReady {
    data object Remember : StoryReady
    data object Explain : StoryReady
    data class Asked(val question: String, val answer: String) : StoryReady
}

sealed interface StorySaid {
    data class Mine(val text: String) : StorySaid

    /** A ready question of a word, asked with a tap. */
    data class MineReady(val ready: StoryReady) : StorySaid
    data object Waiting : StorySaid
    data class Answer(val text: String) : StorySaid
    data object Failed : StorySaid
    data object Limit : StorySaid

    /** The parts and the story of every character. */
    data object Characters : StorySaid

    /** Help to remember with a small try that stays on the device. */
    data class Try(val options: List<String>, val chosen: Int? = null) : StorySaid
}

/** Everything the learner can do in Lenta. */
interface StoriesActions {
    fun touchPicture()
    fun playOrStop()

    /** Back or on by so many seconds: what plays goes on, what stands stays. */
    fun skip(seconds: Int)

    /** A tap on a line, beside its words. */
    fun playFrom(line: Int)

    /** A swipe: 1 brings another series, -1 the part that was there before. */
    fun other(step: Int = 1)

    /** Nothing new is left: goes on with what is not finished, or shows the watched films [again]. */
    fun round(again: Boolean)
    fun openWord(word: String, line: Int)
    fun askLine()
    fun openSettings()
    fun closeSheet()

    fun say()
    fun keepWord()
    fun draft(text: String)
    fun askReady(ready: StoryReady)
    fun tryOption(option: Int)
    fun ask()

    fun changeLook(change: (StoryLook) -> StoryLook)
    fun choosePart(part: Int)

    fun answer(option: Int)
    fun next()
    fun again(panel: StoryPanel.Trouble)
    fun watchAgain()

    /** The learner has left the limit window. */
    fun closeLimit()

    /** Pro came on at the limit. */
    fun opened()
}
