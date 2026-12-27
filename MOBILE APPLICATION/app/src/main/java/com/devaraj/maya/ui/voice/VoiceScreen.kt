package com.devaraj.maya.ui.voice

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.VolumeDown
import androidx.compose.material.icons.automirrored.outlined.VolumeUp
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.GraphicEq
import androidx.compose.material.icons.outlined.Language
import androidx.compose.material.icons.outlined.Lightbulb
import androidx.compose.material.icons.outlined.Mic
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.devaraj.maya.R
import com.devaraj.maya.domain.model.OperatingMode
import com.devaraj.maya.ui.theme.GlassCard
import com.devaraj.maya.ui.theme.GlassPanel
import com.devaraj.maya.ui.theme.NeonIconCircle
import com.devaraj.maya.ui.theme.NeonPrimaryButton
import com.devaraj.maya.ui.theme.NeonSecondaryButton
import com.devaraj.maya.ui.theme.isNeonDark
import kotlin.math.PI
import kotlin.math.roundToInt
import kotlin.math.sin

@Composable
fun VoiceScreen(
    state: VoiceUiState,
    onStartListening: () -> Unit,
    onStop: () -> Unit,
    onSttLanguageChange: (String) -> Unit = {},
    onTtsEngineChange: (String) -> Unit = {},
    onTtsVolumeChange: (Float) -> Unit = {},
    onOperatingModeChange: (OperatingMode) -> Unit = {},
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    var quickPanel by remember { mutableStateOf<VoiceQuickPanel?>(null) }
    var hasMicPermission by remember {
        mutableStateOf(
            ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) ==
                PackageManager.PERMISSION_GRANTED,
        )
    }
    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { granted ->
        hasMicPermission = granted
        if (granted) onStartListening()
    }

    val scroll = rememberScrollState()
    val active = state.phase == VoicePhase.Listening ||
        state.phase == VoicePhase.Thinking ||
        state.phase == VoicePhase.Speaking

    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp, vertical = 12.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        BoxWithConstraints(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .verticalScroll(scroll)
                    .heightIn(min = maxHeight),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center,
            ) {
        Text(
            text = stringResource(R.string.voice_title).uppercase(),
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.primary,
            fontWeight = FontWeight.Bold,
            letterSpacing = 1.6.sp,
        )
        Spacer(modifier = Modifier.height(4.dp))
        Text(
            text = "Speak naturally",
            style = MaterialTheme.typography.headlineMedium,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onBackground,
            textAlign = TextAlign.Center,
        )
        Text(
            text = stringResource(R.string.voice_hint_idle),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 4.dp),
        )
        Spacer(modifier = Modifier.height(18.dp))

        if (!hasMicPermission) {
            PermissionCard(
                onGrant = { permissionLauncher.launch(Manifest.permission.RECORD_AUDIO) },
                onOpenSettings = {
                    val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS).apply {
                        data = Uri.fromParts("package", context.packageName, null)
                    }
                    context.startActivity(intent)
                },
            )
        } else {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.fillMaxWidth(),
            ) {
                VoiceWaveform(
                    phase = state.phase,
                    reverse = false,
                    modifier = Modifier
                        .weight(1f)
                        .height(88.dp),
                )
                VoiceOrb(phase = state.phase)
                VoiceWaveform(
                    phase = state.phase,
                    reverse = true,
                    modifier = Modifier
                        .weight(1f)
                        .height(88.dp),
                )
            }

            Spacer(modifier = Modifier.height(18.dp))

            if (active) {
                NeonSecondaryButton(
                    onClick = onStop,
                    modifier = Modifier.fillMaxWidth(0.72f),
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(
                        horizontal = 20.dp,
                        vertical = 13.dp,
                    ),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.GraphicEq,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                    )
                    Spacer(modifier = Modifier.size(8.dp))
                    Text(
                        text = stringResource(R.string.voice_stop),
                        style = MaterialTheme.typography.titleMedium,
                    )
                }
            } else {
                NeonPrimaryButton(
                    onClick = {
                        if (hasMicPermission) onStartListening()
                        else permissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
                    },
                    modifier = Modifier.fillMaxWidth(0.72f),
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(
                        horizontal = 20.dp,
                        vertical = 13.dp,
                    ),
                ) {
                    Icon(
                        imageVector = Icons.Filled.Mic,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                    )
                    Spacer(modifier = Modifier.size(8.dp))
                    Text(
                        text = stringResource(R.string.voice_tap_to_speak),
                        style = MaterialTheme.typography.titleMedium,
                    )
                }
            }

            if (state.phase != VoicePhase.Idle) {
                Spacer(modifier = Modifier.height(10.dp))
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.Center,
                ) {
                    val statusColor = if (state.phase == VoicePhase.Error) {
                        MaterialTheme.colorScheme.error
                    } else {
                        MaterialTheme.colorScheme.primary
                    }
                    Box(
                        modifier = Modifier
                            .size(7.dp)
                            .background(statusColor, CircleShape),
                    )
                    Spacer(modifier = Modifier.width(7.dp))
                    Text(
                        text = phaseLabel(state.phase),
                        style = MaterialTheme.typography.titleMedium,
                        color = statusColor,
                    )
                }
            }

            state.errorResId?.let { resId ->
                Spacer(modifier = Modifier.height(12.dp))
                Text(
                    text = stringResource(resId),
                    color = MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodyMedium,
                    textAlign = TextAlign.Center,
                )
            }

            Spacer(modifier = Modifier.height(16.dp))
            TrySayingCard()

            if (state.transcript.isNotBlank()) {
                Spacer(modifier = Modifier.height(18.dp))
                InfoCard(
                    label = stringResource(R.string.voice_transcript_label),
                    body = state.transcript,
                    icon = Icons.Outlined.Mic,
                )
            }
            if (state.reply.isNotBlank()) {
                Spacer(modifier = Modifier.height(12.dp))
                InfoCard(
                    label = stringResource(R.string.voice_reply_label),
                    body = state.reply,
                    icon = Icons.Outlined.AutoAwesome,
                    accent = MaterialTheme.colorScheme.tertiary,
                )
            }
            if (state.recent.isNotEmpty()) {
                Spacer(modifier = Modifier.height(18.dp))
                GlassCard(
                    shape = RoundedCornerShape(22.dp),
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            imageVector = Icons.Outlined.GraphicEq,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(18.dp),
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(
                            text = stringResource(R.string.voice_recent),
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                    }
                    Spacer(modifier = Modifier.height(10.dp))
                    state.recent.take(10).forEachIndexed { index, item ->
                        if (index > 0) Spacer(modifier = Modifier.height(8.dp))
                        GlassPanel(
                            shape = RoundedCornerShape(14.dp),
                            contentPadding = androidx.compose.foundation.layout.PaddingValues(
                                horizontal = 12.dp,
                                vertical = 11.dp,
                            ),
                        ) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(
                                    imageVector = Icons.Outlined.Mic,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.primary,
                                    modifier = Modifier.size(16.dp),
                                )
                                Spacer(modifier = Modifier.width(10.dp))
                                Text(
                                    text = item,
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurface,
                                )
                            }
                        }
                    }
                }
            }
        }
            }
        }
        Spacer(modifier = Modifier.height(8.dp))
        VoiceQuickBar(
            onVoice = { quickPanel = VoiceQuickPanel.VOICE },
            onLanguage = { quickPanel = VoiceQuickPanel.LANGUAGE },
            onVolume = { quickPanel = VoiceQuickPanel.VOLUME },
            onMode = { quickPanel = VoiceQuickPanel.MODE },
        )
        Spacer(modifier = Modifier.height(10.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                modifier = Modifier
                    .size(22.dp)
                    .clip(CircleShape)
                    .background(MaterialTheme.colorScheme.tertiary.copy(alpha = 0.18f)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = Icons.Filled.Favorite,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.tertiary,
                    modifier = Modifier.size(12.dp),
                )
            }
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                text = stringResource(R.string.voice_footer),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
        }
        Spacer(modifier = Modifier.height(8.dp))
    }

    quickPanel?.let { panel ->
        VoiceQuickSheet(
            panel = panel,
            state = state,
            onDismiss = { quickPanel = null },
            onSttLanguageChange = {
                onSttLanguageChange(it)
                quickPanel = null
            },
            onTtsEngineChange = {
                onTtsEngineChange(it)
                quickPanel = null
            },
            onTtsVolumeChange = onTtsVolumeChange,
            onOperatingModeChange = {
                onOperatingModeChange(it)
                quickPanel = null
            },
        )
    }
}

