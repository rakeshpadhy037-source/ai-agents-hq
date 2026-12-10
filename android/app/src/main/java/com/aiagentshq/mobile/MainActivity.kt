package com.aiagentshq.mobile

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

private val Ink = Color(0xFF10151D)
private val Panel = Color(0xFF1B2430)
private val Accent = Color(0xFF66D9C2)
private val Muted = Color(0xFF9AA8B7)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val api = ApiClient(this)
        setContent { MaterialTheme(colorScheme = darkColorScheme(
            primary = Accent, background = Ink, surface = Panel,
            onPrimary = Ink, onBackground = Color.White, onSurface = Color.White
        )) { AgentsHqApp(api) } }
    }
}

@Composable
private fun AgentsHqApp(api: ApiClient) {
    val scope = rememberCoroutineScope()
    val clipboardManager = LocalClipboardManager.current
    var baseUrl by remember { mutableStateOf(api.baseUrl) }
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var confirmPassword by remember { mutableStateOf("") }
    var bootstrapSecret by remember { mutableStateOf("") }
    var bootstrapMode by remember { mutableStateOf(false) }
    var signedIn by remember { mutableStateOf(false) }
    var ownerEmail by remember { mutableStateOf("") }
    var selectedTab by remember { mutableStateOf(0) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf("") }
    var notice by remember { mutableStateOf("") }
    var summary by remember { mutableStateOf(JSONObject()) }
    var agents by remember { mutableStateOf(emptyList<JSONObject>()) }
    var tasks by remember { mutableStateOf(emptyList<JSONObject>()) }
    var grants by remember { mutableStateOf(emptyList<JSONObject>()) }
    var approvals by remember { mutableStateOf(emptyList<JSONObject>()) }
    var auditEvents by remember { mutableStateOf(emptyList<JSONObject>()) }
    var knowledgeRecords by remember { mutableStateOf(emptyList<JSONObject>()) }
    var credentialAgentId by remember { mutableStateOf("") }
    var oneTimeCredential by remember { mutableStateOf("") }

    fun launchRequest(block: suspend () -> Unit) {
        scope.launch {
            busy = true
            error = ""
            notice = ""
            try { block() } catch (e: Exception) { error = e.message ?: "Something went wrong" }
            finally { busy = false }
        }
    }

    suspend fun refreshAllData() {
        val results = withContext(Dispatchers.IO) {
            val core = Triple(api.summary(), api.agents(), api.tasks())
            val security = Triple(api.permissionGrants(), api.ownerApprovals(), api.auditEvents())
            Pair(core, security)
        }
        summary = results.first.first
        agents = results.first.second.optJSONArray("agents")?.let { a ->
            (0 until a.length()).map { a.getJSONObject(it) }
        } ?: emptyList()
        tasks = results.first.third.optJSONArray("tasks")?.let { a ->
            (0 until a.length()).map { a.getJSONObject(it) }
        } ?: emptyList()
        grants = results.second.first.optJSONArray("grants")?.let { a ->
            (0 until a.length()).map { a.getJSONObject(it) }
        } ?: emptyList()
        approvals = results.second.second.optJSONArray("approvals")?.let { a ->
            (0 until a.length()).map { a.getJSONObject(it) }
        } ?: emptyList()
        auditEvents = results.second.third.optJSONArray("events")?.let { a ->
            (0 until a.length()).map { a.getJSONObject(it) }
        } ?: emptyList()
        val knowledge = withContext(Dispatchers.IO) { api.knowledge() }
        knowledgeRecords = knowledge.optJSONArray("records")?.let { a ->
            (0 until a.length()).map { a.getJSONObject(it) }
        } ?: emptyList()
    }

    fun refreshAll() { launchRequest { refreshAllData() } }

    Surface(Modifier.fillMaxSize(), color = Ink) {
      Box(Modifier.fillMaxSize()) {
        if (!signedIn) {
            LoginScreen(
                baseUrl = baseUrl, onBaseUrl = { baseUrl = it; api.baseUrl = it },
                email = email, onEmail = { email = it },
                password = password, onPassword = { password = it },
                confirmPassword = confirmPassword, onConfirmPassword = { confirmPassword = it },
                bootstrapSecret = bootstrapSecret, onBootstrapSecret = { bootstrapSecret = it },
                bootstrapMode = bootstrapMode, onBootstrapMode = { bootstrapMode = it; if (!it) { bootstrapSecret = ""; confirmPassword = "" }; error = "" },
                busy = busy, error = error, notice = notice,
                onTestConnection = {
                    launchRequest {
                        val health = withContext(Dispatchers.IO) { api.health() }
                        notice = "Connected: ${health.optString("service", "API server")} is reachable."
                    }
                },
                onLogin = {
                    launchRequest {
                        withContext(Dispatchers.IO) { api.login(email, password); api.owner() }
                            .also { ownerEmail = it.optString("email", email) }
                        password = ""
                        signedIn = true
                        refreshAllData()
                    }
                },
                onBootstrap = {
                    launchRequest {
                        withContext(Dispatchers.IO) {
                            api.bootstrapOwner(email, password, bootstrapSecret)
                            api.owner()
                        }.also { ownerEmail = it.optString("email", email) }
                        password = ""
                        confirmPassword = ""
                        bootstrapSecret = ""
                        bootstrapMode = false
                        signedIn = true
                        refreshAllData()
                    }
                }
            )
        } else {
            Column(Modifier.fillMaxSize()) {
                Row(
                    Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 18.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text("AI AGENTS HQ", color = Accent, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.Bold)
                        Text("Command Center", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                        Text(ownerEmail, color = Muted, style = MaterialTheme.typography.labelSmall)
                    }
                    IconButton(onClick = { refreshAll() }) { Icon(Icons.Default.Refresh, "Refresh", tint = Accent) }
                }
                if (error.isNotBlank()) MessageBanner(error, true)
                if (notice.isNotBlank()) MessageBanner(notice, false)
                Box(Modifier.weight(1f).fillMaxWidth()) {
                    when (selectedTab) {
                        0 -> DashboardScreen(summary, agents.size, tasks.size, busy,
                            onRefresh = { refreshAll() },
                            onBootstrap = {
                                launchRequest {
                                    val r = withContext(Dispatchers.IO) { api.bootstrapRegistry() }
                                    notice = "108-role catalogue ready. Added ${r.optInt("inserted")} roles."
                                    refreshAllData()
                                }
                            })
                        1 -> AgentsScreen(
                            agents = agents,
                            onRefresh = { refreshAll() },
                            onProvision = { agentId ->
                                launchRequest {
                                    val result = withContext(Dispatchers.IO) { api.provisionCredential(agentId) }
                                    notice = "Credential created for $agentId. Copy it now; it will not be shown again."
                                    credentialAgentId = agentId
                                    oneTimeCredential = result.optString("credential")
                                }
                            },
                            onStatusChange = { agentId, status ->
                                launchRequest {
                                    withContext(Dispatchers.IO) { api.updateAgentStatus(agentId, status) }
                                    notice = "$agentId status changed to $status."
                                    refreshAllData()
                                }
                            },
                            onRevoke = { agentId ->
                                launchRequest {
                                    val result = withContext(Dispatchers.IO) { api.revokeCredential(agentId) }
                                    notice = "Revoked ${result.optInt("revoked")} credential(s) for $agentId."
                                    refreshAllData()
                                }
                            }
                        )
                        2 -> TasksScreen(
                            tasks = tasks,
                            agents = agents,
                            busy = busy,
                            onRefresh = { refreshAll() },
                            onCreateTask = { agentId, title, inputText ->
                                launchRequest {
                                    val result = withContext(Dispatchers.IO) {
                                        api.createTask(agentId, title, inputText)
                                    }
                                    notice = "Task created: ${result.optString("task_id")}"
                                    refreshAllData()
                                }
                            },
                            onCancelTask = { taskId ->
                                launchRequest {
                                    withContext(Dispatchers.IO) { api.cancelTask(taskId) }
                                    notice = "Task cancelled."
                                    refreshAllData()
                                }
                            }
                        )
                        3 -> SecurityScreen(
                            grants, approvals, auditEvents,
                            onRefresh = { refreshAll() },
                            onCreateGrant = { actorType, actorId, action, resource ->
                                launchRequest {
                                    withContext(Dispatchers.IO) {
                                        api.createPermissionGrant(actorType, actorId, action, resource)
                                    }
                                    notice = "Permission grant created."
                                    refreshAllData()
                                }
                            },
                            onRevokeGrant = { grantId ->
                                launchRequest {
                                    withContext(Dispatchers.IO) { api.revokePermissionGrant(grantId) }
                                    notice = "Permission grant revoked."
                                    refreshAllData()
                                }
                            },
                            onCreateApproval = { actorType, actorId, action, resource, minutes ->
                                launchRequest {
                                    val result = withContext(Dispatchers.IO) {
                                        api.createOwnerApproval(actorType, actorId, action, resource, minutes)
                                    }
                                    notice = "Owner approval issued for ${result.optString("expires_in_minutes")} minutes."
                                    refreshAllData()
                                }
                            },
                            onLogout = {
                                launchRequest {
                                    var logoutFailure: Exception? = null
                                    withContext(Dispatchers.IO) {
                                        try {
                                            api.logout()
                                        } catch (e: Exception) {
                                            logoutFailure = e
                                        } finally {
                                            // Always discard the local session, even when the network is unavailable.
                                            api.clearSession()
                                        }
                                    }
                                    signedIn = false
                                    ownerEmail = ""
                                    oneTimeCredential = ""
                                    credentialAgentId = ""
                                    notice = if (logoutFailure == null) {
                                        "Signed out."
                                    } else {
                                        "Local session cleared. Server sign-out could not be confirmed."
                                    }
                                    logoutFailure?.let { error = it.message ?: "Server sign-out could not be confirmed." }
                                }
                            }
                        )
                        else -> KnowledgeScreen(
                            records = knowledgeRecords,
                            onRefresh = { refreshAll() },
                            onSearch = { query ->
                                launchRequest {
                                    val result = withContext(Dispatchers.IO) { api.knowledge(query) }
                                    knowledgeRecords = result.optJSONArray("records")?.let { a ->
                                        (0 until a.length()).map { a.getJSONObject(it) }
                                    } ?: emptyList()
                                }
                            },
                            onCreate = { title, content, category, sensitivity ->
                                launchRequest {
                                    withContext(Dispatchers.IO) {
                                        api.createKnowledge(title, content, category, sensitivity)
                                    }
                                    notice = "Knowledge record saved."
                                    refreshAllData()
                                }
                            }
                        )
                    }
                }
                NavigationBar(containerColor = Panel) {
                    val items = listOf("Home", "Agents", "Tasks", "Security", "Knowledge")
                    val icons = listOf(Icons.Default.Home, Icons.Default.Groups, Icons.Default.CheckCircle, Icons.Default.Shield, Icons.Default.MenuBook)
                    items.forEachIndexed { index, label ->
                        NavigationBarItem(
                            selected = selectedTab == index,
                            onClick = { selectedTab = index },
                            icon = { Icon(icons[index], label) },
                            label = { Text(label) },
                            colors = NavigationBarItemDefaults.colors(selectedIconColor = Accent, indicatorColor = Accent.copy(alpha = .15f))
                        )
                    }
                }
            }
        }
        if (oneTimeCredential.isNotBlank()) {
            AlertDialog(
                onDismissRequest = { oneTimeCredential = ""; credentialAgentId = "" },
                title = { Text("One-time agent credential") },
                text = {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("$credentialAgentId · save this now. It will not be displayed again.")
                        SelectionContainer { Text(oneTimeCredential, style = MaterialTheme.typography.bodySmall) }
                    }
                },
                confirmButton = {
                    Row {
                        TextButton(onClick = { clipboardManager.setText(AnnotatedString(oneTimeCredential)) }) {
                            Text("Copy credential")
                        }
                        TextButton(onClick = { oneTimeCredential = ""; credentialAgentId = "" }) {
                            Text("Done")
                        }
                    }
                }
            )
        }
        if (busy) LinearProgressIndicator(Modifier.fillMaxWidth().align(Alignment.TopCenter), color = Accent)
      }
    }
}

