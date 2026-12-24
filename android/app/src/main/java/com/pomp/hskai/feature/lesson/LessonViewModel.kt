package com.pomp.hskai.feature.lesson


import androidx.compose.ui.geometry.Offset
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.pomp.hskai.core.audio.LessonAudioPlayer
import com.pomp.hskai.core.audio.VoiceRecorder
import com.pomp.hskai.core.hanzi.CharacterStrokes
import com.pomp.hskai.core.i18n.AppLanguage
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.core.settings.LessonResumeStore
import com.pomp.hskai.core.settings.LessonResumePoint
import com.pomp.hskai.data.api.AdaptiveAnswerResponseDto
import com.pomp.hskai.data.api.AdaptiveItemDto
import com.pomp.hskai.data.api.AdaptivePlanDto
import com.pomp.hskai.data.api.CourseCompleteResponse
import com.pomp.hskai.data.api.CourseLearningReviewDto
import com.pomp.hskai.data.api.CourseGamificationDto
import com.pomp.hskai.data.api.CourseMistakeDto
import com.pomp.hskai.data.api.LearningLoopResult
import com.pomp.hskai.data.api.LessonOptinDto
import com.pomp.hskai.data.api.LoopAnswerResponseDto
import com.pomp.hskai.data.api.LoopReceiptDto
import com.pomp.hskai.data.api.LoopRevealDto
import com.pomp.hskai.data.api.LoopTurnDto
import com.pomp.hskai.data.learningloop.LearningLoopLease
import com.pomp.hskai.data.api.RatingResponse
import com.pomp.hskai.data.api.VoicePronounceResponse
import com.pomp.hskai.data.repository.AdaptiveAnswerOutcome
import com.pomp.hskai.data.repository.AdaptiveLessonRepository
import com.pomp.hskai.data.repository.LearningLoopRepository
import com.pomp.hskai.data.repository.LocalGrading
import com.pomp.hskai.data.repository.LocalVerdict
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.data.repository.LessonSnapshot
import com.pomp.hskai.data.repository.MISTAKE_REVIEW_FORMATS
import com.pomp.hskai.data.repository.FeatureRepository
import com.pomp.hskai.domain.model.BlocksTask
import com.pomp.hskai.domain.model.ChoiceCard
import com.pomp.hskai.domain.model.PictureReviewCard
import com.pomp.hskai.domain.model.PronunciationCard
import com.pomp.hskai.domain.model.NewWordCard
import com.pomp.hskai.domain.model.ChoiceKind
import com.pomp.hskai.domain.model.Lesson
import com.pomp.hskai.domain.model.LearningLoopPlanItem
import com.pomp.hskai.domain.model.LessonCard
import com.pomp.hskai.domain.model.MatchPairsCard
import com.pomp.hskai.domain.model.ReverseBuilderCard
import com.pomp.hskai.domain.model.SentenceBuilderCard
import com.pomp.hskai.domain.model.TypingTask
import com.pomp.hskai.domain.model.WritingTask
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull

/* Shared N1 checkpoint transfer checks use a per-lesson retry bank in the
 * server-provided lesson. Skip only the retry whose original objective passed.
 * A resumed attempt with missing answer history deliberately shows the bank.
 * The ordinary Course V3, paywall, material_ref and API count are unchanged. */
internal fun nextN1PilotCardIndex(
    lesson: com.pomp.hskai.domain.model.Lesson?,
    startIndex: Int,
    failedChecks: Set<Int>,
    historyKnown: Boolean,
): Int {
    val checked = lesson ?: return startIndex
    if (checked.level != "nhsk1" || !checked.isCheckpoint || checked.sections.none { it.purpose == "learning_repair_bank" }) return startIndex
    var cursor = startIndex
    var offset = 0
    for (section in checked.sections) {
        if (section.purpose == "learning_repair_bank") {
            for (index in section.cards.indices) {
                if (cursor == offset + index && historyKnown && index !in failedChecks) {
                    cursor++
                }
            }
        }
        offset += section.cards.size
    }
    return cursor
}

internal val LessonCard?.isListening: Boolean get() = this is ChoiceCard && kind == ChoiceKind.LISTENING

/*
 * In-lesson personal review (UIUX-007), the Mini App's `adaptivePlace`:
 * a server-planned question may stand in front of a base card, only right
 * after a graded card and never inside the exit/repair part. The base deck,
 * its index, score, hearts, streak, mistakes and completion never see it.
 */
private val ADAPTIVE_STOP_PURPOSES = setOf("exit_ticket", "learning_exit_check", "learning_repair_bank")

private fun LessonCard.isAdaptiveGraded(): Boolean =
    this is ChoiceCard || this is SentenceBuilderCard || this is ReverseBuilderCard || this is MatchPairsCard

/** Card indexes a review may stand in front of, from [cardIndex] on. */
internal fun adaptiveBoundaries(lesson: Lesson, cardIndex: Int): List<Int> {
    val cards = lesson.cards
    var stopAt = cards.size
    var offset = 0
    for (section in lesson.sections) {
        if (section.purpose in ADAPTIVE_STOP_PURPOSES) {
            stopAt = offset
            break
        }
        offset += section.cards.size
    }
    return (maxOf(2, cardIndex + 1) until stopAt).filter { cards[it - 1].isAdaptiveGraded() }
}

/** The server's `placement_slots`, so a resumed lesson spreads reviews the same way. */
internal fun adaptiveSlots(eligible: List<Int>, count: Int): List<Int> {
    val picked = mutableListOf<Int>()
    val wanted = minOf(count, eligible.size)
    for (k in 0 until wanted) {
        var pos = ((k + 1) * eligible.size / (wanted + 1)).coerceIn(0, eligible.size - 1)
        while (eligible[pos] in picked && pos < eligible.size - 1) pos++
        if (eligible[pos] !in picked) picked += eligible[pos]
    }
    return picked
}

/** Only questions this build can draw and has not answered yet. */
internal fun AdaptiveItemDto.isDrawable(): Boolean {
    val q = question
    if (answered || id.isBlank() || q.id.isBlank() || q.prompt.isBlank() || q.format !in MISTAKE_REVIEW_FORMATS) return false
    return if (q.format == "sentence_builder" || q.format == "listen_builder") q.tokens.size >= 2 else q.options.size in 2..4
}

/** A personal review question standing in front of [LessonUiState.currentCard]. */
data class AdaptiveReviewState(
    val planId: Long,
    val item: AdaptiveItemDto,
    val checking: Boolean = false,
    val selectedIndex: Int? = null,
    val selectedTokens: List<String>? = null,
    /** The server's verdict. Null until it lands. */
    val feedback: AdaptiveAnswerResponseDto? = null,
    /** No connection: kept on the phone and checked before the next plan. */
    val savedOffline: Boolean = false,
)

/** What the learner has done with the card currently on screen. */
sealed interface AnswerState {
    data object Unanswered : AnswerState
    data class Checked(
        val isCorrect: Boolean,
        val explanation: String,
        /**
         * What the learner actually picked or built, as they saw it. Only the
         * AI chat reads it, so a question like "what was my mistake?" is asked
         * about the real answer. Grading and the mistake record never use it.
         */
        val chosen: String = "",
    ) : AnswerState
}

sealed interface LessonOutcome {
    data object InProgress : LessonOutcome

    /** Finished and reported. [duplicate] means the server had it already. */
    data class Completed(
        val correct: Int,
        val graded: Int,
        val duplicate: Boolean,
        /** Mini App parity signals: XP, streak, league and reward chest state. */
        val gamification: CourseGamificationDto,
        /** Exact weekly leaderboard positions around this completion. */
        val rankBefore: Int = 0,
        val rankAfter: Int = 0,
        /** Wall-clock seconds spent in the deck, measured on device only. */
        val elapsedSeconds: Int = 0,
        val learningResult: LessonLearningResult? = null,
        /** Learning Loop result lines (mission, goal, new words), only for this completion. */
        val learningLoop: LearningLoopResult? = null,
        /** The reminder ask that may follow the last scene, as the server decided. */
        val optin: LessonOptinDto? = null,
    ) : LessonOutcome

    /** The free half-preview ran out. Completion is not possible. */
    data object PreviewExhausted : LessonOutcome

    data class Failed(val error: ApiError) : LessonOutcome
}

data class LessonLearningResult(
    val title: String,
    val subtitle: String,
    val review: CourseLearningReviewDto?,
)

/** One row of the rank-up board: the Mini App shows three, centred on you. */
data class LessonRankRow(
    val rank: Int,
    val avatar: String,
    val name: String,
    val xp: Int,
    val isMe: Boolean,
)

/**
 * The rank-up board. [passedName] is the learner the lesson overtook, which is
 * what the headline names — without it the Mini App shows nothing at all.
 */
data class LessonRankBoard(
    val rows: List<LessonRankRow>,
    val passedName: String,
)

