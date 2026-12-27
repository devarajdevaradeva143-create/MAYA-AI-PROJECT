package com.devaraj.maya.ui.settings

import android.app.Activity
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.outlined.ScreenShare
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Bluetooth
import androidx.compose.material.icons.outlined.BrightnessAuto
import androidx.compose.material.icons.outlined.CloudQueue
import androidx.compose.material.icons.outlined.Computer
import androidx.compose.material.icons.outlined.DarkMode
import androidx.compose.material.icons.outlined.DeleteOutline
import androidx.compose.material.icons.outlined.FileDownload
import androidx.compose.material.icons.outlined.GraphicEq
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Key
import androidx.compose.material.icons.outlined.Language
import androidx.compose.material.icons.outlined.LightMode
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.Memory
import androidx.compose.material.icons.outlined.Palette
import androidx.compose.material.icons.outlined.People
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material.icons.outlined.Smartphone
import androidx.compose.material.icons.outlined.Translate
import androidx.compose.material.icons.outlined.UploadFile
import androidx.compose.material.icons.outlined.Usb
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material.icons.outlined.Wifi
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.devaraj.maya.BuildConfig
import com.devaraj.maya.R
import com.devaraj.maya.data.model.ModelStatus
import com.devaraj.maya.data.prefs.ThemeMode
import com.devaraj.maya.data.wake.VoskModelStatus
import com.devaraj.maya.domain.model.OperatingMode
import com.devaraj.maya.ui.theme.MayaSuccess
import com.devaraj.maya.ui.theme.MayaSuccessLight
import com.devaraj.maya.ui.theme.MayaWarning
import com.devaraj.maya.ui.theme.MayaWarningLight

private enum class SettingsTopic {
    APPEARANCE,
    CONNECTION,
    OPERATING_MODE,
    PHONE_CONTROL,
    PHONE_REMOTE,
    CLOUD_AI,
    VOICE_LANGUAGE,
    WAKE_LISTENER,
    PHONE_MODEL,
    PRIVACY,
    ABOUT,
}

private val LocalSettingsEmbedded = staticCompositionLocalOf { false }

