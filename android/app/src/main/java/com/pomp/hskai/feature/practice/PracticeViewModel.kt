package com.pomp.hskai.feature.practice

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.pomp.hskai.R
import com.pomp.hskai.core.audio.LessonAudioPlayer
import com.pomp.hskai.core.network.ApiError
import com.pomp.hskai.core.network.ApiResult
import com.pomp.hskai.data.api.ExamCompleteResponse
import com.pomp.hskai.data.api.ExamSessionDto
import com.pomp.hskai.data.api.MistakeReviewAnswerResponse
import com.pomp.hskai.data.api.MistakeReviewCompleteResponse
import com.pomp.hskai.data.api.MistakeReviewQuestionDto
import com.pomp.hskai.data.api.MistakeReviewSessionDto
import com.pomp.hskai.data.api.MistakeSummaryDto
import com.pomp.hskai.data.api.MistakeTargetDto
import com.pomp.hskai.data.api.MistakesOverviewResponse
import com.pomp.hskai.data.api.PracticeCompleteResponse
import com.pomp.hskai.data.api.PracticeSessionDto
import com.pomp.hskai.data.repository.CourseRepository
import com.pomp.hskai.data.repository.FeatureRepository
import com.pomp.hskai.data.repository.LocalGrading
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.UUID

data class PracticeToolSpec(
    val mode: String,
    val skill: String,
    val titleRes: Int,
    val bodyRes: Int,
    val glyph: String,
)

/**
 * The allowance this tool draws from, named as the server names it.
 *
 * Mirrors `CourseMiniAppPracticeService._feature`: an ad opened against the
 * wrong name would unlock nothing, so the two must not drift.
 */
val PracticeToolSpec.adFeature: String
    get() = if (mode == "placement") "placement" else "training_test"

/**
 * Names the test centre in the limit block when an exam is refused. It is not
 * started through [PracticeToolSpec]; only the section's name and the ad
 * feature it opens are needed there.
 */
internal val EXAM_TOOL = PracticeToolSpec(
    mode = "mock",
    skill = "",
    titleRes = R.string.hsk_course_test_center,
    bodyRes = R.string.practice_test_center_body,
    glyph = "HSK",
)

private val MISTAKE_REVIEW_TOOL = PracticeToolSpec(
    mode = "mistake_review",
    skill = "",
    titleRes = R.string.hsk_course_mistakes_page_title,
    bodyRes = R.string.practice_mistakes_body,
    glyph = "!",
)

