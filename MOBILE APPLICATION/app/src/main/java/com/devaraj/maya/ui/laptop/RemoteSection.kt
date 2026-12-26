package com.devaraj.maya.ui.laptop

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.ActivityResultLauncher
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.devaraj.maya.data.remote.FileEntryDto
import com.devaraj.maya.domain.model.OperatingMode
import com.devaraj.maya.ui.theme.GlassCard
import com.devaraj.maya.ui.theme.GlassPanel
import com.devaraj.maya.ui.theme.NeonAlertDialog
import com.devaraj.maya.ui.theme.NeonBadge
import com.devaraj.maya.ui.theme.NeonPrimaryButton
import com.devaraj.maya.ui.theme.NeonSecondaryButton
import com.devaraj.maya.ui.theme.neonTextFieldColors

@Composable
fun RemoteSection(
    vm: RemoteViewModel,
    operatingMode: OperatingMode,
    connectionEnabled: Boolean,
    actionsContent: @Composable () -> Unit,
    modifier: Modifier = Modifier,
) {
    val state by vm.state.collectAsState()

    val uploadLauncher = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        if (uri != null) vm.upload(uri)
    }
    val downloadLauncher = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri: Uri? ->
        // handled when a pending download path is set; see row action below
    }

    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Remote control",
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onBackground,
        )

        if (!connectionEnabled) {
            Text(
                text = "Connect to laptop to use remote control.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            return@Column
        }

        if (operatingMode == OperatingMode.AI) {
            GlassPanel(
                shape = RoundedCornerShape(18.dp),
                contentPadding = PaddingValues(14.dp),
            ) {
                Text(
                    text = "Switch to REMOTE or HYBRID in Settings to use screen control.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            actionsContent()
            return@Column
        }

        // Session control
        GlassCard(
            shape = RoundedCornerShape(22.dp),
            contentPadding = PaddingValues(16.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = if (state.sessionActive) {
                        "Session active (${state.sessionExpiresIn}s left)"
                    } else {
                        "No active session"
                    },
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.weight(1f),
                )
                if (state.sessionActive) {
                    NeonBadge(
                        text = "LIVE",
                        color = MaterialTheme.colorScheme.tertiary,
                    )
                }
            }
            Spacer(modifier = Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (!state.sessionActive) {
                    NeonPrimaryButton(
                        onClick = vm::startSession,
                        enabled = !state.busy,
                        contentPadding = PaddingValues(horizontal = 18.dp, vertical = 10.dp),
                    ) { Text("Start session") }
                } else {
                    NeonSecondaryButton(
                        onClick = vm::stopSession,
                        enabled = !state.busy,
                        contentPadding = PaddingValues(horizontal = 18.dp, vertical = 9.dp),
                    ) { Text("Stop session") }
                }
            }
            state.error?.let {
                Text(
                    text = it,
                    color = MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodyMedium,
                    modifier = Modifier.padding(top = 8.dp),
                )
            }
            state.fileMessage?.let {
                Text(
                    text = it,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 8.dp),
                )
            }
        }

        // Confirm dialog
        val confirmToken = state.confirmToken
        if (confirmToken != null) {
            NeonAlertDialog(
                onDismissRequest = vm::cancelConfirm,
                title = { Text("Allow remote control?") },
                text = {
                    Text(state.confirmDescription ?: "Allow remote screen and input from this phone?")
                },
                confirmButton = {
                    TextButton(onClick = vm::confirmSession, enabled = !state.busy) {
                        Text("Allow", fontWeight = FontWeight.SemiBold)
                    }
                },
                dismissButton = {
                    TextButton(onClick = vm::cancelConfirm) { Text("Deny") }
                },
            )
        }

        if (state.sessionActive) {
            TabRow(
                selectedTabIndex = state.selectedTab,
                containerColor = Color.Transparent,
                contentColor = MaterialTheme.colorScheme.primary,
                divider = {},
                indicator = { tabPositions ->
                    val current = tabPositions.getOrNull(state.selectedTab)
                    if (current != null) {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = 14.dp)
                                .height(2.dp)
                                .clip(RoundedCornerShape(50))
                                .background(MaterialTheme.colorScheme.primary),
                        )
                    }
                },
            ) {
                Tab(
                    selected = state.selectedTab == 0,
                    onClick = { vm.selectTab(0) },
                    text = { Text("Screen", textAlign = TextAlign.Center) },
                )
                Tab(
                    selected = state.selectedTab == 1,
                    onClick = { vm.selectTab(1) },
                    text = { Text("Actions", textAlign = TextAlign.Center) },
                )
                Tab(
                    selected = state.selectedTab == 2,
                    onClick = { vm.selectTab(2) },
                    text = { Text("Files", textAlign = TextAlign.Center) },
                )
            }

            when (state.selectedTab) {
                0 -> ScreenTab(state, vm)
                1 -> actionsContent()
                2 -> FilesTab(state, vm, uploadLauncher)
            }
        }

        // Hybrid card
        HybridCard(state, vm)
    }
}