@Composable
fun SettingsScreen(
    state: SettingsUiState,
    themeMode: ThemeMode,
    onThemeChange: (ThemeMode) -> Unit,
    connectionMode: String,
    onConnectionModeChange: (String) -> Unit,
    operatingMode: OperatingMode = OperatingMode.AI,
    onOperatingModeChange: (OperatingMode) -> Unit = {},
    controlEnabled: Boolean,
    onControlEnabledChange: (Boolean) -> Unit,
    requireUnlock: Boolean,
    onRequireUnlockChange: (Boolean) -> Unit,
    phoneRemoteEnabled: Boolean,
    onPhoneRemoteChange: (Boolean) -> Unit,
    screenSharing: Boolean = false,
    onStartScreenShare: (Int, Intent) -> Unit = { _, _ -> },
    onStopScreenShare: () -> Unit = {},
    onExport: (Uri) -> Unit,
    onDeleteAll: () -> Unit,
    onConsumeExportStatus: () -> Unit,
    onConsumeDeleteStatus: () -> Unit,
    onImportModel: (Uri) -> Unit,
    onDeleteModel: () -> Unit,
    onUnloadModel: () -> Unit,
    wakeRunning: Boolean = false,
    onWakeToggle: (Boolean) -> Unit = {},
    wakeNameEnabled: Boolean = false,
    onWakeNameChange: (Boolean) -> Unit = {},
    voskStatus: VoskModelStatus = VoskModelStatus(),
    voskBusy: Boolean = false,
    voskProgress: Int? = null,
    voskMessage: String? = null,
    onImportVosk: (Uri) -> Unit = {},
    onDeleteVosk: () -> Unit = {},
    geminiApiKey: String = "",
    onGeminiKeyChange: (String) -> Unit = {},
    sttLanguage: String = "auto",
    onSttLanguageChange: (String) -> Unit = {},
    onPair: () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    var confirmDelete by remember { mutableStateOf(false) }
    var confirmDeleteModel by remember { mutableStateOf(false) }
    var confirmDeleteVosk by remember { mutableStateOf(false) }
    var openTopicName by rememberSaveable { mutableStateOf<String?>(null) }
    val openTopic = SettingsTopic.values().firstOrNull { it.name == openTopicName }

    val exportLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument("application/json"),
    ) { uri: Uri? ->
        if (uri != null) onExport(uri)
    }

    val modelPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument(),
    ) { uri: Uri? ->
        if (uri != null) onImportModel(uri)
    }

    val voskPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument(),
    ) { uri: Uri? ->
        if (uri != null) onImportVosk(uri)
    }

    val context = LocalContext.current
    val projectionManager = remember(context) {
        context.getSystemService(MediaProjectionManager::class.java)
    }
    val screenCaptureLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartActivityForResult(),
    ) { result ->
        val data = result.data
        if (result.resultCode == Activity.RESULT_OK && data != null) {
            onStartScreenShare(result.resultCode, data)
        }
    }

    LaunchedEffect(state.exportStatus) {
        if (state.exportStatus != null) onConsumeExportStatus()
    }
    LaunchedEffect(state.deleteStatus) {
        if (state.deleteStatus != null) onConsumeDeleteStatus()
    }

    val dark = MaterialTheme.colorScheme.background.luminance() < 0.5f
    val success = if (dark) MayaSuccess else MayaSuccessLight
    val warning = if (dark) MayaWarning else MayaWarningLight
    val primary = MaterialTheme.colorScheme.primary
    val secondary = MaterialTheme.colorScheme.secondary
    val tertiary = MaterialTheme.colorScheme.tertiary

    Box(
        modifier = modifier
            .fillMaxSize()
            .background(
                Brush.verticalGradient(
                    colors = listOf(
                        primary.copy(alpha = 0.10f),
                        MaterialTheme.colorScheme.background,
                    ),
                ),
            ),
    ) {
        if (openTopic == null) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
                    .padding(start = 16.dp, end = 16.dp, top = 14.dp, bottom = 32.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                SettingsHeader()

                SettingsGroupCard {
                    SettingsActionRow(
                        icon = Icons.Outlined.Palette,
                        title = stringResource(R.string.settings_appearance),
                        subtitle = "Theme — System, Light or Dark",
                        accent = primary,
                        onClick = { openTopicName = SettingsTopic.APPEARANCE.name },
                    )
                    SubtleDivider(startIndent = 60.dp)
                    SettingsActionRow(
                        icon = when (connectionMode) {
                            "usb" -> Icons.Outlined.Usb
                            "bt" -> Icons.Outlined.Bluetooth
                            else -> Icons.Outlined.Wifi
                        },
                        title = "Connection mode",
                        subtitle = "Wi-Fi, USB or Bluetooth to laptop",
                        accent = secondary,
                        onClick = { openTopicName = SettingsTopic.CONNECTION.name },
                    )
                    SubtleDivider(startIndent = 60.dp)
                    SettingsActionRow(
                        icon = Icons.Outlined.Computer,
                        title = "Pair laptop",
                        subtitle = "Connect to Maya on your laptop",
                        accent = secondary,
                        onClick = onPair,
                    )
                    SubtleDivider(startIndent = 60.dp)
                    SettingsActionRow(
                        icon = Icons.Outlined.AutoAwesome,
                        title = "Operating mode",
                        subtitle = "AI, REMOTE or HYBRID",
                        accent = tertiary,
                        onClick = { openTopicName = SettingsTopic.OPERATING_MODE.name },
                    )
                }

                SettingsGroupCard {
                    SettingsActionRow(
                        icon = Icons.Outlined.Smartphone,
                        title = "Phone control",
                        subtitle = "Let Maya act on this phone",
                        accent = success,
                        onClick = { openTopicName = SettingsTopic.PHONE_CONTROL.name },
                    )
                    SubtleDivider(startIndent = 60.dp)
                    SettingsActionRow(
                        icon = Icons.AutoMirrored.Outlined.ScreenShare,
                        title = "Phone remote",
                        subtitle = "Laptop → phone control & screen",
                        accent = secondary,
                        onClick = { openTopicName = SettingsTopic.PHONE_REMOTE.name },
                    )
                    SubtleDivider(startIndent = 60.dp)
                    SettingsActionRow(
                        icon = Icons.Outlined.Language,
                        title = "Voice language",
                        subtitle = "Auto, English or Tamil",
                        accent = tertiary,
                        onClick = { openTopicName = SettingsTopic.VOICE_LANGUAGE.name },
                    )
                    SubtleDivider(startIndent = 60.dp)
                    SettingsActionRow(
                        icon = Icons.Outlined.GraphicEq,
                        title = "Wake listener",
                        subtitle = "Claps and \"Maya\" wake word",
                        accent = warning,
                        onClick = { openTopicName = SettingsTopic.WAKE_LISTENER.name },
                    )
                }

                SettingsGroupCard {
                    SettingsActionRow(
                        icon = Icons.Outlined.CloudQueue,
                        title = "Cloud AI (Gemini)",
                        subtitle = "Optional online fallback",
                        accent = primary,
                        onClick = { openTopicName = SettingsTopic.CLOUD_AI.name },
                    )
                    SubtleDivider(startIndent = 60.dp)
                    SettingsActionRow(
                        icon = Icons.Outlined.Memory,
                        title = "Phone model",
                        subtitle = "Offline model stored on phone",
                        accent = success,
                        onClick = { openTopicName = SettingsTopic.PHONE_MODEL.name },
                    )
                }

                SettingsGroupCard {
                    SettingsActionRow(
                        icon = Icons.Outlined.Shield,
                        title = stringResource(R.string.settings_privacy),
                        subtitle = "Export or delete local data",
                        accent = secondary,
                        onClick = { openTopicName = SettingsTopic.PRIVACY.name },
                    )
                    SubtleDivider(startIndent = 60.dp)
                    SettingsActionRow(
                        icon = Icons.Outlined.Info,
                        title = "About",
                        subtitle = "Version and licenses",
                        accent = primary,
                        onClick = { openTopicName = SettingsTopic.ABOUT.name },
                    )
                }

                Text(
                    text = "Maya AI · Private by design · Data stays on your devices.",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.75f),
                    textAlign = TextAlign.Center,
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 2.dp),
                )
            }
        } else {
            val detailTitle = when (openTopic) {
                SettingsTopic.APPEARANCE -> stringResource(R.string.settings_appearance)
                SettingsTopic.CONNECTION -> "Connection mode"
                SettingsTopic.OPERATING_MODE -> "Operating mode"
                SettingsTopic.PHONE_CONTROL -> "Phone control"
                SettingsTopic.PHONE_REMOTE -> "Phone remote"
                SettingsTopic.CLOUD_AI -> "Cloud AI (Gemini)"
                SettingsTopic.VOICE_LANGUAGE -> "Voice language"
                SettingsTopic.WAKE_LISTENER -> "Wake listener"
                SettingsTopic.PHONE_MODEL -> "Phone model"
                SettingsTopic.PRIVACY -> stringResource(R.string.settings_privacy)
                SettingsTopic.ABOUT -> "About"
            }
            SettingsDetailScaffold(
                title = detailTitle,
                onBack = { openTopicName = null },
            ) {
                CompositionLocalProvider(LocalSettingsEmbedded provides true) {
                    when (openTopic) {
                        SettingsTopic.APPEARANCE -> AppearanceSection(
                            themeMode = themeMode,
                            onThemeChange = onThemeChange,
                            accent = primary,
                        )

                        SettingsTopic.CONNECTION -> ConnectionSection(
                            connectionMode = connectionMode,
                            onConnectionModeChange = onConnectionModeChange,
                            onPair = onPair,
                            accent = secondary,
                        )

                        SettingsTopic.OPERATING_MODE -> OperatingModeSection(
                            operatingMode = operatingMode,
                            onOperatingModeChange = onOperatingModeChange,
                            accent = primary,
                        )

                        SettingsTopic.PHONE_CONTROL -> PhoneControlSection(
                            controlEnabled = controlEnabled,
                            onControlEnabledChange = onControlEnabledChange,
                            requireUnlock = requireUnlock,
                            onRequireUnlockChange = onRequireUnlockChange,
                            accent = success,
                        )

                        SettingsTopic.PHONE_REMOTE -> PhoneRemoteSection(
                            phoneRemoteEnabled = phoneRemoteEnabled,
                            onPhoneRemoteChange = onPhoneRemoteChange,
                            screenSharing = screenSharing,
                            canShareScreen = projectionManager != null,
                            screenShareError = state.screenShareError,
                            onStartShare = {
                                val intent = projectionManager?.createScreenCaptureIntent()
                                if (intent != null) screenCaptureLauncher.launch(intent)
                            },
                            onStopShare = onStopScreenShare,
                            accent = secondary,
                            success = success,
                        )

                        SettingsTopic.CLOUD_AI -> CloudAiSection(
                            geminiApiKey = geminiApiKey,
                            onGeminiKeyChange = onGeminiKeyChange,
                            accent = primary,
                            success = success,
                        )

                        SettingsTopic.VOICE_LANGUAGE -> VoiceLanguageSection(
                            sttLanguage = sttLanguage,
                            onSttLanguageChange = onSttLanguageChange,
                            accent = tertiary,
                        )

                        SettingsTopic.WAKE_LISTENER -> WakeListenerSection(
                            wakeRunning = wakeRunning,
                            onWakeToggle = onWakeToggle,
                            wakeNameEnabled = wakeNameEnabled,
                            onWakeNameChange = onWakeNameChange,
                            voskStatus = voskStatus,
                            voskBusy = voskBusy,
                            voskProgress = voskProgress,
                            voskMessage = voskMessage,
                            onImportClick = {
                                voskPicker.launch(
                                    arrayOf("application/zip", "application/x-zip-compressed", "application/octet-stream"),
                                )
                            },
                            onRemoveClick = { confirmDeleteVosk = true },
                            accent = warning,
                            success = success,
                        )

                        SettingsTopic.PHONE_MODEL -> PhoneModelSection(
                            model = state.modelStatus,
                            modelBusy = state.modelBusy,
                            modelProgress = state.modelProgress,
                            modelMessage = state.modelMessage,
                            onImportClick = {
                                modelPicker.launch(
                                    arrayOf("application/octet-stream", "application/gguf", "*/*"),
                                )
                            },
                            onUnload = onUnloadModel,
                            onDeleteClick = { confirmDeleteModel = true },
                            accent = primary,
                            success = success,
                        )

                        SettingsTopic.PRIVACY -> PrivacySection(
                            exportStatus = state.exportStatus,
                            deleteStatus = state.deleteStatus,
                            onExportClick = { exportLauncher.launch("maya-export.json") },
                            onDeleteClick = { confirmDelete = true },
                            accent = success,
                        )

                        SettingsTopic.ABOUT -> AboutSection(primary = primary, tertiary = tertiary)
                    }
                }
            }
        }
    }

    if (confirmDelete) {
        ConfirmDialog(
            title = "Delete all local data?",
            body = "This removes chats, audit log, notifications and pairing tokens from this phone. This cannot be undone.",
            confirmLabel = "Delete",
            onConfirm = {
                confirmDelete = false
                onDeleteAll()
            },
            onDismiss = { confirmDelete = false },
        )
    }

    if (confirmDeleteModel) {
        ConfirmDialog(
            title = "Delete phone model?",
            body = "This removes the GGUF file from this phone. You can import it again later.",
            confirmLabel = "Delete",
            onConfirm = {
                confirmDeleteModel = false
                onDeleteModel()
            },
            onDismiss = { confirmDeleteModel = false },
        )
    }

    if (confirmDeleteVosk) {
        ConfirmDialog(
            title = "Remove wake-word model?",
            body = "Name detection will turn off and the Vosk files are removed from this phone. " +
                "Clap detection keeps working.",
            confirmLabel = "Remove",
            onConfirm = {
                confirmDeleteVosk = false
                onDeleteVosk()
            },
            onDismiss = { confirmDeleteVosk = false },
        )
    }
}