data class PracticeUiState(
    val mistakes: MistakesOverviewResponse? = null,
    val isLoadingMistakes: Boolean = false,
    /**
     * The chip picked on the mistakes list. It filters the list AND scopes the
     * review the Start button opens, so the screen keeps one main action.
     */
    val mistakeCategory: String = "all",
    val isStarting: Boolean = false,
    val isCompleting: Boolean = false,
    val session: PracticeSessionDto? = null,
    val questionIndex: Int = 0,
    val selectedIndex: Int? = null,
    val answers: Map<String, Int> = emptyMap(),
    /**
     * Correct answers in a row, for the coach only: four of them turn its
     * reaction from a jump into a celebration, the same ladder the lesson
     * climbs (`hskReactionFor`). Nothing is scored from it — the server
     * grades the session from [answers].
     */
    val practiceStreak: Int = 0,
    val result: PracticeCompleteResponse? = null,
    val reviewSession: MistakeReviewSessionDto? = null,
    val reviewIndex: Int = 0,
    val reviewSelectedIndex: Int? = null,
    /** A built sentence sent with Tekshirish, waiting for the server's verdict. */
    val reviewSelectedTokens: List<String>? = null,
    val reviewFeedback: MistakeReviewAnswerResponse? = null,
    val reviewAnswers: Map<String, Int> = emptyMap(),
    /** Correct answers in a row in the mistake review; see [practiceStreak]. */
    val reviewStreak: Int = 0,
    val reviewResult: MistakeReviewCompleteResponse? = null,
    /** A listening question is waiting for its audio from the server. */
    val isReviewAudioLoading: Boolean = false,
    /**
     * Kept apart from [error]: a speaker that failed to download is not a
     * refused section, and it must not leave a notice behind on the practice
     * home once the learner walks out of the review.
     */
    val reviewAudioError: ApiError? = null,
    /**
     * The HSK exam the test centre opens — the Mini App's exam, kept apart
     * from [session] because it is a different service with its own material,
     * its own grading and its own once-per-lifetime allowance.
     */
    val examSession: ExamSessionDto? = null,
    val examIndex: Int = 0,
    val examSelectedIndex: Int? = null,
    val examAnswers: Map<String, Int> = emptyMap(),
    val examResult: ExamCompleteResponse? = null,
    val examLevel: String = "",
    val error: ApiError? = null,
    /**
     * The section the learner last tried to open. A spent allowance has to
     * name it, and an ad has to know which section it is opening.
     */
    val pendingTool: PracticeToolSpec? = null,
    /**
     * Ties the running session to the ad that opened it. Empty when the
     * session came out of the daily allowance instead.
     */
    val adAccessRef: String = "",
) {
    val isPracticeRunning: Boolean get() = session != null && result == null
    val isReviewRunning: Boolean get() = reviewSession != null && reviewResult == null
    val isExamRunning: Boolean get() = examSession != null && examResult == null
    /** The result of a drill, a review or an exam is on the screen. */
    val isFinished: Boolean get() = result != null || reviewResult != null || examResult != null
    /** Attempts and their completion scenes own the whole learning surface. */
    val isImmersive: Boolean
        get() = isStarting || isPracticeRunning || isReviewRunning || isExamRunning || isFinished
}