@Composable
private fun ScreenTab(state: RemoteUiState, vm: RemoteViewModel) {
    var text by remember { mutableStateOf("") }
    var keysExpanded by remember { mutableStateOf(false) }
    var fullscreen by rememberSaveable { mutableStateOf(false) }

    LaunchedEffect(state.sessionActive) {
        if (!state.sessionActive) fullscreen = false
    }

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(18.dp))
                .border(1.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.28f), RoundedCornerShape(18.dp)),
        ) {
            RemoteScreen(
                bitmap = state.screenBitmap,
                loading = state.screenLoading,
                error = state.screenError,
                onTap = { p ->
                    vm.sendMove(p.x, p.y)
                    vm.click("left")
                },
                onLongPress = { p ->
                    vm.sendMove(p.x, p.y)
                    vm.click("right")
                },
                onDrag = { p -> vm.sendMove(p.x, p.y) },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(260.dp),
            )
        }

        Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
            RemoteSmallButton("Scroll up", onClick = { vm.scroll(3) }, modifier = Modifier.weight(1f))
            RemoteSmallButton("Scroll down", onClick = { vm.scroll(-3) }, modifier = Modifier.weight(1f))
            RemoteSmallButton("Enter", onClick = { vm.sendKey("enter") }, modifier = Modifier.weight(1f))
            RemoteSmallButton("Bksp", onClick = { vm.sendKey("backspace") }, modifier = Modifier.weight(1f))
            RemoteSmallButton("Esc", onClick = { vm.sendKey("esc") }, modifier = Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
            RemoteSmallButton("Paste", onClick = { vm.sendKey("ctrl+v") }, modifier = Modifier.weight(1f))
            RemoteSmallButton("Copy", onClick = { vm.sendKey("ctrl+c") }, modifier = Modifier.weight(1f))
            RemoteSmallButton("Sel all", onClick = { vm.sendKey("ctrl+a") }, modifier = Modifier.weight(1f))
            RemoteSmallButton("Tab", onClick = { vm.sendKey("tab") }, modifier = Modifier.weight(1f))
        }

        TextButton(onClick = { keysExpanded = !keysExpanded }) {
            Text(
                text = if (keysExpanded) "Hide keys" else "More keys",
                color = MaterialTheme.colorScheme.primary,
                fontWeight = FontWeight.SemiBold,
            )
        }
        if (keysExpanded) {
            RemoteKeypad(onKey = vm::sendKey)
        }

        NeonSecondaryButton(
            onClick = { fullscreen = true },
            modifier = Modifier.fillMaxWidth(),
            contentPadding = PaddingValues(horizontal = 18.dp, vertical = 10.dp),
        ) {
            Text("⛶ Fullscreen")
        }

        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(
                value = text,
                onValueChange = { text = it },
                label = { Text("Type text") },
                singleLine = true,
                shape = RoundedCornerShape(16.dp),
                colors = neonTextFieldColors(),
                modifier = Modifier.weight(1f),
            )
            NeonPrimaryButton(
                onClick = { vm.sendText(text); text = "" },
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 12.dp),
            ) { Text("Send") }
        }
    }

    if (fullscreen) {
        FullscreenScreenDialog(state = state, vm = vm, onClose = { fullscreen = false })
    }
}

@Composable
private fun RemoteSmallButton(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    OutlinedButton(
        onClick = onClick,
        enabled = enabled,
        shape = RoundedCornerShape(50),
        border = BorderStroke(
            1.dp,
            MaterialTheme.colorScheme.primary.copy(alpha = if (enabled) 0.42f else 0.18f),
        ),
        colors = ButtonDefaults.outlinedButtonColors(
            containerColor = MaterialTheme.colorScheme.surface.copy(alpha = 0.5f),
            contentColor = MaterialTheme.colorScheme.primary,
            disabledContentColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.4f),
        ),
        contentPadding = PaddingValues(horizontal = 4.dp, vertical = 6.dp),
        modifier = modifier.height(38.dp),
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            softWrap = false,
        )
    }
}

/** Keypad rows: label -> key name in the laptop server's REMOTE_KEYS allowlist. */
private val KEYPAD_ROWS = listOf(
    listOf("↑ Up" to "up", "↓ Down" to "down", "← Left" to "left", "→ Right" to "right"),
    listOf("Home" to "home", "End" to "end", "PgUp" to "pageup", "PgDn" to "pagedown"),
    listOf("Del" to "delete", "Space" to "space", "Tab" to "tab", "Esc" to "esc"),
    listOf("Cut" to "ctrl+x", "Undo" to "ctrl+z", "Alt+Tab" to "alt+tab", "F5" to "f5"),
)

/**
 * Full on-screen keypad for remote control. Kept VM-free so it can be tested
 * on its own; every key matches the server's remote-input allowlist.
 */
