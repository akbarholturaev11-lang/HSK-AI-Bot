package com.pomp.hskai.feature.update

import org.junit.Assert.assertEquals
import org.junit.Test

/** 1.7.36 and older asked Android 8 to 11 for a foreground notification they did not have: no download ever began. */
class UpdateDownloadRequestTest {
    private val release = UpdateRelease("1.7.38", 69, "https://example.com/hsk-ai.apk", 10L)

    @Test
    fun `only Android 12 and later are asked to hurry the download`() {
        for (sdk in 26..30) assertEquals("API $sdk", false, UpdateDownload.request(release, sdk).workSpec.expedited)
        for (sdk in 31..36) assertEquals("API $sdk", true, UpdateDownload.request(release, sdk).workSpec.expedited)
    }
}
