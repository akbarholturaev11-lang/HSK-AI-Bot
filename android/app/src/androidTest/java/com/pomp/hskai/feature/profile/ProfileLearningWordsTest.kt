package com.pomp.hskai.feature.profile

import android.content.res.Configuration
import android.graphics.Bitmap
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertWidthIsEqualTo
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.Density
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.data.api.LoopCollectionDto
import com.pomp.hskai.data.api.LoopCollectionScopeDto
import com.pomp.hskai.data.api.LoopSkillCountDto
import com.pomp.hskai.data.api.LoopWordDto
import com.pomp.hskai.data.api.LoopWordModeDto
import java.io.File
import java.util.Locale
import kotlin.math.roundToInt
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** «So'zlarim» in Profile (task 3.4): one main number, the due words, refresh and review. */
@RunWith(AndroidJUnit4::class)
class ProfileLearningWordsTest {
    @get:Rule val compose = createComposeRule()
    private val base = InstrumentationRegistry.getInstrumentation().targetContext
    private val evidence = File(base.getExternalFilesDir(null), "learning-loop-qa")

    private val language = mutableStateOf("uz")
    private val width = mutableStateOf(390)
    private val words = mutableStateOf(collection())
    private val loading = mutableStateOf(false)
    private var refreshes = 0
    private var reviews = 0

    private fun strings(tag: String) = base.createConfigurationContext(
        Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag(tag)) },
    ).resources

    private fun render() {
        compose.setContent {
            val tag = language.value
            val phone = width.value
            val deviceDensity = LocalDensity.current
            val fittedDensity = minOf(deviceDensity.density, base.resources.displayMetrics.widthPixels.toFloat() / phone)
            val localized = remember(tag, phone, fittedDensity, deviceDensity.fontScale) {
                base.createConfigurationContext(Configuration(base.resources.configuration).apply {
                    setLocale(Locale.forLanguageTag(tag))
                    screenWidthDp = phone
                    densityDpi = (fittedDensity * 160).roundToInt()
                })
            }
            CompositionLocalProvider(
                LocalContext provides localized,
                LocalConfiguration provides localized.resources.configuration,
                LocalDensity provides Density(fittedDensity, deviceDensity.fontScale),
            ) {
                PompHskAiTheme {
                    Box(Modifier.width(width.value.dp).testTag("words-viewport").padding(16.dp)) {
                        ProfileLearningWords(
                            words = words.value,
                            loading = loading.value,
                            onRefresh = { refreshes++ },
                            onReview = { reviews++ },
                        )
                    }
                }
            }
        }
    }

    @Test fun showsTheCountScopeAndDueWordsWithOneReviewAction() {
        render()
        compose.onNodeWithText("40").assertIsDisplayed()
        compose.onNodeWithText("/ 150").assertIsDisplayed()
        compose.onNodeWithText("谢谢").assertIsDisplayed()
        compose.onNodeWithText("xièxie").assertIsDisplayed()
        compose.onNodeWithText("Rahmat").assertIsDisplayed()
        // Words not due are not listed.
        assertEquals(0, compose.onAllNodesWithText("再见").fetchSemanticsNodes().size)
        compose.onNodeWithTag("profile-words-review").performClick()
        compose.onNodeWithTag("profile-words-refresh").performClick()
        assertEquals(1, reviews)
        assertEquals(1, refreshes)
        compose.runOnIdle { loading.value = true }
        compose.onNodeWithTag("profile-words-refresh").assertIsNotEnabled()
    }

    @Test fun aBoundedHistoryReadsAsALowerBoundAndAnEmptyOneSaysSo() {
        words.value = collection().copy(scope = collection().scope.copy(receiptHistory = "bounded"))
        render()
        compose.onNodeWithText("≥40").assertIsDisplayed()
        compose.runOnIdle { words.value = LoopCollectionDto(scope = LoopCollectionScopeDto(level = "hsk1"), vocabularyWords = 150) }
        compose.onNodeWithText(strings("uz").getString(R.string.hsk_course_learning_loop_words_empty)).assertIsDisplayed()
    }

    @Test fun nativeEvidenceInEachLanguageAndWidth() {
        evidence.mkdirs()
        render()
        for (tag in listOf("uz", "ru", "tg")) for (phone in listOf(320, 430)) {
            compose.runOnIdle { language.value = tag; width.value = phone }
            compose.waitForIdle()
            compose.onNodeWithTag("words-viewport").assertWidthIsEqualTo(phone.dp)
            val bitmap = compose.onNodeWithTag("profile-words").captureToImage().asAndroidBitmap()
            File(evidence, "$tag-$phone-profile-words.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
    }

    private fun collection() = LoopCollectionDto(
        scope = LoopCollectionScopeDto(level = "hsk1"),
        vocabularyWords = 150,
        exposedWords = 40,
        skillCounts = mapOf("recognition_choice" to LoopSkillCountDto(assessedWords = 12)),
        items = listOf(
            LoopWordDto("谢谢", "xièxie", "Rahmat", mapOf("recognition_choice" to LoopWordModeDto(dueForReview = true))),
            LoopWordDto("再见", "zàijiàn", "Xayr", mapOf("recognition_choice" to LoopWordModeDto(dueForReview = false))),
        ),
    )
}