private enum class VoiceQuickPanel { VOICE, LANGUAGE, VOLUME, MODE }

@Composable
private fun VoiceQuickBar(
    onVoice: () -> Unit,
    onLanguage: () -> Unit,
    onVolume: () -> Unit,
    onMode: () -> Unit,
) {
    GlassCard(
        shape = RoundedCornerShape(24.dp),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(
            horizontal = 8.dp,
            vertical = 12.dp,
        ),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            VoiceQuickItem(
                icon = Icons.Outlined.GraphicEq,
                label = stringResource(R.string.voice_quick_voice),
                onClick = onVoice,
                modifier = Modifier
                    .weight(1f)
                    .testTag("voice_quick_voice"),
            )
            VoiceQuickItem(
                icon = Icons.Outlined.Language,
                label = stringResource(R.string.voice_quick_language),
                onClick = onLanguage,
                modifier = Modifier
                    .weight(1f)
                    .testTag("voice_quick_language"),
            )
            VoiceQuickItem(
                icon = Icons.AutoMirrored.Outlined.VolumeUp,
                label = stringResource(R.string.voice_quick_volume),
                onClick = onVolume,
                modifier = Modifier
                    .weight(1f)
                    .testTag("voice_quick_volume"),
            )
            VoiceQuickItem(
                icon = Icons.Outlined.Tune,
                label = stringResource(R.string.voice_quick_mode),
                onClick = onMode,
                modifier = Modifier
                    .weight(1f)
                    .testTag("voice_quick_mode"),
            )
        }
    }
}