@Composable
private fun LoginScreen(
    baseUrl: String, onBaseUrl: (String) -> Unit,
    email: String, onEmail: (String) -> Unit,
    password: String, onPassword: (String) -> Unit,
    confirmPassword: String, onConfirmPassword: (String) -> Unit,
    bootstrapSecret: String, onBootstrapSecret: (String) -> Unit,
    bootstrapMode: Boolean, onBootstrapMode: (Boolean) -> Unit,
    busy: Boolean, error: String, notice: String,
    onTestConnection: () -> Unit, onLogin: () -> Unit, onBootstrap: () -> Unit
) {
    Column(
        Modifier.fillMaxSize()
            .verticalScroll(rememberScrollState())
            .imePadding()
            .padding(horizontal = 24.dp, vertical = 24.dp),
        verticalArrangement = Arrangement.Center
    ) {
        Text("AI AGENTS HQ", color = Accent, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.labelLarge)
        Spacer(Modifier.height(8.dp))
        Text("Your workforce.\nYour command.", style = MaterialTheme.typography.headlineLarge, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(8.dp))
        Text("Secure owner access to your 108-role AI workforce.", color = Muted)
        Spacer(Modifier.height(28.dp))
        OutlinedTextField(baseUrl, onBaseUrl, Modifier.fillMaxWidth(), label = { Text("Backend HTTPS URL") }, placeholder = { Text("https://your-api.example") }, singleLine = true)
        Spacer(Modifier.height(12.dp))
        OutlinedTextField(email, onEmail, Modifier.fillMaxWidth(), label = { Text("Owner email") }, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email), singleLine = true)
        Spacer(Modifier.height(12.dp))
        OutlinedTextField(password, onPassword, Modifier.fillMaxWidth(), label = { Text(if (bootstrapMode) "Create owner password (12+ characters)" else "Password") }, visualTransformation = PasswordVisualTransformation(), singleLine = true)
        if (bootstrapMode) {
            Spacer(Modifier.height(12.dp))
            OutlinedTextField(confirmPassword, onConfirmPassword, Modifier.fillMaxWidth(), label = { Text("Confirm owner password") }, visualTransformation = PasswordVisualTransformation(), singleLine = true)
            Spacer(Modifier.height(12.dp))
            OutlinedTextField(bootstrapSecret, onBootstrapSecret, Modifier.fillMaxWidth(), label = { Text("One-time server bootstrap secret") }, visualTransformation = PasswordVisualTransformation(), singleLine = true)
            if (confirmPassword.isNotBlank() && confirmPassword != password) {
                Text("Passwords do not match.", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
        }
        if (error.isNotBlank()) { Spacer(Modifier.height(10.dp)); MessageBanner(error, true) }
        if (notice.isNotBlank()) { Spacer(Modifier.height(8.dp)); MessageBanner(notice, false) }
        Spacer(Modifier.height(20.dp))
        Button(
            onClick = if (bootstrapMode) onBootstrap else onLogin,
            enabled = !busy && baseUrl.isNotBlank() && email.isNotBlank() && password.isNotBlank() &&
                (!bootstrapMode || (password.length >= 12 && password == confirmPassword && bootstrapSecret.isNotBlank())),
            modifier = Modifier.fillMaxWidth().height(52.dp)
        ) {
            Text(if (busy) "Connecting..." else if (bootstrapMode) "Create owner account" else "Secure sign in", fontWeight = FontWeight.Bold)
        }
        OutlinedButton(onClick = onTestConnection, enabled = !busy && baseUrl.isNotBlank(), modifier = Modifier.fillMaxWidth()) {
            Text(if (busy) "Checking server..." else "Test server connection")
        }
        TextButton(onClick = { onBootstrapMode(!bootstrapMode) }, enabled = !busy, modifier = Modifier.fillMaxWidth()) {
            Text(if (bootstrapMode) "Already initialized? Sign in" else "First-time setup? Create owner account", color = Accent)
        }
        Spacer(Modifier.height(4.dp))
        Text("The bootstrap secret is supplied by your server administrator. It is used only once and is not saved. Hosted servers require HTTPS.", color = Muted, style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun DashboardScreen(
    summary: JSONObject, agentCount: Int, taskCount: Int, busy: Boolean,
    onRefresh: () -> Unit, onBootstrap: () -> Unit
) {
    val agentStatus = summary.optJSONObject("agent_status") ?: JSONObject()
    val taskStatus = summary.optJSONObject("task_status") ?: JSONObject()
    LazyColumn(Modifier.fillMaxSize().padding(horizontal = 18.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item {
            Text("Overview", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
            Text("Live data from your connected backend", color = Muted)
        }
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                MetricCard("Roles", if (agentCount > 0) agentCount.toString() else "—", "Catalogue entries", Modifier.weight(1f))
                MetricCard("Tasks", taskCount.toString(), "Tracked tasks", Modifier.weight(1f))
            }
        }
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                MetricCard("Active", agentStatus.optInt("active").toString(), "Agent roles", Modifier.weight(1f))
                MetricCard("Pending", taskStatus.optInt("pending").toString(), "Tasks waiting", Modifier.weight(1f))
            }
        }
        item {
            Card(colors = CardDefaults.cardColors(containerColor = Panel), shape = RoundedCornerShape(18.dp)) {
                Column(Modifier.padding(18.dp)) {
                    Text("108-role workforce", fontWeight = FontWeight.Bold)
                    Spacer(Modifier.height(6.dp))
                    Text("1 Commander · 15 Managers · 90 Specialists · 2 executive roles", color = Muted)
                    Spacer(Modifier.height(14.dp))
                    Button(onClick = onBootstrap, enabled = !busy && agentCount == 0, modifier = Modifier.fillMaxWidth()) {
                        Text(if (agentCount == 0) "Initialize role catalogue" else "Catalogue initialized")
                    }
                }
            }
        }
        item {
            OutlinedButton(onClick = onRefresh, enabled = !busy, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Default.Refresh, null); Spacer(Modifier.width(8.dp)); Text("Refresh command center")
            }
        }
        item { Text("Security model", color = Accent, fontWeight = FontWeight.Bold) }
        item { Text("Owner-controlled permissions · CSRF-protected sessions · sensitive actions require approval.", color = Muted) }
    }
}

@Composable
private fun AgentsScreen(
    agents: List<JSONObject>,
    onRefresh: () -> Unit,
    onProvision: (String) -> Unit,
    onStatusChange: (String, String) -> Unit,
    onRevoke: (String) -> Unit
) {
    var confirmAgentId by remember { mutableStateOf("") }
    var revokeAgentId by remember { mutableStateOf("") }
    var filterQuery by remember { mutableStateOf("") }
    val visibleAgents = agents.filter { agent ->
        val haystack = listOf(
            agent.optString("agent_id"), agent.optString("name"),
            agent.optString("department"), agent.optString("status"),
            agent.optString("reports_to")
        ).joinToString(" ").lowercase()
        haystack.contains(filterQuery.trim().lowercase())
    }
    Column(Modifier.fillMaxSize().padding(horizontal = 18.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Column { Text("Agent directory", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold); Text("${visibleAgents.size} of ${agents.size} registered roles", color = Muted) }
            IconButton(onClick = onRefresh) { Icon(Icons.Default.Refresh, "Refresh", tint = Accent) }
        }
        if (agents.isEmpty()) Text("Initialize the 108-role catalogue from Home first.", color = Muted, modifier = Modifier.padding(top = 20.dp))
        OutlinedTextField(
            value = filterQuery, onValueChange = { filterQuery = it },
            modifier = Modifier.fillMaxWidth(),
            label = { Text("Search agents, departments or status") },
            singleLine = true
        )
        LazyColumn(verticalArrangement = Arrangement.spacedBy(9.dp)) {
            items(visibleAgents) { agent ->
                Card(colors = CardDefaults.cardColors(containerColor = Panel)) {
                    Column(Modifier.fillMaxWidth().padding(14.dp)) {
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text(agent.optString("name"), fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                            StatusPill(agent.optString("status"))
                        }
                        Text("${agent.optString("agent_id")} · ${agent.optString("agent_type")}", color = Accent, style = MaterialTheme.typography.labelSmall)
                        Text(agent.optString("department"), color = Muted, style = MaterialTheme.typography.bodySmall)
                        Text(agent.optString("responsibilities"), color = Muted, style = MaterialTheme.typography.bodySmall)
                        Text("Reports to: " + agent.optString("reports_to"), color = Muted, style = MaterialTheme.typography.labelSmall)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            if (agent.optString("status") in listOf("planned", "configured", "testing")) {
                                OutlinedButton(onClick = { confirmAgentId = agent.optString("agent_id") }) {
                                    Icon(Icons.Default.Key, null)
                                    Spacer(Modifier.width(5.dp))
                                    Text("Provision / rotate")
                                }
                            }
                            if (agent.optString("status") == "configured" || agent.optString("status") == "testing") {
                                TextButton(onClick = { onStatusChange(agent.optString("agent_id"), "paused") }) { Text("Pause") }
                            } else if (agent.optString("status") == "paused") {
                                TextButton(onClick = { onStatusChange(agent.optString("agent_id"), "configured") }) { Text("Resume") }
                            }
                            if (agent.optString("status") in listOf("configured", "testing", "paused")) {
                                TextButton(onClick = { revokeAgentId = agent.optString("agent_id") }) { Text("Revoke key") }
                            }
                        }
                    }
                }
            }
        }
    }
    if (confirmAgentId.isNotBlank()) {
        AlertDialog(
            onDismissRequest = { confirmAgentId = "" },
            title = { Text("Rotate agent credential?") },
            text = { Text("This creates a new one-time credential for $confirmAgentId and immediately revokes any previous credential. The role will remain configured, not active.") },
            confirmButton = {
                TextButton(onClick = {
                    onProvision(confirmAgentId)
                    confirmAgentId = ""
                }) { Text("Provision credential") }
            },
            dismissButton = { TextButton(onClick = { confirmAgentId = "" }) { Text("Cancel") } }
        )
    }
    if (revokeAgentId.isNotBlank()) {
        AlertDialog(
            onDismissRequest = { revokeAgentId = "" },
            title = { Text("Revoke all agent credentials?") },
            text = { Text("This immediately invalidates every current credential for $revokeAgentId. The role status will not change.") },
            confirmButton = {
                TextButton(onClick = {
                    onRevoke(revokeAgentId)
                    revokeAgentId = ""
                }) { Text("Revoke credentials") }
            },
            dismissButton = { TextButton(onClick = { revokeAgentId = "" }) { Text("Cancel") } }
        )
    }
}

