package com.devaraj.maya.ui.navigation

import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.PagerState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material.icons.outlined.Mic
import androidx.compose.material.icons.outlined.Monitor
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.devaraj.maya.MayaApp
import com.devaraj.maya.R
import com.devaraj.maya.data.prefs.MayaSettings
import com.devaraj.maya.data.prefs.ThemeMode
import com.devaraj.maya.ui.chat.ChatScreen
import com.devaraj.maya.ui.chat.ChatViewModel
import com.devaraj.maya.ui.monitor.MonitorScreen
import com.devaraj.maya.ui.monitor.MonitorViewModel
import com.devaraj.maya.ui.settings.SettingsScreen
import com.devaraj.maya.ui.settings.SettingsViewModel
import com.devaraj.maya.ui.voice.VoiceScreen
import com.devaraj.maya.ui.voice.VoiceViewModel
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

data class BottomItem(
    val route: String,
    val label: Int,
    val icon: ImageVector,
)

val bottomItems = listOf(
    BottomItem(Routes.CHAT, R.string.nav_chat, Icons.Outlined.ChatBubbleOutline),
    BottomItem(Routes.VOICE, R.string.nav_voice, Icons.Outlined.Mic),
    BottomItem(Routes.MONITOR, R.string.nav_monitor, Icons.Outlined.Monitor),
    BottomItem(Routes.SETTINGS, R.string.nav_settings, Icons.Outlined.Settings),
)

@Composable
fun MayaNavHost(
    pagerState: PagerState,
    themeMode: ThemeMode,
    onThemeChange: (ThemeMode) -> Unit,
    onPair: () -> Unit,
    wakeRequest: Int = 0,
    onWakeConsumed: () -> Unit = {},
    chatMenuRequest: Int = 0,
    onChatMenuConsumed: () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    val app = context.applicationContext as MayaApp

    HorizontalPager(
        state = pagerState,
        modifier = modifier,
    ) { page ->
        when (bottomItems.getOrNull(page)?.route) {
            Routes.CHAT -> ChatPage(
                app = app,
                chatMenuRequest = chatMenuRequest,
                onChatMenuConsumed = onChatMenuConsumed,
            )

            Routes.VOICE -> VoicePage(
                app = app,
                wakeRequest = wakeRequest,
                onWakeConsumed = onWakeConsumed,
            )

            Routes.MONITOR -> MonitorPage(app = app)

            Routes.SETTINGS -> SettingsPage(
                app = app,
                themeMode = themeMode,
                onThemeChange = onThemeChange,
                onPair = onPair,
            )
        }
    }
}

@Composable
private fun ChatPage(
    app: MayaApp,
    chatMenuRequest: Int,
    onChatMenuConsumed: () -> Unit,
) {
    val factory = remember(app) {
        ChatViewModel.Factory(
            chatRepository = app.container.chatRepository,
            connectionRepository = app.container.connectionRepository,
            apiClient = app.container.apiClient,
            modelManager = app.container.onDeviceModel,
            geminiRepository = app.container.geminiRepository,
            geminiApiKeyFlow = app.container.settingsStore.settings
                .map { it.geminiApiKey },
        )
    }
    val chatViewModel: ChatViewModel = viewModel(factory = factory)
    val chatState by chatViewModel.state.collectAsStateWithLifecycle()

    ChatScreen(
        state = chatState,
        onSend = chatViewModel::send,
        onEditMessage = chatViewModel::editUserMessage,
        onStop = chatViewModel::stopStreaming,
        onRetry = chatViewModel::retry,
        onNewChat = chatViewModel::newChat,
        onPersonaChange = chatViewModel::setPersona,
        onDismissError = chatViewModel::clearError,
        onSendToWhatsApp = chatViewModel::sendToWhatsApp,
        onOpenChat = chatViewModel::openChat,
        onDeleteChatById = chatViewModel::deleteChatById,
        menuRequest = chatMenuRequest,
        onMenuConsumed = onChatMenuConsumed,
    )
}

