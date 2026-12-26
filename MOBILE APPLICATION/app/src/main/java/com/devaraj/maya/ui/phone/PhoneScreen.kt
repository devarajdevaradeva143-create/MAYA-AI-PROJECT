package com.devaraj.maya.ui.phone

import androidx.core.net.toUri

import android.Manifest
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.devaraj.maya.R
import com.devaraj.maya.data.local.entity.AuditEntity
import com.devaraj.maya.data.local.entity.NotificationEntity
import com.devaraj.maya.data.repo.AppEntry
import com.devaraj.maya.data.repo.CallEntry
import com.devaraj.maya.data.repo.SmsEntry
import com.devaraj.maya.service.MayaAccessibilityService
import com.devaraj.maya.ui.theme.GlassCard
import com.devaraj.maya.ui.theme.GlassPanel
import com.devaraj.maya.ui.theme.NeonAlertDialog
import com.devaraj.maya.ui.theme.NeonBadge
import com.devaraj.maya.ui.theme.NeonPageHeader
import com.devaraj.maya.ui.theme.NeonPill
import com.devaraj.maya.ui.theme.NeonPrimaryButton
import com.devaraj.maya.ui.theme.NeonSecondaryButton
import com.devaraj.maya.ui.theme.NeonToggleRow
import com.devaraj.maya.ui.theme.neonTextFieldColors
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

