package com.aiagentshq.mobile

import org.json.JSONObject
import java.net.CookieManager
import java.net.CookiePolicy
import java.net.HttpURLConnection
import java.net.URI
import java.net.URLEncoder
import java.net.URL

/**
 * Small same-origin session client matching the backend's HttpOnly session
 * cookie + readable CSRF cookie contract. Credentials are never persisted.
 */
class ApiClient(context: android.content.Context) {
    private val preferences = context.getSharedPreferences("aihq_mobile", android.content.Context.MODE_PRIVATE)
    private val cookieManager = CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER)

    var baseUrl: String
        get() = preferences.getString("api_base_url", "") ?: ""
        set(value) {
            val normalized = value.trim().trimEnd('/')
            if (normalized != baseUrl) cookieManager.cookieStore.removeAll()
            preferences.edit().putString("api_base_url", normalized).apply()
        }

    /** Clear in-memory session cookies after an explicit sign-out. */
    fun clearSession() {
        cookieManager.cookieStore.removeAll()
    }

    private fun endpoint(path: String): URL {
        val base = baseUrl.trim().trimEnd('/')
        val parsed = URI(base)
        require(parsed.scheme == "https" || (BuildConfig.DEBUG && parsed.scheme == "http")) {
            "Use your HTTPS API address. HTTP is allowed only in debug builds."
        }
        require(!parsed.host.isNullOrBlank() && parsed.userInfo == null &&
            parsed.query == null && parsed.fragment == null &&
            (parsed.rawPath.isNullOrEmpty() || parsed.rawPath == "/")) {
            "Enter a valid server origin without credentials, a path, query parameters or fragments."
        }
        validateApiRequestPath(path)
        return URL(base + path)
    }

    private fun csrfToken(): String? {
        val base = baseUrl.trim().trimEnd('/')
        val uri = URI(base)
        return cookieManager.cookieStore.get(uri)
            .firstOrNull { it.name == "aihq_csrf" }?.value
    }

    fun request(path: String, method: String = "GET", body: JSONObject? = null, extraHeaders: Map<String, String> = emptyMap()): JSONObject {
        val url = endpoint(path)
        val connection = (url.openConnection() as HttpURLConnection).apply {
            requestMethod = method
            connectTimeout = 12_000
            readTimeout = 15_000
            // Authenticated API responses must never be retained by an HTTP cache.
            useCaches = false
            // Never forward session or one-time bootstrap headers across redirects.
            instanceFollowRedirects = false
            setRequestProperty("Accept", "application/json")
            extraHeaders.forEach { (name, value) -> setRequestProperty(name, value) }
            if (body != null) {
                doOutput = true
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
            }
            if (method !in listOf("GET", "HEAD", "OPTIONS")) {
                csrfToken()?.let { setRequestProperty("X-CSRF-Token", it) }
            }
            cookieManager.get(url.toURI(), requestProperties).forEach { (key, values) ->
                values.forEach { setRequestProperty(key, it) }
            }
        }
        try {
            if (body != null) connection.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            val headers = connection.headerFields.filterKeys { it != null }
            cookieManager.put(url.toURI(), headers)
            val responseCode = connection.responseCode
            if (responseCode == 401) {
                // A rejected session must not remain available for later requests.
                cookieManager.cookieStore.removeAll()
            }
            val stream = if (responseCode in 200..299) connection.inputStream else connection.errorStream
            val text = readBoundedUtf8(stream)
            val json = try {
                if (text.isBlank()) JSONObject() else JSONObject(text)
            } catch (_: Exception) {
                if (responseCode !in 200..299) {
                    throw IllegalStateException("Server returned an unreadable error response (HTTP ${responseCode}).")
                }
                throw IllegalStateException("Server returned an unexpected response. Check that the API URL points to the backend.")
            }
            if (responseCode !in 200..299) {
                val detail = json.opt("detail")
                val safeDetail = when (detail) {
                    is String -> detail.take(300)
                    is JSONObject -> detail.optString("message", "Request rejected").take(300)
                    else -> "Request rejected"
                }
                throw IllegalStateException("$safeDetail (HTTP ${responseCode})")
            }
            return json
        } finally {
            connection.disconnect()
        }
    }

    fun login(email: String, password: String) = request(
        "/api/v1/auth/login", "POST",
        JSONObject().put("email", email.trim()).put("password", password)
    )

    fun health() = request("/health")
    fun owner() = request("/api/v1/auth/me")
    fun bootstrapOwner(email: String, password: String, secret: String) = request(
        "/api/v1/auth/bootstrap", "POST",
        JSONObject().put("email", email.trim()).put("password", password),
        mapOf("X-Bootstrap-Secret" to secret)
    )
    fun summary() = request("/api/v1/monitoring/summary")
    fun permissionGrants() = request("/api/v1/permissions/grants")
    fun ownerApprovals() = request("/api/v1/permissions/approvals")
    fun createPermissionGrant(actorType: String, actorId: String, action: String, resource: String) = request(
        "/api/v1/permissions/grants", "POST", JSONObject()
            .put("actor_type", actorType).put("actor_id", actorId.trim())
            .put("action", action.trim()).put("resource", resource.trim())
    )
    fun revokePermissionGrant(grantId: Int) = request(
        "/api/v1/permissions/grants/${grantId}", "DELETE"
    )
    fun createOwnerApproval(
        actorType: String, actorId: String, action: String, resource: String,
        expiresInMinutes: Int = 10
    ) = request(
        "/api/v1/permissions/approvals", "POST", JSONObject()
            .put("actor_type", actorType).put("actor_id", actorId.trim())
            .put("action", action.trim()).put("resource", resource.trim())
            .put("expires_in_minutes", expiresInMinutes)
    )
    fun auditEvents() = request("/api/v1/audit-events")
    fun agents() = request("/api/v1/registry")
    fun tasks() = request("/api/v1/tasks")
    fun knowledge(query: String = "") = request(
        "/api/v1/knowledge?limit=100" + if (query.isBlank()) "" else "&q=" + URLEncoder.encode(query.trim(), "UTF-8")
    )
    fun createKnowledge(title: String, content: String, category: String, sensitivity: String) = request(
        "/api/v1/knowledge", "POST", JSONObject()
            .put("title", title.trim()).put("content", content.trim())
            .put("category", category.trim()).put("sensitivity", sensitivity)
    )
    fun provisionCredential(agentId: String, ttlDays: Int = 30) = request(
        "/api/v1/registry/${encodeApiPathSegment(agentId)}/credentials", "POST", JSONObject().put("ttl_days", ttlDays)
    )
    fun updateAgentStatus(agentId: String, status: String) = request(
        "/api/v1/registry/${encodeApiPathSegment(agentId)}/status", "PATCH", JSONObject().put("status", status)
    )
    fun revokeCredential(agentId: String) = request("/api/v1/registry/${encodeApiPathSegment(agentId)}/credentials", "DELETE")
    fun createTask(agentId: String, title: String, inputText: String) = request(
        "/api/v1/tasks", "POST",
        JSONObject().put("agent_id", agentId.trim())
            .put("title", title.trim()).put("input_text", inputText.trim())
    )
    fun cancelTask(taskId: String) = request("/api/v1/tasks/${encodeApiPathSegment(taskId)}/cancel", "POST", JSONObject())
    fun bootstrapRegistry() = request("/api/v1/registry/bootstrap", "POST", JSONObject())
    fun logout() = request("/api/v1/auth/logout", "POST", JSONObject())
}