@Composable
private fun TasksScreen(
    tasks: List<JSONObject>,
    agents: List<JSONObject>,
    busy: Boolean,
    onRefresh: () -> Unit,
    onCreateTask: (String, String, String) -> Unit,
    onCancelTask: (String) -> Unit
) {
    var showCreate by remember { mutableStateOf(false) }
    var agentId by remember { mutableStateOf("") }
    var agentExpanded by remember { mutableStateOf(false) }
    var title by remember { mutableStateOf("") }
    val assignableAgents = agents.filter {
        it.optString("status") in setOf("configured", "testing", "active")
    }
    val selectedAgent = assignableAgents.firstOrNull { it.optString("agent_id") == agentId }
    var inputText by remember { mutableStateOf("") }
    var expandedTaskId by remember { mutableStateOf("") }
    var taskPendingCancellation by remember { mutableStateOf<JSONObject?>(null) }
    var selectedStatus by remember { mutableStateOf("all") }
    val statusFilters = listOf("all", "pending", "claimed", "completed", "failed", "cancelled")
    val visibleTasks = if (selectedStatus == "all") tasks else tasks.filter {
        it.optString("status") == selectedStatus
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 18.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Column {
                Text("Task queue", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text("${tasks.size} recent tasks", color = Muted)
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onRefresh) { Icon(Icons.Default.Refresh, "Refresh", tint = Accent) }
                IconButton(
                    onClick = { showCreate = true },
                    enabled = !busy && assignableAgents.isNotEmpty()
                ) { Icon(Icons.Default.Add, "Create task", tint = if (!busy && assignableAgents.isNotEmpty()) Accent else Muted) }
            }
        }
        if (assignableAgents.isEmpty()) {
            Text(
                "No assignable agents. Provision a credential and keep an agent in configured, testing or active status first.",
                color = Muted, modifier = Modifier.padding(top = 10.dp)
            )
        }
        if (tasks.isEmpty()) Text("No tasks yet. Create a task for an eligible agent.", color = Muted, modifier = Modifier.padding(top = 20.dp))
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            statusFilters.forEach { status ->
                val count = if (status == "all") tasks.size else tasks.count { it.optString("status") == status }
                FilterChip(selected = selectedStatus == status, onClick = { selectedStatus = status },
                    label = { Text("${status.replaceFirstChar { it.uppercase() }} · $count") })
            }
        }
        if (visibleTasks.isEmpty() && tasks.isNotEmpty()) {
            Text("No ${selectedStatus} tasks in history.", color = Muted, modifier = Modifier.padding(vertical = 16.dp))
        }
        LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(9.dp)) {
            items(visibleTasks) { task ->
                val taskId = task.optString("task_id")
                val children = tasks.filter { it.optString("parent_task_id") == taskId }
                val expanded = expandedTaskId == taskId
                Card(colors = CardDefaults.cardColors(containerColor = Panel)) {
                    Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(task.optString("title"), fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                            StatusPill(task.optString("status"))
                        }
                        Text("Agent ${task.optString("agent_id")} · Attempt ${task.optInt("attempt_count")} of ${task.optInt("max_attempts")}", color = Muted, style = MaterialTheme.typography.bodySmall)
                        if (task.optString("created_at").isNotBlank()) {
                            Text("Created (UTC): ${task.optString("created_at").replace("T", " ").take(19)}", color = Muted, style = MaterialTheme.typography.labelSmall)
                        }
                        if (task.optString("claimed_at").isNotBlank()) {
                            Text("Last claimed (UTC): ${task.optString("claimed_at").replace("T", " ").take(19)}", color = Muted, style = MaterialTheme.typography.labelSmall)
                        }
                        if (task.optString("completed_at").isNotBlank()) {
                            Text("Finished (UTC): ${task.optString("completed_at").replace("T", " ").take(19)}", color = Muted, style = MaterialTheme.typography.labelSmall)
                        }
                        if (task.optString("status") == "claimed" && task.optString("lease_expires_at").isNotBlank()) {
                            Text("Worker lease until (UTC): ${task.optString("lease_expires_at").replace("T", " ").take(19)}", color = Muted, style = MaterialTheme.typography.labelSmall)
                        }
                        if (task.optString("parent_task_id").isNotBlank()) {
                            Text("Parent task: ${task.optString("parent_task_id")}", color = Muted, style = MaterialTheme.typography.labelSmall)
                        }
                        TextButton(onClick = { expandedTaskId = if (expanded) "" else taskId }) {
                            Text(if (expanded) "Hide details" else "View details · ${children.size} child tasks")
                        }
                        if (expanded) {
                            Text("Created by: " + task.optString("created_by_agent_id").ifBlank { "OWNER" }, color = Muted, style = MaterialTheme.typography.labelSmall)
                            if (task.optString("result_text").isNotBlank()) {
                                Text("Result: " + task.optString("result_text"), color = Muted, style = MaterialTheme.typography.bodySmall, maxLines = 5)
                            }
                            if (task.optString("failure_reason").isNotBlank()) {
                                Text("Failure: " + task.optString("failure_reason"), color = Color(0xFFFF8A80), style = MaterialTheme.typography.bodySmall, maxLines = 3)
                            }
                            if (children.isNotEmpty()) {
                                Text("Delegated work", color = Accent, fontWeight = FontWeight.SemiBold)
                                children.forEach { child ->
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        Text(child.optString("title"), modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodySmall)
                                        Text(child.optString("agent_id"), color = Muted, style = MaterialTheme.typography.labelSmall)
                                        Spacer(Modifier.width(6.dp))
                                        StatusPill(child.optString("status"))
                                    }
                                }
                            }
                        }
                        if (task.optString("status") in listOf("pending", "claimed")) {
                            OutlinedButton(
                                onClick = { taskPendingCancellation = task },
                                enabled = !busy
                            ) {
                                Icon(Icons.Default.Cancel, null)
                                Spacer(Modifier.width(6.dp))
                                Text("Cancel task")
                            }
                        }
                    }
                }
            }
        }
    }

    if (showCreate) {
        AlertDialog(
            onDismissRequest = { showCreate = false },
            title = { Text("Assign a task") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Choose an agent with an enabled status. Paused and planned roles cannot receive tasks.", color = Muted, style = MaterialTheme.typography.bodySmall)
                    Box {
                        OutlinedButton(
                            onClick = { agentExpanded = true },
                            enabled = !busy && assignableAgents.isNotEmpty(),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                selectedAgent?.let {
                                    "${it.optString("name")} · ${it.optString("agent_id")} (${it.optString("status")})"
                                } ?: "Select an eligible agent"
                            )
                        }
                        DropdownMenu(
                            expanded = agentExpanded,
                            onDismissRequest = { agentExpanded = false }
                        ) {
                            assignableAgents.forEach { agent ->
                                DropdownMenuItem(
                                    text = {
                                        Column {
                                            Text(agent.optString("name"))
                                            Text(
                                                "${agent.optString("agent_id")} · ${agent.optString("status")}",
                                                color = Muted,
                                                style = MaterialTheme.typography.labelSmall
                                            )
                                        }
                                    },
                                    onClick = {
                                        agentId = agent.optString("agent_id")
                                        agentExpanded = false
                                    }
                                )
                            }
                        }
                    }
                    OutlinedTextField(title, { title = it }, label = { Text("Task title") }, singleLine = true)
                    OutlinedTextField(inputText, { inputText = it }, label = { Text("Task instructions") }, minLines = 3, maxLines = 5)
                }
            },
            confirmButton = {
                TextButton(
                    enabled = !busy && selectedAgent != null &&
                        title.isNotBlank() && inputText.isNotBlank(),
                    onClick = {
                        onCreateTask(agentId, title, inputText)
                        showCreate = false
                        agentId = ""
                        title = ""
                        inputText = ""
                    }
                ) { Text(if (busy) "Creating…" else "Create task") }
            },
            dismissButton = { TextButton(onClick = { showCreate = false }) { Text("Cancel") } }
        )
    }

    taskPendingCancellation?.let { task ->
        val taskId = task.optString("task_id")
        AlertDialog(
            onDismissRequest = { if (!busy) taskPendingCancellation = null },
            title = { Text("Cancel this task?") },
            text = {
                Text(
                    "Stop “${task.optString("title")}” assigned to ${task.optString("agent_id")}? Any delegated child tasks will also be cancelled."
                )
            },
            confirmButton = {
                TextButton(
                    enabled = !busy,
                    onClick = {
                        onCancelTask(taskId)
                        taskPendingCancellation = null
                    }
                ) { Text(if (busy) "Cancelling…" else "Confirm cancel") }
            },
            dismissButton = {
                TextButton(enabled = !busy, onClick = { taskPendingCancellation = null }) {
                    Text("Keep task")
                }
            }
        )
    }
}

