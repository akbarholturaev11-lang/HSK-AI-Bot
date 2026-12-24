package com.pomp.hskai.core.time

import com.pomp.hskai.data.api.AndroidInboxResponse
import com.pomp.hskai.data.api.InboxNoticeDto
import com.pomp.hskai.feature.profile.inboxRows
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class ServerTimeTest {
    @Test fun `Z and an offset are the same moment`() {
        val moment = serverInstant("2026-12-24T19:00:00.123456Z")
        assertEquals(moment, serverInstant("2026-12-24T19:00:00.123456+00:00"))
        assertEquals(moment, serverInstant("2026-12-25T00:00:00.123456+05:00"))
    }

    @Test fun `what is no moment is refused`() {
        for (raw in listOf(null, "", "2026-12-24", "2026-12-24T19:00:00", "soon"))
            assertThrows(raw.toString(), Exception::class.java) { serverInstant(raw) }
    }

    /**
     * Before Android 14 `Instant.parse` throws on `+00:00`, and the caller's fallback hid it: no days left of a
     * trial, no date on a message. This machine's Java reads both, so only the source can show it.
     */
    @Test fun `no screen reads a server time any other way`() {
        val main = File("src/main/java")
        val other = main.walkTopDown().filter { it.extension == "kt" && it.name != "ServerTime.kt" }
            .filter { Regex("""(?<!\w)Instant\.parse\(""").containsMatchIn(it.readText()) }
            .map { it.relativeTo(main).path }.toList()
        assertEquals(emptyList<String>(), other)
    }

    @Test fun `messages stay newest first whatever the offset`() {
        val feed = AndroidInboxResponse(true, notifications = listOf(
            InboxNoticeDto(1, createdAt = "2026-12-24T09:00:00+00:00"),
            InboxNoticeDto(2, createdAt = "2026-12-24T13:30:00+05:00"),
            InboxNoticeDto(3, createdAt = "2026-12-24T10:00:00Z"),
        ))
        assertEquals(listOf("course-3", "course-1", "course-2"), inboxRows(feed, externalCheckout = true).map { it.id })
    }
}