class PracticeViewModel(
    private val repository: FeatureRepository,
    private val courseRepository: CourseRepository,
    private val audioPlayer: LessonAudioPlayer,
) : ViewModel() {

    private val _state = MutableStateFlow(PracticeUiState())
    val state: StateFlow<PracticeUiState> = _state.asStateFlow()

    private var reviewAudioJob: Job? = null

    /** NXT-001 3.7: one phone-graded review answer the server does not have yet. */
    private data class UnsentReviewAnswer(
        val sessionId: String,
        val questionId: String,
        val selectedIndex: Int?,
        val selectedTokens: List<String>?,
        val localCorrect: Boolean,
    )

    /** What one pass over the unsent answers achieved; [error] is null once all are committed. */
    private data class ReviewFlush(val error: ApiError?, val stale: Boolean = false)

    // Phone-graded answers of the running review, in answer order. Only the
    // main thread touches them, like the rest of this model's state.
    private val reviewUnsent = ArrayDeque<UnsentReviewAnswer>()
    private var reviewFlush: Deferred<ReviewFlush>? = null
    private var mistakesLoaded = false
    private var mistakesLoadInFlight = false
    private var courseLevel: String? = null
    private var courseGeneration = 0L

    /** A run and its retry belong to the course in which they were started. */
    fun onCourseChanged(level: String) {
        val normalized = level.trim().lowercase()
        if (normalized.isBlank() || normalized == courseLevel) return
        val previous = courseLevel
        courseLevel = normalized
        if (previous == null) return

        val reloadMistakes = mistakesLoaded || mistakesLoadInFlight
        courseGeneration++
        stopReviewAudio()
        dropUnsentReviewAnswers()
        lastAttempt = null
        lastExamAttempt = null
        lastMistakeReviewAccessRef = null
        mistakesLoaded = false
        mistakesLoadInFlight = false
        _state.value = PracticeUiState()
        if (reloadMistakes) loadMistakes()
    }

    /** Check before sending and before publishing, including calls queued during a switch. */
    private suspend fun <T> courseRequest(
        generation: Long,
        block: suspend () -> ApiResult<T>,
    ): ApiResult<T>? {
        if (generation != courseGeneration) return null
        val result = block()
        return result.takeIf { generation == courseGeneration }
    }

    /** First Practice-tab entry owns the initial mistakes fetch, not app startup. */
    fun ensureMistakesLoaded() {
        if (!mistakesLoaded && !mistakesLoadInFlight) loadMistakes()
    }

    /**
     * The Mini App initially renders 30 mistakes and appends another 30 when
     * the learner asks for more. Compose keeps that exact visible behaviour,
     * but we preload the complete active set in 100-row server pages so chips
     * can filter the whole set locally without changing MainActivity's public
     * callback surface. The Android endpoint already supports offset/limit and
     * caps each response at 100.
     */
    fun loadMistakes() {
        if (mistakesLoadInFlight) return
        mistakesLoadInFlight = true
        val generation = courseGeneration
        _state.update { it.copy(isLoadingMistakes = true, error = null) }
        viewModelScope.launch {
            try {
            val items = mutableListOf<MistakeTargetDto>()
            var summary: MistakeSummaryDto? = null
            var offset = 0

            while (offset < MISTAKES_MAX_ITEMS) {
                when (
                    val result = courseRequest(generation) {
                        repository.mistakes(
                            limit = MISTAKES_PAGE_SIZE,
                            offset = offset,
                        )
                    } ?: return@launch
                ) {
                    is ApiResult.Success -> {
                        if (summary == null) summary = result.value.summary
                        val page = result.value.targets
                        items.addAll(page)
                        if (page.size < MISTAKES_PAGE_SIZE) {
                            _state.update {
                                it.copy(
                                    isLoadingMistakes = false,
                                    mistakes = MistakesOverviewResponse(
                                        ok = true,
                                        summary = summary ?: MistakeSummaryDto(),
                                        targets = items,
                                    ),
                                )
                            }
                            mistakesLoaded = true
                            return@launch
                        }
                        if (page.isEmpty()) break
                        offset += page.size
                    }

                    is ApiResult.Failure -> {
                        _state.update {
                            if (items.isEmpty()) {
                                it.copy(isLoadingMistakes = false, error = result.error)
                            } else {
                                it.copy(
                                    isLoadingMistakes = false,
                                    mistakes = MistakesOverviewResponse(
                                        ok = true,
                                        summary = summary ?: MistakeSummaryDto(),
                                        targets = items,
                                    ),
                                    error = result.error,
                                )
                            }
                        }
                        return@launch
                    }
                }
            }

            mistakesLoaded = true
            _state.update {
                it.copy(
                    isLoadingMistakes = false,
                    mistakes = MistakesOverviewResponse(
                        ok = true,
                        summary = summary ?: MistakeSummaryDto(),
                        targets = items,
                    ),
                )
            }
            } finally {
                if (generation == courseGeneration) mistakesLoadInFlight = false
            }
        }
    }

    /**
     * The attempt to repeat if an ad opens the section. Held outside the UI
     * state because it is bookkeeping, not something the screen draws.
     */
    private data class Attempt(
        val tool: PracticeToolSpec,
        val level: String,
        val language: String,
    )

    private var lastAttempt: Attempt? = null

    private data class ExamAttempt(
        val level: String,
        val language: String,
        val accessRef: String,
    )

    /**
     * Each tap gets one opaque attempt id. It stays stable for transport/access
     * retries but a later tap gets a new id, so a completed exam/review can
     * never be reopened as if it were a fresh run.
     */
    private var lastExamAttempt: ExamAttempt? = null
    private var lastMistakeReviewAccessRef: String? = null

    fun startPractice(
        tool: PracticeToolSpec,
        level: String,
        language: String,
        accessRef: String = "",
        adSupported: Boolean = false,
    ) {
        if (_state.value.isStarting) return
        val generation = courseGeneration
        lastAttempt = Attempt(tool, level, language)
        lastExamAttempt = null
        lastMistakeReviewAccessRef = null
        _state.update {
            it.copy(
                isStarting = true,
                error = null,
                session = null,
                result = null,
                selectedIndex = null,
                answers = emptyMap(),
                pendingTool = tool,
                adAccessRef = if (adSupported) accessRef else "",
            )
        }
        viewModelScope.launch {
            when (
                val result = courseRequest(generation) {
                    repository.practiceStart(
                        mode = tool.mode,
                        level = level,
                        language = language,
                        skill = tool.skill,
                        accessRef = accessRef,
                        adSupported = adSupported,
                    )
                } ?: return@launch
            ) {
                is ApiResult.Success -> _state.update {
                    it.copy(
                        isStarting = false,
                        session = result.value.session,
                        questionIndex = 0,
                        practiceStreak = 0,
                    )
                }

                is ApiResult.Failure -> _state.update {
                    it.copy(isStarting = false, error = result.error)
                }
            }
        }
    }

    /**
     * Re-opens the section the learner was refused, now that an ad has been
     * watched. The server still decides: it checks its own record of the
     * watch against [accessRef].
     */
    fun startWithAd(accessRef: String) {
        lastExamAttempt?.let { exam ->
            startExam(
                level = exam.level,
                language = exam.language,
                accessRef = accessRef,
                adSupported = true,
            )
            return
        }
        val attempt = lastAttempt ?: return
        startPractice(
            tool = attempt.tool,
            level = attempt.level,
            language = attempt.language,
            accessRef = accessRef,
            adSupported = true,
        )
    }

    /**
     * Opens one HSK exam. This is not [startPractice] with another mode: the
     * exam has its own endpoint, its own questions and its own allowance, and
     * mixing the two is exactly what made Android and the Mini App hand out
     * different tests under the same name.
     */
    fun startExam(
        level: String,
        language: String,
        accessRef: String = "",
        adSupported: Boolean = false,
    ) {
        if (_state.value.isStarting) return
        val generation = courseGeneration
        val resolvedAccessRef = accessRef.ifBlank { UUID.randomUUID().toString() }
        lastExamAttempt = ExamAttempt(level, language, resolvedAccessRef)
        lastAttempt = null
        lastMistakeReviewAccessRef = null
        _state.update {
            it.copy(
                isStarting = true,
                error = null,
                examSession = null,
                examResult = null,
                examSelectedIndex = null,
                examAnswers = emptyMap(),
                examIndex = 0,
                examLevel = level,
                // The limit block names the section that was refused, and for
                // an exam that section is the test centre.
                pendingTool = EXAM_TOOL,
                adAccessRef = if (adSupported) resolvedAccessRef else "",
            )
        }
        viewModelScope.launch {
            when (
                val result = courseRequest(generation) {
                    repository.examStart(
                        level = level,
                        language = language,
                        accessRef = resolvedAccessRef,
                        adSupported = adSupported,
                    )
                } ?: return@launch
            ) {
                is ApiResult.Success -> _state.update {
                    it.copy(
                        isStarting = false,
                        examSession = result.value.session,
                        examIndex = 0,
                    )
                }

                is ApiResult.Failure -> _state.update {
                    it.copy(isStarting = false, error = result.error)
                }
            }
        }
    }

    fun selectExamOption(index: Int) {
        if (_state.value.examSelectedIndex != null) return
        _state.update { it.copy(examSelectedIndex = index) }
    }

    fun advanceExam(language: String) {
        val current = _state.value
        if (current.isCompleting) return
        val session = current.examSession ?: return
        val question = session.questions.getOrNull(current.examIndex) ?: return
        val selected = current.examSelectedIndex ?: return
        val nextAnswers = current.examAnswers + (question.id to selected)
        if (current.examIndex < session.questions.lastIndex) {
            _state.update {
                it.copy(
                    examIndex = current.examIndex + 1,
                    examSelectedIndex = null,
                    examAnswers = nextAnswers,
                )
            }
            return
        }
        val generation = courseGeneration
        _state.update { it.copy(isCompleting = true, examAnswers = nextAnswers, error = null) }
        viewModelScope.launch {
            when (
                val result = courseRequest(generation) {
                    repository.examComplete(
                        sessionId = session.id,
                        level = session.level,
                        language = language,
                        answers = nextAnswers,
                    )
                } ?: return@launch
            ) {
                is ApiResult.Success -> _state.update {
                    it.copy(isCompleting = false, examResult = result.value)
                }

                is ApiResult.Failure -> _state.update {
                    it.copy(isCompleting = false, error = result.error)
                }
            }
        }
    }

    fun resetExam() {
        _state.update {
            it.copy(
                examSession = null,
                examIndex = 0,
                examSelectedIndex = null,
                examAnswers = emptyMap(),
                examResult = null,
                examLevel = "",
                error = null,
            )
        }
        loadMistakes()
    }

    fun selectPracticeOption(index: Int) {
        val current = _state.value
        if (current.selectedIndex != null) return
        // The pick is final the moment it lands (the guard above locks it), so
        // this is where the run of correct answers grows or resets.
        val question = current.session?.questions?.getOrNull(current.questionIndex)
        val correct = question != null && question.answerIndex == index
        _state.update {
            it.copy(
                selectedIndex = index,
                practiceStreak = if (correct) it.practiceStreak + 1 else 0,
            )
        }
    }

    fun advancePractice(language: String) {
        val current = _state.value
        if (current.isCompleting) return
        val session = current.session ?: return
        val question = session.questions.getOrNull(current.questionIndex) ?: return
        val selected = current.selectedIndex ?: return
        val nextAnswers = current.answers + (question.id to selected)
        val last = current.questionIndex >= session.questions.lastIndex
        if (!last) {
            _state.update {
                it.copy(
                    questionIndex = current.questionIndex + 1,
                    selectedIndex = null,
                    answers = nextAnswers,
                )
            }
            return
        }
        val generation = courseGeneration
        _state.update { it.copy(isCompleting = true, answers = nextAnswers, error = null) }
        viewModelScope.launch {
            when (
                val result = courseRequest(generation) {
                    repository.practiceComplete(
                        sessionId = session.id,
                        mode = session.mode,
                        level = session.level,
                        language = language,
                        skill = session.skill,
                        answers = nextAnswers,
                        // A session an ad opened must be finished the same way,
                        // or the server judges it against the daily limit and the
                        // learner loses a practice they already completed.
                        accessRef = current.adAccessRef,
                        adSupported = current.adAccessRef.isNotBlank(),
                    )
                } ?: return@launch
            ) {
                is ApiResult.Success -> _state.update {
                    it.copy(isCompleting = false, result = result.value)
                }

                is ApiResult.Failure -> _state.update {
                    it.copy(isCompleting = false, error = result.error)
                }
            }
        }
    }

    fun resetPractice() {
        _state.update {
            it.copy(
                session = null,
                questionIndex = 0,
                selectedIndex = null,
                answers = emptyMap(),
                practiceStreak = 0,
                result = null,
                error = null,
            )
        }
        loadMistakes()
    }

    /**
     * Markazdagi limit tanlovi yopildi.
     *
     * Faqat blokni olib tashlaydi — hech narsa ochilmaydi va hech narsa
     * qayta so'ralmaydi. Odam "hozir emas" dedi.
     */
    fun dismissLimit() {
        if (_state.value.error !is ApiError.LimitReached) return
        _state.update { it.copy(error = null) }
    }

    /**
     * Kirish qoidalari o'zgargani uchun spent-limit bloki endi to'g'ri emas.
     *
     * Trial boshlangach chaqiriladi. Blok o'zi yo'qolmasa foydalanuvchi
     * "7 kun bepul" ni bosgandan keyin ham o'sha limit oynasini ko'rib
     * turadi va tugma ishlamagandek tuyuladi — aynan shunday bo'lgan.
     *
     * Oxirgi urinish eslab qolingan bo'lsa, u qaytadan ochiladi: odam
     * bo'limga kirmoqchi edi, trial esa aynan shuning uchun olindi.
     */
    fun onAccessChanged() {
        if (_state.value.error !is ApiError.LimitReached) return
        _state.update { it.copy(error = null) }
        val reviewAccessRef = lastMistakeReviewAccessRef
        if (reviewAccessRef != null) {
            startMistakeReview(accessRef = reviewAccessRef)
            return
        }
        val exam = lastExamAttempt
        if (exam != null) {
            startExam(level = exam.level, language = exam.language, accessRef = exam.accessRef)
            return
        }
        val attempt = lastAttempt ?: return
        startPractice(tool = attempt.tool, level = attempt.level, language = attempt.language)
    }

    fun selectMistakeCategory(category: String) {
        _state.update { it.copy(mistakeCategory = category) }
    }

    fun startMistakeReview(accessRef: String = "") {
        if (_state.value.isStarting) return
        val generation = courseGeneration
        val resolvedAccessRef = accessRef.ifBlank { UUID.randomUUID().toString() }
        lastAttempt = null
        lastExamAttempt = null
        lastMistakeReviewAccessRef = resolvedAccessRef
        stopReviewAudio()
        dropUnsentReviewAnswers()
        _state.update {
            it.copy(
                isStarting = true,
                error = null,
                reviewSession = null,
                reviewResult = null,
                reviewFeedback = null,
                reviewSelectedTokens = null,
                reviewAnswers = emptyMap(),
                pendingTool = MISTAKE_REVIEW_TOOL,
            )
        }
        val category = _state.value.mistakeCategory
        viewModelScope.launch {
            when (val result = courseRequest(generation) {
                repository.startMistakeReview(resolvedAccessRef, category)
            } ?: return@launch) {
                is ApiResult.Success -> {
                    _state.update {
                        it.copy(
                            isStarting = false,
                            reviewSession = result.value.session,
                            reviewIndex = 0,
                            reviewStreak = 0,
                        )
                    }
                    autoplayReviewQuestion()
                }

                is ApiResult.Failure -> _state.update {
                    it.copy(isStarting = false, error = result.error)
                }
            }
        }
    }

    fun answerReview(index: Int) {
        val current = _state.value
        if (current.reviewFeedback != null || current.reviewSelectedIndex != null) return
        val session = current.reviewSession ?: return
        val question = session.questions.getOrNull(current.reviewIndex) ?: return
        if (answerReviewOnPhone(session.id, question, index, null)) return
        val generation = courseGeneration
        _state.update { it.copy(reviewSelectedIndex = index, error = null) }
        viewModelScope.launch {
            when (
                val result = courseRequest(generation) {
                    repository.answerMistakeReview(
                        sessionId = session.id,
                        questionId = question.id,
                        selectedIndex = index,
                    )
                } ?: return@launch
            ) {
                is ApiResult.Success -> _state.update {
                    it.copy(
                        reviewFeedback = result.value,
                        reviewAnswers = it.reviewAnswers + (question.id to index),
                        // The server, not the client, decides a review answer.
                        reviewStreak = if (result.value.correct) it.reviewStreak + 1 else 0,
                    )
                }

                is ApiResult.Failure -> _state.update {
                    it.copy(
                        reviewSelectedIndex = null,
                        error = result.error,
                    )
                }
            }
        }
    }

    /** Tekshirish on a built sentence: the server grades the order, not the client. */
    fun answerReviewTokens(tokens: List<String>) {
        val current = _state.value
        if (current.reviewFeedback != null || current.reviewSelectedTokens != null) return
        val session = current.reviewSession ?: return
        val question = session.questions.getOrNull(current.reviewIndex) ?: return
        if (!question.isBuilder || tokens.size != question.tokens.size) return
        if (answerReviewOnPhone(session.id, question, null, tokens)) return
        val generation = courseGeneration
        _state.update { it.copy(reviewSelectedTokens = tokens, error = null) }
        viewModelScope.launch {
            when (
                val result = courseRequest(generation) {
                    repository.answerMistakeReview(
                        sessionId = session.id,
                        questionId = question.id,
                        selectedTokens = tokens,
                    )
                } ?: return@launch
            ) {
                is ApiResult.Success -> _state.update {
                    it.copy(
                        reviewFeedback = result.value,
                        // v3 grades from the server's own record; the index is bookkeeping.
                        reviewAnswers = it.reviewAnswers + (question.id to 0),
                        reviewStreak = if (result.value.correct) it.reviewStreak + 1 else 0,
                    )
                }

                is ApiResult.Failure -> _state.update {
                    it.copy(
                        reviewSelectedTokens = null,
                        error = result.error,
                    )
                }
            }
        }
    }

    /**
     * NXT-001 3.7 (design decision 15): with the question's key, the answer is
     * graded here with the server's exact rule and its feedback shows at once.
     * It is then recorded in order in the background with the verdict shown;
     * the server re-grades it, keeps the first answer and alone decides the
     * learning state and XP. False: no key, so the server grades it as before.
     */
    private fun answerReviewOnPhone(
        sessionId: String,
        question: MistakeReviewQuestionDto,
        selectedIndex: Int?,
        selectedTokens: List<String>?,
    ): Boolean {
        val verdict = LocalGrading.grade(question, selectedIndex, selectedTokens) ?: return false
        val feedback = MistakeReviewAnswerResponse(
            ok = true,
            questionId = question.id,
            selectedIndex = selectedIndex ?: -1,
            correct = verdict.correct,
            correctIndex = verdict.correctIndex,
            correctAnswer = verdict.correctAnswer,
            explanation = verdict.explanation,
            selectedTokens = selectedTokens.orEmpty(),
        )
        _state.update {
            it.copy(
                reviewSelectedIndex = selectedIndex,
                reviewSelectedTokens = selectedTokens,
                reviewFeedback = feedback,
                // v3 grades from the server's own record; a built sentence's index is bookkeeping.
                reviewAnswers = it.reviewAnswers + (question.id to (selectedIndex ?: 0)),
                reviewStreak = if (verdict.correct) it.reviewStreak + 1 else 0,
                error = null,
            )
        }
        reviewUnsent.addLast(UnsentReviewAnswer(sessionId, question.id, selectedIndex, selectedTokens, verdict.correct))
        flushReviewAnswers()
        return true
    }

    /** Sends the unsent answers in order, one at a time; stops at the first that fails. */
    private fun flushReviewAnswers(): Deferred<ReviewFlush> {
        reviewFlush?.takeIf { it.isActive }?.let { return it }
        val generation = courseGeneration
        return viewModelScope.async {
            var outcome = ReviewFlush(error = null)
            while (reviewUnsent.isNotEmpty()) {
                val next = reviewUnsent.first()
                val result = courseRequest(generation) {
                    repository.answerMistakeReview(
                        sessionId = next.sessionId,
                        questionId = next.questionId,
                        selectedIndex = next.selectedIndex,
                        selectedTokens = next.selectedTokens,
                        localCorrect = next.localCorrect,
                    )
                }
                outcome = when {
                    result == null -> ReviewFlush(error = null, stale = true)
                    result is ApiResult.Failure -> ReviewFlush(result.error)
                    !(result as ApiResult.Success).value.ok -> ReviewFlush(ApiError.Unknown)
                    else -> {
                        if (reviewUnsent.firstOrNull() === next) reviewUnsent.removeFirst()
                        continue
                    }
                }
                break
            }
            outcome
        }.also { reviewFlush = it }
    }

    /** Waits until every answer of the review is committed; the first failure ends the wait. */
    private suspend fun reviewAnswersCommitted(): ReviewFlush {
        while (true) {
            val flushed = flushReviewAnswers().await()
            if (flushed.error != null || flushed.stale || reviewUnsent.isEmpty()) return flushed
        }
    }

    /** The learner left the review, or another one or another course began. */
    private fun dropUnsentReviewAnswers() {
        reviewFlush?.cancel()
        reviewFlush = null
        reviewUnsent.clear()
    }

    /** A listening exercise speaks as soon as it opens; the speaker stays for a replay. */
    private fun autoplayReviewQuestion() {
        val current = _state.value
        val question = current.reviewSession?.questions?.getOrNull(current.reviewIndex) ?: return
        if (question.autoplay && question.audioText.isNotBlank()) playReviewAudio(question.audioText)
    }

    fun advanceReview() {
        val current = _state.value
        if (current.isCompleting) return
        val session = current.reviewSession ?: return
        if (current.reviewFeedback == null) return
        // The previous question's audio must not carry into the next one.
        stopReviewAudio()
        val last = current.reviewIndex >= session.questions.lastIndex
        if (!last) {
            _state.update {
                it.copy(
                    reviewIndex = current.reviewIndex + 1,
                    reviewSelectedIndex = null,
                    reviewSelectedTokens = null,
                    reviewFeedback = null,
                )
            }
            autoplayReviewQuestion()
            return
        }
        val generation = courseGeneration
        _state.update { it.copy(isCompleting = true, error = null) }
        viewModelScope.launch {
            // NXT-001 3.7: completion first waits until the phone-graded
            // answers are committed. A failure keeps the session here with the
            // existing error, and Finish tries again.
            val committed = reviewAnswersCommitted()
            if (committed.stale || generation != courseGeneration) return@launch
            committed.error?.let { error ->
                _state.update { it.copy(isCompleting = false, error = error) }
                return@launch
            }
            when (
                val result = courseRequest(generation) {
                    repository.completeMistakeReview(
                        sessionId = session.id,
                        answers = current.reviewAnswers,
                    )
                } ?: return@launch
            ) {
                is ApiResult.Success -> _state.update {
                    it.copy(isCompleting = false, reviewResult = result.value)
                }

                is ApiResult.Failure -> _state.update {
                    it.copy(isCompleting = false, error = result.error)
                }
            }
        }
    }

    fun resetReview() {
        stopReviewAudio()
        dropUnsentReviewAnswers()
        _state.update {
            it.copy(
                reviewSession = null,
                reviewIndex = 0,
                reviewSelectedIndex = null,
                reviewSelectedTokens = null,
                reviewFeedback = null,
                reviewAnswers = emptyMap(),
                reviewStreak = 0,
                reviewResult = null,
                error = null,
            )
        }
        loadMistakes()
    }

    /**
     * Speaks a listening question with the same server voice the lesson and the
     * dictionary use.
     *
     * This screen used to drive the phone's own `TextToSpeech`. Most phones sold
     * in Uzbekistan and Tajikistan ship no Chinese voice, so the speaker was
     * simply silent — a listening question with no audio is unanswerable.
     */
    fun playReviewAudio(text: String) {
        val phrase = text.trim()
        if (phrase.isEmpty() || _state.value.isReviewAudioLoading) return
        reviewAudioJob?.cancel()
        val generation = courseGeneration
        _state.update { it.copy(isReviewAudioLoading = true, reviewAudioError = null) }
        reviewAudioJob = viewModelScope.launch {
            when (val result = courseRequest(generation) {
                courseRepository.ttsAudio(phrase)
            } ?: return@launch) {
                is ApiResult.Failure -> _state.update {
                    it.copy(isReviewAudioLoading = false, reviewAudioError = result.error)
                }

                is ApiResult.Success -> {
                    val played = runCatching { audioPlayer.play(result.value) }
                    _state.update {
                        it.copy(
                            isReviewAudioLoading = false,
                            reviewAudioError = if (played.isFailure) ApiError.Unknown else null,
                        )
                    }
                }
            }
        }
    }

    private fun stopReviewAudio() {
        reviewAudioJob?.cancel()
        reviewAudioJob = null
        audioPlayer.release()
        if (_state.value.isReviewAudioLoading || _state.value.reviewAudioError != null) {
            _state.update { it.copy(isReviewAudioLoading = false, reviewAudioError = null) }
        }
    }

    override fun onCleared() {
        stopReviewAudio()
        super.onCleared()
    }

    class Factory(
        private val repository: FeatureRepository,
        private val courseRepository: CourseRepository,
        private val audioPlayer: LessonAudioPlayer,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T =
            PracticeViewModel(repository, courseRepository, audioPlayer) as T
    }

    private companion object {
        const val MISTAKES_PAGE_SIZE = 100
        const val MISTAKES_MAX_ITEMS = 10_000
    }
}