@Composable
private fun VoiceQuickItem(
    icon: ImageVector,
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(16.dp))
            .clickable(role = Role.Button, onClick = onClick)
            .padding(vertical = 2.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        NeonIconCircle(
            icon = icon,
            contentDescription = label,
            onClick = onClick,
            size = 50.dp,
        )
        Spacer(modifier = Modifier.height(6.dp))
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 1,
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun VoiceQuickSheet(
    panel: VoiceQuickPanel,
    state: VoiceUiState,
    onDismiss: () -> Unit,
    onSttLanguageChange: (String) -> Unit,
    onTtsEngineChange: (String) -> Unit,
    onTtsVolumeChange: (Float) -> Unit,
    onOperatingModeChange: (OperatingMode) -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val titleRes = when (panel) {
        VoiceQuickPanel.VOICE -> R.string.voice_quick_voice
        VoiceQuickPanel.LANGUAGE -> R.string.voice_quick_language
        VoiceQuickPanel.VOLUME -> R.string.voice_volume_title
        VoiceQuickPanel.MODE -> R.string.voice_quick_mode
    }
    val headerIcon = when (panel) {
        VoiceQuickPanel.VOICE -> Icons.Outlined.GraphicEq
        VoiceQuickPanel.LANGUAGE -> Icons.Outlined.Language
        VoiceQuickPanel.VOLUME -> Icons.AutoMirrored.Outlined.VolumeUp
        VoiceQuickPanel.MODE -> Icons.Outlined.Tune
    }
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        shape = RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp),
        containerColor = if (isNeonDark()) Color(0xFF0E2142) else MaterialTheme.colorScheme.surface,
        contentColor = MaterialTheme.colorScheme.onSurface,
        tonalElevation = 0.dp,
        dragHandle = {
            Box(
                modifier = Modifier
                    .padding(top = 10.dp, bottom = 4.dp)
                    .width(40.dp)
                    .height(4.dp)
                    .clip(CircleShape)
                    .background(MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.4f)),
            )
        },
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(start = 20.dp, end = 20.dp, bottom = 26.dp, top = 6.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(
                    modifier = Modifier
                        .size(38.dp)
                        .clip(CircleShape)
                        .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.16f)),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(
                        imageVector = headerIcon,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.size(20.dp),
                    )
                }
                Spacer(modifier = Modifier.width(10.dp))
                Text(
                    text = stringResource(titleRes),
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onSurface,
                )
            }
            Spacer(modifier = Modifier.height(14.dp))
            when (panel) {
                VoiceQuickPanel.VOICE -> {
                    val piperDesc = if (state.piperAvailable) {
                        stringResource(R.string.voice_engine_piper_desc)
                    } else {
                        stringResource(R.string.voice_engine_piper_missing)
                    }
                    VoiceSheetOption(
                        title = stringResource(R.string.voice_engine_system),
                        subtitle = stringResource(R.string.voice_engine_system_desc),
                        selected = state.ttsEngine != "piper",
                        onClick = { onTtsEngineChange("system") },
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                    VoiceSheetOption(
                        title = stringResource(R.string.voice_engine_piper),
                        subtitle = piperDesc,
                        selected = state.ttsEngine == "piper",
                        onClick = { onTtsEngineChange("piper") },
                    )
                }

                VoiceQuickPanel.LANGUAGE -> {
                    VoiceSheetOption(
                        title = stringResource(R.string.voice_language_auto),
                        subtitle = stringResource(R.string.voice_language_auto_desc),
                        selected = state.sttLanguage == "auto",
                        onClick = { onSttLanguageChange("auto") },
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                    VoiceSheetOption(
                        title = stringResource(R.string.voice_language_english),
                        subtitle = stringResource(R.string.voice_language_english_desc),
                        selected = state.sttLanguage == "en",
                        onClick = { onSttLanguageChange("en") },
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                    VoiceSheetOption(
                        title = stringResource(R.string.voice_language_tamil),
                        subtitle = stringResource(R.string.voice_language_tamil_desc),
                        selected = state.sttLanguage == "ta",
                        onClick = { onSttLanguageChange("ta") },
                    )
                }

                VoiceQuickPanel.VOLUME -> {
                    var volume by remember(state.ttsVolume) { mutableStateOf(state.ttsVolume) }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            text = stringResource(R.string.voice_volume_title),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.weight(1f),
                        )
                        Text(
                            text = stringResource(
                                R.string.voice_volume_value,
                                (volume * 100).roundToInt(),
                            ),
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.primary,
                        )
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.VolumeDown,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.size(20.dp),
                        )
                        Slider(
                            value = volume,
                            onValueChange = { volume = it },
                            onValueChangeFinished = { onTtsVolumeChange(volume) },
                            valueRange = 0f..1f,
                            modifier = Modifier
                                .weight(1f)
                                .padding(horizontal = 8.dp)
                                .testTag("voice_volume_slider"),
                        )
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.VolumeUp,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.size(20.dp),
                        )
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    NeonPrimaryButton(
                        onClick = {
                            if (volume != state.ttsVolume) onTtsVolumeChange(volume)
                            onDismiss()
                        },
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text(text = stringResource(R.string.voice_done))
                    }
                }

                VoiceQuickPanel.MODE -> {
                    OperatingMode.values().forEachIndexed { index, mode ->
                        if (index > 0) Spacer(modifier = Modifier.height(8.dp))
                        VoiceSheetOption(
                            title = mode.name,
                            subtitle = stringResource(
                                when (mode) {
                                    OperatingMode.AI -> R.string.voice_mode_ai_desc
                                    OperatingMode.REMOTE -> R.string.voice_mode_remote_desc
                                    OperatingMode.HYBRID -> R.string.voice_mode_hybrid_desc
                                },
                            ),
                            selected = state.operatingMode == mode,
                            onClick = { onOperatingModeChange(mode) },
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun VoiceSheetOption(
    title: String,
    subtitle: String,
    selected: Boolean,
    onClick: () -> Unit,
) {
    val dark = isNeonDark()
    val shape = RoundedCornerShape(16.dp)
    val fill = when {
        selected -> MaterialTheme.colorScheme.primary.copy(alpha = 0.16f)
        dark -> Color(0x9915305C)
        else -> MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.6f)
    }
    val borderColor = if (selected) {
        MaterialTheme.colorScheme.primary.copy(alpha = 0.85f)
    } else {
        MaterialTheme.colorScheme.primary.copy(alpha = if (dark) 0.22f else 0.16f)
    }
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(fill, shape)
            .border(1.dp, borderColor, shape)
            .clickable(role = Role.Button, onClick = onClick)
            .padding(horizontal = 14.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = subtitle,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        if (selected) {
            Spacer(modifier = Modifier.width(10.dp))
            Icon(
                imageVector = Icons.Filled.Check,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(20.dp),
            )
        }
    }
}

@Composable
private fun TrySayingCard() {
    GlassCard(
        shape = RoundedCornerShape(24.dp),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(14.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(
                imageVector = Icons.Outlined.Lightbulb,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(18.dp),
            )
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                text = stringResource(R.string.voice_try_saying),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurface,
            )
        }
        Spacer(modifier = Modifier.height(10.dp))
        val suggestions = listOf(
            R.string.voice_suggestion_alarm,
            R.string.voice_suggestion_translate,
            R.string.voice_suggestion_notes,
        )
        suggestions.forEachIndexed { index, resId ->
            if (index > 0) Spacer(modifier = Modifier.height(8.dp))
            GlassPanel(
                shape = RoundedCornerShape(16.dp),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(
                    horizontal = 12.dp,
                    vertical = 12.dp,
                ),
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(
                        imageVector = Icons.Outlined.Mic,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.size(16.dp),
                    )
                    Spacer(modifier = Modifier.width(10.dp))
                    Text(
                        text = stringResource(resId),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                }
            }
        }
    }
}

@Composable
private fun VoiceOrb(phase: VoicePhase) {
    val active = phase == VoicePhase.Listening ||
        phase == VoicePhase.Speaking ||
        phase == VoicePhase.Thinking
    val transition = rememberInfiniteTransition(label = "voice-orb")
    val pulse by transition.animateFloat(
        initialValue = 1f,
        targetValue = if (active) 1.05f else 1.015f,
        animationSpec = infiniteRepeatable(
            animation = tween(if (active) 700 else 1600, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse,
        ),
        label = "pulse",
    )
    val ring by transition.animateFloat(
        initialValue = 0.95f,
        targetValue = if (active) 1.07f else 1.02f,
        animationSpec = infiniteRepeatable(
            animation = tween(if (active) 1100 else 2400, easing = LinearEasing),
            repeatMode = RepeatMode.Reverse,
        ),
        label = "ring",
    )
    val glow by transition.animateFloat(
        initialValue = if (active) 0.45f else 0.28f,
        targetValue = if (active) 0.8f else 0.42f,
        animationSpec = infiniteRepeatable(
            animation = tween(if (active) 900 else 1800, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse,
        ),
        label = "glow",
    )
    val glowColor = when (phase) {
        VoicePhase.Error -> MaterialTheme.colorScheme.error
        VoicePhase.Speaking -> MaterialTheme.colorScheme.tertiary
        VoicePhase.Thinking -> MaterialTheme.colorScheme.secondary
        else -> MaterialTheme.colorScheme.primary
    }
    val orbBrush = when (phase) {
        VoicePhase.Error -> Brush.linearGradient(listOf(Color(0xFFF87171), Color(0xFFB91C1C)))
        VoicePhase.Speaking -> Brush.linearGradient(listOf(Color(0xFF67E8F9), Color(0xFF2563EB)))
        VoicePhase.Thinking -> Brush.linearGradient(listOf(Color(0xFF818CF8), Color(0xFF1D4ED8)))
        VoicePhase.Listening -> Brush.linearGradient(
            listOf(Color(0xFF60A5FA), Color(0xFF3B82F6), Color(0xFF2563EB)),
        )
        else -> Brush.linearGradient(listOf(Color(0xFF60A5FA), Color(0xFF2563EB)))
    }

    Box(
        contentAlignment = Alignment.Center,
        modifier = Modifier
            .size(156.dp)
            .drawBehind {
                drawCircle(
                    brush = Brush.radialGradient(
                        colors = listOf(
                            glowColor.copy(alpha = glow),
                            glowColor.copy(alpha = glow * 0.35f),
                            Color.Transparent,
                        ),
                    ),
                    radius = size.minDimension / 2f,
                )
            },
    ) {
        Box(
            modifier = Modifier
                .size(144.dp)
                .scale(ring)
                .border(1.dp, glowColor.copy(alpha = 0.55f), CircleShape),
        )
        Box(
            modifier = Modifier
                .size(126.dp)
                .scale(pulse)
                .border(1.dp, Color.White.copy(alpha = 0.18f), CircleShape),
        )
        Box(
            modifier = Modifier
                .size(108.dp)
                .scale(pulse)
                .shadow(
                    elevation = 18.dp,
                    shape = CircleShape,
                    ambientColor = glowColor,
                    spotColor = glowColor,
                )
                .clip(CircleShape)
                .background(orbBrush, CircleShape)
                .border(1.dp, Color.White.copy(alpha = 0.25f), CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                imageVector = Icons.Filled.Mic,
                contentDescription = null,
                tint = Color.White,
                modifier = Modifier.size(42.dp),
            )
        }
    }
}

@Composable
private fun VoiceWaveform(
    phase: VoicePhase,
    reverse: Boolean,
    modifier: Modifier = Modifier,
) {
    val active = phase == VoicePhase.Listening ||
        phase == VoicePhase.Speaking ||
        phase == VoicePhase.Thinking
    val transition = rememberInfiniteTransition(label = "voice-wave")
    val wave by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 1300, easing = LinearEasing),
            repeatMode = RepeatMode.Restart,
        ),
        label = "wave",
    )
    val dark = isNeonDark()
    val topColor = if (dark) Color(0xFF67E8F9) else MaterialTheme.colorScheme.primary
    val bottomColor = if (dark) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.secondary
    val baseFractions = if (reverse) {
        listOf(0.60f, 0.85f, 0.70f, 0.95f, 0.75f, 0.55f, 0.40f, 0.26f)
    } else {
        listOf(0.26f, 0.40f, 0.55f, 0.75f, 0.95f, 0.70f, 0.85f, 0.60f)
    }

    Canvas(modifier = modifier) {
        val barCount = baseFractions.size
        val gap = size.width * 0.075f / (barCount - 1)
        val barWidth = (size.width - gap * (barCount - 1)) / barCount
        for (i in 0 until barCount) {
            val phaseOffset = i / barCount.toFloat()
            val pulse = if (active) {
                val s = (sin((wave + phaseOffset) * 2f * PI.toFloat()) + 1f) / 2f
                0.38f + 0.62f * s
            } else {
                0.32f
            }
            val fraction = (baseFractions[i] * pulse).coerceIn(0.08f, 1f)
            val barHeight = size.height * fraction
            val x = i * (barWidth + gap)
            val top = (size.height - barHeight) / 2f
            drawRoundRect(
                brush = Brush.verticalGradient(
                    colors = listOf(topColor, bottomColor),
                    startY = top,
                    endY = top + barHeight,
                ),
                topLeft = Offset(x, top),
                size = Size(barWidth, barHeight),
                cornerRadius = CornerRadius(barWidth / 2f, barWidth / 2f),
            )
        }
    }
}

@Composable
private fun PermissionCard(onGrant: () -> Unit, onOpenSettings: () -> Unit) {
    GlassCard(
        shape = RoundedCornerShape(24.dp),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(18.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                modifier = Modifier
                    .size(46.dp)
                    .clip(RoundedCornerShape(14.dp))
                    .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.16f)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = Icons.Outlined.Mic,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(24.dp),
                )
            }
            Spacer(modifier = Modifier.width(12.dp))
            Text(
                text = stringResource(R.string.voice_mic_permission_title),
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.onSurface,
            )
        }
        Spacer(modifier = Modifier.height(10.dp))
        Text(
            text = stringResource(R.string.voice_mic_permission_body),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(modifier = Modifier.height(16.dp))
        NeonPrimaryButton(
            onClick = onGrant,
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text(text = stringResource(R.string.voice_mic_permission_grant))
        }
        Spacer(modifier = Modifier.height(8.dp))
        NeonSecondaryButton(
            onClick = onOpenSettings,
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text(text = stringResource(R.string.voice_mic_permission_settings))
        }
    }
}