// --- Sections ---------------------------------------------------------------

@Composable
private fun SettingsHeader() {
    Text(
        text = "Settings",
        style = MaterialTheme.typography.headlineLarge,
        fontWeight = FontWeight.Bold,
        color = MaterialTheme.colorScheme.onBackground,
        modifier = Modifier.padding(horizontal = 6.dp, vertical = 6.dp),
    )
}

@Composable
private fun SettingsDetailScaffold(
    title: String,
    onBack: () -> Unit,
    content: @Composable ColumnScope.() -> Unit,
) {
    BackHandler(onBack = onBack)
    Column(modifier = Modifier.fillMaxSize()) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier
                .fillMaxWidth()
                .padding(start = 14.dp, end = 16.dp, top = 12.dp, bottom = 4.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(40.dp)
                    .clip(CircleShape)
                    .background(MaterialTheme.colorScheme.surface.copy(alpha = 0.8f))
                    .border(
                        width = 1.dp,
                        color = MaterialTheme.colorScheme.outline.copy(alpha = 0.35f),
                        shape = CircleShape,
                    ),
                contentAlignment = Alignment.Center,
            ) {
                IconButton(
                    onClick = onBack,
                    modifier = Modifier.size(40.dp),
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                        contentDescription = "Back",
                        tint = MaterialTheme.colorScheme.onBackground,
                        modifier = Modifier.size(20.dp),
                    )
                }
            }
            Spacer(Modifier.width(12.dp))
            Text(
                text = title,
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.onBackground,
            )
        }
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 32.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            content()
        }
    }
}

