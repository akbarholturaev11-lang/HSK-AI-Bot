package com.pomp.hskai.feature.voice

import android.Manifest
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.captureToImage
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.data.api.VoiceStatusResponse
import com.pomp.hskai.data.api.VoiceSuggestionDto
import com.pomp.hskai.data.api.VoiceWordDto
import com.pomp.hskai.feature.limit.LimitGate
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** «Начать разговор» starts the call; a spent allowance leaves; «+» offers what to say. */
@RunWith(AndroidJUnit4::class)
class VoiceV8FlowTest {
    @get:Rule val compose = createComposeRule()
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context = instrumentation.targetContext
    private val status = VoiceStatusResponse(ok = true, remainingVoiceLimit = 3)

    private var starts = 0
    private var exits = 0
    private val sent = mutableListOf<String>()

    private val actions = VoiceV8Actions(
        startFromMicrophone = { starts++ },
        startWithText = {},
        toggleRecording = {},
        sendText = { sent += it },
        endSession = {},
        changeTopic = {},
        selectRole = {},
        cancelRecording = {},
        restart = {},
        exit = { exits++ },
    )

    private fun setV8(state: VoiceUiState) {
        compose.setContent {
            PompHskAiTheme {
                VoiceV8Screen(
                    state = state,
                    topicId = VoiceV8Topic.FREE.id,
                    onTopicSelected = {},
                    prefs = VoiceV8Prefs(),
                    onPrefsChange = {},
                    limit = LimitGate(),
                    actions = actions,
                )
            }
        }
    }

    @Test fun openingTheCallStartsItWithoutAMicTap() {
        instrumentation.uiAutomation.grantRuntimePermission(context.packageName, Manifest.permission.RECORD_AUDIO)
        setV8(VoiceUiState(status = status, isLoading = false, remainingLimit = 3))
        compose.runOnIdle { assertEquals(1, starts) }
        for (label in listOf(R.string.hsk_course_voice_v8_topics_open, R.string.hsk_course_course_voice_inline_settings)) {
            val target = compose.onNodeWithContentDescription(context.getString(label)).getUnclippedBoundsInRoot()
            assertTrue("Flat Voice icons keep their touch targets",
                target.right - target.left >= 48.dp && target.bottom - target.top >= 48.dp)
        }
    }

    @Test fun aSpentAllowanceNeverStartsAndXLeavesAtOnce() {
        setV8(
            VoiceUiState(
                status = status.copy(remainingVoiceLimit = 0),
                isLoading = false,
                remainingLimit = 0,
            ),
        )
        compose.runOnIdle { assertEquals(0, starts) }
        compose.onNodeWithContentDescription(context.getString(R.string.hsk_course_voice_v8_end_label))
            .performClick()
        compose.onNodeWithText(context.getString(R.string.hsk_course_voice_v8_end_title)).assertDoesNotExist()
        compose.runOnIdle { assertEquals(1, exits) }
    }

    @Test fun plusOffersLessonWordsSuggestionsAndExamples() {
        setV8(
            VoiceUiState(
                status = status,
                isLoading = false,
                remainingLimit = 3,
                sessionId = "open-session",
                lessonWords = listOf(VoiceWordDto(hanzi = "学生", pinyin = "xuésheng", meaning = "talaba")),
                reviewWords = listOf(VoiceWordDto(hanzi = "老师", pinyin = "lǎoshī", meaning = "o'qituvchi")),
                suggestions = listOf(
                    VoiceSuggestionDto(hanzi = "你好，我是学生", pinyin = "nǐ hǎo, wǒ shì xuésheng", translation = "Salom"),
                ),
            ),
        )
        compose.onNodeWithContentDescription(context.getString(R.string.hsk_course_voice_page_hint_title))
            .performClick()
        compose.onNodeWithText("学生").assertIsDisplayed()
        compose.onNodeWithText("老师").assertIsDisplayed()
        compose.onNodeWithText(context.getString(R.string.hsk_course_voice_v8_example1_label)).assertExists()
        compose.onNodeWithText("你好，我是学生").assertIsDisplayed().performClick()
        compose.runOnIdle { assertEquals(listOf("你好，我是学生"), sent) }
    }

