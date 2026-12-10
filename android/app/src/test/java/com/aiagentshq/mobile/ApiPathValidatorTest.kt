package com.aiagentshq.mobile

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class ApiPathValidatorTest {
    @Test
    fun acceptsApiPathWithEncodedSearchQuery() {
        validateApiRequestPath("/api/v1/knowledge?limit=100&q=agent%20security")
    }

    @Test
    fun acceptsRootHealthPath() {
        validateApiRequestPath("/health")
    }

    @Test
    fun rejectsAbsoluteAndAuthorityPaths() {
        assertThrows(IllegalArgumentException::class.java) {
            validateApiRequestPath("https://attacker.example/collect")
        }
        assertThrows(IllegalArgumentException::class.java) {
            validateApiRequestPath("//attacker.example/collect")
        }
    }

    @Test
    fun rejectsTraversalAndEncodedSeparators() {
        listOf(
            "/api/../admin",
            "/api/%2e%2e/admin",
            "/api%2f..%2fadmin",
            "/api/%5cadmin"
        ).forEach { path ->
            assertThrows(IllegalArgumentException::class.java) {
                validateApiRequestPath(path)
            }
        }
    }

    @Test
    fun rejectsFragmentsAndMalformedUris() {
        assertThrows(IllegalArgumentException::class.java) {
            validateApiRequestPath("/api/v1/tasks#fragment")
        }
        assertThrows(IllegalArgumentException::class.java) {
            validateApiRequestPath("/api/%zz")
        }
    }
    @Test
    fun encodesSafeDynamicPathSegments() {
        assertEquals("agent-123", encodeApiPathSegment("agent-123"))
        assertEquals("name%20with%20spaces", encodeApiPathSegment("name with spaces"))
        assertEquals("a%3Fb%23c", encodeApiPathSegment("a?b#c"))
    }

    @Test
    fun rejectsEmptyAndPathInjectingIdentifiers() {
        listOf("", " ", ".", "..", "a/b", "a${92.toChar()}b").forEach { value ->
            assertThrows(IllegalArgumentException::class.java) {
                encodeApiPathSegment(value)
            }
        }
    }

}