@Composable
private fun AppearanceSection(
    themeMode: ThemeMode,
    onThemeChange: (ThemeMode) -> Unit,
    accent: Color,
) {
    SettingsCard(
        icon = Icons.Outlined.Palette,
        title = stringResource(R.string.settings_appearance),
        subtitle = "Pick a theme or follow your phone's system setting.",
        accent = accent,
    ) {
        OptionPicker(
            options = listOf(
                ChoiceOption(
                    value = ThemeMode.SYSTEM,
                    label = stringResource(R.string.theme_system),
                    description = "Follow your phone's light or dark setting",
                    icon = Icons.Outlined.BrightnessAuto,
                ),
                ChoiceOption(
                    value = ThemeMode.LIGHT,
                    label = stringResource(R.string.theme_light),
                    description = "Bright surfaces with dark text",
                    icon = Icons.Outlined.LightMode,
                ),
                ChoiceOption(
                    value = ThemeMode.DARK,
                    label = stringResource(R.string.theme_dark),
                    description = "Dim surfaces, easy on the eyes at night",
                    icon = Icons.Outlined.DarkMode,
                ),
            ),
            selected = themeMode,
            onSelect = onThemeChange,
            accent = accent,
        )
    }
}

@Composable
private fun ConnectionSection(
    connectionMode: String,
    onConnectionModeChange: (String) -> Unit,
    onPair: () -> Unit,
    accent: Color,
) {
    val icon = when (connectionMode) {
        "usb" -> Icons.Outlined.Usb
        "bt" -> Icons.Outlined.Bluetooth
        else -> Icons.Outlined.Wifi
    }
    SettingsCard(
        icon = icon,
        title = "Connection mode",
        subtitle = "Choose how this phone reaches the laptop.",
        accent = accent,
    ) {
        OptionPicker(
            options = listOf(
                ChoiceOption(
                    value = "wifi",
                    label = "Wi-Fi",
                    description = "Both devices on the same home network",
                    icon = Icons.Outlined.Wifi,
                ),
                ChoiceOption(
                    value = "usb",
                    label = "USB",
                    description = "Stable wired connection over USB cable",
                    icon = Icons.Outlined.Usb,
                ),
                ChoiceOption(
                    value = "bt",
                    label = "Bluetooth",
                    description = "Pair over Bluetooth PAN tethering",
                    icon = Icons.Outlined.Bluetooth,
                ),
            ),
            selected = connectionMode,
            onSelect = onConnectionModeChange,
            accent = accent,
        )
        Spacer(Modifier.height(10.dp))
        InfoNote(
            text = when (connectionMode) {
                "usb" -> "USB: run `adb reverse tcp:8420 tcp:8420` on the laptop, then connect to 127.0.0.1."
                "bt" -> "Bluetooth: pair and enable Bluetooth PAN (tethering) on the laptop, then enter its IP."
                else -> "Wi-Fi: both devices on the same network."
            },
            tint = accent,
        )
        Spacer(Modifier.height(12.dp))
        Button(
            onClick = onPair,
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text(text = "Pair laptop")
        }
        Spacer(Modifier.height(4.dp))
        Text(
            text = "Start Maya on your laptop, open Settings → Phone server, tap Start server, then use the pairing PIN.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun OperatingModeSection(
    operatingMode: OperatingMode,
    onOperatingModeChange: (OperatingMode) -> Unit,
    accent: Color,
) {
    SettingsCard(
        icon = Icons.Outlined.AutoAwesome,
        title = "Operating mode",
        subtitle = "Choose how Maya works with you and your laptop.",
        accent = accent,
    ) {
        OptionPicker(
            options = listOf(
                ChoiceOption(
                    value = OperatingMode.AI,
                    label = "AI",
                    description = "Maya plans and completes tasks on her own",
                    icon = Icons.Outlined.AutoAwesome,
                ),
                ChoiceOption(
                    value = OperatingMode.REMOTE,
                    label = "REMOTE",
                    description = "You control the laptop directly from this phone",
                    icon = Icons.Outlined.Computer,
                ),
                ChoiceOption(
                    value = OperatingMode.HYBRID,
                    label = "HYBRID",
                    description = "You and Maya work together — your input always wins",
                    icon = Icons.Outlined.People,
                ),
            ),
            selected = operatingMode,
            onSelect = onOperatingModeChange,
            accent = accent,
        )
    }
}

@Composable
private fun PhoneControlSection(
    controlEnabled: Boolean,
    onControlEnabledChange: (Boolean) -> Unit,
    requireUnlock: Boolean,
    onRequireUnlockChange: (Boolean) -> Unit,
    accent: Color,
) {
    SettingsCard(
        icon = Icons.Outlined.Smartphone,
        title = "Phone control",
        subtitle = "Let Maya act on this phone — apps, messages, calls and settings.",
        accent = accent,
    ) {
        ToggleRow(
            title = "Maya control",
            subtitle = "Master switch for all phone actions.",
            checked = controlEnabled,
            onCheckedChange = onControlEnabledChange,
        )
        SubtleDivider()
        ToggleRow(
            title = "Require unlock",
            subtitle = "Only run actions while the phone is unlocked.",
            checked = requireUnlock,
            onCheckedChange = onRequireUnlockChange,
        )
    }
}

@Composable
private fun PhoneRemoteSection(
    phoneRemoteEnabled: Boolean,
    onPhoneRemoteChange: (Boolean) -> Unit,
    screenSharing: Boolean,
    canShareScreen: Boolean,
    screenShareError: String?,
    onStartShare: () -> Unit,
    onStopShare: () -> Unit,
    accent: Color,
    success: Color,
) {
    SettingsCard(
        icon = Icons.AutoMirrored.Outlined.ScreenShare,
        title = "Phone remote",
        subtitle = "Laptop → phone · control, files and screen over LAN.",
        accent = accent,
    ) {
        ToggleRow(
            title = "Allow laptop to control this phone",
            subtitle = "View the screen, inject input, and transfer files over LAN.",
            checked = phoneRemoteEnabled,
            onCheckedChange = onPhoneRemoteChange,
        )
        Spacer(Modifier.height(10.dp))
        SoftPanel {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = stringResource(R.string.screen_share_title),
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.weight(1f),
                )
                if (screenSharing) {
                    StatusBadge(
                        text = stringResource(R.string.screen_share_on),
                        tone = success,
                    )
                }
            }
            Spacer(Modifier.height(4.dp))
            Text(
                text = stringResource(R.string.screen_share_body),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.height(12.dp))
            if (screenSharing) {
                OutlinedButton(
                    onClick = onStopShare,
                    shape = RoundedCornerShape(14.dp),
                    colors = ButtonDefaults.outlinedButtonColors(
                        contentColor = MaterialTheme.colorScheme.error,
                    ),
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.45f)),
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
                ) {
                    Icon(
                        imageVector = Icons.Filled.Stop,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp),
                    )
                    Spacer(Modifier.width(8.dp))
                    Text(text = stringResource(R.string.screen_share_stop))
                }
            } else {
                Button(
                    onClick = onStartShare,
                    enabled = canShareScreen,
                    shape = RoundedCornerShape(14.dp),
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Outlined.ScreenShare,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp),
                    )
                    Spacer(Modifier.width(8.dp))
                    Text(text = stringResource(R.string.screen_share_start))
                }
            }
            screenShareError?.let { message ->
                Text(
                    text = "Screen share failed: $message",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                    modifier = Modifier.padding(top = 8.dp),
                )
            }
        }
    }
}