@Composable
private fun InfoCard(
    label: String,
    body: String,
    icon: ImageVector,
    accent: Color = MaterialTheme.colorScheme.primary,
) {
    GlassCard(
        shape = RoundedCornerShape(22.dp),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                modifier = Modifier
                    .size(26.dp)
                    .clip(CircleShape)
                    .background(accent.copy(alpha = 0.16f)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = accent,
                    modifier = Modifier.size(15.dp),
                )
            }
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                text = label,
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.SemiBold,
                color = accent,
            )
        }
        Spacer(modifier = Modifier.height(8.dp))
        Text(
            text = body,
            style = MaterialTheme.typography.bodyLarge,
            color = MaterialTheme.colorScheme.onSurface,
        )
    }
}

@Composable
private fun phaseLabel(phase: VoicePhase): String = when (phase) {
    VoicePhase.Idle -> stringResource(R.string.voice_tap_to_speak)
    VoicePhase.Listening -> stringResource(R.string.voice_listening)
    VoicePhase.Transcribing -> stringResource(R.string.voice_transcribing)
    VoicePhase.Thinking -> stringResource(R.string.voice_thinking)
    VoicePhase.Speaking -> stringResource(R.string.voice_speaking)
    VoicePhase.Error -> stringResource(R.string.voice_error_generic)
}