@Composable
private fun KnowledgeScreen(
    records: List<JSONObject>,
    onRefresh: () -> Unit,
    onSearch: (String) -> Unit,
    onCreate: (String, String, String, String) -> Unit
) {
    var query by remember { mutableStateOf("") }
    var showCreate by remember { mutableStateOf(false) }
    var title by remember { mutableStateOf("") }
    var content by remember { mutableStateOf("") }
    var category by remember { mutableStateOf("general") }
    var sensitivity by remember { mutableStateOf("internal") }
    var sensitivityExpanded by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxSize().padding(horizontal = 18.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Column {
                Text("Knowledge base", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text("${records.size} records shown · owner access", color = Muted)
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onRefresh) { Icon(Icons.Default.Refresh, "Refresh knowledge", tint = Accent) }
                IconButton(onClick = { showCreate = true }) { Icon(Icons.Default.Add, "Add knowledge", tint = Accent) }
            }
        }
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            OutlinedTextField(value = query, onValueChange = { query = it }, modifier = Modifier.weight(1f), label = { Text("Search knowledge") }, singleLine = true)
            Spacer(Modifier.width(8.dp))
            IconButton(onClick = { onSearch(query) }) { Icon(Icons.Default.Search, "Search", tint = Accent) }
        }
        Text("Owner view includes confidential records. Agent retrieval remains restricted by role and sensitivity.", color = Muted, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(vertical = 8.dp))
        if (records.isEmpty()) Text("No matching active knowledge records.", color = Muted, modifier = Modifier.padding(top = 16.dp))
        LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(9.dp)) {
            items(records) { record ->
                Card(colors = CardDefaults.cardColors(containerColor = Panel)) {
                    Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(record.optString("title"), fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                            StatusPill(record.optString("sensitivity"))
                        }
                        Text(record.optString("content"), color = Muted, style = MaterialTheme.typography.bodySmall)
                        Text(record.optString("category") + " · " + record.optString("source"), color = Accent, style = MaterialTheme.typography.labelSmall)
                    }
                }
            }
        }
    }
    if (showCreate) {
        AlertDialog(
            onDismissRequest = { showCreate = false },
            title = { Text("Add knowledge record") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(title, { title = it }, label = { Text("Title") }, singleLine = true)
                    OutlinedTextField(content, { content = it }, label = { Text("Knowledge / notes") }, minLines = 3, maxLines = 5)
                    OutlinedTextField(category, { category = it }, label = { Text("Category") }, singleLine = true)
                    Box {
                        OutlinedButton(onClick = { sensitivityExpanded = true }) {
                            Text("Sensitivity: $sensitivity")
                        }
                        DropdownMenu(expanded = sensitivityExpanded, onDismissRequest = { sensitivityExpanded = false }) {
                            listOf("public", "internal", "confidential").forEach { option ->
                                DropdownMenuItem(
                                    text = { Text(option.replaceFirstChar { it.uppercase() }) },
                                    onClick = { sensitivity = option; sensitivityExpanded = false }
                                )
                            }
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(
                    enabled = title.isNotBlank() && content.isNotBlank() && category.isNotBlank(),
                    onClick = {
                        onCreate(title, content, category, sensitivity)
                        showCreate = false
                        title = ""
                        content = ""
                        category = "general"
                        sensitivity = "internal"
                    }
                ) { Text("Save record") }
            },
            dismissButton = { TextButton(onClick = { showCreate = false }) { Text("Cancel") } }
        )
    }
}

@Composable
private fun SecurityScreen(
    grants: List<JSONObject>, approvals: List<JSONObject>, events: List<JSONObject>,
    onRefresh: () -> Unit,
    onCreateGrant: (String, String, String, String) -> Unit,
    onRevokeGrant: (Int) -> Unit,
    onCreateApproval: (String, String, String, String, Int) -> Unit,
    onLogout: () -> Unit
) {
    var showGrantDialog by remember { mutableStateOf(false) }
    var showApprovalDialog by remember { mutableStateOf(false) }
    var actorType by remember { mutableStateOf("agent") }
    var actorId by remember { mutableStateOf("") }
    var action by remember { mutableStateOf("") }
    var resource by remember { mutableStateOf("*") }
    var approvalAction by remember { mutableStateOf("publish") }
    var approvalMinutes by remember { mutableStateOf("10") }
    var approvalActionExpanded by remember { mutableStateOf(false) }
    val sensitiveActions = listOf(
        "external_send", "publish", "purchase", "payment", "delete",
        "deploy", "permission_change", "account_change", "secret_access"
    )

    LazyColumn(Modifier.fillMaxSize().padding(horizontal = 18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Column {
                    Text("Security & owner controls", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    Text("Manage explicit grants and short-lived approvals", color = Muted)
                }
                IconButton(onClick = onRefresh) { Icon(Icons.Default.Refresh, "Refresh security data", tint = Accent) }
            }
        }
        item {
            Card(colors = CardDefaults.cardColors(containerColor = Panel)) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Protected actions", fontWeight = FontWeight.Bold)
                    Text("Sensitive actions require an exact permission grant and a matching, unused owner approval. Approvals expire in 1–30 minutes.", color = Muted)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(onClick = { showGrantDialog = true }) { Icon(Icons.Default.Add, null); Spacer(Modifier.width(5.dp)); Text("Grant permission") }
                        Button(onClick = { showApprovalDialog = true }) { Icon(Icons.Default.VerifiedUser, null); Spacer(Modifier.width(5.dp)); Text("Approve action") }
                    }
                }
            }
        }
        item { Text("Permission grants (${grants.size})", fontWeight = FontWeight.Bold, color = Accent) }
        if (grants.isEmpty()) item { Text("No permission grants recorded.", color = Muted) }
        items(grants) { grant ->
            Card(colors = CardDefaults.cardColors(containerColor = Panel)) {
                Column(Modifier.fillMaxWidth().padding(13.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                    Text("${grant.optString("actor_type")}: ${grant.optString("actor_id")}", fontWeight = FontWeight.SemiBold)
                    Text("${grant.optString("action")} · ${grant.optString("resource")}", color = Muted, style = MaterialTheme.typography.bodySmall)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(if (grant.isNull("revoked_at")) "Active grant" else "Revoked", color = Accent, style = MaterialTheme.typography.labelSmall, modifier = Modifier.weight(1f))
                        if (grant.isNull("revoked_at")) {
                            TextButton(onClick = { onRevokeGrant(grant.optInt("grant_id")) }) { Text("Revoke") }
                        }
                    }
                }
            }
        }
        item { Text("Owner approvals (${approvals.size})", fontWeight = FontWeight.Bold, color = Accent) }
        if (approvals.isEmpty()) item { Text("No approval records.", color = Muted) }
        items(approvals) { approval ->
            Card(colors = CardDefaults.cardColors(containerColor = Panel)) {
                Column(Modifier.padding(13.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text("${approval.optString("action")} · ${approval.optString("actor_id")}", fontWeight = FontWeight.SemiBold)
                    Text("${approval.optString("resource")} · expires ${approval.optString("expires_at")}", color = Muted, style = MaterialTheme.typography.bodySmall)
                    StatusPill(approval.optString("status"))
                }
            }
        }
        item { Text("Recent audit events (${events.size})", fontWeight = FontWeight.Bold, color = Accent) }
        if (events.isEmpty()) item { Text("No audit events available.", color = Muted) }
        items(events) { event ->
            Card(colors = CardDefaults.cardColors(containerColor = Panel)) {
                Column(Modifier.padding(13.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text(event.optString("action"), fontWeight = FontWeight.SemiBold)
                    Text(event.optString("detail"), color = Muted, style = MaterialTheme.typography.bodySmall)
                    Text(event.optString("created_at"), color = Muted, style = MaterialTheme.typography.labelSmall)
                }
            }
        }
        item { Button(onClick = onLogout, modifier = Modifier.fillMaxWidth()) { Icon(Icons.Default.Logout, null); Spacer(Modifier.width(8.dp)); Text("Sign out") } }
    }

    if (showGrantDialog) {
        AlertDialog(
            onDismissRequest = { showGrantDialog = false },
            title = { Text("Create exact permission grant") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Grants are limited to one actor, action and resource. Use * only if you intentionally want that exact resource scope.", color = Muted, style = MaterialTheme.typography.bodySmall)
                    OutlinedTextField(actorType, { actorType = it }, label = { Text("Actor type: agent / department_manager") }, singleLine = true)
                    OutlinedTextField(actorId, { actorId = it }, label = { Text("Actor ID") }, singleLine = true)
                    OutlinedTextField(action, { action = it }, label = { Text("Action (e.g. read_data)") }, singleLine = true)
                    OutlinedTextField(resource, { resource = it }, label = { Text("Exact resource") }, singleLine = true)
                }
            },
            confirmButton = {
                TextButton(
                    enabled = actorType in listOf("agent", "department_manager") &&
                        actorId.isNotBlank() && action.matches(Regex("^[a-z][a-z0-9_]*$")) && resource.isNotBlank(),
                    onClick = {
                        onCreateGrant(actorType, actorId, action, resource)
                        showGrantDialog = false
                        actorId = ""
                        action = ""
                        resource = "*"
                    }
                ) { Text("Create grant") }
            },
            dismissButton = { TextButton(onClick = { showGrantDialog = false }) { Text("Cancel") } }
        )
    }

    if (showApprovalDialog) {
        AlertDialog(
            onDismissRequest = { showApprovalDialog = false },
            title = { Text("Issue one-time owner approval") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("This creates a short-lived approval record; it does not itself execute the action.", color = Muted, style = MaterialTheme.typography.bodySmall)
                    OutlinedTextField(actorType, { actorType = it }, label = { Text("Actor type: agent / department_manager") }, singleLine = true)
                    OutlinedTextField(actorId, { actorId = it }, label = { Text("Actor ID") }, singleLine = true)
                    Box {
                        OutlinedButton(onClick = { approvalActionExpanded = true }, modifier = Modifier.fillMaxWidth()) {
                            Text("Sensitive action: $approvalAction")
                        }
                        DropdownMenu(expanded = approvalActionExpanded, onDismissRequest = { approvalActionExpanded = false }) {
                            sensitiveActions.forEach { option ->
                                DropdownMenuItem(text = { Text(option) }, onClick = {
                                    approvalAction = option
                                    approvalActionExpanded = false
                                })
                            }
                        }
                    }
                    OutlinedTextField(resource, { resource = it }, label = { Text("Exact resource") }, singleLine = true)
                    OutlinedTextField(approvalMinutes, { approvalMinutes = it.filter(Char::isDigit) }, label = { Text("Expires in minutes (1–30)") }, singleLine = true)
                }
            },
            confirmButton = {
                val minutes = approvalMinutes.toIntOrNull()
                TextButton(
                    enabled = actorType in listOf("agent", "department_manager") &&
                        actorId.isNotBlank() && resource.isNotBlank() && minutes != null && minutes in 1..30,
                    onClick = {
                        onCreateApproval(actorType, actorId, approvalAction, resource, minutes!!)
                        showApprovalDialog = false
                        actorId = ""
                        resource = "*"
                        approvalMinutes = "10"
                    }
                ) { Text("Issue approval") }
            },
            dismissButton = { TextButton(onClick = { showApprovalDialog = false }) { Text("Cancel") } }
        )
    }
}

@Composable
private fun MetricCard(title: String, value: String, subtitle: String, modifier: Modifier = Modifier) {
    Card(modifier, colors = CardDefaults.cardColors(containerColor = Panel), shape = RoundedCornerShape(18.dp)) {
        Column(Modifier.padding(16.dp)) {
            Text(title, color = Muted, style = MaterialTheme.typography.labelMedium)
            Text(value, style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold, color = Accent)
            Text(subtitle, color = Muted, style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun StatusPill(value: String) {
    Surface(color = Accent.copy(alpha = .13f), shape = RoundedCornerShape(30.dp)) {
        Text(value.ifBlank { "unknown" }, color = Accent, modifier = Modifier.padding(horizontal = 9.dp, vertical = 4.dp), style = MaterialTheme.typography.labelSmall)
    }
}

@Composable
private fun MessageBanner(message: String, isError: Boolean) {
    Surface(color = (if (isError) Color(0xFF5A2930) else Color(0xFF17483F)), shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 5.dp)) {
        Text(message, modifier = Modifier.padding(12.dp), color = Color.White, style = MaterialTheme.typography.bodySmall)
    }
}