@Composable
private fun VoicePage(
    app: MayaApp,
    wakeRequest: Int,
    onWakeConsumed: () -> Unit,
) {
    val voiceFactory = remember(app) {
        VoiceViewModel.Factory(
            app = app,
            chatRepository = app.container.chatRepository,
            connectionRepository = app.container.connectionRepository,
            apiClient = app.container.apiClient,
            settingsStore = app.container.settingsStore,
            piperTts = app.container.piperTts,
            geminiRepository = app.container.geminiRepository,
            onDeviceModel = app.container.onDeviceModel,
            geminiTts = app.container.geminiTts,
            geminiVoicePlayer = app.container.geminiVoicePlayer,
        )
    }
    val voiceViewModel: VoiceViewModel = viewModel(factory = voiceFactory)
    val voiceState by voiceViewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(wakeRequest) {
        if (wakeRequest > 0) {
            voiceViewModel.startListening()
            onWakeConsumed()
        }
    }

    VoiceScreen(
        state = voiceState,
        onStartListening = voiceViewModel::startListening,
        onStop = voiceViewModel::stop,
        onSttLanguageChange = voiceViewModel::setSttLanguage,
        onTtsEngineChange = voiceViewModel::setTtsEngine,
        onTtsVolumeChange = voiceViewModel::setTtsVolume,
        onOperatingModeChange = voiceViewModel::setOperatingMode,
    )
}

@Composable
private fun MonitorPage(app: MayaApp) {
    val monitorFactory = remember(app) {
        MonitorViewModel.Factory(
            appContext = app.applicationContext,
            connectionRepository = app.container.connectionRepository,
            apiClient = app.container.apiClient,
        )
    }
    val monitorVm: MonitorViewModel = viewModel(factory = monitorFactory)
    val monitorState by monitorVm.state.collectAsStateWithLifecycle()
    MonitorScreen(
        state = monitorState,
        onStart = monitorVm::start,
        onStop = monitorVm::stop,
    )
}

@Composable
private fun SettingsPage(
    app: MayaApp,
    themeMode: ThemeMode,
    onThemeChange: (ThemeMode) -> Unit,
    onPair: () -> Unit,
) {
    val settingsFactory = remember(app) {
        SettingsViewModel.Factory(
            app = app,
            settingsStore = app.container.settingsStore,
            db = app.container.database,
            tokenVault = app.container.tokenVault,
            modelManager = app.container.onDeviceModel,
            voskModelStore = app.container.voskModel,
        )
    }
    val settingsVm: SettingsViewModel = viewModel(factory = settingsFactory)
    val settingsState by settingsVm.state.collectAsStateWithLifecycle()
    val appSettings by app.container.settingsStore.settings.collectAsStateWithLifecycle(initialValue = MayaSettings())
    val wakeRunning by com.devaraj.maya.service.WakeForegroundService.running.collectAsState()

    SettingsScreen(
        state = settingsState,
        themeMode = themeMode,
        onThemeChange = onThemeChange,
        connectionMode = appSettings.connectionMode,
        onConnectionModeChange = settingsVm::setConnectionMode,
        operatingMode = appSettings.operatingMode,
        onOperatingModeChange = settingsVm::setOperatingMode,
        controlEnabled = appSettings.controlEnabled,
        onControlEnabledChange = settingsVm::setControlEnabled,
        requireUnlock = appSettings.controlRequireUnlock,
        onRequireUnlockChange = settingsVm::setRequireUnlock,
        phoneRemoteEnabled = appSettings.phoneRemoteEnabled,
        onPhoneRemoteChange = settingsVm::setPhoneRemoteEnabled,
        screenSharing = settingsState.screenSharing,
        onStartScreenShare = settingsVm::startScreenShare,
        onStopScreenShare = settingsVm::stopScreenShare,
        onExport = settingsVm::exportData,
        onDeleteAll = settingsVm::deleteAllData,
        onConsumeExportStatus = settingsVm::consumeExportStatus,
        onConsumeDeleteStatus = settingsVm::consumeDeleteStatus,
        onImportModel = settingsVm::importModel,
        onDeleteModel = settingsVm::deleteModel,
        onUnloadModel = settingsVm::unloadModel,
        wakeRunning = wakeRunning,
        onWakeToggle = { enabled ->
            if (enabled) com.devaraj.maya.service.WakeForegroundService.start(app)
            else com.devaraj.maya.service.WakeForegroundService.stop(app)
        },
        wakeNameEnabled = appSettings.wakeNameEnabled,
        onWakeNameChange = settingsVm::setWakeName,
        voskStatus = settingsState.voskModel,
        voskBusy = settingsState.voskBusy,
        voskProgress = settingsState.voskProgress,
        voskMessage = settingsState.voskMessage,
        onImportVosk = settingsVm::importVoskModel,
        onDeleteVosk = settingsVm::deleteVoskModel,
        geminiApiKey = appSettings.geminiApiKey,
        onGeminiKeyChange = { key ->
            CoroutineScope(Dispatchers.IO).launch {
                settingsVm.setGeminiApiKey(key)
            }
        },
        sttLanguage = appSettings.sttLanguage,
        onSttLanguageChange = settingsVm::setSttLanguage,
        onPair = onPair,
    )
}
