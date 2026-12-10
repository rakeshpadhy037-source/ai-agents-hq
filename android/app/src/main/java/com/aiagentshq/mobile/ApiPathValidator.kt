package com.aiagentshq.mobile

import java.net.URI
import java.util.Locale

/**
 * Validates relative API paths before they are combined with the configured
 * same-origin backend URL. Query strings are allowed for bounded API filters.
 */
internal fun validateApiRequestPath(path: String) {
    val apiPath = try {
        URI(path)
    } catch (_: Exception) {
        throw IllegalArgumentException("Invalid API request path.")
    }
    val rawPath = apiPath.rawPath.orEmpty()
    val lowerPath = rawPath.lowercase(Locale.ROOT)
    require(!apiPath.isAbsolute && apiPath.rawAuthority == null &&
        rawPath.startsWith("/") && !rawPath.startsWith("//") &&
        rawPath.split('/').none { it == ".." } &&
        !lowerPath.contains("%2e") && !lowerPath.contains("%2f") &&
        !lowerPath.contains("%5c") && '\\' !in rawPath &&
        apiPath.rawFragment == null) {
        "Invalid API request path."
    }
}

/**
 * Encodes one dynamic URL path segment without allowing callers to inject
 * additional path segments or query/fragment delimiters.
 */
internal fun encodeApiPathSegment(value: String): String {
    require(value.isNotBlank() && value != "." && value != ".." &&
        '/' !in value && value.none { it.code == 92 }) {
        "Invalid API path identifier."
    }
    return java.net.URLEncoder.encode(value, Charsets.UTF_8.name())
        .replace("+", "%20")
}
