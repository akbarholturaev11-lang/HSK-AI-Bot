package com.pomp.hskai.feature.limit

import android.content.res.Configuration
import android.graphics.Bitmap
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.Density
import androidx.test.platform.app.InstrumentationRegistry
import com.pomp.hskai.R
import com.pomp.hskai.core.design.PompHskAiTheme
import com.pomp.hskai.data.api.ProOfferDto
import java.io.File
import java.time.Instant
import java.util.Locale
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class ProOfferSheetTest {
    @get:Rule val compose = createComposeRule()
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    @Test fun uzbek() = sheet("uz", "trial", 1f)
    @Test fun russian() = sheet("ru", "trial", 1f)
    @Test fun tajik() = sheet("tg", "trial", 1f)
    @Test fun price() = sheet("uz", "price", 1f)
    @Test fun largeTextKeepsEveryActionReachable() = sheet("ru", "trial", 2f)

    @Test fun aVideoStandsBetweenProAndLater() = sheet("ru", "trial", 1f, video = true)

    private fun sheet(language: String, kind: String, fontScale: Float, video: Boolean = false) {
        val copy = context.createConfigurationContext(Configuration(context.resources.configuration).apply {
            setLocale(Locale.forLanguageTag(language))
        })
        val taps = mutableListOf<String>()
        compose.setContent {
            CompositionLocalProvider(LocalContext provides copy, LocalConfiguration provides copy.resources.configuration,
                LocalDensity provides Density(LocalDensity.current.density, fontScale)) {
                PompHskAiTheme {
                    ProOfferSheet(
                        ProOfferDto("lesson_limit", kind, Instant.now().plusSeconds(86_400).toString(), practice = true),
                        busy = false, failed = false, onAccept = { taps += "accept" }, onLater = { taps += "later" },
                        onPractice = { taps += "practice" },
                        onWatch = { taps += "watch"; Unit }.takeIf { video },
                    )
                }
            }
        }
        compose.onNodeWithText(copy.getString(R.string.hsk_course_pro_offer_title)).assertIsDisplayed()
        compose.onNodeWithTag("pro-offer-sheet").captureToImage().asAndroidBitmap().let { image ->
            File(context.getExternalFilesDir(null), "pro-offer-$kind-$language-$fontScale.png").outputStream().use {
                image.compress(Bitmap.CompressFormat.PNG, 100, it)
            }
        }
        compose.onNodeWithText(copy.getString(R.string.hsk_course_pro_offer_practice)).performScrollTo().performClick()
        compose.onNodeWithTag("pro-offer-go").performScrollTo().performClick()
        if (video) compose.onNodeWithTag("pro-offer-watch").performScrollTo().performClick()
        compose.onNodeWithTag("pro-offer-later").performScrollTo().performClick()
        compose.runOnIdle { assertEquals(listOfNotNull("practice", "accept", "watch".takeIf { video }, "later"), taps) }
    }
}
