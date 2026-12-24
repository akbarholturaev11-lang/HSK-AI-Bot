package com.pomp.hskai.feature.lesson

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.intl.LocaleList
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompSpacing
import com.pomp.hskai.core.design.components.HskMoment
import com.pomp.hskai.core.design.components.HskSceneBackground
import com.pomp.hskai.core.design.components.HskStageHeading
import com.pomp.hskai.core.design.components.rememberHskCues
import com.pomp.hskai.core.hanzi.isHanzi
import com.pomp.hskai.core.hanzi.phraseCharacters
import com.pomp.hskai.domain.model.TypingTask
import kotlinx.coroutines.delay

/** What the check button says about a typed word. */
internal enum class TypedWord {
    RIGHT,
    WRONG,

    /** Letters only: the keyboard is not switched to pinyin yet, which is not a try. */
    LATIN;

    companion object {
        fun of(typed: String, hanzi: String): TypedWord {
            val characters = phraseCharacters(typed)
            return when {
                characters == phraseCharacters(hanzi) -> RIGHT
                characters.none(Char::isHanzi) -> LATIN
                else -> WRONG
            }
        }
    }
}

/**
 * A new word typed on the phone's own pinyin keyboard, the native twin of the
 * `type` card in `hsk-writing-card.js` (owner-approved mock-up A, sheet 2,
 * 2026-12-22).
 *
 * Like a drawing it is never graded, and three wrong tries are enough: the card
 * writes the word itself. After the first one the pinyin helps. A phone without
 * a pinyin keyboard gets the ordinary card back.
 */
@Composable
internal fun LessonTyping(
    state: LessonUiState,
    task: TypingTask,
    onNoKeyboard: () -> Unit,
    onContinue: () -> Unit,
    onPlayAudio: (String) -> Unit,
    onOpenPinyinSettings: () -> Unit,
) {
    val cues = rememberHskCues()
    val focus = LocalFocusManager.current
    val play by rememberUpdatedState(onPlayAudio)
    var typed by rememberSaveable(task.hanzi) { mutableStateOf("") }
    var misses by rememberSaveable(task.hanzi) { mutableIntStateOf(0) }
    var latin by rememberSaveable(task.hanzi) { mutableStateOf(false) }
    var refused by rememberSaveable(task.hanzi) { mutableStateOf(false) }
    var done by rememberSaveable(task.hanzi) { mutableStateOf(false) }
    val shown = misses >= LessonWritingState.TRIES
    LaunchedEffect(task) {
        delay(TYPING_SPEAK_DELAY_MILLIS)
        play(task.hanzi)
    }
    LaunchedEffect(done) {
        if (done && !shown) cues.play(HskMoment.RIGHT1)
    }
    fun check() {
        if (done || phraseCharacters(typed).isEmpty()) return
        when (TypedWord.of(typed, task.hanzi)) {
            TypedWord.RIGHT -> done = true
            TypedWord.LATIN -> latin = true
            TypedWord.WRONG -> {
                misses++
                refused = true
                if (misses >= LessonWritingState.TRIES) {
                    typed = task.hanzi
                    done = true
                }
            }
        }
        if (done) focus.clearFocus()
    }
    // With the phone's keyboard up there is room for a few lines: the field and the word under it come first.
    val scroll = rememberScrollState()
    val keyboard = WindowInsets.ime.getBottom(LocalDensity.current) > 0
    LaunchedEffect(keyboard, latin, refused, misses, scroll.maxValue) {
        if (keyboard) scroll.animateScrollTo(scroll.maxValue)
    }
    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val panelMax = maxHeight * 0.55f
        HskSceneBackground(Modifier.fillMaxSize())
        Column(modifier = Modifier.fillMaxSize().imePadding()) {
            LessonTopBar(
                progress = state.progress,
                onOpenPinyinSettings = onOpenPinyinSettings,
                counter = state.studyCounter,
                heat = state.rhythm?.heat ?: 0,
            )
            Column(
                modifier = Modifier.weight(1f).fillMaxWidth().verticalScroll(scroll),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                HskStageHeading(stringResource(R.string.writing_card_type))
                Row(
                    modifier = Modifier.fillMaxWidth().padding(horizontal = PompSpacing.Large, vertical = if (keyboard) PompSpacing.Small else PompSpacing.Large),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(PompSpacing.Large, Alignment.CenterHorizontally),
                ) {
                    ShellSpeaker(loading = state.isAudioLoading, onClick = { onPlayAudio(task.hanzi) })
                    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.weight(1f, fill = false)) {
                        if ((misses > 0 || done) && task.pinyin.isNotBlank()) {
                            Text(task.pinyin, fontSize = 16.sp, lineHeight = 22.sp, fontWeight = FontWeight.Medium, color = PompColors.InkSecondary)
                        }
                        Text(
                            text = task.hanzi,
                            fontFamily = FontFamily.SansSerif,
                            fontWeight = FontWeight.SemiBold,
                            fontSize = 50.sp,
                            lineHeight = 60.sp,
                            textAlign = TextAlign.Center,
                            color = PompColors.Ink,
                        )
                    }
                }
                TypingField(
                    text = typed,
                    onChange = { typed = it; latin = false; refused = false },
                    enabled = !done,
                    border = when {
                        done && !shown -> PompColors.Jade
                        refused && !done -> PompColors.Cinnabar
                        else -> null
                    },
                    onDone = ::check,
                )
                Text(
                    text = when {
                        done -> ""
                        latin -> stringResource(R.string.writing_card_type_latin)
                        refused -> stringResource(R.string.hsk_course_test_exam_tf_false)
                        else -> ""
                    },
                    fontSize = 15.sp,
                    lineHeight = 20.sp,
                    fontWeight = FontWeight.Bold,
                    textAlign = TextAlign.Center,
                    color = PompColors.CinnabarInk,
                    modifier = Modifier.padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Small)
                        .semantics { liveRegion = LiveRegionMode.Polite },
                )
                state.audioError?.let { error ->
                    Text(stringResource(error.messageRes), fontSize = 15.sp, color = PompColors.FlameInk, textAlign = TextAlign.Center)
                }
            }
            if (done) {
                FeedbackPanel(
                    answer = AnswerState.Checked(true, ""),
                    offerHelp = false,
                    // It can be the lesson's last card.
                    submitting = state.isSubmitting,
                    onAdvance = onContinue,
                    onAskAssistant = null,
                    maxHeight = panelMax,
                    title = if (shown) stringResource(R.string.hsk_common_action_done) else null,
                )
            } else {
                Column(
                    modifier = Modifier.navigationBarsPadding().padding(horizontal = PompSpacing.Large, vertical = PompSpacing.Medium),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    TextButton(onClick = { focus.clearFocus(); onNoKeyboard() }, modifier = Modifier.heightIn(min = 48.dp).testTag(TYPING_NO_KEYBOARD_TAG)) {
                        Text(
                            text = stringResource(R.string.writing_card_type_no_keyboard),
                            fontSize = 15.sp,
                            lineHeight = 20.sp,
                            fontWeight = FontWeight.Bold,
                            color = PompColors.InkSecondary,
                        )
                    }
                    LessonActionButton(
                        text = stringResource(R.string.hsk_course_check),
                        enabled = phraseCharacters(typed).isNotEmpty(),
                        onClick = ::check,
                    )
                }
            }
        }
    }
}