    @Test fun nativeVoiceUsesTheWholePhoneAndTabletWindowWithoutAPhoneFrame() {
        var viewport by androidx.compose.runtime.mutableStateOf(Triple(360, 700, "uz"))
        compose.setContent {
            val base = androidx.compose.ui.platform.LocalContext.current
            // A display-locale context must retain the real Activity permission and Back owners.
            val activityOwner = checkNotNull(androidx.activity.compose.LocalActivityResultRegistryOwner.current)
            val backOwner = checkNotNull(androidx.activity.compose.LocalOnBackPressedDispatcherOwner.current)
            val config = android.content.res.Configuration(base.resources.configuration).apply {
                setLocale(java.util.Locale.forLanguageTag(viewport.third))
            }
            val localized = base.createConfigurationContext(config)
            androidx.compose.runtime.CompositionLocalProvider(
                androidx.compose.ui.platform.LocalContext provides localized,
                androidx.compose.ui.platform.LocalConfiguration provides config,
                androidx.activity.compose.LocalActivityResultRegistryOwner provides activityOwner,
                androidx.activity.compose.LocalOnBackPressedDispatcherOwner provides backOwner,
            ) {
                PompHskAiTheme {
                    BoxWithConstraints(Modifier.fillMaxSize()) {
                        val density = androidx.compose.ui.platform.LocalDensity.current
                        val fit = minOf(1f, maxWidth.value / viewport.first, maxHeight.value / viewport.second)
                        androidx.compose.runtime.CompositionLocalProvider(
                            androidx.compose.ui.platform.LocalDensity provides androidx.compose.ui.unit.Density(density.density * fit, density.fontScale),
                        ) {
                            Box(Modifier.requiredSize(viewport.first.dp, viewport.second.dp).testTag("voice-viewport")) {
                                VoiceV8Screen(
                                    state = VoiceUiState(status = status, isLoading = false, sessionId = "tablet-preview", isRecording = true),
                                    topicId = VoiceV8Topic.FREE.id, onTopicSelected = {},
                                    prefs = VoiceV8Prefs(), onPrefsChange = {}, limit = LimitGate(), actions = actions,
                                    modifier = Modifier.fillMaxSize(),
                                )
                            }
                        }
                    }
                }
            }
        }
        for (locale in listOf("uz", "ru", "tg")) for ((width, height) in listOf(360 to 700, 800 to 1200, 1200 to 800)) {
            compose.runOnIdle { viewport = Triple(width, height, locale) }
            val config = android.content.res.Configuration(context.resources.configuration).apply {
                setLocale(java.util.Locale.forLanguageTag(locale))
            }
            val copy = context.createConfigurationContext(config)
            val frame = compose.onNodeWithTag("voice-viewport")
            val screen = frame.fetchSemanticsNode().boundsInRoot
            val topics = compose.onNodeWithContentDescription(copy.getString(R.string.hsk_course_voice_v8_topics_open))
                .assertIsDisplayed().fetchSemanticsNode().boundsInRoot
            val settings = compose.onNodeWithContentDescription(copy.getString(R.string.hsk_course_course_voice_inline_settings))
                .assertIsDisplayed().fetchSemanticsNode().boundsInRoot
            val end = compose.onNodeWithContentDescription(copy.getString(R.string.hsk_course_voice_v8_end_label))
                .assertIsDisplayed().fetchSemanticsNode().boundsInRoot
            assertTrue("$locale $width×$height topics must use the native left edge", topics.left < screen.left + screen.width * .15f)
            assertTrue("$locale $width×$height settings must use the native right edge", settings.right > screen.right - screen.width * .15f)
            assertTrue("$locale $width×$height composer must use the native right edge", end.right > screen.right - screen.width * .15f)
            assertTrue(end.bottom <= screen.bottom)
            val image = frame.captureToImage().asAndroidBitmap()
            java.io.File(context.cacheDir, "li-tablet-voice-$locale-$width-$height.png").outputStream().use {
                image.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it)
            }
        }
        compose.runOnIdle { assertEquals(0, starts) }
    }
}