@Composable
fun PhoneScreen(
    state: PhoneUiState,
    filteredApps: List<AppEntry>,
    onControlEnabledChange: (Boolean) -> Unit,
    onRequireUnlockChange: (Boolean) -> Unit,
    onTabSelect: (PhoneTab) -> Unit,
    onQueryChange: (String) -> Unit,
    onOpenApp: (AppEntry) -> Unit,
    onOpenAppInfo: (AppEntry) -> Unit,
    onRefreshMessages: () -> Unit,
    onRequestSms: (String, String) -> Unit,
    onConfirmSms: () -> Unit,
    onCancelSms: () -> Unit,
    onRequestCall: (String) -> Unit,
    onConfirmCall: () -> Unit,
    onCancelCall: () -> Unit,
    onRequestWhatsApp: (String, String) -> Unit,
    onConfirmWhatsApp: () -> Unit,
    onCancelWhatsApp: () -> Unit,
    onPermissionResult: (String, Boolean) -> Unit,
    onPermissionRequestConsumed: () -> Unit,
    onReadScreen: () -> Unit,
    onScreenBack: () -> Unit,
    onScreenHome: () -> Unit,
    onClickOnScreen: (String) -> Unit,
    onClearScreenText: () -> Unit,
    onFolderPicked: (Uri) -> Unit,
    onFolderRemoved: (String) -> Unit,
    onRefreshPermissionStatus: () -> Unit,
    onConsumeMessage: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    val snackbar = remember { SnackbarHostState() }

    var smsTo by rememberSaveable { mutableStateOf("") }
    var smsBody by rememberSaveable { mutableStateOf("") }
    var callNumber by rememberSaveable { mutableStateOf("") }
    var waTo by rememberSaveable { mutableStateOf("") }
    var waText by rememberSaveable { mutableStateOf("") }
    var clickText by rememberSaveable { mutableStateOf("") }
    var pendingPermission by remember { mutableStateOf<String?>(null) }

    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { granted ->
        pendingPermission?.let { onPermissionResult(it, granted) }
        pendingPermission = null
    }
    val notificationPermissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { granted ->
        onPermissionResult(Manifest.permission.POST_NOTIFICATIONS, granted)
    }
    val folderPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocumentTree(),
    ) { uri -> if (uri != null) onFolderPicked(uri) }

    LaunchedEffect(Unit) { onRefreshPermissionStatus() }

    LaunchedEffect(state.permissionToRequest) {
        val permission = state.permissionToRequest
        if (permission != null) {
            pendingPermission = permission
            permissionLauncher.launch(permission)
            onPermissionRequestConsumed()
        }
    }

    LaunchedEffect(state.message) {
        state.message?.let {
            snackbar.showSnackbar(it)
            onConsumeMessage()
        }
    }

    Scaffold(
        modifier = modifier.fillMaxSize(),
        containerColor = Color.Transparent,
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item {
                NeonPageHeader(
                    eyebrow = "Device control",
                    title = stringResource(R.string.phone_control_title),
                )
            }

            item {
                GlassCard(
                    shape = RoundedCornerShape(24.dp),
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
                ) {
                    NeonToggleRow(
                        title = stringResource(R.string.phone_master_switch),
                        subtitle = stringResource(R.string.phone_master_switch_hint),
                        checked = state.controlEnabled,
                        onCheckedChange = onControlEnabledChange,
                    )
                    NeonToggleRow(
                        title = stringResource(R.string.phone_require_unlock),
                        subtitle = stringResource(R.string.phone_require_unlock_hint),
                        checked = state.requireUnlock,
                        onCheckedChange = onRequireUnlockChange,
                    )
                }
            }

            if (!state.controlEnabled) {
                item {
                    GlassPanel(
                        shape = RoundedCornerShape(16.dp),
                        contentPadding = PaddingValues(12.dp),
                    ) {
                        Text(
                            text = stringResource(R.string.phone_control_off_banner),
                            color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodyMedium,
                        )
                    }
                }
            }

            item { SectionLabel(stringResource(R.string.phone_permissions_title)) }
            item {
                NeonSecondaryButton(
                    onClick = { notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS) },
                    modifier = Modifier.fillMaxWidth(),
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
                ) { Text("Request notification permission (for control service)") }
            }
            item { PermissionDashboard(context = context, state = state) }
            item {
                Text(
                    text = stringResource(R.string.phone_restricted_settings_hint),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            item {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                        PhoneTab.values().take(3).forEach { tab ->
                            NeonPill(
                                text = tabLabel(tab),
                                selected = state.selectedTab == tab,
                                onClick = { onTabSelect(tab) },
                                modifier = Modifier.weight(1f),
                            )
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                        PhoneTab.values().drop(3).forEach { tab ->
                            NeonPill(
                                text = tabLabel(tab),
                                selected = state.selectedTab == tab,
                                onClick = { onTabSelect(tab) },
                                modifier = Modifier.weight(1f),
                            )
                        }
                    }
                }
            }

            when (state.selectedTab) {
                PhoneTab.APPS -> {
                    item {
                        OutlinedTextField(
                            value = state.query,
                            onValueChange = onQueryChange,
                            label = { Text(stringResource(R.string.phone_apps_search)) },
                            singleLine = true,
                            shape = RoundedCornerShape(16.dp),
                            colors = neonTextFieldColors(),
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                    if (filteredApps.isEmpty()) {
                        item {
                            Text(
                                text = stringResource(R.string.phone_apps_empty),
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    } else {
                        items(filteredApps, key = { it.packageName }) { entry ->
                            AppRow(
                                entry = entry,
                                enabled = state.controlEnabled,
                                onOpen = { onOpenApp(entry) },
                                onInfo = { onOpenAppInfo(entry) },
                            )
                        }
                    }
                }

                PhoneTab.MESSAGES -> {
                    item {
                        MessagesSection(
                            state = state,
                            smsTo = smsTo,
                            smsBody = smsBody,
                            callNumber = callNumber,
                            onSmsToChange = { smsTo = it },
                            onSmsBodyChange = { smsBody = it },
                            onCallNumberChange = { callNumber = it },
                            onRequestSms = { onRequestSms(smsTo, smsBody) },
                            onRequestCall = onRequestCall,
                            onRefresh = onRefreshMessages,
                        )
                    }
                    item {
                        WhatsAppSection(
                            state = state,
                            waTo = waTo,
                            waText = waText,
                            onWaToChange = { waTo = it },
                            onWaTextChange = { waText = it },
                            onRequestWhatsApp = { onRequestWhatsApp(waTo, waText) },
                        )
                    }
                }

                PhoneTab.NOTIFICATIONS -> item { NotificationsSection(state.notifications) }

                PhoneTab.FILES -> {
                    item {
                        FilesSection(
                            state = state,
                            onPick = { folderPicker.launch(null) },
                            onRemove = onFolderRemoved,
                        )
                    }
                }

                PhoneTab.SCREEN -> {
                    item {
                        ScreenSection(
                            state = state,
                            clickText = clickText,
                            onTextChange = { clickText = it },
                            onRead = onReadScreen,
                            onBack = onScreenBack,
                            onHome = onScreenHome,
                            onClickByText = { onClickOnScreen(clickText) },
                            onClear = onClearScreenText,
                            onEnableAccessibility = { MayaAccessibilityService.openSettings(context) },
                        )
                    }
                }
            }

            item {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(1.dp)
                        .background(
                            Brush.horizontalGradient(
                                listOf(
                                    Color.Transparent,
                                    MaterialTheme.colorScheme.primary.copy(alpha = 0.28f),
                                    Color.Transparent,
                                ),
                            ),
                        ),
                )
            }
            item { SectionLabel(stringResource(R.string.phone_audit_title)) }
            if (state.audit.isEmpty()) {
                item {
                    Text(
                        text = stringResource(R.string.phone_audit_empty),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            } else {
                items(state.audit, key = { it.id }) { entry -> AuditRow(entry) }
            }

            item { Spacer(modifier = Modifier.height(8.dp)) }
        }
    }

    state.pendingSms?.let { pending ->
        NeonAlertDialog(
            onDismissRequest = onCancelSms,
            title = { Text(stringResource(R.string.phone_confirm_sms_title)) },
            text = {
                Text(
                    stringResource(
                        R.string.phone_confirm_sms_body,
                        pending.address,
                        pending.body.take(160),
                    ),
                )
            },
            confirmButton = {
                TextButton(onClick = onConfirmSms) {
                    Text(stringResource(R.string.phone_confirm_send), fontWeight = FontWeight.SemiBold)
                }
            },
            dismissButton = {
                TextButton(onClick = onCancelSms) { Text(stringResource(R.string.laptop_cancel)) }
            },
        )
    }

    state.pendingCall?.let { pending ->
        NeonAlertDialog(
            onDismissRequest = onCancelCall,
            title = { Text(stringResource(R.string.phone_confirm_call_title)) },
            text = { Text(stringResource(R.string.phone_confirm_call_body, pending.number)) },
            confirmButton = {
                TextButton(onClick = onConfirmCall) {
                    Text(stringResource(R.string.phone_confirm_call), fontWeight = FontWeight.SemiBold)
                }
            },
            dismissButton = {
                TextButton(onClick = onCancelCall) { Text(stringResource(R.string.laptop_cancel)) }
            },
        )
    }

    state.pendingWhatsApp?.let { pending ->
        NeonAlertDialog(
            onDismissRequest = onCancelWhatsApp,
            title = { Text(stringResource(R.string.phone_whatsapp_section)) },
            text = { Text("Send to ${pending.number}:\n\n${pending.text.take(200)}") },
            confirmButton = {
                TextButton(onClick = onConfirmWhatsApp) {
                    Text(stringResource(R.string.phone_whatsapp_send), fontWeight = FontWeight.SemiBold)
                }
            },
            dismissButton = {
                TextButton(onClick = onCancelWhatsApp) { Text(stringResource(R.string.laptop_cancel)) }
            },
        )
    }
}

@Composable
private fun tabLabel(tab: PhoneTab): String = when (tab) {
    PhoneTab.APPS -> stringResource(R.string.phone_tab_apps)
    PhoneTab.MESSAGES -> stringResource(R.string.phone_tab_messages)
    PhoneTab.NOTIFICATIONS -> stringResource(R.string.phone_tab_notifications)
    PhoneTab.FILES -> stringResource(R.string.phone_tab_files)
    PhoneTab.SCREEN -> stringResource(R.string.phone_tab_screen)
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

@Composable
private fun SubHeading(text: String) {
    Text(
        text = text,
        style = MaterialTheme.typography.titleMedium,
        fontWeight = FontWeight.SemiBold,
        color = MaterialTheme.colorScheme.onBackground,
    )
}

@Composable
private fun PermissionDashboard(context: Context, state: PhoneUiState) {
    fun granted(permission: String): Boolean = ContextCompat.checkSelfPermission(
        context,
        permission,
    ) == android.content.pm.PackageManager.PERMISSION_GRANTED

    val appDetails = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS).apply {
        data = Uri.fromParts("package", context.packageName, null)
    }
    val items = listOf(
        PermissionItem(
            stringResource(R.string.phone_permission_accessibility),
            if (state.accessibilityOn) stringResource(R.string.phone_status_granted) else stringResource(R.string.phone_status_not_granted),
            Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS),
        ),
        PermissionItem(
            stringResource(R.string.phone_permission_notifications),
            if (state.notificationsOn) stringResource(R.string.phone_status_granted) else stringResource(R.string.phone_status_not_granted),
            Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS),
        ),
        PermissionItem(
            stringResource(R.string.phone_permission_sms),
            if (granted(Manifest.permission.READ_SMS)) stringResource(R.string.phone_status_granted) else stringResource(R.string.phone_status_not_granted),
            appDetails,
        ),
        PermissionItem(
            stringResource(R.string.phone_permission_phone),
            if (granted(Manifest.permission.CALL_PHONE)) stringResource(R.string.phone_status_granted) else stringResource(R.string.phone_status_not_granted),
            appDetails,
        ),
        PermissionItem(
            stringResource(R.string.phone_permission_contacts),
            if (granted(Manifest.permission.READ_CONTACTS)) stringResource(R.string.phone_status_granted) else stringResource(R.string.phone_status_not_granted),
            appDetails,
        ),
        PermissionItem(stringResource(R.string.phone_permission_files), stringResource(R.string.phone_status_optional), appDetails),
        PermissionItem(stringResource(R.string.phone_permission_battery), stringResource(R.string.phone_status_optional), Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)),
        PermissionItem(stringResource(R.string.phone_permission_overlay), stringResource(R.string.phone_status_optional), Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION).apply { data = Uri.fromParts("package", context.packageName, null) }),
    )
    val grantedLabel = stringResource(R.string.phone_status_granted)
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        items.forEach { item ->
            val isGranted = item.status == grantedLabel
            val shape = RoundedCornerShape(16.dp)
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(shape)
                    .background(
                        MaterialTheme.colorScheme.surface.copy(alpha = 0.5f),
                        shape,
                    )
                    .border(
                        1.dp,
                        MaterialTheme.colorScheme.primary.copy(alpha = if (isGranted) 0.42f else 0.16f),
                        shape,
                    )
                    .clickable {
                        runCatching {
                            context.startActivity(Intent(item.intent).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                        }
                    }
                    .padding(horizontal = 12.dp, vertical = 11.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = item.label,
                        style = MaterialTheme.typography.bodyLarge,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    Text(
                        text = stringResource(R.string.phone_open_settings),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                if (isGranted) {
                    NeonBadge(text = item.status, color = MaterialTheme.colorScheme.primary)
                } else {
                    Text(
                        text = item.status,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                Icon(
                    imageVector = Icons.AutoMirrored.Outlined.KeyboardArrowRight,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier
                        .padding(start = 4.dp)
                        .size(18.dp),
                )
            }
        }
    }
}

private data class PermissionItem(val label: String, val status: String, val intent: Intent)

@Composable
private fun MessagesSection(
    state: PhoneUiState,
    smsTo: String,
    smsBody: String,
    callNumber: String,
    onSmsToChange: (String) -> Unit,
    onSmsBodyChange: (String) -> Unit,
    onCallNumberChange: (String) -> Unit,
    onRequestSms: () -> Unit,
    onRequestCall: (String) -> Unit,
    onRefresh: () -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        GlassCard(
            shape = RoundedCornerShape(22.dp),
            contentPadding = PaddingValues(16.dp),
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(stringResource(R.string.phone_sms_section), style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                OutlinedTextField(
                    value = smsTo,
                    onValueChange = onSmsToChange,
                    label = { Text(stringResource(R.string.phone_sms_to)) },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                    shape = RoundedCornerShape(16.dp),
                    colors = neonTextFieldColors(),
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = smsBody,
                    onValueChange = onSmsBodyChange,
                    label = { Text(stringResource(R.string.phone_sms_body)) },
                    minLines = 2,
                    shape = RoundedCornerShape(16.dp),
                    colors = neonTextFieldColors(),
                    modifier = Modifier.fillMaxWidth(),
                )
                ButtonRow(
                    primary = stringResource(R.string.phone_sms_send),
                    secondary = stringResource(R.string.phone_refresh),
                    enabled = state.controlEnabled,
                    onPrimary = onRequestSms,
                    onSecondary = onRefresh,
                )

                Text(stringResource(R.string.phone_calls_section), style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                OutlinedTextField(
                    value = callNumber,
                    onValueChange = onCallNumberChange,
                    label = { Text(stringResource(R.string.phone_call_number)) },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                    shape = RoundedCornerShape(16.dp),
                    colors = neonTextFieldColors(),
                    modifier = Modifier.fillMaxWidth(),
                )
                ButtonRow(
                    primary = stringResource(R.string.phone_call_dial),
                    secondary = null,
                    enabled = state.controlEnabled,
                    onPrimary = { onRequestCall(callNumber) },
                    onSecondary = {},
                )
            }
        }

        if (state.callLog.isNotEmpty()) {
            Text(stringResource(R.string.phone_recent_calls), style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onBackground)
            state.callLog.take(10).forEach { call -> CallRow(call, state.controlEnabled, onRequestCall) }
        }

        Text(stringResource(R.string.phone_recent_sms), style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onBackground)
        if (state.sms.isEmpty()) {
            Text(stringResource(R.string.phone_sms_empty), color = MaterialTheme.colorScheme.onSurfaceVariant)
        } else {
            state.sms.take(20).forEach { sms -> SmsRow(sms) }
        }
    }
}

@Composable
private fun ButtonRow(
    primary: String,
    secondary: String?,
    enabled: Boolean,
    onPrimary: () -> Unit,
    onSecondary: () -> Unit,
) {
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        NeonPrimaryButton(
            onClick = onPrimary,
            enabled = enabled,
            contentPadding = PaddingValues(horizontal = 18.dp, vertical = 10.dp),
        ) { Text(primary) }
        if (secondary != null) {
            NeonSecondaryButton(
                onClick = onSecondary,
                contentPadding = PaddingValues(horizontal = 18.dp, vertical = 9.dp),
            ) { Text(secondary) }
        }
    }
}

@Composable
private fun SmsRow(sms: SmsEntry) {
    GlassPanel(
        shape = RoundedCornerShape(16.dp),
        contentPadding = PaddingValues(12.dp),
    ) {
        Text(
            text = "${if (sms.type == 2) "↑" else "↓"} ${sms.address}",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Text(
            text = sms.body,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Text(
            text = formatTime(sms.date),
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun CallRow(call: CallEntry, enabled: Boolean, onCall: (String) -> Unit) {
    GlassPanel(
        shape = RoundedCornerShape(16.dp),
        contentPadding = PaddingValues(12.dp),
    ) {
        Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = call.name ?: call.number,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    text = "${call.number} · ${formatTime(call.date)}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            TextButton(onClick = { onCall(call.number) }, enabled = enabled) {
                Text(stringResource(R.string.phone_call_dial))
            }
        }
    }
}

@Composable
private fun NotificationsSection(notifications: List<NotificationEntity>) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        GlassCard(
            shape = RoundedCornerShape(22.dp),
            contentPadding = PaddingValues(16.dp),
        ) {
            Text(
                text = stringResource(R.string.phone_notifications_captured),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            Spacer(modifier = Modifier.height(8.dp))
            if (notifications.isEmpty()) {
                Text(stringResource(R.string.phone_notifications_empty), color = MaterialTheme.colorScheme.onSurfaceVariant)
            } else {
                notifications.take(30).forEach { n ->
                    GlassPanel(
                        shape = RoundedCornerShape(14.dp),
                        contentPadding = PaddingValues(12.dp),
                        modifier = Modifier.padding(bottom = 8.dp),
                    ) {
                        Text(
                            text = "${n.packageName} · ${formatTime(n.postedAt)}",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        n.title?.let {
                            Text(
                                text = it,
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurface,
                            )
                        }
                        n.body?.let {
                            Text(
                                text = it,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun FilesSection(
    state: PhoneUiState,
    onPick: () -> Unit,
    onRemove: (String) -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        GlassCard(
            shape = RoundedCornerShape(22.dp),
            contentPadding = PaddingValues(16.dp),
        ) {
            Text(
                text = stringResource(R.string.phone_files_section),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            Text(
                text = stringResource(R.string.phone_files_hint),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 4.dp, bottom = 10.dp),
            )
            NeonSecondaryButton(
                onClick = onPick,
                enabled = state.controlEnabled,
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 9.dp),
            ) { Text(stringResource(R.string.phone_files_pick)) }
            Spacer(modifier = Modifier.height(8.dp))
            if (state.pickedFolders.isEmpty()) {
                Text(stringResource(R.string.phone_files_empty), color = MaterialTheme.colorScheme.onSurfaceVariant)
            } else {
                state.pickedFolders.forEach { uri ->
                    GlassPanel(
                        shape = RoundedCornerShape(14.dp),
                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp),
                        modifier = Modifier.padding(bottom = 8.dp),
                    ) {
                        Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                text = runCatching { uri.toUri().lastPathSegment ?: uri }.getOrDefault(uri),
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurface,
                                modifier = Modifier.weight(1f),
                            )
                            TextButton(onClick = { onRemove(uri) }) {
                                Text(stringResource(R.string.phone_files_remove))
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ScreenSection(
    state: PhoneUiState,
    clickText: String,
    onTextChange: (String) -> Unit,
    onRead: () -> Unit,
    onBack: () -> Unit,
    onHome: () -> Unit,
    onClickByText: () -> Unit,
    onClear: () -> Unit,
    onEnableAccessibility: () -> Unit,
) {
    GlassCard(
        shape = RoundedCornerShape(22.dp),
        contentPadding = PaddingValues(16.dp),
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = stringResource(R.string.phone_screen_section),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            Text(
                text = stringResource(
                    if (state.accessibilityOn) R.string.phone_screen_access_on else R.string.phone_screen_access_off,
                ),
                style = MaterialTheme.typography.bodySmall,
                color = if (state.accessibilityOn) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error,
            )
            if (!state.accessibilityOn) {
                NeonSecondaryButton(
                    onClick = onEnableAccessibility,
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 9.dp),
                ) { Text(stringResource(R.string.phone_open_settings)) }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                NeonSecondaryButton(
                    onClick = onBack,
                    enabled = state.controlEnabled && state.accessibilityOn,
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 9.dp),
                ) { Text(stringResource(R.string.phone_screen_back)) }
                NeonSecondaryButton(
                    onClick = onHome,
                    enabled = state.controlEnabled && state.accessibilityOn,
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 9.dp),
                ) { Text(stringResource(R.string.phone_screen_home)) }
            }
            ButtonRow(
                primary = stringResource(R.string.phone_screen_read),
                secondary = stringResource(R.string.phone_refresh),
                enabled = state.controlEnabled && state.accessibilityOn,
                onPrimary = onRead,
                onSecondary = onClear,
            )
            OutlinedTextField(
                value = clickText,
                onValueChange = onTextChange,
                label = { Text(stringResource(R.string.phone_screen_click_label)) },
                singleLine = true,
                shape = RoundedCornerShape(16.dp),
                colors = neonTextFieldColors(),
                modifier = Modifier.fillMaxWidth(),
            )
            NeonSecondaryButton(
                onClick = onClickByText,
                enabled = state.controlEnabled && state.accessibilityOn && clickText.isNotBlank(),
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 9.dp),
            ) { Text(stringResource(R.string.phone_screen_click)) }
            if (state.screenText.isNotBlank()) {
                Text(
                    text = stringResource(R.string.phone_screen_result),
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                GlassPanel(
                    shape = RoundedCornerShape(14.dp),
                    contentPadding = PaddingValues(12.dp),
                ) {
                    Text(
                        text = state.screenText,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
private fun AppRow(
    entry: AppEntry,
    enabled: Boolean,
    onOpen: () -> Unit,
    onInfo: () -> Unit,
) {
    GlassPanel(
        shape = RoundedCornerShape(18.dp),
        contentPadding = PaddingValues(14.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                contentAlignment = Alignment.Center,
                modifier = Modifier
                    .size(38.dp)
                    .clip(RoundedCornerShape(12.dp))
                    .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.16f)),
            ) {
                Text(
                    text = entry.label.take(1).uppercase(),
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.primary,
                )
            }
            Spacer(modifier = Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = entry.label,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    text = entry.packageName,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(top = 6.dp)) {
            TextButton(onClick = onOpen, enabled = enabled) { Text(stringResource(R.string.phone_apps_open)) }
            TextButton(onClick = onInfo, enabled = enabled) { Text(stringResource(R.string.phone_apps_info)) }
        }
    }
}

@Composable
private fun WhatsAppSection(
    state: PhoneUiState,
    waTo: String,
    waText: String,
    onWaToChange: (String) -> Unit,
    onWaTextChange: (String) -> Unit,
    onRequestWhatsApp: () -> Unit,
) {
    GlassCard(
        shape = RoundedCornerShape(22.dp),
        contentPadding = PaddingValues(16.dp),
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = stringResource(R.string.phone_whatsapp_section),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            OutlinedTextField(
                value = waTo,
                onValueChange = onWaToChange,
                label = { Text(stringResource(R.string.phone_whatsapp_to)) },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                shape = RoundedCornerShape(16.dp),
                colors = neonTextFieldColors(),
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = waText,
                onValueChange = onWaTextChange,
                label = { Text(stringResource(R.string.phone_whatsapp_body)) },
                minLines = 2,
                shape = RoundedCornerShape(16.dp),
                colors = neonTextFieldColors(),
                modifier = Modifier.fillMaxWidth(),
            )
            ButtonRow(
                primary = stringResource(R.string.phone_whatsapp_send),
                secondary = null,
                enabled = state.controlEnabled,
                onPrimary = onRequestWhatsApp,
                onSecondary = {},
            )
            Text(
                text = stringResource(R.string.phone_whatsapp_notifications),
                style = MaterialTheme.typography.titleSmall,
                modifier = Modifier.padding(top = 4.dp),
            )
            val waNotifs = state.notifications.filter { it.packageName == "com.whatsapp" }
            if (waNotifs.isEmpty()) {
                Text(
                    text = "No WhatsApp notifications captured yet.",
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    style = MaterialTheme.typography.bodySmall,
                )
            } else {
                waNotifs.take(10).forEach { n ->
                    GlassPanel(
                        shape = RoundedCornerShape(14.dp),
                        contentPadding = PaddingValues(12.dp),
                    ) {
                        n.title?.let {
                            Text(
                                text = it,
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurface,
                            )
                        }
                        n.body?.let {
                            Text(
                                text = it,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        Text(
                            text = formatTime(n.postedAt),
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun AuditRow(entry: AuditEntity) {
    val fmt = remember { SimpleDateFormat("MMM d, HH:mm", Locale.getDefault()) }
    GlassPanel(
        shape = RoundedCornerShape(14.dp),
        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
    ) {
        Text(
            text = "${entry.action} — ${if (entry.allowed) stringResource(R.string.phone_audit_allowed) else stringResource(R.string.phone_audit_blocked)}",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Text(
            text = "${entry.detail} · ${fmt.format(Date(entry.createdAt))}",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun formatTime(ms: Long): String {
    val fmt = remember { SimpleDateFormat("MMM d, HH:mm", Locale.getDefault()) }
    return if (ms <= 0) "—" else fmt.format(Date(ms))
}