@Composable
private fun CloudAiSection(
    geminiApiKey: String,
    onGeminiKeyChange: (String) -> Unit,
    accent: Color,
    success: Color,
) {
    var geminiKey by remember { mutableStateOf(geminiApiKey) }
    var showKey by remember { mutableStateOf(false) }
    LaunchedEffect(geminiApiKey) { geminiKey = geminiApiKey }

    SettingsCard(
        icon = Icons.Outlined.CloudQueue,
        title = "Cloud AI (Gemini)",
        subtitle = "Optional fallback when laptop and phone models are offline.",
        accent = accent,
    ) {
        Text(
            text = "When laptop and phone model are both offline, Maya can use Google Gemini. " +
                "Your messages go to Google's servers — only prompts, no local files. " +
                "Get a free key at aistudio.google.com/app/apikey.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(12.dp))
        OutlinedTextField(
            value = geminiKey,
            onValueChange = {
                geminiKey = it
                onGeminiKeyChange(it)
            },
            label = { Text("Gemini API key") },
            placeholder = { Text("AIza...") },
            singleLine = true,
            shape = RoundedCornerShape(14.dp),
            leadingIcon = {
                Icon(
                    imageVector = Icons.Outlined.Key,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                )
            },
            trailingIcon = {
                if (geminiKey.isNotBlank()) {
                    IconButton(onClick = { showKey = !showKey }) {
                        Icon(
                            imageVector = if (showKey) Icons.Outlined.VisibilityOff else Icons.Outlined.Visibility,
                            contentDescription = if (showKey) "Hide key" else "Show key",
                            modifier = Modifier.size(20.dp),
                        )
                    }
                }
            },
            visualTransformation = if (showKey) {
                VisualTransformation.None
            } else {
                PasswordVisualTransformation()
            },
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(10.dp))
        if (geminiKey.isNotBlank()) {
            StatusBadge(
                text = "Key saved · ${geminiKey.take(4)}...${geminiKey.takeLast(4)}",
                tone = success,
            )
        } else {
            StatusBadge(
                text = "Not set",
                tone = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun VoiceLanguageSection(
    sttLanguage: String,
    onSttLanguageChange: (String) -> Unit,
    accent: Color,
) {
    SettingsCard(
        icon = Icons.Outlined.Language,
        title = "Voice language",
        subtitle = "Choose the language you speak to Maya. Auto detects Tamil, English and Thanglish. " +
            "தமிழ் pins Tamil speech recognition.",
        accent = accent,
    ) {
        OptionPicker(
            options = listOf(
                ChoiceOption(
                    value = "auto",
                    label = stringResource(R.string.voice_language_auto),
                    description = "Detects Tamil, English and Thanglish automatically",
                    icon = Icons.Outlined.AutoAwesome,
                ),
                ChoiceOption(
                    value = "en",
                    label = stringResource(R.string.voice_language_english),
                    description = "English speech recognition",
                    icon = Icons.Outlined.Translate,
                ),
                ChoiceOption(
                    value = "ta",
                    label = stringResource(R.string.voice_language_tamil),
                    description = "Tamil speech recognition",
                    icon = Icons.Outlined.Language,
                ),
            ),
            selected = sttLanguage,
            onSelect = onSttLanguageChange,
            accent = accent,
        )
    }
}

@Composable
private fun WakeListenerSection(
    wakeRunning: Boolean,
    onWakeToggle: (Boolean) -> Unit,
    wakeNameEnabled: Boolean,
    onWakeNameChange: (Boolean) -> Unit,
    voskStatus: VoskModelStatus,
    voskBusy: Boolean,
    voskProgress: Int?,
    voskMessage: String?,
    onImportClick: () -> Unit,
    onRemoveClick: () -> Unit,
    accent: Color,
    success: Color,
) {
    SettingsCard(
        icon = Icons.Outlined.GraphicEq,
        title = "Wake listener",
        subtitle = "Clap twice, or say \"Maya\" three times within 10 seconds.",
        accent = accent,
    ) {
        ToggleRow(
            title = "Wake listener",
            subtitle = "Listen in the background for claps and your wake word.",
            checked = wakeRunning,
            onCheckedChange = onWakeToggle,
            modifier = Modifier.testTag("wake_on"),
        )
        SubtleDivider()
        ToggleRow(
            title = "Name \"Maya\"",
            subtitle = if (voskStatus.installed) {
                "Offline name detection · model ${voskStatus.sizeText}"
            } else {
                "Needs the offline Vosk model — import it below."
            },
            checked = wakeNameEnabled,
            onCheckedChange = onWakeNameChange,
            enabled = voskStatus.installed,
        )
        Spacer(Modifier.height(10.dp))
        SoftPanel {
            StatusBadge(
                text = if (voskStatus.installed) "Model ready" else "Model missing",
                tone = if (voskStatus.installed) success else accent,
            )
            Spacer(Modifier.height(8.dp))
            Text(
                text = if (voskStatus.installed) {
                    "Wake-word model ready (${voskStatus.sizeText})."
                } else {
                    "No wake-word model yet. Download vosk-model-small-en-us-0.15.zip (about 40 MB) " +
                        "from alphacephei.com/vosk/models and import the zip below."
                },
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (voskBusy) {
                LinearProgressIndicator(
                    progress = { ((voskProgress ?: 0).coerceIn(0, 100)) / 100f },
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 10.dp)
                        .height(6.dp)
                        .clip(RoundedCornerShape(50)),
                    color = success,
                    trackColor = success.copy(alpha = 0.18f),
                    strokeCap = StrokeCap.Round,
                )
                Text(
                    text = voskProgress?.let { "Importing... $it%" } ?: "Working...",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 6.dp),
                )
            }
        }
        Spacer(Modifier.height(10.dp))
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            OutlinedButton(
                onClick = onImportClick,
                shape = RoundedCornerShape(14.dp),
                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
                modifier = Modifier.weight(1f),
            ) {
                Icon(
                    imageVector = Icons.Outlined.UploadFile,
                    contentDescription = null,
                    modifier = Modifier.size(16.dp),
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    text = if (voskStatus.installed) "Replace model (.zip)" else "Import model (.zip)",
                    maxLines = 1,
                )
            }
            if (voskStatus.installed) {
                TextButton(
                    onClick = onRemoveClick,
                    shape = RoundedCornerShape(14.dp),
                    colors = ButtonDefaults.textButtonColors(
                        contentColor = MaterialTheme.colorScheme.error,
                    ),
                ) {
                    Text("Remove")
                }
            }
        }
        StatusMessage(message = voskMessage)
        Spacer(Modifier.height(8.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(
                imageVector = Icons.Outlined.Lock,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.size(14.dp),
            )
            Spacer(Modifier.width(6.dp))
            Text(
                text = "The Vosk model and microphone audio stay on this phone.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun PhoneModelSection(
    model: ModelStatus,
    modelBusy: Boolean,
    modelProgress: Int?,
    modelMessage: String?,
    onImportClick: () -> Unit,
    onUnload: () -> Unit,
    onDeleteClick: () -> Unit,
    accent: Color,
    success: Color,
) {
    val badge: String
    val tone: Color
    when {
        !model.installed -> {
            badge = "Not installed"
            tone = MaterialTheme.colorScheme.onSurfaceVariant
        }
        !model.valid -> {
            badge = "Invalid file"
            tone = MaterialTheme.colorScheme.error
        }
        model.loaded -> {
            badge = "Loaded"
            tone = success
        }
        else -> {
            badge = "Ready"
            tone = success
        }
    }
    val detail = when {
        !model.installed ->
            "Not installed. Import a GGUF file to chat without the laptop."
        !model.valid ->
            "Invalid model file: ${model.error ?: "not a GGUF model"}"
        model.loaded ->
            "${model.fileName} · ${model.sizeText} · loaded in memory"
        else ->
            "${model.fileName} · ${model.sizeText} · ready"
    }
    val invalid = model.installed && !model.valid

    SettingsCard(
        icon = Icons.Outlined.Memory,
        title = "Phone model",
        subtitle = "Run Maya without the laptop.",
        accent = accent,
    ) {
        Text(
            text = "Offline fallback: tamil-lm-2b Instruct Q4_K_M (about 1.3 GB, Tamil/Tanglish). " +
                "Import a .gguf file; it stays in private app storage.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(10.dp))
        SoftPanel {
            StatusBadge(text = badge, tone = tone)
            Spacer(Modifier.height(8.dp))
            Text(
                text = detail,
                style = MaterialTheme.typography.bodySmall,
                color = if (invalid) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (modelBusy) {
                LinearProgressIndicator(
                    progress = { (modelProgress ?: 0).coerceIn(0, 100) / 100f },
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 10.dp)
                        .height(6.dp)
                        .clip(RoundedCornerShape(50)),
                    color = accent,
                    trackColor = accent.copy(alpha = 0.18f),
                    strokeCap = StrokeCap.Round,
                )
                Text(
                    text = modelProgress?.let { "Importing… $it%" } ?: "Working…",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 6.dp),
                )
            }
        }
        Spacer(Modifier.height(10.dp))
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Button(
                onClick = onImportClick,
                enabled = !modelBusy,
                shape = RoundedCornerShape(14.dp),
                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 10.dp),
                modifier = Modifier.weight(1f),
            ) {
                Icon(
                    imageVector = Icons.Outlined.UploadFile,
                    contentDescription = null,
                    modifier = Modifier.size(16.dp),
                )
                Spacer(Modifier.width(8.dp))
                Text(text = "Import GGUF", maxLines = 1)
            }
            if (model.valid) {
                OutlinedButton(
                    onClick = onUnload,
                    enabled = !modelBusy,
                    shape = RoundedCornerShape(14.dp),
                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 10.dp),
                ) {
                    Text(text = "Unload", maxLines = 1)
                }
                TextButton(
                    onClick = onDeleteClick,
                    enabled = !modelBusy,
                    shape = RoundedCornerShape(14.dp),
                    contentPadding = PaddingValues(horizontal = 8.dp, vertical = 10.dp),
                    colors = ButtonDefaults.textButtonColors(
                        contentColor = MaterialTheme.colorScheme.error,
                    ),
                ) {
                    Text(text = "Delete", maxLines = 1)
                }
            }
        }
        StatusMessage(message = modelMessage)
    }
}

@Composable
private fun PrivacySection(
    exportStatus: String?,
    deleteStatus: String?,
    onExportClick: () -> Unit,
    onDeleteClick: () -> Unit,
    accent: Color,
) {
    SettingsGroupCard {
        SettingsActionRow(
            icon = Icons.Outlined.FileDownload,
            title = "Export data",
            subtitle = "Save chats, settings and audit log to a JSON file.",
            accent = accent,
            onClick = onExportClick,
        )
        SubtleDivider(startIndent = 60.dp)
        SettingsActionRow(
            icon = Icons.Outlined.DeleteOutline,
            title = "Delete all data",
            subtitle = "Remove chats, audit log, notifications and pairing tokens.",
            accent = MaterialTheme.colorScheme.error,
            onClick = onDeleteClick,
        )
        exportStatus?.let {
            Text(
                text = it,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.primary,
                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            )
        }
        deleteStatus?.let {
            Text(
                text = it,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.error,
                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            )
        }
    }
}

@Composable
private fun AboutSection(primary: Color, tertiary: Color) {
    SettingsCard(
        icon = Icons.Outlined.Info,
        title = "About",
        accent = primary,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                modifier = Modifier
                    .size(44.dp)
                    .clip(RoundedCornerShape(14.dp))
                    .background(Brush.linearGradient(listOf(primary, tertiary))),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = "M",
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onPrimary,
                )
            }
            Spacer(Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = "Maya AI",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    text = "${stringResource(R.string.settings_version)} ${BuildConfig.VERSION_NAME}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        Text(
            text = "Local-first assistant. No cloud, no telemetry.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Spacer(Modifier.height(4.dp))
        Text(
            text = "Licenses: AndroidX, Compose, Room, OkHttp, Retrofit, ZXing, Kotlinx Serialization.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun ConfirmDialog(
    title: String,
    body: String,
    confirmLabel: String,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        shape = RoundedCornerShape(24.dp),
        containerColor = MaterialTheme.colorScheme.surface,
        title = { Text(text = title) },
        text = { Text(text = body) },
        confirmButton = {
            TextButton(
                onClick = onConfirm,
                colors = ButtonDefaults.textButtonColors(
                    contentColor = MaterialTheme.colorScheme.error,
                ),
            ) {
                Text(confirmLabel)
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("Cancel") }
        },
    )
}

// --- Building blocks ----------------------------------------------------------

@Composable
private fun SettingsCard(
    icon: ImageVector,
    title: String,
    accent: Color,
    modifier: Modifier = Modifier,
    subtitle: String? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val embedded = LocalSettingsEmbedded.current
    SettingsGroupCard(modifier = modifier) {
        if (!embedded) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 8.dp, vertical = 10.dp),
            ) {
                SettingsIconTile(icon = icon, accent = accent)
                Spacer(Modifier.width(12.dp))
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = title,
                        style = MaterialTheme.typography.bodyLarge,
                        fontWeight = FontWeight.Medium,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    if (subtitle != null) {
                        Text(
                            text = subtitle,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(top = 1.dp),
                        )
                    }
                }
            }
            InsetDivider()
        }
        Column(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 10.dp),
            content = content,
        )
    }
}

