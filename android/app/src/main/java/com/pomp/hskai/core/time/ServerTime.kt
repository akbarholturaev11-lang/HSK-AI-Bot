package com.pomp.hskai.core.time

import java.time.Instant
import java.time.OffsetDateTime

/**
 * A moment the server wrote: `Z` or `+00:00`, one and the same to it.
 *
 * Before Android 14 `Instant.parse` reads only the first and throws the other away, so nothing in the
 * app reads a server time with it (`ServerTimeTest` keeps it so). Throws on anything that is no moment.
 */
internal fun serverInstant(value: String?): Instant = OffsetDateTime.parse(value.orEmpty()).toInstant()
