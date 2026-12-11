package com.aiagentshq.mobile

import java.io.ByteArrayInputStream
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class BoundedResponseReaderTest {
    @Test
    fun readsUtf8ResponseWithinLimit() {
        val input = ByteArrayInputStream("hello 🌍".toByteArray(Charsets.UTF_8))
        assertEquals("hello 🌍", readBoundedUtf8(input, 32))
    }

    @Test
    fun acceptsResponseExactlyAtConfiguredLimitAndClosesStream() {
        val input = object : ByteArrayInputStream("1234".toByteArray(Charsets.UTF_8)) {
            var closed = false

            override fun close() {
                closed = true
                super.close()
            }
        }

        assertEquals("1234", readBoundedUtf8(input, 4))
        assertTrue(input.closed)
    }

    @Test
    fun returnsEmptyTextForMissingResponseStream() {
        assertEquals("", readBoundedUtf8(null))
    }

    @Test
    fun rejectsResponseLargerThanConfiguredLimit() {
        val input = ByteArrayInputStream("12345".toByteArray(Charsets.UTF_8))
        assertThrows(IllegalStateException::class.java) {
            readBoundedUtf8(input, 4)
        }
    }

    @Test
    fun rejectsNegativeSizeLimit() {
        assertThrows(IllegalArgumentException::class.java) {
            readBoundedUtf8(ByteArrayInputStream(byteArrayOf()), -1)
        }
    }
}