@Composable
private fun SettingsGroupCard(
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(22.dp),
        color = MaterialTheme.colorScheme.surface.copy(alpha = 0.92f),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.28f)),
    ) {
        Column(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            content = content,
        )
    }
}

@Composable
private fun SettingsIconTile(
    icon: ImageVector,
    accent: Color,
    modifier: Modifier = Modifier,
) {
    Box(
        modifier = modifier
            .size(40.dp)
            .clip(RoundedCornerShape(12.dp))
            .background(accent),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.surface,
            modifier = Modifier.size(22.dp),
        )
    }
}

@Composable
private fun SettingsActionRow(
    icon: ImageVector,
    title: String,
    accent: Color,
    onClick: () -> Unit,
    subtitle: String? = null,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .clickable(onClick = onClick)
            .padding(horizontal = 8.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        SettingsIconTile(icon = icon, accent = accent)
        Spacer(Modifier.width(12.dp))
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.Medium,
                color = MaterialTheme.colorScheme.onSurface,
            )
            if (subtitle != null) {
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 1.dp),
                )
            }
        }
        Spacer(Modifier.width(8.dp))
        Icon(
            imageVector = Icons.AutoMirrored.Outlined.KeyboardArrowRight,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.size(22.dp),
        )
    }
}

@Composable
private fun InsetDivider() {
    HorizontalDivider(
        modifier = Modifier.padding(start = 60.dp, end = 8.dp),
        thickness = 1.dp,
        color = MaterialTheme.colorScheme.outline.copy(alpha = 0.28f),
    )
}