@Composable
private fun TypingField(
    text: String,
    onChange: (String) -> Unit,
    enabled: Boolean,
    border: Color?,
    onDone: () -> Unit,
) {
    val shape = RoundedCornerShape(18.dp)
    val label = stringResource(R.string.writing_card_type)
    var focused by rememberSaveable { mutableStateOf(false) }
    BasicTextField(
        value = text,
        onValueChange = { onChange(it.take(TYPING_MAX)) },
        readOnly = !enabled,
        singleLine = true,
        textStyle = TextStyle(fontFamily = FontFamily.SansSerif, fontWeight = FontWeight.SemiBold, fontSize = 27.sp, lineHeight = 36.sp, color = PompColors.Ink),
        cursorBrush = SolidColor(PompColors.Blue),
        keyboardOptions = KeyboardOptions(
            capitalization = KeyboardCapitalization.None,
            autoCorrectEnabled = false,
            imeAction = ImeAction.Done,
            // Keyboards that follow the hint open on their pinyin layout.
            hintLocales = LocaleList("zh-Hans-CN"),
        ),
        keyboardActions = KeyboardActions(onDone = { onDone() }),
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = PompSpacing.Large)
            .onFocusChanged { focused = it.isFocused }
            .semantics { contentDescription = label }
            .testTag(TYPING_FIELD_TAG),
    ) { field ->
        Box(
            contentAlignment = Alignment.CenterStart,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 72.dp)
                .clip(shape)
                .background(PompColors.PaperRaised)
                .border(2.dp, border ?: if (focused) PompColors.Blue else PompColors.Divider, shape)
                .padding(horizontal = 18.dp, vertical = 10.dp),
        ) {
            if (text.isEmpty()) {
                Text(stringResource(R.string.writing_card_type_field), fontSize = 18.sp, lineHeight = 24.sp, fontWeight = FontWeight.SemiBold, color = PompColors.InkSecondary)
            }
            field()
        }
    }
}

internal const val TYPING_FIELD_TAG = "lesson-typing-field"
internal const val TYPING_NO_KEYBOARD_TAG = "lesson-typing-no-keyboard"
private const val TYPING_MAX = 24
private const val TYPING_SPEAK_DELAY_MILLIS = 350L
