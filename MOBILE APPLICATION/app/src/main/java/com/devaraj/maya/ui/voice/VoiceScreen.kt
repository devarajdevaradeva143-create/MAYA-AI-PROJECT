package com.devaraj.maya.ui.voice

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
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
import androidx.compose.foundation.layout.PaddingValues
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
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.VolumeDown
import androidx.compose.material.icons.automirrored.outlined.VolumeOff
import androidx.compose.material.icons.automirrored.outlined.VolumeUp
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Computer
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.GraphicEq
import androidx.compose.material.icons.outlined.Handshake
import androidx.compose.material.icons.outlined.Language
import androidx.compose.material.icons.outlined.Lightbulb
import androidx.compose.material.icons.outlined.Mic
import androidx.compose.material.icons.outlined.OfflineBolt
import androidx.compose.material.icons.outlined.RecordVoiceOver
import androidx.compose.material.icons.outlined.Translate
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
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
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.devaraj.maya.R
import com.devaraj.maya.domain.model.OperatingMode
import com.devaraj.maya.ui.theme.GlassCard
import com.devaraj.maya.ui.theme.GlassPanel
import com.devaraj.maya.ui.theme.MayaGlassDark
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

    // Hands-free conversations must never keep the mic open when the user
    // leaves the Voice page or sends the app to the background.
    val lifecycleOwner = LocalLifecycleOwner.current
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_STOP) onStop()
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose {
            lifecycleOwner.lifecycle.removeObserver(observer)
            onStop()
        }
    }

    val scroll = rememberScrollState()
    val active = state.phase == VoicePhase.Listening ||
        state.phase == VoicePhase.Transcribing ||
        state.phase == VoicePhase.Thinking ||
        state.phase == VoicePhase.Speaking
    val quickEngineValue = stringResource(
        if (state.ttsEngine == "piper") R.string.voice_engine_short_piper else R.string.voice_engine_short_system,
    )
    val quickLanguageValue = stringResource(
        when (state.sttLanguage) {
            "en" -> R.string.voice_language_english
            "ta" -> R.string.voice_language_tamil
            else -> R.string.voice_language_auto
        },
    )
    val quickVolumeValue = stringResource(
        R.string.voice_volume_value,
        (state.ttsVolume * 100f).roundToInt(),
    )
    val quickModeValue = stringResource(
        when (state.operatingMode) {
            OperatingMode.AI -> R.string.voice_mode_short_ai
            OperatingMode.REMOTE -> R.string.voice_mode_short_remote
            OperatingMode.HYBRID -> R.string.voice_mode_short_hybrid
        },
    )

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
            text = stringResource(R.string.voice_headline),
            style = MaterialTheme.typography.headlineMedium,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onBackground,
            textAlign = TextAlign.Center,
        )
        Text(
            text = stringResource(
                if (state.handsFree) R.string.voice_hint_continuous else R.string.voice_hint_idle,
            ),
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
                        .height(96.dp),
                )
                VoiceOrb(
                    phase = state.phase,
                    contentDescription = stringResource(
                        if (active) R.string.voice_stop else R.string.voice_tap_to_speak,
                    ),
                    onClick = {
                        when {
                            active -> onStop()
                            hasMicPermission -> onStartListening()
                            else -> permissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
                        }
                    },
                )
                VoiceWaveform(
                    phase = state.phase,
                    reverse = true,
                    modifier = Modifier
                        .weight(1f)
                        .height(96.dp),
                )
            }

            Spacer(modifier = Modifier.height(18.dp))

            if (active) {
                NeonSecondaryButton(
                    onClick = onStop,
                    modifier = Modifier.fillMaxWidth(0.72f),
                    contentPadding = PaddingValues(
                        horizontal = 20.dp,
                        vertical = 13.dp,
                    ),
                ) {
                    Icon(
                        imageVector = Icons.Filled.Stop,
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
                    contentPadding = PaddingValues(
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

            if (state.phase != VoicePhase.Idle && state.phase != VoicePhase.Error) {
                Spacer(modifier = Modifier.height(12.dp))
                VoicePhasePill(state.phase)
            }

            state.errorResId?.let { resId ->
                Spacer(modifier = Modifier.height(12.dp))
                VoiceErrorBanner(message = stringResource(resId))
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
                    contentPadding = PaddingValues(16.dp),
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
                            contentPadding = PaddingValues(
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
            engineValue = quickEngineValue,
            languageValue = quickLanguageValue,
            volumeValue = quickVolumeValue,
            modeValue = quickModeValue,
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
    engineValue: String,
    languageValue: String,
    volumeValue: String,
    modeValue: String,
    onVoice: () -> Unit,
    onLanguage: () -> Unit,
    onVolume: () -> Unit,
    onMode: () -> Unit,
) {
    GlassCard(
        shape = RoundedCornerShape(24.dp),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(
            horizontal = 8.dp,
            vertical = 10.dp,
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
                value = engineValue,
                onClick = onVoice,
                modifier = Modifier
                    .weight(1f)
                    .testTag("voice_quick_voice"),
            )
            VoiceQuickItem(
                icon = Icons.Outlined.Language,
                label = stringResource(R.string.voice_quick_language),
                value = languageValue,
                onClick = onLanguage,
                modifier = Modifier
                    .weight(1f)
                    .testTag("voice_quick_language"),
            )
            VoiceQuickItem(
                icon = Icons.AutoMirrored.Outlined.VolumeUp,
                label = stringResource(R.string.voice_quick_volume),
                value = volumeValue,
                onClick = onVolume,
                modifier = Modifier
                    .weight(1f)
                    .testTag("voice_quick_volume"),
            )
            VoiceQuickItem(
                icon = Icons.Outlined.Tune,
                label = stringResource(R.string.voice_quick_mode),
                value = modeValue,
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
    value: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val dark = isNeonDark()
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(18.dp))
            .clickable(role = Role.Button, onClick = onClick)
            .padding(vertical = 4.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Box(
            modifier = Modifier
                .size(48.dp)
                .clip(CircleShape)
                .background(
                    if (dark) MayaGlassDark else MaterialTheme.colorScheme.surface,
                    CircleShape,
                )
                .border(
                    width = 1.dp,
                    color = MaterialTheme.colorScheme.primary.copy(
                        alpha = if (dark) 0.34f else 0.22f,
                    ),
                    shape = CircleShape,
                ),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onSurface,
                modifier = Modifier.size(21.dp),
            )
        }
        Spacer(modifier = Modifier.height(6.dp))
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurface,
            maxLines = 1,
        )
        Text(
            text = value,
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.SemiBold,
            color = MaterialTheme.colorScheme.primary,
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
    val subtitleRes = when (panel) {
        VoiceQuickPanel.VOICE -> R.string.voice_sheet_voice_desc
        VoiceQuickPanel.LANGUAGE -> R.string.voice_sheet_language_desc
        VoiceQuickPanel.VOLUME -> R.string.voice_sheet_volume_desc
        VoiceQuickPanel.MODE -> R.string.voice_sheet_mode_desc
    }
    val headerIcon = when (panel) {
        VoiceQuickPanel.VOICE -> Icons.Outlined.RecordVoiceOver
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
                        .size(42.dp)
                        .clip(RoundedCornerShape(14.dp))
                        .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.16f)),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(
                        imageVector = headerIcon,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.size(22.dp),
                    )
                }
                Spacer(modifier = Modifier.width(12.dp))
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = stringResource(titleRes),
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    Text(
                        text = stringResource(subtitleRes),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            Spacer(modifier = Modifier.height(16.dp))
            when (panel) {
                VoiceQuickPanel.VOICE -> {
                    val piperDesc = if (state.piperAvailable) {
                        stringResource(R.string.voice_engine_piper_desc)
                    } else {
                        stringResource(R.string.voice_engine_piper_missing)
                    }
                    Column(
                        modifier = Modifier.selectableGroup(),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        VoiceSheetOption(
                            icon = Icons.Outlined.RecordVoiceOver,
                            title = stringResource(R.string.voice_engine_system),
                            subtitle = stringResource(R.string.voice_engine_system_desc),
                            selected = state.ttsEngine != "piper",
                            onClick = { onTtsEngineChange("system") },
                        )
                        VoiceSheetOption(
                            icon = Icons.Outlined.OfflineBolt,
                            title = stringResource(R.string.voice_engine_piper),
                            subtitle = piperDesc,
                            selected = state.ttsEngine == "piper",
                            onClick = { onTtsEngineChange("piper") },
                        )
                    }
                }

                VoiceQuickPanel.LANGUAGE -> {
                    Column(
                        modifier = Modifier.selectableGroup(),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        VoiceSheetOption(
                            icon = Icons.Outlined.AutoAwesome,
                            title = stringResource(R.string.voice_language_auto),
                            subtitle = stringResource(R.string.voice_language_auto_desc),
                            selected = state.sttLanguage == "auto",
                            onClick = { onSttLanguageChange("auto") },
                        )
                        VoiceSheetOption(
                            icon = Icons.Outlined.Translate,
                            title = stringResource(R.string.voice_language_english),
                            subtitle = stringResource(R.string.voice_language_english_desc),
                            selected = state.sttLanguage == "en",
                            onClick = { onSttLanguageChange("en") },
                        )
                        VoiceSheetOption(
                            icon = Icons.Outlined.Language,
                            title = stringResource(R.string.voice_language_tamil),
                            subtitle = stringResource(R.string.voice_language_tamil_desc),
                            selected = state.sttLanguage == "ta",
                            onClick = { onSttLanguageChange("ta") },
                        )
                    }
                }

                VoiceQuickPanel.VOLUME -> {
                    var volume by remember(state.ttsVolume) { mutableStateOf(state.ttsVolume) }
                    val percent = (volume * 100f).roundToInt()
                    val primary = MaterialTheme.colorScheme.primary
                    GlassPanel(
                        shape = RoundedCornerShape(20.dp),
                        contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Box(
                                modifier = Modifier
                                    .size(46.dp)
                                    .clip(CircleShape)
                                    .background(primary.copy(alpha = 0.16f)),
                                contentAlignment = Alignment.Center,
                            ) {
                                Icon(
                                    imageVector = when {
                                        volume <= 0.01f -> Icons.AutoMirrored.Outlined.VolumeOff
                                        volume < 0.5f -> Icons.AutoMirrored.Outlined.VolumeDown
                                        else -> Icons.AutoMirrored.Outlined.VolumeUp
                                    },
                                    contentDescription = null,
                                    tint = primary,
                                    modifier = Modifier.size(22.dp),
                                )
                            }
                            Spacer(modifier = Modifier.width(12.dp))
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = stringResource(R.string.voice_volume_readout),
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                Text(
                                    text = stringResource(R.string.voice_volume_value, percent),
                                    style = MaterialTheme.typography.headlineMedium,
                                    fontWeight = FontWeight.Bold,
                                    color = primary,
                                )
                            }
                        }
                        Spacer(modifier = Modifier.height(6.dp))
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
                                colors = SliderDefaults.colors(
                                    thumbColor = primary,
                                    activeTrackColor = primary,
                                    inactiveTrackColor = primary.copy(alpha = 0.2f),
                                    activeTickColor = Color.Transparent,
                                    inactiveTickColor = Color.Transparent,
                                ),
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
                    }
                    Spacer(modifier = Modifier.height(14.dp))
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
                    val modeIcons = mapOf(
                        OperatingMode.AI to Icons.Outlined.AutoAwesome,
                        OperatingMode.REMOTE to Icons.Outlined.Computer,
                        OperatingMode.HYBRID to Icons.Outlined.Handshake,
                    )
                    Column(
                        modifier = Modifier.selectableGroup(),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        OperatingMode.values().forEach { mode ->
                            VoiceSheetOption(
                                icon = modeIcons.getValue(mode),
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
}

/**
 * Polished single-choice row used inside the voice sheets — matches the
 * Settings option cards (icon tile, tinted glass fill, animated radio dot).
 */
@Composable
private fun VoiceSheetOption(
    icon: ImageVector,
    title: String,
    subtitle: String,
    selected: Boolean,
    onClick: () -> Unit,
) {
    val accent = MaterialTheme.colorScheme.primary
    val shape = RoundedCornerShape(18.dp)
    val neutralFill = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.45f)
    val startColor by animateColorAsState(
        targetValue = if (selected) accent.copy(alpha = 0.22f) else neutralFill,
        animationSpec = tween(180),
        label = "voiceOptStart",
    )
    val endColor by animateColorAsState(
        targetValue = if (selected) accent.copy(alpha = 0.06f) else neutralFill,
        animationSpec = tween(180),
        label = "voiceOptEnd",
    )
    val borderColor by animateColorAsState(
        targetValue = if (selected) {
            accent.copy(alpha = 0.85f)
        } else {
            MaterialTheme.colorScheme.outline.copy(alpha = 0.28f)
        },
        animationSpec = tween(180),
        label = "voiceOptBorder",
    )
    val tileColor by animateColorAsState(
        targetValue = if (selected) accent else accent.copy(alpha = 0.13f),
        animationSpec = tween(180),
        label = "voiceOptTile",
    )
    val iconTint by animateColorAsState(
        targetValue = if (selected) MaterialTheme.colorScheme.surface else accent,
        animationSpec = tween(180),
        label = "voiceOptIcon",
    )
    val radioRing by animateColorAsState(
        targetValue = if (selected) {
            accent
        } else {
            MaterialTheme.colorScheme.outline.copy(alpha = 0.55f)
        },
        animationSpec = tween(180),
        label = "voiceOptRing",
    )
    val radioWidth by animateDpAsState(
        targetValue = if (selected) 2.dp else 1.dp,
        animationSpec = tween(180),
        label = "voiceOptRingWidth",
    )
    val dotScale by animateFloatAsState(
        targetValue = if (selected) 1f else 0f,
        animationSpec = tween(180),
        label = "voiceOptDot",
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
                imageVector = icon,
                contentDescription = null,
                tint = iconTint,
                modifier = Modifier.size(21.dp),
            )
        }
        Spacer(modifier = Modifier.width(12.dp))
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = subtitle,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Spacer(modifier = Modifier.width(10.dp))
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
private fun TrySayingCard() {
    val dark = isNeonDark()
    GlassCard(
        shape = RoundedCornerShape(24.dp),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(14.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                modifier = Modifier
                    .size(28.dp)
                    .clip(RoundedCornerShape(9.dp))
                    .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.14f)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = Icons.Outlined.Lightbulb,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(16.dp),
                )
            }
            Spacer(modifier = Modifier.width(10.dp))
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
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(14.dp))
                    .background(
                        MaterialTheme.colorScheme.primary.copy(alpha = if (dark) 0.09f else 0.06f),
                    )
                    .padding(horizontal = 12.dp, vertical = 10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(
                    modifier = Modifier
                        .size(26.dp)
                        .clip(CircleShape)
                        .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.14f)),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Mic,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.size(14.dp),
                    )
                }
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

@Composable
private fun VoiceOrb(
    phase: VoicePhase,
    contentDescription: String,
    onClick: () -> Unit,
) {
    val active = phase == VoicePhase.Listening ||
        phase == VoicePhase.Transcribing ||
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
            }
            .clip(CircleShape)
            .clickable(role = Role.Button, onClick = onClick),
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
                .drawBehind {
                    drawCircle(
                        brush = Brush.radialGradient(
                            colors = listOf(Color.White.copy(alpha = 0.30f), Color.Transparent),
                            center = Offset(size.width * 0.32f, size.height * 0.26f),
                            radius = size.minDimension * 0.72f,
                        ),
                    )
                }
                .border(1.dp, Color.White.copy(alpha = 0.25f), CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                imageVector = Icons.Filled.Mic,
                contentDescription = contentDescription,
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
        phase == VoicePhase.Transcribing ||
        phase == VoicePhase.Speaking ||
        phase == VoicePhase.Thinking
    val transition = rememberInfiniteTransition(label = "voice-wave")
    val wave by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 1500, easing = LinearEasing),
            repeatMode = RepeatMode.Restart,
        ),
        label = "wave",
    )
    val dark = isNeonDark()
    val topColor = if (dark) Color(0xFF67E8F9) else MaterialTheme.colorScheme.primary
    val bottomColor = if (dark) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.secondary
    // Outer edge (away from the orb) is short; height rises toward the orb.
    val profile = if (reverse) {
        listOf(0.28f, 0.42f, 0.58f, 0.74f, 0.90f, 0.72f, 0.56f, 0.42f, 0.30f, 0.18f)
    } else {
        listOf(0.18f, 0.30f, 0.42f, 0.56f, 0.72f, 0.90f, 0.74f, 0.58f, 0.42f, 0.28f)
    }

    Canvas(modifier = modifier) {
        val barCount = profile.size
        val stroke = (size.width / (barCount * 2.6f)).coerceIn(2.5.dp.toPx(), 4.5.dp.toPx())
        val gap = (size.width - stroke) / (barCount - 1)
        val maxHalf = (size.height - stroke) / 2f
        val centerY = size.height / 2f
        for (i in 0 until barCount) {
            val phaseOffset = i / barCount.toFloat()
            val pulse = if (active) {
                val s = (sin((wave + phaseOffset) * 2f * PI.toFloat()) + 1f) / 2f
                0.42f + 0.58f * s
            } else {
                0.58f + 0.06f * sin((wave + phaseOffset) * 2f * PI.toFloat())
            }
            val half = maxHalf * (profile[i] * pulse).coerceIn(0.06f, 1f)
            val x = stroke / 2f + i * gap
            // Soft neon halo behind each bar.
            drawLine(
                color = topColor.copy(alpha = 0.20f),
                start = Offset(x, centerY - half),
                end = Offset(x, centerY + half),
                strokeWidth = stroke * 2.4f,
                cap = StrokeCap.Round,
            )
            drawLine(
                brush = Brush.verticalGradient(
                    colors = listOf(topColor, bottomColor),
                    startY = centerY - half,
                    endY = centerY + half,
                ),
                start = Offset(x, centerY - half),
                end = Offset(x, centerY + half),
                strokeWidth = stroke,
                cap = StrokeCap.Round,
            )
        }
    }
}

@Composable
private fun PermissionCard(onGrant: () -> Unit, onOpenSettings: () -> Unit) {
    GlassCard(
        shape = RoundedCornerShape(24.dp),
        contentPadding = PaddingValues(18.dp),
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
        contentPadding = PaddingValues(16.dp),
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

@Composable
private fun phaseAccent(phase: VoicePhase): Color = when (phase) {
    VoicePhase.Speaking -> MaterialTheme.colorScheme.tertiary
    VoicePhase.Thinking -> MaterialTheme.colorScheme.secondary
    VoicePhase.Error -> MaterialTheme.colorScheme.error
    else -> MaterialTheme.colorScheme.primary
}

/** Glass pill with a softly pulsing dot that shows the active voice phase. */
@Composable
private fun VoicePhasePill(phase: VoicePhase) {
    val accent = phaseAccent(phase)
    val dotAlpha by rememberInfiniteTransition(label = "phase-dot").animateFloat(
        initialValue = 0.35f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(650, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse,
        ),
        label = "dot",
    )
    val shape = RoundedCornerShape(50)
    Row(
        modifier = Modifier
            .clip(shape)
            .background(accent.copy(alpha = 0.12f), shape)
            .border(1.dp, accent.copy(alpha = 0.34f), shape)
            .padding(horizontal = 14.dp, vertical = 7.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            modifier = Modifier
                .size(8.dp)
                .alpha(dotAlpha)
                .background(accent, CircleShape),
        )
        Spacer(modifier = Modifier.width(8.dp))
        Text(
            text = phaseLabel(phase),
            style = MaterialTheme.typography.labelLarge,
            fontWeight = FontWeight.SemiBold,
            color = accent,
        )
    }
}

@Composable
private fun VoiceErrorBanner(message: String) {
    val error = MaterialTheme.colorScheme.error
    val shape = RoundedCornerShape(16.dp)
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(error.copy(alpha = 0.10f), shape)
            .border(1.dp, error.copy(alpha = 0.35f), shape)
            .padding(horizontal = 14.dp, vertical = 12.dp),
        verticalAlignment = Alignment.Top,
    ) {
        Icon(
            imageVector = Icons.Outlined.ErrorOutline,
            contentDescription = null,
            tint = error,
            modifier = Modifier
                .padding(top = 1.dp)
                .size(18.dp),
        )
        Spacer(modifier = Modifier.width(10.dp))
        Text(
            text = message,
            style = MaterialTheme.typography.bodyMedium,
            color = error,
            modifier = Modifier.weight(1f),
        )
    }
}
