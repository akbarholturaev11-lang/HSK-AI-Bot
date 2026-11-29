package com.pomp.hskai.feature.lesson

import android.content.res.Configuration
import android.graphics.Bitmap
import androidx.activity.ComponentActivity
import androidx.activity.compose.LocalActivityResultRegistryOwner
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.unit.Density
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.PinyinPicker
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompColors
import com.pomp.hskai.core.design.PompTypography
import com.pomp.hskai.core.design.pompColorScheme
import com.pomp.hskai.core.design.components.rememberExitGuard
import com.pomp.hskai.core.hanzi.CharacterStrokes
import com.pomp.hskai.core.settings.PinyinVisibility
import java.io.File
import java.util.Locale
import org.junit.Assert.assertEquals
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** The actual native sheets, including locale, large type, selection and Back. */
@RunWith(AndroidJUnit4::class)
class LessonAuxiliaryUiTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()
    private val base = InstrumentationRegistry.getInstrumentation().targetContext
    private var language by mutableStateOf("uz")
    private var dark by mutableStateOf(false)
    private var scale by mutableStateOf(1f)
    private var sheet by mutableStateOf("")
    private var pinyin by mutableStateOf(PinyinVisibility.ALL)
    private var closes = 0
    private val evidence = File(base.getExternalFilesDir(null), "lesson-ui-qa")
    private var originalConfiguration: Configuration? = null

    @After @Suppress("DEPRECATION") fun restoreHostConfiguration() {
        originalConfiguration?.let { original ->
            InstrumentationRegistry.getInstrumentation().runOnMainSync {
                compose.activity.resources.updateConfiguration(original, compose.activity.resources.displayMetrics)
            }
        }
    }

    @Test @Suppress("DEPRECATION") fun settingsAndWriterSheetsFitAndDismissWithoutLosingTheirContext() {
        originalConfiguration = Configuration(compose.activity.resources.configuration)
        evidence.mkdirs()
        compose.setContent {
            val configuration = Configuration(LocalConfiguration.current).apply {
                setLocale(Locale.forLanguageTag(language))
            }
            val local = base.createConfigurationContext(configuration)
            val density = LocalDensity.current.density
            SideEffect { PompColors.useDarkTheme(dark) }
            CompositionLocalProvider(LocalContext provides local, LocalConfiguration provides configuration,
                LocalDensity provides Density(density, scale), LocalActivityResultRegistryOwner provides compose.activity) {
                MaterialTheme(colorScheme = pompColorScheme(dark, PompColors.paletteFor(dark)), typography = PompTypography) {
                    Box(Modifier.fillMaxSize()) {
                        val requestExit = rememberExitGuard(sheet == "exit-guard", R.string.lesson_exit_title,
                            R.string.lesson_exit_body, onExit = { closes++; sheet = "" })
                        LaunchedEffect(sheet) { if (sheet == "exit-guard") requestExit() }
                        when (sheet) {
                            "settings" -> PinyinPicker(pinyin, { pinyin = it }, { closes++; sheet = "" }, onExit = {})
                            "writer-loading", "writer-fallback", "writer-strokes" -> HanziWriterSheet(
                                hanzi = "一", pinyin = "yī", meaning = when(language) { "ru" -> "один"; "tg" -> "як"; else -> "bir" },
                                characters = listOf("一"), index = 0,
                                strokes = if (sheet == "writer-strokes") CharacterStrokes(
                                    listOf("M100 400 L900 400 L900 480 L100 480 Z"),
                                    listOf(listOf(Offset(100f, 440f), Offset(900f, 440f))),
                                ) else null,
                                isLoading = sheet == "writer-loading", onShowCharacter = {},
                                onDismiss = { closes++; sheet = "" },
                            )
                        }
                    }
                }
            }
        }
        val records = mutableListOf<String>()
        for (locale in listOf("uz", "ru", "tg")) for (night in listOf(false, true)) for (large in listOf(false, true)) {
            compose.runOnIdle {
                language = locale; dark = night; scale = if (large) 2f else 1f
                // Native dialog windows obtain resources from their Activity.
                val config = Configuration(originalConfiguration!!).apply {
                    setLocale(Locale.forLanguageTag(locale)); fontScale = scale
                }
                compose.activity.resources.updateConfiguration(config, compose.activity.resources.displayMetrics)
            }
            for (name in listOf("settings", "writer-loading", "writer-fallback", "writer-strokes", "exit-guard")) {
                compose.runOnIdle { sheet = name }
                compose.waitUntil(5_000) { compose.onAllNodes(isDialog()).fetchSemanticsNodes().isNotEmpty() }
                compose.waitForIdle()
                if (name == "settings") {
                    val config = Configuration(base.resources.configuration).apply { setLocale(Locale.forLanguageTag(locale)) }
                    val off = base.createConfigurationContext(config).getString(R.string.hsk_course_pinyin_settings_off)
                    compose.onNodeWithText(off).performScrollTo().performClick().assertIsSelected()
                    assertEquals(PinyinVisibility.OFF, pinyin)
                }
                val prefix = "$locale-${if (night) "dark" else "light"}-${if (large) "200" else "100"}-$name"
                fun save(suffix: String) {
                    val file = "$prefix-$suffix.png"
                    compose.onNode(isDialog()).captureToImage().asAndroidBitmap().let { bitmap ->
                        File(evidence, file).outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
                    }
                    records += file
                }
                save("top")
                val scrolls = compose.onAllNodes(hasScrollAction())
                scrolls.fetchSemanticsNodes().indices.forEach { index ->
                    scrolls[index].performSemanticsAction(SemanticsActions.ScrollBy) { it(0f, 10_000f) }
                }
                save("bottom")
                val before = closes
                InstrumentationRegistry.getInstrumentation().sendKeyDownUpSync(android.view.KeyEvent.KEYCODE_BACK)
                if (name == "exit-guard") {
                    compose.waitUntil(5_000) { compose.onAllNodes(isDialog()).fetchSemanticsNodes().isEmpty() }
                    assertEquals(before, closes)
                    compose.runOnIdle { sheet = "" }
                } else compose.waitUntil(5_000) { closes == before + 1 }
                assertEquals("", sheet)
            }
        }
        File(evidence, "screens-auxiliary.txt").writeText(records.joinToString("\n"))
    }
}