data class LessonUiState(
    val isLoading: Boolean = true,
    val lesson: Lesson? = null,
    val cardIndex: Int = 0,
    val answer: AnswerState = AnswerState.Unanswered,
    val correctCount: Int = 0,
    val gradedAnswered: Int = 0,
    /** Consecutive correct answers, matching Mini App Flow.streak. */
    val answerStreak: Int = 0,
    val isSubmitting: Boolean = false,
    val previewCardLimit: Int = 0,
    val completionAllowed: Boolean = false,
    val completionError: String? = null,
    /**
     * Opened from the phone's own copy because the request never reached the
     * server. The cards are the ones already paid for; completing still needs a
     * connection, and fails into the existing retry CTA until it comes back.
     */
    val isStale: Boolean = false,
    val isAudioLoading: Boolean = false,
    val audioError: ApiError? = null,
    val isPronunciationRecording: Boolean = false,
    val isPronunciationScoring: Boolean = false,
    val pronunciationScore: Int? = null,
    val pronunciationError: ApiError? = null,
    /** The last try was not heard clearly: say it again, no verdict. */
    val pronunciationUnclear: Boolean = false,
    /** UIUX-008: the picture deck on screen; null on every other card. */
    val pictureDeck: PictureDeckState? = null,
    val outcome: LessonOutcome = LessonOutcome.InProgress,
    /**
     * The three leaderboard rows the rank-up celebration shows, fetched once
     * after a completion that actually moved the learner up. Null until it
     * arrives, and null forever when it did not: the Mini App shows no board
     * it cannot name either.
     */
    val rankBoard: LessonRankBoard? = null,
    val error: ApiError? = null,
    /**
     * The Mini App's five hearts. A wrong answer costs one and the count is
     * shown in the lesson header. It never ends the lesson — the learner is
     * here to learn, not to lose — but it makes a careless streak visible.
     */
    val hearts: Int = MAX_HEARTS,
    /** Stroke outlines for the character the pencil is showing, if any. */
    val writerChar: WriterTarget? = null,
    /** Which character of [writerChar] the sheet is on; a phrase has several. */
    val writerIndex: Int = 0,
    val writerStrokes: CharacterStrokes? = null,
    val isWriterLoading: Boolean = false,
    /**
     * A personal review shown before [currentCard]. It has its own answer and
     * verdict; nothing above (index, score, hearts, streak) changes for it.
     */
    val adaptive: AdaptiveReviewState? = null,
    /**
     * A Learning Loop scene or mission shown before [currentCard] (task 3.4).
     * Like [adaptive] it has its own answer and Continue and moves nothing above.
     */
    val learningLoop: LearningLoopCardState? = null,
    /** The run of correct answers and what it shows; null without the shared card shell. */
    val rhythm: LessonRhythm? = null,
    /** The Panda card in the middle of the lesson, before the next card. */
    val halfCard: Boolean = false,
    /**
     * A character to draw in the place of [currentCard], or, the second time,
     * in front of it. Never graded: nothing above changes for it.
     */
    val writing: LessonWritingState? = null,
    /** A word to type instead of the current card; the screen counts the tries. */
    val typing: TypingTask? = null,
    /** The current listening card is answered with these blocks. */
    val blocks: BlocksTask? = null,
) {
    val cards: List<LessonCard> get() = lesson?.cards.orEmpty()
    val currentCard: LessonCard? get() = cards.getOrNull(cardIndex)
    val totalCards: Int get() = cards.size

    /** The bar tracks official completion. The counter shows the current study group. */
    val studyCounter: String
        get() {
            val total = totalCards.coerceAtLeast(1)
            val index = cardIndex.coerceIn(0, total - 1)
            val boundaries = lesson?.segmentStarts.orEmpty()
            if (boundaries.isEmpty() || isStale) return "${index + 1} / $total"
            val group = boundaries.count { it <= index }
            val start = boundaries.getOrNull(group - 1) ?: 0
            val end = boundaries.getOrNull(group) ?: total
            return "${group + 1}/${boundaries.size + 1} · ${index - start + 1}/${end - start}"
        }

    /** 0..1, for the progress bar. */
    val progress: Float
        get() = if (totalCards == 0) 0f else cardIndex.toFloat() / totalCards

    val isAnswered: Boolean get() = answer is AnswerState.Checked

    /**
     * The Mini App's `.fstage` label — which part of the lesson this card
     * belongs to. Cards are flattened for the flow, so the section is found by
     * counting rather than stored on the card.
     */
    val currentSectionTitle: String
        get() {
            var start = 0
            for (section in lesson?.sections.orEmpty()) {
                val end = start + section.cards.size
                if (cardIndex < end) return section.title
                start = end
            }
            return ""
        }

    /**
     * The character the pencil offers on this card, mirroring the Mini App's
     * `setWriteBtn`: the word being taught, the phrase being said, or the
     * sentence being heard. Cards that teach no single character show none.
     */
    val writeTarget: WriterTarget?
        get() = when (val card = currentCard) {
            is NewWordCard -> WriterTarget(card.hanzi, card.pinyin, card.meaning)
            is PronunciationCard -> WriterTarget(card.phrase, card.pinyin, card.translation)
            is ChoiceCard -> card.audioText
                ?.takeIf { it.isNotBlank() && card.kind == ChoiceKind.LISTENING }
                ?.let { WriterTarget(it, card.audioPinyin.orEmpty(), "") }

            else -> null
        }

    companion object {
        const val MAX_HEARTS = 5
    }
}

/** What the writing sheet is about to show. */
data class WriterTarget(
    val hanzi: String,
    val pinyin: String,
    val meaning: String,
) {
    /**
     * The characters the sheet can write, in order.
     *
     * Punctuation and spaces are dropped: they have no stroke data, and a
     * page that says «3 / 8» where two of the eight cannot be drawn is
     * counting things it will not show.
     */
    val characters: List<String>
        get() = hanzi.filter { it.isHanzi() }.map { it.toString() }
}

/** CJK ideographs, the range hanzi-writer has data for. */
private fun Char.isHanzi(): Boolean = code in 0x3400..0x9FFF || code in 0xF900..0xFAFF

/** Small seam that keeps the microphone flow independently testable. */
interface PronunciationScorer {
    suspend fun score(
        target: String,
        targetPinyin: String,
        language: String,
        level: String,
        audioDataUrl: String,
    ): ApiResult<VoicePronounceResponse>
}

/**
 * Runs one mini-lesson.
 *
 * Grading happens locally so feedback is instant, exactly as on the Mini App
 * and the desktop client. It is not the source of truth: only `material_ref`
 * plus the learner's raw selection is reported, and the server rebuilds the
 * question and decides what was actually wrong.
 */
