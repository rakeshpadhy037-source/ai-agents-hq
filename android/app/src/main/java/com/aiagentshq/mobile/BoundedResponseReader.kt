package com.aiagentshq.mobile

import java.io.ByteArrayOutputStream
import java.io.InputStream

/**
 * Reads an API response with a strict byte limit to avoid unbounded memory use
 * when a server or intermediary returns an unexpectedly large payload.
 */
internal fun readBoundedUtf8(input: InputStream?, maxBytes: Int = 1_048_576): String {
    require(maxBytes >= 0) { "Maximum response size must not be negative." }
    if (input == null) return ""

    val output = ByteArrayOutputStream(minOf(maxBytes, 8_192))
    val buffer = ByteArray(8_192)
    var total = 0
    input.use { stream ->
        while (true) {
            val count = stream.read(buffer)
            if (count < 0) break
            if (total + count > maxBytes) {
                throw IllegalStateException("Server response exceeded the allowed size limit.")
            }
            output.write(buffer, 0, count)
            total += count
        }
    }
    return output.toString(Charsets.UTF_8.name())
}
