package com.devaraj.maya.ui.laptop

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.devaraj.maya.R
import com.devaraj.maya.ui.theme.GlassCard
import com.devaraj.maya.ui.theme.GlassPanel
import com.devaraj.maya.ui.theme.NeonAlertDialog
import com.devaraj.maya.ui.theme.NeonPrimaryButton
import com.devaraj.maya.ui.theme.NeonSecondaryButton
import com.devaraj.maya.ui.theme.neonTextFieldColors

@Composable
fun LaptopControlSection(
    state: LaptopControlUiState,
    enabled: Boolean,
    onAppNameChange: (String) -> Unit,
    onVolumeChange: (Int) -> Unit,
    onClipboardChange: (String) -> Unit,
    onOpenApp: () -> Unit,
    onLock: () -> Unit,
    onSleep: () -> Unit,
    onMute: () -> Unit,
    onUnmute: () -> Unit,
    onVolume: () -> Unit,
    onScreenshot: () -> Unit,
    onMediaPlay: () -> Unit,
    onMediaPause: () -> Unit,
    onMediaNext: () -> Unit,
    onMediaPrev: () -> Unit,
    onClipboardSet: () -> Unit,
    onNotify: () -> Unit,
    onConfirm: () -> Unit,
    onCancel: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Laptop control",
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onBackground,
        )

        if (!enabled) {
            Text(
                text = "Connect to laptop to use control actions.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        GlassCard(
            shape = RoundedCornerShape(22.dp),
            contentPadding = PaddingValues(16.dp),
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                // App open
                OutlinedTextField(
                    value = state.appName,
                    onValueChange = onAppNameChange,
                    label = { Text("App to open") },
                    singleLine = true,
                    enabled = enabled && !state.busy,
                    shape = RoundedCornerShape(16.dp),
                    colors = neonTextFieldColors(),
                    modifier = Modifier.fillMaxWidth(),
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    NeonPrimaryButton(
                        onClick = onOpenApp,
                        enabled = enabled && !state.busy,
                        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
                    ) { Text("Open app") }
                    NeonSecondaryButton(
                        onClick = onNotify,
                        enabled = enabled && !state.busy,
                        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 9.dp),
                    ) { Text("Notify") }
                }

                SectionLabel("System")
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    NeonSecondaryButton(
                        onClick = onLock,
                        enabled = enabled && !state.busy,
                        contentPadding = smallButtonPadding(),
                    ) { Text("Lock", style = MaterialTheme.typography.labelLarge) }
                    NeonSecondaryButton(
                        onClick = onSleep,
                        enabled = enabled && !state.busy,
                        contentPadding = smallButtonPadding(),
                    ) { Text("Sleep", style = MaterialTheme.typography.labelLarge) }
                    NeonSecondaryButton(
                        onClick = onScreenshot,
                        enabled = enabled && !state.busy,
                        contentPadding = smallButtonPadding(),
                    ) { Text("Screenshot", style = MaterialTheme.typography.labelLarge) }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    NeonSecondaryButton(
                        onClick = onMute,
                        enabled = enabled && !state.busy,
                        contentPadding = smallButtonPadding(),
                    ) { Text("Mute", style = MaterialTheme.typography.labelLarge) }
                    NeonSecondaryButton(
                        onClick = onUnmute,
                        enabled = enabled && !state.busy,
                        contentPadding = smallButtonPadding(),
                    ) { Text("Unmute", style = MaterialTheme.typography.labelLarge) }
                }
                Text(
                    text = "Volume: ${state.volumeLevel}%",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Slider(
                    value = state.volumeLevel.toFloat(),
                    onValueChange = { onVolumeChange(it.toInt()) },
                    valueRange = 0f..100f,
                    enabled = enabled && !state.busy,
                )
                NeonPrimaryButton(
                    onClick = onVolume,
                    enabled = enabled && !state.busy,
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
                ) { Text("Set volume") }
            }
        }

        // Media
        GlassCard(
            shape = RoundedCornerShape(22.dp),
            contentPadding = PaddingValues(16.dp),
        ) {
            SectionLabel("Media")
            Spacer(modifier = Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                NeonSecondaryButton(
                    onClick = onMediaPlay,
                    enabled = enabled && !state.busy,
                    contentPadding = smallButtonPadding(),
                ) { Text("Play", style = MaterialTheme.typography.labelLarge) }
                NeonSecondaryButton(
                    onClick = onMediaPause,
                    enabled = enabled && !state.busy,
                    contentPadding = smallButtonPadding(),
                ) { Text("Pause", style = MaterialTheme.typography.labelLarge) }
                NeonSecondaryButton(
                    onClick = onMediaPrev,
                    enabled = enabled && !state.busy,
                    contentPadding = smallButtonPadding(),
                ) { Text("Prev", style = MaterialTheme.typography.labelLarge) }
                NeonSecondaryButton(
                    onClick = onMediaNext,
                    enabled = enabled && !state.busy,
                    contentPadding = smallButtonPadding(),
                ) { Text("Next", style = MaterialTheme.typography.labelLarge) }
            }
        }

        // Clipboard
        GlassCard(
            shape = RoundedCornerShape(22.dp),
            contentPadding = PaddingValues(16.dp),
        ) {
            SectionLabel("Clipboard")
            Spacer(modifier = Modifier.height(10.dp))
            OutlinedTextField(
                value = state.clipboardText,
                onValueChange = onClipboardChange,
                label = { Text("Text to send") },
                minLines = 2,
                enabled = enabled && !state.busy,
                shape = RoundedCornerShape(16.dp),
                colors = neonTextFieldColors(),
                modifier = Modifier.fillMaxWidth(),
            )
            Spacer(modifier = Modifier.height(10.dp))
            NeonPrimaryButton(
                onClick = onClipboardSet,
                enabled = enabled && !state.busy,
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
            ) { Text("Set clipboard") }
        }

        state.error?.let {
            GlassPanel(
                shape = RoundedCornerShape(16.dp),
                contentPadding = PaddingValues(12.dp),
            ) {
                Text(
                    text = it,
                    color = MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
        }

        // Activity log
        GlassCard(
            shape = RoundedCornerShape(22.dp),
            contentPadding = PaddingValues(16.dp),
        ) {
            SectionLabel("Activity log")
            Spacer(modifier = Modifier.height(8.dp))
            if (state.log.isEmpty()) {
                Text(
                    text = "No commands yet.",
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    style = MaterialTheme.typography.bodyMedium,
                )
            } else {
                state.log.take(20).forEach { entry ->
                    GlassPanel(
                        shape = RoundedCornerShape(14.dp),
                        contentPadding = PaddingValues(12.dp),
                        modifier = Modifier.padding(bottom = 6.dp),
                    ) {
                        Text(
                            text = "${entry.action} — ${entry.status}",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                        Text(
                            text = entry.message,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
        }
    }

    val token = state.pendingToken
    if (token != null) {
        var remaining by remember(token) { mutableIntStateOf(state.pendingExpiresAtMs?.let { ((it - System.currentTimeMillis()) / 1000).toInt() } ?: 60) }
        LaunchedEffect(token, state.pendingExpiresAtMs) {
            val expiry = state.pendingExpiresAtMs ?: (System.currentTimeMillis() + 60_000)
            while (true) {
                val left = ((expiry - System.currentTimeMillis()) / 1000).toInt()
                remaining = left.coerceAtLeast(0)
                if (left <= 0) break
                kotlinx.coroutines.delay(1000)
            }
        }
        NeonAlertDialog(
            onDismissRequest = onCancel,
            title = { Text("Confirm action") },
            text = {
                Column {
                    Text(state.pendingDescription ?: "Allow this action on the laptop?")
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(
                        text = "Expires in ${remaining}s",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            },
            confirmButton = {
                TextButton(onClick = onConfirm, enabled = remaining > 0) {
                    Text("Allow", fontWeight = FontWeight.SemiBold)
                }
            },
            dismissButton = {
                TextButton(onClick = onCancel) { Text(stringResource(R.string.laptop_cancel)) }
            },
        )
    }
}

@Composable
private fun SectionLabel(text: String) {
    Text(
        text = text.uppercase(),
        style = MaterialTheme.typography.labelSmall,
        color = MaterialTheme.colorScheme.primary,
        fontWeight = FontWeight.Bold,
        letterSpacing = 1.4.sp,
    )
}

private fun smallButtonPadding(): PaddingValues = PaddingValues(horizontal = 12.dp, vertical = 8.dp)