private data class ChoiceOption<T>(
    val value: T,
    val label: String,
    val description: String,
    val icon: ImageVector,
)

/**
 * Polished single-choice list: illustrated option cards with an animated
 * radio indicator, tinted glass background and colored border for the
 * selected value.
 */
@Composable
private fun <T> OptionPicker(
    options: List<ChoiceOption<T>>,
    selected: T,
    onSelect: (T) -> Unit,
    accent: Color,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .selectableGroup(),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        options.forEach { option ->
            ChoiceRow(
                option = option,
                selected = option.value == selected,
                accent = accent,
                onClick = { onSelect(option.value) },
            )
        }
    }
}

@Composable
private fun <T> ChoiceRow(
    option: ChoiceOption<T>,
    selected: Boolean,
    accent: Color,
    onClick: () -> Unit,
) {
    val shape = RoundedCornerShape(18.dp)
    val neutralFill = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.45f)
    val startColor by animateColorAsState(
        targetValue = if (selected) accent.copy(alpha = 0.22f) else neutralFill,
        animationSpec = tween(180),
        label = "choiceStart",
    )
    val endColor by animateColorAsState(
        targetValue = if (selected) accent.copy(alpha = 0.06f) else neutralFill,
        animationSpec = tween(180),
        label = "choiceEnd",
    )
    val borderColor by animateColorAsState(
        targetValue = if (selected) {
            accent.copy(alpha = 0.85f)
        } else {
            MaterialTheme.colorScheme.outline.copy(alpha = 0.28f)
        },
        animationSpec = tween(180),
        label = "choiceBorder",
    )
    val tileColor by animateColorAsState(
        targetValue = if (selected) accent else accent.copy(alpha = 0.13f),
        animationSpec = tween(180),
        label = "choiceTile",
    )
    val iconTint by animateColorAsState(
        targetValue = if (selected) MaterialTheme.colorScheme.surface else accent,
        animationSpec = tween(180),
        label = "choiceIcon",
    )
    val radioRing by animateColorAsState(
        targetValue = if (selected) {
            accent
        } else {
            MaterialTheme.colorScheme.outline.copy(alpha = 0.55f)
        },
        animationSpec = tween(180),
        label = "choiceRing",
    )
    val radioWidth by animateDpAsState(
        targetValue = if (selected) 2.dp else 1.dp,
        animationSpec = tween(180),
        label = "choiceRingWidth",
    )
    val dotScale by animateFloatAsState(
        targetValue = if (selected) 1f else 0f,
        animationSpec = tween(180),
        label = "choiceDot",
    )

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(Brush.horizontalGradient(listOf(startColor, endColor)), shape)
            .border(1.dp, borderColor, shape)
            .selectable(
                selected = selected,
                role = Role.RadioButton,
                onClick = onClick,
            )
            .padding(horizontal = 12.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            modifier = Modifier
                .size(40.dp)
                .clip(RoundedCornerShape(13.dp))
                .background(tileColor),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                imageVector = option.icon,
                contentDescription = null,
                tint = iconTint,
                modifier = Modifier.size(21.dp),
            )
        }
        Spacer(Modifier.width(12.dp))
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = option.label,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Spacer(Modifier.height(2.dp))
            Text(
                text = option.description,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Spacer(Modifier.width(10.dp))
        Box(
            modifier = Modifier
                .size(22.dp)
                .border(radioWidth, radioRing, CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            Box(
                modifier = Modifier
                    .size(10.dp)
                    .scale(dotScale)
                    .clip(CircleShape)
                    .background(accent),
            )
        }
    }
}

