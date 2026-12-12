package com.aiagentshq.mobile

import java.io.ByteArrayInputStream
import java.io.IOException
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
    fun rejectsResponseLargerThanConfiguredLimitAndClosesStream() {
        val input = object : ByteArrayInputStream("12345".toByteArray(Charsets.UTF_8)) {
            var closed = false

            override fun close() {
                closed = true
                super.close()
            }
        }

        assertThrows(IllegalStateException::class.java) {
            readBoundedUtf8(input, 4)
        }
        assertTrue(input.closed)
    }

    @Test
    fun closesStreamWhenReadingFails() {
        val input = object : ByteArrayInputStream(byteArrayOf(1)) {
            var closed = false

            override fun read(buffer: ByteArray, offset: Int, length: Int): Int {
                throw IOException("simulated network read failure")
            }

            override fun close() {
                closed = true
                super.close()
            }
        }

        assertThrows(IOException::class.java) {
            readBoundedUtf8(input, 8)
        }
        assertTrue(input.closed)
    }

    @Test
    fun rejectsNegativeSizeLimit() {
        assertThrows(IllegalArgumentException::class.java) {
            readBoundedUtf8(ByteArrayInputStream(byteArrayOf()), -1)
        }
    }
}