@Composable
fun RemoteKeypad(onKey: (String) -> Unit, modifier: Modifier = Modifier) {
    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        KEYPAD_ROWS.forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
                row.forEach { (label, key) ->
                    OutlinedButton(
                        onClick = { onKey(key) },
                        shape = RoundedCornerShape(14.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.34f)),
                        colors = ButtonDefaults.outlinedButtonColors(
                            containerColor = MaterialTheme.colorScheme.surface.copy(alpha = 0.45f),
                            contentColor = MaterialTheme.colorScheme.onSurface,
                        ),
                        contentPadding = PaddingValues(horizontal = 4.dp, vertical = 4.dp),
                        modifier = Modifier
                            .weight(1f)
                            .height(40.dp),
                    ) {
                        Text(
                            text = label,
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.Medium,
                            maxLines = 1,
                            softWrap = false,
                        )
                    }
                }
            }
        }
    }
}

/** One key in a fullscreen side rail. A null [key] renders the Hide-keys action. */
data class RemoteSideKey(val label: String, val key: String? = null)

/**
 * Full-height key rail used by the fullscreen viewer. Buttons share the rail
 * height equally so the keypad reaches both screen edges without side gaps.
 */
@Composable
fun RemoteSideRail(
    entries: List<RemoteSideKey>,
    onKey: (String) -> Unit,
    onHide: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        entries.forEach { entry ->
            OutlinedButton(
                onClick = { entry.key?.let(onKey) ?: onHide() },
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f),
                shape = RoundedCornerShape(26.dp),
                border = BorderStroke(1.dp, Color.White.copy(alpha = 0.85f)),
                colors = ButtonDefaults.outlinedButtonColors(
                    containerColor = Color.Black.copy(alpha = 0.72f),
                    contentColor = Color.White,
                ),
                contentPadding = PaddingValues(horizontal = 4.dp, vertical = 2.dp),
            ) {
                Text(
                    text = entry.label,
                    style = MaterialTheme.typography.labelLarge,
                    maxLines = 1,
                    softWrap = false,
                )
            }
        }
    }
}

@Composable
private fun FilesTab(
    state: RemoteUiState,
    vm: RemoteViewModel,
    uploadLauncher: ActivityResultLauncher<Array<String>>,
) {
    var pendingDownloadPath by remember { mutableStateOf<String?>(null) }
    val downloadLauncher = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
        val path = pendingDownloadPath
        if (uri != null && path != null) vm.download(path, uri)
        pendingDownloadPath = null
    }

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        GlassPanel(
            shape = RoundedCornerShape(16.dp),
            contentPadding = PaddingValues(12.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    text = state.filePath ?: "—",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.weight(1f),
                )
                RemoteSmallButton("Up", onClick = vm::goUp, enabled = !state.fileBusy)
                RemoteSmallButton("Refresh", onClick = { state.filePath?.let(vm::listPath) }, enabled = !state.fileBusy)
                RemoteSmallButton(
                    "Upload",
                    onClick = { uploadLauncher.launch(arrayOf("*/*")) },
                    enabled = state.sessionActive && !state.fileBusy,
                )
            }
        }
        if (state.fileBusy) {
            CircularProgressIndicator(modifier = Modifier.size(24.dp))
        }
        LazyColumn(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            items(state.fileEntries) { entry ->
                FileRow(entry, vm) {
                    pendingDownloadPath = entry.path
                    downloadLauncher.launch(entry.name)
                }
            }
        }
    }
}

@Composable
private fun FileRow(entry: FileEntryDto, vm: RemoteViewModel, onDownload: () -> Unit) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(MaterialTheme.colorScheme.surface.copy(alpha = 0.35f))
            .padding(horizontal = 10.dp, vertical = 4.dp),
    ) {
        Text(
            text = (if (entry.isDir) "\uD83D\uDCC1 " else "\uD83D\uDCC4 ") + entry.name,
            modifier = Modifier.weight(1f),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
        if (entry.isDir) {
            TextButton(onClick = { vm.listPath(entry.path) }) { Text("Open") }
        } else {
            entry.size?.let {
                Text(
                    text = "${it}B",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            TextButton(onClick = onDownload) { Text("Download") }
        }
    }
}

@Composable
private fun HybridCard(state: RemoteUiState, vm: RemoteViewModel) {
    GlassCard(
        shape = RoundedCornerShape(22.dp),
        contentPadding = PaddingValues(16.dp),
    ) {
        Text(
            text = "HYBRID mode",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold,
            color = MaterialTheme.colorScheme.onSurface,
        )
        val h = state.hybrid
        if (h != null) {
            Text(
                text = "Controller: ${h.controller}",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurface,
                modifier = Modifier.padding(top = 6.dp),
            )
            Text(
                text = "AI busy: ${h.aiBusy}  Queued: ${h.queuedTasks}  Conflicts: ${h.conflicts}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 2.dp),
            )
            h.runningTask?.let {
                Text(
                    text = "Running: $it",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        } else {
            Text(
                text = "No status yet",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 6.dp),
            )
        }
        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.padding(top = 10.dp),
        ) {
            NeonPrimaryButton(
                onClick = vm::hybridTakeover,
                enabled = !state.hybridBusy,
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
            ) { Text("Take control") }
            NeonSecondaryButton(
                onClick = vm::hybridRelease,
                enabled = !state.hybridBusy,
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 9.dp),
            ) { Text("Release") }
        }
    }
}