@Composable
private fun ToggleRow(
    title: String,
    subtitle: String?,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .toggleable(
                value = checked,
                enabled = enabled,
                role = Role.Switch,
                onValueChange = onCheckedChange,
            )
            .padding(vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(
            modifier = Modifier
                .weight(1f)
                .padding(end = 12.dp),
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.Medium,
                color = MaterialTheme.colorScheme.onSurface.copy(alpha = if (enabled) 1f else 0.45f),
            )
            if (subtitle != null) {
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = if (enabled) 1f else 0.55f),
                    modifier = Modifier.padding(top = 1.dp),
                )
            }
        }
        Switch(
            checked = checked,
            onCheckedChange = null,
            enabled = enabled,
        )
    }
}

@Composable
private fun InfoNote(
    text: String,
    tint: Color,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .background(tint.copy(alpha = 0.09f))
            .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalAlignment = Alignment.Top,
    ) {
        Icon(
            imageVector = Icons.Outlined.Info,
            contentDescription = null,
            tint = tint,
            modifier = Modifier
                .padding(top = 1.dp)
                .size(15.dp),
        )
        Spacer(Modifier.width(8.dp))
        Text(
            text = text,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.weight(1f),
        )
    }
}

@Composable
private fun SoftPanel(
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.55f))
            .padding(14.dp),
        content = content,
    )
}

@Composable
private fun StatusBadge(
    text: String,
    tone: Color,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier = modifier
            .clip(RoundedCornerShape(50))
            .background(tone.copy(alpha = 0.14f))
            .padding(horizontal = 10.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            modifier = Modifier
                .size(6.dp)
                .background(tone, CircleShape),
        )
        Spacer(Modifier.width(6.dp))
        Text(
            text = text,
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.SemiBold,
            color = tone,
        )
    }
}

@Composable
private fun SubtleDivider(startIndent: Dp = 0.dp) {
    HorizontalDivider(
        modifier = Modifier.padding(start = startIndent, top = 4.dp, bottom = 4.dp),
        thickness = 1.dp,
        color = MaterialTheme.colorScheme.outline.copy(alpha = 0.35f),
    )
}

@Composable
private fun StatusMessage(message: String?, modifier: Modifier = Modifier) {
    if (message == null) return
    val isError = message.startsWith("Import failed") || message.startsWith("Could not")
    Text(
        text = message,
        style = MaterialTheme.typography.bodySmall,
        color = if (isError) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary,
        modifier = modifier.padding(top = 8.dp),
    )
}