class LessonViewModel(
    private val repository: CourseRepository,
    private val audioPlayer: LessonAudioPlayer,
    /**
     * Only the rank-up board needs it, and only after a completion that moved
     * the learner up. Absent in tests, where no board is asserted.
     */
    private val featureRepository: FeatureRepository? = null,
    private val pronunciationScorer: PronunciationScorer? = null,
    /** Records pronunciation cards; absent only in unit tests that do not speak. */
    private val voiceRecorder: VoiceRecorder? = null,
    private val level: String,
    private val lessonOrder: Int,
    private val language: AppLanguage,
    /** Set when an ad opened this premium lesson; the server re-checks it. */
    private val accessRef: String = "",
    /** Absent in tests, where there is no device storage to resume from. */
    private val resumeStore: LessonResumeStore? = null,
    /** In-lesson personal review; absent where it is not wired (tests, previews). */
    private val adaptiveRepository: AdaptiveLessonRepository? = null,
    /** Learning Loop receipts (3.4); absent where it is not wired, which keeps the base lesson. */
    private val learningLoopRepository: LearningLoopRepository? = null,
    /** The 45 s start bound; injected only by tests that move the clock. */
    learningLoopLease: LearningLoopLease? = null,
    /**
     * A new id is created only when [beginAttempt] receives a new launch key.
     * Completion retries inside that attempt keep the same id. Trailing, so a
     * lambda argument cannot land on another parameter by accident.
     */
    private val eventIdFactory: () -> String = CourseRepository::newEventId,
) : ViewModel() {

    private val _state = MutableStateFlow(LessonUiState())
    val state: StateFlow<LessonUiState> = _state.asStateFlow()

    private val mistakes = mutableListOf<CourseMistakeDto>()
    private val n1FailedCheckIndices = mutableSetOf<Int>()
    private var n1CheckHistoryKnown = true
    private var activeAttemptKey: String? = null
    private var eventId: String = ""
    private var loadGeneration: Long = 0
    /** Set when the deck loads; the completion screen reports how long it took. */
    private var startedAtMs: Long = 0
    /** What this attempt's rhythm starts from, and when its card appeared. */
    private var rhythmStart: RhythmStart? = null
    private var noPinyinKeyboard = false
    private var cardShownAtMs: Long = 0

    private fun elapsedSeconds(): Int {
        if (startedAtMs <= 0L) return 0
        val seconds = (android.os.SystemClock.elapsedRealtime() - startedAtMs) / 1000L
        // A resumed lesson can span hours of idle time; keep the tile believable.
        return seconds.coerceIn(0L, 3600L).toInt()
    }
    private var audioJob: Job? = null
    private var pronunciationJob: Job? = null
    /** The picture deck's reveal/leave timers. */
    private var pictureJob: Job? = null
    /** The stroke the drawing card writes for the learner. */
    private var writingJob: Job? = null
    private var writingLater: WritingLater? = null

    /** Planned personal reviews by the card index they stand in front of. */
    private val adaptivePending = sortedMapOf<Int, AdaptiveItemDto>()
    private var adaptivePlanId: Long = 0
    private var resumeSnapshot: LessonSnapshot? = null

    /* Learning Loop (3.4): at most one item, after its anchor card. */
    private val loopLease = learningLoopLease ?: LearningLoopLease()
    private var loopItem: LearningLoopPlanItem? = null
    private var loopAnchor = -1
    private var loopTicket: LearningLoopLease.Ticket? = null
    private var loopReceipt: LoopReceiptDto? = null
    /** Shown, refused or lost: never offered again in this attempt. */
    private var loopDone = false
    /** Bumped on every reset, so a late answer never lands on a newer item. */
    private var loopToken = 0L
    private var loopStarted: Deferred<Boolean>? = null
    /** The anchor was the last card: Continue finishes the lesson. */
    private var loopFinishAfter = false
    /*
     * The common probe (4.1), the same in both arms, after its teaching card.
     * A treatment placed after it is asked for only once the probe has
     * started: the server keeps one unstarted item per learner, and the lease
     * holds one pending request.
     */
    private var probeItem: LearningLoopPlanItem? = null
    private var probeAnchor = -1
    private var probeTicket: LearningLoopLease.Ticket? = null
    private var probeReceipt: LoopReceiptDto? = null
    private var probeDone = false
    private var loopAfterProbe = false
    private val loopVoice = mutableMapOf<String, Deferred<ByteArray?>>()
    /** Role clips the server voiced; a requested role line missing here was the plain voice. */
    private val loopVoiceRole = mutableSetOf<String>()
    private var loopAudioJob: Job? = null
    /** The receipt the server has started; exit/audio facts are only about such a card. */
    private var loopStartedReceipt: String? = null
    private val loopObserved = mutableSetOf<String>()

    /** The stroke fetch for the character the writing sheet is on. */
    private var writerJob: Job? = null

    /**
     * Starts exactly one clean attempt for a UI launch.
     *
     * The ViewModel can survive after the lesson composable leaves the screen;
     * the opaque launch key prevents an old outcome/event id from resurfacing
     * when the same lesson is opened again.
     */
    fun beginAttempt(attemptKey: String, rhythm: RhythmStart? = null) {
        if (attemptKey.isBlank() || activeAttemptKey == attemptKey) return
        stopAudio()
        stopPronunciation()
        stopPicture()
        activeAttemptKey = attemptKey
        rhythmStart = rhythm
        noPinyinKeyboard = rhythm?.noPinyinKeyboard == true
        eventId = eventIdFactory()
        mistakes.clear()
        n1FailedCheckIndices.clear()
        n1CheckHistoryKnown = true
        resetAdaptive()
        resetLearningLoop()
        resetWriting()
        resumeSnapshot = null
        _state.value = LessonUiState()
        load()
    }

    /** Invalidates pending work and playback when the lesson leaves the screen. */
    fun endAttempt(attemptKey: String) {
        if (activeAttemptKey != attemptKey) return
        activeAttemptKey = null
        loadGeneration++
        resetAdaptive()
        observeLoopExit(send = true)
        resetLearningLoop()
        resetWriting()
        resumeSnapshot = null
        stopAudio()
        stopPronunciation()
        stopPicture()
        _state.update { it.copy(isAudioLoading = false, audioError = null) }
    }

    fun load() {
        if (activeAttemptKey == null) return
        val generation = ++loadGeneration
        startedAtMs = android.os.SystemClock.elapsedRealtime()
        _state.update { it.copy(isLoading = true, error = null) }
        viewModelScope.launch {
            when (val result = repository.lesson(level, lessonOrder, language, accessRef)) {
                is ApiResult.Success -> if (generation == loadGeneration) {
                    val snapshot = result.value
                    // Come back to the card the learner left on, never past the
                    // end: a saved index equal to the deck length would open on
                    // nothing at all.
                    val savedPoint = resumeStore?.lessonResumePoint(level, lessonOrder)
                        ?: LessonResumePoint(0)
                    val saved = snapshot.resumeIndex(savedPoint)
                    resumeSnapshot = snapshot
                    val cards = snapshot.lesson.cards.size
                    val exitStart = snapshot.lesson.sections.takeWhile { it.purpose != "learning_exit_check" }
                        .sumOf { it.cards.size }
                    // Resume currently stores an index, not earlier answers.
                    // If the learner already answered an exit question before
                    // an interruption, the previous error history is unknown.
                    // Showing all alternate examples is safer than silently
                    // skipping the one that was missed.
                    n1CheckHistoryKnown = saved <= exitStart
                    n1FailedCheckIndices.clear()
                    val startIndex = saved.coerceIn(0, (cards - 1).coerceAtLeast(0))
                    val rhythm = rhythmStart?.let { LessonRhythm.start(it, cards, startIndex, snapshot.completionAllowed) }
                    cardShownAtMs = android.os.SystemClock.elapsedRealtime()
                    resetWriting()
                    _state.value = LessonUiState(
                        isLoading = false,
                        lesson = snapshot.lesson,
                        cardIndex = startIndex,
                        pictureDeck = deckFor(snapshot.lesson.cards.getOrNull(startIndex)),
                        previewCardLimit = snapshot.previewCardLimit,
                        completionAllowed = snapshot.completionAllowed,
                        completionError = snapshot.completionError,
                        isStale = snapshot.isStale,
                        rhythm = rhythm,
                        answerStreak = rhythm?.run ?: 0,
                    ).standIn(startIndex)
                    loadAdaptive(generation)
                    loadLearningLoop()
                }

                is ApiResult.Failure -> if (generation == loadGeneration) {
                    _state.update {
                        it.copy(isLoading = false, error = result.error)
                    }
                }
            }
        }
    }

    /** The server-owned card index at which a free preview stops. */
    private fun previewStopIndex(): Int = _state.value.previewCardLimit
        .coerceIn(1, _state.value.totalCards.coerceAtLeast(1))

    fun answerChoice(card: ChoiceCard, selectedIndex: Int) {
        if (_state.value.isAnswered) return
        val correct = card.isCorrect(selectedIndex)
        if (!correct) {
            addMistake(CourseMistakeDto(
                materialRef = card.materialRef,
                selectedIndex = selectedIndex,
            ))
        }
        record(correct, card.explanation, chosen = card.options.getOrNull(selectedIndex).orEmpty())
    }

    fun answerBuilder(card: LessonCard, built: List<String>) {
        if (_state.value.isAnswered) return
        val (correct, explanation) = when (card) {
            is SentenceBuilderCard -> card.isCorrect(built) to card.explanation
            is ReverseBuilderCard -> card.isCorrect(built) to card.explanation
            else -> return
        }
        if (!correct) {
            addMistake(CourseMistakeDto(
                materialRef = card.materialRef,
                selectedTokens = built,
            ))
        }
        record(correct, explanation, chosen = built.joinToString(" "))
    }

    /**
     * Every pair has been matched, which is the only way this card ends — and
     * the Mini App's `cardMatch` counts that as right. A mismatched pick along
     * the way is only a nudge there: no heart, no mistake, no «Noto'g'ri». It
     * used to be all three here, so one stray tap failed a fully matched grid.
     */
    fun answerMatchPairs(card: MatchPairsCard) {
        if (_state.value.isAnswered) return
        record(correct = true, explanation = card.explanation)
    }

    /** New word, grammar and unsupported cards just advance. */
    fun acknowledge() {
        if (_state.value.isAnswered) return
        advance()
    }

    /** Records and scores the phrase shown by the current pronunciation card. */
    fun speakPronunciation() {
        val current = _state.value
        val card = current.currentCard as? PronunciationCard ?: return
        if (current.isAnswered || current.isPronunciationRecording || current.isPronunciationScoring) return
        val recorder = voiceRecorder ?: run {
            _state.update { it.copy(pronunciationError = ApiError.Unknown) }
            return
        }
        val scorer = pronunciationScorer
        if (scorer == null && featureRepository == null) {
            _state.update { it.copy(pronunciationError = ApiError.Unknown) }
            return
        }

        stopAudio()
        runCatching { recorder.start() }.onFailure {
            _state.update { it.copy(pronunciationError = ApiError.Unknown) }
            return
        }
        _state.update {
            it.copy(
                isAudioLoading = false,
                audioError = null,
                isPronunciationRecording = true,
                pronunciationScore = null,
                pronunciationError = null,
                pronunciationUnclear = false,
            )
        }
        val attemptKey = activeAttemptKey ?: run {
            recorder.cancel()
            return
        }
        val cardIndex = current.cardIndex
        pronunciationJob = viewModelScope.launch {
            delay(PRONUNCIATION_WINDOW_MILLIS)
            val recording = runCatching { recorder.stop() }.getOrElse {
                if (activeAttemptKey == attemptKey) _state.update {
                    it.copy(isPronunciationRecording = false, pronunciationError = ApiError.Unknown)
                }
                return@launch
            }
            if (activeAttemptKey != attemptKey || _state.value.cardIndex != cardIndex) return@launch
            _state.update { it.copy(isPronunciationRecording = false, isPronunciationScoring = true) }
            when (
                val result = scorer?.score(
                    card.phrase,
                    card.pinyin,
                    language.backendCode,
                    level,
                    recording.dataUrl,
                ) ?: featureRepository!!.scorePronunciation(
                    target = card.phrase,
                    targetPinyin = card.pinyin,
                    language = language.backendCode,
                    level = level,
                    audioDataUrl = recording.dataUrl,
                )
            ) {
                is ApiResult.Success -> if (activeAttemptKey == attemptKey && _state.value.cardIndex == cardIndex && result.value.unclear) {
                    // Nothing was heard clearly: no verdict, the microphone stays open.
                    _state.update {
                        it.copy(isPronunciationScoring = false, pronunciationUnclear = true)
                    }
                } else if (activeAttemptKey == attemptKey && _state.value.cardIndex == cardIndex) {
                    val score = result.value.score
                    val passed = result.value.ok && score >= PRONUNCIATION_PASS_SCORE
                    val detail = result.value.heard.ifBlank { result.value.message }
                    _state.update {
                        it.copy(
                            isPronunciationScoring = false,
                            pronunciationScore = score,
                            pronunciationError = null,
                            // Pronunciation cards remain ungraded/skippable, but
                            // feedback now owns the Next button after a real try.
                            answer = AnswerState.Checked(
                                isCorrect = passed,
                                explanation = listOf("$score%", detail)
                                    .filter { text -> text.isNotBlank() }
                                    .joinToString(" · "),
                            ),
                        )
                    }
                }

                is ApiResult.Failure -> if (activeAttemptKey == attemptKey && _state.value.cardIndex == cardIndex) {
                    _state.update {
                        it.copy(isPronunciationScoring = false, pronunciationError = result.error)
                    }
                }
            }
        }
    }

    /** "I cannot speak now" skips safely without leaving the recorder open. */
    fun skipPronunciation() {
        if (_state.value.currentCard !is PronunciationCard) return
        advance()
    }

    // ---------------------------------------------------------------- UIUX-008
    // Picture deck. The lesson index stays on the deck card until the deck is
    // empty; hearts, accuracy, streak, mistakes and XP never move here.

    private fun deckFor(card: LessonCard?): PictureDeckState? =
        (card as? PictureReviewCard)?.takeIf { it.words.isNotEmpty() }
            ?.let { PictureDeckState(order = it.words.indices.toList()) }

    private inline fun updateDeck(crossinline change: (PictureDeckState) -> PictureDeckState) {
        _state.update { state -> state.pictureDeck?.let { state.copy(pictureDeck = change(it)) } ?: state }
    }

    private fun stopPicture() {
        pictureJob?.cancel()
        pictureJob = null
    }

    /** Records the front picture's word and lets the server score it. */
    fun speakPicture() {
        val current = _state.value
        val card = current.currentCard as? PictureReviewCard ?: return
        val deck = current.pictureDeck ?: return
        if (deck.phase != PicturePhase.Ask || current.adaptive != null) return
        val front = deck.front ?: return
        val word = card.words.getOrNull(front) ?: return
        val recorder = voiceRecorder
        if (recorder == null || (pronunciationScorer == null && featureRepository == null)) {
            updateDeck { it.copy(error = ApiError.Unknown) }
            return
        }
        stopAudio()
        runCatching { recorder.start() }.onFailure {
            updateDeck { it.copy(error = ApiError.Unknown) }
            return
        }
        val attemptKey = activeAttemptKey ?: run {
            recorder.cancel()
            return
        }
        val cardIndex = current.cardIndex
        val moves = deck.moves
        fun stillHere(): Boolean {
            val now = _state.value
            val nowDeck = now.pictureDeck ?: return false
            return activeAttemptKey == attemptKey && now.cardIndex == cardIndex &&
                nowDeck.moves == moves && nowDeck.front == front
        }
        updateDeck { it.copy(phase = PicturePhase.Recording, unclear = false, error = null) }
        pronunciationJob = viewModelScope.launch {
            delay(PRONUNCIATION_WINDOW_MILLIS)
            val recording = runCatching { recorder.stop() }.getOrElse {
                if (stillHere()) updateDeck { it.copy(phase = PicturePhase.Ask, error = ApiError.Unknown) }
                return@launch
            }
            if (!stillHere()) return@launch
            updateDeck { it.copy(phase = PicturePhase.Scoring) }
            val result = scorePronunciation(word.hanzi, word.pinyin, recording.dataUrl)
            if (!stillHere()) return@launch
            when (result) {
                is ApiResult.Success -> {
                    val response = result.value
                    if (response.unclear) {
                        updateDeck { it.copy(phase = PicturePhase.Ask, unclear = true) }
                    } else {
                        val passed = response.ok && response.score >= PRONUNCIATION_PASS_SCORE
                        updateDeck { it.copy(phase = PicturePhase.Reveal(passed)) }
                        stopPicture()
                        pictureJob = viewModelScope.launch {
                            delay(if (passed) PICTURE_PASS_HOLD_MILLIS else PICTURE_WRONG_HOLD_MILLIS)
                            continuePicture()
                        }
                    }
                }

                is ApiResult.Failure -> if (result.error.isPronounceLimit()) {
                    // The day's allowance is spent: the deck ends and the
                    // existing limit message stays under the next card.
                    stopPicture()
                    advance()
                    _state.update { it.copy(pronunciationError = result.error) }
                } else {
                    updateDeck { it.copy(phase = PicturePhase.Ask, error = result.error) }
                }
            }
        }
    }

    /** A tap on a revealed card, or the reveal timer: the card moves on. */
    fun continuePicture() {
        val phase = _state.value.pictureDeck?.phase as? PicturePhase.Reveal ?: return
        leavePicture(if (phase.passed) PictureOutcome.PASS else PictureOutcome.WRONG)
    }

    /** Skips only the front card; it is not counted as right. */
    fun skipPicture() {
        val deck = _state.value.pictureDeck ?: return
        when (deck.phase) {
            is PicturePhase.Reveal -> continuePicture()
            PicturePhase.Ask -> leavePicture(PictureOutcome.SKIP)
            PicturePhase.Recording, PicturePhase.Scoring -> {
                stopPronunciation()
                leavePicture(PictureOutcome.SKIP)
            }
            is PicturePhase.Leaving -> Unit
        }
    }

    private fun leavePicture(outcome: PictureOutcome) {
        val cardIndex = _state.value.cardIndex
        stopPicture()
        updateDeck { it.copy(phase = PicturePhase.Leaving(outcome), unclear = false, error = null) }
        pictureJob = viewModelScope.launch {
            delay(PICTURE_LEAVE_MILLIS)
            if (_state.value.cardIndex != cardIndex) return@launch
            val deck = _state.value.pictureDeck ?: return@launch
            val next = deck.after(outcome)
            if (next.order.isEmpty()) {
                pictureJob = null
                advance()
            } else {
                _state.update { it.copy(pictureDeck = next) }
            }
        }
    }

    private suspend fun scorePronunciation(
        target: String,
        targetPinyin: String,
        audioDataUrl: String,
    ): ApiResult<VoicePronounceResponse> =
        pronunciationScorer?.score(target, targetPinyin, language.backendCode, level, audioDataUrl)
            ?: featureRepository!!.scorePronunciation(
                target = target,
                targetPinyin = targetPinyin,
                language = language.backendCode,
                level = level,
                audioDataUrl = audioDataUrl,
            )

    /**
     * Opens the writing sheet for [target], on its first character.
     *
     * A listening card's target is the whole sentence that was said, so the
     * sheet is usually asked for several characters at once. It writes them
     * one at a time — the Mini App's `hsk-lugat` page does the same, because
     * a stroke set belongs to one character and a sentence drawn into one
     * box is a sentence drawn on top of itself.
     */
    fun openWriter(target: WriterTarget) {
        writerJob?.cancel()
        _state.update {
            it.copy(
                writerChar = target,
                writerIndex = 0,
                writerStrokes = null,
                isWriterLoading = false,
            )
        }
        showWriterCharacter(0)
    }

    /** Moves the sheet to [index] of the open target and fetches its strokes. */
    fun showWriterCharacter(index: Int) {
        val target = _state.value.writerChar ?: return
        val characters = target.characters
        if (index !in characters.indices) return
        _state.update {
            it.copy(writerIndex = index, writerStrokes = null, isWriterLoading = true)
        }
        writerJob?.cancel()
        writerJob = viewModelScope.launch {
            // Null rather than an empty set: the sheet then shows the plain
            // character instead of an empty writing box.
            val strokes = when (val result = repository.strokes(characters[index])) {
                is ApiResult.Success -> result.value
                is ApiResult.Failure -> null
            }
            _state.update {
                // A tap on the next character while this one was still loading
                // must not have its answer land on the character now showing.
                if (it.writerIndex == index) {
                    it.copy(writerStrokes = strokes, isWriterLoading = false)
                } else {
                    it
                }
            }
        }
    }

    fun closeWriter() {
        writerJob?.cancel()
        writerJob = null
        _state.update {
            it.copy(writerChar = null, writerIndex = 0, writerStrokes = null, isWriterLoading = false)
        }
    }

    /** Keeps the resume point in step with the card on screen. */
    private fun rememberPosition(index: Int) {
        val store = resumeStore ?: return
        val point = resumeSnapshot?.resumePoint(index) ?: return
        viewModelScope.launch { store.setLessonResumePoint(level, lessonOrder, point) }
    }

    private fun record(correct: Boolean, explanation: String, chosen: String = "") {
        // Capture failed objectives by exit-card position on N1 checkpoints.
        // Android reuses its existing card renderers for the alternate bank.
        val current = _state.value
        val lesson = current.lesson
        if (lesson?.level == "nhsk1" && lesson.isCheckpoint) {
            var offset = 0
            for (section in lesson.sections) {
                val end = offset + section.cards.size
                if (current.cardIndex in offset until end) {
                    if (section.purpose == "learning_exit_check") {
                        val check = current.cardIndex - offset
                        if (correct) n1FailedCheckIndices.remove(check) else n1FailedCheckIndices.add(check)
                    }
                    break
                }
                offset = end
            }
        }
        _state.update {
            it.copy(
                answer = AnswerState.Checked(correct, explanation, chosen),
                correctCount = it.correctCount + if (correct) 1 else 0,
                gradedAnswered = it.gradedAnswered + 1,
                answerStreak = if (correct) it.answerStreak + 1 else 0,
                rhythm = it.rhythm?.answer(correct),
                hearts = if (correct) it.hearts else (it.hearts - 1).coerceAtLeast(0),
            )
        }
    }

    /** Moves past the feedback bar to the next card, or finishes the lesson. */
    fun advance() {
        // The review's own Continue clears it; nothing advances behind it.
        if (_state.value.adaptive != null || _state.value.learningLoop != null || _state.value.halfCard || _state.value.writing != null || _state.value.typing != null) return
        moveOn()
    }

    private fun moveOn() {
        stopPronunciation()
        stopPicture()
        val current = _state.value
        if (current.rhythm?.halfDue(current.cardIndex + 1, current.totalCards) == true) {
            _state.update { it.copy(rhythm = it.rhythm?.copy(half = 0), halfCard = true) }
            return
        }
        val next = nextCardIndex(current)

        if (!current.completionAllowed && next >= previewStopIndex()) {
            // The preview stops mid-lesson and cannot complete it. The server
            // would reject the completion anyway; not sending it keeps the
            // attempt clean.
            _state.update {
                it.copy(
                    answer = AnswerState.Unanswered,
                    outcome = LessonOutcome.PreviewExhausted,
                )
            }
            return
        }

        // Learning Loop: the item after its anchor comes first; a personal
        // review planned for the same place waits for its Continue.
        val loop = showLearningLoop(next)
        if (next >= current.totalCards) {
            if (loop != null) {
                loopFinishAfter = true
                _state.update { it.copy(answer = AnswerState.Unanswered, learningLoop = loop, halfCard = false) }
                return
            }
            if (current.halfCard) _state.update { it.copy(halfCard = false) }
            finish()
            return
        }

        rememberPosition(next)
        val shownAt = android.os.SystemClock.elapsedRealtime()
        val spent = (shownAt - cardShownAtMs) / 1000f
        cardShownAtMs = shownAt
        val again = if (loop == null) takeWriting(next) else null
        val review = if (loop == null && again == null) takeAdaptive(next) else null
        _state.update {
            it.copy(
                cardIndex = next,
                answer = AnswerState.Unanswered,
                audioError = null,
                pronunciationScore = null,
                pronunciationError = null,
                pronunciationUnclear = false,
                pictureDeck = deckFor(current.cards.getOrNull(next)),
                adaptive = review,
                learningLoop = loop,
                halfCard = false,
                rhythm = it.rhythm?.spent(spent)?.copy(cue = null),
            ).let { shown -> if (again != null) shown.copy(writing = again, typing = null, blocks = null) else shown.standIn(next) }
        }
        prepareLearningLoop()
    }

    // ------------------------------------------ cards to draw, type, assemble
    // openspec/changes/course-lesson-formats. The card each stands in for stays
    // in the deck, so the lesson's length, refs and resume do not move.

    /** What stands in for the card at [index]: only in the shared card shell, where the rhythm lives too. */
    private fun LessonUiState.standIn(index: Int): LessonUiState {
        val task = if (rhythmStart == null) null else lesson?.cards?.getOrNull(index)?.let { lesson.writing[it.materialRef] }
        return copy(
            writing = (task as? WritingTask)?.let { LessonWritingState(it) },
            typing = (task as? TypingTask)?.takeUnless { noPinyinKeyboard },
            blocks = task as? BlocksTask,
        )
    }

    /** "I have no pinyin keyboard": the ordinary card takes its place back, for the whole lesson. */
    fun skipTyping() {
        if (_state.value.typing == null) return
        noPinyinKeyboard = true
        stopAudio()
        _state.update { it.copy(isAudioLoading = false, audioError = null, typing = null) }
    }

    fun continueTyping() {
        if (_state.value.typing == null) return
        stopAudio()
        moveOn()
    }

    /** The phrase of a listening card put together from syllables; a wrong one is that card's mistake. */
    fun answerBlocks(built: List<String>) {
        val current = _state.value
        val task = current.blocks ?: return
        val card = current.currentCard as? ChoiceCard ?: return
        if (current.isAnswered) return
        val correct = built == task.answer
        if (!correct) addMistake(CourseMistakeDto(materialRef = card.materialRef, selectedTokens = built))
        record(correct, card.explanation, chosen = built.joinToString(""))
    }

    private fun takeWriting(index: Int): LessonWritingState? =
        writingLater?.takeIf { index >= it.at }?.let {
            writingLater = null
            LessonWritingState(it.task, again = true)
        }

    private fun resetWriting() {
        writingJob?.cancel()
        writingJob = null
        writingLater = null
    }

    /** One stroke of the finger; the third wrong one is drawn by the card. */
    fun drawStroke(points: List<Offset>) {
        val before = _state.value.writing ?: return
        val after = before.judge(points)
        if (after === before) return
        _state.update { it.copy(writing = after) }
        if (!after.telling) return
        writingJob = viewModelScope.launch {
            delay(LessonWritingState.REVEAL_MILLIS)
            _state.update { state -> state.copy(writing = state.writing?.told()) }
        }
    }

    /** Not a mistake: the drawing comes back once, a few cards later. */
    fun skipWriting() {
        val current = _state.value
        val writing = current.writing ?: return
        if (writing.done) return
        writingJob?.cancel()
        if (!writing.again) {
            val checksAt = current.lesson?.sections.orEmpty().takeWhile { it.purpose !in ADAPTIVE_STOP_PURPOSES }.sumOf { it.cards.size }
            writingLater = writingReturn(current.cardIndex, current.totalCards, checksAt)?.let { WritingLater(writing.task, it) }
        }
        leaveWriting(writing)
    }

    fun continueWriting() {
        val writing = _state.value.writing ?: return
        if (writing.done) leaveWriting(writing)
    }

    private fun leaveWriting(writing: LessonWritingState) {
        stopAudio()
        if (!writing.again) {
            moveOn()
            return
        }
        // The card behind it has waited; it may be a drawing of its own.
        _state.update { it.copy(isAudioLoading = false, audioError = null).standIn(it.cardIndex) }
    }

    /** Known rechecks and, after "I can't listen now", listening cards are not shown. */
    private fun nextCardIndex(current: LessonUiState): Int {
        var next = current.cardIndex + 1
        while (true) {
            val from = next
            next = nextN1PilotCardIndex(current.lesson, next, n1FailedCheckIndices, n1CheckHistoryKnown)
            while (current.rhythm?.mute == true && current.cards.getOrNull(next).isListening) next++
            if (next == from) return next
        }
    }

    /** Switched off in the settings, the middle card does not come in this lesson either. */
    fun setHalfCard(on: Boolean) {
        if (!on) _state.update { it.copy(rhythm = it.rhythm?.copy(half = 0)) }
    }

    /** The middle card's own Continue. */
    fun continueHalf() {
        // One step: the answered card behind it must not come back for a frame.
        if (_state.value.halfCard) moveOn()
    }

    /** "I can't listen now": not a mistake, and only for this lesson. */
    fun skipListening() {
        val current = _state.value
        if (current.isAnswered || current.rhythm == null || !current.currentCard.isListening) return
        stopAudio()
        _state.update { it.copy(isAudioLoading = false, audioError = null, rhythm = it.rhythm?.copy(mute = true)) }
        advance()
    }

    /**
     * Asks for this lesson's personal reviews. Any failure means none: the
     * lesson is already on screen and never waits for this. A free preview
     * or a deck opened from the phone's own copy gets none either.
     */
    private fun loadAdaptive(generation: Long) {
        resetAdaptive()
        val repo = adaptiveRepository ?: return
        val current = _state.value
        val lesson = current.lesson ?: return
        if (!current.completionAllowed || current.isStale) return
        val attemptKey = activeAttemptKey ?: return
        viewModelScope.launch {
            val plan = repo.plan(lesson.level.ifBlank { level }, lessonOrder, language.backendCode) ?: return@launch
            if (generation != loadGeneration || activeAttemptKey != attemptKey) return@launch
            placeAdaptive(plan)
        }
    }

    private fun placeAdaptive(plan: AdaptivePlanDto) {
        val state = _state.value
        val lesson = state.lesson ?: return
        // A plan for another lesson (the request outlived a reopen) is not this deck's.
        if (plan.lessonOrder != 0 && plan.lessonOrder != lessonOrder) return
        val items = plan.items.filter { it.isDrawable() }
        adaptivePending.clear()
        adaptivePlanId = plan.id
        adaptiveSlots(adaptiveBoundaries(lesson, state.cardIndex), items.size)
            .forEachIndexed { k, boundary -> adaptivePending[boundary] = items[k] }
    }

    /** The earliest planned review at or before [index]; a skipped boundary keeps its question. */
    private fun takeAdaptive(index: Int): AdaptiveReviewState? {
        if (adaptiveRepository == null || adaptivePlanId <= 0) return null
        val boundary = adaptivePending.keys.firstOrNull { it <= index } ?: return null
        val item = adaptivePending.remove(boundary) ?: return null
        return AdaptiveReviewState(planId = adaptivePlanId, item = item)
    }

    private fun resetAdaptive() {
        adaptivePending.clear()
        adaptivePlanId = 0
    }

    /**
     * Grades the review answer. When the question carries its key (NXT-001
     * 3.7), the phone applies the server's rule and shows the verdict at once;
     * the answer is recorded in the background, and a failed recording waits
     * in the outbox. The server re-grades it and its verdict alone counts for
     * learning state; the feedback already shown is not changed afterwards.
     * Without a key the review waits for the server, as before.
     */
    fun answerAdaptive(selectedIndex: Int? = null, selectedTokens: List<String>? = null) {
        val review = _state.value.adaptive ?: return
        if (review.checking || review.feedback != null || review.savedOffline) return
        if ((selectedIndex == null) == (selectedTokens == null)) return
        val repo = adaptiveRepository ?: return
        val attemptKey = activeAttemptKey ?: return
        val local = LocalGrading.grade(review.item.question, selectedIndex, selectedTokens)
        if (local != null) {
            val feedback = AdaptiveAnswerResponseDto(
                ok = true,
                itemId = review.item.id,
                correct = local.correct,
                correctIndex = local.correctIndex.takeIf { it >= 0 },
                selectedIndex = selectedIndex,
                correctAnswer = local.correctAnswer,
                explanation = local.explanation,
            )
            _state.update {
                it.copy(adaptive = review.copy(selectedIndex = selectedIndex, selectedTokens = selectedTokens, feedback = feedback))
            }
            viewModelScope.launch {
                repo.answer(review.planId, review.item.id, selectedIndex, selectedTokens, localCorrect = local.correct)
            }
            return
        }
        _state.update {
            it.copy(adaptive = review.copy(checking = true, selectedIndex = selectedIndex, selectedTokens = selectedTokens))
        }
        viewModelScope.launch {
            val outcome = repo.answer(review.planId, review.item.id, selectedIndex, selectedTokens)
            if (activeAttemptKey != attemptKey) return@launch
            _state.update { current ->
                val shown = current.adaptive
                if (shown == null || shown.item.id != review.item.id) return@update current
                when (outcome) {
                    is AdaptiveAnswerOutcome.Verified -> current.copy(
                        adaptive = shown.copy(checking = false, feedback = outcome.response),
                    )
                    AdaptiveAnswerOutcome.Saved -> current.copy(adaptive = shown.copy(checking = false, savedOffline = true))
                    // A refused answer (stale plan, feature switched off) never stops the lesson.
                    AdaptiveAnswerOutcome.Rejected -> current.copy(adaptive = null)
                }
            }
        }
    }

    /** Leaves the review; the base card it stood in front of comes up unchanged. */
    fun continueAdaptive() {
        val review = _state.value.adaptive ?: return
        if (review.checking) return
        _state.update { it.copy(adaptive = null) }
    }


    /* ---------- Learning Loop (task 3.4) ---------- */

    /**
     * Takes this lesson's one scene or mission from the server plan. The
     * receipt is asked for only once its anchor card is on screen. A free
     * preview, a deck from the phone's own copy, an unsupported language or a
     * resume past the anchor keeps the lesson exactly as planned.
     */
    private fun loadLearningLoop() {
        resetLearningLoop()
        val observer = learningLoopRepository ?: return
        // Facts a closed screen or a dead process left on the phone.
        viewModelScope.launch { observer.flushObservations() }
        val current = _state.value
        val lesson = current.lesson ?: return
        if (!current.completionAllowed || current.isStale) return
        if (language.backendCode !in LOOP_LANGUAGES || eventId.isBlank()) return
        val probe = lesson.learningLoopProbe
        val item = lesson.learningLoop
        fun at(ref: String) = lesson.cards.indexOfFirst { it.materialRef == ref }
        val probeAt = probe?.let { at(it.anchorRef) } ?: -1
        // A resume past the anchor adds nothing.
        val probeOk = probe != null && probeAt >= 0 && probeAt >= current.cardIndex
        val afterProbe = item != null && probe != null && item.anchorRef == probe.ref
        val itemAt = when {
            item == null -> -1
            afterProbe -> probeAt
            else -> at(item.anchorRef)
        }
        val itemOk = item != null && itemAt >= 0 && itemAt >= current.cardIndex && (!afterProbe || probeOk)
        if (!probeOk && !itemOk) return
        loopLease.setContext("$eventId|${lesson.level.ifBlank { level }}|$lessonOrder")
        if (probeOk) {
            probeItem = probe
            probeAnchor = probeAt
        }
        if (itemOk) {
            loopItem = item
            loopAnchor = itemAt
            loopAfterProbe = afterProbe
        }
        prepareLearningLoop()
    }

    /** One receipt at a time, requested while its anchor card is on screen. */
    private fun prepareLearningLoop() {
        val probe = probeItem
        if (probe != null && probeTicket == null && !probeDone && _state.value.cardIndex == probeAnchor) {
            issueProbe(probe)
            return
        }
        if (!loopAfterProbe) issueLearningLoop(atAnchor = true)
    }

    private fun issueProbe(probe: LearningLoopPlanItem) {
        val repo = learningLoopRepository ?: return
        val probeLevel = probe.level
        val probeOrder = probe.lessonOrder
        val ticket = if (probeLevel != null && probeOrder != null) loopLease.begin() else null
        if (ticket == null || probeLevel == null || probeOrder == null) {
            probeDone = true
            return
        }
        val token = loopToken
        probeTicket = ticket
        viewModelScope.launch {
            val receipt = repo.issue(ticket.requestId, probeLevel, probeOrder, language.backendCode, probe.itemId, probe.purpose)
            if (token != loopToken || probeTicket !== ticket) return@launch
            val bound = loopLease.bind(ticket, receipt)
            if (bound != null && bound.isDrawableFor(probe.family, probe.purpose)) {
                probeReceipt = bound
            } else {
                if (bound != null) observeLoop(bound.id, probe.purpose, OBSERVE_FALLBACK, "render_failed")
                // Not delivered: the treatment after it keeps its own place.
                loopLease.invalidate()
                probeDone = true
                if (loopAfterProbe) issueLearningLoop(atAnchor = false)
            }
        }
    }

    /**
     * The scene or mission receipt. [atAnchor]: asked for while its anchor
     * card is on screen; otherwise it follows the probe, which has started
     * or was not delivered.
     */
    private fun issueLearningLoop(atAnchor: Boolean) {
        val repo = learningLoopRepository ?: return
        val item = loopItem ?: return
        val state = _state.value
        if (loopTicket != null || loopDone || atAnchor && state.cardIndex != loopAnchor) return
        // The lease clock starts here, before the request is sent.
        val ticket = loopLease.begin() ?: return
        val token = loopToken
        loopTicket = ticket
        val lessonLevel = state.lesson?.level?.ifBlank { level } ?: level
        viewModelScope.launch {
            val receipt = repo.issue(ticket.requestId, lessonLevel, lessonOrder, language.backendCode, item.itemId, item.purpose)
            if (token != loopToken || loopTicket !== ticket) return@launch
            val bound = loopLease.bind(ticket, receipt)
            if (bound != null && bound.isDrawableFor(item.family, item.purpose)) {
                loopReceipt = bound
                warmLoopVoice(bound, bound.presentation?.turns.orEmpty().take(LearningLoopCardState.MAX_TURNS)
                    .mapIndexed { k, turn -> LoopLine(turn, LOOP_PART_TURN, k) }.reversed())
            } else {
                if (bound != null) observeLoop(bound.id, item.purpose, OBSERVE_FALLBACK, "render_failed")
                loopLease.invalidate()
                loopDone = true
            }
        }
    }

    /**
     * The item, if leaving the anchor card may show it now. The lease is
     * checked immediately before the first display: a late or foreign receipt
     * is never shown, and the item is not offered again.
     */
    private fun showLearningLoop(next: Int): LearningLoopCardState? = showProbe(next) ?: showLoopItem(next)

    /** The common probe; once it has started, the treatment after it is asked for. */
    private fun showProbe(next: Int): LearningLoopCardState? {
        val probe = probeItem ?: return null
        val repo = learningLoopRepository ?: return null
        if (probeDone || probeAnchor < 0 || next <= probeAnchor) return null
        probeDone = true
        val receipt = probeReceipt
        val ticket = probeTicket
        if (receipt == null || ticket == null || !loopLease.start(ticket, receipt.id)) {
            if (receipt != null) observeLoop(receipt.id, probe.purpose, OBSERVE_FALLBACK, "start_expired")
            loopLease.invalidate()
            return null
        }
        val token = loopToken
        val sessionId = eventId
        loopStarted = viewModelScope.async {
            val started = repo.start(receipt.id, probe.purpose)
            if (started) loopStartedReceipt = receipt.id
            else observeLoop(receipt.id, probe.purpose, OBSERVE_FALLBACK, "start_failed")
            if (started && token == loopToken) {
                viewModelScope.launch { repo.shown(receipt.id, probe.purpose, sessionId) }
                if (loopAfterProbe) issueLearningLoop(atAnchor = false)
            }
            started
        }
        return LearningLoopCardState(receipt = receipt, family = probe.family, purpose = probe.purpose)
    }

    private fun showLoopItem(next: Int): LearningLoopCardState? {
        val item = loopItem ?: return null
        val repo = learningLoopRepository ?: return null
        if (loopDone || loopAnchor < 0 || next <= loopAnchor) return null
        loopDone = true
        val receipt = loopReceipt
        val ticket = loopTicket
        if (receipt == null || ticket == null || !loopLease.start(ticket, receipt.id)) {
            if (receipt != null) observeLoop(receipt.id, item.purpose, OBSERVE_FALLBACK, "start_expired")
            loopLease.invalidate()
            return null
        }
        val token = loopToken
        val sessionId = eventId
        loopStarted = viewModelScope.async {
            val started = repo.start(receipt.id, item.purpose)
            if (started) loopStartedReceipt = receipt.id
            else observeLoop(receipt.id, item.purpose, OBSERVE_FALLBACK, "start_failed")
            if (started && token == loopToken) {
                viewModelScope.launch { repo.shown(receipt.id, item.purpose, sessionId) }
            }
            started
        }
        return LearningLoopCardState(receipt = receipt, family = item.family, purpose = item.purpose)
    }

    /**
     * A scene is graded on the phone at once from its exposed key and the
     * server re-grades it; a mission shows a neutral "checking" until the
     * server's verdict. An answer that cannot be checked now is not queued.
     */
    fun answerLearningLoop(selectedIndex: Int? = null, selectedTokens: List<String>? = null) {
        val loop = _state.value.learningLoop ?: return
        if (loop.locked) return
        if ((selectedIndex == null) == (selectedTokens == null)) return
        val repo = learningLoopRepository ?: return
        val token = loopToken
        val receiptId = loop.receipt.id
        val local = loop.localVerdict(selectedIndex, selectedTokens)
        _state.update {
            it.copy(
                learningLoop = loop.copy(
                    selectedIndex = selectedIndex,
                    selectedTokens = selectedTokens,
                    checking = local == null,
                    correct = local?.correct,
                    correctIndex = local?.correctIndex?.takeIf { index -> index >= 0 },
                ),
            )
        }
        val started = loopStarted
        viewModelScope.launch {
            val response = if (started?.await() == true) {
                repo.answer(receiptId, loop.purpose, selectedIndex, selectedTokens)
            } else {
                null
            }
            if (response == null) observeLoop(receiptId, loop.purpose, OBSERVE_FALLBACK, "answer_unavailable")
            if (token != loopToken) return@launch
            _state.update { current ->
                val shown = current.learningLoop?.takeIf { it.receipt.id == receiptId } ?: return@update current
                current.copy(learningLoop = settleLearningLoop(shown, response, local))
            }
            val revealed = _state.value.learningLoop?.takeIf { it.receipt.id == receiptId } ?: return@launch
            warmLoopVoice(revealed.receipt, revealed.continuation.mapIndexed { k, turn ->
                LoopLine(turn, LOOP_PART_CONTINUATION, k)
            } + listOfNotNull(revealed.model?.takeIf { revealed.modelVoiced }?.let { LoopLine(it, LOOP_PART_MODEL, 0) }))
        }
    }

    private fun settleLearningLoop(
        shown: LearningLoopCardState,
        response: LoopAnswerResponseDto?,
        local: LocalVerdict?,
    ): LearningLoopCardState {
        if (response == null) {
            // Not checked this time. A scene keeps the verdict it already
            // showed and fills the gap from its own key.
            return if (local != null) reveal(shown, null, local) else shown.copy(checking = false, unchecked = true)
        }
        val judged = if (local == null) {
            shown.copy(checking = false, correct = response.correct, correctIndex = response.feedback.correctIndex)
        } else {
            shown
        }
        return reveal(judged, response.presentation, local)
    }

    private fun reveal(card: LearningLoopCardState, presentation: LoopRevealDto?, local: LocalVerdict?): LearningLoopCardState {
        val served = presentation?.model?.takeIf { it.zh.isNotBlank() }
        val model = served ?: local?.correctAnswer?.takeIf { it.isNotBlank() }?.let {
            LoopTurnDto(speaker = card.learnerSpeaker, zh = it)
        }
        return card.copy(
            checking = false,
            model = model,
            modelVoiced = served != null,
            continuation = presentation?.continuation.orEmpty()
                .filter { it.zh.isNotBlank() }
                .take(LearningLoopCardState.MAX_CONTINUATION),
        )
    }

    /** Leaves the item; the base card (or a personal review planned there) comes up. */
    fun continueLearningLoop() {
        val loop = _state.value.learningLoop ?: return
        if (!loop.answered || loop.checking) return
        stopLoopAudio()
        // A treatment placed after the probe comes up in the same place.
        val index = _state.value.cardIndex
        val follow = if (loop.isProbe) showLoopItem(if (loopFinishAfter) index + 1 else index) else null
        _state.update { it.copy(learningLoop = follow) }
        if (follow != null) return
        if (loopFinishAfter) {
            loopFinishAfter = false
            finish()
            return
        }
        val review = takeAdaptive(_state.value.cardIndex) ?: return
        _state.update { it.copy(adaptive = review) }
    }

    /**
     * Going to the background or losing the network: an item that has not
     * started yet needs a fresh authenticated request, so it is dropped. One
     * already on screen stays.
     */
    fun interruptLearningLoop() {
        if (_state.value.learningLoop == null) loopLease.invalidate()
    }

    /**
     * Says one line of the item. The partner's voice comes from the receipt
     * (the server picks text and voice); if it is missing the plain voice
     * says it. [automatic] lines wait at most [LOOP_VOICE_LATE_MILLIS] and then
     * stay silent rather than talk over what the learner is doing.
     */
    fun speakLearningLoopLine(part: String, index: Int, automatic: Boolean = false) {
        val loop = _state.value.learningLoop ?: return
        val turn = when (part) {
            LOOP_PART_TURN -> loop.turns.getOrNull(index)
            LOOP_PART_CONTINUATION -> loop.continuation.getOrNull(index)
            LOOP_PART_MODEL -> loop.model
            else -> null
        } ?: return
        val role = part != LOOP_PART_MODEL || loop.modelVoiced
        val line = LoopLine(turn, part, if (part == LOOP_PART_MODEL) 0 else index)
        val clip = loopClip(loop.receipt, line, role)
        val token = loopToken
        val receiptId = loop.receipt.id
        loopAudioJob?.cancel()
        loopAudioJob = viewModelScope.launch {
            val bytes = if (automatic) withTimeoutOrNull(LOOP_VOICE_LATE_MILLIS) { clip.await() } else clip.await()
            if (bytes == null || token != loopToken || _state.value.learningLoop?.receipt?.id != receiptId) return@launch
            runCatching { audioPlayer.play(bytes) }
            // Only a line asked for in its role voice says whether that voice came.
            if (role && loopStartedReceipt == receiptId) {
                val voiced = loopRoleKey(loop.receipt, line) in loopVoiceRole
                observeLoop(receiptId, loop.purpose, OBSERVE_AUDIO, if (voiced) "role" else "plain")
            }
        }
    }

    private class LoopLine(val turn: LoopTurnDto, val part: String, val index: Int)

    /** At most three clips ahead, the partner's lines first. */
    private fun warmLoopVoice(receipt: LoopReceiptDto, lines: List<LoopLine>) {
        val me = if (receipt.presentation?.learnerSpeaker == "A") "A" else "B"
        val spoken = lines.filter { it.turn.zh.isNotBlank() }
        (spoken.filter { it.turn.speaker != me } + spoken.filter { it.turn.speaker == me })
            .take(LOOP_VOICE_WARM)
            .forEach { loopClip(receipt, it, role = true) }
    }

    private fun loopRoleKey(receipt: LoopReceiptDto, line: LoopLine) = "${receipt.id}|${line.part}|${line.index}"

    private fun loopClip(receipt: LoopReceiptDto, line: LoopLine, role: Boolean): Deferred<ByteArray?> {
        val key = if (role) loopRoleKey(receipt, line) else "plain|${line.turn.zh}"
        return loopVoice.getOrPut(key) {
            viewModelScope.async {
                val voiced = if (role) learningLoopRepository?.audio(receipt.id, receipt.purpose, line.part, line.index) else null
                if (voiced != null) loopVoiceRole += key
                voiced ?: (runCatching { repository.ttsAudio(line.turn.zh) }.getOrNull() as? ApiResult.Success)?.value
            }
        }
    }

    private fun stopLoopAudio() {
        loopAudioJob?.cancel()
        loopAudioJob = null
    }

    private fun resetLearningLoop() {
        loopToken++
        loopLease.invalidate()
        loopItem = null
        loopAnchor = -1
        loopTicket = null
        loopReceipt = null
        loopDone = false
        loopStarted = null
        loopFinishAfter = false
        probeItem = null
        probeAnchor = -1
        probeTicket = null
        probeReceipt = null
        probeDone = false
        loopAfterProbe = false
        loopVoice.values.forEach { it.cancel() }
        loopVoice.clear()
        loopVoiceRole.clear()
        loopStartedReceipt = null
        stopLoopAudio()
    }

    /**
     * Keeps one passive observation on the phone and sends it in the
     * background (task 4.2). The lesson never waits for it, and a failure
     * changes nothing it shows or saves. [send] false only stores it: the
     * screen is going away and the next lesson sends it.
     */
    /** Leaving the lesson with a started item still on screen. */
    private fun observeLoopExit(send: Boolean) {
        val card = _state.value.learningLoop ?: return
        if (card.receipt.id == loopStartedReceipt) {
            observeLoop(card.receipt.id, card.purpose, OBSERVE_EXIT, "lesson_closed", send)
        }
    }

    private fun observeLoop(receiptId: String, purpose: String, kind: String, reason: String, send: Boolean = true) {
        val repo = learningLoopRepository ?: return
        if (!loopObserved.add("$receiptId|$kind|$reason")) return
        runCatching { repo.record(receiptId, purpose, kind, reason) }
        if (send) viewModelScope.launch { repo.flushObservations() }
    }

    private fun finish() {
        if (_state.value.isSubmitting) return
        if (!_state.value.completionAllowed) {
            _state.update { it.copy(outcome = LessonOutcome.PreviewExhausted) }
            return
        }
        val attemptKey = activeAttemptKey ?: return
        val stableEventId = eventId.takeIf { it.isNotBlank() } ?: return
        val lesson = _state.value.lesson ?: return
        _state.update { it.copy(isSubmitting = true, error = null) }
        viewModelScope.launch {
            val result = repository.completeLesson(
                lessonOrder = lessonOrder,
                expectedLevel = lesson.level,
                eventId = stableEventId,
                mistakes = mistakes.toList(),
                accessRef = accessRef,
                run = _state.value.rhythm?.report(_state.value.gradedAnswered),
            )
            // NXT-001 3.7: once the completion has settled, the personal
            // review answers still on the phone are sent too.
            adaptiveRepository?.let { repo -> viewModelScope.launch { repo.flushPending() } }
            if (result is ApiResult.Success) resumeStore?.clearLessonResume(level, lessonOrder)
            if (activeAttemptKey != attemptKey) return@launch
            if (result is ApiResult.Success) loadRankBoard(result.value, attemptKey)
            _state.update { current ->
                when (result) {
                    is ApiResult.Success -> current.copy(
                        isSubmitting = false,
                        outcome = LessonOutcome.Completed(
                            correct = current.correctCount,
                            graded = current.gradedAnswered,
                            duplicate = result.value.duplicate,
                            gamification = result.value.gamification,
                            rankBefore = result.value.rankBefore,
                            rankAfter = result.value.rankAfter,
                            elapsedSeconds = elapsedSeconds(),
                            learningResult = result.value.takeIf {
                                !it.duplicate && !it.gamification.duplicate &&
                                    it.completedLesson == lesson.order
                            }?.learningResult?.let {
                                LessonLearningResult(lesson.title, lesson.subtitle, it.review)
                            },
                            learningLoop = result.value.takeIf {
                                it.ok && !it.duplicate && !it.gamification.duplicate &&
                                    it.completedLesson == lesson.order
                            }?.learningLoopResult,
                            optin = result.value.optin,
                        ),
                    )

                    is ApiResult.Failure -> current.copy(
                        isSubmitting = false,
                        outcome = LessonOutcome.Failed(result.error),
                        error = result.error,
                    )
                }
            }
        }
    }

    /**
     * The rank-up board, fetched once after a completion that actually moved
     * the learner up the weekly league.
     *
     * The move itself is the server's answer — `rank_before` and `rank_after`
     * from the completion — never something inferred from XP. The board is
     * only fetched to put names and numbers on it; if the request fails the
     * celebration simply skips that scene, exactly as the Mini App does when
     * it cannot confirm who was passed.
     */
    private fun loadRankBoard(completion: CourseCompleteResponse, attemptKey: String) {
        val repo = featureRepository ?: return
        val before = completion.rankBefore
        val after = completion.rankAfter
        if (completion.duplicate || before <= 0 || after <= 0 || after >= before) return
        viewModelScope.launch {
            val result = repo.rating()
            if (activeAttemptKey != attemptKey) return@launch
            val board = (result as? ApiResult.Success)?.value?.let(::buildRankBoard) ?: return@launch
            _state.update { it.copy(rankBoard = board) }
        }
    }

    /** Retries a failed completion with the same event id. */
    fun retryCompletion() {
        _state.update { it.copy(outcome = LessonOutcome.InProgress) }
        finish()
    }

    /** [slow] plays the same recording at the speed of the Mini App's slow speech. */
    fun playAudio(text: String, slow: Boolean = false) {
        if (_state.value.isAudioLoading || text.isBlank()) return
        val attemptKey = activeAttemptKey ?: return
        _state.update { it.copy(isAudioLoading = true, audioError = null) }
        audioJob = viewModelScope.launch {
            when (val result = repository.ttsAudio(text)) {
                is ApiResult.Failure -> if (activeAttemptKey == attemptKey) _state.update {
                    it.copy(isAudioLoading = false, audioError = result.error)
                }

                is ApiResult.Success -> {
                    if (activeAttemptKey != attemptKey) return@launch
                    runCatching {
                        audioPlayer.play(result.value, if (slow) SLOW_SPEECH else 1f)
                    }.fold(
                        onSuccess = {
                            if (activeAttemptKey == attemptKey) _state.update {
                                it.copy(isAudioLoading = false, audioError = null)
                            }
                        },
                        onFailure = {
                            if (activeAttemptKey == attemptKey) _state.update {
                                it.copy(isAudioLoading = false, audioError = ApiError.Unknown)
                            }
                        },
                    )
                }
            }
        }
    }

    private fun stopAudio() {
        audioJob?.cancel()
        audioJob = null
        audioPlayer.release()
    }

    private fun stopPronunciation() {
        pronunciationJob?.cancel()
        pronunciationJob = null
        voiceRecorder?.cancel()
        _state.update {
            it.copy(isPronunciationRecording = false, isPronunciationScoring = false)
        }
    }

    private fun addMistake(mistake: CourseMistakeDto) {
        if (mistakes.size < MAX_MISTAKES_PER_COMPLETION) mistakes += mistake
    }

    override fun onCleared() {
        activeAttemptKey = null
        loadGeneration++
        // The scope is already closed here: kept and sent with the next lesson.
        observeLoopExit(send = false)
        resetLearningLoop()
        stopAudio()
        stopPronunciation()
        stopPicture()
        super.onCleared()
    }

    class Factory(
        private val repository: CourseRepository,
        private val audioPlayer: LessonAudioPlayer,
        private val level: String,
        private val lessonOrder: Int,
        private val language: AppLanguage,
        private val resumeStore: LessonResumeStore,
        private val accessRef: String = "",
        private val featureRepository: FeatureRepository? = null,
        private val voiceRecorder: VoiceRecorder,
        private val adaptiveRepository: AdaptiveLessonRepository? = null,
        private val learningLoopRepository: LearningLoopRepository? = null,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T = LessonViewModel(
            repository = repository,
            audioPlayer = audioPlayer,
            featureRepository = featureRepository,
            voiceRecorder = voiceRecorder,
            level = level,
            lessonOrder = lessonOrder,
            language = language,
            accessRef = accessRef,
            resumeStore = resumeStore,
            adaptiveRepository = adaptiveRepository,
            learningLoopRepository = learningLoopRepository,
        ) as T
    }

    private fun buildRankBoard(rating: RatingResponse): LessonRankBoard? {
        val rows = rating.leaderboard
        val meIndex = rows.indexOfFirst { it.isCurrentUser }
        if (meIndex < 0) return null
        // The one directly below is the one this lesson overtook. Without a
        // name for them there is nothing to celebrate, so no board is built.
        val passed = rows.getOrNull(meIndex + 1) ?: return null
        val above = rows.getOrNull(meIndex - 1)
        val board = listOfNotNull(above, rows[meIndex], passed).map { entry ->
            LessonRankRow(
                rank = entry.rank,
                avatar = entry.name.take(1).uppercase().ifBlank { "阿" },
                name = entry.name,
                xp = entry.xp,
                isMe = entry.isCurrentUser,
            )
        }
        return LessonRankBoard(rows = board, passedName = passed.name)
    }

    companion object {
        /** Matches DesktopCourseCompleteRequest.mistakes.max_length. */
        const val MAX_MISTAKES_PER_COMPLETION = 50
        const val PRONUNCIATION_WINDOW_MILLIS = 2_600L
        private const val SLOW_SPEECH = 0.75f
        const val PRONUNCIATION_PASS_SCORE = 60
        /** UIUX-008: how long a revealed picture card stays before moving on. */
        const val PICTURE_PASS_HOLD_MILLIS = 1_300L
        const val PICTURE_WRONG_HOLD_MILLIS = 2_600L
        /** The leave animation; the queue moves when it ends. */
        const val PICTURE_LEAVE_MILLIS = 340L

        /** Learning Loop copy exists in these three languages only. */
        val LOOP_LANGUAGES = setOf("uz", "ru", "tj")
        const val LOOP_PART_TURN = "turn"
        const val LOOP_PART_MODEL = "model"
        const val OBSERVE_EXIT = "exit"
        const val OBSERVE_AUDIO = "audio"
        const val OBSERVE_FALLBACK = "fallback"
        const val LOOP_PART_CONTINUATION = "continuation"
        /** A line that speaks by itself and is not ready by then stays silent. */
        const val LOOP_VOICE_LATE_MILLIS = 2_500L
        const val LOOP_VOICE_WARM = 3
    }
}
